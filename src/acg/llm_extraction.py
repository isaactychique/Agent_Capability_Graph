"""Explicit, auditable closed-vocabulary extraction step (OpenAI-chat adapter)."""
import hashlib
import json
import os
from pathlib import Path
from .paths import ROOT, REPORTS
from .vocabulary import concepts

FOLDER = REPORTS/'llm'
JOBS = FOLDER/'requests.jsonl'
RESULTS = FOLDER/'validated.jsonl'

def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def prepare(limit=None):
    from .database import connect
    from .skill_documents import documents
    from .capabilities import stored_descriptions
    prompt=(ROOT/'prompts/capability_extraction_v1.txt').read_text()
    vocabulary=concepts()
    with connect() as db:
        entities=[r[0] for r in db.execute("SELECT canonical_id FROM entity WHERE kind='AgentSkill' AND in_sample=1 ORDER BY canonical_id")]
    if limit is not None:
        if limit<1:raise ValueError('limit must be positive')
        entities=entities[:limit]
    candidates={}
    for d in documents():
        if d['status']=='available':candidates.setdefault(d['entity'],d)
    for entity,origin,text,url in stored_descriptions():
        candidates.setdefault(entity,dict(entity=entity,origin=origin,text=text,source_url=url,
                                          revision=None,content_sha256=digest(text),evidence_type='description'))
    jobs=[]
    for entity in entities:
        d=candidates.get(entity)
        if not d:continue
        for start in range(0,len(d['text']),8000):
            data=dict(entity=entity,source_url=d['source_url'],origin=d['origin'],
                      content_sha256=d['content_sha256'],revision=d.get('revision'),
                      evidence_type=d.get('evidence_type','skill_body'),chunk_offset=start,
                      text=d['text'][start:start+8000],allowed_concepts=vocabulary)
            messages=[{'role':'system','content':prompt},{'role':'user','content':json.dumps(data,ensure_ascii=False)}]
            jobs.append(dict(job_id=digest(json.dumps(messages,ensure_ascii=False)),input=data,messages=messages))
    FOLDER.mkdir(parents=True,exist_ok=True)
    temp=JOBS.with_suffix('.jsonl.part')
    temp.write_text(''.join(json.dumps(j,ensure_ascii=False)+'\n' for j in jobs));temp.replace(JOBS)
    print(f'Prepared {len(jobs)} requests for {len(entities)} selected Skills; no endpoint contacted.')
    return jobs


def validate_response(job, value):
    allowed={c['id'] for c in job['input']['allowed_concepts']}
    if not isinstance(value,dict) or set(value)!={'selected','suggestions','abstention_reason'}:
        raise ValueError('Unexpected JSON response keys')
    if not isinstance(value['selected'],list) or len(value['selected'])>5 or not isinstance(value['suggestions'],list) or not isinstance(value['abstention_reason'],str):
        raise ValueError('Invalid response types')
    seen=set();data=job['input'];begin=data['chunk_offset'];text=data['text']
    for r in value['selected']:
        if not isinstance(r,dict) or set(r)!={'concept_id','quote','start','end'}:
            raise ValueError('Invalid selection schema')
        if r['concept_id'] not in allowed or r['concept_id'] in seen:
            raise ValueError('Unknown or repeated concept ID')
        seen.add(r['concept_id'])
        if type(r['start']) is not int or type(r['end']) is not int or not isinstance(r['quote'],str) or not r['quote']:
            raise ValueError('Invalid quote or offsets')
        if not begin<=r['start']<r['end']<=begin+len(text) or text[r['start']-begin:r['end']-begin]!=r['quote']:
            raise ValueError('Quote does not match source chunk offsets')
    for r in value['suggestions']:
        if not isinstance(r,dict) or set(r)!={'label','rationale','quote'} or not all(isinstance(v,str) and v for v in r.values()) or r['quote'] not in text:
            raise ValueError('Invalid suggestion or missing evidence')
    return value


