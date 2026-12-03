"""Reproduce the exploratory co-occurrence groups from audit CSV."""
import argparse,pathlib,json,csv,duckdb
a=argparse.ArgumentParser();a.add_argument('out',type=pathlib.Path);p=a.parse_args().out
d=duckdb.connect()
d.execute("create table t as select distinct file_sha,normalized_tag from read_csv(?,all_varchar=true) where container_type='list'",[str(p/'tag_members_raw.csv')])
d.execute('create table top as select normalized_tag,count(*) n from t group by 1 order by n desc,normalized_tag limit 100')
d.execute('create table selected as select t.* from t join top using(normalized_tag)')
pairs=d.execute('select a.normalized_tag,b.normalized_tag,count(*) shared,min(x.n),min(y.n),count(*)::double/(min(x.n)+min(y.n)-count(*)) jaccard from selected a join selected b on a.file_sha=b.file_sha and a.normalized_tag<b.normalized_tag join top x on a.normalized_tag=x.normalized_tag join top y on b.normalized_tag=y.normalized_tag group by 1,2 order by jaccard desc,shared desc').fetchall()
with (p/'tag_cooccurrence_top100.csv').open('w',newline='') as f:
 w=csv.writer(f);w.writerow(['tag_a','tag_b','shared_contents','contents_a','contents_b','jaccard']);w.writerows(pairs)
parent={r[0]:r[0] for r in d.execute('select * from top').fetchall()}
def find(x):
 while parent[x]!=x:x=parent[x]
 return x
edges=[r for r in pairs if r[2]>=30 and r[5]>=.20]
for a,b,*_ in edges:parent[find(a)]=find(b)
groups={}
for t in sorted(parent):groups.setdefault(find(t),[]).append(t)
groups=sorted(groups.values(),key=lambda x:(-len(x),x))
with (p/'tag_cooccurrence_clusters.csv').open('w',newline='') as f:
 w=csv.writer(f);w.writerow(['exploratory_cluster','label_count','labels_json']);w.writerows((i+1,len(g),json.dumps(g,ensure_ascii=False)) for i,g in enumerate(groups))
meta={'population':'distinct content; union of both scopes; list string members only; top 100 labels by content frequency','similarity':'shared_contents / (contents_a + contents_b - shared_contents)','edge_rule':'shared_contents >= 30 AND Jaccard >= 0.20','clustering':'connected components, no semantic equivalence asserted','edges':len(edges),'components_including_singletons':len(groups),'multi_label_components':sum(len(g)>1 for g in groups),'top_pairs':pairs[:8],'clusters':groups}
(p/'tag_cooccurrence_method.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2))
