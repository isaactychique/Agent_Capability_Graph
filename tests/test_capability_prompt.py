"""Alternative prompt contract validation; no model calls."""
import json
from pathlib import Path
import unittest
from rdflib import Graph, Namespace, Literal, RDF
ROOT=Path(__file__).resolve().parents[1]
A=Namespace('urn:acg:ontology:'); E=Namespace('https://example.org/acg-test/')

class PromptTests(unittest.TestCase):
    def test_response_gate(self):
        from src.acg.capability_prompt import validate_response
        import copy
        vocab={'version':'v1','concepts':[{'uri':'https://example.org/pdf'}]}
        resource={'resource_id':'s1','description':'Extract PDF text.'}
        valid={'resource_id':'s1','vocabulary_version':'v1','status':'classified','assignments':[{'concept_uri':'https://example.org/pdf','evidence':'Extract PDF text.'}],'suggestions':[],'reason':'Explicit task'}
        self.assertEqual(validate_response(valid,vocab,resource),valid)
        for key,value in [('concept_uri','https://example.org/invented'),('evidence','Invented evidence')]:
            bad=copy.deepcopy(valid);bad['assignments'][0][key]=value
            with self.assertRaises(ValueError): validate_response(bad,vocab,resource)
        bad=copy.deepcopy(valid);bad['status']='unclassified'
        with self.assertRaises(ValueError): validate_response(bad,vocab,resource)


class VocabularyContractTests(unittest.TestCase):
    def test_vocabulary_gate_and_render(self):
        import tempfile
        from src.acg.capability_prompt import load_vocabulary,render
        text='@prefix skos: <http://www.w3.org/2004/02/skos/core#> .\n<https://example.org/scheme> a skos:ConceptScheme .\n'
        for i in range(15):
            text+=f'<https://example.org/c/{i}> a skos:Concept ; skos:inScheme <https://example.org/scheme> ; skos:prefLabel "Concept {i}" ; skos:definition "Test only {i}" .\n'
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'v.ttl';p.write_text(text)
            vocab=load_vocabulary(p);self.assertEqual(len(vocab['concepts']),15)
            output=render(vocab,{'resource_id':'test','description':'Test only'})
            self.assertNotIn('{{VOCABULARY_JSON}}',output)
            self.assertIn(vocab['version'],output)
            p.write_text(text.replace('skos:definition','skos:note'))
            with self.assertRaises(ValueError):load_vocabulary(p)

class ReviewRegressionTests(unittest.TestCase):
    def test_template_markers_in_vocabulary_remain_literal(self):
        from src.acg.capability_prompt import render
        vocabulary = {'version': 'v1', 'concepts': [{'definition': '{{RESOURCE_JSON}}'}]}
        resource = {'resource_id': 'r', 'description': 'Quoted "description"'}
        rendered = render(vocabulary, resource)
        payload = rendered.split('VOCABULARY_JSON:\n', 1)[1].split('\n\nRESOURCE_JSON:', 1)[0]
        self.assertEqual(json.loads(payload), vocabulary)

    def test_malformed_status_has_consistent_validation_error(self):
        from src.acg.capability_prompt import validate_response
        resource = {'resource_id': 'r', 'description': 'text'}
        vocabulary = {'version': 'v1', 'concepts': []}
        response = {'resource_id': 'r', 'vocabulary_version': 'v1', 'status': [],
                    'assignments': [], 'suggestions': [], 'reason': 'test'}
        with self.assertRaises(ValueError):
            validate_response(response, vocabulary, resource)


