"""Audit the re-opened Parquet files, not just intermediate counts."""
from .normalize import clean, SENSITIVE
from .aggregate import tables

def check(db,out):
    tests={}
    def scalar(sql):
        return db.execute(sql).fetchone()[0]
    def zero(name,sql):
        n=scalar(sql)
        tests[name]=int(n)
        if n: raise ValueError(f'{name}: {n} violations')
    def equal(name,left,right):
        zero(name,f'SELECT count(*) FROM (({left}) EXCEPT ALL ({right}))')
        zero(name+'_reverse',f'SELECT count(*) FROM (({right}) EXCEPT ALL ({left}))')
    for t in tables():
        db.read_parquet(str(out/(t+'.parquet'))).create_view('out_'+t)
    for t,keys in {'content_keywords':'file_sha,keyword','keyword_statistics':'keyword',
              'transformations':'file_sha,scope,field,member_path,segment_index',
              'content_classifications':'file_sha,kind,label',
              'activation_phrases':'file_sha,role,kind,phrase',
              'source_fields':'file_sha,scope,field','pair_changes':'file_sha,keyword',
              'capability_evidence':'file_sha,scope,field,member_path,segment_index'}.items():
        zero(t+'_duplicate_key',f'SELECT count(*) FROM (SELECT {keys} FROM out_{t} GROUP BY ALL HAVING count(*)>1)')
        zero(t+'_missing_key',f"SELECT count(*) FROM out_{t} WHERE "+' OR '.join(f'{k} IS NULL' for k in keys.split(',')))
        if 'file_sha' in keys: zero(t+'_orphan',f'SELECT count(*) FROM out_{t} ANTI JOIN scope_contents USING(file_sha)')
    zero('source_identity','SELECT count(*)-count(DISTINCT file_sha) FROM scope_contents')
    zero('source_selected',"""SELECT count(*) FROM selected s ANTI JOIN out_source_fields f
          ON (s.file_sha,s.scope,s.field,sha256(s.value_json))=(f.file_sha,f.scope,f.field,f.value_sha256)""")
    zero('source_count','SELECT abs((SELECT count(*) FROM selected)-(SELECT count(*) FROM out_source_fields))')
    zero('exact_source_declarations',"""SELECT count(*) FROM out_source_fields WHERE
        (keyword_value_json IS NOT NULL AND sha256(keyword_value_json)<>value_sha256) OR
        ((field_key IN ('tags','tag','keyword','keywords','topics','topic','xtags','skillstags','metadata.clawdbot.tags','shareableskills.tags') AND NOT withheld)
        IS DISTINCT FROM (keyword_value_json IS NOT NULL))""")
    zero('status',"""SELECT count(*) FROM out_transformations WHERE status IS NULL OR NOT json_valid(flags_json)
             OR ((status='kept') IS DISTINCT FROM (normalized IS NOT NULL)) OR normalized=''""")
    zero('event_parent','SELECT count(*) FROM out_transformations ANTI JOIN out_source_fields USING(file_sha,scope,field)')
    equal('event_counts','SELECT file_sha,scope,field,events,kept FROM out_source_fields',
          """SELECT file_sha,scope,field,count(*),count(*) FILTER(status='kept')
          FROM out_transformations GROUP BY 1,2,3""")
    zero('withheld_no_value',"""SELECT count(*) FROM out_source_fields s JOIN out_transformations e USING(file_sha,scope,field)
        WHERE withheld AND (keyword_value_json IS NOT NULL OR raw_segment IS NOT NULL OR normalized IS NOT NULL OR status!='withheld')""")
    zero('forbidden_keyword_source',"""SELECT count(*) FROM out_transformations JOIN out_source_fields USING(file_sha,scope,field)
           WHERE family='keyword' AND field_key NOT IN ('tags','tag','keyword','keywords','topics','topic','xtags','skillstags','metadata.clawdbot.tags','shareableskills.tags','@nested')""")
    db.execute("""CREATE TEMP VIEW kept AS SELECT * FROM out_transformations WHERE status='kept'""")
    equal('keyword_evidence',
      """SELECT file_sha,keyword,evidence_count,scopes_json::VARCHAR[],fields_json::VARCHAR[],
          from_tags,from_keywords,from_topics FROM out_content_keywords""",
      """SELECT file_sha,normalized,count(*),list_sort(list_distinct(list(scope))),
        list_sort(list_distinct(list(source_path))),bool_or(kind='tags'),bool_or(kind='keywords'),bool_or(kind='topics')
        FROM kept WHERE family='keyword' GROUP BY 1,2""")
    equal('distribution','SELECT keyword,content_count,evidence_count,tag_contents,keyword_contents,topic_contents FROM out_keyword_statistics',
          """SELECT keyword,count(*),sum(evidence_count),sum(from_tags),sum(from_keywords),sum(from_topics)
             FROM out_content_keywords GROUP BY 1""")
    equal('source_forms','SELECT keyword,base_form_count,raw_form_count FROM out_keyword_statistics',
          """SELECT normalized,count(DISTINCT base),count(DISTINCT raw_segment) FROM kept WHERE family='keyword' GROUP BY 1""")
    equal('classifications','SELECT file_sha,kind,label,evidence_count FROM out_content_classifications',
          "SELECT file_sha,kind,normalized,count(*) FROM kept WHERE family='classification' GROUP BY 1,2,3")
    equal('activation_roles','SELECT file_sha,role,kind,phrase,evidence_count FROM out_activation_phrases',
          """SELECT file_sha,CASE WHEN family='exclusion' THEN 'negative' ELSE 'activation' END,kind,normalized,count(*)
             FROM kept WHERE family IN ('activation','exclusion') GROUP BY 1,2,3,4""")
    equal('capability_trace','SELECT file_sha,scope,field,member_path,segment_index,evidence_text,value_sha256 FROM out_capability_evidence',
          """SELECT file_sha,scope,field,member_path,segment_index,normalized,value_sha256 FROM out_transformations
             JOIN out_source_fields USING(file_sha,scope,field) WHERE family IN ('reference','capability')
             AND status IN ('kept','source_reference') AND value_state='present'""")
    zero('only_declared_nested_labels',"""SELECT count(*) FROM kept JOIN out_source_fields USING(file_sha,scope,field)
          WHERE field_key='@nested' AND family='keyword' AND lower(split_part(member_path,'/',2)) NOT IN ('tags','keywords','topics')""")
    zero('negative_separation',"""SELECT count(*) FROM kept JOIN out_source_fields USING(file_sha,scope,field)
          WHERE field_key IN ('whennottouse','negativetriggers','antitriggers') AND family!='exclusion'""")
    zero('context_evidence',"""SELECT count(*) FROM out_transformations WHERE
        contains(flags_json,'context_expansion') IS DISTINCT FROM (context_basis IS NOT NULL)""")
    zero('core_restrictions',"""SELECT count(*) FROM out_transformations
         WHERE family='keyword' AND status='kept'
         AND regexp_matches(lower(source_path),'(trigger|avoid|activat|intent|exclude|negativ|router|match|input|output|schema|example)')""")
    zero('invalid_flag_values',"""SELECT count(*) FROM out_content_keywords WHERE
        rule_version IS NULL OR possible_list IS NULL OR expanded_abbreviation IS NULL OR
        json_array_length(scopes_json) NOT BETWEEN 1 AND 2""")
    zero('source_join_repair',"""SELECT count(*) FROM kept e JOIN scope_contents c USING(file_sha)
          WHERE contains(flags_json,'exact_name_join') AND raw_segment IS DISTINCT FROM c.name""")
    equal('v1_reconciliation',
        'SELECT file_sha,keyword FROM out_content_keywords',
        """(SELECT file_sha,keyword FROM baseline ANTI JOIN out_pair_changes USING(file_sha,keyword))
           UNION ALL SELECT file_sha,keyword FROM out_pair_changes WHERE change_type='added'""")
    zero('removed_actually_in_v1',"""SELECT count(*) FROM out_pair_changes ANTI JOIN baseline USING(file_sha,keyword) WHERE change_type='removed'""")
    zero('added_actually_new',"""SELECT count(*) FROM out_pair_changes SEMI JOIN baseline USING(file_sha,keyword) WHERE change_type='added'""")
    zero('core_shape',"""SELECT count(*) FROM out_content_keywords WHERE
          trim(keyword)<>keyword OR regexp_matches(keyword,'[,，、]|  ') OR evidence_count<1 OR
          json_array_length(scopes_json)<1 OR json_array_length(fields_json)<1 OR
          NOT (from_tags OR from_keywords OR from_topics)""")
    terms=[r[0] for r in db.execute('select keyword from out_keyword_statistics').fetchall()]
    tests['normalization_stable']=sum(clean(term)[1]!=term for term in terms)
    tests['sensitive_keyword_pattern']=sum(bool(SENSITIVE.search(term)) for term in terms)
    tests['sensitive_published_value']=0
    values=db.execute('SELECT DISTINCT normalized FROM kept WHERE family<>\'keyword\'')
    while rows:=values.fetchmany(8192):
        tests['sensitive_published_value']+=sum(bool(SENSITIVE.search(term)) for term, in rows)
    if any(tests.values()): raise ValueError({k:v for k,v in tests.items() if v})
    return dict(passed=True,checks=len(tests),violations=tests)
