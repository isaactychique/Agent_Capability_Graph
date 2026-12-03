"""Conservative lexical rules. Version changes are required when rules change."""
import json
import re

DEFAULT_RULES = {
    'version': 'gitskills-tags-v1',
    'split_characters': [',', '，'],
    'case': 'casefold',
    'trim': True,
    'flag_characters': [';', '；', '、', '|', '\n', '\r', '\t'],
    'long_label_threshold': 80,
}


def load_rules(path=None):
    rules = json.loads(path.read_text()) if path else DEFAULT_RULES.copy()
    if set(rules) != set(DEFAULT_RULES):
        raise ValueError('Rules must contain exactly the documented keys')
    if not isinstance(rules['version'], str) or not rules['version'].strip():
        raise ValueError('A rule version is required')
    for key in ('split_characters', 'flag_characters'):
        if not isinstance(rules[key], list) or not all(isinstance(s, str) and len(s) == 1 for s in rules[key]):
            raise ValueError(key + ' must contain single characters')
    if not rules['split_characters'] or rules['case'] not in ('casefold', 'preserve') or type(rules['trim']) is not bool:
        raise ValueError('Unsupported split/case/trim configuration')
    if type(rules['long_label_threshold']) is not int or rules['long_label_threshold'] < 1:
        raise ValueError('Invalid long label threshold')
    if rules != DEFAULT_RULES and rules['version'] == DEFAULT_RULES['version']:
        raise ValueError('Changed rules require a new version')
    return rules


def split_string(value, rules):
    parts = re.split('[' + re.escape(''.join(rules['split_characters'])) + ']', value)
    for index, raw in enumerate(parts):
        token = raw.strip() if rules['trim'] else raw
        token = token.casefold() if rules['case'] == 'casefold' else token
        flags = []
        if len(parts) > 1:
            flags.append('comma_split')
        if not token:
            flags.append('empty_segment')
        if any(c in raw for c in rules['flag_characters']):
            flags.append('other_separator_present')
        if len(token) > rules['long_label_threshold']:
            flags.append('long_label')
        yield index, raw, token or None, flags
