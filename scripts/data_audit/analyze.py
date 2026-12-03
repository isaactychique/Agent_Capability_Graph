"""Local, offline evidence audit. No source mutation, network access or tool execution.
Run with --release DIR --registry DIR --out NEW_DIR. Python + duckdb required.
"""
import argparse, csv, hashlib, json, re, collections, urllib.parse
from pathlib import Path
import duckdb

ap=argparse.ArgumentParser();ap.add_argument('--release',type=Path,required=True);ap.add_argument('--registry',type=Path,required=True);ap.add_argument('--out',type=Path,required=True)
args=ap.parse_args();out=args.out;out.mkdir(parents=True,exist_ok=False)
db=duckdb.connect();checks=[]
def check(name,actual,expected):
    checks.append(dict(check=name,actual=actual,expected=expected,passed=actual==expected))
def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
def csvout(name,fields,rows):
    with (out/name).open('w',encoding='utf-8',newline='') as f:
        w=csv.writer(f);w.writerow(fields);w.writerows(rows)
def export(query,name):
    dest=str(out/name).replace("'","''")
    db.execute(f"COPY ({query}) TO '{dest}' (FORMAT {'PARQUET, COMPRESSION ZSTD' if name.endswith('.parquet') else 'CSV, HEADER TRUE'})")
def scalar(q):return db.execute(q).fetchone()[0]
manifest=json.loads((args.release/'manifest.json').read_text());source_hashes={}
for stem in ['contents','occurrences','repositories','metadata_fields']:
    p=args.release/(stem+'.parquet');h=digest(p);source_hashes[p.name]=h
    check('source_sha256:'+p.name,h,manifest['assets'][p.name]['sha256'])
    db.execute(f"CREATE VIEW {stem} AS SELECT * FROM read_parquet('{str(p).replace(chr(39),chr(39)*2)}')")
    check('row_count:'+stem,scalar('select count(*) from '+stem),manifest['checks'][stem])
check('content_unique_key',scalar('select count(*)-count(distinct file_sha) from contents'),0)
check('repository_unique_key',scalar('select count(*)-count(distinct repo_full_name) from repositories'),0)
check('occurrence_content_orphans',scalar('select count(*) from occurrences o anti join contents c using(file_sha)'),0)
check('occurrence_repository_orphans',scalar('select count(*) from occurrences o anti join repositories r using(repo_full_name)'),0)
check('field_content_orphans',scalar('select count(*) from metadata_fields f anti join contents c using(file_sha)'),0)
check('field_duplicate_keys',scalar('select count(*) from (select file_sha,scope,field,count(*) n from metadata_fields group by all having n>1)'),0)
check('field_invalid_json',scalar('select count(*) from metadata_fields where not json_valid(value_json)'),0)
print('Source files and joins checked',flush=True)

# Tags: retain all source declarations, separate non-string list members, and never split prose.
rows=db.execute("select file_sha,scope,value_type,value_encoding,value_state,value_json from metadata_fields where field='tags' order by file_sha,scope").fetchall()
export("select * from metadata_fields where field='tags'",'tag_declarations.parquet')
members=[];declarations=[];anomalies=[];typecounts=collections.Counter();rawsets=collections.defaultdict(set)
def anomaly(sha,scope,kind,value):anomalies.append((sha,scope,kind,json.dumps(value,ensure_ascii=False)))
for sha,scope,typ,enc,state,raw in rows:
    value=json.loads(raw);typecounts[(scope,typ,enc,state)]+=1;tokens=[];bad=0;empty=0;dups=0
    if typ=='list':
        if enc=='json':items=[('string' if isinstance(v,str) else 'null' if v is None else 'boolean' if isinstance(v,bool) else type(v).__name__,v) for v in value]
        else:items=[(v['type'],v.get('value',v)) for v in value['items']]
        if not items:anomaly(sha,scope,'empty_list',value)
        for it,v in items:
            if it!='string':bad+=1;anomaly(sha,scope,'non_string_member:'+it,v);continue
            if not v.strip():empty+=1;anomaly(sha,scope,'blank_string_member',v);continue
            tokens.append(v)
    elif typ=='string':
        if value.strip():tokens=[value];anomaly(sha,scope,'scalar_string_preserved_whole',value)
        else:empty+=1;anomaly(sha,scope,'empty_string',value)
    else:bad+=1;anomaly(sha,scope,'non_tag_declaration:'+typ,value)
    norm=[v.strip().casefold() for v in tokens];dups=len(norm)-len(set(norm))
    if dups:anomaly(sha,scope,'duplicate_normalized_members',tokens)
    for v in set(tokens):
        n=v.strip().casefold();rawsets[scope].add(v)
        members.append((sha,scope,v,n,typ))
        if len(n)>80:anomaly(sha,scope,'long_label_over_80_chars',v)
        if typ=='string' and (',' in v or ';' in v or '\n' in v):anomaly(sha,scope,'scalar_delimiter_not_split',v)
    declarations.append((sha,scope,typ,enc,state,len(tokens),len(set(norm)),bad,empty,dups))
