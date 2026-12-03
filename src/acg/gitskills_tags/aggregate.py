"""Merge lexical identities, retaining both field scopes and every evidence row."""

def aggregate(db):
    db.execute('''CREATE TABLE links AS
        SELECT file_sha,keyword,to_json(list(DISTINCT scope ORDER BY scope))::VARCHAR AS scopes_json,
        count(*)::BIGINT AS evidence_count, min(rule_version) AS rule_version
        FROM transformations WHERE keyword IS NOT NULL GROUP BY file_sha,keyword''')
    db.execute('''CREATE TABLE frequencies AS
        SELECT keyword,count(*)::BIGINT AS content_count,sum(evidence_count)::BIGINT AS evidence_count,
        count(*) FILTER(WHERE json_contains(scopes_json,'"top"'))::BIGINT AS top_content_count,
        count(*) FILTER(WHERE json_contains(scopes_json,'"metadata"'))::BIGINT AS metadata_content_count,
        min(rule_version) AS rule_version FROM links GROUP BY keyword''')
