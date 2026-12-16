"""Frozen discovery runs and public benchmark inventory; never executes upstream code."""
from collections import Counter
from datetime import datetime, timezone
import csv
import hashlib
import json
import math
from pathlib import Path
import re
from urllib.request import Request, urlopen

from rdflib import Graph, Namespace, URIRef

from .database import connect
from .paths import DATABASE, GRAPH, ROOT, REPORTS

ACG = Namespace('urn:acg:ontology:')
REPOS = {'skillsbench': 'benchflow-ai/skillsbench', 'mcp-atlas': 'scaleapi/mcp-atlas'}


def digest(path):
    hasher = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''):
            hasher.update(block)
    return hasher.hexdigest()


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')


def write_csv(path, fields, rows):
    with path.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def tokens(text):
    return re.findall(r'[^\W_]+', text.casefold(), flags=re.UNICODE)


def prepare(output):
    """Export all canonical Skills/tools, including resources excluded from RDF."""
    if output.exists():
        raise ValueError(f'Snapshot already exists: {output}; choose another --snapshot')
    graph = Graph().parse(GRAPH, format='turtle')
    candidates = []
    with connect() as db:
        for eid, kind, name, parent in db.execute(
                "SELECT canonical_id,kind,name,parent_id FROM entity "
                "WHERE kind IN ('AgentSkill','MCPTool') ORDER BY canonical_id"):
            descriptions, sources, tags = set(), set(), set()
            tag_evidence = []
            for field, raw, url in db.execute(
                    'SELECT field,value_json,source_url FROM observation WHERE canonical_id=?', (eid,)):
                value = json.loads(raw) if raw is not None else None
                if field == 'description' and isinstance(value, str):
                    descriptions.add(value)
                    if url:
                        sources.add(url)
            for field, raw, url in db.execute(
                    'SELECT field,value_json,source_url FROM skill_metadata WHERE entity_id=?', (eid,)):
                if field not in ('tags', 'metadata.tags'):
                    continue
                value = json.loads(raw)
                tag_evidence.append(dict(field=field, raw=value, source=url, basis='skill_metadata'))
                # Preserve raw declarations; verified cleaned keywords can replace them below.
                for item in value if isinstance(value, list) else [value]:
                    if isinstance(item, str) and item.strip():
                        tags.add(item)
            for scope, field, encoding, raw, repo, blob in db.execute(
                    'SELECT scope,field,value_encoding,value_json,repo,file_sha FROM release_field '
                    "WHERE entity_id=? AND field='tags'", (eid,)):
                value = json.loads(raw)
                tag_evidence.append(dict(field=scope+'.'+field, raw=value,
                    source=f'https://api.github.com/repos/{repo}/git/blobs/{blob}', basis='release_field'))
                if encoding != 'json':
                    continue
                for item in value if isinstance(value, list) else [value]:
                    if isinstance(item, str) and item.strip():
                        tags.add(item)
            if db.execute("SELECT 1 FROM sqlite_master WHERE name='release_keyword'").fetchone():
                cleaned = db.execute('SELECT keyword,file_sha,scopes_json,rule_version FROM release_keyword WHERE entity_id=? ORDER BY keyword,file_sha', (eid,)).fetchall()
                if cleaned:
                    tags = {row[0] for row in cleaned}
                    tag_evidence.extend(dict(field='normalized_keyword', raw=keyword, file_sha=blob,
                        scopes=json.loads(scopes), rule_version=version, basis='sun_keyword_release')
                        for keyword,blob,scopes,version in cleaned)
            caps = {}
            for claim in graph.objects(URIRef(eid), ACG.hasCapabilityAssertion):
                for cap in graph.objects(claim, ACG.assertedCapability):
                    caps[str(cap)] = dict(id=str(cap),
                        actions=sorted(str(x).casefold() for x in graph.objects(cap, ACG.capabilityAction)),
                        objects=sorted(str(x).casefold() for x in graph.objects(cap, ACG.capabilityObject)))
            candidates.append(dict(id=eid, kind=kind, name=name, parent_id=parent,
                descriptions=sorted(descriptions), sources=sorted(sources), tags=sorted(tags), tag_evidence=tag_evidence,
                capabilities=sorted(caps.values(), key=lambda c: c['id'])))
    output.mkdir(parents=True)
    save(output / 'candidates.json', candidates)
    tracked = [GRAPH, DATABASE, Path(__file__), ROOT/'ontology/capabilities_v1.ttl',
               ROOT/'config/corpus_selection.json', ROOT/'config/skill_capability_rules.json',
               ROOT/'config/capability_mappings.json', ROOT/'prompts/capability_extraction_v1.txt']
    tracked += [p for p in (ROOT/'src/acg/releases.py', ROOT/'config/release_integration.json',
                REPORTS/'releases/delivery_keywords.json', REPORTS/'releases/delivery_mcp.json') if p.exists()]
    save(output / 'manifest.json', dict(created_at=datetime.now(timezone.utc).isoformat(),
        candidates=len(candidates), counts=dict(Counter(c['kind'] for c in candidates)),
        without_graph_assertion=sum(not c['capabilities'] for c in candidates),
        candidate_sha256=digest(output/'candidates.json'),
        inputs={str(p.relative_to(ROOT)): digest(p) for p in tracked},
        text_policy='Canonical name plus distinct source descriptions; no bodies.',
        graph_policy='All saved assertions, including unreviewed and body-backed candidates. Enriched-information condition.',
        tag_policy='Source-declared tags; verified Sun normalized keywords replace raw tag strings when a content-identity match exists, otherwise raw declarations remain. No inferred tags.'))
    print(f'Frozen {len(candidates)} candidates in {output}')


