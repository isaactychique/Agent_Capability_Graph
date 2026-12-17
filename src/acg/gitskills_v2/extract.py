"""Extract declared strings by role. Unknown objects remain addressable in the source."""
import csv
import json
import re
from .normalize import parse_text, clean, SENSITIVE

DIRECT = {'tag':'tags','tags':'tags','keyword':'keywords','keywords':'keywords',
          'topic':'topics','topics':'topics'}
FACET = dict(zip('category categories domain domains subdomain subdomains edamtopics techniques techstack tools platforms language languages frameworks documenttypes technologies technology'.split(),
                 'category category domain domain subdomain subdomain edam_topic technique tech_stack tool platform language language framework document_type technology technology'.split()))
PHRASE = dict(zip('triggers trigger triggerkeywords activationkeywords whentouse intent usecases antitriggers whennottouse negativetriggers'.split(),
                  'trigger trigger trigger_keyword activation_keyword when_to_use intent use_case anti_trigger when_not_to_use negative_trigger'.split()))
CONTAINERS = {'activation','activationcriteria','context','routing','match','when','autotrigger','autoactivation','intentmatching','lookup','appliesto','activateson','activationhints','activationtriggers'}
DIRECT.update({k:'tags' for k in ('xtags','skillstags','metadata.clawdbot.tags','shareableskills.tags')})
FACET.update({'labels':'label','aliases':'skill_alias','scopetags':'scope_tag','profiletags':'profile_tag',
 'roletags':'role_tag','actiontags':'action_tag','gigabraintags':'gigabrain_tag','orthogonaltags':'orthogonal_tag',
 'seokeywords':'seo_keyword','taskkeywords':'task_keyword','categorytags':'category_tag'})
PHRASE.update({'triggerphrases':'trigger_phrase','intentkeywords':'trigger_keyword','autotriggerkeywords':'trigger_keyword',
 'routingkeywords':'trigger_keyword','autoactivatekeywords':'activation_keyword','intenttags':'trigger_keyword',
 'negativekeywords':'negative_trigger','excludekeywords':'negative_trigger','donotuse':'when_not_to_use',
 'avoidwhen':'when_not_to_use'})
CAP = dict(zip('capabilities capability actions action provides features task tasks purpose shortdescription edamoperation'.split(),
               'declared_capability declared_capability action action provides feature task task purpose short_description edam_operation'.split()))
REFERENCE = {'inputs','outputs','inputschema','outputschema','examples'}
CAP['capabilitytags']='declared_capability'
# Restrict top-level arbitrary objects to provider and catalog namespaces.
TOP_PROVIDERS=set('hermes openclaw clawdbot clawbot nexscope marketplace skill spec display discovery store taxonomy clawhub skillctl quantSkills polytoken palvia od lqai xkickstart'.lower().split())
NESTED=set('tags keywords topics category categories domain domains subdomain capabilities triggers triggerkeywords activationkeywords'.split())
FIELDS = set(DIRECT)|set(FACET)|set(PHRASE)|CONTAINERS|set(CAP)|REFERENCE
NEGATIVE = {'antitriggers','antitrigger','negativetriggers','negativetrigger','negative','exclude','exclusions','excludeexamples','excludekeywords','notfor','avoidwhen','avoidfor','avoid','whennottouse','donotuse','not','notwhen','avoidifcontains','negativekeywords','unless','notkeywords','excludes'}
LOCALE={'zh','en','he','fr','de','es','ja','ko','ru','it','pt','zhcn','zhtw','enus','cn'}
TEXT={'keywords','keyword','triggerkeywords','tags','phrases','phrase','intent','when','examples','example','usecase','description','title','query','queries','positive','exact','triggers','explicittriggers','activationkeywords','synonyms','querytypes','domainhints'}
TERM_KEYS={'label','name','items','concepts'}
def normfield(s):
    return re.sub('[-_ ]','',s).lower()

