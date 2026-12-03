"""Synthetic unit fixtures; real-record examples are exported separately."""
import json
from pathlib import Path
import tempfile
import unittest
import duckdb
from acg.gitskills_tags.aggregate import aggregate
from acg.gitskills_tags.extract import transform
from acg.gitskills_tags.rules import DEFAULT_RULES, load_rules
from acg.gitskills_tags.inputs import check


def declaration(value, kind=None, encoding='json', scope='top'):
    return dict(file_sha='synthetic-sha', scope=scope, value_type=kind or ('string' if isinstance(value,str) else 'list'),
                value_encoding=encoding, value_json=json.dumps(value))


def results(value, **kwargs):
    return list(transform(declaration(value, **kwargs), DEFAULT_RULES))


class TagsTest(unittest.TestCase):
    def test_commas_in_scalar_and_list(self):
        for value in (' AI, machine learning，ML ', [' AI, machine learning，ML ']):
            self.assertEqual([r['keyword'] for r in results(value)], ['ai','machine learning','ml'])

    def test_punctuation_preserved(self):
        value = ['CI/CD', 'node.js', 'machine-learning', 'TL;DR', '食谱、健身餐']
        self.assertEqual([r['keyword'] for r in results(value)], [s.casefold() for s in value])
        self.assertIn('other_separator_present', results(value)[-1]['flags_json'])

    def test_empty_segments_preserve_positions(self):
        rows = results(' ,AI,,， ')
        self.assertEqual([r['keyword'] for r in rows], [None,'ai',None,None,None])
        self.assertEqual([r['segment_index'] for r in rows], list(range(5)))

    def test_non_strings_never_coerced(self):
        rows = results([None, True, 12, 1.5, {}, ['AI'], 'AI'])
        self.assertEqual([r['keyword'] for r in rows], [None]*6+['ai'])
        self.assertEqual([r['member_type'] for r in rows], ['null','boolean','integer','float','mapping','list','string'])

    def test_source_number_declaration(self):
        self.assertIn('non_string_declaration', results(42,kind='number')[0]['flags_json'])
        self.assertIsNone(results(42,kind='number')[0]['keyword'])

    def test_empty_list_and_null_declaration(self):
        self.assertIn('empty_list', results([])[0]['flags_json'])
        self.assertIn('non_string_declaration', results(None,kind='null')[0]['flags_json'])

    def test_typed_date_and_reference_preserved(self):
        value = dict(type='list', id=0, items=[dict(type='string',value='AI,ML'),dict(type='date',value='2026-05-08'),dict(type='reference',id=0)])
        rows = results(value,kind='list',encoding='typed_json')
        self.assertEqual([r['keyword'] for r in rows], ['ai','ml',None,None])
        self.assertEqual(json.loads(rows[2]['raw_member_json']), value['items'][1])
        self.assertEqual(rows[3]['member_type'], 'reference')

    def test_type_mismatch_and_unknown_encoding(self):
        self.assertIn('type_mismatch', results({},kind='list')[0]['flags_json'])
        self.assertIn('unsupported_encoding', results('AI',encoding='unknown')[0]['flags_json'])

    def test_unicode_casefold(self):
        self.assertEqual(results(' STRASSE, Straße ')[1]['keyword'], 'strasse')

    def test_cross_scope_dedup_and_evidence(self):
        db = duckdb.connect()
        db.execute('CREATE TABLE transformations(file_sha VARCHAR,keyword VARCHAR,scope VARCHAR,rule_version VARCHAR)')
        db.executemany('INSERT INTO transformations VALUES (?,?,?,?)', [('sha','ai','top','v1'),('sha','ai','top','v1'),('sha','ai','metadata','v1'),('other','ai','metadata','v1')])
        aggregate(db)
        self.assertEqual(db.execute("SELECT scopes_json,evidence_count FROM links WHERE file_sha='sha'").fetchone(), ('["metadata","top"]',3))
        self.assertEqual(db.execute('SELECT content_count,evidence_count,top_content_count,metadata_content_count FROM frequencies').fetchone(), (2,4,1,2))
        db.close()

    def test_rule_changes_require_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'rules.json'
            changed = dict(DEFAULT_RULES, split_characters=[','])
            path.write_text(json.dumps(changed))
            with self.assertRaises(ValueError):
                load_rules(path)
            changed['version']='test-v2';path.write_text(json.dumps(changed))
            self.assertEqual(load_rules(path)['version'],'test-v2')

    def test_real_source_regression_fixture(self):
        fixture = Path(__file__).parent / 'fixtures/gitskills_tags/real_declarations.jsonl'
        for line in fixture.read_text().splitlines():
            row = json.loads(line)
            with self.subTest(file_sha=row['declaration']['file_sha'], scope=row['declaration']['scope']):
                self.assertEqual(list(transform(row['declaration'], DEFAULT_RULES)), row['expected'])

    def test_failed_checks_stop_processing(self):
        with self.assertRaises(ValueError):
            check([], 'checksum', 'wrong', 'expected')


if __name__ == '__main__':
    unittest.main()
