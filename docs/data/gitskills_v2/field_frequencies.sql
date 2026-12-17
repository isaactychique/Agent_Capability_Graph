-- Run in DuckDB from the unpacked dataset. Rank by distinct file content.
WITH selected AS (
    SELECT DISTINCT field, normalized AS field_value, file_sha
    FROM 'transformations.parquet'
    WHERE status = 'kept' AND normalized IS NOT NULL AND (
        (field IN ('keywords', 'topics') AND family = 'keyword')
        OR (field IN ('category', 'domain', 'subdomain', 'tools', 'platforms', 'tech_stack')
            AND family = 'classification')
        OR (field IN ('triggers', 'when_to_use') AND family = 'activation')
        OR (field = 'capabilities' AND family = 'capability'
            AND kind IN ('declared_capability', 'declared_capability_id', 'declared_capability_name'))
    )
), totals AS (
    SELECT field, count(DISTINCT file_sha) AS files_with_field,
           count(DISTINCT field_value) AS distinct_values
    FROM selected GROUP BY field
), ranks AS (
    SELECT field, field_value, count(*) AS files_with_value,
           row_number() OVER (PARTITION BY field ORDER BY count(*) DESC, field_value) AS position
    FROM selected GROUP BY field, field_value
)
SELECT field, position, field_value, files_with_value, files_with_field, distinct_values,
       round(files_with_value * 100.0 / files_with_field, 2) AS percent_of_files_with_field
FROM ranks JOIN totals USING (field)
WHERE position <= 10
ORDER BY field, position;
