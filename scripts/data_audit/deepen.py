"""Additional offline checks and source spot-verification; no source writes."""
import csv,json,hashlib,collections,re,sys,datetime,argparse
from pathlib import Path
import duckdb
ap=argparse.ArgumentParser()
for flag in ['--out','--repo','--raw','--registry']:
    ap.add_argument(flag,type=Path,required=True)
args=ap.parse_args();OUT,REPO,RAW,REG=args.out,args.repo,args.raw,args.registry
db=duckdb.connect();db.execute("SET memory_limit='2GB'");db.execute('SET threads=2')
def csvout(n,fields,rows):
    with (OUT/n).open('w',newline='',encoding='utf-8') as f:w=csv.writer(f);w.writerow(fields);w.writerows(rows)
def export(q,n):db.execute("COPY ("+q+") TO '"+str(OUT/n).replace(chr(39),chr(39)*2)+"' (FORMAT CSV,HEADER TRUE)")
def val(q):return db.execute(q).fetchone()[0]
db.execute('create table members as select * from read_csv(?,all_varchar=true)',[str(OUT/'tag_members_raw.csv')])
db.execute('create table frequencies as select * from read_csv(?,all_varchar=true)',[str(OUT/'tag_frequencies.csv')])
strict={}
for scope in ['top','metadata','union']:
    where="container_type='list'"+(f" and scope='{scope}'" if scope!='union' else '')
    r=db.execute(f'select count(distinct file_sha),count(distinct normalized_tag),count(distinct (file_sha,normalized_tag)) from members where {where}').fetchone()
    strict[scope]=dict(zip(['contents','distinct_labels','content_tag_pairs'],r))
export("select normalized_tag,count(distinct file_sha) contents from members where container_type='list' group by normalized_tag order by contents desc,normalized_tag",'tag_list_only_frequencies.csv')
db.execute('create table old as select * from read_csv(?,all_varchar=true)',[str(REPO/'reports/gitskills/values-2026-11-26/value_groups.csv')])
diff=db.execute('''select coalesce(o.scope,n.scope) scope,coalesce(o."group",n.normalized_tag) label,o.contents old_count,n.contents new_count from (select * from old where field='tags') o full join (select * from frequencies where scope!='union') n on o.scope=n.scope and o."group"=n.normalized_tag where coalesce(o.contents,'0')!=coalesce(n.contents,'0') order by 1,2''').fetchall()
csvout('tag_previous_report_differences.csv',['scope','label','old_count','new_count'],diff)
print('Previous differences',diff,flush=True)

# Nested Registry schema profiling: count occurrences and containing server records independently.
pc=collections.Counter();holders=collections.defaultdict(set);details=[];states=collections.Counter();time_issues=[]
def typ(v):return 'null' if v is None else 'boolean' if isinstance(v,bool) else 'string' if isinstance(v,str) else 'array' if isinstance(v,list) else 'object' if isinstance(v,dict) else 'number'
def walk(v,path,name):
    pc[(path,typ(v))]+=1;holders[path].add(name)
    if isinstance(v,dict):
        for k,x in v.items():walk(x,path+'.'+k,name)
    elif isinstance(v,list):
        for x in v:walk(x,path+'[]',name)
for p in sorted(REG.glob('page-*.json')):
    snap=json.loads(p.read_text())
    for i,r in enumerate(snap['data']['servers']):
        s=r['server'];n=s['name'];walk(r,'$',n);m=r.get('_meta',{}).get('io.modelcontextprotocol.registry/official',{})
        repo=s.get('repository');u=repo.get('url') if isinstance(repo,dict) else None
        states['repository_with_nonempty_url' if isinstance(u,str) and u.strip() else 'repository_without_nonempty_url']+=1
        for remote in s.get('remotes',[]):
            u=remote.get('url','');kind='url_template' if re.search(r'\{[^}]+\}',u) else 'literal_url';states['remote_'+kind]+=1
            if kind=='url_template':details.append((n,'remote_url_template',u,p.name,i))
        for k in ['publishedAt','updatedAt','statusChangedAt']:
            if k not in m:states[k+':absent']+=1;continue
            try:datetime.datetime.fromisoformat(m[k].replace('Z','+00:00'));states[k+':parseable']+=1
            except (TypeError,ValueError):time_issues.append((n,k,str(m[k])));states[k+':invalid']+=1
