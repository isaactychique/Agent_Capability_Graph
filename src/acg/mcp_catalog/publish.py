"""Local export only. Never writes to a remote service or executes a package."""
import collections
import json
import tempfile
from functools import lru_cache
from pathlib import Path
import duckdb
from .common import canonical,digest,identity,now,save,VERSION,run_lock
from .privacy import scrub_row
from .packages import readiness


def export(run, output):
    with run_lock(run,shared=True):
        return _export(run,output)


def _export(run, output):
    run,output=Path(run),Path(output)
    output.mkdir(parents=True,exist_ok=False)
    db=duckdb.connect(str(run/'catalog.duckdb'),read_only=True)
    def records(query):
        c=db.execute(query);names=[x[0] for x in c.description]
        return [dict(zip(names,row)) for row in c.fetchall()]
    targets=records('SELECT * FROM targets ORDER BY target_id')
    observation={p.stem:p for p in (run/'observations').glob('*.json')}
    @lru_cache(maxsize=32)
    def load_observation(cid):
        return json.loads(observation[cid].read_text()) if cid in observation else None
    # Exports are snapshots: stop collection or use the completed checkpoint before
    # publishing; each observation write is atomic, so live previews stay readable.
    result_stream=(output/'collection_results.jsonl').open('w');tool_stream=(output/'tools.jsonl').open('w')
    tool_count=0;observed_tool_count=0;statuses=collections.Counter();reasons=collections.Counter()
    field_counts=collections.Counter();server_status=collections.defaultdict(collections.Counter)
    for t in targets:
        o=load_observation(t['connection_id'])
        result=dict(target_id=t['target_id'],server_id=t['server_id'],connection_id=t['connection_id'],
                    status=o['status'] if o else t['initial_status'],reason=o['reason'] if o else t['initial_reason'],
                    attempt_id=o['attempt_id'] if o else None,started_at=o['started_at'] if o else None,finished_at=o['finished_at'] if o else None,
                    method=o['method'] if o else None,pagination_complete=o['pagination_complete'] if o else False,
                    page_count=len(o['pages']) if o else 0,tool_count=0,registry_software_version_verified=False)
        if o:
            for page in o['pages']:
                tools=page['raw_result'].get('tools',[])
                if not isinstance(tools,list):continue
                for ix,tool in enumerate(tools):
                    value=tool if isinstance(tool,dict) else {}
                    flags=[]
                    if not isinstance(tool,dict):flags.append('non_object_tool')
                    if not isinstance(value.get('name'),str):flags.append('invalid_or_missing_name')
                    if not isinstance(value.get('inputSchema'),dict):flags.append('invalid_or_missing_input_schema')
                    for field in ('name','description','inputSchema','outputSchema','annotations'):
                        if field in value:field_counts[field]+=1
                    row=dict(tool_id=identity(t['target_id'],o['attempt_id'],page['page_index'],ix),
                        target_id=t['target_id'],server_id=t['server_id'],connection_id=t['connection_id'],attempt_id=o['attempt_id'],
                        registry_name=t['name'],registry_version=t['registry_version'],source_kind=t['source_kind'],source_index=t['source_index'],
                        page_index=page['page_index'],tool_index=ix,tool_name=value.get('name') if isinstance(value.get('name'),str) else None,
                        description=value.get('description') if isinstance(value.get('description'),str) else None,
                        input_schema_json=canonical(value['inputSchema']) if 'inputSchema' in value else None,
                        output_schema_json=canonical(value['outputSchema']) if 'outputSchema' in value else None,
                        annotations_json=canonical(value['annotations']) if 'annotations' in value else None,
                        raw_tool_json=canonical(tool),flags_json=canonical(flags),collected_at=page['received_at'],
                        method=o['method'],pagination_complete=o['pagination_complete'],registry_software_version_verified=False)
                    tool_stream.write(canonical(row)+'\n');tool_count+=1;result['tool_count']+=1
        result_stream.write(canonical(result)+'\n');statuses[result['status']]+=1;reasons[result['reason']]+=1
        server_status[t['server_id']][result['status']]+=1
        if result['tool_count']:server_status[t['server_id']]['has_observed_tools']+=1
    result_stream.close();tool_stream.close()
    with (output/'attempts.jsonl').open('w') as stream,(output/'tool_pages.jsonl').open('w') as pages:
        attempts=0
        for path in sorted((run/'attempts').glob('*.json')):
            o=json.loads(path.read_text());attempts+=1
            row={k:v for k,v in o.items() if k not in ('pages','handshake','http_statuses','error_types')}
            row['handshake_json']=canonical(o['handshake']) if o['handshake'] is not None else None
            row['http_statuses_json']=canonical(o['http_statuses']);row['error_types_json']=canonical(o['error_types'])
            row['page_count']=len(o['pages']);row['tool_count']=sum(len(p['raw_result'].get('tools',[])) for p in o['pages'] if isinstance(p['raw_result'].get('tools'),list))
            observed_tool_count+=row['tool_count']
            stream.write(canonical(row)+'\n')
            for p in o['pages']:
                pages.write(canonical(dict(attempt_id=o['attempt_id'],connection_id=o['connection_id'],page_index=p['page_index'],received_at=p['received_at'],requested_cursor=p['requested_cursor'],next_cursor=p['raw_result'].get('nextCursor'),raw_result_json=canonical(p['raw_result'])))+'\n')
    # A separate in-memory database avoids mutating the normalized source cache.
    temporary=tempfile.TemporaryDirectory(prefix='.export-',dir=output)
    export_db=duckdb.connect(str(Path(temporary.name)/'export.duckdb'))
    export_db.execute("SET memory_limit='2GB'");export_db.execute('SET threads=1')
    table_rows={}
    journal=[]
    def public_jsonl(source,name):
        destination=output/(name+'.public.jsonl')
        with source.open() as inp,destination.open('w') as stream:
            for line in inp:
                cleaned,redactions=scrub_row(json.loads(line),name)
                journal.extend(redactions)
                stream.write(canonical(cleaned)+'\n')
        return destination
    for name in ('servers','packages','remotes','targets','source_pages'):
        source=public_jsonl(run/(name+'.jsonl'),name)
        schema=', '.join(r[0]+' '+r[1] for r in db.execute('DESCRIBE '+name).fetchall())
        export_db.execute(f'CREATE TABLE {name}({schema})')
        if source.stat().st_size:
            export_db.execute(f'INSERT INTO {name} BY NAME SELECT * FROM read_json(?,format=\'newline_delimited\',maximum_object_size=16777216)',[str(source)])
    schemas={
        'collection_results': 'target_id VARCHAR,server_id VARCHAR,connection_id VARCHAR,status VARCHAR,reason VARCHAR,attempt_id VARCHAR,started_at VARCHAR,finished_at VARCHAR,method VARCHAR,pagination_complete BOOLEAN,page_count BIGINT,tool_count BIGINT,registry_software_version_verified BOOLEAN',
        'tools': 'tool_id VARCHAR,target_id VARCHAR,server_id VARCHAR,connection_id VARCHAR,attempt_id VARCHAR,registry_name VARCHAR,registry_version VARCHAR,source_kind VARCHAR,source_index BIGINT,page_index BIGINT,tool_index BIGINT,tool_name VARCHAR,description VARCHAR,input_schema_json VARCHAR,output_schema_json VARCHAR,annotations_json VARCHAR,raw_tool_json VARCHAR,flags_json VARCHAR,collected_at VARCHAR,method VARCHAR,pagination_complete BOOLEAN,registry_software_version_verified BOOLEAN',
        'attempts': 'run_id VARCHAR,started_at VARCHAR,finished_at VARCHAR,method VARCHAR,status VARCHAR,reason VARCHAR,pagination_complete BOOLEAN,registry_software_version_verified BOOLEAN,connection_id VARCHAR,attempt_id VARCHAR,associated_targets BIGINT,retry_after_seconds BIGINT,cleanup_error VARCHAR,handshake_json VARCHAR,http_statuses_json VARCHAR,error_types_json VARCHAR,page_count BIGINT,tool_count BIGINT',
        'tool_pages': 'attempt_id VARCHAR,connection_id VARCHAR,page_index BIGINT,received_at VARCHAR,requested_cursor VARCHAR,next_cursor VARCHAR,raw_result_json VARCHAR',
    }
    for name,schema in schemas.items():
        export_db.execute(f'CREATE TABLE {name}({schema})')
        path=public_jsonl(output/(name+'.jsonl'),name)
        if path.stat().st_size:
            columns=dict(part.strip().rsplit(' ',1) for part in schema.split(','))
            export_db.execute(f"INSERT INTO {name} BY NAME SELECT * FROM read_json(?,format='newline_delimited',columns={columns!r},maximum_object_size=33554432)",[str(path)])
    export_db.execute('CREATE TABLE redactions(table_name VARCHAR,row_key VARCHAR,column_name VARCHAR,path VARCHAR,original_sha256 VARCHAR)')
    package_plan=output/'package_readiness.jsonl'
    with package_plan.open('w') as stream:
        for p in records('SELECT target_id,server_id,raw_package_json FROM packages ORDER BY target_id'):
            row=dict(target_id=p['target_id'],server_id=p['server_id'],**readiness(json.loads(p['raw_package_json'])))
            cleaned,changes=scrub_row(row,'package_readiness');journal.extend(changes)
            stream.write(canonical(cleaned)+'\n')
    export_db.execute('CREATE TABLE package_readiness(target_id VARCHAR,server_id VARCHAR,runtime_description VARCHAR,declared_version VARCHAR,version_declared BOOLEAN,required_environment_names_json VARCHAR,secret_environment_names_json VARCHAR,environment_declarations_json VARCHAR,runtime_arguments_json VARCHAR,package_arguments_json VARCHAR,execution_status VARCHAR,reason VARCHAR)')
    if package_plan.stat().st_size:
        export_db.execute('INSERT INTO package_readiness BY NAME SELECT * FROM read_json(?,format=\'newline_delimited\')',[str(package_plan)])
    if journal:
        jp=output/'redactions.jsonl';jp.write_text(''.join(canonical(r)+'\n' for r in journal))
        export_db.execute('INSERT INTO redactions BY NAME SELECT * FROM read_json(?,format=\'newline_delimited\')',[str(jp)])
    checks={
        'results_cover_targets': 'SELECT count(*) FROM targets ANTI JOIN collection_results USING(target_id)',
        'no_extra_results': 'SELECT count(*) FROM collection_results ANTI JOIN targets USING(target_id)',
        'result_keys_unique': 'SELECT count(*)-count(DISTINCT target_id) FROM collection_results',
        'tool_keys_unique': 'SELECT count(*)-count(DISTINCT tool_id) FROM tools',
        'attempt_keys_unique': 'SELECT count(*)-count(DISTINCT attempt_id) FROM attempts',
        'results_have_attempts': 'SELECT count(*) FROM collection_results r ANTI JOIN attempts a USING(attempt_id) WHERE r.attempt_id IS NOT NULL',
        'tool_source_consistency': 'SELECT count(*) FROM tools t JOIN targets s USING(target_id) WHERE t.server_id!=s.server_id OR t.source_kind!=s.source_kind OR t.source_index!=s.source_index OR t.connection_id!=s.connection_id',
        'tool_attempt_consistency': 'SELECT count(*) FROM tools t JOIN attempts a USING(attempt_id) WHERE t.connection_id!=a.connection_id',
        'tools_have_results': 'SELECT count(*) FROM tools ANTI JOIN collection_results USING(target_id)',
        'tools_have_attempts': 'SELECT count(*) FROM tools ANTI JOIN attempts USING(attempt_id)',
        'pages_have_attempts': 'SELECT count(*) FROM tool_pages ANTI JOIN attempts USING(attempt_id)',
        'success_is_complete': "SELECT count(*) FROM collection_results WHERE status IN ('success','empty_list') AND NOT pagination_complete",
        'empty_is_empty': "SELECT count(*) FROM collection_results WHERE status='empty_list' AND tool_count!=0",
        'per_target_tool_counts': 'SELECT count(*) FROM collection_results r LEFT JOIN (SELECT target_id,count(*) n FROM tools GROUP BY target_id) t USING(target_id) WHERE r.tool_count!=coalesce(t.n,0)',
        'no_version_match_claims': 'SELECT count(*) FROM tools WHERE registry_software_version_verified',
    }
    validation={k:export_db.execute(q).fetchone()[0] for k,q in checks.items()}
    if any(validation.values()):raise ValueError(validation)
    export_db.execute('''CREATE TABLE server_coverage AS SELECT s.server_id,s.name,s.registry_version,count(r.target_id) target_count,
        count(*) FILTER(WHERE r.tool_count>0) sources_with_tool_declarations,
        count(*) FILTER(WHERE r.status='not_attempted') not_attempted_sources,
        count(*) FILTER(WHERE r.status IN ('needs_authentication','needs_configuration')) configuration_blocked_sources,
        count(*) FILTER(WHERE r.status='failed') failed_sources,
        count(*) FILTER(WHERE r.status='partial') partial_sources,
        sum(r.tool_count)::BIGINT tool_declaration_rows,
        CASE WHEN sum(r.tool_count)>0 THEN 'has_observed_tools' ELSE 'no_tools_observed_not_proof_of_absence' END AS interpretation
        FROM servers s JOIN collection_results r USING(server_id) GROUP BY s.server_id,s.name,s.registry_version''')
    export_db.execute('''CREATE TABLE tool_name_statistics AS SELECT tool_name,count(*) declaration_rows,count(DISTINCT server_id) registration_count,count(DISTINCT connection_id) connection_count,count(DISTINCT sha256(raw_tool_json)) distinct_declared_objects FROM tools GROUP BY tool_name''')
    export_db.execute('''CREATE TABLE tool_count_distribution AS SELECT status,tool_count,count(*) target_count FROM collection_results GROUP BY status,tool_count''')
    export_db.execute('CREATE TABLE field_completeness(field VARCHAR,total_rows BIGINT,present_rows BIGINT,non_null_rows BIGINT,valid_basic_type_rows BIGINT)')
    for field,column,kind in [('name','tool_name','VARCHAR'),('description','description','VARCHAR'),('inputSchema','input_schema_json','OBJECT'),('outputSchema','output_schema_json','OBJECT'),('annotations','annotations_json','OBJECT')]:
        validity=f"{column} IS NOT NULL AND length(trim({column}))>0" if kind=='VARCHAR' else f"json_type({column})='OBJECT'"
        query=f"INSERT INTO field_completeness SELECT ?,count(*),count(*) FILTER(WHERE json_exists(raw_tool_json,?)),count(*) FILTER(WHERE json_type(json_extract(raw_tool_json,?)) IS NOT NULL AND json_type(json_extract(raw_tool_json,?))!='NULL'),count(*) FILTER(WHERE {validity}) FROM tools"
        export_db.execute(query,[field,'$.'+field,'$.'+field,'$.'+field])
    orders={'servers':'server_id','packages':'target_id','remotes':'target_id','targets':'target_id','source_pages':'page','collection_results':'target_id','tools':'tool_id','attempts':'attempt_id','tool_pages':'attempt_id,page_index','server_coverage':'server_id','redactions':'table_name,row_key,column_name,path','package_readiness':'target_id','tool_name_statistics':'tool_name','tool_count_distribution':'status,tool_count','field_completeness':'field'}
    for name,order in orders.items():
        table_rows[name]=export_db.execute('SELECT count(*) FROM '+name).fetchone()[0]
        for suffix,fmt in [('parquet','PARQUET,COMPRESSION ZSTD,ROW_GROUP_SIZE 8192'),('csv','CSV,HEADER TRUE')]:
            dest=str(output/(name+'.'+suffix)).replace("'","''")
            # Preserve stable input order for large JSON payloads; sorting whole
            # schemas/raw objects can exhaust memory even with disk spill.
            sorting = '' if name in schemas or name in ('servers','packages','remotes','targets') else ' ORDER BY '+order
            export_db.execute(f"COPY (SELECT * FROM {name}{sorting}) TO '{dest}' (FORMAT {fmt})")
    histories={p.stem:json.loads(p.read_text()) for p in (run/'run_history').glob('*.json')}
    save(output/'collection_runs.json',histories)
    registry=json.loads((run/'registry_manifest.json').read_text())
    summary=dict(created_at=now(),registry_snapshot=registry['snapshot'],rows=table_rows,validation=validation,target_statuses=dict(statuses),target_reasons=dict(reasons),redacted_values=len(journal),
                 servers_with_observed_tools=sum(s['has_observed_tools']>0 for s in server_status.values()),
                 actual_connection_attempts=attempts,tools_across_all_attempts=observed_tool_count,
                 field_presence_in_target_tool_rows=dict(field_counts),eligible_connection_count=len({t['connection_id'] for t in targets if t['connection_id']}),
                 completed_connection_count=len(observation),
                 limitations=['No package execution authorized or performed','No business tool calls','No semantic capability validation','Registry versions not automatically matched to live endpoints','No observed tools is not proof of no tools','Repeated endpoints share connection observations but each target retains separate identity'])
    save(output/'summary.json',summary);save(output/'registry_manifest.json',registry)
    save(output/'validation.json',dict(passed=True,checks=validation))
    for name in ('collection_config.json','collection_complete.json'):
        if (run/name).exists():save(output/name,json.loads((run/name).read_text()))
    for p in output.glob('*.jsonl'):p.unlink() # exact raw objects are retained in Parquet/CSV JSON columns.
    db.close();export_db.close();temporary.cleanup()
    assets={}
    for p in sorted(output.iterdir()):
        if p.is_file():assets[p.name]=dict(bytes=p.stat().st_size,sha256=digest(p),**({'rows':table_rows[p.stem]} if p.suffix in ('.csv','.parquet') else {}))
    save(output/'manifest.json',dict(dataset='mcp-registry-tool-declarations',version=VERSION,created_at=now(),assets=assets,implementation_sha256={p.name:digest(p) for p in sorted(Path(__file__).parent.glob('*.py'))}))
    (output/'SHA256SUMS').write_text(''.join(digest(p)+'  '+p.name+'\n' for p in sorted(output.iterdir()) if p.is_file() and p.name!='SHA256SUMS'))
    print(canonical(summary),flush=True)