csvout('tag_members_raw.csv',['file_sha','scope','raw_tag','normalized_tag','container_type'],members)
csvout('tag_declaration_audit.csv',['file_sha','scope','type','encoding','state','nonblank_string_members','unique_normalized_members','nonstring_members_or_declaration','blank_members','duplicate_normalized_members'],declarations)
csvout('tag_anomalies.csv',['file_sha','scope','issue','value_json'],anomalies)
csvout('tag_types.csv',['scope','value_type','encoding','state','declarations'],[(*k,v) for k,v in sorted(typecounts.items())])
db.execute('create table tagraw as select * from read_csv(?, all_varchar=true)',[str(out/'tag_members_raw.csv')])
db.execute('create table tags as select distinct file_sha,scope,normalized_tag from tagraw')
db.execute("create table tags_union as select distinct file_sha,normalized_tag from tags")
export('select * from tags order by scope,normalized_tag,file_sha','tags_normalized.parquet')
export('select * from tags_union order by normalized_tag,file_sha','tags_union.parquet')
db.execute("create table frequencies as select scope,normalized_tag,count(*) contents from tags group by all union all select 'union',normalized_tag,count(*) from tags_union group by normalized_tag")
export('select * from frequencies order by scope,contents desc,normalized_tag','tag_frequencies.csv')
export('select scope,normalized_tag,count(distinct raw_tag) raw_variants from tagraw group by all having count(distinct raw_tag)>1 order by raw_variants desc','tag_normalization_collisions.csv')
export("select f.*,c.representative_repository,c.representative_path,c.name,c.parse_status from tags f join contents c using(file_sha) qualify row_number() over(partition by scope,normalized_tag order by file_sha)<=2",'tag_evidence_examples.parquet')
tag_summary={}
for scope in ['top','metadata','union']:
    table='tags_union' if scope=='union' else f"(select * from tags where scope='{scope}')"
    dec=[r for r in declarations if scope=='union' or r[1]==scope]
    tag_summary[scope]={'declarations':len(dec) if scope!='union' else len({r[0] for r in dec}),'contents_with_usable_tags':scalar(f'select count(distinct file_sha) from {table}'),'distinct_raw_strings':len(set.union(*rawsets.values())) if scope=='union' else len(rawsets[scope]),'distinct_normalized_tags':scalar(f'select count(distinct normalized_tag) from {table}'),'content_tag_pairs':scalar(f'select count(*) from {table}'),'singleton_tags':scalar(f"select count(*) from frequencies where scope='{scope}' and contents=1"),'top20':db.execute(f"select normalized_tag,contents from frequencies where scope='{scope}' order by contents desc,normalized_tag limit 20").fetchall()}
