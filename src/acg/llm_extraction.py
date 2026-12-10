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


def atomic_text(path, text):
    path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_suffix(path.suffix+'.part')
    with temp.open('w',encoding='utf-8') as stream:
        stream.write(text);stream.flush();os.fsync(stream.fileno())
    temp.replace(path)


def jsonl(rows):
    return ''.join(json.dumps(row,ensure_ascii=False)+'\n' for row in rows)


def prepare(limit=None, excluded=False, names=None, entity_ids=None, evidence="auto"):
    from .database import connect
    from .skill_documents import documents
    from .capabilities import stored_descriptions
    prompt=(ROOT/'prompts/capability_extraction_v1.txt').read_text()
    vocabulary=concepts()
    with connect() as db:
        entities=[r[0] for r in db.execute("SELECT canonical_id FROM entity WHERE kind='AgentSkill' AND in_sample=1 ORDER BY canonical_id")]
    import csv
    selected_scope = list(entities)
    if excluded:
        report=REPORTS/'corpus/excluded_skills.csv'
        if not report.exists():raise ValueError('Build the graph before selecting excluded Skills')
        with report.open() as stream:excluded_ids={row['entity'] for row in csv.DictReader(stream)}
        unknown=excluded_ids-set(entities)
        if unknown:raise ValueError('Exclusion report is stale; rebuild the graph')
        entities=[e for e in entities if e in excluded_ids]
    if entity_ids:
        unknown=set(entity_ids)-set(selected_scope)
        if unknown:raise ValueError('Unknown or noncandidate Skill identifier')
        entities=[e for e in entities if e in set(entity_ids)]
    if names:
        with connect() as db:
            matches={name:[r[0] for r in db.execute("SELECT canonical_id FROM entity WHERE kind='AgentSkill' AND in_sample=1 AND name=?",(name,))] for name in names}
        if any(len(v)!=1 for v in matches.values()):raise ValueError('Names must identify exactly one candidate Skill; use --entity for ambiguous names')
        wanted={v[0] for v in matches.values()}
        entities=[e for e in entities if e in wanted]
    if not entities:raise ValueError('No Skills match the requested selection')
    if limit is not None:
        if limit<1:raise ValueError('limit must be positive')
        entities=entities[:limit]
    if evidence not in ('auto','description'):raise ValueError('Unknown evidence policy')
    candidates={}
    if evidence=='auto':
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
    if not jobs:raise ValueError('Selected Skills have no available text')
    serialized=''.join(json.dumps(j,ensure_ascii=False)+'\n' for j in jobs)
    preparation_id=digest(serialized)
    archive=FOLDER/'preparations'/preparation_id;archive.mkdir(parents=True,exist_ok=True)
    atomic_text(archive/'requests.jsonl',serialized)
    atomic_text(archive/'manifest.json',json.dumps(dict(preparation_id=preparation_id,
        entities=entities,missing_text=[e for e in entities if e not in candidates],
        excluded_only=excluded,evidence_policy=evidence,jobs=len(jobs),prompt_sha256=digest(prompt)),indent=2)+'\n')
    atomic_text(JOBS,serialized)
    print(f'Prepared {len(jobs)} requests for {len(entities)} selected Skills; no endpoint contacted.')
    return jobs


def validate_response(job, value):
    allowed={c['id'] for c in job['input']['allowed_concepts']}
    if not isinstance(value,dict) or set(value)!={'selected','suggestions','abstention_reason'}:
        raise ValueError('Unexpected JSON response keys')
    if not isinstance(value['selected'],list) or len(value['selected'])>5 or not isinstance(value['suggestions'],list) or not isinstance(value['abstention_reason'],str):
        raise ValueError('Invalid response types')
    if not value['selected'] and not value['suggestions'] and not value['abstention_reason'].strip():
        raise ValueError('An empty selection requires an abstention reason')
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


