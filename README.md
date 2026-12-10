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

## Current snapshot — December 10, 2026

| Resource | Canonical SQLite | Query RDF |
| --- | ---: | ---: |
| MCP servers | 510 | 10 |
| MCP tools | 55 | 55 |
| Agent Skills | 275 | 269 |

The graph has **43,326 triples**, **173 capability concepts** and **719 candidate
assertions**. No assertion is human-reviewed. Six Skills lack a supported mapping
and stay in SQLite. Servers enter RDF only when recorded tools are available.
The 20-concept fixed SKOS vocabulary remains a draft; detailed legacy tasks also
remain in the graph. Exact counts/hash: [corpus summary](reports/corpus/summary.json).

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
.venv/bin/python pipeline.py run --strict
.venv/bin/python pipeline.py competency-questions
.venv/bin/python pipeline.py ontology-check
```

After changing source snapshots or selection policy: run `pipeline.py import`
first. Follow the [workflow](docs/architecture/workflow.md) for controlled refreshes.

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
# Offline viewer:
.venv/bin/python pipeline.py visualize
.venv/bin/python -m http.server 8000 --bind 127.0.0.1 --directory reports/visualization
```

Open **http://127.0.0.1:8000/graph.html**; stop the server with Ctrl+C.
Twelve development tasks have BM25, declared-tag and manually adapted graph
rankings. Gold relevance judgments, embedding retrieval and native
SkillsBench/MCP-Atlas execution remain pending. Public inventories are cached at
pinned commits; they are not execution scores.

## Interpretation boundaries

- SHACL checks structure and retained-resource coverage; it does not approve meaning.
- `ontology-check` audits local vocabulary contracts, not full OWL consistency.
- An empty SPARQL answer can reflect missing data or mapping; absence is unknown.
- Skill license, repository license and dataset license remain distinct declarations.
- Tags and allowed-tool declarations do not establish capability or authorization.
- Evidence validation checks traceability; semantic review is still required.
- Current identifiers are URNs; the proposed w3id namespace is not deployed.

Details: [capability provenance](docs/capabilities/capability_provenance.md),
[semantic review](docs/validation/capability_validation.md),
[exclusion experiment](docs/llm/excluded_experiment.md),
[URI design](docs/architecture/uri_design.md).
