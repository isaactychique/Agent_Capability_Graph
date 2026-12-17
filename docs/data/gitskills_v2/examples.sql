-- DuckDB. Run from the extracted v2 directory. Everything below is read-only.
SELECT keyword, content_count, base_form_count, tag_contents, keyword_contents, topic_contents
FROM 'keyword_statistics.parquet' ORDER BY content_count DESC, keyword LIMIT 25;

-- Actual spellings. Per-form counts can overlap.
SELECT normalized, base, count(DISTINCT file_sha) AS contents
FROM 'transformations.parquet'
WHERE family='keyword' AND status='kept'
  AND normalized IN ('machine learning','access control','ci/cd','ai')
GROUP BY 1,2 ORDER BY 1,3 DESC,2;

-- Alternative strict subset for comparing search performance.
SELECT count(DISTINCT file_sha) AS contents, count(*) AS pairs
FROM 'content_keywords.parquet' WHERE NOT possible_list;

-- Real content from the full run. A small sample might omit this SHA.
SELECT keyword, fields_json, evidence_count
FROM 'content_keywords.parquet'
WHERE file_sha='7d1dd6ea8bfb9888a3084adefc256c383bac1e47' ORDER BY keyword;

-- Display keywords alongside classifications while keeping their roles.
WITH labels AS (
  SELECT file_sha, 'keyword' AS role, keyword AS label FROM 'content_keywords.parquet'
  UNION ALL
  SELECT file_sha, kind AS role, label FROM 'content_classifications.parquet'
)
SELECT * FROM labels WHERE file_sha='7d1dd6ea8bfb9888a3084adefc256c383bac1e47'
ORDER BY role,label;

SELECT file_sha, role, kind, phrase FROM 'activation_phrases.parquet'
WHERE role='negative' ORDER BY file_sha, kind, phrase LIMIT 5;

SELECT file_sha, source_path, raw_segment, normalized, context_basis
FROM 'transformations.parquet' WHERE context_basis IS NOT NULL
ORDER BY file_sha, source_path, raw_segment LIMIT 10;

-- Optional. Uncomment after placing the metadata release next to this directory.
-- SELECT k.file_sha, c.name, c.description, k.keyword
-- FROM 'content_keywords.parquet' k
-- JOIN '../gitskills-metadata-v1/contents.parquet' c USING(file_sha)
-- WHERE k.keyword='machine learning' ORDER BY k.file_sha LIMIT 10;

-- SELECT e.file_sha, e.kind, f.value_type, f.value_json
-- FROM 'capability_evidence.parquet' e
-- JOIN '../gitskills-metadata-v1/metadata_fields.parquet' f USING(file_sha,scope,field)
-- WHERE e.evidence_type='reference' AND sha256(f.value_json)=e.value_sha256
-- ORDER BY e.file_sha, e.scope, e.field LIMIT 5;
