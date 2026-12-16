"""Auditable natural-language query interpretation against the loaded RDF catalogue."""
import json
import hashlib
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from .llm_extraction import atomic_text, connection_settings
from .paths import ROOT, REPORTS

PROMPT = ROOT/'prompts/discovery_intent_v1.txt'
MAX_SELECTIONS = 8


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def response_schema(allowed):
    return dict(type='object', additionalProperties=False,
        properties=dict(selected=dict(type='array', maxItems=MAX_SELECTIONS, items=dict(
            type='object', additionalProperties=False,
            properties=dict(capability_id=dict(type='string', enum=sorted(allowed)),
                            query_quote=dict(type='string', minLength=1), rationale=dict(type='string', minLength=1)),
            required=['capability_id', 'query_quote', 'rationale'])), abstention_reason=dict(type='string')),
        required=['selected', 'abstention_reason'])


def save(path, value):
    atomic_text(path, json.dumps(value, ensure_ascii=False, indent=2)+'\n')


def validate(value, query, allowed):
    """Check schema, catalogue membership and exact quotes; not semantic truth."""
    if not isinstance(value, dict) or set(value) != {'selected', 'abstention_reason'}:
        raise ValueError('Invalid intent response keys')
    selected, reason = value['selected'], value['abstention_reason']
    if not isinstance(selected, list) or len(selected) > MAX_SELECTIONS or not isinstance(reason, str):
        raise ValueError('Invalid intent response types or selection limit')
    if (selected and reason.strip()) or (not selected and not reason.strip()):
        raise ValueError('Intent selection and abstention reason are inconsistent')
    seen = set()
    for row in selected:
        if not isinstance(row, dict) or set(row) != {'capability_id', 'query_quote', 'rationale'}:
            raise ValueError('Invalid selected capability schema')
        if any(not isinstance(v, str) or not v.strip() for v in row.values()):
            raise ValueError('Intent selections require nonempty strings')
        if row['capability_id'] not in allowed or row['capability_id'] in seen:
            raise ValueError('Unknown or repeated intent capability identifier')
        if row['query_quote'] not in query:
            raise ValueError('Intent quote is not an exact query substring')
        seen.add(row['capability_id'])
    return value