check('top_tag_declarations',sum(r[1]=='top' for r in declarations),121798)
check('metadata_tag_declarations',sum(r[1]=='metadata' for r in declarations),24076)
check('tag_members_have_contents',scalar('select count(*) from tags anti join contents using(file_sha)'),0)
check('union_pairs_no_duplicates',scalar('select count(*)-count(distinct (file_sha,normalized_tag)) from tags_union'),0)
tag_summary['scope_overlap_contents']=scalar("select count(*) from (select distinct file_sha from tags where scope='top' intersect select distinct file_sha from tags where scope='metadata')")
tag_summary['scope_overlap_labels']=scalar("select count(*) from (select distinct normalized_tag from tags where scope='top' intersect select distinct normalized_tag from tags where scope='metadata')")
tag_summary['anomaly_counts']=dict(collections.Counter(r[2] for r in anomalies))
# Exact-label thematic proposals: intentionally not an automatic capability classifier.
group_rules={
 'AI与Agent':['ai','ai-ml','llm','agent','agents','mcp','openclaw','machine-learning','prompt-engineering'],
 '安全与合规':['security','mitre-attack','compliance','threat-hunting','authentication','cybersecurity','vulnerability','encryption'],
 '软件开发':['api','python','backend','frontend','typescript','react','architecture','cli','javascript','coding','development'],
 '测试与质量':['testing','debugging','quality','code-review','unit-testing'],
 '基础设施与运维':['kubernetes','linux','devops','azure','aws','monitoring','deployment','ubuntu','docker','cloud','terraform'],
 '数据与分析':['database','analysis','data','analytics','sql','postgresql'],
 '写作与文档':['writing','drafting','documentation','technical-writing'],
 '工作流与效率':['automation','workflow','productivity','planning'],
 '商业与产品':['saas','sales','product','marketing','business'],
 '设计':['design','ui','ux'],
 '研究与教育':['research','education'],
 '元标签与来源':['skill','artifact/skill','domain/skills','source/skills-antigravity','community'],
}
gr=[(g,t) for g,ts in group_rules.items() for t in ts];csvout('tag_theme_rules.csv',['proposed_theme','exact_normalized_tag'],gr)
db.execute('create table themes as select * from read_csv(?,all_varchar=true)',[str(out/'tag_theme_rules.csv')])
export("select t.normalized_tag,f.contents,h.proposed_theme from (select distinct normalized_tag from tags_union) t join frequencies f on f.normalized_tag=t.normalized_tag and f.scope='union' left join themes h on t.normalized_tag=h.exact_normalized_tag order by f.contents desc",'tag_theme_proposals.csv')
export('select h.proposed_theme,count(distinct t.normalized_tag) matched_labels,count(distinct t.file_sha) contents from tags_union t join themes h on t.normalized_tag=h.exact_normalized_tag group by h.proposed_theme order by contents desc','tag_theme_coverage.csv')
tag_summary['theme_matched_contents']=scalar('select count(distinct file_sha) from tags_union t join themes h on t.normalized_tag=h.exact_normalized_tag')
tag_summary['theme_matched_labels']=scalar('select count(distinct normalized_tag) from tags_union t join themes h on t.normalized_tag=h.exact_normalized_tag')
tag_summary['theme_unmatched_contents']=scalar('select count(distinct file_sha) from tags_union')-tag_summary['theme_matched_contents']
# Occurrence weighting is a separate measure; no repository-level assertion is inherited by content.
export('select t.normalized_tag,count(*) file_occurrences,count(distinct o.repo_full_name) repositories from tags_union t join occurrences o using(file_sha) group by t.normalized_tag order by file_occurrences desc','tag_occurrence_weighted.csv')
export("select a.*,c.representative_repository,c.representative_path,c.name from read_csv('"+str(out/'tag_anomalies.csv')+"',all_varchar=true) a join contents c using(file_sha) qualify row_number() over(partition by issue order by file_sha,scope)<=5",'tag_anomaly_examples.csv')
print('Tags computed',tag_summary['union']['distinct_normalized_tags'],flush=True)

# Registry: validate the saved response chain and preserve each source object unchanged.
servers=[];packages=[];remotes=[];pages=[];rissues=[];fieldstates=collections.Counter();types=collections.Counter();statuses=collections.Counter();schemas=collections.Counter();desc_groups=collections.defaultdict(list);repo_groups=collections.defaultdict(list);endpoint_groups=collections.defaultdict(set);namespace=collections.Counter();topkeys=collections.Counter();next_cursor=None;url_seen=set()
fields=['name','description','version','title','repository','websiteUrl','packages','remotes','icons','$schema']
def state(d,k):
    if k not in d:return 'absent'
    v=d[k]
    if v is None:return 'null'
    if v in ('',[],{}) or isinstance(v,str) and not v.strip():return 'empty'
    return 'nonempty'
def typename(x):return 'null' if x is None else 'boolean' if isinstance(x,bool) else type(x).__name__
def repo_key(url):
    if not isinstance(url,str) or not url:return ''
    z=urllib.parse.urlsplit(url);path=z.path.rstrip('/');path=path[:-4] if path.endswith('.git') else path
    return z.netloc.lower()+path # path case retained; grouping is lexical, not entity merging
