# Operational workflow

Updated December 10, 2026. Design: [architecture](architecture.md).
Implementation navigation: [code map](code_map.md).

## 1. Normal offline work

```bash
.venv/bin/python pipeline.py inventory
.venv/bin/python pipeline.py query cq01_web_search.rq
.venv/bin/python pipeline.py query cq06_assertion_evidence.rq --name pdf
```

These commands read the current query graph. They do not import new sources,
change the candidate scope or call a model. Use [demos](../demos/demo_commands.md)
for the complete question examples and viewer command.

## 2. Update sources when required

```bash
# Import already available snapshots and cached release matches:
.venv/bin/python pipeline.py import
# Only after inspecting a changed selection/source fingerprint:
.venv/bin/python pipeline.py import --refresh-selection
```

Import consolidates `data/imports/` into `data/acg.sqlite3`, stores source-backed
observations/full bodies and verifies eligible release joins. It is an atomic
replacement, not an append-only historical database. Retain the source snapshots.
An absent release cache or source package limits what a fresh import can reproduce.

Explicit network collection is separate:

```bash
.venv/bin/python pipeline.py collect --source registry
.venv/bin/python pipeline.py collect --source skill-documents --limit 5
.venv/bin/python pipeline.py collect --source gitskills-release
```

Collectors synchronize inputs afterward. See [source catalogue](../data/data_sources.md).

## 3. Build from the canonical database

```bash
.venv/bin/python pipeline.py run --strict
```

`run` performs build, inventory and SHACL. Build:

1. Reads candidate records and frozen selection metadata from SQLite.
2. Projects source descriptions, tool parentage and declared metadata.
3. Materializes direct standard Skill properties with statement provenance;
   custom nested declarations retain their observation scope.
4. Regenerates task mappings and adds explicit, lexical and saved LLM candidates.
5. Derives server capabilities from exposed tools with supporting assertion links.
6. Excludes Skills without a supported assertion; sources stay in SQLite.
7. Atomically writes the single RDF and current corpus/review reports.

This is offline: no source collection or live LLM invocation occurs. `build`
alone refreshes RDF but not SHACL; `run` includes both.

## 4. Optional LLM branch

```bash
.venv/bin/python pipeline.py extract-capabilities --prepare --excluded
# Explicit remote operation, configured through private .env:
.venv/bin/python pipeline.py extract-capabilities --run --api-format openai-chat
.venv/bin/python pipeline.py run --strict
```

Preparation replaces the latest request set and archives its source/prompt hashes.
Execution validates allowed concepts, JSON, exact quotes/offsets and source identity.
Successes are checkpointed and merged per job; compatible completed jobs are
skipped on resume. Raw/rejected responses remain in run history. Do not prepare
again merely to retry a failed request. No result receives automatic human approval.

The original 23-exclusion experiment yielded 17 existing-category proposals,
four suggestion-only results and two abstentions. Six Skills remain excluded.
See the [LLM workflow](../llm/llm_workflow.md) and
[experiment](../llm/excluded_experiment.md).

## 5. Check ontology, constraints and questions

```bash
.venv/bin/python pipeline.py ontology-check
.venv/bin/python pipeline.py validate --strict
.venv/bin/python pipeline.py competency-questions
.venv/bin/python pipeline.py analyze
```

| Check | Output | Meaning |
| --- | --- | --- |
| Ontology contract | `reports/validation/ontology/summary.json` | Local terms, types, domains/ranges, fixed SKOS and property statement materialization |
| Structure / coverage SHACL | `reports/validation/unified/` | Application constraints and capability presence on retained resources |
| Competency catalogue | `reports/queries/competency_coverage.csv` | 32 executions for 27 atomic questions; execution is not answer correctness |
| Gap/LLM audit | `reports/analysis/` | Reasons for empty answers and saved extraction coverage |

Run coverage before `analyze` after graph changes. Empty answers can mean missing
facts, a mapping gap or filtering. Structural PASS is not semantic approval;
filtered coverage is not extraction recall over all 275 candidate Skills.

## 6. Evaluate discovery

```bash
# Existing frozen snapshot-v2, all twelve development tasks:
.venv/bin/python pipeline.py evaluate run
# Small first human review: 55 tools, one Web-search task:
.venv/bin/python pipeline.py evaluate run --task-id dev-tool-web
```

`reports/evaluation/current.json` points to current run folders. Each run stores
its task copy, snapshot/implementation/ranking hashes and blank judgment worksheet.
The corpus includes excluded Skills. The graph currently has richer evidence and
manual intent adapters; same-information controls and embeddings are not complete.
Scoring requires human-adjudicated relevance. See the
[evaluation workflow](../evaluation/discovery_workflow.md) for snapshot/scoring
commands and pinned SkillsBench/MCP-Atlas inventories. Native external tasks have
not run; public metadata downloads are a separate operation.

## 7. Files to keep in view

| Need | File |
| --- | --- |
| Current population/hash | `reports/corpus/summary.json` |
| Sorted MCP parent/tool inventory | `reports/corpus/server_tools.csv` |
| Exclusions and annotations | `reports/corpus/excluded_skills.csv`, `reports/capabilities/review.csv` |
| Vocabulary / constraints | `ontology/` |
| Questions | `queries/competency_questions.md` and numbered `.rq` files |
| Evaluation navigation | `reports/evaluation/current.json` |

Historical tests/performance results remain dated evidence. No speedup, semantic
accuracy or external benchmark result is implied by these operational checks.
Retention, archives and recovery: [maintenance guide](../maintenance/cleanup.md).