def default(key):
    if key in DIRECT: return 'keyword',DIRECT[key]
    if key in FACET: return 'classification',FACET[key]
    if key in CAP: return 'capability',CAP[key]
    if key in REFERENCE: return 'reference',key
    if key in CONTAINERS: return 'activation',key
    return ('exclusion' if key in NEGATIVE else 'activation'), PHRASE[key]

def subrole(group,kind,key):
    if key in LOCALE: return group,kind
    if group in ('activation','exclusion'):
        g='exclusion' if group=='exclusion' or key in NEGATIVE else group
        if key in NEGATIVE: return g,'negative_trigger'
        if key in ('keywords','keyword','triggerkeywords','activationkeywords'): return g,'trigger_keyword'
        if key in TEXT: return g,kind
    if group=='keyword':
        if key in TERM_KEYS: return group,kind
        if key in FACET: return 'classification',FACET[key]
        if key in ('trigger','triggers'): return 'activation','trigger'
    if group=='classification':
        if key in ('primary','secondary','primarytheme','secondarythemes','name','label','required','optional','allowed','native','mcp','rest','frontend','backend','infrastructure'):
            return group,kind
    if group=='capability' and key in ('name','title','description','purpose','capability','label','key','id'):
        return group,kind+'_'+key
    return None

def leaves(v,key,group,kind,path='',depth=0,encoded=False):
    """Emit role, kind, member pointer, raw text, issue. Never execute source text."""
    if depth>9:
        yield group,kind,path,None,'depth_limit'
        return
    if group=='reference':
        yield group,kind,path,None,'source_reference'
        return
    if isinstance(v,list):
        if not v: yield group,kind,path,None,'empty_list'
        for i,item in enumerate(v):
            yield from leaves(item,key,group,kind,path+'/'+str(i),depth+1,encoded)
    elif isinstance(v,dict):
        if not v: yield group,kind,path,None,'empty_object'
        for sub,item in v.items():
            f=normfield(sub)
            route=subrole(group,kind,f)
            ptr=path+'/'+sub.replace('~','~0').replace('/','~1')
            if depth==0 and key in CONTAINERS and f not in ('keyword','keywords','tags','triggers','explicittriggers','when','notfor','excludekeywords','category','domain'):
                continue
            if depth==0 and key=='routing' and f in ('category','domain'):
                route=('classification','routing_'+f)
            if route:
                yield from leaves(item,key,*route,ptr,depth+1,encoded)
            else:
                yield group,kind,ptr,None,'unmapped_object_key'
    elif isinstance(v,str):
        if key in CONTAINERS and not path: return
        if group not in ('keyword',) and not encoded and v.strip().startswith('['):
            try: obj=json.loads(v.strip())
            except (ValueError,RecursionError): obj=None
            if isinstance(obj,list):
                yield from leaves(obj,key,group,kind,path+'/@json',depth+1,True)
                return
        yield group,kind,path,v,None
    else:
        yield group,kind,path,None,'null' if v is None else 'non_string'

