# SPARQL queries

Definitions: [canonical competency questions](competency_questions.md).
Default data: `data/processed/agent_capability_graph.ttl` (10 servers, 55 tools,
269 Skills in the December 10 snapshot). Canonical inputs remain in SQLite.

## Run

```bash
.venv/bin/python pipeline.py query cq01_web_search.rq
.venv/bin/python pipeline.py query cq02_skill_formats.rq --format PDF
.venv/bin/python pipeline.py query cq02_skill_formats.rq --format spreadsheet
.venv/bin/python pipeline.py query cq04_resource_capabilities.rq --name pdf
.venv/bin/python pipeline.py query cq06_assertion_evidence.rq --name pdf
.venv/bin/python pipeline.py competency-questions
```

The numbered files implement 27 atomic questions with 32 example executions.
Their parameterized cases and counts are recorded in
`reports/queries/competency_coverage.csv`. `src/acg/query.py` is the implementation;
its shared renderer encodes parameter values as RDF literals for both individual
queries and the catalogue. `query_rdf.py` is a compatibility launcher.

| Parameter | Used for |
| --- | --- |
| `--name` | Exact resource display name |
| `--format` | Literal format mention in descriptions |
| `--action` | Recorded task action |
| `--field` | Declared metadata field |
| `--bundle` | `scripts`, `references` or `assets` |
| `--graph` | Explicit alternate Turtle file; defaults to the unified graph |

## Answers and evidence

Numbered queries keep the answer contract minimal. Named helper queries expose
additional evidence, source context or exploratory grouping; they are not
unnecessary duplicates merely because they address a related topic.

| Helper | Purpose |
| --- | --- |
| `entity_capabilities.rq` | Capabilities, method and review status for an entity |
| `llm_capability_evidence.rq` | Saved model-specific assertions and quoted spans |
| `skill_standard_properties_evidence.rq` | Provenance for direct standard Skill properties |
| `skill_repository_licenses.rq` | Keep Skill and repository license declarations separate |
| `skill_body_evidence.rq`, `skill_body_requirements.rq` | Source-located document candidates |
| `metadata_evidence.rq` | Scoped metadata observation evidence |
| `tool_action_groups.rq`, `tools_by_action.rq` | Exploratory action grouping |

Format mentions and regex-based exploratory helpers return candidates, not
verified support. Allowed-tool strings are declarations, not actual permission
checks. Missing metadata is unknown. An empty answer does not prove that the
underlying ecosystem lacks the functionality. CQ19 is empty after filtering;
inspect the exclusion report and canonical database instead.

The [semantic review](../docs/validation/query_semantics_review.md) explains the
minimal/evidence distinction. Lin's original IDs/attribution remain in
`docs/lin/lin_queries.json`; historical results under `reports/history/nov26/`
are not current catalogue execution coverage.
# Sun release additions — December 16

`skill_keywords.rq` lists lexically cleaned source keywords projected as
`schema:keywords`; `keyword_evidence.rq` returns their release/rule/content-hash
provenance. Raw declarations remain in CQ21. Eight keywords currently match one
Skill by verified content identity. The MCP release also makes CQ08 nonempty
(185 output-schema bindings). Additional tool descriptions/schemas do not imply
that the new tools have capability assertions; inspect CQ19 for the 471 pending
MCP resources. These helper queries do not add new competency-question numbers.