def resolve_quote_offsets(job, value):
    """Resolve exact, unambiguous quotes; never use fuzzy or semantic matching.

    Keep model output separately. A verified model location may disambiguate a
    repeated quote; otherwise repeated/missing quotes are rejected.
    """
    import copy
    resolved=copy.deepcopy(value);changes=[]
    if not isinstance(resolved,dict) or not isinstance(resolved.get('selected'),list):
        raise ValueError('Invalid selection container')
    text=job['input']['text'];base=job['input']['chunk_offset']
    for index,selection in enumerate(resolved['selected']):
        if not isinstance(selection,dict) or not isinstance(selection.get('quote'),str) or not selection['quote']:
            raise ValueError('Nonempty exact quote required')
        quote=selection['quote'];start=selection.get('start');end=selection.get('end')
        if type(start) is int and type(end) is int and base<=start<end<=base+len(text) and text[start-base:end-base]==quote:
            continue
        first=text.find(quote)
        if first<0:raise ValueError('Quote is not an exact source substring')
        if text.find(quote,first+1)>=0:raise ValueError('Ambiguous quote requires a verified model location')
        actual_start=base+first;actual_end=actual_start+len(quote)
        selection['start']=actual_start;selection['end']=actual_end
        changes.append(dict(selection_index=index,method='unique_exact_substring',
                            proposed_start=start,proposed_end=end,
                            resolved_start=actual_start,resolved_end=actual_end))
    validate_response(job,resolved)
    return resolved,changes


def load_local_environment():
    """Read simple KEY=value declarations; never execute shell source text.

    Exported process values take precedence. Example files are never loaded.
    """
    path=ROOT/'.env'
    if not path.exists():
        return
    allowed={'ACG_LLM_ENDPOINT','ACG_LLM_MODEL','ACG_LLM_API_KEY','ACG_LLM_REASONING_EFFORT'}
    for line in path.read_text().splitlines():
        line=line.strip()
        if not line or line.startswith('#'):
            continue
        key,separator,value=line.removeprefix('export ').partition('=')
        key=key.strip();value=value.strip()
        if separator and key in allowed:
            if len(value)>=2 and value[0]==value[-1] and value[0] in ('"',"'"):
                value=value[1:-1]
            os.environ.setdefault(key,value)


def connection_settings():
    load_local_environment()
    from urllib.parse import urlsplit
    endpoint=os.environ.get('ACG_LLM_ENDPOINT','').rstrip('/')
    model=os.environ.get('ACG_LLM_MODEL')
    # Accept the base URL supplied by EURECOM or an explicit chat-completions URL.
    if endpoint.endswith('/v1'):
        endpoint += '/chat/completions'
    effort=os.environ.get('ACG_LLM_REASONING_EFFORT')
    if effort and effort not in ('low','high','max'):
        raise ValueError('ACG_LLM_REASONING_EFFORT must be low, high or max')
    key=os.environ.get('ACG_LLM_API_KEY')
    parts=urlsplit(endpoint)
    if parts.username or parts.password or parts.query or parts.fragment:
        raise ValueError('Endpoint must not contain credentials, query parameters or fragments')
    if endpoint and parts.hostname=='llm.tools.eurecom.fr' and not key:
        raise ValueError('Set ACG_LLM_API_KEY in the local environment for EURECOM')
    if not endpoint or not model:raise ValueError('Set ACG_LLM_ENDPOINT (full chat-completions URL) and ACG_LLM_MODEL')
    if not endpoint.startswith('https://'):raise ValueError('The remote endpoint must use HTTPS')
    return endpoint,model,key,effort


def check_connection():
    """List accessible models only; this does not generate text or alter RDF."""
    from urllib.request import Request,urlopen
    from urllib.error import HTTPError,URLError
    from datetime import datetime,timezone
    endpoint,model,key,_=connection_settings()
    suffix='/chat/completions'
    if not endpoint.endswith(suffix):
        raise ValueError('Model discovery requires a /v1 base or /chat/completions endpoint')
    url=endpoint[:-len(suffix)]+'/models'
    report=dict(checked_at=datetime.now(timezone.utc).isoformat(),endpoint=url,
                configured_model=model,models_http_status=None,available_models=[],
                configured_model_available=False,check_kind='model_discovery_only',
                successful_completion=False,capability_extraction_run=False)
    headers={'Accept':'application/json'}
    if key:headers['Authorization']='Bearer '+key
    try:
        with urlopen(Request(url,headers=headers),timeout=25) as response:
            report['models_http_status']=response.status
            data=json.loads(response.read(2_000_000))
        if not isinstance(data,dict) or not isinstance(data.get('data'),list):
            raise ValueError('Invalid models response')
        report['available_models']=[item['id'] for item in data['data']
                                    if isinstance(item,dict) and isinstance(item.get('id'),str)]
        report['configured_model_available']=model in report['available_models']
    except HTTPError as exc:
        report.update(error_type='HTTPError',models_http_status=exc.code)
    except (URLError,TimeoutError,ValueError) as exc:
        report['error_type']=type(exc).__name__
    report['interpretation']='Model listing is not a successful completion. Empty lists require account/backend confirmation.'
    FOLDER.mkdir(parents=True,exist_ok=True)
    path=FOLDER/'connection_check.json'
    if path.exists():
        try:previous=json.loads(path.read_text())
        except (ValueError,OSError):previous={}
        # Preserve evidence of a prior completion probe separately from this GET.
        previous_chat=previous.get('previous_chat_check')
        if previous.get('chat_http_status') is not None:
            previous_chat={'chat_http_status':previous['chat_http_status'],
                           'configured_model':previous.get('configured_model'),
                           'checked_at':previous.get('checked_at'),'timing_note':'Earlier diagnostic; timestamp may be unavailable'}
        if previous_chat:report['previous_chat_check']=previous_chat
    path.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))
    return report['configured_model_available']


