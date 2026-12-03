# Complete project workflow

Updated December 3, 2026. This document describes the implemented pipeline.
See [demo commands](../demos/demo_commands.md), [corpus policy](corpus_policy.md) and
[semantic validation protocol](../validation/capability_validation.md).

## 1. Architecture

```mermaid
flowchart TD
  A[Curated source snapshots] --> I[Import and identity reconciliation]
  B[Normalized registry snapshots] --> I
  C[GitSkills release: four verified Parquet tables] --> J[Match repository/path and verified content]
  I --> D[(Single canonical SQLite database)]
  D --> J
  J --> D
  D --> E[Candidate corpus: all canonical Skills and servers with tools]
  E --> M[Legacy explicit mappings and deterministic task extraction]
  E --> R[Fixed SKOS description rules]
  E --> P[Optional LLM request preparation]
  V[Draft fixed SKOS vocabulary: 20 concepts] --> R
  V --> P
  P --> L[Explicit EURECOM API execution]
  L --> Q[Validate response IDs, quotes, offsets and source identity]
  Q --> S[Saved candidate assertions]
  M --> G[RDF assembly with provenance]
  R --> G
  S --> G
  G --> F[Exclude Skills without capability assertions]
  F --> KG[One query RDF graph]
  F --> X[Excluded-Skill report; sources stay in SQLite]
  KG --> H[SHACL structure and retained-resource coverage]
  KG --> CQ[SPARQL competency questions]
  KG --> HR[Human semantic review: pending]
```

The diagram's release matching is part of `import`, not an independent database.
The default offline build does not call an LLM. Human review is a separate task;
there is no automatic human approval stage.

## 2. Source ingestion and canonical identities

Input snapshots live under `data/imports/`. The working database is
`data/acg.sqlite3`; there is no second working graph database.

```bash
.venv/bin/python pipeline.py import
```

Import atomically reconciles curated and registry records, imports cached Skill
bodies and frontmatter, and enriches verified matches from the local GitSkills
release. The four release tables are joined by `file_sha` and repository name.
Downloads are checked against SHA-256 checksums. Matching uses repository/path
plus verified content identity, not a Skill name alone.

- Skill identity: repository and Skill path.
- Server identity: repository/package evidence and reviewed explicit aliases;
  a common repository alone does not establish server identity.
- Tool identity: canonical parent server and exact tool name.
- All source records and their observations remain available after merging.
- Skill license, repository license and dataset license stay separate.
- Tags and allowed-tools are declared metadata, not proof of capabilities.

The full release remains an ignored local cache; only matched rows enrich SQLite.
See [release integration](../data/gitskills_integration.md) and [data guide](../data/gitskills.md).

## 3. Candidate scope and RDF scope

`config/corpus_selection.json` currently specifies:

| Setting | Meaning |
| --- | --- |
| `skill_scope: all` | Consider all canonical Skills for extraction on import |
| `server_scope: with_tools` | Retain servers only when linked to recorded tools |
| `require_skill_capability: true` | Exclude Skills without an assertion after extraction |

Every tool associated with a retained server is kept. Duplicated server/tool
identities are merged while their source evidence is retained. The sorted
`reports/corpus/server_tools.csv` provides a readable parent/tool inventory;
RDF triples themselves have no ordering.

SQLite `in_sample` identifies candidate inputs. After extraction, the RDF may
contain fewer Skills. `reports/corpus/excluded_skills.csv` records exclusions;
these are missing supported mappings under the current extractors, not proof
that the Skills lack capabilities. Future builds reconsider these Skills.

## 4. Capability generation: distinct mechanisms

| Mechanism | Inputs | Output and status |
| --- | --- | --- |
| Legacy explicit rules | `config/capability_overrides.json`, matching source passages | Source-backed candidates; historical authorship is not assumed |
| Generated detailed tasks | `config/capability_vocabulary.json`, stored descriptions and bodies | `config/capability_mappings.json`; deterministic candidates |
| Fixed SKOS description rules | `config/skill_capability_rules.json`, paired descriptions | Existing fixed categories; lexical candidates |
| Saved LLM extraction | Versioned prompt, fixed vocabulary, source chunks, validated responses | Fixed category assertions; candidates |
| Server derivation | Capability assertions of exposed tools | Derived server assertions with supporting links |

The draft `ontology/capabilities_v1.ttl` contains 20 manually proposed SKOS
categories. It was prepared following the meeting request for a fixed vocabulary;
it is not a validated statistical clustering or a vocabulary supplied by GitSkills.
`config/capability_clusters_v1.json` only proposes groupings of legacy labels.
Its rules are separate from Skill-description rules.

