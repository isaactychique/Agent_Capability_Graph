# Operational workflow

Updated December 16, 2026. Design: [architecture](architecture.md).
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
.venv/bin/python pipeline.py collect --source sun-releases
```

Collectors synchronize inputs afterward. See [source catalogue](../data/data_sources.md).
The Sun command verifies the keyword/MCP ZIPs and extracts Parquet/control files
under ignored `data/imports/sun_releases/`. `pipeline.py import` then consumes the
cached release data offline. `config/release_integration.json` limits the new lot
to 25 canonical servers, while retaining every valid declaration from selected
complete inventories. All source rows remain in the archives, not in Git.

## 3. Build from the canonical database

```bash
.venv/bin/python pipeline.py run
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
.venv/bin/python pipeline.py run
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
# Add the optional CPU semantic baseline after its explicit setup:
.venv/bin/python -m pip install -r requirements-embeddings.txt
.venv/bin/python pipeline.py evaluate fetch-embedding-model
.venv/bin/python pipeline.py evaluate run --with-embeddings
.venv/bin/python pipeline.py evaluate run --task-id dev-tool-web --with-embeddings
```

`reports/evaluation/current.json` points to current run folders. Each run stores
its task copy, snapshot/implementation/ranking hashes and blank judgment worksheet.
The corpus includes excluded Skills. The graph currently has richer evidence and
manual intent adapters; full same-information controls remain incomplete. The
optional embeddings use the same raw names/descriptions as BM25, with a pinned
model, recorded token truncation and local vector cache.
Scoring accepts explicit assistant references by default; human adjudication is
optional. Automatic-reference scores are exploratory and labelled accordingly. See the
[evaluation workflow](../evaluation/discovery_workflow.md) for snapshot/scoring
commands and pinned SkillsBench/MCP-Atlas inventories. Native-task pilots now run
through separate explicit commands; public downloads alone are not scores.

An assistant-authored draft for the first 55-tool review is available at
`data/evaluation/discovery/reviews/web-v1/judgments.proposed.csv`. Human grades
and approval fields remain blank. Score the proposed labels without promoting them:

```bash
.venv/bin/python pipeline.py evaluate score --run-dir reports/evaluation/20261216T123224798053Z --judgments data/evaluation/discovery/reviews/web-v1/judgments.proposed.csv --reference-kind assistant-proposal
```

The run's `metrics.assistant-proposal.json` and `.csv` retain reference origin
and both relevance thresholds. See the evaluation workflow for interpretation.

### Adapted native-task evaluation

```bash
.venv/bin/python pipeline.py evaluate native-status
# Explicit preparation/execution; requires Docker and private actor settings:
.venv/bin/python pipeline.py evaluate native-prepare --framework skillsbench
.venv/bin/python pipeline.py evaluate native-reference --framework skillsbench
.venv/bin/python pipeline.py evaluate native-run --framework skillsbench
# The same operations support --framework mcp-atlas.
```

The actor uses public task inputs and actual selected packages/tools. Original
or deterministic published-claim checks replace a manual annotation campaign.
See the [native guide](../evaluation/native_workflow.md) for precise adaptation
limits. `reports/evaluation/native/current.json` and `summary.csv` locate outcomes.

## 7. Discover capabilities through MCP

```bash
.venv/bin/python pipeline.py discover capabilities
.venv/bin/python pipeline.py discover find --capability spreadsheet-processing --kind AgentSkill --top-k 5
# Explicit remote LLM query interpretation, followed by exact graph matching:
.venv/bin/python pipeline.py discover search --text 'Which tools can search the Web?' --kind MCPTool --top-k 5
# Install optional SDK support once in the existing environment:
.venv/bin/python -m pip install -r requirements-mcp.txt
.venv/bin/python pipeline.py discover demo
# A client can launch this long-running stdio server:
.venv/bin/python pipeline.py discover serve
```

JSON inspection commands read the current RDF without the MCP SDK. `serve`
loads one immutable session snapshot; restart it after a rebuild. `demo` writes
an MCP exchange to `reports/discovery/demo.json`. It does not execute selected
Skills/tools. See the [MCP guide](../demos/mcp_discovery.md).

`search` and `demo --text` select existing concepts automatically and preserve
request/response/validation evidence under `reports/discovery/intent/`. Exact
lookup remains available without model calls. To execute the native development
case with automatic intent instead of the manual reference:

```bash
.venv/bin/python pipeline.py evaluate native-run --framework mcp-atlas --condition graph_auto_intent --max-turns 8
.venv/bin/python pipeline.py evaluate native-status
```

The same condition is available for SkillsBench. It uses only the original task
text and eligible graph concepts; expected answers remain in the task checker.

## 8. Files to keep in view

| Need | File |
| --- | --- |
| Current population/hash | `reports/corpus/summary.json` |
| Sorted MCP parent/tool inventory | `reports/corpus/server_tools.csv` |
| Exclusions and annotations | `reports/corpus/excluded_skills.csv`, `reports/capabilities/review.csv` |
| Vocabulary / constraints | `ontology/` |
| Questions | `queries/competency_questions.md` and numbered `.rq` files |
| Evaluation navigation | `reports/evaluation/current.json` |
| First relevance draft | `data/evaluation/discovery/reviews/web-v1/judgments.proposed.csv` |
| MCP exchange | `reports/discovery/demo.json` |
| Native task pilots | `reports/evaluation/native/current.json`, `summary.csv` |

Historical tests/performance results remain dated evidence. No speedup, semantic
accuracy or external benchmark result is implied by these operational checks.
Retention, archives and recovery: [maintenance guide](../maintenance/cleanup.md).
