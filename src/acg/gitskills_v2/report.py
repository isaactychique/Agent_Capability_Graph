"""Counts at distinct grains. A spelling change is not a new skill."""
def summarize(db):
    def val(sql): return db.execute(sql).fetchone()[0]
    def rows(sql):
        r=db.execute(sql)
        keys=[desc[0] for desc in r.description]
        return [dict(zip(keys,row)) for row in r.fetchall()]
    def counts(sql):
        return rows('SELECT count(DISTINCT file_sha) AS contents,count(DISTINCT keyword) AS terms,count(*) AS pairs FROM ('+sql+')')[0]
    res={
      'v1':counts('SELECT file_sha,keyword FROM baseline'),
      'v2_tags_only':counts("SELECT DISTINCT file_sha,normalized AS keyword FROM direct WHERE field='tags'"),
      'v2_before_separator_and_form_rules':counts('SELECT DISTINCT file_sha,base AS keyword FROM direct'),
      'v2':counts('SELECT file_sha,keyword FROM links'),
      'v2_without_possible_lists':counts('SELECT file_sha,keyword FROM links WHERE NOT possible_list'),
      'nested_keyword_contents':val("""SELECT count(DISTINCT file_sha) FROM direct JOIN field_index
           USING(file_sha,scope,field) WHERE field_key='@nested'"""),
      'nested_only_contents':val("""SELECT count(*) FROM (SELECT file_sha FROM direct JOIN field_index
           USING(file_sha,scope,field) GROUP BY file_sha HAVING bool_and(field_key='@nested'))"""),
      'keyword_sources':val('SELECT count(DISTINCT source_path) FROM direct'),
      'added_contents':val('SELECT count(distinct file_sha) FROM links ANTI JOIN baseline USING(file_sha)'),
      'lost_contents':val('SELECT count(distinct file_sha) FROM baseline ANTI JOIN links USING(file_sha)'),
      'pairs_added':val("SELECT count(*) FROM changes WHERE change_type='added'"),
      'pairs_removed':val("SELECT count(*) FROM changes WHERE change_type='removed'"),
      'pairs_same':val('SELECT count(*) FROM links SEMI JOIN baseline USING(file_sha,keyword)'),
      'kept_keyword_events':val('SELECT count(*) FROM direct'),
      'groups_with_multiple_base_forms':val("SELECT count(*) FROM frequency WHERE base_form_count>1"),
      'groups_with_multiple_raw_forms':val("SELECT count(*) FROM frequency WHERE raw_form_count>1"),
      'contents_in_multiple_base_groups':val("""SELECT count(distinct file_sha) FROM links JOIN frequency USING(keyword)
            WHERE base_form_count>1"""),
      'changed_by_separator_contents':val("SELECT count(distinct file_sha) FROM direct WHERE contains(flags_json,'word_separator')"),
      'both_scopes':val('SELECT count(*) FROM links WHERE json_array_length(scopes_json)>1'),
      'multi_field':val('SELECT count(*) FROM links WHERE json_array_length(fields_json)>1'),
      'withheld_declarations':val('SELECT count(*) FROM field_index WHERE withheld'),
      'source_coverage':rows("""SELECT kind,count(*) AS events,count(DISTINCT file_sha) AS contents,
           count(DISTINCT (file_sha,normalized)) AS pairs, count(DISTINCT normalized) AS terms
           FROM direct GROUP BY 1 ORDER BY 1"""),
      'keyword_flags':rows("""SELECT flag,count(*) AS events,count(DISTINCT file_sha) AS contents FROM
           (SELECT file_sha,unnest(flags_json::VARCHAR[]) AS flag FROM direct) GROUP BY 1 ORDER BY 1"""),
      'context_expansions':rows("""SELECT base,normalized,count(DISTINCT file_sha) AS contents FROM direct
           WHERE contains(flags_json,'context_expansion') GROUP BY 1,2 ORDER BY 1,2"""),
      'statuses':rows("""SELECT family,status,count(*) AS events,count(DISTINCT file_sha) AS contents
           FROM events GROUP BY 1,2 ORDER BY 1,2"""),
      'lost_v1_by_reason_overlapping':rows("""SELECT status,count(DISTINCT file_sha) AS contents FROM events
           SEMI JOIN (SELECT DISTINCT file_sha FROM baseline ANTI JOIN links USING(file_sha)) USING(file_sha)
           WHERE family='keyword' AND field='tags' GROUP BY 1 ORDER BY 1"""),
      'supplementary':rows("""SELECT family,kind,count(*) AS events,count(DISTINCT file_sha) AS contents
           FROM events WHERE status='kept' AND family<>'keyword' GROUP BY 1,2 ORDER BY 1,2"""),
      'coverage':{about:val("SELECT count(distinct file_sha) FROM events WHERE status='kept' AND ("+expr+")") for about,expr in {
        'keyword_or_category_or_domain':"family='keyword' OR (family='classification' AND kind IN ('category','domain'))",
        'keyword_or_any_classification':"family IN ('keyword','classification')",
        'any_kept_text_or_identifier':"family IN ('keyword','classification','activation','exclusion','capability')",
        'declared_capability_text':"family='capability' AND kind IN ('declared_capability','declared_capability_id','declared_capability_name')",
        'negative_context':"family='exclusion'"}.items()},
      'description_join':val("""SELECT count(*) FROM scope_contents WHERE description_state='present'
                               AND nullif(trim(description),'') IS NOT NULL"""),
      'top_keywords':rows('SELECT * FROM frequency ORDER BY content_count DESC,keyword LIMIT 50'),
      'examples':rows("""WITH forms AS (SELECT normalized AS keyword,base,count(distinct file_sha) AS n
         FROM direct GROUP BY 1,2) SELECT keyword,max(content_count) AS contents,
         string_agg(base||' ('||n||')',' / ' ORDER BY n DESC,base) AS spellings FROM forms JOIN frequency USING(keyword)
         WHERE keyword IN ('machine learning','ai','node.js','ci/cd','prompt chain','code review','kubernetes',
         'data analysis','access control','social media','project management','deep learning','text to speech',
         'natural language processing','large language model','computer vision','cloud security','software development',
         'best practices','web search','unit testing','postgresql','github actions','container validation')
         GROUP BY 1 ORDER BY 2 DESC,1"""),
    }
    return res

