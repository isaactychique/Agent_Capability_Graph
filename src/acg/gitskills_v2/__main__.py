"""Run PYTHONPATH=src python -m acg.gitskills_v2 --help from the repository root."""
import argparse
import json
import platform
import shutil
import tempfile
from pathlib import Path
import duckdb
from . import VERSION
from . import normalize as n
from .inputs import load,sha,META_SHA,PRIOR_SHA
from .aggregate import build,tables
from .checks import check
from .report import summarize

def save(path,data):
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2,sort_keys=True)+'\n',encoding='utf-8')

def run(metadata,prior,output,sample=None):
    if output.exists(): raise FileExistsError('Specify a new output directory')
    if sample is not None and sample<1: raise ValueError('Sample must be a positive integer')
    output.parent.mkdir(exist_ok=True,parents=True)
    package=Path(__file__).parent
    with tempfile.TemporaryDirectory(dir=output.parent) as tmpdir:
        tmp=Path(tmpdir)
        out=tmp/'release'
        out.mkdir()
        schemas={}
        with duckdb.connect(str(tmp/'working.db')) as db:
            meta=load(db,metadata,prior,sample,tmp)
            build(db)
            db.execute("SET threads=1")
            for table,sql in tables().items():
                p=out/(table+'.parquet')
                db.execute(f"COPY ({sql}) TO ? (FORMAT PARQUET,COMPRESSION ZSTD,ROW_GROUP_SIZE 65536)",[str(p)])
                r=db.read_parquet(str(p))
                schemas[p.name]=dict(rows=r.shape[0],columns=dict(zip(r.columns,map(str,r.types))),
                   contents=db.execute('SELECT count(distinct file_sha) FROM read_parquet(?)',[str(p)]).fetchone()[0] if 'file_sha' in r.columns else None)
                print(table,schemas[p.name]['rows'],flush=True)
            db.execute("SET threads=2")
            validation=check(db,out)
            save(out/'validation.json',validation)
            print('Passed checks:',validation['checks'],flush=True)
            summary=summarize(db)
            save(out/'summary.json',summary)
            print('Result',summary['v2'],flush=True)
            db.execute("""COPY (SELECT scope,field,field_key,count(*) AS declarations,
                  count(DISTINCT file_sha) AS declared_contents,count(DISTINCT file_sha) FILTER(kept>0) AS extracted_contents,
                  sum(kept)::BIGINT AS kept_events,count(*) FILTER(withheld) AS withheld
                  FROM field_index GROUP BY 1,2,3 ORDER BY 4 DESC,1,2)
                  TO ? (FORMAT CSV,HEADER)""",[str(out/'field_coverage.csv')])
            db.execute("""COPY (SELECT source_path,kind,count(*) AS events,
                   count(DISTINCT file_sha) AS contents,count(DISTINCT normalized) AS terms,
                   count(DISTINCT (file_sha,normalized)) AS pairs
                   FROM direct GROUP BY 1,2 ORDER BY contents DESC,1,2)
                   TO ? (FORMAT CSV,HEADER)""",[str(out/'keyword_sources.csv')])
        save(out/'rules.json',dict(version=VERSION,whole_label_rewrites=n.FORMS,context_expansions=n.CONTEXT,
           word_pattern=n.SLUG.pattern,protected_ids=n.ID.pattern,excluded_placeholders=sorted(n.BAD),
           detail='CLEANING.md',implementation='acg.gitskills_v2'))
        from .report import observed
        (out/'RESULTS.md').write_text(observed(summary,schemas,validation),encoding='utf-8')
        for doc in ['README.md','CLEANING.md','examples.sql','DICTIONARY.md']:
            shutil.copyfile(package.parents[2]/'docs'/'data'/'gitskills_v2'/doc,out/doc)
        assets={p.name:{'bytes':p.stat().st_size,'sha256':sha(p),**schemas.get(p.name,{})}
            for p in sorted(out.iterdir())}
        save(out/'manifest.json',dict(dataset='gitskills-keywords',version=VERSION,schema_version=2,
            scope='sample' if sample else 'full',sample_selection=sample,
            input_dataset_revision=meta['dataset_revision'],input_manifest_sha256=META_SHA,
            baseline_manifest_sha256=PRIOR_SHA,
            metadata_release='https://github.com/isaactychique/Agent_Capability_Graph/releases/tag/gitskills-metadata-v1',
            baseline_release='https://github.com/isaactychique/Agent_Capability_Graph/releases/tag/gitskills-keywords-v1',
            runtime=dict(python=platform.python_version(),duckdb=duckdb.__version__,unicode=n.ud.unidata_version),
            implementation_sha256={p.name:sha(p) for p in sorted(package.glob('*.py'))},assets=assets))
        (out/'SHA256SUMS').write_text(''.join(f'{sha(p)}  {p.name}\n' for p in sorted(out.iterdir())),encoding='utf-8')
        out.rename(output)

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--metadata',type=Path,required=True,help='Unpacked metadata v1')
    a.add_argument('--prior',type=Path,required=True,help='Unpacked keywords v1')
    a.add_argument('--output',type=Path,required=True,help='New directory on a writable volume')
    a.add_argument('--sample',type=int,help='First N distinct content hashes with selected field names, in lexical order')
    run(**vars(a.parse_args()))
