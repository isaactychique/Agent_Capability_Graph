"""Verified row-level release enrichment of the frozen selected corpus.

Parquet is a source cache, never a second working graph/database. No matching by
name or silent revision substitution. Typed JSON is preserved without flattening.
"""
import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit,unquote,quote
from .paths import IMPORTS,REPORTS

TAG='gitskills-metadata-v1'
REVISION='ebab17454a7c236f8f26b183567f1a126f42e3f8'
BASE='https://github.com/isaactychique/Agent_Capability_Graph/releases/download/'+TAG+'/'
FOLDER=IMPORTS/'gitskills_metadata_v1'
ASSETS=('contents.parquet','occurrences.parquet','repositories.parquet','metadata_fields.parquet')


def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda:stream.read(4*1024*1024),b''):h.update(chunk)
    return h.hexdigest()


def download():
    from urllib.request import urlopen
    FOLDER.mkdir(parents=True,exist_ok=True)
    checks={}
    for name in ('SHA256SUMS','manifest.json',*ASSETS):
        path=FOLDER/name
        if name!='SHA256SUMS' and path.exists() and digest(path)==checks.get(name):
            print('Verified cached asset: '+name,flush=True)
        else:
            part=path.with_suffix(path.suffix+'.part')
            with urlopen(BASE+name,timeout=60) as response,part.open('wb') as out:
                for chunk in iter(lambda:response.read(4*1024*1024),b''):out.write(chunk)
            if name!='SHA256SUMS' and digest(part)!=checks.get(name):
                raise ValueError('Release checksum mismatch: '+name)
            part.replace(path)
            print('Downloaded: '+name,flush=True)
        if name=='SHA256SUMS':
            checks={line.split(maxsplit=1)[1].lstrip('*'):line.split()[0]
                    for line in path.read_text().splitlines() if line.strip()}
    verify()


def verify():
    manifest_path=FOLDER/'manifest.json'
    if not manifest_path.exists():return None
    checks={line.split(maxsplit=1)[1].lstrip('*'):line.split()[0]
            for line in (FOLDER/'SHA256SUMS').read_text().splitlines() if line.strip()}
    for name in ('manifest.json',*ASSETS):
        path=FOLDER/name
        if not path.exists() or digest(path)!=checks.get(name):
            raise ValueError('Missing or invalid GitSkills release asset: '+name)
    manifest=json.loads(manifest_path.read_text())
    if manifest.get('dataset_revision')!=REVISION or manifest.get('export_schema_version')!=1:
        raise ValueError('Unexpected GitSkills release revision/schema')
    return manifest


def location(record,origin):
    if origin=='registry':
        repo=record.get('repository_url','');path=record.get('skill_path')
        parsed=urlsplit(repo)
        if parsed.hostname not in ('github.com','www.github.com'):return None
        parts=parsed.path.strip('/').removesuffix('.git').split('/')
        return ('/'.join(parts).casefold(),path) if len(parts)==2 and path else None
    for field in record.get('fields',[]):
        if field['field']!='description':continue
        parsed=urlsplit(field.get('source') or '');parts=parsed.path.strip('/').split('/')
        if parsed.hostname=='github.com' and len(parts)>4 and parts[2]=='blob':
            return '/'.join(parts[:2]).casefold(),unquote('/'.join(parts[4:]))
        if parsed.hostname=='raw.githubusercontent.com' and len(parts)>3:
            return '/'.join(parts[:2]).casefold(),unquote('/'.join(parts[3:]))
    return None


SCHEMA=(
'''CREATE TABLE release_match(entity_id TEXT REFERENCES entity(canonical_id),repo TEXT,path TEXT,file_sha TEXT,
 content_sha256 TEXT,parse_status TEXT,match_basis TEXT,PRIMARY KEY(entity_id,repo,path,file_sha))''',
'''CREATE TABLE release_field(entity_id TEXT REFERENCES entity(canonical_id),repo TEXT,file_sha TEXT,scope TEXT,
 field TEXT,value_type TEXT,value_state TEXT,value_encoding TEXT,value_json TEXT,
 PRIMARY KEY(entity_id,repo,file_sha,scope,field))''',
'''CREATE TABLE release_repository(repo TEXT PRIMARY KEY,license TEXT,license_state TEXT,payload_json TEXT)''')


