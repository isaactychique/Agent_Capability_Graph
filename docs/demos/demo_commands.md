# Supervisor demo commands — current workflow

For today's short walkthrough, use [meeting_brief.md](meeting_brief.md).

Run from the project root. These commands use the existing `.venv` and local data.

## 1. Setup and command discovery

```bash
cd /home/dakiotychique17/EURECOM_PROJECT/Agent_Capability_Graph
source .venv/bin/activate
python pipeline.py --help
```

## 2. Database and complete offline workflow

```bash
python pipeline.py database
python pipeline.py run
```

`run` builds the selected RDF, prints its inventory and runs SHACL. It does not
collect new sources or call a remote LLM. Current recorded graph: 10 servers,
55 tools, 252 Skills, 43,149 triples and 693 assertions. Counts may change after
source updates. Structural and retained-resource coverage validation pass. SQLite contains 275
candidate Skills; 23 are excluded from RDF without supported mappings.

Individual stages, if explaining the pipeline step by step:

```bash
python pipeline.py import
python pipeline.py mappings
python pipeline.py build
python pipeline.py inventory
python pipeline.py validate
```

`import` synchronizes local inputs; `mappings` generates mapping proposals but
does not rebuild RDF. `build` also generates mappings. These producer commands
update generated artifacts; they are alternatives to the short `run` sequence.

## 3. All numbered competency queries

```bash
python pipeline.py query cq01_web_search.rq
python pipeline.py query cq02_skill_formats.rq --format PDF
python pipeline.py query cq02_skill_formats.rq --format spreadsheet
python pipeline.py query cq03_skill_dependencies.rq --name phoenix-observability
python pipeline.py query cq04_resource_capabilities.rq --name pdf
python pipeline.py query cq05_tools_by_action.rq --action search
python pipeline.py query cq06_assertion_evidence.rq --name pdf
python pipeline.py query cq07_tool_inputs.rq
python pipeline.py query cq07b_tool_required_parameters.rq
python pipeline.py query cq08_tool_outputs.rq
python pipeline.py query cq09_server_resources.rq
python pipeline.py query cq10_server_prompts.rq
python pipeline.py query cq11_licenses.rq
python pipeline.py query cq12_permissions.rq
python pipeline.py query cq12b_skill_allowed_tools.rq
python pipeline.py query cq13_security_signals.rq
python pipeline.py query cq14_server_transports.rq
python pipeline.py query cq15_versions.rq
python pipeline.py query cq16_skill_bundles.rq --bundle scripts
python pipeline.py query cq16_skill_bundles.rq --bundle references
python pipeline.py query cq16_skill_bundles.rq --bundle assets
python pipeline.py query cq17_repositories.rq
python pipeline.py query cq18_compatibility.rq
python pipeline.py query cq19_unclassified.rq
python pipeline.py query cq20_review_status.rq
python pipeline.py query cq21_skill_tags.rq --field tags
python pipeline.py query cq21_skill_tags.rq --field category
python pipeline.py query cq22_skill_authors.rq
python pipeline.py query cq23_skill_invocation.rq --field user-invocable
python pipeline.py query cq23_skill_invocation.rq --field disable-model-invocation
python pipeline.py query cq24_skill_argument_hints.rq
python pipeline.py query cq25_shared_skill_names.rq
```

Catalogue: [competency_questions.md](../../queries/competency_questions.md).
Execute all 32 examples for the 27 atomic questions and export counts:

```bash
python pipeline.py competency-questions
cat reports/queries/competency_coverage.csv
```

Empty results indicate no matching recorded facts. Executability is not semantic
correctness or complete source coverage. Format discovery returns candidates.

## 4. Action groups and full-document evidence

```bash
python pipeline.py query tool_action_groups.rq
python pipeline.py query tools_by_action.rq --action list
python pipeline.py query tools_by_action.rq --action convert
python pipeline.py query skill_body_evidence.rq
python pipeline.py query skills_body_by_format.rq --format PDF
python pipeline.py query skills_body_by_format.rq --format XLSX
python pipeline.py query skill_body_requirements.rq --name xlsx
python pipeline.py query skill_requirements.rq --name phoenix-observability
```

Body statements retain context; they are not automatically mandatory dependencies.
`convert_time` concerns timezones, not file conversion. Sharing an action does
not imply sharing the same object or task.

## 5. SHACL and annotation coverage

```bash
python pipeline.py validate
cat reports/validation/unified/report.txt
cat reports/validation/unified/coverage.txt
```

Strict validation of the current retained graph:

```bash
python pipeline.py validate --strict
```

