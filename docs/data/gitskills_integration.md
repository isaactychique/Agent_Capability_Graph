> Corpus update (December 3, 2026): all 275 canonical Skills are now selected.
> Only servers with recorded tools enter the RDF. The December 16 Sun expansion
> now contains 35 servers / 501 tools; the older counts below describe the initial
> metadata-release integration. Current evidence: `reports/releases/integration.json`.
> Previous 110-Skill counts below describe the earlier snapshot. See
> [corpus policy](../architecture/corpus_policy.md).

# GitSkills metadata release integration

## Scope and reproducibility

The four named Parquet assets of `gitskills-metadata-v1` are cached under
`data/imports/gitskills_metadata_v1/`. They total about 757 MB (decimal) and remain
outside Git with the full source cache. `manifest.json` and `SHA256SUMS` are
retained locally; the verified manifest is stored in canonical metadata and
exported as `reports/gitskills_import/source_manifest.json`. Every offline import verifies all asset hashes and the manifest,
requires export schema v1 and source revision
`ebab17454a7c236f8f26b183567f1a126f42e3f8`, and reads the files with DuckDB.

This cache is source evidence. The working store remains `data/acg.sqlite3`, and
there is one selected RDF output. The release does not automatically add millions
of Skills or change the frozen sample.

## Commands

The importer requires DuckDB (also listed in the GitSkills ingestion dependencies).
Download or verify the public release, then synchronize the canonical database:

```bash
.venv/bin/python -m pip install 'duckdb>=1.0,<2.0'
.venv/bin/python pipeline.py collect --source gitskills-release
```

Once cached, rebuild offline:

```bash
.venv/bin/python pipeline.py import
.venv/bin/python pipeline.py run
.venv/bin/python pipeline.py competency-questions
```

If no release manifest is present, ordinary imports keep working with their other
sources and record `not_downloaded`. If the release is present but incomplete or
corrupt, import fails and retains the previous working database. Do not copy the
Source code ZIP in place of the release attachments.

## Identity matching

1. Read the selected canonical Skills' source records to establish repository and
   exact SKILL.md path. Registry records provide those explicitly; curated records
   use pinned GitHub/raw source locations.
2. Join release occurrences by case-insensitive repository identity and exact path.
3. Accept only content matching a known source SHA-256, or a known Git blob hash
   without contradictory content-hash evidence. A hash-mismatch release row is
   never accepted. Do not match by display name or location alone.
4. Fetch fields by `file_sha`, and repository snapshots by `repo_full_name`, only
   for accepted matches. Preserve distinct source/version declarations.

`file_sha` is a Git blob identifier, not a commit revision. A representative
content location does not establish ownership. Release source revision belongs
to the dataset snapshot, not to an arbitrary repository commit.

## Current matched sample

- Selected Skills: **110**, unchanged.
- Skills matched with verified content: **51**.
- Unmatched: **59** — 53 source locations absent from the release, six with a
  different or unverified content identity.
- Accepted occurrences: **51**; release field rows imported: **342**.
- Repository snapshots retained: **7**, of which three report a license identifier;
  the others retain an explicit empty-license state.

These are exact-match enrichment results, not a recall or data-quality score.
An unmatched Skill is not defective or incapable. The report preserves its reason
rather than silently replacing its source version to increase the match count.

## Canonical storage

| Table | Role |
| --- | --- |
| `release_match` | Selected canonical Skill ↔ repository/path/content match, parse state and match basis |
| `release_field` | Original field, scope, YAML type, value state, encoding and serialized value |
| `release_repository` | Repository license/state and complete source repository payload |
| `metadata` / `gitskills_release` | Import policy, manifest hash, counts and per-source decisions |

Foreign-key/integrity checks and explicit orphan checks run before the temporary
canonical database replaces the working store. Reimport reconstructs these tables
from the cache, preserving the existing sample rather than appending duplicates.

## RDF representation

- `acg:SkillSourceOccurrence` links a matched Skill, repository, path, Git blob,
  parse status and matching method to the release provenance.
- Every field is an `acg:SkillMetadataObservation`, preserving original field path,
  scope, YAML type, value state, `json`/`typed_json` encoding and raw JSON.
- The full `metadata` container and its direct children are retained. They overlap;
  do not sum them as independent declarations.
- `typed_json` values remain tagged trees, without automatic flattening into
  properties. Ordinary supported string/list/boolean fields can also be projected.
  False and zero remain present; explicit empty values remain separate from missing
  rows. Parse errors do not establish that a field was undeclared.
- `acg:CodeRepository` represents the repository. Its `schema:license` is populated
  only for a reported identifier; `RepositoryLicenseObservation` preserves all
  repository states, including empty/unknown values.
- A repository license is **never copied onto a Skill**. The exporter/dataset
  license is a third scope, not an effective Skill license.
- All field names are retained as observations, including extensions not yet
  projected into named ontology properties. Repository attributes beyond the
  license/identity remain in the canonical payload; not all are projected to RDF.

SHACL covers the repository, matching links and source-backed field structure.
It does not establish legal validity, semantic capability accuracy or execution.

## Demonstration

```bash
# Source Skill licenses versus repository snapshot licenses
.venv/bin/python pipeline.py query skill_repository_licenses.rq

# CQ11 also returns repository identities/types without inheriting their values
.venv/bin/python pipeline.py query cq11_licenses.rq

# Newly available raw fields
.venv/bin/python pipeline.py query cq21_skill_tags.rq --field tags
.venv/bin/python pipeline.py query cq23_skill_invocation.rq --field user-invocable
.venv/bin/python pipeline.py query metadata_evidence.rq --field tags
```

Reports: `reports/gitskills_import/summary.json` and `matching.csv`. The summary
includes individual matching decisions. The initial integration RDF had **19,130 triples**,
with the same 10 servers, 55 tools, 110 Skills and 227 capability assertions.
Additional metadata and repository nodes do not invent new capability assertions.
See [release data guide](gitskills.md) for all columns and encodings.

## Concrete license example in the imported data

For `analyze-sessions`, the matched parsed Skill content has no license declaration,
while its repository snapshot reports MIT. The comparison query leaves the Skill
license blank with `not_declared_in_parsed_content`, and shows MIT only in the
repository column. For `crimeometer`, the Skill declares MIT while the repository
snapshot has an empty license field. Neither source scope fills the other.
Other pre-existing observations are retained with their own provenance; this
comparison specifically describes the verified release content/snapshot.
