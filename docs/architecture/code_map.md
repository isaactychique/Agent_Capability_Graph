# Code map: where to start

Read this before exploring every Python module. There is one public entry point:
`pipeline.py`, which delegates to `src/acg/cli.py`.

## Everyday workflow

```text
pipeline.py
    └── cli.py
          ├── import → database.py → canonical SQLite
          ├── run → build.py → capabilities.py → query RDF
          │                    ├── inventory.py
          │                    └── validation.py
          ├── query / competency-questions → query.py
          ├── analyze → analysis.py
          ├── ontology-check → validation.py
          ├── benchmark → benchmark.py
          ├── discover → discovery.py → RDF / optional MCP stdio
          └── evaluate → evaluation.py
```

Start with these files in order: `cli.py`, `build.py`, `database.py`,
`capabilities.py`, then `query.py`. Most daily work does not require the collectors.

## Modules by responsibility

| Responsibility | Modules | When to open them |
| --- | --- | --- |
| Paths and commands | `paths.py`, `cli.py`, root `pipeline.py` | Find files or command behavior |
| One database and identity reconciliation | `database.py`, `selection.py` | Add sources, merge identities, change candidate scope |
| Assemble RDF | `build.py`, `rdf/curated.py`, `rdf/registry.py` | Change graph construction or source projection |
| Skill documents and declarations | `skill_documents.py`, `skill_metadata.py`, `standard_properties.py` | Inspect source bodies, metadata or direct standard properties |
| GitSkills release join | `gitskills_release.py` | Import verified release matches |
| Sun release integration | `releases.py`, `config/release_integration.json` | Verify ZIP/table hashes, join cleaned keywords by content identity, enrich existing server identities and add the bounded 25-server lot with all observed tools |
| Capability candidates and filtering | `capabilities.py` | Explain associations or exclusion from RDF |
| Fixed vocabulary | `vocabulary.py` | Load fixed concepts and propose legacy clusters |
| Explicit-rule history | `override_history.py` | Audit and record legacy/curated rule decisions |
| Live LLM | `llm_extraction.py` | Prepare requests, invoke model, validate/apply responses |
| Lin's separate prompt contract | `capability_prompt.py` | Review the alternative proposal; not the live adapter |
| Query and quality | `query.py`, `validation.py`, `inventory.py`, `analysis.py` | Run questions, SHACL or offline evidence audits |
| Technical performance | `benchmark.py` | Time local stages and inventory file volume |
| Discovery evaluation | `evaluation.py` | Freeze candidates, rank with BM25/tags/KG/optional CPU embeddings, score automatic or optional human references, cache public benchmark inventories/model files |
| Native task pilots | `native_evaluation.py`, `native_mcp.py` | Fetch pinned tasks, build isolated environments, run bounded agents and inspect upstream/deterministic checks |
| MCP discovery interface | `discovery.py` | List concepts, match recorded capabilities, inspect resource evidence, serve MCP stdio and save a client/server demonstration |
| Automatic query intent | `intent.py`, `prompts/discovery_intent_v1.txt` | Select existing RDF capability IDs from a request, preserve the model audit and supply the separate native `graph_auto_intent` condition |
| Source collection/normalization | `ingestion/` | Refresh external data or reproduce Lin's source analysis |

## Configuration is not all handwritten

| File | Role |
| --- | --- |
| `config/corpus_selection.json` | Candidate policy and materialized selection decisions |
| `config/capability_vocabulary.json` | Patterns for detailed task extraction |
| `config/capability_overrides.json` | Explicit mappings backed by the curation register |
| `config/capability_mappings.json` | Generated artifact; do not treat as primary source |
| `config/skill_capability_rules.json` | Draft lexical rules selecting fixed concepts |
| `ontology/capabilities_v1.ttl` | Draft fixed SKOS vocabulary |
| `config/embedding_model.json` | Explicit pretrained model/revision, pooling/tokenization/runtime settings and source/selection rationale |

## Data is not extra application code

- `data/imports/`: cached/normalized source inputs. Some contain many files.
- `data/raw/downloads/`: original evidence and package downloads still referenced.
- `data/acg.sqlite3`: canonical working data.
- `data/processed/agent_capability_graph.ttl`: graph used for queries.
- `reports/`: regenerated results and preserved evidence; do not edit to change behavior.
- `.venv/`: third-party dependencies, not project code.
- `.git/`: Git history, not project code.
- `data/models/` and `data/evaluation/discovery/embedding_cache/`: ignored pretrained weights and reproducible vector caches.

VS Code hides the environment and largest caches in Explorer. Search also skips
source caches and archived model runs by default. These settings do not delete
anything; explicitly include a path or disable exclusions when investigating it.

For retrieval results, open `reports/evaluation/current.json` instead of browsing
timestamped folders. Preliminary runs are recoverable from the verified archive
documented in [maintenance](../maintenance/cleanup.md).

## Four useful commands

```bash
.venv/bin/python pipeline.py query cq01_web_search.rq
.venv/bin/python pipeline.py run
.venv/bin/python pipeline.py analyze
.venv/bin/python pipeline.py benchmark
```

`analyze` reads the last query coverage; refresh `competency-questions` after a
graph change. `benchmark` executes build, inventory, strict SHACL and the full
question examples, refreshing their generated artifacts. It does not import data
or call the model.
