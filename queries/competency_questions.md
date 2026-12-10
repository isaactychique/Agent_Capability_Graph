# Competency questions

This is the canonical catalogue for joint review with Lin. Questions are grouped
by their target resource and linked to executable SPARQL formulations in this folder.
The 20 original topic identifiers are retained for traceability. Splitting two
compound questions adds **CQ07b and CQ12b**. After integrating five new parameterized questions from Lin,
the catalogue contains **27 atomic questions in total**.
This follows the meeting target of approximately 20, rather than preserving
compound questions merely to keep an exact count.

Each question asks for one relation or one aggregate. Canonical discovery queries return the requested relation and identity labels.
Explanation helpers return sources, review metadata and explicit missing fields.
CQ06 explicitly asks for provenance, so evidence is part of that answer.
Format F, action A, resource R, Skill S and bundle kind B are parameters, not
conjunctions of separate requests. PDF and spreadsheets are separate executions.

Queries use `data/processed/agent_capability_graph.ttl`, the selected graph built
from the canonical SQLite database, rather than every entity in the database.
All questions have a SPARQL formulation using existing ontology predicates.
Execution success establishes expressibility, not semantic correctness or complete
source coverage. Zero rows mean no matching facts were recorded in this graph.

## MCP tools

| ID | Atomic competency question | SPARQL | Parameters / example | Interpretation and limitations |
| --- | --- | --- | --- | --- |
| CQ01 | Which tools can search the Web according to their recorded capabilities? | [cq01_web_search.rq](cq01_web_search.rq) | — | Mapped search/Web candidates; not runtime verification. |
| CQ05 | Which tools have the task action A? | [cq05_tools_by_action.rq](cq05_tools_by_action.rq) | `--action search` | Objects retain scope: searching documentation is distinct from searching the Web. |
| CQ07 | What input schemas are recorded for tools? | [cq07_tool_inputs.rq](cq07_tool_inputs.rq) | — | Raw schemas and schema descriptions are distinguished. |
| CQ07b | Which parameter names are explicitly recorded as required for tools? | [cq07b_tool_required_parameters.rq](cq07b_tool_required_parameters.rq) | — | Only explicit requiredParameter facts; no inference from schema strings. |
| CQ08 | What output schemas are recorded for tools? | [cq08_tool_outputs.rq](cq08_tool_outputs.rq) | — | Returns recorded schemas only. |

## Agent Skills

| ID | Atomic competency question | SPARQL | Parameters / example | Interpretation and limitations |
| --- | --- | --- | --- | --- |
| CQ02 | Which Skill descriptions mention format F? | [cq02_skill_formats.rq](cq02_skill_formats.rq) | `--format PDF` | Literal case-insensitive description mention; not verified support, including exclusions or examples. |
| CQ03 | Which dependencies are declared for Skill S? | [cq03_skill_dependencies.rq](cq03_skill_dependencies.rq) | `--name phoenix-observability` | Declared dependency observations and direct values only; compatibility and setup examples are separate. |
| CQ12b | Which tools are declared as allowed for Skills? | [cq12b_skill_allowed_tools.rq](cq12b_skill_allowed_tools.rq) | — | Direct standard allowed-tools declarations; custom metadata kept separate; not enforcement verification. |
| CQ16 | Which Skills bundle files of kind B? | [cq16_skill_bundles.rq](cq16_skill_bundles.rq) | `--bundle scripts` | B is scripts, references or assets; run each value separately. Availability flags or recorded paths are evidence. |
| CQ21 | Which Skills have a declaration for source label field F? | [cq21_skill_tags.rq](cq21_skill_tags.rq) | `--field tags` or `--field category` | Raw source labels, not inferred capabilities. |
| CQ22 | Who is the declared author of each Skill? | [cq22_skill_authors.rq](cq22_skill_authors.rq) | — | Self-declared attribution, not repository ownership. |
| CQ23 | What value is recorded for invocation setting F of each Skill? | [cq23_skill_invocation.rq](cq23_skill_invocation.rq) | `--field user-invocable` or `--field disable-model-invocation` | Query each setting separately; absence is unknown. |
| CQ24 | What argument hints are recorded for Skills? | [cq24_skill_argument_hints.rq](cq24_skill_argument_hints.rq) | — | Hints are not typed schemas. |
| CQ25 | Which distinct Skill identities share the same recorded name? | [cq25_shared_skill_names.rq](cq25_shared_skill_names.rq) | — | Equal names do not establish duplicate content. |
| CQ18 | What compatibility constraints are recorded for Skills? | [cq18_compatibility.rq](cq18_compatibility.rq) | — | Direct standard compatibility declarations, not a compatibility test. |

## MCP servers