files=sorted(args.registry.glob('page-*.json'))
for ix,p in enumerate(files):
    snap=json.loads(p.read_text());data=snap['data'];query=urllib.parse.parse_qs(urllib.parse.urlsplit(snap['url']).query)
    check('page_index:'+str(ix),p.name,f'page-{ix:04}.json')
    check('page_filter:'+str(ix),query.get('version'),['latest'])
    check('page_cursor_chain:'+str(ix),query.get('cursor',[None])[0],next_cursor)
    check('page_count:'+str(ix),data['metadata'].get('count'),len(data['servers']))
    check('page_url_unique:'+str(ix),snap['url'] in url_seen,False);url_seen.add(snap['url'])
    next_cursor=data['metadata'].get('nextCursor');pages.append((p.name,snap['url'],len(data['servers']),next_cursor,digest(p)))
    for j,response in enumerate(data['servers']):
        s=response['server'];meta=response.get('_meta',{}).get('io.modelcontextprotocol.registry/official',{});name=s.get('name');version=s.get('version');rid=name+'@'+version
        for k in fields:fieldstates[(k,state(s,k))]+=1
        for k,v in s.items():types[(k,typename(v))]+=1;topkeys[k]+=1
        status=meta.get('status','unknown');statuses[status]+=1;schemas[s.get('$schema','absent')]+=1;namespace[name.split('/')[0]]+=1
        if meta.get('isLatest') is not True:rissues.append((rid,'isLatest_not_true',str(meta.get('isLatest')),p.name,j))
        desc=s.get('description');desc=desc if isinstance(desc,str) else ''
        if not desc.strip():rissues.append((rid,'missing_or_empty_description','',p.name,j))
        elif len(desc.strip())<30:rissues.append((rid,'short_description_lt30',desc,p.name,j))
        if re.search(r'\b(?:placeholder|todo|replace with|test server)\b',desc,re.I):rissues.append((rid,'description_review_keyword',desc,p.name,j))
        if desc:desc_groups[desc].append(rid)
        repository=s.get('repository');repo=repository.get('url','') if isinstance(repository,dict) else '';rk=repo_key(repo)
        if rk:repo_groups[rk].append(rid)
        pa=s.get('packages') or [];rems=s.get('remotes') or []
        if not pa and not rems:rissues.append((rid,'no_package_or_remote','',p.name,j))
        for pi,v in enumerate(pa):packages.append((name,version,pi,v.get('registryType'),v.get('identifier'),v.get('version'),v.get('transport',{}).get('type'),json.dumps(v,ensure_ascii=False)))
        for ri,v in enumerate(rems):
            url=v.get('url','');remotes.append((name,version,ri,v.get('type'),url,json.dumps(v,ensure_ascii=False)))
            if url:endpoint_groups[url].add(name)
            if not isinstance(url,str) or urllib.parse.urlsplit(url).scheme not in ('http','https'):rissues.append((rid,'remote_url_non_http_or_missing',str(url),p.name,j))
        servers.append((name,version,status,meta.get('isLatest'),s.get('title'),desc,repo,s.get('websiteUrl'),len(pa),len(rems),name.split('/')[0],s.get('$schema'),meta.get('publishedAt'),meta.get('updatedAt'),p.name,j,json.dumps(response,ensure_ascii=False)))
check('terminal_cursor',next_cursor,None)
check('registry_name_unique',len(servers)-len({r[0] for r in servers}),0)
check('registry_name_version_unique',len(servers)-len({r[:2] for r in servers}),0)
prior=json.loads((args.registry/'summary.json').read_text());check('registry_recomputed_rows',len(servers),prior['rows'])
csvout('registry_source_pages.csv',['page','request_url','rows','next_cursor','sha256'],pages)
csvout('registry_servers.csv',['name','version','status','is_latest','title','description','repository_url','website_url','package_count','remote_count','namespace','schema_url','published_at','updated_at','source_page','source_row_zero_based','raw_response_json'],servers)
csvout('registry_packages.csv',['name','server_version','package_index','registry_type','identifier','package_version','transport_type','raw_package_json'],packages)
csvout('registry_remotes.csv',['name','server_version','remote_index','transport_type','url','raw_remote_json'],remotes)
for stem in ['registry_servers','registry_packages','registry_remotes']:
    db.execute(f'create table {stem} as select * from read_csv(?,all_varchar=true)',[str(out/(stem+'.csv'))])
    integer_columns={'registry_servers':['package_count','remote_count','source_row_zero_based'],'registry_packages':['package_index'],'registry_remotes':['remote_index']}[stem]
    for column in integer_columns:db.execute(f'alter table {stem} alter {column} type BIGINT')
    if stem=='registry_servers':db.execute(f'alter table {stem} alter is_latest type BOOLEAN')
    export('select * from '+stem,stem+'.parquet')