The new description rules were authored with AI assistance, not learned from
labelled examples. Each fixed-category assertion records the source, exact quote,
description hash, offsets, line and rule-file hash. Negation handling is limited.
These checks establish traceability; semantic accuracy still requires review.

Legacy curation has its own decision history under `data/curation/`.
The new description rules do not automatically acquire that history's approval.
See [capability provenance](../capabilities/capability_provenance.md),
[curation guide](../capabilities/override_curation.md) and [validation protocol](../validation/capability_validation.md).

## 5. Optional LLM branch

```bash
.venv/bin/python pipeline.py extract-capabilities --prepare --limit 5
# Separate live operation, using private local configuration:
.venv/bin/python pipeline.py extract-capabilities --run --api-format openai-chat
.venv/bin/python pipeline.py run
```

Preparation replaces `reports/llm/requests.jsonl` and makes no network call.
A live run sends prepared source text to EURECOM and replaces the latest validated
result set. Timestamped run artifacts preserve requests, raw outputs and failures.
Use private `.env` configuration; never show credentials during a demo.

The first completed pilot used `glm-5.3-flash`, reasoning effort `low`, on
`azure-cosmos-db-py`: two responses, six candidate assertions and three categories.
Unique exact-quote offset corrections are recorded. It is not a full-corpus run
or an accuracy benchmark. See [pilot evidence](../llm/llm_pilot.md).

## 6. Build, reports and validation

```bash
.venv/bin/python pipeline.py run
```

`run` builds from SQLite, regenerates mappings, projects metadata and assertions,
applies the Skill filter, writes RDF/review/inventory reports, then runs SHACL.
It does not refresh imported sources. Use `import` first after changing inputs
or the candidate-selection configuration.

| Artifact | Role |
| --- | --- |
| `data/processed/agent_capability_graph.ttl` | Single graph queried by default |
| `ontology/acg.ttl` | Classes and properties |
| `ontology/shapes.ttl` | Structural constraints |
| `ontology/coverage.ttl` | Capability presence constraints |
| `reports/corpus/summary.json` | Graph counts, hash, candidate/exclusion counts |
| `reports/corpus/server_tools.csv` | Sorted server/tool inventory |
| `reports/corpus/excluded_skills.csv` | Skills excluded from RDF |
| `reports/capabilities/review.csv` | Candidate assertions and evidence |
| `reports/gitskills_import/` | Verified matching decisions and source manifest |
| `reports/validation/unified/` | Structural and coverage SHACL reports |

Metadata import reports describe the candidate corpus before RDF filtering.
`build` alone does not refresh SHACL; `run` does.

## 7. Query execution and evaluation

```bash
.venv/bin/python pipeline.py query cq01_web_search.rq
.venv/bin/python pipeline.py query cq04_resource_capabilities.rq --name pdf
.venv/bin/python pipeline.py competency-questions
```

The catalogue in `queries/competency_questions.md` has 27 atomic questions and
32 parameterized executions. Minimal answers and evidence helpers are separated.
Zero rows can reflect missing facts. Broad fixed categories do not automatically
satisfy fine-grained action/object queries. Query execution success does not
establish retrieval precision or recall.

Semantic review and comparisons against keyword, tag and embedding baselines
remain pending. Evaluation must include excluded candidates to avoid hiding
extraction failures behind perfect coverage of the filtered RDF.

## 8. Current recorded snapshot

| Measure | December 3, 2026 |
| --- | ---: |
| Canonical SQLite corpus | 510 servers, 55 tools, 275 Skills |
| Query RDF | 10 servers, 55 tools, 252 Skills |
| Excluded Skills | 23 |
| RDF triples | 43,149 |
| Capability concepts / assertions | 173 / 693 |
| Human-reviewed assertions | 0 |
| Structural / retained-resource coverage SHACL | PASS / PASS |
| Verified release enrichment before RDF filtering | 151 Skills, 885 field rows, 30 repositories |

Current identifiers remain URNs; the proposed w3id namespace is not registered.
Counts describe this snapshot, not an invariant of future builds.

## 9. Operational sequence

```bash
# After adding source snapshots or changing candidate scope:
.venv/bin/python pipeline.py import
# Build, inventory and validate:
.venv/bin/python pipeline.py run
# Refresh execution evidence after graph changes:
.venv/bin/python pipeline.py competency-questions
```

Optional network collection commands:

```bash
.venv/bin/python pipeline.py collect --source gitskills-release
.venv/bin/python pipeline.py collect --source skill-documents --limit 5
```

`collect` synchronizes downloaded inputs afterward. `normalize` rebuilds registry
records from cache. These operations change data and are unnecessary for a short
demo of the already generated graph.

Detailed LLM stages, side effects and artifacts: [LLM workflow](../llm/llm_workflow.md).