def extract(key,encoding,raw,name=None):
    if key in ('@nested','@graph'):
        if SENSITIVE.search(raw):
            yield ('reference','container','',0,None,None,None,'withheld','[]')
            return
        obj=json.loads(raw)
        if not isinstance(obj,dict): return
        for child,v in obj.items():
            f=normfield(child)
            if f not in NESTED and not (key=='@graph' and f=='skillareas'): continue
            prefix='/'+child.replace('~','~0').replace('/','~1')
            if key=='@graph':
                kind={'topics':'graph_topic','domains':'graph_domain','skillareas':'graph_area'}.get(f)
                if not kind: continue
                for _,_,path,s,err in leaves(v,f,'classification',kind,prefix):
                    base=term=None
                    flags=()
                    if not err: base,term,err,flags=clean(s,'identifier')
                    yield 'classification',kind,path,0,s,base,term,err,json.dumps(flags)
                continue
            for g,k,p,*rest in extract(f,'json',json.dumps(v,ensure_ascii=False),name):
                yield g,k,prefix+p,*rest
        return
    group,kind=default(key)
    if SENSITIVE.search(raw):
        yield (group,kind,'',0,None,None,None,'withheld','[]')
        return
    obj=json.loads(raw)
    if key in CONTAINERS and not isinstance(obj,dict): return
    if encoding=='typed_json':
        if obj.get('type')=='list':
            obj=[x.get('value') if x.get('type')=='string' else False for x in obj['items']]
        else:
            yield group,kind,'',0,None,None,None,'unsupported_encoding','[]'
            return
    # Only repair a whole list of word fragments when the original name corroborates it.
    if (key in DIRECT and isinstance(obj,list) and len(obj)>1 and isinstance(obj[0],str)
        and obj[0].isalnum() and all(isinstance(s,str) and re.fullmatch(r'-[a-zA-Z0-9]+',s) for s in obj[1:])
        and ''.join(obj)==name):
        base,term,status,flags=clean(name)
        yield group,kind,'',0,name,base,term,status,json.dumps(('exact_name_join',)+flags)
        return
    for g,k,p,s,issue in leaves(obj,key,group,kind):
        if issue:
            yield g,k,p,0,None,None,None,issue,'[]'
            continue
        if g=='keyword':
            parser,mode='labels','keyword'
        elif g=='classification':
            parser='labels' if k!='edam_topic' else 'prose'
            if k=='tool' and re.search(r'[(){}]|://',s): parser='prose'
            mode='uri' if k=='edam_topic' else 'identifier' if k in ('tool','technique','language','skill_alias','graph_topic','graph_domain','graph_area') else 'label'
        elif g=='capability' and k in ('declared_capability','action','feature','task','provides') and len(s)<=90 and not re.search(r'[,，、:;。/(){}\n]',s):
            parser,mode='prose','label'
        elif g=='capability' and k=='edam_operation':
            parser,mode='prose','uri'
        elif g in ('activation','exclusion') and k in ('trigger_keyword','activation_keyword'):
            parser,mode='labels','prose'
        else:
            parser,mode='prose','prose'
        for idx,(seg,fl,err) in enumerate(parse_text(s,parser)):
            base=term=None
            flags=()
            if not err:
                base,term,err,flags=clean(seg,mode)
            yield g,k,p,idx,seg,base,term,err,json.dumps(fl+flags,separators=(',',':'))

def stage(db,folder):
    """Batch import through a private, quoted CSV. Explicit types preserve e.g. 'null' and '001'."""
    path=folder/'temp.csv'
    with path.open('w',encoding='utf-8',newline='') as fp:
        out=csv.writer(fp,quoting=csv.QUOTE_NOTNULL,lineterminator='\n')
        rows=db.execute('SELECT file_sha,scope,field,field_key,value_encoding,value_json,content_name FROM selected')
        while batch:=rows.fetchmany(2048):
            for sha,scope,field,key,encoding,raw,name in batch:
                has=False
                for row in extract(key,encoding,raw,name):
                    out.writerow((sha,scope,field,*row))
                    has=True
                if not has:
                    out.writerow((sha,scope,field,*(default(key) if not key.startswith('@') else ('reference','container')),'',0,None,None,None,'no_supported_leaf','[]'))
    db.execute("""CREATE TABLE events AS SELECT * FROM read_csv(?,header=false,auto_detect=false,
        delim=',', quote='"', escape='"', new_line='\\n', nullstr='', allow_quoted_nulls=false,
        columns={'file_sha':'VARCHAR','scope':'VARCHAR','field':'VARCHAR','family':'VARCHAR','kind':'VARCHAR',
        'member_path':'VARCHAR','segment_index':'INTEGER','raw_segment':'VARCHAR','base':'VARCHAR',
        'normalized':'VARCHAR','status':'VARCHAR','flags_json':'VARCHAR'})""",[str(path)])
    path.unlink()
