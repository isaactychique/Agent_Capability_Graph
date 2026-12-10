"""Regression checks for corpus selection, identity merging and SHACL rejection."""
import copy
import json
from pathlib import Path
from datetime import date
import sys
import unittest
import tempfile
from unittest.mock import patch

from pyshacl import validate
from rdflib import Graph, Namespace, RDF

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'src'))
from acg import build as unified
from acg.database import load_graph_inputs
from acg.selection import select_skills, load_selection
from acg.paths import REGISTRY
from acg import selection as selection_module
from acg.database import connect

A = Namespace('urn:acg:ontology:')
S = Namespace('https://schema.org/')
P = Namespace('http://www.w3.org/ns/prov#')
SH = Namespace('http://www.w3.org/ns/shacl#')


class UnifiedCorpus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graph = Graph().parse(ROOT / 'data/processed/agent_capability_graph.ttl')
        cls.selection = json.loads(unified.SELECTION.read_text())
        cls.skills = load_graph_inputs()['all_skills']
        cls.originals = json.loads((ROOT / 'data/sources/expanded_sources.json').read_text())

    def test_requested_scope_and_no_duplicate_servers(self):
        with connect() as db:
            expected_servers={unified.URIRef(r[0]) for r in db.execute("SELECT canonical_id FROM sample WHERE kind='MCPServer'")}
        self.assertEqual(set(self.graph.subjects(RDF.type,A.MCPServer)),expected_servers)
        with connect() as db:
            candidates={unified.URIRef(r[0]) for r in db.execute("SELECT canonical_id FROM sample WHERE kind='AgentSkill'")}
        import csv
        with (ROOT/'reports/corpus/excluded_skills.csv').open() as stream:
            excluded={unified.URIRef(r['entity']) for r in csv.DictReader(stream)}
        retained=set(self.graph.subjects(RDF.type,A.AgentSkill))
        self.assertEqual(retained,candidates-excluded)
        self.assertTrue(all(any(self.graph.objects(s,A.hasCapabilityAssertion)) for s in retained))
        for identifier in ('filesystem', 'brave-search'):
            server = unified.entity_uri(identifier)
            self.assertIn((server, RDF.type, A.MCPServer), self.graph)
            self.assertEqual(len(set(self.graph.objects(server, S.name))), 1)
            self.assertEqual(len(set(self.graph.objects(server, P.wasDerivedFrom))), 2)
        for tool in self.graph.subjects(RDF.type, A.MCPTool):
            self.assertEqual(len(set(self.graph.subjects(A.exposesTool, tool))), 1)

    def test_initial_evidence_preserved(self):
        inputs = load_graph_inputs()
        collected = inputs['metadata']['collected_at']
        old = unified.curated_graph(inputs['curated'], date.fromisoformat(collected[:10]))
        # Core source-backed identities survive; metadata observations have migrated.
        for subject in set(old.subjects(RDF.type,A.AgentSkill)) | set(old.subjects(RDF.type,A.MCPTool)):
            if (subject,RDF.type,A.AgentSkill) in old and (subject,RDF.type,A.AgentSkill) not in self.graph:
                continue
            for prop in (S.name,S.description,A.documentedBy):
                self.assertTrue(set(old.triples((subject,prop,None))) <= set(self.graph))

    def test_all_selection_is_independent_of_input_order_and_refreshes_records(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'selection.json'
            path.write_text(json.dumps({'skill_scope':'all','server_scope':'with_tools'}))
            with patch.object(selection_module,'SELECTION',path):
                first=load_selection(self.skills,self.originals['agent_skills'])
                replay=load_selection(list(reversed(self.skills)),self.originals['agent_skills'])
                self.assertEqual(first,replay)
                all_ids={r['skill_id'] for r in self.skills}
                self.assertEqual({r['skill_id'] for r in first['skills']} | set(first['enrich_initial_skill_ids']),all_ids)
                altered=copy.deepcopy(self.skills)
                chosen={r['skill_id'] for r in first['skills']}
                next(r for r in altered if r['skill_id'] in chosen)['description']='Changed'
                refreshed=load_selection(altered,self.originals['agent_skills'])
                self.assertNotEqual(first['skills'],refreshed['skills'])

    def test_legacy_frozen_selection_rejects_changed_records(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'selection.json';path.write_text(json.dumps({'additional_skill_count':2}))
            with patch.object(selection_module,'SELECTION',path):
                first=load_selection(self.skills,self.originals['agent_skills'],refresh=True)
                altered=copy.deepcopy(self.skills)
                next(r for r in altered if r['skill_id']==first['skills'][0]['skill_id'])['description']='Changed'
                with self.assertRaisesRegex(ValueError,'changed or disappeared'):
                    load_selection(altered,self.originals['agent_skills'])

    def test_merged_web_tool_has_registration_evidence(self):
        tool = next(self.graph.subjects(S.name, unified.Literal('brave_web_search')))
        self.assertEqual(len(set(self.graph.objects(tool, P.wasDerivedFrom))), 2)
        claims = list(self.graph.objects(tool, A.hasCapabilityAssertion))
        self.assertEqual(len(claims), 1)
        self.assertTrue(list(self.graph.objects(claims[0], A.basedOnSource)))

    def test_spreadsheet_query_groups_multiple_sources_for_one_skill(self):
        query = (ROOT / 'queries/skills_by_format.rq').read_text().replace('__FORMAT__', 'spreadsheet')
        answers = [row for row in self.graph.query(query) if str(row.skillName) == 'xlsx']
        self.assertEqual(len(answers), 1)
        self.assertIn('github.com/anthropics/skills', str(answers[0].evidence))
        self.assertIn('raw.githubusercontent.com/anthropics/skills', str(answers[0].evidence))

    def test_shacl_rejects_missing_name_parent_and_evidence(self):
        broken = Graph()
        broken += self.graph
        server = next(broken.subjects(RDF.type, A.MCPServer))
        tool = next(broken.subjects(RDF.type, A.MCPTool))
        claim = next(broken.subjects(RDF.type, A.CapabilityAssertion))
        broken.remove((server, S.name, None))
        broken.remove((None, A.exposesTool, tool))
        broken.remove((claim, A.basedOnSource, None))
        conforms, report, _ = validate(broken, shacl_graph=str(ROOT / 'ontology/shapes.ttl'), meta_shacl=True)
        self.assertFalse(conforms)
        self.assertTrue({server, tool, claim} <= set(report.objects(None, SH.focusNode)))


if __name__ == '__main__':
    unittest.main()
