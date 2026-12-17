# Agent Capability Graph

EURECOM research prototype for discovering MCP tools and Agent Skills through
recorded capabilities, with RDF, SPARQL, source provenance and SHACL checks.

## Start with these three documents

1. [Architecture and data model](docs/architecture/architecture.md): what is stored and why.
2. [Workflow](docs/architecture/workflow.md): stages, commands and side effects.
3. [Code map](docs/architecture/code_map.md): which Python file to open for a task.

For presentation: [meeting brief](docs/demos/meeting_brief.md),
[demo commands](docs/demos/demo_commands.md), and
[latest weekly report](docs/seventh_progress_report.pdf)
([LaTeX](docs/seventh_progress_report.tex)). Full [documentation index](docs/README.md).

## GitSkills metadata releases

[Metadata v1](https://github.com/isaactychique/Agent_Capability_Graph/releases/tag/gitskills-metadata-v1) supplies the file hashes shared by [Keywords v1](https://github.com/isaactychique/Agent_Capability_Graph/releases/tag/gitskills-keywords-v1) and [Keywords v2](https://github.com/isaactychique/Agent_Capability_Graph/releases/tag/gitskills-keywords-v2).
The [v2 data guide](docs/data/gitskills_v2/README.md) covers normalized keywords, classifications, activation conditions and capability evidence.
See the [release statistics](reports/gitskills-v2/README.md) for field frequencies and validation. The graph snapshot below retains its existing inputs.

## Current snapshot — December 16, 2026

| Resource | Canonical SQLite | Query RDF |
| --- | ---: | ---: |
| MCP servers | 535 | 35 |
| MCP tools | 501 | 501 |
| Agent Skills | 275 | 269 |

The graph has **51,665 triples**, **173 capability concepts** and **719 candidate
assertions**. No assertion is human-reviewed. Six Skills lack a supported mapping
and stay in SQLite. Servers enter RDF only when recorded tools are available.
The 20-concept fixed SKOS vocabulary remains a draft; detailed legacy tasks also
remain in the graph. Exact counts/hash: [corpus summary](reports/corpus/summary.json).

Sun's [versioned releases](https://github.com/isaactychique/Agent_Capability_Graph/releases)
now feed the pipeline: 25 additional servers and all 446 eligible observed tool
declarations were imported with parent associations and source records. Those
new tools have descriptions/schemas but **no capability annotations yet**.
Structural SHACL passes; coverage reports 471 unclassified resources (446 tools
and 25 servers). Eight cleaned keywords match one of the existing Skills through
verified content identity. [Integration evidence](reports/releases/integration.json).

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python pipeline.py --help
```

Source import additionally needs
`pip install -r src/acg/ingestion/requirements.txt`.
The local database, full-release cache and source downloads are not all supplied
by Git. A checkout with the generated RDF can run queries directly. See the
[source catalogue](docs/data/data_sources.md) before attempting a fresh import.
Keep credentials in private `.env`; collection and live LLM calls are explicit.

## Daily commands

Run from the repository root:

```bash
# Current RDF, without source downloads or model calls:
.venv/bin/python pipeline.py inventory
.venv/bin/python pipeline.py query cq01_web_search.rq
.venv/bin/python pipeline.py query cq06_assertion_evidence.rq --name pdf

# Rebuild from the existing database and run SHACL:
.venv/bin/python pipeline.py run
.venv/bin/python pipeline.py competency-questions
.venv/bin/python pipeline.py ontology-check
```

After changing source snapshots or selection policy: run `pipeline.py import`
first. Follow the [workflow](docs/architecture/workflow.md) for controlled refreshes.
`--strict` remains an optional coverage gate and currently fails for the new,
unclassified MCP tools/servers; this is separate from structural validity.

## Where to work

| Need | Entry point |
| --- | --- |
| Add/merge sources | `data/imports/`, `src/acg/database.py`, `selection.py` |
| Change capability extraction | `config/`, `ontology/capabilities_v1.ttl`, `src/acg/capabilities.py` |
| Prepare/run LLM extraction | [LLM workflow](docs/llm/llm_workflow.md), `src/acg/llm_extraction.py` |
| Change ontology or constraints | [Ontology guide](ontology/README.md), `ontology/` |
| Add a question | [Canonical catalogue](queries/competency_questions.md), `queries/` |
| Run retrieval evaluation | [Evaluation workflow](docs/evaluation/discovery_workflow.md), `src/acg/evaluation.py` |
| Find results | [Report index](reports/README.md); current evaluation paths in `reports/evaluation/current.json` |
| Understand cleanup | [Maintenance guide](docs/maintenance/cleanup.md) |

`data/acg.sqlite3` is the canonical working database.
`data/processed/agent_capability_graph.ttl` is the single query graph.
Source evidence and curation/LLM history support reproducibility; they are not
extra runtime implementations. Collectors stay under `src/acg/ingestion/`.

## Evaluation and visualization

```bash
# Existing frozen 275-Skill / 55-tool snapshot; no network call:
.venv/bin/python pipeline.py evaluate run --task-id dev-tool-web
# Expanded Sun snapshot: 275 Skills / 501 tools, separate from old references:
.venv/bin/python pipeline.py evaluate run --snapshot data/evaluation/discovery/snapshot-v3-sun --with-embeddings
# Offline viewer:
.venv/bin/python pipeline.py visualize
.venv/bin/python -m http.server 8000 --bind 127.0.0.1 --directory reports/visualization
```

Open **http://127.0.0.1:8000/graph.html**; stop the server with Ctrl+C.
Twelve development tasks have BM25, declared-tag and manually adapted graph
rankings. The Web task now has exploratory scores against unreviewed assistant
references, with direct-only and partial-or-direct relevance scenarios. Human
adjudication is optional. CPU embeddings are available with `--with-embeddings`;
one adapted task pilot has now run for SkillsBench and MCP-Atlas. These use
automatic task checks, not official full-framework/leaderboard execution.

```bash
# Optional semantic baseline, installed into the same environment:
.venv/bin/python -m pip install -r requirements-embeddings.txt
.venv/bin/python pipeline.py evaluate fetch-embedding-model
.venv/bin/python pipeline.py evaluate run --with-embeddings
.venv/bin/python pipeline.py evaluate run --task-id dev-tool-web --with-embeddings
```

The model is pinned in [embedding_model.json](config/embedding_model.json).
Downloads and vector caches are ignored by Git; run manifests preserve hashes,
runtime versions and truncation counts. See the [evaluation workflow](docs/evaluation/discovery_workflow.md).

### MCP capability discovery

```bash
# Inspect recorded matches as JSON:
.venv/bin/python pipeline.py discover capabilities
.venv/bin/python pipeline.py discover find --capability spreadsheet-processing --kind AgentSkill --top-k 5
# Actual local MCP client/server exchange; SDK installed in the same environment:
.venv/bin/python -m pip install -r requirements-mcp.txt
.venv/bin/python pipeline.py discover demo
```

The server exposes `list_capabilities`, `find_by_capability`, `get_resource` and
`search_resources`
over stdio. Responses carry evidence, candidate status and the RDF fingerprint;
selected resources are not executed. See the [MCP guide](docs/demos/mcp_discovery.md).

Natural-language discovery now selects capability IDs automatically from the
loaded graph, using the configured EURECOM model and preserving its complete audit:

```bash
.venv/bin/python pipeline.py discover search --text 'Which tools can search the Web?' --kind MCPTool --top-k 5
```

This command explicitly contacts the model. The saved
[MCP exchange](reports/discovery/automatic_web_demo.json) returns `brave_web_search`
and an overbroad `fetch` match, illustrating an automatic-intent false positive.
Intent selection does not generate new concepts or approve candidate assertions.
The first 55-tool relevance draft is in
[`judgments.proposed.csv`](data/evaluation/discovery/reviews/web-v1/judgments.proposed.csv).
Its suggestions are assistant-authored; human grades remain blank.

Score those references without a manual review campaign:

```bash
.venv/bin/python pipeline.py evaluate score --run-dir reports/evaluation/20261216T123224798053Z --judgments data/evaluation/discovery/reviews/web-v1/judgments.proposed.csv --reference-kind assistant-proposal
```

Open the run's `metrics.assistant-proposal.csv` for the first exploratory
comparison. These are scores against unreviewed references, not verified accuracy.
Current [four-method Web comparison](reports/evaluation/20261216T123224798053Z/metrics.assistant-proposal.csv).

### Native-task pilots

```bash
# Display recorded outcomes and refresh the consolidated table:
.venv/bin/python pipeline.py evaluate native-status
```

[Native comparison table](reports/evaluation/native/summary.csv) and
[execution guide](docs/evaluation/native_workflow.md). Both fixture references
pass. SkillsBench's bundled Skill passes 18 checks; local selections do not fully
pass under the eight-turn budget. On the MCP-Atlas example, KG with manual intent,
the reference tools and the full local catalog succeed. Each is one task/trial,
not evidence of general retrieval superiority. Human annotation is not required.
The separate `graph_auto_intent` condition now selects concepts from the original
request, without the manual intent or expected answers. Its MCP-Atlas pilot also
passes both checks; see the execution guide for token accounting and scope.
On SkillsBench it selects local `docx`, but the actor reaches its budget without
producing the final file; the trace identifies a missing helper dependency in
the offline runtime. Retrieval and execution outcomes remain separate.

## Interpretation boundaries

- SHACL checks structure and retained-resource coverage; it does not approve meaning.
- `ontology-check` audits local vocabulary contracts, not full OWL consistency.
- An empty SPARQL answer can reflect missing data or mapping; absence is unknown.
- Skill license, repository license and dataset license remain distinct declarations.
- Tags and allowed-tool declarations do not establish capability or authorization.
- Evidence validation checks traceability; independent semantic validation has not been performed.
- Current identifiers are URNs; the proposed w3id namespace is not deployed.

Details: [capability provenance](docs/capabilities/capability_provenance.md),
[semantic review](docs/validation/capability_validation.md),
[exclusion experiment](docs/llm/excluded_experiment.md),
[URI design](docs/architecture/uri_design.md).