def observed(s,schemas,validation):
    lines=['# Observed results', '',
      'A content is a different file_sha. A pair is one content and one search label. '
      'Use manifest.json to distinguish the full run from a sample.', '',
      '| Run | Contents | Different labels | Pairs |','|---|---:|---:|---:|']
    for name,key in [('Published v1 within run scope','v1'),('v2 on exact tags fields only','v2_tags_only'),
          ('All accepted v2 sources before separator and form rules','v2_before_separator_and_form_rules'),
          ('All v2 keywords','v2'),('Optional strict subset excluding possible lists','v2_without_possible_lists')]:
        v=s[key]
        lines.append(f"| {name} | {v['contents']:,} | {v['terms']:,} | {v['pairs']:,} |")
    lines.extend(['',
      'The third row holds accepted segments fixed. It already includes list repair, filtering, whitespace and case processing. '
      'The final normalization can also resolve one abbreviation differently across contexts.',
      '',f"Relative to v1, {s['added_contents']:,} contents gained their first usable keyword and {s['lost_contents']:,} lost their last. "
      f"The net change is {s['v2']['contents']-s['v1']['contents']:+,} contents. "
      f"The exact pair diff contains {s['pairs_same']:,} unchanged, {s['pairs_added']:,} added and {s['pairs_removed']:,} removed. "
      'A renamed keyword produces both an addition and a removal. The diff is not a count of new concepts.',
      '',f"{s['nested_keyword_contents']:,} contents use nested provider keywords. "
      f"{s['nested_only_contents']:,} have no other accepted direct keyword source. "
      f"{s['multi_field']:,} pairs have evidence from at least two field paths.",
      '', '## Observed forms','',
      'Counts in parentheses are distinct contents per base form. Counts can overlap. '
      'Base forms have already been trimmed and case-folded. Each row on the right counts each content once.',
      '', '| Stored keyword | Contributing base forms | Contents |','|---|---|---:|'])
    for item in s['examples']:
        lines.append(f"| {item['keyword']} | {item['spellings']} | {item['contents']:,} |")
    lines.extend(['','## Reasons for losing all v1 keywords','',
        'One content can have more than one reason. Raw declarations remain addressable in the metadata snapshot.',
        '', '| Reason | Contents |','|---|---:|'])
    for item in s['lost_v1_by_reason_overlapping']:
        lines.append(f"| {item['status']} | {item['contents']:,} |")
    lines.extend(['','## Output inventory','',
        '| Table | Rows | Contents |','|---|---:|---:|'])
    for filename,spec in schemas.items():
        total='–' if spec['contents'] is None else format(spec['contents'],',')
        lines.append(f"| {filename} | {spec['rows']:,} | {total} |")
    lines.extend(['',f"All {validation['checks']} automatic integrity checks passed. "
          f"{s['withheld_declarations']:,} declarations matched a precautionary pattern and have no exported text. "
          'Structural checks cannot establish meaning, intent or successful execution.',''])
    return '\n'.join(lines)
