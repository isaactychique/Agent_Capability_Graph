"""Pure, deterministic cleaning. The result is stored directly in the data."""
import json
import re
import unicodedata as ud
from functools import lru_cache

# Whole labels only. No replacement inside longer terms or free text.
FORMS = {
    'ai': ('artificial intelligence', '人工智能', 'a.i.', 'a.i'),
    'machine learning': ('machinelearning', '机器学习'),
    'deep learning': ('deeplearning', '深度学习'),
    'natural language processing': ('自然语言处理',),
    'large language model': ('大语言模型',),
    'ci/cd': ('ci cd', 'cicd', 'ci / cd', 'continuous integration/continuous delivery'),
    'node.js': ('nodejs', 'node js'),
    'next.js': ('nextjs', 'next js'),
    'vue.js': ('vuejs', 'vue js'),
    'react.js': ('reactjs', 'react js'),
    'express.js': ('expressjs', 'express js'),
    'nuxt.js': ('nuxtjs', 'nuxt js'),
    'd3.js': ('d3js', 'd3 js'),
    'javascript': ('java script',),
    'typescript': ('type script',),
    'kubernetes': ('k8s',),
    'postgresql': ('postgres', 'postgre sql'),
    'github': ('git hub',),
    'gitlab': ('git lab',),
    'github actions': ('githubactions',),
    'devops': ('dev ops',),
    'web search': ('websearch',),
    'web scraping': ('webscraping',),
    'code review': ('codereview',),
    'prompt chain': ('提示词链',),
    'container validation': ('容器验证',),
    'unit testing': ('单元测试',),
    'data analysis': ('数据分析',),
    'computer vision': ('计算机视觉',),
    'text to speech': ('text2speech', '文本转语音'),
    'speech to text': ('speech2text', '语音转文字'),
}
REWRITE = {s: key for key, forms in FORMS.items() for s in forms}
# Require positive evidence in another source for ambiguous initials.
CONTEXT = {
    'ml': ('machine learning', r'(?i)\b(?:machine[ _-]learning|scikit[ _-]?learn|tensorflow|pytorch|automl|deep[ _-]learning|ml (?:models?|engineering|pipelines?|training|datasets?|algorithms?))\b|机器学习'),
    'nlp': ('natural language processing', r'(?i)\bnatural[ _-]language[ _-]processing\b|自然语言处理'),
    'tts': ('text to speech', r'(?i)\b(?:text[ _-]to[ _-]speech|speech synthesis)\b|语音合成|文本转语音'),
    'llm': ('large language model', r'(?i)\blarge[ _-]language[ _-]models?\b|大语言模型'),
}
# Width folding is limited to full-width ASCII. Preserve e.g. superscripts in technical labels.
WIDTH = {n:n-0xfee0 for n in range(0xff01,0xff5f)}
WIDTH.update({0xfeff:None,0x200b:None,0x00ad:None,0x2010:45,0x2011:45})
WS = re.compile(r'\s+')
SLUG = re.compile(r'[^\W_]+(?:[ ]*[-_][ ]*[^\W_]+| +[^\W_]+)+')
ID = re.compile(r'(?i)(?:.*[-_]\d.*|\d+[-_].*|[a-z]{2,3}[-_](?:us|gb|cn|tw|jp|hk|kr|ca|es|fr|pt|br|mx|de|it|ru|au|in|sg|hans|hant)|(?:cve|cwe|ghsa|iso|rfc|sha|utf|gpt|hmac|aes|tls|http|mitre)[-_].*)')
SENSITIVE = re.compile(r'(?i)(?:-----begin [\w ]*private key|(?<![a-z0-9])(?:gh[pousr]_|github_pat_|sk-(?:live-|proj-|ant-)?|xox[baprs]-)[a-z0-9_-]{20,}|AKIA[A-Z0-9]{16}|eyJ[\w-]{12,}\.[\w-]{10,}\.[\w-]{8,}|(?:authorization|proxy-authorization|x-api-key)\s*["\x27]?\s*[:=]|(?:password|access_token|api[_-]?key|client_secret|secret_key)\s*["\x27]?\s*[:=]\s*["\x27]?[^\s",}]{6,}|(?:://[^/":\s]+:[^/\s]+@)|\bBearer [a-z0-9._-]{12,})')
BAD = {'', '-', '--', '...', 'n/a', 'null', 'none', 'undefined', 'tbd', 'insert domain', 'your tags here', 'tag1', 'tag2', 'tag3', 'keyword1', 'keyword2', 'keyword3'}
DELIM = re.compile('[,，、]')
QUOTES = {'"':'"', "'":"'", '“':'”', '‘':'’', '\x60':'\x60'}
def unquote(s):
    if len(s)>1 and QUOTES.get(s[0])==s[-1] and s.count(s[0])==(2 if s[0]==s[-1] else 1):
        return s[1:-1].strip()
    return s