| ID | Atomic competency question | SPARQL | Parameters / example | Interpretation and limitations |
| --- | --- | --- | --- | --- |
| CQ09 | Which resources are exposed by MCP servers? | [cq09_server_resources.rq](cq09_server_resources.rq) | — | Requires collected resource inventories. |
| CQ10 | Which prompt templates are exposed by MCP servers? | [cq10_server_prompts.rq](cq10_server_prompts.rq) | — | Requires collected prompt inventories. |
| CQ14 | Which transports are documented for MCP servers? | [cq14_server_transports.rq](cq14_server_transports.rq) | — | Recorded configuration, not runtime connectivity. |

## Transversal questions

| ID | Atomic competency question | SPARQL | Parameters / example | Interpretation and limitations |
| --- | --- | --- | --- | --- |
| CQ04 | Which capabilities are associated with resource R? | [cq04_resource_capabilities.rq](cq04_resource_capabilities.rq) | `--name pdf` | Distinct resource/capability pairs; provenance is inspected separately with CQ06. |
| CQ06 | What source evidence supports capability assertions for resource R? | [cq06_assertion_evidence.rq](cq06_assertion_evidence.rq) | `--name pdf` | Assertion/source identifiers, URLs and quotes when present; review counts belong to CQ20. |
| CQ11 | Which licenses are documented for graph resources (Skills, tools, servers and repositories)? | [cq11_licenses.rq](cq11_licenses.rq) | — | Direct license properties with resource types; source context distinguishes Skill and repository licenses. |
| CQ12 | Which authentication requirements are recorded for graph resources? | [cq12_permissions.rq](cq12_permissions.rq) | — | Authentication only; allowed tools are CQ12b. |
| CQ13 | Which security risk signals are documented? | [cq13_security_signals.rq](cq13_security_signals.rq) | — | No automatic risk score is inferred. |
| CQ15 | Which software versions are documented? | [cq15_versions.rq](cq15_versions.rq) | — | Several snapshots may yield different versions. |
| CQ17 | Which repositories provide graph resources? | [cq17_repositories.rq](cq17_repositories.rq) | — | Repository identity alone does not establish entity equivalence. |
| CQ19 | Which graph resources lack a task annotation? | [cq19_unclassified.rq](cq19_unclassified.rq) | — | Missing classification does not mean no capability. |
| CQ20 | How many capability assertions have each review status? | [cq20_review_status.rq](cq20_review_status.rq) | — | Review status is distinct from model confidence. |

## Run the questions

From the repository root:

```bash
.venv/bin/python pipeline.py competency-questions
.venv/bin/python pipeline.py query cq01_web_search.rq
.venv/bin/python pipeline.py query cq02_skill_formats.rq --format PDF
.venv/bin/python pipeline.py query cq02_skill_formats.rq --format spreadsheet
.venv/bin/python pipeline.py query cq03_skill_dependencies.rq --name phoenix-observability
.venv/bin/python pipeline.py query cq04_resource_capabilities.rq --name pdf
.venv/bin/python pipeline.py query cq05_tools_by_action.rq --action search
.venv/bin/python pipeline.py query cq06_assertion_evidence.rq --name pdf
.venv/bin/python pipeline.py query cq07b_tool_required_parameters.rq
.venv/bin/python pipeline.py query cq12b_skill_allowed_tools.rq
.venv/bin/python pipeline.py query cq16_skill_bundles.rq --bundle scripts
.venv/bin/python pipeline.py query cq16_skill_bundles.rq --bundle references
.venv/bin/python pipeline.py query cq16_skill_bundles.rq --bundle assets
```

Queries using format, name, action, bundle or field parameters need the
arguments documented in the tables. Unparameterized queries need only a filename. `--graph path.ttl` selects
another RDF file. The coverage command runs 32 examples for the 27 questions:
two formats for CQ02, three bundle kinds for CQ16, two metadata fields for
CQ21 and two separate invocation flags for CQ23. Results and execution
errors are recorded in `reports/queries/competency_coverage.csv`. Row counts
are query bindings, not necessarily distinct entity counts. An executable query
with zero rows is still a formulation; its data collection remains incomplete.

## Examples and counterexamples for review

- **CQ01:** `brave_web_search` is an expected candidate. Fetching a URL or
  searching only AWS documentation is not general Web search. The filter matches the substring `web` in a recorded object and keeps action
  `search`; this is a lexical operationalization, not a proof of open-Web scope.
  Tools need no server or source binding to qualify. Restricted Web collections
  or unrelated words containing that substring remain semantic boundary cases.
- **CQ02:** `pdf` and `xlsx` are expected candidates for their respective formats.
  A prohibition, example or intermediate file can mention a format without
  establishing support. The question now explicitly asks for a literal description mention. A mention
  inside an exclusion still answers that question; it does not establish support.
