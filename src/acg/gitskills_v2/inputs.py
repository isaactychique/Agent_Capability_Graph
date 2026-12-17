import hashlib
import json
from pathlib import Path
from .extract import FIELDS, CONTAINERS, TOP_PROVIDERS, normfield, stage

META_SHA='da57678ed60b45b9a558154e950509be3da727a63ec8d030d50f4d5778faa34f'
PRIOR_SHA='ab0df8ba2b1e53ab07a6b54d00995e8be7c7cf304cd3ba53c725abacccf02e22'
def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()
def verify(root,expected,files):
    path=root/'manifest.json'
    if sha(path)!=expected: raise ValueError(f'Unexpected source manifest in {root.name}')
    meta=json.loads(path.read_text())
    for name in files:
        if sha(root/name)!=meta['assets'][name]['sha256']:
            raise ValueError('Asset mismatch '+name)
    return meta
def load(db,metadata,prior,sample,tmp):
    files=['contents','repositories','occurrences','metadata_fields']
    meta=verify(metadata,META_SHA,[x+'.parquet' for x in files])
    v1=verify(prior,PRIOR_SHA,['content_keywords.parquet'])
    if v1['input_manifest_sha256']!=META_SHA: raise ValueError('Incompatible v1 snapshot')
    db.execute("SET threads=3; SET memory_limit='1700MB'; SET preserve_insertion_order=false")
    db.execute('SET temp_directory=?',[str(tmp/'spill')])
    for name in files+['prior']:
        p=prior/'content_keywords.parquet' if name=='prior' else metadata/(name+'.parquet')
        db.read_parquet(str(p)).create_view(name)
        n=db.execute('SELECT count(*) FROM '+name).fetchone()[0]
        if n!=(v1['assets']['content_keywords.parquet']['rows'] if name=='prior' else meta['checks'][name]):
            raise ValueError('Source row count mismatch '+name)
        if name!='prior':
            specs=[(x['name'],x['type']) for x in meta['schemas'][name]]
            if [r[:2] for r in db.execute('DESCRIBE '+name).fetchall()]!=specs: raise ValueError('Schema mismatch '+name)
    db.execute('CREATE TABLE fields(field VARCHAR,field_key VARCHAR)')
    vals=[(f,normfield(f)) for f, in db.execute('SELECT DISTINCT field FROM metadata_fields').fetchall() if normfield(f) in FIELDS]
    db.executemany('INSERT INTO fields VALUES (?,?)',sorted(vals))
    db.execute(r"""CREATE TEMP VIEW candidates AS
        SELECT m.*,coalesce(f.field_key,CASE WHEN m.field='graph' THEN '@graph' ELSE '@nested' END) AS field_key
        FROM metadata_fields m LEFT JOIN fields f USING(field)
        WHERE f.field_key IS NOT NULL OR
        (m.field<>'metadata' AND m.value_type='mapping' AND m.value_encoding='json'
         AND (m.scope='metadata' OR m.field='graph' OR
             lower(regexp_replace(m.field,'[-_ ]','','g')) IN (SELECT unnest("""+repr(sorted(TOP_PROVIDERS))+r""")))
         AND regexp_matches(m.value_json,'"(tags|keywords|topics|category|categories|domains?|subdomain|capabilities|triggers|trigger[_-]?keywords|activation[_-]?keywords|skillareas)"\s*:','i')
         AND NOT regexp_matches(lower(m.field),'(^|[-_])(anti|exclude|negative|deny|ignore|avoid|never|not|permissions?|auth|access|schema|params|arguments|input|output|example|sample|requires|dependencies|policy|filter|rules)([-_]|$)'))""")
    condition=''
    if sample:
        db.execute("""CREATE TABLE sample AS SELECT DISTINCT file_sha FROM candidates ORDER BY file_sha LIMIT ?""",[sample])
        condition=' SEMI JOIN sample USING(file_sha)'
    db.execute('CREATE VIEW baseline AS SELECT * FROM prior'+condition)
    db.execute('CREATE VIEW scope_contents AS SELECT * FROM contents'+condition)
    db.execute("""CREATE TABLE selected AS SELECT m.*,n.name AS content_name FROM candidates m
        LEFT JOIN (SELECT file_sha,name FROM contents) n USING(file_sha)"""+condition)
    # Large parent objects are in scope only when they have recognized activation metadata.
    db.execute(r"""DELETE FROM selected WHERE field_key IN (SELECT unnest(?))
      AND NOT regexp_matches(value_json, '"(keywords?|tags|category|domain|triggers|explicit[_-]?triggers|when|not[_-]?for|exclude[_-]?keywords)"\s*:', 'i')""", [sorted(CONTAINERS)])
    print('Verified sources, selected',db.execute('SELECT count(*) FROM selected').fetchone()[0],flush=True)
    stage(db,tmp)
    print('Extracted',db.execute('select count(*) from events').fetchone()[0],flush=True)
    return meta
