"""Synthetic query contracts: positive/negative data and resource scope."""
import json
from pathlib import Path
import unittest
from rdflib import Graph, Namespace, Literal, RDF
ROOT=Path(__file__).resolve().parents[1]
A=Namespace('urn:acg:ontology:'); E=Namespace('https://example.org/acg-test/')

class QueryTests(unittest.TestCase):
    def test_positive_and_negative_cases(self):
        records=json.loads((ROOT/'docs/lin/lin_queries.json').read_text())
        for rec in records:
            with self.subTest(cq=rec['id']):
                g=Graph().parse(ROOT/'tests/fixtures/queries/query_fixture.ttl')
                direct={'CQ11':Namespace('https://schema.org/').license,'CQ12b':A.allowedTool,'CQ18':A.compatibility}.get(rec['id'])
                if direct:
                    g.add((E.one,direct,Literal('fixture value')))
                    g.add((E.tool,direct,Literal('fixture value')))
                elif 'fields' in rec:
                    for obs,subject,field in [(E.obs,E.one,rec['fields'][0]),(E.noise,E.tool,rec['fields'][0]),(E.wrong,E.two,'unrelated')]:
                        for p,o in [(RDF.type,A.MetadataObservation),(A.observesEntity,subject),(A.observedFieldName,Literal(field)),(A.reviewedSource,E.source),(A.hasObservedValue,Literal('fixture value')),(A.observationStatus,A.present)]: g.add((obs,p,o))
                query=(ROOT/rec['query']).read_text()
                for key,value in rec.get('parameters',{}).items():
                    query=query.replace(key,Literal('same' if key=='__NAME__' else value).n3())
                rows=list(g.query(query))
                self.assertEqual(len(rows),2 if rec['id'] in ('CQ11','CQ15') else 1)
                if direct:
                    g.remove((E.one,direct,None)); g.remove((E.tool,direct,None))
                    self.assertEqual(len(list(g.query(query))),0)
                elif 'fields' in rec:
                    self.assertIn(E.one,{row.asdict()['skill'] for row in rows})
                    # Minimal answers retain populated values without requiring provenance.
                    g.remove((E.obs,A.reviewedSource,None))
                    self.assertEqual(len(list(g.query(query))),2 if rec['id'] in ('CQ11','CQ15') else 1)
                    g.remove((E.obs,A.hasObservedValue,None))
                    rows=list(g.query(query))
                    self.assertEqual(len(rows),1 if rec['id'] in ('CQ11','CQ15') else 0)
                elif rec['id']=='CQ06':
                    g.remove((E.claim,A.basedOnSource,None)); self.assertEqual(len(list(g.query(query))),0)
                else:
                    g.set((E.two,Namespace('https://schema.org/').name,Literal('different')))
                    self.assertEqual(len(list(g.query(query))),0)

class DirectPropertyQueries(unittest.TestCase):
    def test_direct_projection_is_not_lost_or_given_false_provenance(self):
        g=Graph().parse(ROOT/'tests/fixtures/queries/query_fixture.ttl')
        g.add((E.one,A.allowedTool,Literal('Read')))
        rows=list(g.query((ROOT/'queries/cq12b_skill_allowed_tools.rq').read_text()))
        self.assertEqual(len(rows),1)
        self.assertEqual(str(rows[0].asdict()['value']),'Read')
        self.assertNotIn('source',rows[0].asdict())

    def test_projection_queries_respect_resource_scope(self):
        for number, predicate in [(11, Namespace('https://schema.org/').license),
                                  (15, A.allowedTool), (16, A.compatibility)]:
            g = Graph().parse(ROOT / 'tests/fixtures/queries/query_fixture.ttl')
            for entity in [E.one, E.tool, E.untyped]:
                g.add((entity, predicate, Literal('recorded value')))
            query = ROOT / 'queries' / {11:'cq11_licenses.rq',15:'cq12b_skill_allowed_tools.rq',16:'cq18_compatibility.rq'}[number]
            rows = list(g.query(query.read_text()))
            self.assertEqual(len(rows), 2 if number==11 else 1)
            self.assertIn(E.one, {row.asdict()['skill'] for row in rows})


class StandardPropertyProjection(unittest.TestCase):
    def test_standard_license_migrates_with_source_but_custom_license_stays_scoped(self):
        import sys
        sys.path.insert(0,str(ROOT/'src'))
        from acg.standard_properties import migrate_standard_properties
        S=Namespace('https://schema.org/');P=Namespace('http://www.w3.org/ns/prov#')
        g=Graph();g.add((E.one,RDF.type,A.AgentSkill))
        for obs,field,value in [(E.standard,'license','MIT'),(E.custom,'metadata.license','custom-value')]:
            for pred,obj in [(RDF.type,A.SkillMetadataObservation),(RDF.type,A.MetadataObservation),
                             (A.observesEntity,E.one),(A.reviewedSource,E.source),
                             (A.observedFieldName,Literal(field)),
                             (A.rawValueJson,Literal(json.dumps(value),datatype=RDF.JSON))]:
                g.add((obs,pred,obj))
        self.assertEqual(migrate_standard_properties(g),1)
        self.assertEqual(set(g.objects(E.one,S.license)),{Literal('MIT')})
        self.assertFalse(list(g.triples((E.standard,None,None))))
        self.assertIn((E.custom,RDF.type,A.SkillMetadataObservation),g)
        statements=list(g.subjects(RDF.type,A.SkillPropertyStatement))
        self.assertEqual(len(statements),1)
        st=statements[0]
        self.assertIn((st,P.wasDerivedFrom,E.source),g)
        self.assertEqual(tuple(g.value(st,p) for p in (RDF.subject,RDF.predicate,RDF.object)),(E.one,S.license,Literal('MIT')))
        self.assertEqual(migrate_standard_properties(g),0)

    def test_repository_license_is_not_inherited_and_custom_observation_is_not_a_direct_answer(self):
        S=Namespace('https://schema.org/')
        g=Graph().parse(ROOT/'tests/fixtures/queries/query_fixture.ttl')
        g.add((E.repository,RDF.type,A.CodeRepository));g.add((E.repository,S.name,Literal('repo')))
        g.add((E.repository,S.license,Literal('MIT')))
        g.add((E.one,A.inRepository,E.repository))
        for pred,obj in [(RDF.type,A.SkillMetadataObservation),(A.observesEntity,E.one),
                         (A.observedFieldName,Literal('metadata.license')),(A.hasObservedValue,Literal('Apache-2.0'))]:
            g.add((E.obs,pred,obj))
        rows=list(g.query((ROOT/'queries/cq11_licenses.rq').read_text()))
        self.assertEqual({row.skill for row in rows},{E.repository})
        self.assertFalse(list(g.objects(E.one,S.license)))
