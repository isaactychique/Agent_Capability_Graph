"""Stable ordered exports and checksum inventories."""
import json
from .inputs import digest, literal


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def export_table(db, query, output, stem, csv=True):
    formats = [('parquet', 'PARQUET, COMPRESSION ZSTD')]
    if csv:
        formats.append(('csv', 'CSV, HEADER TRUE'))
    for extension, options in formats:
        db.execute(f'COPY ({query}) TO {literal(output / (stem + "." + extension))} (FORMAT {options})')


def inventory(db, output):
    assets = {}
    for path in sorted(output.iterdir()):
        if not path.is_file() or path.name in ('manifest.json', 'SHA256SUMS'):
            continue
        info = dict(bytes=path.stat().st_size, sha256=digest(path))
        if path.suffix in ('.csv', '.parquet'):
            reader = 'read_parquet' if path.suffix == '.parquet' else 'read_csv'
            args = '' if path.suffix == '.parquet' else ', header=true, all_varchar=true'
            info['rows'] = db.execute(f'SELECT count(*) FROM {reader}({literal(path)}{args})').fetchone()[0]
        assets[path.name] = info
    return assets
