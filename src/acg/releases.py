"""Verified Sun release caches and bounded, source-backed canonical integration."""
import hashlib
import json
import shutil
import zipfile
from pathlib import Path
from urllib.request import Request, urlopen

from .paths import ROOT, IMPORTS, REPORTS

SOURCES = {
    'keywords': ('gitskills-keywords-v1', 'a605f010dcaf094381a6a41a9b7b9e8cb50826095fcdda45a1f96a261a937b0f'),
    'mcp': ('mcp-registry-tools-v1', '08910a1cb6c9ac434317950ab0bb9ad110996d650eba1365415861cc5c550ddd'),
}
BASE = 'https://github.com/isaactychique/Agent_Capability_Graph/releases/'
POLICY = ROOT/'config/release_integration.json'


def digest(path):
    value = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(4*1024*1024), b''):
            value.update(chunk)
    return value.hexdigest()


def save(path, value):
    from .llm_extraction import atomic_text
    atomic_text(path, json.dumps(value, ensure_ascii=False, indent=2)+'\n')


def delivery(kind, download=False):
    """Verify the complete ZIP; extract only Parquet tables and control files."""
    tag, expected = SOURCES[kind]
    cache = IMPORTS/'sun_releases'/tag
    archive = cache/(tag+'.zip')
    url = BASE+'download/'+tag+'/'+archive.name
    if not archive.exists():
        if not download:
            return None
        cache.mkdir(parents=True, exist_ok=True)
        temporary = archive.with_suffix('.zip.part')
        with urlopen(Request(url, headers={'User-Agent': 'ACG-release-import'}), timeout=60) as response, temporary.open('wb') as stream:
            shutil.copyfileobj(response, stream, 4*1024*1024)
        if digest(temporary) != expected:
            raise ValueError('Release archive checksum mismatch: '+tag)
        temporary.replace(archive)
    if digest(archive) != expected:
        raise ValueError('Release archive checksum mismatch: '+tag)
    folder = cache/'tables'
    folder.mkdir(exist_ok=True)
    with zipfile.ZipFile(archive) as source:
        manifest_bytes = source.read(tag+'/manifest.json')
        manifest = json.loads(manifest_bytes)
        checks = {line.split(maxsplit=1)[1].lstrip('*'): line.split()[0]
                  for line in source.read(tag+'/SHA256SUMS').decode().splitlines() if line.strip()}
        if hashlib.sha256(manifest_bytes).hexdigest() != checks.get('manifest.json'):
            raise ValueError('Release manifest checksum mismatch')
        names = ['manifest.json', 'SHA256SUMS']+[name for name in manifest['assets']
                 if name.endswith(('.parquet', '.json'))]
        for name in names:
            if Path(name).name != name or name in ('.', '..'):
                raise ValueError('Unexpected release asset name')
            target = folder/name
            expected_asset = manifest['assets'].get(name, {}).get('sha256', checks.get(name))
            if target.is_file() and expected_asset and digest(target) == expected_asset:
                continue
            info = source.getinfo(tag+'/'+name)
            if info.file_size > 1024**3:
                raise ValueError('Release table exceeds the per-file extraction budget')
            temporary = target.with_suffix(target.suffix+'.part')
            with source.open(info) as inp, temporary.open('wb') as out:
                shutil.copyfileobj(inp, out, 4*1024*1024)
            if expected_asset and digest(temporary) != expected_asset:
                raise ValueError('Release table checksum mismatch: '+name)
            temporary.replace(target)
    info = dict(tag=tag, release_url=BASE+'tag/'+tag, archive_url=url, archive_sha256=expected,
                manifest_sha256=digest(folder/'manifest.json'), manifest=manifest,
                cache=str(folder.relative_to(ROOT)), extracted_assets=names,
                policy='Pinned complete ZIP and per-table checksums verified; CSV duplicates remain in the archive. No source instructions or business tools executed.')
    report = REPORTS/'releases'/('delivery_'+kind+'.json')
    save(report, info)
    return folder, info


def collect():
    for kind in SOURCES:
        result = delivery(kind, download=True)
        print(f'Verified {result[1]["tag"]}: {result[0]}', flush=True)


