"""Join only by verified file SHA. No fuzzy matching or assignment of ontology classes."""
from .normalize import CONTEXT
from . import VERSION

def context_rules(db):
    db.execute('ALTER TABLE events ADD COLUMN context_basis VARCHAR')
    for short,(label,pattern) in CONTEXT.items():
        db.execute("""CREATE OR REPLACE TEMP TABLE matches AS
            WITH candidates AS (SELECT DISTINCT file_sha FROM events WHERE family='keyword' AND normalized=?)
            SELECT file_sha,string_agg(DISTINCT basis,',' ORDER BY basis) AS basis FROM (
              SELECT file_sha,'contents.name' AS basis FROM candidates JOIN scope_contents USING(file_sha)
              WHERE regexp_matches(name,?)
              UNION ALL
              SELECT file_sha,'contents.description' FROM candidates JOIN scope_contents USING(file_sha)
              WHERE regexp_matches(description,?)
              UNION ALL
              SELECT file_sha,e.family||':'||e.source_path FROM candidates JOIN events e USING(file_sha)
              WHERE e.family IN ('keyword','classification') AND e.normalized IS NOT NULL
              AND (e.normalized=? OR regexp_matches(e.normalized,?))) GROUP BY file_sha""",[short,pattern,pattern,label,pattern])
        db.execute("""UPDATE events SET normalized=?, context_basis=m.basis, flags_json=CAST(to_json(list_append(cast(flags_json as varchar[]), 'context_expansion')) AS VARCHAR)
                  FROM matches m WHERE m.file_sha=events.file_sha AND family='keyword' AND normalized=?""",
                   [label,short])

PROVENANCE="""CAST(to_json(list(DISTINCT scope ORDER BY scope)) AS VARCHAR) AS scopes_json,
              count(*) AS evidence_count,
              CAST(to_json(list(DISTINCT source_path ORDER BY source_path)) AS VARCHAR) AS fields_json"""
def build(db):
    db.execute("""ALTER TABLE events ADD COLUMN source_path VARCHAR""")
    db.execute("""UPDATE events e SET source_path=e.scope||'.'||e.field||
        CASE WHEN s.field_key IN ('@nested','@graph') AND starts_with(e.member_path,'/')
             THEN '.'||split_part(e.member_path,'/',2) ELSE '' END
        FROM selected s WHERE e.file_sha=s.file_sha AND e.scope=s.scope AND e.field=s.field""")
    context_rules(db)
    db.execute("""CREATE TABLE direct AS SELECT * FROM events WHERE family='keyword' AND status='kept'""")
    db.execute(f"""CREATE TABLE links AS SELECT file_sha,normalized AS keyword,
              {PROVENANCE},
              '{VERSION}' AS rule_version,
              bool_or(kind='tags') AS from_tags, bool_or(kind='keywords') AS from_keywords,
              bool_or(kind='topics') AS from_topics,
              bool_and(contains(flags_json,'possible_list')) AS possible_list,
              bool_or(contains(flags_json,'context_expansion')) AS expanded_abbreviation
              FROM direct GROUP BY file_sha,normalized""")
    db.execute("""CREATE TABLE frequency AS
        WITH forms AS (SELECT normalized AS keyword,count(DISTINCT raw_segment) AS raw_form_count,
                count(DISTINCT base) AS base_form_count FROM direct GROUP BY normalized)
        SELECT keyword,count(*) AS content_count,sum(evidence_count)::BIGINT AS evidence_count,
          count(*) FILTER(from_tags) AS tag_contents,
          count(*) FILTER(from_keywords) AS keyword_contents,
          count(*) FILTER(from_topics) AS topic_contents,
          count(*) FILTER(len(CAST(scopes_json AS VARCHAR[]))>1) AS cross_scope_contents,
          max(raw_form_count) AS raw_form_count,max(base_form_count) AS base_form_count
        FROM links JOIN forms USING(keyword) GROUP BY keyword""")
    db.execute("""CREATE TABLE changes AS SELECT coalesce(v.file_sha,n.file_sha) AS file_sha,
        coalesce(v.keyword,n.keyword) AS keyword,
        CASE WHEN v.file_sha IS NULL THEN 'added' ELSE 'removed' END AS change_type
        FROM baseline v FULL OUTER JOIN links n USING(file_sha,keyword)
        WHERE v.file_sha IS NULL OR n.file_sha IS NULL""")
    db.execute("""CREATE TABLE field_index AS
        WITH counts AS (SELECT file_sha,scope,field,count(*) AS events,
            count(*) FILTER(status='kept') AS kept,
            bool_or(status='withheld') AS withheld
            FROM events GROUP BY 1,2,3)
        SELECT s.file_sha,s.scope,s.field,s.field_key,s.value_type,s.value_state,s.value_encoding,
            sha256(value_json) AS value_sha256, events,kept,withheld,
            CASE WHEN field_key IN ('tags','tag','keywords','keyword','topic','topics','xtags','skillstags','metadata.clawdbot.tags','shareableskills.tags') AND NOT withheld
                THEN value_json END AS keyword_value_json
        FROM selected s JOIN counts USING(file_sha,scope,field)""")

def tables():
    return {
     'content_keywords':"""SELECT file_sha,keyword,scopes_json,evidence_count,rule_version,
            fields_json,from_tags,from_keywords,from_topics,possible_list,expanded_abbreviation FROM links ORDER BY file_sha,keyword""",
     'keyword_statistics':'SELECT * FROM frequency ORDER BY content_count DESC,keyword',
     'content_classifications':f"""SELECT file_sha,kind,normalized AS label,{PROVENANCE}
            FROM events WHERE family='classification' AND status='kept'
            GROUP BY file_sha,kind,normalized ORDER BY 1,2,3""",
     'activation_phrases':f"""SELECT file_sha,CASE WHEN family='exclusion' THEN 'negative'
            ELSE 'activation' END AS role,kind,normalized AS phrase,{PROVENANCE}
            FROM events WHERE family IN ('activation','exclusion') AND status='kept'
            GROUP BY file_sha,family,kind,normalized ORDER BY 1,2,3,4""",
     'capability_evidence':"""SELECT e.file_sha,e.scope,e.field,e.kind,e.member_path,e.segment_index,
            e.normalized AS evidence_text,CASE WHEN e.status='source_reference' THEN 'reference'
            WHEN e.kind='edam_operation' THEN 'external_id'
            WHEN e.kind IN ('declared_capability','declared_capability_name','declared_capability_id')
            THEN 'author_label' ELSE 'supporting_text' END AS evidence_type,
            f.value_sha256 FROM events e JOIN field_index f USING(file_sha,scope,field)
            WHERE e.family IN ('capability','reference') AND e.status IN ('kept','source_reference')
            AND f.value_state='present'
            ORDER BY 1,2,3,5,6""",
     'source_fields':"SELECT * FROM field_index ORDER BY file_sha,scope,field",
     'transformations':"""SELECT * FROM events ORDER BY file_sha,scope,field,member_path,segment_index""",
     'pair_changes':"SELECT * FROM changes ORDER BY file_sha,keyword",
    }
