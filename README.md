# Agent Capability Graph

EURECOM research project for representing MCP servers, tools and Agent Skills
in RDF, discovering their recorded capabilities with SPARQL, and preserving
source evidence and annotation provenance.

## Start here

- [Project documentation index](docs/README.md)
- [Complete workflow and architecture](docs/architecture/workflow.md)
- [Supervisor demo commands](docs/demos/demo_commands.md)
- [Competency questions](queries/competency_questions.md)
- [Semantic validation protocol](docs/validation/capability_validation.md)
- [Latest progress report: PDF](docs/sixth_progress_report.pdf) · [LaTeX](docs/sixth_progress_report.tex)

## Current snapshot — December 3, 2026

| Resource | Canonical SQLite database | Query RDF |
| --- | ---: | ---: |
| MCP servers | 510 | 10 |
| MCP tools | 55 | 55 |
| Agent Skills | 275 | 252 |

The query graph contains **43,149 triples**, **173 capability concepts** and
**693 capability assertions**. All canonical Skills are extraction candidates;
23 without supported mappings are excluded from RDF and remain in SQLite.
Only servers with recorded tools enter the graph; every associated tool is kept.

Structural and retained-resource coverage SHACL pass. The 27 atomic competency
questions have 32 example executions, all without execution errors in the latest
report. This does not establish semantic accuracy or complete data coverage.
All capability assertions remain candidates; none is human-reviewed.

## Setup

Use Python 3.11 or later and create your own local environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
# Required for source import, including Parquet release enrichment:
pip install -r src/acg/ingestion/requirements.txt
python pipeline.py --help
```

Source snapshots and the local full-release cache are not all distributed through
Git. A checkout containing the generated RDF can run queries directly. Rebuilding
from SQLite requires the local database; reimporting requires the input snapshots
and any configured release cache. See [source guide](docs/data/data_sources.md) and
[release integration](docs/data/gitskills_integration.md).

## Daily commands

```bash
# Show database totals and candidate scope:
python pipeline.py database
# Rebuild from the canonical database, inventory and validate:
python pipeline.py run
# Ask individual questions:
python pipeline.py query cq01_web_search.rq
python pipeline.py query cq04_resource_capabilities.rq --name pdf
python pipeline.py query cq06_assertion_evidence.rq --name pdf
# Execute the full question examples:
python pipeline.py competency-questions
```

After adding local source snapshots or changing candidate scope:

```bash
python pipeline.py import
python pipeline.py run
```

`run` does not collect sources or call an LLM. Network collection and live LLM
extraction are explicit operations documented in the [workflow](docs/architecture/workflow.md).
Keep API credentials in private local configuration, outside Git.

## How capabilities are produced

1. Detailed tasks come from preserved explicit rules and deterministic patterns
   applied to paired descriptions and cached Skill bodies.
2. Versioned [description rules](config/skill_capability_rules.json) propose
   categories from the [draft fixed SKOS vocabulary](ontology/capabilities_v1.ttl).
3. Saved validated LLM responses can add fixed-category candidates. The completed
   EURECOM pilot covered one Skill, two chunks and six assertions; it was not a
   full-corpus run or a semantic benchmark.
4. Server annotations are derived from supporting assertions on exposed tools.
5. Skills without an assertion are filtered from the query graph and reported.

Quotes, sources and hashes provide traceability, not semantic approval. The
20 SKOS categories and description patterns were prepared with AI assistance
and still require human review. See [validation protocol](docs/validation/capability_validation.md)
and [provenance](docs/capabilities/capability_provenance.md).

## Repository map

| Directory | Role |
| --- | --- |
| `src/acg/` | Pipeline implementation, ingestion, RDF and query modules |
| `config/` | Selection, vocabulary patterns, explicit and generated mappings |
| `ontology/` | RDF vocabulary, draft SKOS concepts and SHACL shapes |
| `queries/` | Canonical questions and executable SPARQL |
| `prompts/` | Versioned LLM prompt |
| `data/imports/` | Source snapshots and ignored full GitSkills release cache |
| `data/raw/downloads/` | Referenced initial evidence and package cache |
| `data/acg.sqlite3` | Single canonical working database |
| `data/processed/` | Single generated query RDF |
| `data/curation/` | Explicit-rule decision history and supporting snapshots |
| `data/evaluation/` | Human review worksheets; pending judgments |
| `reports/` | Generated results and evidence; see its index |
| `docs/` | Current guides, latest report, reference PDFs and historical notes |
| `tests/` | Existing automated checks and fixtures |

## Results and limitations

- [Report index](reports/README.md)
- [Current server/tool inventory](reports/corpus/server_tools.csv)
- [Excluded Skills](reports/corpus/excluded_skills.csv)
- [Current query execution coverage](reports/queries/competency_coverage.csv)
- [LLM pilot](docs/llm/llm_pilot.md)
- [Lin's contribution](docs/lin/metadata_mapping.md)
- [Source metadata provenance](docs/data/metadata_provenance.md)

Lin's release enrichment verified 151 candidate Skills, 885 field rows and
30 repositories before RDF filtering. Skill licenses remain separate from
repository licenses. Full-corpus GitSkills statistics are not counts of imported
resources. Metadata, invocation flags and tags are declarations, not runtime tests.

Coverage PASS concerns the retained RDF and does not hide the 23 extractor
abstentions in the database. Some competency queries return no results because
facts are missing. Fine action/object queries are not automatically answered by
broad categories. Semantic review and keyword/tag/embedding baseline evaluation
remain pending. Current identifiers are URNs; the proposed w3id prefix is not
registered.