def import_release(db):
    for schema in SCHEMA:db.execute(schema)
    manifest=verify()
    if manifest is None:
        db.execute('INSERT INTO metadata VALUES(?,?)',('gitskills_release',json.dumps({'status':'not_downloaded'})))
        return
    import duckdb
    d=duckdb.connect();d.execute("SET memory_limit='512MB'");d.execute('SET threads=2')
    try:
        targets={};all_entities={row[0] for row in db.execute("SELECT canonical_id FROM entity WHERE kind='AgentSkill' AND in_sample=1")}
        docs={}
        for entity,origin,sha in db.execute("SELECT entity_id,origin,content_sha256 FROM skill_document WHERE status='available'"):
            docs.setdefault((entity,origin),set()).add(sha)
        for entity,origin,payload in db.execute('''SELECT s.canonical_id,s.origin,s.payload_json FROM source_record s
                JOIN entity e USING(canonical_id) WHERE e.kind='AgentSkill' AND e.in_sample=1'''):
            record=json.loads(payload);loc=location(record,origin)
            if not loc:continue
            target=targets.setdefault((entity,*loc),{'sha256':set(),'blobs':set()})
            target['sha256'].update(docs.get((entity,origin),set()))
            if record.get('content_hash'):target['sha256'].add(record['content_hash'])
            if record.get('blob_sha'):target['blobs'].add(record['blob_sha'])
        d.execute('CREATE TEMP TABLE targets(entity_id VARCHAR,repo VARCHAR,path VARCHAR)')
        if targets:d.executemany('INSERT INTO targets VALUES(?,?,?)',list(targets))
        for name in ASSETS:
            table=name.removesuffix('.parquet');path=str(FOLDER/name).replace("'","''")
            d.execute('CREATE VIEW '+table+" AS SELECT * FROM read_parquet('"+path+"')")
        candidates=d.execute('''SELECT DISTINCT t.entity_id,t.repo,t.path,o.file_sha,c.content_sha256,c.parse_status
            FROM targets t JOIN occurrences o ON lower(o.repo_full_name)=t.repo AND o.path=t.path
            JOIN contents c USING(file_sha)''').fetchall()
        report=[];matched=set();seen=set()
        for entity,repo,path,blob,sha,status in candidates:
            key=(entity,repo,path);anchor=targets[key];seen.add(key)
            basis=None
            if status=='hash_mismatch':reason='release_hash_mismatch'
            elif sha and sha in anchor['sha256']:basis='exact_repository_path_and_content_sha256';reason='matched'
            elif blob in anchor['blobs'] and (not anchor['sha256'] or sha in anchor['sha256']):basis='exact_repository_path_and_git_blob';reason='matched'
            else:reason='different_or_unverified_content'
            report.append(dict(entity=entity,repo=repo,path=path,file_sha=blob,status=reason,parse_status=status))
            if basis:
                db.execute('INSERT INTO release_match VALUES(?,?,?,?,?,?,?)',(entity,repo,path,blob,sha,status,basis));matched.add(entity)
        for entity,repo,path in targets:
            if (entity,repo,path) not in seen:report.append(dict(entity=entity,repo=repo,path=path,status='location_not_in_release'))
        for entity in all_entities-{key[0] for key in targets}:
            report.append(dict(entity=entity,status='no_supported_source_location'))
        matches=db.execute('SELECT entity_id,repo,file_sha FROM release_match').fetchall()
        d.execute('CREATE TEMP TABLE matched(entity_id VARCHAR,repo VARCHAR,file_sha VARCHAR)')
        if matches:d.executemany('INSERT INTO matched VALUES(?,?,?)',matches)
        for row in d.execute('''SELECT DISTINCT m.entity_id,m.repo,f.file_sha,f.scope,f.field,f.value_type,
                f.value_state,f.value_encoding,f.value_json FROM matched m JOIN metadata_fields f USING(file_sha)''').fetchall():
            json.loads(row[-1])
            db.execute('INSERT INTO release_field VALUES(?,?,?,?,?,?,?,?,?)',row)
        for row in d.execute('SELECT DISTINCT r.* FROM repositories r JOIN matched m ON lower(r.repo_full_name)=m.repo').fetchall():
            columns=[x['name'] for x in manifest['schemas']['repositories']];payload=dict(zip(columns,row))
            db.execute('INSERT INTO release_repository VALUES(?,?,?,?)',(payload['repo_full_name'].casefold(),payload['repository_license'],payload['repository_license_state'],json.dumps(payload,default=str)))
        if db.execute('''SELECT count(*) FROM release_field f WHERE NOT EXISTS (SELECT 1 FROM release_match m WHERE m.entity_id=f.entity_id AND m.repo=f.repo AND m.file_sha=f.file_sha)''').fetchone()[0]:
            raise ValueError('Orphan release metadata field')
        if db.execute('''SELECT count(*) FROM release_match m WHERE NOT EXISTS (SELECT 1 FROM release_repository r WHERE r.repo=m.repo)''').fetchone()[0]:
            raise ValueError('Matched occurrence has no repository snapshot')
        info={'status':'imported','release_manifest':manifest,'release_tag':TAG,'dataset_revision':REVISION,'manifest_sha256':digest(FOLDER/'manifest.json'),
              'selected_skills':len(all_entities),'matched_skills':len(matched),'unmatched_skills':len(all_entities-matched),
              'matched_occurrences':len(matches),'field_rows':db.execute('SELECT count(*) FROM release_field').fetchone()[0],
              'repositories':db.execute('SELECT count(*) FROM release_repository').fetchone()[0],
              'policy':'Repository/path plus verified content identity; no name-only or location-only matches.',
              'decisions':report}
        db.execute('INSERT INTO metadata VALUES(?,?)',('gitskills_release',json.dumps(info)))
    finally:d.close()