Exit code 0 is expected for the current graph. CQ19 returns zero rows because
unclassified Skills are filtered out; show `reports/corpus/excluded_skills.csv`
to demonstrate the 23 extractor abstentions.
Structural conformance does not establish human approval or runtime availability.

## 6. Capability-rule provenance

```bash
python pipeline.py overrides audit
python pipeline.py overrides propose --section skills --key pdf
```

The second command creates or retains an editable proposal; it records no
approval. Show `config/capability_overrides.json`, generated
`config/capability_mappings.json`, `data/curation/override_history.jsonl`, and
`reports/curation/`. Historical rules are unreviewed legacy snapshots; the original
creation prompt is unavailable. See [curation guide](../capabilities/override_curation.md) for
recording real decisions and reconstructing the configuration.

## 7. SKOS vocabulary and offline LLM preparation

```bash
python pipeline.py vocabulary
cat reports/vocabulary/summary.json
python pipeline.py extract-capabilities --prepare --limit 5
```

Show `ontology/capabilities_v1.ttl`, `prompts/capability_extraction_v1.txt`, and
`reports/llm/requests.jsonl`. Preparation replaces the latest request set; it
makes no network call. The 20-concept SKOS vocabulary is a draft; detailed task
annotations are still distinct from these proposed groups.

Live extraction is a separate step, requiring confirmed endpoint/model details
and configuration of `ACG_LLM_ENDPOINT`, `ACG_LLM_MODEL` and optionally
`ACG_LLM_API_KEY` in the environment. Once configured:

```bash
python pipeline.py extract-capabilities --run --api-format openai-chat
python pipeline.py run
```

The one-Skill EURECOM pilot has succeeded; full-corpus live extraction has not
been conducted. These commands start a new live run and replace the latest
results; they are not needed to demonstrate saved pilot evidence.

## 8. Report PDF

```bash
latexmk -pdf -cd -outdir=/tmp/acg-sixth-report docs/sixth_progress_report.tex
```

## Files to show

- `data/acg.sqlite3`: canonical database.
- `data/processed/agent_capability_graph.ttl`: graph queried by default.
- `ontology/acg.ttl`: ontology.
- `ontology/shapes.ttl` and `ontology/coverage.ttl`: validation constraints.
- `queries/competency_questions.md`: grouped atomic questions.
- `docs/architecture/workflow.md`: full architecture and workflow.
- `docs/architecture/uri_design.md`: proposed HTTPS identifiers; w3id prefix not yet reserved.

For a short demo, run sections 1–2, CQ01–CQ06, the body requirements helper,
then sections 5–7. Use the complete catalogue when discussing ontology coverage.

## EURECOM availability diagnostic

```bash
python pipeline.py extract-capabilities --check
```

This only lists accessible models and writes `reports/llm/connection_check.json`.
Exit 1 means the configured model is not available in that listing. The configured model is now accessible; the one-Skill extraction pilot succeeded.
Earlier empty listings and HTTP 503 are historical diagnostics.
The private `.env` is loaded automatically for this check and live extraction.

## First live extraction result (already integrated)

```bash
python pipeline.py query llm_capability_evidence.rq --name azure-cosmos-db-py
cat reports/llm/pilot_summary.json
```

This queries saved candidate assertions; it does not call the model again.
See [pilot report](../llm/llm_pilot.md).

## Current corpus, metadata and semantic validation

```bash
python pipeline.py query skill_repository_licenses.rq
python pipeline.py query cq21_skill_tags.rq --field tags
python pipeline.py query cq23_skill_invocation.rq --field user-invocable
head -n 12 reports/corpus/server_tools.csv
head -n 12 reports/corpus/excluded_skills.csv
```

Show `config/skill_capability_rules.json` and one matching assertion in
`reports/capabilities/review.csv`: a source quote and a rule hash establish
traceability, not semantic approval. The review worksheets and protocol are in
[capability validation](../validation/capability_validation.md). All review decisions are pending.

### Recommended five-minute sequence

1. `python pipeline.py database`: distinguish all candidates from RDF resources.
2. `python pipeline.py inventory`: show 252/252 retained Skills annotated.
3. Run CQ01, CQ04 for `pdf`, and CQ06 for evidence.
4. Run `skill_repository_licenses.rq`: distinguish license scopes.
5. Run `python pipeline.py validate --strict` and show exclusions alongside PASS.
6. Show saved pilot results and the pending semantic-review worksheets.

Use the existing graph for this sequence. The earlier query execution statistics
must be refreshed with `competency-questions` after any rebuild. Empty results are
valid and must not be presented as evidence that no source resource could answer.