def extract(api_format, force=False, max_jobs=None):
    """Merge successful jobs durably; skip compatible cached successes by default."""
    if api_format!='openai-chat':raise ValueError('Only the explicit openai-chat adapter is implemented')
    if max_jobs is not None and max_jobs<1:raise ValueError('max_jobs must be positive')
    endpoint,model,key,effort=connection_settings()
    if not JOBS.exists():raise ValueError('Run extract-capabilities --prepare first')
    from urllib.request import Request,urlopen
    from datetime import datetime,timezone
    import fcntl,time
    FOLDER.mkdir(parents=True,exist_ok=True)
    with (FOLDER/'.extraction.lock').open('a') as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise ValueError('Another extraction is already running') from None
        request_bytes=JOBS.read_bytes()
        jobs=[json.loads(line) for line in request_bytes.decode().splitlines() if line.strip()]
        texts=source_index()
        if not jobs or len({j['job_id'] for j in jobs})!=len(jobs):raise ValueError('Empty or duplicate request jobs')
        # Reject modified requests and stale sources before sending any text.
        for job in jobs:validate_job(job,texts)
        pool={}
        if RESULTS.exists():
            for line in RESULTS.read_text().splitlines():
                if not line.strip():continue
                row=json.loads(line);validate_saved_row(row,texts)
                if row['job_id'] in pool:raise ValueError('Duplicate active result; resolve the result archive explicitly')
                pool[row['job_id']]=row
        execution=dict(endpoint=endpoint,model=model,reasoning_effort=effort,
                       temperature=0,max_tokens=4096,api_format=api_format)
        execution_key=digest(json.dumps(execution,sort_keys=True))
        cached=[j for j in jobs if not force and j['job_id'] in pool and pool[j['job_id']].get('execution_key')==execution_key]
        cached_ids={j['job_id'] for j in cached}
        pending=[j for j in jobs if j['job_id'] not in cached_ids]
        attempted=pending[:max_jobs] if max_jobs is not None else pending
        run_id=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        run_folder=FOLDER/'runs'/run_id;run_folder.mkdir(parents=True)
        atomic_text(run_folder/'requests.jsonl',jsonl(jobs))
        atomic_text(run_folder/'validated_before.jsonl',jsonl(pool.values()))
        manifest=dict(**execution,execution_key=execution_key,
            reasoning_parameter='reasoning_effort' if effort else None,
            request_timeout_seconds=90,requests_sha256=hashlib.sha256(request_bytes).hexdigest(),
            prompt_sha256=digest((ROOT/'prompts/capability_extraction_v1.txt').read_text()),
            created_at=datetime.now(timezone.utc).isoformat(),force=force,merge_policy='replace_same_job_only_on_success',
            requested_jobs=len(jobs),cached_jobs=len(cached),attempted_jobs=len(attempted),
            deferred_jobs=len(pending)-len(attempted),status='running')
        results=[];errors=[];raw_responses=[]
        from .database import connect
        with connect() as db:names=dict(db.execute("SELECT canonical_id,name FROM entity WHERE kind='AgentSkill'"))
        outcomes=[dict(job_id=j['job_id'],entity=j['input']['entity'],status='cached') for j in cached]
        def checkpoint():
            atomic_text(run_folder/'validated.jsonl',jsonl(results))
            atomic_text(run_folder/'raw_responses.jsonl',jsonl(raw_responses))
            atomic_text(run_folder/'outcomes.jsonl',jsonl(outcomes))
            atomic_text(run_folder/'errors.json',json.dumps(errors,indent=2)+'\n')
            atomic_text(run_folder/'manifest.json',json.dumps(manifest,indent=2)+'\n')
            atomic_text(RESULTS,jsonl(pool.values()))
            atomic_text(FOLDER/'errors.json',json.dumps(errors,indent=2)+'\n')
            write_batch_report(jobs,pool,errors,execution_key,names,run_folder)
        checkpoint()
        try:
            for job in attempted:
                started=time.monotonic()
                try:
                    headers={'Content-Type':'application/json'}
                    if key:headers['Authorization']='Bearer '+key
                    payload=dict(model=model,messages=job['messages'],temperature=0,max_tokens=4096)
                    if effort:payload['reasoning_effort']=effort
                    with urlopen(Request(endpoint,data=json.dumps(payload).encode(),headers=headers),timeout=90) as response:
                        raw=json.loads(response.read(2_000_000))
                    raw_responses.append(dict(job_id=job['job_id'],response=raw,elapsed_seconds=round(time.monotonic()-started,3)))
                    choice=raw['choices'][0]
                    if choice.get('finish_reason') not in (None,'stop'):raise ValueError('Incomplete model completion')
                    content=choice['message']['content']
                    if not isinstance(content,str) or not content.strip():raise ValueError('Model returned no final JSON content')
                    model_value=json.loads(content)
                    value,offset_changes=resolve_quote_offsets(job,model_value)
                    state='classified' if value['selected'] else 'suggestion_only' if value['suggestions'] else 'abstained'
                    row=dict(job_id=job['job_id'],input=job['input'],response=value,model_response=model_value,
                        offset_resolution=offset_changes,model=model,execution_key=execution_key,run_id=run_id,
                        prompt_sha256=digest(job['messages'][0]['content']),
                        created_at=datetime.now(timezone.utc).isoformat(),status='candidate_for_human_review',outcome=state)
                    results.append(row);pool[row['job_id']]=row
                    outcomes.append(dict(job_id=job['job_id'],entity=job['input']['entity'],status=state,
                        abstention_reason=value['abstention_reason'],selected=len(value['selected']),suggestions=len(value['suggestions'])))
                except Exception as exc:
                    error=dict(job_id=job['job_id'],entity=job['input']['entity'],error_type=type(exc).__name__,elapsed_seconds=round(time.monotonic()-started,3))
                    if hasattr(exc,'code'):error['http_status']=exc.code
                    if isinstance(exc,ValueError):error['validation_error']=str(exc)[:160]
                    errors.append(error);outcomes.append(dict(job_id=job['job_id'],entity=job['input']['entity'],status='error'))
                checkpoint()
                print(f'LLM: {len(results)+len(errors)}/{len(attempted)} attempted; {len(cached)} cached; {len(errors)} errors',flush=True)
            manifest['status']='partial' if errors or manifest['deferred_jobs'] else 'complete'
        except BaseException:
            manifest['status']='interrupted';checkpoint();raise
        finally:
            manifest.update(active_results=len(pool),new_results=len(results),errors=len(errors))
            checkpoint()
        print(f'Merged active results: {len(pool)}; new: {len(results)}; cached: {len(cached)}; deferred: {manifest["deferred_jobs"]}; errors: {len(errors)}')
        if errors:raise RuntimeError('Some requests failed; successful previous results are preserved. Rerun to retry failed/missing jobs.')


