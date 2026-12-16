# GitSkills keyword processing

This standalone export processes the complete metadata release, independently of
canonical corpus selection and RDF generation. Names are not identifiers.
`file_sha` joins contents, occurrences and metadata fields; `repo_full_name` joins
occurrences and repositories. Keywords here are normalized labels from source authors' top-level `tags` and
`metadata.tags`; they are not terms generated from descriptions or inferred
capability classes. Labels describe source declarations, not verified capabilities.
No source body or instruction is executed.

The standalone exporter prepares modeling inputs. Since December 16, the main
pipeline also consumes its versioned release through `src/acg/releases.py`.
It joins `content_keywords.file_sha` to existing content-verified `release_match`
rows, stores `release_keyword` in the canonical SQLite database, and projects
`schema:keywords` with source/rule provenance. Raw `acg:declaredTag` and metadata
observations remain separate. Only one of the current 275 Skills matches declared
cleaned tags: `phoenix-observability`, with eight keywords. Missing tags are not
invented from descriptions or capability names.

```bash
.venv/bin/python pipeline.py collect --source sun-releases
.venv/bin/python pipeline.py run
.venv/bin/python pipeline.py query skill_keywords.rq
.venv/bin/python pipeline.py query keyword_evidence.rq
```

Imports verify ZIP and table checksums and require the keyword release's metadata
revision/manifest hash to match the verified metadata release. Evaluation snapshot
v3 uses cleaned labels when matched, otherwise existing raw declarations. Snapshot
v2 and its old relevance references remain frozen.

## Run

From the repository root, with Python 3.11 or later:

```bash
python -m venv .venv
.venv/bin/pip install -r src/acg/ingestion/gitskills/requirements.txt
PYTHONPATH=src .venv/bin/python -m acg.gitskills_tags \
  --input /path/to/gitskills-metadata-v1 --output /path/to/new-keywords-directory
PYTHONPATH=src .venv/bin/python -m acg.gitskills_tags \
  --input /path/to/gitskills-metadata-v1 --output /path/to/new-sample-directory \
  --limit-contents 25
PYTHONPATH=src .venv/bin/python -m unittest discover -s tests -p test_gitskills_tags.py -v
```

