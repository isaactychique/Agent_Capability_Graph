"""Decode only strings and list members; preserve tagged exceptional values."""
import json
from .rules import split_string


def json_type(value):
    if value is None:
        return 'null'
    if isinstance(value, bool):
        return 'boolean'
    return {str: 'string', list: 'list', dict: 'mapping', int: 'integer', float: 'float'}.get(type(value), 'unknown')


def members(row):
    value = json.loads(row['value_json'])
    typed = row['value_encoding'] == 'typed_json'
    if row['value_encoding'] not in ('json', 'typed_json'):
        yield -1, 'unknown', value, None, ['unsupported_encoding']
        return
    kind = row['value_type']
    if typed and (not isinstance(value, dict) or value.get('type') != kind):
        yield -1, kind, value, None, ['type_mismatch']
        return
    if not typed and json_type(value) != kind and not (kind == 'number' and type(value) in (int, float)):
        yield -1, kind, value, None, ['type_mismatch']
        return
    if kind == 'list':
        items = value.get('items') if typed else value
        if not isinstance(items, list):
            yield -1, kind, value, None, ['type_mismatch']
        elif not items:
            yield -1, kind, value, None, ['empty_list']
        else:
            for i, item in enumerate(items):
                typ = item.get('type', 'unknown') if typed and isinstance(item, dict) else json_type(item) if not typed else 'unknown'
                string = item.get('value') if typed and isinstance(item, dict) else item
                if typ == 'string' and isinstance(string, str):
                    yield i, typ, item, string, []
                else:
                    yield i, typ, item, None, ['non_string_member' if typ != 'string' else 'type_mismatch']
    elif kind == 'string':
        string = value.get('value') if typed else value
        yield -1, kind, value, string if isinstance(string, str) else None, [] if isinstance(string, str) else ['type_mismatch']
    else:
        yield -1, kind, value, None, ['non_string_declaration']


def transform(row, rules):
    for member_index, kind, raw, string, flags in members(row):
        segments = split_string(string, rules) if string is not None else [(-1, None, None, flags)]
        for segment_index, segment, keyword, marks in segments:
            yield {
                'file_sha': row['file_sha'], 'scope': row['scope'],
                'member_index': member_index, 'segment_index': segment_index,
                'member_type': kind, 'raw_member_json': json.dumps(raw, ensure_ascii=False, separators=(',', ':')),
                'raw_segment': segment, 'keyword': keyword,
                'flags_json': json.dumps(marks, ensure_ascii=False), 'rule_version': rules['version'],
            }
