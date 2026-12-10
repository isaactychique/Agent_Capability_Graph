"""Verify the complete four-table release before selecting tag declarations."""
import hashlib
import json

TABLES = ('contents', 'occurrences', 'repositories', 'metadata_fields')


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def literal(value):
    return "'" + str(value).replace("'", "''") + "'"


def check(checks, name, actual, expected):
    result = dict(check=name, actual=actual, expected=expected, passed=actual == expected)
    checks.append(result)
    if not result['passed']:
        raise ValueError('Validation failed: ' + json.dumps(result))


def verify_inputs(db, folder, checks):
    manifest = json.loads((folder / 'manifest.json').read_text())
    check(checks, 'export_schema_version', manifest['export_schema_version'], 1)
    sums = {line.split(maxsplit=1)[1].lstrip('*'): line.split()[0]
            for line in (folder / 'SHA256SUMS').read_text().splitlines() if line.strip()}
    check(checks, 'manifest_checksum', digest(folder / 'manifest.json'), sums['manifest.json'])
    for table in TABLES:
        name = table + '.parquet'
        asset = manifest['assets'][name]
        checksum = digest(folder / name)
        check(checks, name + ':sha256', checksum, asset['sha256'])
        check(checks, name + ':sha256sums', checksum, sums[name])
        check(checks, name + ':bytes', (folder / name).stat().st_size, asset['bytes'])
        db.execute(f'CREATE VIEW {table} AS SELECT * FROM read_parquet({literal(folder / name)})')
        schema = [dict(name=r[0], type=r[1]) for r in db.execute('DESCRIBE ' + table).fetchall()]
        check(checks, table + ':schema', schema, manifest['schemas'][table])
        check(checks, table + ':rows', db.execute('SELECT count(*) FROM ' + table).fetchone()[0], manifest['checks'][table])
    queries = {
        'duplicate_content_keys': 'SELECT count(*)-count(DISTINCT file_sha) FROM contents',
        'duplicate_repository_keys': 'SELECT count(*)-count(DISTINCT repo_full_name) FROM repositories',
        'orphan_occurrence_contents': 'SELECT count(*) FROM occurrences ANTI JOIN contents USING(file_sha)',
        'orphan_occurrence_repositories': 'SELECT count(*) FROM occurrences ANTI JOIN repositories USING(repo_full_name)',
        'orphan_fields': 'SELECT count(*) FROM metadata_fields ANTI JOIN contents USING(file_sha)',
        'duplicate_field_keys': 'SELECT count(*) FROM (SELECT file_sha,scope,field FROM metadata_fields GROUP BY ALL HAVING count(*)>1)',
        'invalid_json_values': 'SELECT count(*) FROM metadata_fields WHERE NOT json_valid(value_json)',
        'null_field_keys': 'SELECT count(*) FROM metadata_fields WHERE file_sha IS NULL OR scope IS NULL OR field IS NULL',
        'unsupported_tag_scope': "SELECT count(*) FROM metadata_fields WHERE field='tags' AND scope NOT IN ('top','metadata')",
    }
    for name, query in queries.items():
        check(checks, name, db.execute(query).fetchone()[0], 0)
    return manifest


def select_declarations(db, limit=None):
    query = "SELECT * FROM metadata_fields WHERE field='tags'"
    if limit is not None:
        query += ' AND file_sha IN (SELECT DISTINCT file_sha FROM metadata_fields WHERE field=\'tags\' ORDER BY file_sha LIMIT ' + str(limit) + ')'
    db.execute('CREATE TABLE declarations AS ' + query)
    cursor = db.execute('SELECT * FROM declarations ORDER BY file_sha,scope')
    columns = [c[0] for c in cursor.description]
    return [dict(zip(columns, r)) for r in cursor.fetchall()]