def parse_text(s, mode):
    """Emit (raw segment, rule flags, issue). Only parse inert, bounded list syntax."""
    t=s.strip()
    flags=()
    if mode=='prose':
        yield s, flags, None
        return
    if mode=='labels' and '\n' in t:
        lines=[l.strip() for l in t.splitlines() if l.strip()]
        if len(lines)>1 and all(re.match(r'^[-*•]\s+',l) for l in lines):
            for line in lines:
                for seg,fl,err in parse_text(line[2:],'list'):
                    yield seg, ('bullets',)+fl,err
            return
    if mode=='labels' and len(t)>1 and t[0]=='[':
        try:
            v=json.loads(t)
        except (ValueError,RecursionError):
            if not t.endswith(']') or re.search(r'[\[\]{}]',t[1:-1]) or not DELIM.search(t):
                yield s,(), 'malformed_array'
                return
            t=t[1:-1].strip()
            flags=('flat_brackets',)
        else:
            if not v:
                yield None,('json_array',),'empty_list'
            for item in v:
                if isinstance(item,str):
                    for seg,fl,err in parse_text(item,'list'):
                        yield seg, ('json_array',)+fl,err
                else:
                    yield None,('json_array',),'non_string_member'
            return
    if mode=='labels' and t.startswith('{'):
        yield s,(), 'object_like'
        return
    if mode=='labels' and t.startswith('"') and unquote(t)!=t and DELIM.search(t):
        t=unquote(t)
        flags+=('quoted_list',)
    if mode in ('labels','list'):
        if '|' in t and t.count('|')>=2 and not re.search(r'[\[\](){}\\/]',t):
            t=t.replace('|',',')
            flags+=('pipe_list',)
        if DELIM.search(t):
            flags+=('comma_split',)
            for el in DELIM.split(t):
                yield el,flags,None
            return
    yield t if flags else s,flags,None

@lru_cache(maxsize=200000)
def clean(raw,mode='keyword'):
    flags=[]
    s=ud.normalize('NFC',raw)
    if mode!='prose':
        s=s.translate(WIDTH)
    if raw!=s: flags.append('unicode')
    p=WS.sub(' ',s).strip()
    if p!=s: flags.append('whitespace')
    if mode!='prose' and unquote(p)!=p:
        p=unquote(p)
        flags.append('quotes')
    if not p: return None,None,'empty',tuple(flags)
    if mode=='prose':
        return p,p,'kept',tuple(flags)
    if mode=='uri':
        if not re.fullmatch(r'https?://edamontology\.org/(?:operation|topic)_\d+',p):
            return p,None,'check_uri',tuple(flags)
        return p,p,'kept',tuple(flags)
    if re.match(r'^[a-zA-Z]+://',p):
        return p,None,'external_url',tuple(flags)
    k=ud.normalize('NFC',p.casefold())
    if p!=k: flags.append('casefold')
    base=k
    if mode=='keyword' and k in ('a.i.','a.i'):
        return base,'ai','kept',tuple(flags+['whole_label'])
    if k in BAD or re.fullmatch(r'<[^>]+>|\$\{.*\}|\{\{.*\}\}',k):
        return base,None,'placeholder',tuple(flags)
    if len(k)>100 or len(k.split())>14 or (mode=='keyword' and len(k.split())>=8 and k.count('-')>=3):
        return base,None,'long_label',tuple(flags)
    if not any(c.isalnum() for c in k) or re.search(r'[\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]',k):
        return base,None,'symbols_or_control',tuple(flags)
    if re.search(r'[\[\]{}<>|]',k) or k.count('(')!=k.count(')') or k.count('"')%2:
        return base,None,'unresolved_structure',tuple(flags)
    if mode=='keyword' and re.fullmatch(r'-[a-z][a-z0-9]*',k):
        return base,None,'fragment',tuple(flags)
    if mode=='keyword' and k.endswith('.') and k.count('.')==1 and (' ' in k or len(k)>5):
        k=k[:-1].rstrip()
        flags.append('final_period')
    if mode=='identifier':
        return p,p,'kept',tuple(f for f in flags if f!='casefold')
    if ('-' in k or '_' in k) and SLUG.fullmatch(k) and not ID.fullmatch(k):
        n=re.sub(r' *[-_] *',' ',k)
        if n!=k:
            flags.append('word_separator')
            k=n
    if mode=='keyword' and len(k.split())>10:
        return base,None,'long_label',tuple(flags)
    if mode=='keyword' and (len(k.split())>=6 or (len(base.split())>=3 and base.count('-')+base.count('_')>=2)):
        flags.append('possible_list')
    if k in REWRITE:
        k=REWRITE[k]
        flags.append('whole_label')
    return base,k,'kept',tuple(flags)
