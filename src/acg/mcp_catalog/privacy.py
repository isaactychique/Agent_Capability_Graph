"""Redact credential literals in public exports; retain source hashes privately."""
import hashlib
import json
import re
from urllib.parse import urlsplit,parse_qsl,urlencode,urlunsplit
from .common import canonical

SENSITIVE=re.compile(r'^(?:authorization|proxy-authorization|cookie|set-cookie|api[-_]?key|access[-_]?token|refresh[-_]?token|client[-_]?secret|password|credential|secret|token)$',re.I)
TOKEN=re.compile(r'\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,}|sk-proj-[A-Za-z0-9_-]{30,}|AKIA[A-Z0-9]{16})\b')


def scrub(value):
    changes=[]
    def replacement(original,path):
        changes.append(dict(path=path,original_sha256=hashlib.sha256(canonical(original).encode()).hexdigest()))
        return '[REDACTED]'
    def walk(v,path='$',parent=None):
        if isinstance(v,dict):
            secret_container=v.get('isSecret') is True or (isinstance(v.get('name'),str) and SENSITIVE.fullmatch(v['name']))
            out={}
            for k,item in v.items():
                child=path+'.'+k
                if item is not None and item != '[REDACTED]' and (isinstance(item,str) and SENSITIVE.fullmatch(k) or secret_container and k in ('value','default','defaultValue','examples')):
                    out[k]=replacement(item,child)
                else:out[k]=walk(item,child,v)
            return out
        if isinstance(v,list):return [walk(x,path+'['+str(i)+']') for i,x in enumerate(v)]
        if isinstance(v,str):
            if v.startswith(('http://','https://')):
                try:
                    u=urlsplit(v);pairs=parse_qsl(u.query,keep_blank_values=True)
                    changed=False;new=[]
                    for k,item in pairs:
                        if SENSITIVE.fullmatch(k) and item and item!='[REDACTED]':
                            new.append((k,replacement(item,path+'?'+k)));changed=True
                        else:new.append((k,item))
                    netloc=u.netloc
                    if u.username or u.password:
                        replacement(netloc,path+'.userinfo');netloc=u.hostname or ''
                        if u.port:netloc+=':'+str(u.port)
                        changed=True
                    if changed:v=urlunsplit((u.scheme,netloc,u.path,urlencode(new),u.fragment))
                except ValueError:pass
            return TOKEN.sub(lambda match:replacement(match.group(0),path),v)
        return v
    return walk(value),changes


def scrub_row(row,table):
    result=dict(row);journal=[]
    row_key=next((str(row[k]) for k in ('tool_id','target_id','server_id','attempt_id','page') if row.get(k) is not None),'unknown')
    for key,value in row.items():
        if key.endswith('_json') and isinstance(value,str):
            try:original=json.loads(value)
            except ValueError:continue
            cleaned,changes=scrub(original)
            if changes:result[key]=canonical(cleaned)
        elif isinstance(value,str):
            cleaned,changes=scrub(value)
            if changes:result[key]=cleaned
        else:continue
        for change in changes:journal.append(dict(table_name=table,row_key=row_key,column_name=key,**change))
    return result,journal
