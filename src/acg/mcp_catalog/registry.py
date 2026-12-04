"""Verify the existing latest-only cursor chain and normalize without refetching."""
import json
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
import duckdb
from .common import canonical, digest, identity, now, save, VERSION
from .targets import target


def normalize(source, output):
    source, output = Path(source), Path(output)
    output.mkdir(parents=True, exist_ok=False)
    summary = json.loads((source/'summary.json').read_text())
    db = duckdb.connect(str(output/'catalog.duckdb'))
    schemas = {
        'servers': 'server_id VARCHAR,name VARCHAR,registry_version VARCHAR,status VARCHAR,is_latest BOOLEAN,description VARCHAR,title VARCHAR,repository_url VARCHAR,package_count BIGINT,remote_count BIGINT,source_page VARCHAR,source_row BIGINT,raw_response_json VARCHAR',
        'packages': 'target_id VARCHAR,server_id VARCHAR,package_index BIGINT,registry_type VARCHAR,identifier VARCHAR,package_version VARCHAR,transport VARCHAR,raw_package_json VARCHAR',
        'remotes': 'target_id VARCHAR,server_id VARCHAR,remote_index BIGINT,transport VARCHAR,url VARCHAR,raw_remote_json VARCHAR',
        'targets': 'target_id VARCHAR,server_id VARCHAR,name VARCHAR,registry_version VARCHAR,source_kind VARCHAR,source_index BIGINT,transport VARCHAR,url VARCHAR,connection_id VARCHAR,initial_status VARCHAR,initial_reason VARCHAR',
        'source_pages': 'page VARCHAR,sha256 VARCHAR,bytes BIGINT,row_count BIGINT,request_url VARCHAR,next_cursor VARCHAR',
    }
    streams = {}
    for name in schemas:
        streams[name] = (output/(name+'.jsonl')).open('w',encoding='utf-8')
    def emit(table, row):
        streams[table].write(canonical(row)+'\n')
    next_cursor = None
    seen_cursors, names = set(), set()
    files = sorted(source.glob('page-*.json'))
    total = 0
    for index,path in enumerate(files):
        if path.name != f'page-{index:04}.json':
            raise ValueError('Noncontiguous page sequence')
        snapshot = json.loads(path.read_text());data=snapshot['data']
        query = parse_qs(urlsplit(snapshot['url']).query)
        if query.get('version') != ['latest'] or query.get('updated_since') or query.get('include_deleted',['false']) != ['false']:
            raise ValueError('Unexpected snapshot filter')
        if query.get('cursor',[None])[0] != next_cursor:
            raise ValueError('Broken page cursor chain')
        entries=data['servers']
        if data['metadata']['count']!=len(entries):
            raise ValueError('Page count mismatch')
        next_cursor=data['metadata'].get('nextCursor')
        if next_cursor:
            if next_cursor in seen_cursors:raise ValueError('Repeated cursor')
            seen_cursors.add(next_cursor)
        elif index != len(files)-1:raise ValueError('Data after terminal page')
        emit('source_pages',dict(page=path.name,sha256=digest(path),bytes=path.stat().st_size,row_count=len(entries),request_url=snapshot['url'],next_cursor=next_cursor))
        for offset,response in enumerate(entries):
            server=response['server'];meta=response.get('_meta',{}).get('io.modelcontextprotocol.registry/official',{})
            name,version=server['name'],server['version']
            if name in names:raise ValueError('Duplicate name in latest snapshot')
            names.add(name);sid=identity(name,version)
            if meta.get('isLatest') is not True:raise ValueError('Nonlatest record')
            packages=server.get('packages') or [];remotes=server.get('remotes') or []
            emit('servers',dict(server_id=sid,name=name,registry_version=version,status=meta.get('status'),is_latest=meta.get('isLatest'),description=server.get('description'),title=server.get('title'),repository_url=(server.get('repository') or {}).get('url'),package_count=len(packages),remote_count=len(remotes),source_page=path.name,source_row=offset,raw_response_json=canonical(response)))
            for kind,items in [('package',packages),('remote',remotes)]:
                for ix,item in enumerate(items):
                    t=target(sid,name,version,kind,ix,item);emit('targets',t)
                    if kind=='package':
                        emit('packages',dict(target_id=t['target_id'],server_id=sid,package_index=ix,registry_type=item.get('registryType'),identifier=item.get('identifier'),package_version=item.get('version'),transport=(item.get('transport') or {}).get('type'),raw_package_json=canonical(item)))
                    else:
                        emit('remotes',dict(target_id=t['target_id'],server_id=sid,remote_index=ix,transport=item.get('type'),url=item.get('url'),raw_remote_json=canonical(item)))
            if not packages and not remotes:emit('targets',target(sid,name,version,'none',0,{}))
        total+=len(entries)
    for stream in streams.values():stream.close()
    if next_cursor is not None or len(files)!=summary['pages'] or total!=summary['rows'] or len(names)!=summary['distinct_names']:
        raise ValueError('Snapshot totals or terminal cursor mismatch')
    counts={}
    for name,schema in schemas.items():
        db.execute(f'CREATE TABLE {name}({schema})')
        if (output/(name+'.jsonl')).stat().st_size:
            db.execute(f'INSERT INTO {name} BY NAME SELECT * FROM read_json(?,format=\'newline_delimited\',auto_detect=true,maximum_object_size=16777216)',[str(output/(name+'.jsonl'))])
        counts[name]=db.execute('SELECT count(*) FROM '+name).fetchone()[0]
    checks={
        'target_identity_unique': 'SELECT count(*)-count(DISTINCT target_id) FROM targets',
        'server_identity_unique': 'SELECT count(*)-count(DISTINCT server_id) FROM servers',
        'target_server_orphans': 'SELECT count(*) FROM targets ANTI JOIN servers USING(server_id)',
        'servers_without_targets': 'SELECT count(*) FROM servers ANTI JOIN targets USING(server_id)',
        'package_target_orphans': 'SELECT count(*) FROM packages ANTI JOIN targets USING(target_id)',
        'remote_target_orphans': 'SELECT count(*) FROM remotes ANTI JOIN targets USING(target_id)',
    }
    validation={k:db.execute(q).fetchone()[0] for k,q in checks.items()}
    if any(validation.values()):raise ValueError(validation)
    db.close()
    save(output/'registry_manifest.json',dict(version=VERSION,normalized_at=now(),snapshot=summary,counts=counts,validation=validation,summary_sha256=digest(source/'summary.json'),openapi_sha256=digest(source/'openapi.json'),source_pages_sha256=digest(output/'source_pages.jsonl'),scope='Saved latest-only snapshot, default excludes deleted; not all historical versions or the MCP ecosystem'))
    print(canonical(dict(counts=counts,validation=validation)),flush=True)