def read_snapshot(folder):
    manifest = json.loads((folder/'manifest.json').read_text())
    if digest(folder/'candidates.json') != manifest['candidate_sha256']:
        raise ValueError('Frozen candidates changed; prepare a new snapshot')
    return json.loads((folder/'candidates.json').read_text()), manifest


def bm25(query, documents):
    bags = [Counter(tokens(text)) for text in documents]
    avg = sum(sum(b.values()) for b in bags) / max(len(bags), 1)
    scores = [0.0] * len(bags)
    for term in set(tokens(query)):
        df = sum(term in bag for bag in bags)
        idf = math.log(1 + (len(bags)-df+0.5)/(df+0.5))
        for i, bag in enumerate(bags):
            tf = bag[term]
            if tf:
                scores[i] += idf * tf * 2.2 / (tf + 1.2*(0.25+0.75*sum(bag.values())/(avg or 1)))
    return scores


def graph_score(task, candidate):
    matches = set()
    for cap in candidate['capabilities']:
        if cap['id'] in task.get('capabilities', []):
            matches.add(cap['id'])
        for pair in task.get('action_objects', []):
            if pair['action'].casefold() in cap['actions'] and any(
                    pair['object'].casefold() in obj for obj in cap['objects']):
                matches.add(cap['id'])
    return len(matches)


def embedding_configuration(path):
    config = json.loads(Path(path).read_text())
    if not re.fullmatch(r'[0-9a-f]{40}', config['revision']):
        raise ValueError('Embedding model revision must be an exact 40-character commit')
    if config['backend'] != 'onnxruntime' or config['pooling'] != 'attention_mask_mean' or config['normalize'] is not True:
        raise ValueError('Only normalized attention-mask mean pooling with ONNX Runtime is implemented')
    for field in ('max_length', 'dimensions', 'batch_size', 'cpu_threads'):
        if type(config[field]) is not int or config[field] < 1:
            raise ValueError(f'Invalid embedding setting: {field}')
    for name in config['artifacts']:
        if Path(name).is_absolute() or '..' in Path(name).parts:
            raise ValueError('Model artifacts must have relative paths within the cache')
    folder = ROOT/config['cache_root']/config['model_id'].replace('/', '--')/config['revision']
    return config, folder


def verified_embedding_model(config, folder):
    path = folder/'manifest.json'
    if not path.is_file():
        raise ValueError('Embedding model is not cached; run pipeline.py evaluate fetch-embedding-model first')
    manifest = json.loads(path.read_text())
    if (manifest['model_id'], manifest['revision']) != (config['model_id'], config['revision']):
        raise ValueError('Cached embedding model identity differs from configuration')
    for name in config['artifacts']:
        if name not in manifest['artifacts'] or not (folder/name).is_file() or digest(folder/name) != manifest['artifacts'][name]['sha256']:
            raise ValueError(f'Missing or changed embedding artifact: {name}')
    return manifest


