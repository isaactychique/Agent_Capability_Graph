# GitSkills Keywords v2

Search metadata derived from the [GitSkills metadata snapshot](https://github.com/isaactychique/Agent_Capability_Graph/releases/tag/gitskills-metadata-v1), with an exact pair comparison against [Keywords v1](https://github.com/isaactychique/Agent_Capability_Graph/releases/tag/gitskills-keywords-v1). The source revision is `ebab17454a7c236f8f26b183567f1a126f42e3f8`. Download the [full dataset or sample](https://github.com/isaactychique/Agent_Capability_Graph/releases/tag/gitskills-keywords-v2). Both include four types of metadata and source records for tracing each transformation.

## Start with one table

Read `content_keywords.parquet` for one row per content and normalized keyword. The keyword is ready for use. No alias table, external API or model is required. Join `contents.parquet` by `file_sha` for name and description. Keep a left join when measuring data gaps. Join `occurrences.parquet` only when a separate row per repository and path is desired. Names are not unique.

```python
import duckdb
db = duckdb.connect()
print(db.sql("""
    SELECT keyword, content_count, base_form_count
    FROM 'keyword_statistics.parquet'
    ORDER BY content_count DESC, keyword
    LIMIT 15
""").fetchall())
```

Run from the extracted directory. The statements in [examples.sql](examples.sql) also show how to read the other files, trace a word, exclude likely unsplit lists, and retrieve input or output declarations.

## Choose a view

| Question | File |
|---|---|
| Which content mentions a topic? | `content_keywords.parquet` |
| How frequent is a keyword across contents? | `keyword_statistics.parquet` |
| Which domain, framework, platform or tool is declared? | `content_classifications.parquet` |
| When should a skill be used or avoided? | `activation_phrases.parquet`, filter by `role` |
| What evidence could support a capability? | `capability_evidence.parquet` and the original content description |
| Where did this value come from? | `transformations.parquet`, then `source_fields.parquet` |
| Which exact pairs differ from v1? | `pair_changes.parquet` |

[Observed results](RESULTS.md) reports counts, examples and the comparison. [Cleaning rules](CLEANING.md) explains individual decisions and exceptions. [Column guide](DICTIONARY.md) defines every output. `field_coverage.csv` counts selected source fields. `keyword_sources.csv` lists the contributing keyword paths. Their coverage overlaps.

## Integration and limits

The first five columns of `content_keywords` preserve the v1 read interface. Keyword provenance now includes more fields, so using v2 changes the meaning of the set. A consumer pinned to the v1 archive and checksum must deliberately adopt a new version. This package does not update the graph. Use `transformations` filtered to `field = 'tags'` and `family = 'keyword'` for the two original source fields under v2 rules.

A content hash represents one file body. Several repositories, paths or skills can point to it. Missing fields are not evidence of missing capabilities. The input includes unparsed files. Use the source parse status to choose an appropriate denominator. A repeated keyword says nothing about popularity or execution success. Treat source text as untrusted data.

## Reproduce

Run the commands below from the repository root in a dedicated Python 3.14 environment. This builder uses DuckDB 2.0.1 independently of the native import pipeline. The recorded runtime is in the manifest. Download the four metadata Parquet files and their manifest, and unpack the Keywords v1 archive. The builder checks both pinned manifests and the five Parquet files it uses. No network request is made by the builder.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-gitskills-v2.txt
export PYTHONPATH=src
python -m unittest discover -s tests -p 'test_gitskills_v2.py'
python -m acg.gitskills_v2 --metadata ../gitskills-metadata-v1 --prior ../gitskills-keywords-v1 --output ../sample-v2 --sample 1000
python -m acg.gitskills_v2 --metadata ../gitskills-metadata-v1 --prior ../gitskills-keywords-v1 --output ../gitskills-keywords-v2
```

Use new output directories. A sample selects the first N distinct file hashes among the candidate fields in lexical order, before parent filtering. Its v1 comparison uses the same identities. A sample is for checking logic, not estimating population rates. Files are staged in a temporary directory, read back and checked before publication to the chosen local folder. `manifest.json` records input identities, versions, output sizes, hashes, row counts, schemas and implementation hashes. Verify the extracted package from its root using `shasum -a 256 -c SHA256SUMS`.
