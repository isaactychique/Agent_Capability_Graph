"""Synthetic boundary fixtures. The published examples are drawn from real rows."""
import json
import unittest
import duckdb
from acg.gitskills_v2.normalize import clean, FORMS
from acg.gitskills_v2.extract import extract, normfield
from acg.gitskills_v2.aggregate import context_rules

def rows(v,k='tags'): return list(extract(normfield(k),'json',json.dumps(v,ensure_ascii=False)))
def words(v,k='tags'): return [r[6] for r in rows(v,k) if r[7]=='kept']
class Labels(unittest.TestCase):
    def test_phrase(self):
        for s in ['Machine learning','Machine-Learning',' machine_learning ','machine \t   LEARNING','machine‑learning','ＭＡＣＨＩＮＥ＿ＬＥＡＲＮＩＮＧ']:
            self.assertEqual(words(s),['machine learning'])
    def test_fullwidth(self):
        self.assertEqual(words(' AI ，人工智能、ｅ２ｅ-testing，,  '),['ai','ai','e2e testing'])
    def test_nfc(self):
        self.assertEqual(words('Cafe\u0301, CAFÉ'),['café','café'])
    def test_list(self):
        self.assertEqual(words(['one,two','t h r e e',7,False,None]),['one','two','t h r e e'])
    def test_lists_as_text(self):
        self.assertEqual(words('["CI_CD", "CI/CD", "Docker，容器", 1, null]'),['ci/cd','ci/cd','docker','容器'])
        self.assertEqual(words('[AWS, IAM, access-control]'),['aws','iam','access control'])
        self.assertEqual(words("['test', 'hello world']"),['test','hello world'])
    def test_bullets(self):
        self.assertEqual(words('- JavaScript\n- code-review\n- DevOps'),['javascript','code review','devops'])
    def test_no_spaces_as_list_boundaries(self):
        self.assertEqual(words('data analysis machine learning'),['data analysis machine learning'])
    def test_numbers(self):
        self.assertEqual(words([64,'64',True,False]),['64'])
        self.assertEqual(rows(None)[0][7],'null')
    def test_locales(self):
        self.assertEqual(words({'en':['testing'],'zh':['测试'],'unknown':17},'key words'),['testing','测试'])
    def test_structure(self):
        self.assertEqual(words({'id':123,'priority':4,'config':{'token':'example'}}),[])
        self.assertEqual(rows('[broken, data')[0][7],'malformed_array')
        self.assertEqual(words('{a: b, c: d}'),[])
    def test_repair(self):
        s='["machine","-learning","-engineer"]'
        self.assertEqual(list(extract('tags','json',s,'machine-learning-engineer'))[0][6],'machine learning engineer')
        self.assertNotEqual(list(extract('tags','json',s,'other'))[0][6],'machine learning engineer')
    def test_source_encoding(self):
        s='{"type":"list","items":[{"type":"string","value":"hello"},{"type":"date","value":"2026-01-02"}]}'
        self.assertEqual([r[6] for r in extract('tags','typed_json',s)],['hello',None])
    def test_technical(self):
        for s in ['C++','C#','CI/CD','A/B','Node.js','.NET','GPT-4','gpt-4o-mini','v1.2.3','UTF-8','ISO-27001','CVE-2025-1234','zh-CN','TL;DR','__init__','mcp__read_file','foo/bar','@org/package','x.y-z','e.g.']:
            self.assertEqual(words(s),[s.casefold()],s)
    def test_aliases(self):
        for k,variants in FORMS.items():
            for s in (k,*variants):
                self.assertEqual(clean(s)[1],k,s)
    def test_preserve_distinctions(self):
        self.assertEqual(words('AI, AI-agent, ML, computer vision, CV, C, C++, C#'),
                         ['ai','ai agent','ml','computer vision','cv','c','c++','c#'])
    def test_non_destructive_technology(self):
        self.assertEqual(words(['read_file','Read','mcp__foo__list_tools'],'tools'),['read_file','Read','mcp__foo__list_tools'])
    def test_template(self):
        self.assertEqual(words(['<tag>','tag1','todo','none','  ','#','...']),['todo'])
    def test_negative(self):
        values=rows({'keywords':['code review'],'exclude_keywords':['debugging'],'priority':2},'triggers')
        self.assertEqual([a[0] for a in values if a[6]],['activation','exclusion'])
        for k in ('when_not_to_use','whenNotToUse','anti-triggers','negative_triggers'):
            self.assertEqual(rows('A, B',k)[0][0],'exclusion')
    def test_capability(self):
        self.assertEqual(words({'network':True,'user_interaction':False},'capabilities'),[])
        self.assertEqual(words(['input_validation'],'capabilities'),['input validation'])
        self.assertEqual(rows({'properties':{'text':{'type':'string'}}},'inputSchema')[0][7],'source_reference')
    def test_uris(self):
        self.assertEqual(words('http://edamontology.org/topic_1234','edam_topics'),['http://edamontology.org/topic_1234'])
    def test_prose(self):
        self.assertEqual(words('Search, filter or export   results.','whenToUse'),['Search, filter or export results.'])
        self.assertEqual(words('API, ML, feedback','trigger_keywords'),['API','ML','feedback'])
    def test_secret_filter(self):
        self.assertEqual(rows('Authorization: '+'example')[0][7],'withheld')
        self.assertEqual(words('task-very-long-placeholder-with-a-purpose'),['task very long placeholder with a purpose'])
    def test_nested_provider(self):
        v={'tags':['a','b'],'keywords':['data-analysis'],'category':'dev','unrelated':['ignore']}
        result=list(extract('@nested','json',json.dumps(v)))
        self.assertEqual([(r[2],r[6]) for r in result if r[0]=='keyword'],
                         [('/tags/0','a'),('/tags/1','b'),('/keywords/0','data analysis')])
    def test_match_tags(self):
        self.assertEqual(rows({'tags':['a']},'match')[0][0],'activation')
        self.assertEqual(rows({'exclude_keywords':['debug']},'activation')[0][0],'exclusion')
    def test_controlled_aliases(self):
        self.assertEqual(words('k8s, postgresql, Node-JS, next_js'),['kubernetes','postgresql','node.js','next.js'])
    def test_context(self):
        with duckdb.connect() as c:
            c.execute("""create table scope_contents as select * from (values
              (1,'example','Machine learning models'),(2,'other','Unrelated text'),(3,'speech','speech synthesis')) t(file_sha,name,description)""")
            c.execute("""create table events as select file_sha,'keyword' as family,case when file_sha<3 then 'ml' else 'tts' end as normalized,
                      '[]' as flags_json,'top.tags' as source_path from scope_contents""")
            context_rules(c)
            self.assertEqual(c.execute('select normalized from events order by file_sha').fetchall(),
                             [('machine learning',),('ml',),('text to speech',)])
if __name__=='__main__': unittest.main()
