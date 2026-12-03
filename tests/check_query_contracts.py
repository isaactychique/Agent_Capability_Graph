import json,sys
from pathlib import Path
from rdflib import Graph,Literal
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root/'src'))
base='''@prefix a: <urn:acg:ontology:> . @prefix s: <https://schema.org/> . @prefix e: <https://example.org/> .
e:search a a:MCPTool ; s:name "search" ; a:hasCapabilityAssertion e:claim .
e:claim a:assertedCapability e:web . e:web a:capabilityAction "search" ; a:capabilityObject "web page" .
e:fetch a a:MCPTool ; a:hasCapabilityAssertion e:fetchClaim . e:fetchClaim a:assertedCapability e:fetchTask .
e:fetchTask a:capabilityAction "fetch" ; a:capabilityObject "web" .
e:docs a a:MCPTool ; a:hasCapabilityAssertion e:docsClaim . e:docsClaim a:assertedCapability e:docsTask .
e:docsTask a:capabilityAction "search" ; a:capabilityObject "AWS documentation" .
e:skill a a:AgentSkill ; s:name "code" ; s:description "Work with C++ files" ; a:supportingFile "scripts/run.py" .
e:boolObs a a:MetadataObservation ; a:observesEntity e:skill ; a:observedFieldName "user-invocable" ; a:hasObservedValue false .
e:emptyObs a a:MetadataObservation ; a:observesEntity e:skill ; a:observedFieldName "tags" ; a:hasObservedValue "" .
'''
g=Graph().parse(data=base,format='turtle')
def run(name,params=None):
 s=(root/'queries'/name).read_text()
 for k,v in (params or {}).items():s=s.replace(k, v if k=='__FORMAT__' else Literal(v).n3())
 return list(g.query(s))
checks=[]
def check(name,condition):checks.append({'check':name,'passed':bool(condition)});assert condition,name
rows=run('cq01_web_search.rq');check('CQ01 includes a tool without a server or source',len(rows)==1 and str(rows[0].tool)=='https://example.org/search')
check('CQ01 explanation preserves tool membership',{str(x.tool) for x in run('tools_for_web_search.rq')}=={str(x.tool) for x in rows})
check('CQ05 searches tools independently of server or source',len(run('cq05_tools_by_action.rq',{'__ACTION__':'search'}))==2)
check('CQ02 treats C++ as a literal format without source requirement',len(run('cq02_skill_formats.rq',{'__FORMAT__':'C++'}))==1)
check('CQ16 accepts a path-only bundle record',len(run('cq16_skill_bundles.rq',{'__BUNDLE__':'scripts'}))==1)
check('CQ16 rejects a different requested bundle',len(run('cq16_skill_bundles.rq',{'__BUNDLE__':'assets'}))==0)
check('CQ23 retains explicit false without source requirement',len(run('cq23_skill_invocation.rq',{'__FIELD__':'user-invocable'}))==1)
check('CQ21 excludes empty declarations from answers',len(run('cq21_skill_tags.rq',{'__FIELD__':'tags'}))==0)
p=root/'reports/queries/contract_checks.json';p.write_text(json.dumps({'scope':'Synthetic query contracts; not corpus relevance judgments or complete semantic validation','checks':checks},indent=2)+'\n')
print(f'{len(checks)} targeted query contract checks passed')

# Static term-declaration alignment, excluding occurrences inside namespace URIs.
import re
from rdflib import URIRef
ontology=Graph().parse(root/'ontology/acg.ttl'); alignment=[]
for path in sorted((root/'queries').glob('cq*.rq')):
    terms=set(re.findall(r'(?<![:\w])acg:([A-Za-z][A-Za-z0-9]*)',path.read_text()))
    unknown=[term for term in sorted(terms) if not any(ontology.triples((URIRef('urn:acg:ontology:'+term),None,None)))]
    alignment.append({'query':path.name,'undeclared_acg_terms':unknown})
(root/'reports/queries/ontology_alignment.json').write_text(json.dumps(alignment,indent=2)+'\n')
assert not any(item['undeclared_acg_terms'] for item in alignment)
print('All numbered-query ACG terms are declared in the ontology')