def fetch_embedding_model(config_path):
    """Explicit public download at a pinned revision; ordinary inference is offline."""
    from urllib.parse import quote
    config, folder = embedding_configuration(config_path)
    if (folder/'manifest.json').exists():
        verified_embedding_model(config, folder)
        print(f'Embedding model already cached and fingerprinted: {folder}')
        return folder
    folder.mkdir(parents=True, exist_ok=True)
    artifacts = {}
    for name in config['artifacts']:
        url = f"https://huggingface.co/{config['model_id']}/resolve/{config['revision']}/{quote(name, safe='/')}?download=true"
        target = folder/name
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_suffix(target.suffix+'.part')
        size = 0
        with urlopen(Request(url, headers={'User-Agent':'ACG-research-evaluation'}), timeout=60) as response, temporary.open('wb') as stream:
            for block in iter(lambda: response.read(1024*1024), b''):
                size += len(block)
                if size > 300*1024*1024:
                    raise ValueError('Embedding artifact exceeds the configured small-model download budget')
                stream.write(block)
        temporary.replace(target)
        artifacts[name] = dict(url=url, sha256=digest(target), bytes=size)
        print(f'Downloaded {name}: {size} bytes', flush=True)
    save(folder/'manifest.json', dict(model_id=config['model_id'], revision=config['revision'],
        fetched_at=datetime.now(timezone.utc).isoformat(), artifacts=artifacts,
        license_declaration=config.get('license_declaration'), source=config['model_card']))
    return folder


