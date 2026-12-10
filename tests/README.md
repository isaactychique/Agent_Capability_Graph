# Tests by responsibility

The suite is organized by behavior, not by meeting date.

| File | Coverage |
| --- | --- |
| `test_database.py` | Canonical identities, deduplication, SQLite integrity and candidate scope |
| `test_unified_graph.py` | Candidate/retained partition, source evidence, selection policies and SHACL rejection |
| `test_capabilities.py` | Evidence-backed candidates, filtered coverage and derived server assertions |
| `test_competency_queries.py` | Positive/negative query fixtures, direct standard properties and license scope |
| `test_capability_prompt.py` | Lin's alternative prompt/vocabulary contract; no live LLM |
| `test_registry_pipeline.py` | Parsing, registry evidence and tool reconciliation |
| `test_gitskills.py` | Parsing, hashes, field grouping, source analysis and aggregate reconciliation |
| `test_gitskills_export.py` | Exporter behavior |
| `test_gitskills_results.py` | Existing source analysis consistency |
| `check_query_contracts.py` | Separate targeted query/ontology checks with JSON report output |

`test_nov26.py` was split by responsibility; its checks were retained and adapted.
The shared synthetic query fixture is now `fixtures/queries/query_fixture.ttl`.

## Run

From the repository root, using the project environment:

```bash
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python tests/check_query_contracts.py
```

Install core dependencies and `src/acg/ingestion/requirements.txt` for the whole
suite. Several integration tests intentionally require the local canonical
SQLite, generated RDF, source cache and Lin's aggregate reports. They do not
collect missing sources. This is not a fully fixture-only portable suite.

For synthetic query and direct-property checks only:

```bash
.venv/bin/python -m unittest discover -s tests -p 'test_competency_queries.py' -v
```

Selection tests write temporary configurations instead of the real selection
file. Graph rejection tests mutate in-memory copies. There are no live LLM calls.
The standalone contract checker refreshes its JSON reports in `reports/queries/`.

## Corpus growth

Tests compare the retained RDF with database candidates minus documented
exclusions and check parent/tool relationships, instead of freezing an old
110-Skill count. A separate temporary test keeps the legacy frozen-selection
contract covered. Fixed expectations in synthetic fixtures remain deliberate.