def import_keywords(db):
    """Join cleaned tags only through existing content-verified release matches."""
    db.execute('''CREATE TABLE release_keyword(entity_id TEXT REFERENCES entity(canonical_id),
        file_sha TEXT, keyword TEXT, scopes_json TEXT, evidence_count INTEGER, rule_version TEXT,
        PRIMARY KEY(entity_id,file_sha,keyword))''')
    source = delivery('keywords')
    if source is None:
        return
    folder, info = source
    from .gitskills_release import REVISION
    release = json.loads(db.execute("SELECT value_json FROM metadata WHERE key='gitskills_release'").fetchone()[0])
    manifest = info['manifest']
    if (manifest.get('input_dataset_revision') != REVISION or
            manifest.get('input_manifest_sha256') != release.get('manifest_sha256')):
        raise ValueError('Keyword release does not match the verified metadata release')
    import duckdb
    with duckdb.connect() as query:
        query.execute("SET threads=2; SET memory_limit='512MB'")
        query.execute('CREATE TABLE matched(entity_id VARCHAR,file_sha VARCHAR)')
        matches = db.execute('SELECT DISTINCT entity_id,file_sha FROM release_match').fetchall()
        if matches:
            query.executemany('INSERT INTO matched VALUES (?,?)', matches)
        rows = query.execute('''SELECT DISTINCT m.entity_id,k.file_sha,k.keyword,k.scopes_json,
            k.evidence_count,k.rule_version FROM read_parquet(?) k JOIN matched m USING(file_sha)
            ORDER BY m.entity_id,k.file_sha,k.keyword''', [str(folder/'content_keywords.parquet')]).fetchall()
    db.executemany('INSERT INTO release_keyword VALUES(?,?,?,?,?,?)', rows)
    info = {k: v for k, v in info.items() if k != 'manifest'} | dict(
        matched_skills=len({r[0] for r in rows}), keyword_associations=len(rows),
        unique_keywords=len({r[2] for r in rows}), rule_version=manifest['version'],
        identity_policy='Verified repository/path/content match, then exact file_sha; never names.')
    db.execute('INSERT INTO metadata VALUES(?,?)', ('sun_keywords', json.dumps(info)))
    save(REPORTS/'releases/keywords_import.json', info)


def project_keywords(graph, db):
    from rdflib import Namespace, RDF, URIRef, Literal
    from .rdf.registry import ACG, SCHEMA, add_source
    PROV = Namespace('http://www.w3.org/ns/prov#')
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='release_keyword'").fetchone():
        return
    row = db.execute("SELECT value_json FROM metadata WHERE key='sun_keywords'").fetchone()
    if not row:
        return
    info = json.loads(row[0])
    source = add_source(graph, info['archive_url']+'#content_keywords.parquet', info['rule_version'])
    rules = add_source(graph, info['archive_url']+'#rules.json', info['rule_version'])
    archive = add_source(graph, info['archive_url'])
    graph.add((archive, ACG.checksumSha256, Literal(SOURCES['keywords'][1])))
    graph.add((source, PROV.wasDerivedFrom, archive))
    graph.add((rules, PROV.wasDerivedFrom, archive))
    for entity, blob, keyword, scopes, count, version in db.execute('SELECT * FROM release_keyword'):
        subject = URIRef(entity)
        graph.add((subject, SCHEMA.keywords, Literal(keyword)))
        key = hashlib.sha256(json.dumps([entity, blob, keyword, version]).encode()).hexdigest()
        observation = URIRef('urn:acg:normalized-keyword:'+key)
        graph.add((observation, RDF.type, ACG.MetadataObservation))
        for pred, value in [(ACG.observesEntity, subject), (ACG.reviewedSource, source),
                            (ACG.observedProperty, SCHEMA.keywords), (ACG.observationStatus, ACG.present),
                            (PROV.wasDerivedFrom, rules)]:
            graph.add((observation, pred, value))
        graph.add((observation, ACG.observedFieldName, Literal('normalized_keyword')))
        graph.add((observation, ACG.hasObservedValue, Literal(keyword)))
        graph.add((observation, PROV.value, Literal(json.dumps(dict(file_sha=blob, scopes=json.loads(scopes),
            evidence_count=count, rule_version=version)), datatype=RDF.JSON)))