def write_batch_report(jobs, pool, errors, execution_key, names, run_folder):
    """Keep chunk-level failures separate from semantic Skill-level abstention."""
    import csv,io
    grouped={}
    for job in jobs:grouped.setdefault(job['input']['entity'],[]).append(job)
    rows=[]
    failed={e['job_id'] for e in errors}
    for entity, requests in sorted(grouped.items()):
        saved=[pool[j['job_id']] for j in requests if j['job_id'] in pool and pool[j['job_id']].get('execution_key')==execution_key]
        concepts=sorted({s['concept_id'] for r in saved for s in r['response']['selected']})
        suggestions=[s for r in saved for s in r['response']['suggestions']]
        complete=len(saved)==len(requests)
        state=('classified' if complete else 'partially_classified') if concepts else 'suggestion_only' if complete and suggestions else 'abstained' if complete else 'pending_or_failed'
        rows.append(dict(entity=entity,name=names.get(entity,''),requested_chunks=len(requests),
            validated_chunks=len(saved),failed_chunks=sum(j['job_id'] in failed for j in requests),
            outcome=state,concepts=' ; '.join(concepts),suggestions=len(suggestions),
            abstention_reasons=' ; '.join(sorted({r['response']['abstention_reason'] for r in saved if r['response']['abstention_reason']}))))
    stream=io.StringIO();writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    atomic_text(run_folder/'skill_outcomes.csv',stream.getvalue());atomic_text(FOLDER/'batch_review.csv',stream.getvalue())
    counts={state:sum(r['outcome']==state for r in rows) for state in sorted({r['outcome'] for r in rows})}
    atomic_text(FOLDER/'batch_summary.json',json.dumps(dict(run=run_folder.name,skills=len(rows),jobs=len(jobs),outcomes=counts,meaning='Technical validation and model proposals, not human semantic approval.'),indent=2)+'\n')
    stream=io.StringIO();writer=csv.writer(stream);writer.writerow(['entity','job_id','label','rationale','quote','review_status'])
    for row in pool.values():
        for suggestion in row['response']['suggestions']:
            writer.writerow([row['input']['entity'],row['job_id'],suggestion['label'],suggestion['rationale'],suggestion['quote'],'pending_human_review'])
    atomic_text(FOLDER/'suggestions_review.csv',stream.getvalue())