def extract(api_format):
    if api_format!='openai-chat':raise ValueError('Only the explicit openai-chat adapter is implemented')
    endpoint,model,key,effort=connection_settings()
    if not JOBS.exists():raise ValueError('Run extract-capabilities --prepare first')
    from urllib.request import Request,urlopen
    from datetime import datetime,timezone
    run_id=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    run_folder=FOLDER/'runs'/run_id;run_folder.mkdir(parents=True,exist_ok=True)
    (run_folder/'requests.jsonl').write_bytes(JOBS.read_bytes())
    # No credential values are serialized.
    (run_folder/'manifest.json').write_text(json.dumps(dict(
        endpoint=endpoint,model=model,reasoning_effort=effort,
        reasoning_parameter='reasoning_effort' if effort else None,
        api_format=api_format,temperature=0,max_tokens=4096,request_timeout_seconds=90,requests_sha256=hashlib.sha256(JOBS.read_bytes()).hexdigest(),
        prompt_sha256=digest((ROOT/'prompts/capability_extraction_v1.txt').read_text()),
        created_at=datetime.now(timezone.utc).isoformat()),indent=2)+'\n')
    results=[];errors=[];raw_responses=[]
    import time
    for line in JOBS.read_text().splitlines():
        job=json.loads(line)
        started=time.monotonic()
        try:
            headers={'Content-Type':'application/json'}
            if key:headers['Authorization']='Bearer '+key
            payload=dict(model=model,messages=job['messages'],temperature=0,max_tokens=4096)
            if effort:
                payload['reasoning_effort']=effort
            body=json.dumps(payload).encode()
            with urlopen(Request(endpoint,data=body,headers=headers),timeout=90) as response:
                raw=json.loads(response.read(2_000_000))
            raw_responses.append(dict(job_id=job['job_id'],response=raw,elapsed_seconds=round(time.monotonic()-started,3)))
            choice=raw['choices'][0]
            if choice.get('finish_reason') not in (None,'stop'):
                raise ValueError('Incomplete model completion')
            content=choice['message']['content']
            if not isinstance(content,str) or not content.strip():
                raise ValueError('Model returned no final JSON content')
            model_value=json.loads(content)
            value,offset_changes=resolve_quote_offsets(job,model_value)
            results.append(dict(job_id=job['job_id'],input=job['input'],response=value,model_response=model_value,offset_resolution=offset_changes,
                                model=model,created_at=datetime.now(timezone.utc).isoformat(),status='candidate_for_human_review'))
        except Exception as exc:
            # Avoid emitting request headers, secret values or unreviewed model text.
            error=dict(job_id=job['job_id'],error_type=type(exc).__name__,elapsed_seconds=round(time.monotonic()-started,3))
            if hasattr(exc,'code'):error['http_status']=exc.code
            if isinstance(exc,ValueError):error['validation_error']=str(exc)[:160]
            errors.append(error)
        (run_folder/'raw_responses.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in raw_responses))
        (run_folder/'errors.json').write_text(json.dumps(errors,indent=2)+'\n')
        print(f"LLM requests: {len(results)+len(errors)} processed; {len(errors)} rejected",flush=True)
    temp=RESULTS.with_suffix('.jsonl.part')
    temp.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in results));temp.replace(RESULTS)
    (FOLDER/'errors.json').write_text(json.dumps(errors,indent=2)+'\n')
    (run_folder/'validated.jsonl').write_bytes(RESULTS.read_bytes())
    (run_folder/'raw_responses.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in raw_responses))
    (run_folder/'errors.json').write_text(json.dumps(errors,indent=2)+'\n')
    # Suggestions stay in validated artifacts for manual review, never applied.
    print(f'Validated responses: {len(results)}; rejected/failed: {len(errors)}')
    if errors:raise RuntimeError('Some requests failed; inspect reports/llm/errors.json')


def apply_results(graph):
    """Apply saved responses only when their vocabulary and current evidence still match."""
    if not RESULTS.exists():
        return
    from rdflib import Literal,RDF,URIRef
    from .skill_documents import documents
    from .capabilities import stored_descriptions,assertion_id,ACG,SCHEMA,source_uri,iri,add_location
    vocabulary=concepts(); allowed={c['id']:c for c in vocabulary}
    sources={}
    for d in documents():
        if d['status']=='available':sources[(d['entity'],d['origin'],d['source_url'],d['content_sha256'])]=d['text']
    for entity,origin,text,url in stored_descriptions():
        sources[(entity,origin,url,digest(text))]=text
    rows=[json.loads(line) for line in RESULTS.read_text().splitlines() if line.strip()]
    # Validate the whole artifact before emitting any assertions.
    accepted=[]
    for row in rows:
        data=row['input']
        messages=[{'role':'system','content':(ROOT/'prompts/capability_extraction_v1.txt').read_text()},
                  {'role':'user','content':json.dumps(data,ensure_ascii=False)}]
        if row['job_id']!=digest(json.dumps(messages,ensure_ascii=False)):
            raise ValueError('LLM prompt or request identity changed')
        if data['allowed_concepts']!=vocabulary:
            raise ValueError('LLM vocabulary changed; regenerate requests and results')
        validate_response({'input':data},row['response'])
        if 'model_response' in row:
            resolved,changes=resolve_quote_offsets({'input':data},row['model_response'])
            if resolved!=row['response'] or changes!=row.get('offset_resolution'):
                raise ValueError('Stored quote resolution is inconsistent with model output')
        text=sources.get((data['entity'],data['origin'],data['source_url'],data['content_sha256']))
        if text is None:
            raise ValueError('LLM source snapshot no longer matches SQLite')
        if text[data['chunk_offset']:data['chunk_offset']+len(data['text'])]!=data['text']:
            raise ValueError('LLM chunk no longer matches stored source')
        accepted.append((row,text))
    graph+=graph_vocabulary()
    for row,text in accepted:
        data=row['input'];entity=URIRef(data['entity'])
        if (entity,RDF.type,ACG.AgentSkill) not in graph:continue
        source=source_uri(data['source_url']) if data['origin']=='curated' else iri('source',data['source_url'])
        graph.add((source,RDF.type,ACG.SourceDocument));graph.add((source,SCHEMA.url,URIRef(data['source_url'])))
        if data.get('revision'):graph.add((source,ACG.revision,Literal(data['revision'])))
        for selection in row['response']['selected']:
            concept=allowed[selection['concept_id']];cap=URIRef(concept['uri'])
            graph.add((cap,RDF.type,ACG.Capability))
            graph.add((cap,ACG.capabilityAction,Literal('perform')))
            graph.add((cap,ACG.capabilityObject,Literal(concept['label'])))
            claim=assertion_id('llm-v1',row['job_id'],selection['concept_id'])
            graph.add((entity,ACG.hasCapabilityAssertion,claim));graph.add((claim,RDF.type,ACG.CapabilityAssertion))
            graph.add((claim,ACG.assertedCapability,cap));graph.add((claim,ACG.basedOnSource,source))
            for predicate,value in [('evidenceText',selection['quote']),('evidenceType','llm_fixed_vocabulary'),
                                    ('reviewStatus','candidate_for_human_review'),('llmModel',row['model']),
                                    ('mappingRule','fixed-skos-v1:'+row['job_id'])]:
                graph.add((claim,ACG[predicate],Literal(value)))
            graph.add((claim,ACG.assertionMethod,ACG.inferred))
            located=dict(selection,content_sha256=data['content_sha256'],line=text[:selection['start']].count('\n')+1)
            add_location(graph,claim,located)


def graph_vocabulary():
    from rdflib import Graph
    return Graph().parse(ROOT/'ontology/capabilities_v1.ttl')