- **CQ03:** `arize-phoenix>=12.0.0` is a recorded dependency for
  `phoenix-observability`. An optional installation example in a Skill body is
  not automatically a mandatory dependency.
- **CQ04–CQ06:** a name can match multiple canonical entities. Entity/claim IRIs
  in the RDF identify them precisely. Source URLs alone do not prove a semantic
  classification. Quotes are optional; derived server assertions retain their
  links to supporting tool assertions in the RDF.
- **CQ07–CQ08:** schema text is not a normalized parameter model. Missing output
  schemas produce zero rows, rather than rows with unbound schema values.
- **CQ09–CQ10, CQ13:** missing inventories or risk observations must not be
  interpreted as absence of resources, prompts or security risks.
- **CQ19–CQ20:** `template-skill` is intentionally unclassified. A structural
  SHACL pass does not mean annotations have been reviewed by a human.

## Additional exploration queries

The descriptive filenames remain available as helpers and for existing commands:
`tools_for_web_search.rq`, `skills_by_format.rq`, `entity_capabilities.rq` and
`tools_by_action.rq` correspond to the numbered discovery queries. The numbered
files above define the catalogue used by the coverage command.

`tool_action_groups.rq` summarizes action groups. `skill_requirements.rq` gives
a broader metadata overview; `skill_body_requirements.rq` exposes conditional
body statements. `skills_body_by_format.rq` returns exact normalized format
mentions, including context, rather than verified support. `skill_body_evidence.rq`
provides quotes and line numbers for body facts. These helpers are not additional
numbered competency questions.

## Changes from the previous catalogue

- CQ01–CQ06 now have explicit numbered files alongside CQ07–CQ20.
- CQ03 focuses on declared dependencies; compatibility is CQ18 and allowed tools
  are CQ12b. Body evidence remains available through helper queries.
- CQ06 focuses on assertion evidence; review-status counts are CQ20.
- CQ07 covers input schemas; CQ07b covers required parameter names.
- CQ12 covers authentication; CQ12b covers Skills' allowed-tool declarations.
- CQ11 asks about licenses; a source column is provenance context.
- CQ16 takes one bundle kind per execution, avoiding a scripts/references/assets
  compound question.

The original review batches are retained in project history. Lin's implemented
contribution is now integrated as mapped below; joint wording review and source
semantics remain pending.

See [ontology](../ontology/acg.ttl), [capabilities](../docs/capabilities/capabilities.md)
and [URI design](../docs/architecture/uri_design.md).

## Integration of Lin's contribution

All active numbered query files now live directly in `queries/`. No separate
Lin query folder or duplicate license/version/permission implementations remain.
Observation provenance has been integrated into the existing queries.

| Lin's original ID | Canonical question | Integration |
| --- | --- | --- |
| CQ11 licenses | CQ11 | Merge observation fields and direct projections; retain all resource types. |
| CQ12 versions | CQ15 | Merge scoped version observations with direct software versions. |
| CQ13 tags/categories | CQ21 | New field-parameterized question. |
| CQ14 author | CQ22 | New question. |
| CQ15 allowed tools | CQ12b | Merge provenance with the existing question. |
| CQ16 requirements | CQ18 and CQ03 | Keep compatibility and dependencies atomic. |
| CQ17 invocation | CQ23 | New question; one setting per execution. |
| CQ18 argument hints | CQ24 | New question. |
| CQ19 assertion provenance | CQ06 | Add capability, method, review and source revision to existing evidence query. |
| CQ20 names | CQ25 | New question; equal names do not imply duplicate identities. |

`docs/lin/lin_queries.json` retains original identifiers and attribution,
pointing to canonical files. Old snapshot reports remain historical.
See [metadata provenance](../docs/data/metadata_provenance.md) for the source of
licenses, tags, versions and invocation settings, and current collection gaps.

## December 2 query review

CQ01, CQ04 and CQ05 no longer require server/source metadata to return the
requested capability relation. CQ02 explicitly asks for description mentions
and uses literal matching. Metadata queries return distinct populated field
values; explicit empty declarations remain inspectable through
`metadata_evidence.rq --field F`. `tools_for_web_search.rq` explains CQ01 with
optional server/source/status bindings. `entity_capabilities.rq` and
`tools_by_action.rq` remain diagnostic helpers with their documented constraints.

The review matrix, answer columns, predicates and remaining limitations are in
[query_semantics_review.md](../docs/validation/query_semantics_review.md). Execution counts
and synthetic contract checks are not a completed human relevance assessment.

## Complete-release enrichment

CQ11 now includes typed repository resources as well as Skills/tools/servers,
with the resource type in each answer. `skill_repository_licenses.rq` explains
the two source scopes side by side and retains missing/unknown states. Repository
licenses never fill the Skill column. See
[release integration](../docs/data/gitskills_integration.md) and its matching report.