def source_index():
    from .skill_documents import documents
    from .capabilities import stored_descriptions
    texts={}
    for d in documents():
        if d['status']=='available':texts[(d['entity'],d['origin'],d['source_url'],d['content_sha256'])]=d['text']
    for entity,origin,text,url in stored_descriptions():texts[(entity,origin,url,digest(text))]=text
    return texts


def validate_job(job, texts=None, archived_prompt=False):
    data=job['input']
    messages=[{'role':'system','content':(ROOT/'prompts/capability_extraction_v1.txt').read_text()},
              {'role':'user','content':json.dumps(data,ensure_ascii=False)}]
    if archived_prompt:
        messages=job['messages']
        if len(messages)!=2 or messages[0].get('role')!='system' or not isinstance(messages[0].get('content'),str) or messages[1]!={'role':'user','content':json.dumps(data,ensure_ascii=False)}:
            raise ValueError('Archived request messages do not match saved input')
    if job['messages']!=messages or job['job_id']!=digest(json.dumps(messages,ensure_ascii=False)):
        raise ValueError('LLM prompt or request identity changed')
    if data['allowed_concepts']!=concepts():raise ValueError('LLM vocabulary changed; preserve old runs and prepare a compatible batch')
    if texts is None:texts=source_index()
    text=texts.get((data['entity'],data['origin'],data['source_url'],data['content_sha256']))
    if text is None:raise ValueError('LLM source snapshot no longer matches SQLite')
    if text[data['chunk_offset']:data['chunk_offset']+len(data['text'])]!=data['text']:
        raise ValueError('LLM chunk no longer matches stored source')


def validate_saved_row(row, texts=None):
    data=row['input']
    job=None
    folders=[FOLDER/'runs'/row['run_id']] if row.get('run_id') else sorted((FOLDER/'runs').iterdir())
    for folder in folders:
        path=folder/'requests.jsonl'
        if not path.exists():continue
        for line in path.read_text().splitlines():
            candidate=json.loads(line)
            if candidate['job_id']==row['job_id']:
                job=candidate;break
        if job is not None:break
    if job is None:raise ValueError('Saved response has no archived source request')
    if job['input']!=data:raise ValueError('Archived input differs from saved result')
    validate_job(job,texts,archived_prompt=True)
    if row.get('prompt_sha256') and row['prompt_sha256']!=digest(job['messages'][0]['content']):raise ValueError('Saved prompt hash mismatch')
    validate_response({'input':data},row['response'])
    if 'model_response' in row:
        resolved,changes=resolve_quote_offsets({'input':data},row['model_response'])
        if resolved!=row['response'] or changes!=row.get('offset_resolution'):
            raise ValueError('Stored quote resolution is inconsistent with model output')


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
        validate_saved_row(row,sources)
        text=sources[(data['entity'],data['origin'],data['source_url'],data['content_sha256'])]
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