def search(catalogue, query, resource_kind='AgentSkill', top_k=10, eligible_ids=None):
    """One bounded model selection followed by deterministic exact RDF matching.

    Optional eligibility is operator-supplied (native executable pool), never an
    arbitrary argument exposed to MCP clients. No benchmark answer is accepted.
    """
    from .discovery import KINDS
    if not isinstance(query, str) or not query.strip() or len(query) > 4000:
        raise ValueError('Query must contain 1 to 4000 characters')
    if resource_kind not in KINDS or type(top_k) is not int or not 1 <= top_k <= 100:
        raise ValueError('Invalid resource kind or top_k (integer 1..100)')
    pool = {str(node) for node, kind in catalogue.resources.items() if kind == resource_kind}
    if eligible_ids is not None:
        eligible_ids = set(eligible_ids)
        if not eligible_ids <= pool:
            raise ValueError('Eligible resources are missing from the loaded RDF or have a different kind')
        pool = eligible_ids
    concepts = []
    for concept in catalogue.list_capabilities('all')['capabilities']:
        count = sum(str(node) in pool for node in catalogue.matches.get(catalogue._resolve_capability(concept['id']), {}))
        if count:
            concepts.append({key: concept[key] for key in ('id', 'label', 'definitions', 'vocabulary', 'actions', 'objects')} | {'eligible_resources': count})
    if not concepts:
        raise ValueError('No recorded capabilities for the requested resource pool')
    prompt = PROMPT.read_text(encoding='utf-8')
    data = dict(query=query, resource_kind=resource_kind, allowed_capabilities=concepts)
    content = json.dumps(data, ensure_ascii=False)
    if len(concepts) > 256 or len(content.encode()) > 200000:
        raise ValueError('Catalogue exceeds intent v1 context budget; define a smaller operator-side pool')
    endpoint, model, key, effort = connection_settings()
    payload = dict(model=model, temperature=0, max_tokens=4096, reasoning_effort=effort or 'low',
                   messages=[dict(role='system', content=prompt), dict(role='user', content=content)],
                   tools=[dict(type='function', function=dict(name='record_intent',
                       description='Record the selected catalogue capabilities and exact request quotations, or abstain.',
                       parameters=response_schema({c['id'] for c in concepts})))],
                   tool_choice=dict(type='function', function=dict(name='record_intent')))
    folder = REPORTS/'discovery/intent'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    folder.mkdir(parents=True)
    save(folder/'request.json', payload)
    atomic_text(folder/'prompt.txt', prompt)
    atomic_text(folder/'selector_source.py', Path(__file__).read_text())
    atomic_text(folder/'discovery_source.py', Path(__file__).with_name('discovery.py').read_text())
    manifest = dict(version='discovery-intent-v1.1', created_at_utc=datetime.now(timezone.utc).isoformat(),
        snapshot=catalogue.snapshot, endpoint=endpoint, model=model, reasoning_effort=effort or 'low',
        prompt_sha256=digest(folder/'prompt.txt'), request_sha256=digest(folder/'request.json'),
        selector_sha256=digest(__file__), discovery_sha256=digest(folder/'discovery_source.py'),
        eligible_resource_ids=sorted(pool), eligible_capabilities=len(concepts), max_selected=MAX_SELECTIONS,
        status='prepared', attempts=[],
        input_policy='Original request and resource-kind-filtered graph concepts only; no resource names, expected answers, trajectory, manual intent or relevance judgments.',
        scope='Automatic query intent, technically validated model candidates. Exact quote checks do not approve semantic relevance. No resource execution.')
    save(folder/'manifest.json', manifest)
    started = time.monotonic()
    try:
        headers = {'Content-Type': 'application/json'}
        if key:
            headers['Authorization'] = 'Bearer '+key
        for attempt in range(3):
            try:
                with urlopen(Request(endpoint, data=json.dumps(payload).encode(), headers=headers), timeout=90) as response:
                    raw = response.read().decode('utf-8')
                manifest['attempts'].append(dict(attempt=attempt+1, status='received'))
                break
            except HTTPError as exc:
                manifest['attempts'].append(dict(attempt=attempt+1, http_status=exc.code))
                if exc.code != 429 or attempt == 2:
                    raise
                try:
                    delay = min(30, max(1, float(exc.headers.get('Retry-After', 20*(attempt+1)))))
                except ValueError:
                    delay = 30
                manifest['attempts'][-1]['retry_delay_seconds'] = delay
                save(folder/'manifest.json', manifest)
                time.sleep(delay)
        atomic_text(folder/'response.json', raw)
        response = json.loads(raw)
        manifest.update(resolved_model=response.get('model'), usage=response.get('usage', {}),
                        response_sha256=digest(folder/'response.json'))
        message = response['choices'][0]['message']
        calls = message.get('tool_calls')
        if not isinstance(calls, list) or len(calls) != 1 or calls[0].get('function', {}).get('name') != 'record_intent':
            raise ValueError('Expected exactly one record_intent function call')
        selection = validate(json.loads(calls[0]['function']['arguments']), query, {c['id'] for c in concepts})
        save(folder/'selection.json', selection)
        result = catalogue.find_by_capabilities([r['capability_id'] for r in selection['selected']],
                                                resource_kind, top_k, pool)
        result.update(method='graph_auto_intent', query=query,
                      intent=dict(selection=selection, audit_path=str(folder.relative_to(ROOT)), model=model,
                                  usage=response.get('usage', {}), status='candidate_unreviewed'))
        if not selection['selected']:
            result['empty_reason'] = 'Intent selector abstained: '+selection['abstention_reason']
        save(folder/'result.json', result)
        manifest.update(status='completed', selection_sha256=digest(folder/'selection.json'),
                        result_sha256=digest(folder/'result.json'))
    except Exception as exc:
        # Provider exception text/bodies can contain sensitive configuration.
        manifest.update(status='error', error_type=type(exc).__name__, http_status=getattr(exc, 'code', None))
        if isinstance(exc, ValueError):
            manifest['validation_error'] = str(exc)
        raise RuntimeError(f'Intent selection failed ({type(exc).__name__}); audit: {folder.relative_to(ROOT)}') from None
    finally:
        manifest['elapsed_seconds'] = round(time.monotonic()-started, 3)
        save(folder/'manifest.json', manifest)
    return result


def native_scores(candidates, query, resource_kind):
    """Use exactly the executable pool; reject stale graph/snapshot associations."""
    from rdflib import URIRef
    from .discovery import Catalogue, ACG
    catalogue = Catalogue()
    for candidate in candidates:
        resource = URIRef(candidate['id'])
        recorded = {str(concept) for claim in catalogue.graph.objects(resource, ACG.hasCapabilityAssertion)
                    for concept in catalogue.graph.objects(claim, ACG.assertedCapability)}
        if recorded != {concept['id'] for concept in candidate['capabilities']}:
            raise ValueError('Frozen evaluation capabilities differ from the loaded RDF; prepare a new snapshot')
    result = search(catalogue, query, resource_kind, 100, {c['id'] for c in candidates})
    selected = set(result['selected_capability_ids'])
    scores = [len(selected & {concept['id'] for concept in c['capabilities']}) for c in candidates]
    audit = ROOT/result['intent']['audit_path']
    metadata = dict(audit_path=result['intent']['audit_path'], manifest_sha256=digest(audit/'manifest.json'),
                    snapshot=result['snapshot'], selection=result['intent']['selection'],
                    usage=result['intent']['usage'], model=result['intent']['model'],
                    policy='Original task text only, restricted to concepts recorded on the native eligible pool. Development task, not held-out.')
    return scores, metadata
