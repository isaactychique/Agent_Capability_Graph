# Offline GitSkills tags and Registry snapshot audit

These standalone research scripts audit saved inputs. They do not collect remote
data, execute MCP servers, or participate in the production graph pipeline.

## Inputs and environment

Validated using Python 3.14, DuckDB 2.0.1 and PyYAML 6.0.4. Install the optional
requirements in this directory in a separate environment.

- GitSkills: four Parquet assets and manifest.json from
  [gitskills-metadata-v1](https://github.com/isaactychique/Agent_Capability_Graph/releases/tag/gitskills-metadata-v1).
  Upstream revision: ebab17454a7c236f8f26b183567f1a126f42e3f8.
- Registry: the saved December 2, 2026 traversal, with 802 page-NNNN.json
  files and summary.json. Each page contains {"url": "...", "data": {"servers":
  [...], "metadata": {"count": 100, "nextCursor": "..."}}}.
  The summary records start/end UTC times, filter, pages, rows, distinct_names,
  distinct_name_version, statuses, with_remotes, and with_packages.
- Optional original-text checks additionally require the original GitSkills
  data/artifacts/*.parquet files (including content and dedup_primary), and a
  checkout at 7c81c560a4a76973d398616e867f25da44f19bd5.

**Availability limitation:** Registry raw pages and record-level exports remain
in the local delivery archive; this PR publishes aggregate evidence and page
checksums, not a downloadable Registry dataset release. A fresh live fetch will
not necessarily reproduce the archived numbers. GitSkills release files alone
also do not contain the original Markdown needed for the source spot-check.

## Run

Use an output directory that does not yet exist:

```sh
python scripts/data_audit/analyze.py --release /path/to/release --registry /path/to/registry_snapshot --out /path/to/new_output
python scripts/data_audit/deepen.py --out /path/to/new_output --repo /path/to/pinned_repo --raw /path/to/gitskills_snapshot --registry /path/to/registry_snapshot
python scripts/data_audit/cooccurrence.py /path/to/new_output
```

The first script verifies source hashes, keys, joins and pagination and exports
tag and Registry tables. It contains expected tag declaration counts for the
specified GitSkills snapshot; it is not a schema-independent general importer.
It refuses to reuse an output directory. The later scripts update their own
derived files in that output directory.

The second script computes the list-only policy, reconciles the previous
value_groups.csv, profiles nested Registry fields, and re-parses a deterministic
source sample. Its source sample is not a random accuracy evaluation.
The third computes top-100 list-tag co-occurrence connected components.

## Units and transformations

- A content is identified by file_sha; an occurrence is a repository/path
  appearance. name is not a unique identifier.
- Top-level tags and metadata.tags are kept separate, then unioned by
  (file_sha, normalized_tag).
- Normalization is strip + casefold, not synonym resolution.
- Policy A: nonblank string members of YAML lists only.
- Policy B: policy A plus a nonblank scalar string retained as one whole label.
  Commas/semicolons do not trigger speculative splitting.
- Non-string values, duplicates and empty declarations are recorded separately.
  The lexical label "empty" is not a missing-value sentinel.
- Tag frequencies count distinct contents. The occurrence-weighted export
  reports file occurrence and repository coverage separately.
- Registry server rows represent latest-version names in this traversal.
  Package and remote rows retain parent name/version and array index.
- Raw values and raw Registry responses are preserved in local exports; source
  page and zero-based row allow record tracing.
- Repository grouping is lexical (host case, trailing slash/.git normalization),
  not entity equivalence. Endpoint equality does not prove service identity.
- Theme rules are limited manual suggestions, not a validated taxonomy.
- Co-occurrence uses top 100 policy-A labels, shared contents >= 30 and Jaccard
  >= 0.20. Connected components do not establish semantic equivalence.

See [the dated report](../../reports/data-audit-2026-12-03/README.md).