def mcp_records(servers, tools, curated, manifest, selection):
    """Keep complete observed inventories, enrich known identities, add a bounded lot."""
    source = delivery('mcp')
    if source is None:
        return [], [], None
    import duckdb
    from .database import reconcile, repo_key
    folder, info = source
    policy = json.loads(POLICY.read_text())
    limit = policy['mcp_new_server_limit']
    if type(limit) is not int or not 0 <= limit <= 1000:
        raise ValueError('MCP new-server limit must be an integer in 0..1000')
    entities, mapping, _ = reconcile(curated, servers, tools, [], manifest, selection)
    original = {key for key, row in entities.items() if row['kind']=='MCPServer' and row['in_sample']}
    names, packages = set(), set()
    for row in servers:
        if mapping[('registry', row['server_id'])] in original:
            repo = repo_key(row.get('repository_url'))
            names.add((repo, row['name'].casefold()))
            packages.update((repo, p['identifier']) for p in row.get('package_identifier') or [] if p.get('identifier'))
    for row in curated:
        if row['type']=='MCPServer':
            fields = {v['field']: v['value'] for v in row['fields']}
            names.add((repo_key(fields.get('repository')), fields['name'].casefold()))
    with duckdb.connect() as query:
        query.execute("SET threads=2; SET memory_limit='512MB'")
        for table in ('servers','tools','collection_results','packages','targets'):
            path = str(folder/(table+'.parquet')).replace("'", "''")
            query.execute(f"CREATE VIEW {table} AS SELECT * FROM read_parquet('{path}')")
        query.execute('''CREATE VIEW complete_tools AS SELECT t.* FROM tools t
            JOIN collection_results r ON t.target_id=r.target_id AND t.attempt_id=r.attempt_id
            AND t.server_id=r.server_id WHERE r.status='success' AND r.pagination_complete=true
            AND t.pagination_complete=true''')
        query.execute('''CREATE VIEW eligible AS SELECT s.server_id,s.name,s.repository_url
            FROM servers s JOIN complete_tools t USING(server_id)
            WHERE s.status='active' AND s.is_latest=true GROUP BY ALL
            HAVING count(*)>0 AND bool_and(coalesce(length(trim(t.tool_name))>0
              AND length(trim(coalesce(t.description,'')))>0 AND t.flags_json='[]'
              AND json_type(try_cast(t.input_schema_json AS JSON))='OBJECT',false))''')
        package_map = {}
        for sid, kind, identifier in query.execute('SELECT server_id,registry_type,identifier FROM packages').fetchall():
            package_map.setdefault(sid, []).append(dict(registry=kind, identifier=identifier))
        eligible = query.execute('SELECT * FROM eligible').fetchall()
        existing, additional = [], []
        for sid, name, repo in eligible:
            known = (repo_key(repo), name.casefold()) in names or any(
                (repo_key(repo), p['identifier']) in packages for p in package_map.get(sid, []))
            (existing if known else additional).append((sid, name, repo))
        additional.sort(key=lambda row: (hashlib.sha256(row[1].encode()).hexdigest(), row[0]))
        extra_servers, new_keys, chosen = [], set(), []

        def server_record(sid):
            record = query.execute('SELECT * FROM servers WHERE server_id=?', [sid])
            raw = dict(zip([col[0] for col in record.description], record.fetchone()))
            transports = [row[0] for row in query.execute('SELECT DISTINCT transport FROM targets WHERE server_id=? AND transport IS NOT NULL', [sid]).fetchall()]
            return dict(server_id='sun_'+sid, name=raw['name'], description=raw['description'] or raw['title'],
                version=raw['registry_version'], repository_url=raw['repository_url'],
                package_identifier=package_map.get(sid, []), transport=transports, is_latest=raw['is_latest'],
                source_url=info['archive_url']+'#servers/'+sid, source_revision=info['manifest_sha256'],
                disposition='accepted', release_tag=info['tag'], release_server_id=sid,
                source_name='Sun: MCP registry tools release', raw_release_record=raw)

        for sid, name, repo in sorted(existing)+(additional if limit else []):
            candidate = server_record(sid)
            tentative = extra_servers+[candidate]
            merged, aliases, _ = reconcile(curated, servers+tentative, tools, [], manifest, selection)
            canonical = aliases[('registry', candidate['server_id'])]
            if canonical not in original and canonical not in new_keys and len(new_keys)>=limit:
                continue
            extra_servers.append(candidate)
            chosen.append((sid, name, canonical))
            if canonical not in original:
                new_keys.add(canonical)
            # Existing compatible profiles were handled first; do not materialize
            # the entire public catalogue just to populate the bounded graph.
            if len(new_keys)>=limit and (sid,name,repo) not in existing:
                break
        query.execute('CREATE TABLE chosen(server_id VARCHAR)')
        if chosen:
            query.executemany('INSERT INTO chosen VALUES(?)', [(sid,) for sid,_,_ in chosen])
        result = query.execute('SELECT t.* FROM complete_tools t JOIN chosen c USING(server_id) ORDER BY t.server_id,t.tool_name,t.tool_id')
        columns = [col[0] for col in result.description]
        extra_tools = []
        for values in result.fetchall():
            raw = dict(zip(columns, values))
            schema = json.loads(raw['input_schema_json'])
            annotations = json.loads(raw['annotations_json']) if raw['annotations_json'] else {}
            extra_tools.append(dict(tool_id='sun_'+raw['tool_id'], server_id='sun_'+raw['server_id'],
                name=raw['tool_name'], description=raw['description'], disposition='accepted',
                input_schema=schema, output_schema=json.loads(raw['output_schema_json']) if raw['output_schema_json'] else None,
                schema_format='JSON Schema', required_parameters=schema.get('required', []),
                read_only_hint=annotations.get('readOnlyHint') if isinstance(annotations,dict) else None,
                tool_annotations=annotations, source_url=info['archive_url']+'#tools/'+raw['tool_id'],
                source_revision=info['manifest_sha256'], collected_at=raw['collected_at'],
                evidence_type='observed_tools_list', release_tag=info['tag'], raw_release_record=raw))
    info = {k: v for k,v in info.items() if k != 'manifest'} | dict(
        policy=policy, eligible_registrations=len(eligible), existing_registration_matches=len(existing),
        selected_registrations=len(chosen), additional_canonical_servers=len(new_keys),
        selected_tool_declarations=len(extra_tools),
        selected=[dict(release_server_id=sid, registry_name=name, canonical_id=canonical) for sid,name,canonical in chosen],
        runtime_scope='Recorded tools/list only. Registry software version is not verified by the handshake; no business calls or authenticated completeness claim.')
    save(REPORTS/'releases/mcp_import.json', info)
    return extra_servers, extra_tools, info