def project(graph,db):
    from rdflib import Literal,Namespace,RDF,URIRef
    from .skill_metadata import ACG,SCHEMA as S
    from .rdf.registry import add_source
    from .skill_metadata import PROPERTIES
    PROV=Namespace('http://www.w3.org/ns/prov#')
    row=db.execute("SELECT value_json FROM metadata WHERE key='gitskills_release'").fetchone()
    if not row:return
    info=json.loads(row[0]);folder=REPORTS/'gitskills_import';folder.mkdir(parents=True,exist_ok=True)
    import csv
    if info.get('decisions'):
        with (folder/'matching.csv').open('w',newline='') as stream:
            writer=csv.DictWriter(stream,fieldnames=['entity','repo','path','file_sha','status','parse_status'],lineterminator='\n')
            writer.writeheader();writer.writerows(info['decisions'])
    summary={k:v for k,v in info.items() if k!='release_manifest'}
    if info.get('release_manifest'):
        (folder/'source_manifest.json').write_text(json.dumps(info['release_manifest'],indent=2)+'\n')
    (folder/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    if info['status']!='imported':return
    release=add_source(graph,BASE+'manifest.json',REVISION)
    fields_source=add_source(graph,BASE+'metadata_fields.parquet',REVISION)
    repo_source=add_source(graph,BASE+'repositories.parquet',REVISION)
    upstream=add_source(graph,'https://huggingface.co/datasets/mvaccargiu/gitskills/tree/'+REVISION,REVISION)
    graph.add((release,PROV.wasDerivedFrom,upstream))
    graph.add((release,ACG.checksumSha256,Literal(info['manifest_sha256'])))
    for node,name in [(fields_source,'metadata_fields.parquet'),(repo_source,'repositories.parquet')]:
        graph.add((node,PROV.wasDerivedFrom,release))
        checksum=info.get('release_manifest',{}).get('assets',{}).get(name,{}).get('sha256')
        if checksum:graph.add((node,ACG.checksumSha256,Literal(checksum)))
    sha_map={(e,r,b):sha for e,r,b,sha in db.execute('SELECT entity_id,repo,file_sha,content_sha256 FROM release_match')}
    for entity,repo,path,blob,sha,status,basis in db.execute('SELECT * FROM release_match'):
        subject=URIRef(entity);repository=URIRef('urn:acg:repository:github/'+quote(repo,safe='/'))
        graph.add((subject,ACG.inRepository,repository))
        occurrence=URIRef('urn:acg:release-occurrence:'+hashlib.sha256(json.dumps([entity,repo,path,blob]).encode()).hexdigest())
        for predicate,value in [(ACG.observesEntity,subject),(ACG.inRepository,repository),(PROV.wasDerivedFrom,release)]:graph.add((occurrence,predicate,value))
        graph.add((occurrence,RDF.type,ACG.SkillSourceOccurrence))
        for predicate,value in [(ACG.gitBlobSha,blob),(ACG.skillPath,path),(ACG.matchBasis,basis),(ACG.parseStatus,status)]:graph.add((occurrence,predicate,Literal(value)))
    for repo,license,state,payload in db.execute('SELECT * FROM release_repository'):
        node=URIRef('urn:acg:repository:github/'+quote(repo,safe='/'))
        graph.add((node,RDF.type,ACG.CodeRepository));graph.add((node,S.name,Literal(repo)))
        graph.add((node,S.url,URIRef('https://github.com/'+repo)));graph.add((node,ACG.documentedBy,repo_source))
        obs=URIRef(str(node)+'/license/'+REVISION)
        graph.add((obs,RDF.type,ACG.RepositoryLicenseObservation));graph.add((obs,RDF.type,ACG.MetadataObservation))
        graph.add((obs,ACG.observesEntity,node));graph.add((obs,ACG.observedFieldName,Literal('repository_license')))
        graph.add((obs,ACG.reviewedSource,repo_source));graph.add((obs,ACG.sourceValueState,Literal(state)))
        graph.add((obs,ACG.observationStatus,ACG.present if state=='reported_identifier' else ACG.unknownValue))
        if license is not None:graph.add((obs,ACG.hasObservedValue,Literal(license)))
        if state=='reported_identifier' and license:graph.add((node,S.license,Literal(license)))
    for entity,repo,blob,scope,field,kind,state,encoding,encoded in db.execute('SELECT * FROM release_field'):
        subject=URIRef(entity);field_name=('metadata.' if scope=='metadata' else '')+field
        key=json.dumps([entity,repo,blob,scope,field,TAG])
        obs=URIRef('urn:acg:release-field:'+hashlib.sha256(key.encode()).hexdigest())
        source=add_source(graph,'https://api.github.com/repos/'+repo+'/git/blobs/'+blob)
        graph.add((source,ACG.gitBlobSha,Literal(blob)));graph.add((obs,RDF.type,ACG.MetadataObservation));graph.add((obs,RDF.type,ACG.SkillMetadataObservation))
        for pred,obj in [(ACG.observesEntity,subject),(ACG.reviewedSource,source),(PROV.wasDerivedFrom,fields_source)]:graph.add((obs,pred,obj))
        for pred,value in [(ACG.observedFieldName,field_name),(ACG.metadataScope,'metadata' if scope=='metadata' else 'top_level'),
                           (ACG.metadataBasis,'gitskills_release'),(ACG.yamlValueType,kind),(ACG.valueEncoding,encoding),(ACG.sourceValueState,state),(ACG.gitBlobSha,blob)]:graph.add((obs,pred,Literal(value)))
        graph.add((obs,ACG.rawValueJson,Literal(encoded,datatype=RDF.JSON)))
        graph.add((obs,ACG.observationStatus,ACG.emptyValue if state=='empty' else ACG.present))
        sha=sha_map.get((entity,repo,blob))
        if sha:graph.add((obs,ACG.sourceContentSha256,Literal(sha)))
        value=json.loads(encoded)
        if encoding=='typed_json' or isinstance(value,(dict,list)):
            graph.add((obs,ACG.hasObservedValue,Literal(encoded,datatype=RDF.JSON)))
        elif value is not None:graph.add((obs,ACG.hasObservedValue,Literal(value)))
        prop=PROPERTIES.get(field)
        if prop and not (scope=='metadata' and field in ('license','licence','skill_license','compatibility','allowed-tools','allowed_tools')):
            graph.add((obs,ACG.observedProperty,prop))
            if encoding=='json' and state=='present':
                for item in value if isinstance(value,list) else [value]:
                    if field in ('user-invocable','disable-model-invocation'):
                        if type(item) is bool:graph.add((subject,prop,Literal(item)))
                    elif isinstance(item,str) and item.strip():graph.add((subject,prop,Literal(item)))
