"""python -m acg.gitskills_tags --input RELEASE --output NEW_DIRECTORY"""
import argparse
import collections
import csv
import datetime
import json
import platform
import tempfile
from pathlib import Path
import duckdb
from .aggregate import aggregate
from .export import export_table, inventory, write_json
from .extract import members, transform
from .inputs import digest, literal, select_declarations, verify_inputs
from .rules import load_rules
from .validate import validate

COLUMNS = ['file_sha','scope','member_index','segment_index','member_type','raw_member_json','raw_segment','keyword','flags_json','rule_version']


def run(source, output, rules_path=None, limit=None):
    if limit is not None and limit < 1:
        raise ValueError('limit-contents must be positive')
    rules = load_rules(rules_path)
    output.mkdir(parents=True, exist_ok=False)
    db = duckdb.connect()
    db.execute("SET memory_limit='1GB'")
    db.execute('SET threads=2')
    checks = []
    manifest = verify_inputs(db, source, checks)
    print('Four-table checks passed', flush=True)
    rows = select_declarations(db, limit)
    baseline = set()
    delimiter_counts = collections.Counter()
    delimiter_examples = {}
    flags = collections.Counter()
    with (output / 'transformations.csv').open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=COLUMNS)
        writer.writeheader()
        for row in rows:
            for _, _, _, string, _ in members(row):
                if string is not None:
                    if string.strip():
                        baseline.add((row['file_sha'], string.strip().casefold()))
                    for char in [',', '，', ';', '；', '、', '\n', '\r', '\t', '|', '/', '-', '.']:
                        if char in string:
                            delimiter_counts[char] += 1
                            delimiter_examples.setdefault(char, dict(file_sha=row['file_sha'], scope=row['scope'], raw_string=string))
            for result in transform(row, rules):
                flags.update(json.loads(result['flags_json']))
                writer.writerow(result)
    db.execute('''CREATE TABLE transformations AS SELECT * FROM read_csv(?, header=true,
        columns={'file_sha':'VARCHAR','scope':'VARCHAR','member_index':'BIGINT','segment_index':'BIGINT',
        'member_type':'VARCHAR','raw_member_json':'VARCHAR','raw_segment':'VARCHAR','keyword':'VARCHAR',
        'flags_json':'VARCHAR','rule_version':'VARCHAR'})''', [str(output / 'transformations.csv')])
    aggregate(db)
    validate(db, checks)
    export_table(db, 'SELECT * FROM declarations ORDER BY file_sha,scope', output, 'tag_declarations')
    export_table(db, 'SELECT * FROM transformations ORDER BY file_sha,scope,member_index,segment_index', output, 'transformations', csv=False)
    export_table(db, 'SELECT * FROM links ORDER BY file_sha,keyword', output, 'content_keywords')
    export_table(db, 'SELECT * FROM frequencies ORDER BY content_count DESC,keyword', output, 'keyword_statistics')
    db.execute('CREATE TABLE baseline(file_sha VARCHAR,keyword VARCHAR)')
    if baseline:
        # Bulk loading avoids one database transaction per baseline pair.
        with tempfile.TemporaryDirectory(dir=output) as temporary:
            baseline_path = Path(temporary) / 'baseline.csv'
            with baseline_path.open('w', encoding='utf-8', newline='') as stream:
                writer = csv.writer(stream)
                writer.writerow(['file_sha', 'keyword'])
                writer.writerows(sorted(baseline))
            db.execute('INSERT INTO baseline SELECT * FROM read_csv(?, header=true, all_varchar=true)', [str(baseline_path)])
    export_table(db, '''SELECT 'added' AS change,* FROM (SELECT file_sha,keyword FROM links EXCEPT SELECT * FROM baseline)
        UNION ALL SELECT 'removed',* FROM (SELECT * FROM baseline EXCEPT SELECT file_sha,keyword FROM links)
        ORDER BY change,file_sha,keyword''', output, 'pair_changes')
    scalar = lambda q: db.execute(q).fetchone()[0]
    summary = {
        'scope': 'full' if limit is None else 'sample', 'rule_version': rules['version'],
        'tag_declarations': len(rows), 'declaring_contents': len({r['file_sha'] for r in rows}),
        'baseline': {'definition': 'Both scopes; strings trimmed and casefolded, no delimiter splitting; content pairs deduplicated',
                     'content_keyword_pairs': len(baseline), 'unique_keywords': len({v for _, v in baseline})},
        'cleaned': {'content_keyword_pairs': scalar('SELECT count(*) FROM links'),
                    'unique_keywords': scalar('SELECT count(*) FROM frequencies'),
                    'contents_with_keywords': scalar('SELECT count(DISTINCT file_sha) FROM links'),
                    'transformation_rows': scalar('SELECT count(*) FROM transformations'),
                    'string_segment_evidence': scalar('SELECT count(*) FROM transformations WHERE keyword IS NOT NULL'),
                    'cross_scope_pairs': scalar('SELECT count(*) FROM links WHERE json_array_length(scopes_json)=2')},
        'added_pairs': scalar('SELECT count(*) FROM (SELECT file_sha,keyword FROM links EXCEPT SELECT * FROM baseline)'),
        'removed_pairs': scalar('SELECT count(*) FROM (SELECT * FROM baseline EXCEPT SELECT file_sha,keyword FROM links)'),
        'flag_counts_per_transformation_row': dict(sorted(flags.items())),
        'delimiter_string_member_counts': dict(delimiter_counts), 'real_delimiter_examples': delimiter_examples,
        'top_keywords': [dict(keyword=r[0],content_count=r[1]) for r in db.execute('SELECT keyword,content_count FROM frequencies ORDER BY content_count DESC,keyword LIMIT 20').fetchall()],
    }
    write_json(output / 'summary.json', summary)
    write_json(output / 'validation.json', dict(passed=True, checks=checks))
    write_json(output / 'rules.json', rules)
    write_json(output / 'input_manifest.json', manifest)
    package = Path(__file__).parent
    result_manifest = dict(dataset='gitskills-keywords', version=rules['version'], schema_version=1,
        created_at=datetime.datetime.now(datetime.timezone.utc).isoformat(), scope=summary['scope'],
        sample_selection=None if limit is None else dict(limit_contents=limit, order='file_sha ascending among tag-declaring contents; both scopes retained'),
        input_dataset_revision=manifest['dataset_revision'], input_manifest_sha256=digest(source / 'manifest.json'),
        source_release='https://github.com/isaactychique/Agent_Capability_Graph/releases/tag/gitskills-metadata-v1',
        runtime=dict(python=platform.python_version(), duckdb=duckdb.__version__),
        implementation_sha256={p.name:digest(p) for p in sorted(package.glob('*.py'))},
        rules_sha256=digest(output / 'rules.json'), assets=inventory(db, output),
        limitations='Parsed declarations only; no semantic review, synonym merging, capability classification or behavior validation. Original parser failures remain source limitations.')
    write_json(output / 'manifest.json', result_manifest)
    (output / 'SHA256SUMS').write_text(''.join(digest(p) + '  ' + p.name + '\n' for p in sorted(output.iterdir()) if p.is_file() and p.name != 'SHA256SUMS'))
    db.close()
    print(json.dumps(summary['cleaned'], ensure_ascii=False), flush=True)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True, help='Verified metadata release directory')
    parser.add_argument('--output', type=Path, required=True, help='New output directory; existing paths are rejected')
    parser.add_argument('--rules', type=Path, help='Versioned rules JSON')
    parser.add_argument('--limit-contents', type=int, help='First N tag-declaring file_sha values, retaining both scopes')
    args = parser.parse_args()
    run(args.input, args.output, args.rules, args.limit_contents)


if __name__ == '__main__':
    main()
