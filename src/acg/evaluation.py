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
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')


def write_csv(path, fields, rows):
    with path.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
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
                # Preserve comma-containing declarations until Lin's cleaning rules arrive.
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
    save(output / 'manifest.json', dict(created_at=datetime.now(timezone.utc).isoformat(),
        candidates=len(candidates), counts=dict(Counter(c['kind'] for c in candidates)),
        without_graph_assertion=sum(not c['capabilities'] for c in candidates),
        candidate_sha256=digest(output/'candidates.json'),
        inputs={str(p.relative_to(ROOT)): digest(p) for p in tracked},
        text_policy='Canonical name plus distinct source descriptions; no bodies.',
        graph_policy='All saved assertions, including unreviewed and body-backed candidates. Enriched-information condition.',
        tag_policy='Declared tags, Unicode tokenization; no comma cleaning or inferred tags.'))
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


def run(snapshot, tasks_path, task_ids=None):
    candidates, manifest = read_snapshot(snapshot)
    tasks = json.loads(tasks_path.read_text())
    if len({t['id'] for t in tasks}) != len(tasks):
        raise ValueError('Duplicate task IDs')
    if task_ids:
        unknown = set(task_ids) - {t['id'] for t in tasks}
        if unknown:
            raise ValueError(f'Unknown task IDs: {sorted(unknown)}')
        tasks = [t for t in tasks if t['id'] in task_ids]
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
        for method, values in scores.items():
            ordered = sorted(zip(pool, values), key=lambda x: (-x[1], x[0]['id']))
            for rank, (candidate, score) in enumerate(((c,s) for c,s in ordered if s > 0), 1):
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


def score(run_folder, judgments_path):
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
    with judgments_path.open(newline='') as stream:
        rows = list(csv.DictReader(stream))
    gold = {}
    for row in rows:
        key = (row['task_id'], row['resource_id'])
        if key in gold or key not in expected:
            raise ValueError('Duplicate/unknown judgment')
        if row['status'] != 'adjudicated' or row['grade'] not in ('0','1','2') or not all(
                row[field].strip() for field in ('reviewer','evidence','rationale')):
            raise ValueError('All judgments need adjudicated status, grade 0/1/2, reviewer, evidence and rationale')
        gold[key] = int(row['grade'])
    if set(gold) != expected:
        raise ValueError('Incomplete gold: all candidates in each task track must be judged')
    with (run_folder/'rankings.csv').open(newline='') as stream:
        ranks = list(csv.DictReader(stream))
    results = []
    for task in tasks:
        labels = {eid:g for (tid,eid),g in gold.items() if tid==task['id']}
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
                    k=k, positives=positives, precision=hits/k,
                    recall=hits/positives if positives else None, success=int(hits>0),
                    reciprocal_rank=rr if positives else None, ndcg=dcg/idcg if idcg else None))
    save(run_folder/'metrics.json', dict(judgments_sha256=digest(judgments_path),
        rows=results, note='Per-task metrics; null recall/MRR/nDCG for zero-positive tasks. No external execution score.'))
    print(f'Human-judged discovery metrics: {run_folder / "metrics.json"}')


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