csvout('registry_field_states.csv',['field','state','server_records'],[(*k,v) for k,v in sorted(fieldstates.items())])
csvout('registry_field_types.csv',['field','json_type','server_records'],[(*k,v) for k,v in sorted(types.items())])
csvout('registry_issues.csv',['name_version','issue','observed_value','source_page','source_row_zero_based'],rissues)
csvout('registry_namespaces.csv',['namespace','registered_names'],namespace.most_common())
csvout('registry_repository_groups.csv',['lexical_repository_key','registered_names','example_names'],[(k,len(v),json.dumps(v[:5])) for k,v in sorted(repo_groups.items(),key=lambda x:-len(x[1]))])
csvout('registry_identical_descriptions.csv',['description','registered_names','example_names'],[(k,len(v),json.dumps(v[:5])) for k,v in sorted(desc_groups.items(),key=lambda x:-len(x[1])) if len(v)>1])
csvout('registry_shared_endpoints.csv',['exact_url','registered_names','example_names'],[(k,len(v),json.dumps(sorted(v)[:5])) for k,v in sorted(endpoint_groups.items(),key=lambda x:-len(x[1])) if len(v)>1])
csvout('registry_issue_examples.csv',['name_version','issue','observed_value','source_page','source_row_zero_based'],[row for kind in sorted({r[1] for r in rissues}) for row in [r for r in rissues if r[1]==kind][:5]])
registry_summary={'collection':prior,'recomputed_records':len(servers),'statuses':dict(statuses),'field_states':{k:{state:fieldstates[k,state] for state in ['absent','null','empty','nonempty']} for k in fields},'package_rows':len(packages),'remote_rows':len(remotes),'both_packages_and_remotes':sum(bool(r[8]) and bool(r[9]) for r in servers),'neither_packages_nor_remotes':sum(not r[8] and not r[9] for r in servers),'schemas':dict(schemas),'distinct_lexical_repository_keys':len(repo_groups),'repository_groups_multiple_names':sum(len(v)>1 for v in repo_groups.values()),'names_in_shared_repository_groups':sum(len(v) for v in repo_groups.values() if len(v)>1),'identical_description_groups':sum(len(v)>1 for v in desc_groups.values()),'names_in_identical_description_groups':sum(len(v) for v in desc_groups.values() if len(v)>1),'shared_endpoint_groups':sum(len(v)>1 for v in endpoint_groups.values()),'namespace_count':len(namespace),'top_namespaces':namespace.most_common(10),'issue_counts':dict(collections.Counter(r[1] for r in rissues)),'package_registry_types':dict(collections.Counter(r[3] for r in packages)),'remote_transport_types':dict(collections.Counter(r[3] for r in remotes)),'no_server_runtime_requests':True}
check('registry_package_child_counts',sum(r[8] for r in servers),len(packages));check('registry_remote_child_counts',sum(r[9] for r in servers),len(remotes))
check('registry_status_partition',sum(statuses.values()),len(servers))
summary={'analysis_date':'2026-12-03','gitskills_revision':manifest['dataset_revision'],'gitskills_source_hashes':source_hashes,'gitskills_counts':manifest['checks'],'gitskills_parse_status':manifest['parse_status'],'tags':tag_summary,'registry':registry_summary,'checks_passed':sum(r['passed'] for r in checks),'checks_total':len(checks),'limitations':['Registry is the saved 2026-12-02 latest-only traversal, not all history or a live 2026-12-03 count.','Registry crawl is not an atomic snapshot. Page continuity does not rule out concurrent updates.','GitSkills release file hashes and table integrity rechecked; original upstream Markdown was not all reparsed in this run.','Tag labels are source declarations, not capabilities; thematic mappings are limited exact-label proposals.','No endpoints or packages executed; active status is a registry label, not a test result.']}
(out/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
(out/'validation.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2))
(out/'analysis_source_manifest.json').write_text(json.dumps({'script_sha256':digest(Path(__file__)),'release_manifest_sha256':digest(args.release/'manifest.json'),'registry_summary_sha256':digest(args.registry/'summary.json'),'source_file_hashes':source_hashes},indent=2))
print('DONE',summary['checks_passed'],summary['checks_total'],flush=True)
if any(not r['passed'] for r in checks):raise SystemExit('Validation failures: inspect validation.json')