csvout('registry_nested_fields.csv',['json_path','json_type','value_occurrences','containing_server_records'],[(p,t,c,len(holders[p])) for (p,t),c in sorted(pc.items())])
csvout('registry_url_template_examples.csv',['name','issue','value','page','row_zero_based'],details)
csvout('registry_timestamp_issues.csv',['name','field','value'],time_issues)

# Check source texts of an explicit, deterministic audit sample, not a population accuracy estimate.
sys.path.insert(0,str(REPO));from src.acg.ingestion.gitskills.parser import parse_content
from src.acg.ingestion.gitskills.export_dataset import encode_value
db.execute('create table declarations as select * from read_parquet(?)',[str(OUT/'tag_declarations.parquet')])
ids={r['file_sha'] for r in csv.DictReader((OUT/'tag_anomaly_examples.csv').open())}
ids.update(x[0] for x in db.execute("select distinct file_sha from members where normalized_tag='empty'").fetchall())
ids.update(x[0] for x in db.execute('select distinct file_sha from declarations order by md5(file_sha) limit 30').fetchall())
db.execute('create table targets(file_sha varchar)');db.executemany('insert into targets values (?)',[(x,) for x in sorted(ids)])
print('Checking original source texts',len(ids),flush=True)
pattern=str(RAW/'data/artifacts/*.parquet')
texts=db.execute('select a.file_sha,a.content,a.content_fetched,a.repo_full_name,a.path from read_parquet(?) a join targets t using(file_sha) where a.dedup_primary=1',[pattern]).fetchall()
results=[];examples=[]
for sha,text,fetched,repo,path in texts:
    status,meta,h=parse_content(text,sha,fetched)
    for scope,enc,serialized in db.execute('select scope,value_encoding,value_json from declarations where file_sha=?',[sha]).fetchall():
        value=meta.get('tags') if scope=='top' else meta.get('metadata',{}).get('tags')
        actual_enc,actual_json=encode_value(value)
        good=status=='parsed' and actual_enc==enc and json.loads(actual_json)==json.loads(serialized)
        results.append((sha,scope,status,enc,actual_enc,good,repo,path))
        # Preserve original header as evidence; never execute body text.
        header=text.split('---',2)[1] if text.startswith('---') else text[:1200]
        examples.append({'file_sha':sha,'scope':scope,'repository':repo,'path':path,'blob_url':f'https://api.github.com/repos/{repo}/git/blobs/{sha}','parsed_tags_json':serialized,'raw_frontmatter':header,'source_content_sha256':h})
csvout('tag_source_spotcheck.csv',['file_sha','scope','parse_status','export_encoding','reparsed_encoding','exact_value_match','repository','path'],results)
(OUT/'tag_source_examples.jsonl').write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in examples))
supp={'strict_list_policy':strict,'old_report_differences':diff,'registry_extra_counts':dict(states),'registry_nested_paths':len(holders),'source_spotcheck_requested_contents':len(ids),'source_spotcheck_found_contents':len(texts),'source_spotcheck_field_rows':len(results),'source_spotcheck_passed':sum(r[5] for r in results),'source_spotcheck_policy':'5 deterministic examples per anomaly kind, true empty labels, plus 30 md5-ordered content IDs; not random quality evaluation','note':'The lexical label empty is real source data in addition to the prior report using empty as a missing-value group.'}
(OUT/'supplement.json').write_text(json.dumps(supp,ensure_ascii=False,indent=2));print(json.dumps(supp,ensure_ascii=False,indent=2),flush=True)
assert len(texts)==len(ids) and all(r[5] for r in results)
