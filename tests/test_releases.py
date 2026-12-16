"""Release trust boundaries, content joins and machine-readable tool projection."""
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import duckdb
from rdflib import Graph, Literal, RDF

from acg import releases
from acg.gitskills_release import REVISION
from acg.rdf.registry import build_graph, iri, ACG, SCHEMA


class Releases(unittest.TestCase):
    def test_bad_archive_cannot_extract_or_write_a_delivery_report(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary); cache=root/'sun_releases/gitskills-keywords-v1'
            cache.mkdir(parents=True)
            (cache/'gitskills-keywords-v1.zip').write_bytes(b'changed source')
            with patch.object(releases,'IMPORTS',root):
                with self.assertRaisesRegex(ValueError,'checksum mismatch'):
                    releases.delivery('keywords')
            self.assertFalse((cache/'tables').exists())

    def test_keywords_join_content_identity_and_preserve_missing_matches(self):
        with tempfile.TemporaryDirectory() as temporary, sqlite3.connect(':memory:') as db:
            folder=Path(temporary)
            with duckdb.connect() as query:
                query.execute('''CREATE TABLE keywords(file_sha VARCHAR,keyword VARCHAR,
                    scopes_json VARCHAR,evidence_count BIGINT,rule_version VARCHAR)''')
                query.execute("INSERT INTO keywords VALUES ('verified','machine learning','[\"top\"]',1,'gitskills-tags-v1'),('different','unrelated','[\"top\"]',1,'gitskills-tags-v1')")
                query.execute('COPY keywords TO ? (FORMAT PARQUET)',[str(folder/'content_keywords.parquet')])
            db.executescript('''CREATE TABLE entity(canonical_id TEXT PRIMARY KEY);
                CREATE TABLE metadata(key TEXT,value_json TEXT);
                CREATE TABLE release_match(entity_id TEXT,file_sha TEXT);
                INSERT INTO entity VALUES ('urn:skill:a'),('urn:skill:b');
                INSERT INTO release_match VALUES ('urn:skill:a','verified');''')
            db.execute('INSERT INTO metadata VALUES (?,?)',('gitskills_release',json.dumps({'manifest_sha256':'pinned'})))
            info=dict(manifest=dict(input_dataset_revision=REVISION,input_manifest_sha256='pinned',version='gitskills-tags-v1'),archive_url='https://example.org/source.zip')
            with patch.object(releases,'delivery',return_value=(folder,info)), patch.object(releases,'REPORTS',folder):
                releases.import_keywords(db)
            self.assertEqual(db.execute('SELECT entity_id,keyword FROM release_keyword').fetchall(),[('urn:skill:a','machine learning')])
            self.assertEqual(db.execute("SELECT count(*) FROM release_keyword WHERE entity_id='urn:skill:b'").fetchone()[0],0)
            graph=Graph(); releases.project_keywords(graph,db)
            self.assertFalse(list(graph.subjects(RDF.type,ACG.CapabilityAssertion)))
            self.assertEqual(len(list(graph.objects(None,SCHEMA.keywords))),1)

    def test_tool_schemas_and_annotations_do_not_replace_capability_annotations(self):
        tool=dict(tool_id='tool-a',server_id='server-a',name='inspect',description='Inspect data',
                  schema_format='JSON Schema',input_schema={'type':'object'},
                  output_schema={'type':'object'},tool_annotations={'readOnlyHint':True},
                  source_url='https://example.org/source')
        annotation=dict(tool_id='tool-a',annotation_id='claim-a',capability_action='read',
                        capability_object='data',review_status='candidate_for_human_review',
                        evidence_source='https://example.org/source')
        graph=build_graph(servers=[],tools=[tool],skills=[],annotations=[annotation])
        subject=iri('tool','tool-a')
        self.assertIn((subject,ACG.readOnlyHint,Literal(True)),graph)
        self.assertEqual(graph.value(subject,ACG.inputSchema).datatype,RDF.JSON)
        self.assertEqual(json.loads(str(graph.value(subject,ACG.outputSchema))),{'type':'object'})
        self.assertEqual(len(list(graph.objects(subject,ACG.hasCapabilityAssertion))),1)