All four input Parquet files, `manifest.json` and `SHA256SUMS` are required.
Get the existing inputs from the
[metadata release](https://github.com/isaactychique/Agent_Capability_Graph/releases/tag/gitskills-metadata-v1).
Direct assets use this verified base URL:
`https://github.com/isaactychique/Agent_Capability_Graph/releases/download/gitskills-metadata-v1/`
with filenames `contents.parquet`, `occurrences.parquet`, `repositories.parquet`,
`metadata_fields.parquet`, `manifest.json`, and `SHA256SUMS`.
The original dataset revision is
`ebab17454a7c236f8f26b183567f1a126f42e3f8`.

The output must be a new directory. A failed run can leave partial files and must
not be treated as a release: only a completed manifest, checksums and passing
validation establish completion. Run again into a new directory after a failure.
Sample mode validates all input files, then selects the first N *tag-declaring*
content hashes in lexical order, retaining both scopes. It is deterministic,
not random or statistically representative. Full and sample manifests are explicit.

The module entry point is stable; callers should not invoke internal file paths.
Modules separate input checks, extraction, lexical rules, aggregation, export and
validation. The processing does not mutate the existing graph ingestion behavior.

## Rules: gitskills-tags-v1

- Read exactly `field=tags` in both `scope=top` and `scope=metadata`.
- Apply identical rules to a scalar string and every string member of a list.
- Split ASCII comma `,` and full-width Chinese comma `，` wherever present.
  This is lexical splitting, not CSV parsing: quotes/backslashes in a tag do not
  escape commas. Do not try to infer phrase semantics.
- Trim Unicode whitespace at segment edges, then use Python Unicode `casefold()`.
  Preserve interior whitespace and do not apply Unicode compatibility normalization.
  Casefold collisions are intentional lexical normalization; evidence remains intact.
- Empty segments produce evidence rows with null keyword. Empty lists also retain
  a sentinel evidence row. Neither produces an association.
- Do not split spaces, hyphens, slashes, dots, semicolons, pipes, newlines or `、`.
  Flag semicolons, pipes, newlines, tabs and `、` for future review. Interior text is retained; edge whitespace is still trimmed.
  The real corpus has `TL;DR`, explaining why semicolons are not delimiters.
- Deduplicate by `(file_sha, keyword)` across both scopes. Retain the sorted scope
  list and evidence count, with every original member/segment in transformations.
- Non-string values, nested lists/mappings, nulls and typed date/reference objects
  remain typed evidence. Do not flatten, dereference, stringify as a tag or discard.
- Labels longer than 80 code points are flagged, not removed. Flags describe
  mechanics or possible review needs, not proof of invalid metadata.

The complete original declaration is kept in `tag_declarations.value_json`,
including its source type, state and encoding. Tagged JSON is decoded only for
actual string nodes; its date/reference nodes are retained verbatim.

To revise rules after review, copy the output `rules.json`, change its version and
pass `--rules /path/to/rules.json`. The configuration permits delimiter characters,
casefold/preserve, trimming, review characters and length threshold. Structural
changes to decoding require code changes and tests. The built-in version cannot
be reused for different settings. The manifest hashes the effective rules and all
implementation modules. Do not mutate a published output in place.

## Data dictionary

Every table is delivered as UTF-8 CSV and Zstandard Parquet. Parquet is recommended
for exact types and joins. CSV uses standard quoting (some fields contain JSON or
newlines); read with a CSV reader. Empty CSV cells represent null in nullable output
fields. `raw_member_json` and the declaration JSON preserve exact original values,
including empty strings; use those rather than CSV empty cells for reconstruction.
All indices are zero-based; `-1` denotes a scalar declaration or sentinel.

| Table | Fields and meaning |
| --- | --- |
| `tag_declarations` | Unique `(file_sha,scope,field)`; `field` is `tags`; `value_type`, `value_state`, `value_encoding`, `value_json` are unchanged input columns. |
| `transformations` | Unique `(file_sha,scope,member_index,segment_index)`; `member_type` is the original member type (plain JSON numbers distinguish integer/float; typed JSON uses source type names); `raw_member_json` preserves the member, including tagged wrappers; `raw_segment` is the pre-trim comma segment; `keyword` is normalized or null; `flags_json` is a JSON string array; `rule_version` identifies the rules. Join declaration by `(file_sha,scope)`; no name matching. |
| `content_keywords` | Unique `(file_sha,keyword)`; `scopes_json` is a sorted JSON string array of source scopes; `evidence_count` counts nonempty transformation rows supporting the pair, including repeated declarations/members; `rule_version` identifies rules. |
| `keyword_statistics` | Unique `keyword`; `content_count` counts distinct contents, `evidence_count` sums supporting segments; `top_content_count` and `metadata_content_count` count distinct contents by source scope and overlap, so their sum can exceed `content_count`; `rule_version` identifies rules. |
| `pair_changes` | `change` is `added` or `removed`; `file_sha,keyword` is a content association relative to the no-split baseline. A replaced compound string is a removal, not a missing content. |

`summary.json` reports the before/after counts, flag counts per transformation row,
delimiter occurrence counts per original string member, and verifiable real examples.
The baseline uses trimmed/casefolded strings from both scopes without comma splitting.
It is only a comparison baseline, not a competing result or an A/B classification.
`validation.json` contains fail-fast input/output checks. `input_manifest.json` is
the unchanged upstream manifest. `manifest.json` records versions, code/rule hashes,
runtime, per-file row counts, byte sizes and SHA-256. `SHA256SUMS` also covers that
manifest (it cannot cover itself). Generated timestamps differ between reruns;
table checksums are compared independently from run metadata.

## Read and trace

```python
import duckdb
con = duckdb.connect()
result = '/path/to/keywords'
source = '/path/to/gitskills-metadata-v1'
print(con.execute('''
  SELECT keyword, content_count
  FROM read_parquet(?) ORDER BY content_count DESC, keyword LIMIT 20
''', [result + '/keyword_statistics.parquet']).fetchall())
print(con.execute('''
  SELECT k.file_sha, k.keyword, k.scopes_json, c.name,
         c.representative_repository, c.representative_path
  FROM read_parquet(?) k JOIN read_parquet(?) c USING(file_sha)
  WHERE k.keyword = ? ORDER BY k.file_sha LIMIT 10
''', [result + '/content_keywords.parquet', source + '/contents.parquet',
      'machine learning']).fetchall())
# Retrieve evidence for a returned content hash, keeping both scopes:
# SELECT * FROM transformations WHERE file_sha=? ORDER BY scope,member_index,segment_index
```

To find every repository occurrence, join `content_keywords` to upstream
`occurrences` on `file_sha`, then to `repositories` on `repo_full_name`.
A representative repository is only a convenient source pointer, not all origins.
Repository-weighted statistics are not content frequencies.

## Publication and limits

Get the processed dataset from the
[GitSkills keywords v1 release](https://github.com/isaactychique/Agent_Capability_Graph/releases/tag/gitskills-keywords-v1):

- [Dataset ZIP](https://github.com/isaactychique/Agent_Capability_Graph/releases/download/gitskills-keywords-v1/gitskills-keywords-v1.zip)
- [ZIP SHA-256](https://github.com/isaactychique/Agent_Capability_Graph/releases/download/gitskills-keywords-v1/gitskills-keywords-v1.zip.sha256)

The ZIP contains a guide and `gitskills-keywords-v1/`, with five tables in both
Parquet and CSV, effective rules, summary, input/output manifests, validation and
`SHA256SUMS`. Verify the ZIP before extraction, then the extracted files:

```bash
shasum -a 256 -c gitskills-keywords-v1.zip.sha256
unzip gitskills-keywords-v1.zip
cd gitskills-keywords-v1
shasum -a 256 -c SHA256SUMS
```

The original metadata release and its four tables remain unchanged; download
those inputs separately if joining content descriptions or repository occurrences.
Only code, rules, tests, small real samples and summary evidence live in Git.
The full processed data is distributed through the versioned release, avoiding
large files in ordinary Git history. Per-table row counts and checksums are also
available in [the committed manifest](../../reports/gitskills-tags/manifest.json).

This export inherits the original parser's coverage and limitations: no tags row
can mean absence or a parse failure; check `contents.parse_status`. Hash mismatch,
invalid YAML and other upstream statuses are not silently re-parsed or repaired.
One content can occur in many repositories; names are nonunique. No human semantic
review, synonym merging, classification, ontology redesign or tool execution has
been performed. Public source declarations are not claims of verified capability.