def sentence_embedding_scores(candidates, tasks, config_path):
    """Encode common text once; mean pool token states, normalize, rank by cosine."""
    from importlib.metadata import version
    from time import perf_counter
    try:
        import numpy as np
        import onnxruntime as ort
        from tokenizers import Tokenizer
    except ImportError as exc:
        raise RuntimeError('Install CPU embeddings in .venv: .venv/bin/python -m pip install -r requirements-embeddings.txt') from exc
    config, folder = embedding_configuration(config_path)
    model_manifest = verified_embedding_model(config, folder)
    runtime = {name:version(name) for name in ('numpy','onnxruntime','tokenizers')}
    documents = [candidate['name']+'\n'+'\n'.join(candidate['descriptions']) for candidate in candidates]
    texts = documents + [task['text'] for task in tasks]
    identity = dict(config=config, texts=texts, candidate_ids=[c['id'] for c in candidates],
        task_ids=[t['id'] for t in tasks], model_manifest_sha256=digest(folder/'manifest.json'),
        implementation_sha256=digest(__file__), runtime=runtime)
    fingerprint = hashlib.sha256(json.dumps(identity, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    cache = ROOT/'data/evaluation/discovery/embedding_cache'/fingerprint
    started = perf_counter()
    cache_hit = (cache/'manifest.json').is_file()
    if cache_hit:
        cached = json.loads((cache/'manifest.json').read_text())
        if digest(cache/'vectors.npz') != cached['vectors_sha256']:
            raise ValueError('Embedding vector cache changed; remove this cache entry before recomputing')
        with np.load(cache/'vectors.npz', allow_pickle=False) as archive:
            vectors = archive['vectors']
        truncations = cached['truncated_text_indices']
    else:
        pooling = json.loads((folder/'1_Pooling/config.json').read_text())
        if pooling.get('pooling_mode_mean_tokens') is not True or any(
                value for key,value in pooling.items() if key.startswith('pooling_mode_') and key != 'pooling_mode_mean_tokens'):
            raise ValueError('Pinned model pooling configuration is not mean-token-only')
        tokenizer = Tokenizer.from_file(str(folder/'tokenizer.json'))
        pad_id = tokenizer.token_to_id(config['pad_token'])
        if pad_id is None:
            raise ValueError('Configured pad token is missing from the tokenizer')
        tokenizer.enable_truncation(max_length=config['max_length'])
        tokenizer.enable_padding(pad_id=pad_id, pad_token=config['pad_token'])
        options = ort.SessionOptions()
        # Keep session logs at error level; inference explicitly uses CPU.
        ort.set_default_logger_severity(3)
        options.log_severity_level = 3
        options.intra_op_num_threads = config['cpu_threads']
        options.inter_op_num_threads = 1
        session = ort.InferenceSession(str(folder/config['model_file']), sess_options=options, providers=['CPUExecutionProvider'])
        required = {input.name for input in session.get_inputs()}
        chunks, truncations = [], []
        for start in range(0, len(texts), config['batch_size']):
            encodings = tokenizer.encode_batch(texts[start:start+config['batch_size']])
            truncations.extend(start+i for i,encoding in enumerate(encodings) if encoding.overflowing)
            arrays = {
                'input_ids':np.asarray([encoding.ids for encoding in encodings], dtype=np.int64),
                'attention_mask':np.asarray([encoding.attention_mask for encoding in encodings], dtype=np.int64),
                'token_type_ids':np.asarray([encoding.type_ids for encoding in encodings], dtype=np.int64),
            }
            if not required.issubset(arrays):
                raise ValueError('Embedding model expects unsupported inputs')
            hidden = session.run([config['output_name']], {key:arrays[key] for key in required})[0]
            mask = arrays['attention_mask'][...,None].astype(np.float32)
            pooled = (hidden*mask).sum(axis=1)/np.maximum(mask.sum(axis=1), 1e-12)
            pooled /= np.maximum(np.linalg.norm(pooled, axis=1, keepdims=True), 1e-12)
            chunks.append(pooled.astype(np.float32))
        vectors = np.concatenate(chunks, axis=0)
        cache.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(cache/'vectors.npz', vectors=vectors)
        save(cache/'manifest.json', dict(fingerprint=fingerprint, vectors_sha256=digest(cache/'vectors.npz'),
            truncated_text_indices=truncations, runtime=runtime))
    if vectors.shape != (len(texts), config['dimensions']) or not np.isfinite(vectors).all():
        raise ValueError('Unexpected embedding shape or non-finite values')
    values = vectors[len(candidates):] @ vectors[:len(candidates)].T
    scores = {task['id']:{candidate['id']:float(values[i,j]) for j,candidate in enumerate(candidates)} for i,task in enumerate(tasks)}
    metadata = dict(model_id=config['model_id'], revision=config['revision'], backend='onnxruntime',
        providers=['CPUExecutionProvider'], runtime=runtime, configuration=config,
        configuration_sha256=digest(config_path), model_manifest=model_manifest,
        cache_fingerprint=fingerprint, cache_hit=cache_hit, vector_cache_sha256=digest(cache/'vectors.npz'),
        encoding_or_cache_seconds=perf_counter()-started,
        text_policy='Canonical name plus source descriptions, identical to BM25 input; truncate at max_length including special tokens.',
        candidate_texts_truncated=sum(index < len(candidates) for index in truncations),
        query_texts_truncated=sum(index >= len(candidates) for index in truncations),
        task_text_sha256=hashlib.sha256(json.dumps([t['text'] for t in tasks]).encode()).hexdigest())
    return scores, metadata


def run(snapshot, tasks_path, task_ids=None, embedding_config=None):
    candidates, manifest = read_snapshot(snapshot)
    tasks = json.loads(tasks_path.read_text())
    if len({t['id'] for t in tasks}) != len(tasks):
        raise ValueError('Duplicate task IDs')
    if task_ids:
        unknown = set(task_ids) - {t['id'] for t in tasks}
        if unknown:
            raise ValueError(f'Unknown task IDs: {sorted(unknown)}')
        tasks = [t for t in tasks if t['id'] in task_ids]
    embedding_values, embedding_metadata = sentence_embedding_scores(candidates, tasks, embedding_config) if embedding_config else ({}, None)
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    output = REPORTS/'evaluation'/stamp
    output.mkdir(parents=True)
    rankings, judgments = [], []
    for task in tasks:
        if task['kind'] not in ('AgentSkill', 'MCPTool'):
            raise ValueError('Unknown task kind')
        pool = [c for c in candidates if c['kind'] == task['kind']]
        scores = {
            'bm25': bm25(task['text'], [c['name']+'\n'+'\n'.join(c['descriptions']) for c in pool]),
            'declared_tags': [len(set(tokens(task['text'])) & set(tokens(' '.join(c['tags'])))) for c in pool],
            'graph_manual_intent': [graph_score(task, c) for c in pool]}
        if embedding_config:
            scores['embedding_cosine'] = [embedding_values[task['id']][candidate['id']] for candidate in pool]
        for method, values in scores.items():
            ordered = sorted(zip(pool, values), key=lambda x: (-x[1], x[0]['id']))
            cutoff = embedding_metadata['configuration']['minimum_cosine'] if method == 'embedding_cosine' else 0
            for rank, (candidate, score) in enumerate(((c,s) for c,s in ordered if s > cutoff), 1):
                rankings.append(dict(task_id=task['id'], method=method, rank=rank,
                    resource_id=candidate['id'], name=candidate['name'], score=score))
        # Full track, not just pooled hits: unknown is never silently negative gold.
        for c in pool:
            judgments.append(dict(task_id=task['id'], resource_id=c['id'], name=c['name'],
                task_text=task['text'], description='\n'.join(c['descriptions']),
                source_urls='\n'.join(c['sources']),
                grade='', status='pending', reviewer='', evidence='', rationale=''))
    write_csv(output/'rankings.csv', ['task_id','method','rank','resource_id','name','score'], rankings)
    write_csv(output/'judgments_template.csv',
              ['task_id','task_text','resource_id','name','description','source_urls',
               'grade','status','reviewer','evidence','rationale'], judgments)
    save(output/'tasks.json', tasks)
    save(output/'manifest.json', dict(snapshot=str(snapshot.resolve()),
        snapshot_manifest_sha256=digest(snapshot/'manifest.json'),
        candidate_sha256=manifest['candidate_sha256'], tasks_sha256=digest(output/'tasks.json'),
        rankings_sha256=digest(output/'rankings.csv'), implementation_sha256=digest(__file__),
        tasks=len(tasks), methods=list(scores) if tasks else [],
        embedding=embedding_metadata,
        judgment_status='pending; no semantic metrics computed',
        comparison='BM25 common-text versus enriched graph with manual intent; not a controlled same-information study'))
    # One navigation file; immutable run artifacts remain in their own folders.
    index_path = REPORTS/'evaluation/current.json'
    index = json.loads(index_path.read_text()) if index_path.exists() else {}
    key = '|'.join(sorted(task_ids)) if task_ids else 'development-all'
    index[key] = dict(directory=str(output.relative_to(ROOT)), tasks=len(tasks),
                      snapshot=str(snapshot.resolve()), judgment_status='pending')
    temp = index_path.with_suffix('.json.part')
    save(temp, index)
    temp.replace(index_path)
    print(f'Discovery rankings and blank human judgments: {output}')
    return output


def score(run_folder, judgments_path, reference_kind='assistant-proposal'):
    """Score explicit reference labels; automatic proposals never become human gold."""
    run_folder, judgments_path = Path(run_folder), Path(judgments_path)
    if reference_kind not in ('assistant-proposal', 'human'):
        raise ValueError('Unknown reference kind')
    manifest = json.loads((run_folder/'manifest.json').read_text())
    for file, key in [('tasks.json','tasks_sha256'), ('rankings.csv','rankings_sha256')]:
        if digest(run_folder/file) != manifest[key]:
            raise ValueError(f'Run artifact changed: {file}')
    snapshot = Path(manifest['snapshot'])
    if digest(snapshot/'manifest.json') != manifest['snapshot_manifest_sha256']:
        raise ValueError('Snapshot manifest changed')
    candidates, _ = read_snapshot(snapshot)
    tasks = json.loads((run_folder/'tasks.json').read_text())
    expected = {(t['id'], c['id']) for t in tasks for c in candidates if c['kind']==t['kind']}
    by_id = {candidate['id']: candidate for candidate in candidates}
    reference = dict(kind=reference_kind, human_reviewed=reference_kind == 'human')
    automatic = reference_kind == 'assistant-proposal'
    if automatic:
        provenance_path = judgments_path.parent/'manifest.json'
        if not provenance_path.is_file():
            raise ValueError('Assistant proposals require an adjacent provenance manifest.json')
        provenance = json.loads(provenance_path.read_text())
        if provenance.get('proposal_csv_sha256') != digest(judgments_path):
            raise ValueError('Proposal CSV differs from its recorded provenance hash')
        if provenance.get('snapshot_manifest_sha256') != manifest['snapshot_manifest_sha256']:
            raise ValueError('Proposal provenance refers to a different candidate snapshot')
        inputs = provenance.get('input_hashes', {})
        origin = ROOT/provenance['run_directory']
        for name in ('manifest.json', 'tasks.json'):
            actual = origin/name
            recorded = inputs.get(str(actual.resolve().relative_to(ROOT)))
            if recorded != digest(actual):
                raise ValueError(f'Proposal provenance does not match its original run: {name}')
        if digest(origin/'tasks.json') != digest(run_folder/'tasks.json'):
            raise ValueError('Reference task definitions differ; labels cannot be reused for these tasks')
        if not provenance.get('author') or not provenance.get('creation_method'):
            raise ValueError('Proposal provenance needs an author and creation method')
        reference.update(author=provenance['author'], creation_method=provenance['creation_method'],
            origin_run_directory=provenance['run_directory'],
            evidence_scope=provenance.get('evidence_scope'), provenance_sha256=digest(provenance_path),
            validity='Exploratory agreement with unreviewed assistant labels; not independently established relevance.')
    with judgments_path.open(newline='') as stream:
        rows = list(csv.DictReader(stream))
    labels_by_pair = {}
    for row in rows:
        key = (row['task_id'], row['resource_id'])
        if key in labels_by_pair or key not in expected:
            raise ValueError('Duplicate/unknown judgment')
        if automatic:
            required = ('proposed_grade', 'proposed_evidence_quote', 'proposal_rationale', 'proposal_author', 'source_urls')
            if row.get('proposed_grade') not in ('0','1','2') or not all(row.get(field, '').strip() for field in required):
                raise ValueError('Each automatic reference needs grade 0/1/2, frozen evidence, source URLs, rationale and author')
            candidate = by_id[row['resource_id']]
            if row['proposed_evidence_quote'] not in '\n'.join(candidate['descriptions']):
                raise ValueError('Proposal evidence is not an exact quote from the frozen descriptions')
            if not set(row['source_urls'].splitlines()).issubset(set(candidate['sources'])):
                raise ValueError('Proposal source URLs are not recorded in the frozen candidate')
            grade = row['proposed_grade']
        else:
            if row.get('status') != 'adjudicated' or row.get('grade') not in ('0','1','2') or not all(
                    row.get(field, '').strip() for field in ('reviewer','evidence','rationale')):
                raise ValueError('Human references need adjudicated status, grade 0/1/2, reviewer, evidence and rationale')
            grade = row['grade']
        labels_by_pair[key] = int(grade)
    if set(labels_by_pair) != expected:
        raise ValueError('Incomplete reference: all candidates in each selected task track need explicit labels; unknown is not negative')
    with (run_folder/'rankings.csv').open(newline='') as stream:
        ranks = list(csv.DictReader(stream))
    results = []
    for task in tasks:
        original = {eid:g for (tid,eid),g in labels_by_pair.items() if tid==task['id']}
        # Report both interpretations of partial relevance instead of requiring a manual scope decision.
        for threshold in ((1,2) if automatic else (1,)):
            labels = {eid:g if g >= threshold else 0 for eid,g in original.items()}
            positives = sum(g>0 for g in labels.values())
            ideal = sorted(labels.values(), reverse=True)
            for method in manifest['methods']:
                ranked = sorted((r for r in ranks if r['task_id']==task['id'] and r['method']==method), key=lambda r:int(r['rank']))
                grades = [labels[r['resource_id']] for r in ranked]
                rr = next((1/i for i,g in enumerate(grades,1) if g>0), 0.0)
                for k in (1,3,5):
                    hits = sum(g>0 for g in grades[:k])
                    dcg = sum((2**g-1)/math.log2(i+2) for i,g in enumerate(grades[:k]))
                    idcg = sum((2**g-1)/math.log2(i+2) for i,g in enumerate(ideal[:k]))
                    results.append(dict(task_id=task['id'], split=task['split'], method=method,
                        reference_kind=reference_kind,
                        relevance_policy='partial_or_direct' if threshold == 1 else 'direct_only',
                        k=k, positives=positives, precision=hits/k,
                        recall=hits/positives if positives else None, success=int(hits>0),
                        reciprocal_rank=rr if positives else None, ndcg=dcg/idcg if idcg else None))
    filename = 'metrics.assistant-proposal.json' if automatic else 'metrics.json'
    destination = run_folder/filename
    save(destination, dict(judgments_sha256=digest(judgments_path), reference=reference,
        run_manifest_sha256=digest(run_folder/'manifest.json'), scorer_sha256=digest(__file__),
        comparison=manifest.get('comparison'), rows=results,
        note='Per-task retrieval metrics; null recall/MRR/nDCG for zero-positive tasks. Automatic labels are unreviewed; no native benchmark or agent execution score.'))
    write_csv(destination.with_suffix('.csv'), list(results[0]) if results else [], results)
    index_path = REPORTS/'evaluation/current.json'
    if index_path.exists():
        index = json.loads(index_path.read_text())
        for entry in index.values():
            if (ROOT/entry['directory']).resolve() == run_folder.resolve():
                entry['scoring'] = dict(reference_kind=reference_kind,
                    metrics=str(destination.resolve().relative_to(ROOT)),
                    status='exploratory_unreviewed' if automatic else 'human_adjudicated')
        temp = index_path.with_suffix('.json.part')
        save(temp, index)
        temp.replace(index_path)
    print(f'{"Exploratory assistant-reference" if automatic else "Human-reference"} discovery metrics: {destination}')
    return destination


def fetch_upstreams():
    """Pin public inventories; download only metadata, never launch tools or tasks."""
    folder = REPORTS/'evaluation/upstreams'
    folder.mkdir(parents=True, exist_ok=True)

    def fetch(url):
        with urlopen(Request(url, headers={'User-Agent':'ACG-research-evaluation'}), timeout=60) as response:
            return response.read()

    for framework, repo in REPOS.items():
        commit = json.loads(fetch(f'https://api.github.com/repos/{repo}/commits/main'))['sha']
        dest = folder/framework/commit
        dest.mkdir(parents=True, exist_ok=True)
        tree = json.loads(fetch(f'https://api.github.com/repos/{repo}/git/trees/{commit}?recursive=1'))
        if tree.get('truncated'):
            raise ValueError('Truncated upstream tree; cannot claim complete inventory')
        paths = {r['path']:r for r in tree['tree'] if r['type']=='blob'}
        selected = ['README.md','LICENSE']
        if framework == 'skillsbench':
            task_paths = sorted(p for p in paths if p.startswith('tasks/') and p.endswith('/task.md'))
            resources = sorted(p for p in paths if p.startswith('tasks/') and '/environment/skills/' in p and p.endswith('/SKILL.md'))
            selected += ['tasks/offer-letter-generator/task.md']
        else:
            task_paths = []
            resources = []
            selected += ['services/agent-environment/src/agent_environment/mcp_server_template.json']
        artifacts = {}
        for path in selected:
            if path not in paths:
                continue
            data = fetch(f'https://raw.githubusercontent.com/{repo}/{commit}/{path}')
            target = dest/path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            artifacts[path] = dict(url=f'https://github.com/{repo}/blob/{commit}/{path}', sha256=digest(target))
        if framework == 'mcp-atlas':
            template = json.loads((dest/selected[-1]).read_text())
            resources = [dict(id=name, declaration=value) for name,value in sorted(template['mcpServers'].items())]
        save(dest/'inventory.json', dict(tasks=task_paths, resources=resources))
        save(dest/'manifest.json', dict(repository=repo, commit=commit,
            fetched_at=datetime.now(timezone.utc).isoformat(), artifacts=artifacts,
            inventory_sha256=digest(dest/'inventory.json'), execution_status='not_run',
            identity_mapping_status='unverified; path/name similarity is not equivalence'))
        worksheet = dest/'identity_review.csv'
        if not worksheet.exists():
            write_csv(worksheet, ['upstream_resource','local_id','status','evidence','reviewer'],
                [dict(upstream_resource=r if isinstance(r,str) else r['id'], local_id='',
                      status='pending', evidence='', reviewer='') for r in resources])
        print(f'{framework}: {commit}; {len(task_paths)} task paths; {len(resources)} resource declarations; {dest}')
