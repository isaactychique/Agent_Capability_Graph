"""Independent relational invariants on exported content/keyword evidence."""
from .inputs import check


def validate(db, checks):
    queries = {
        'transformation_keys_unique': 'SELECT count(*)-count(DISTINCT (file_sha,scope,member_index,segment_index)) FROM transformations',
        'link_keys_unique': 'SELECT count(*)-count(DISTINCT (file_sha,keyword)) FROM links',
        'transformation_orphans': 'SELECT count(*) FROM transformations ANTI JOIN declarations USING(file_sha,scope)',
        'declarations_without_evidence': 'SELECT count(*) FROM declarations ANTI JOIN transformations USING(file_sha,scope)',
        'link_content_orphans': 'SELECT count(*) FROM links ANTI JOIN contents USING(file_sha)',
        'per_link_evidence_mismatch': 'SELECT count(*) FROM links l JOIN (SELECT file_sha,keyword,count(*) n FROM transformations WHERE keyword IS NOT NULL GROUP BY ALL) t USING(file_sha,keyword) WHERE l.evidence_count!=t.n',
        'frequency_missing_keywords': 'SELECT count(*) FROM (SELECT keyword FROM links EXCEPT SELECT keyword FROM frequencies)',
        'frequency_extra_keywords': 'SELECT count(*) FROM (SELECT keyword FROM frequencies EXCEPT SELECT keyword FROM links)',
        'frequency_duplicate_keywords': 'SELECT count(*)-count(DISTINCT keyword) FROM frequencies',
        'per_scope_frequency_mismatch': '''SELECT count(*) FROM frequencies f JOIN (SELECT keyword, count(DISTINCT file_sha) FILTER(WHERE scope='top') t, count(DISTINCT file_sha) FILTER(WHERE scope='metadata') m FROM transformations WHERE keyword IS NOT NULL GROUP BY keyword) e USING(keyword) WHERE f.top_content_count!=e.t OR f.metadata_content_count!=e.m''',
        'empty_keywords': "SELECT count(*) FROM links WHERE keyword='' OR keyword IS NULL",
        'unsupported_types_emitting_keywords': "SELECT count(*) FROM transformations WHERE member_type!='string' AND keyword IS NOT NULL",
        'missing_links': 'SELECT count(*) FROM (SELECT file_sha,keyword FROM transformations WHERE keyword IS NOT NULL EXCEPT SELECT file_sha,keyword FROM links)',
        'extra_links': 'SELECT count(*) FROM (SELECT file_sha,keyword FROM links EXCEPT SELECT file_sha,keyword FROM transformations WHERE keyword IS NOT NULL)',
        'missing_scopes': 'SELECT count(*) FROM (SELECT DISTINCT file_sha,keyword,scope FROM transformations WHERE keyword IS NOT NULL EXCEPT SELECT file_sha,keyword,unnest(from_json(scopes_json,\'["VARCHAR"]\')) FROM links)',
        'extra_scopes': 'SELECT count(*) FROM (SELECT file_sha,keyword,unnest(from_json(scopes_json,\'["VARCHAR"]\')) FROM links EXCEPT SELECT file_sha,keyword,scope FROM transformations WHERE keyword IS NOT NULL)',
        'per_keyword_count_mismatch': 'SELECT count(*) FROM frequencies f JOIN (SELECT keyword,count(*) n,sum(evidence_count) e FROM links GROUP BY keyword) l USING(keyword) WHERE f.content_count!=l.n OR f.evidence_count!=l.e',
    }
    for name, query in queries.items():
        check(checks, name, db.execute(query).fetchone()[0], 0)
    scalar = lambda q: db.execute(q).fetchone()[0]
    check(checks, 'frequency_sum', scalar('SELECT coalesce(sum(content_count),0) FROM frequencies'), scalar('SELECT count(*) FROM links'))
    check(checks, 'evidence_sum', scalar('SELECT coalesce(sum(evidence_count),0) FROM links'), scalar('SELECT count(*) FROM transformations WHERE keyword IS NOT NULL'))
