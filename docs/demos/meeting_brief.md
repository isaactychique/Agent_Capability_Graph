# Meeting briefing — current project status

Updated December 16, 2026 with MCP discovery, retrieval/native pilots and Sun's release integration.
Cleanup, ontology audit and complete existing test-run evidence date from December 10.
Presentation language: English. Use saved artifacts for the demonstration.

## Opening update in the first person

> I completed the LLM analysis of the 23 previously excluded Skills. Seventeen
> now have technically validated candidate classifications, four produced only
> suggestions and two abstained. I preserved the original pilot, added durable
> merging and resumable execution, and kept rejected responses in the run history.
> The graph now retains 269 of the 275 candidate Skills. Human semantic review
> remains pending; I am not interpreting these counts as classification accuracy.
>
> I also executed four discovery methods on twelve development tasks,
> using a frozen corpus of 275 Skills and 55 tools. I cached versioned public
> inventories for SkillsBench and MCP-Atlas. The Web task has exploratory scores
> against assistant references. I also ran one adapted native task per framework
> with automatic checks; these are not official full-framework benchmark scores.
> Independent relevance validation remains pending; human adjudication is optional.
>
> I also simplified project navigation, corrected shared-property domains in
> ontology v0.2.0 and strengthened SHACL. After these changes, the 52 existing
> tests and eight additional query-contract checks passed. The ontology audit
> reports no errors or warnings. The RDF, database and selection hashes stayed
> unchanged during testing.

## Three messages to emphasize

1. **The graph is operational and traceable:** direct standard properties,
   source-backed capability candidates, SHACL and executable competency questions.
2. **Exclusions have been investigated:** the original 23 cases yielded 17
   classifications, four suggestion-only results and two abstentions; review is pending.
3. **Evaluation now has executable infrastructure:** frozen candidates, development
   rankings, versioned public inventories and automatically checked native pilots;
   held-out effectiveness and generalization remain unmeasured.

## What changed since the previous meeting

| Requested action | Implemented result | Remaining decision/work |
| --- | --- | --- |
| Explain exclusions | Per-Skill diagnosis followed by live extraction on the original 23 | Review proposals and evidence; six remain excluded |
| Analyze LLM suggestions | Five source-backed suggestions exported for review | Add, broaden, map to an existing concept, or keep out of scope |
| Direct license/compatibility/allowed-tools | Direct discovery queries and source-linked statements; legacy cleanup completed | Agree interpretation/normalization, not legal or permission verification |
| Classify unanswered questions | Seven empty executions classified; all relevant predicates exist | Acquire missing source inventories and improve authentication mapping |
| Evaluation with SkillsBench/MCP-Atlas | Four rankers plus one adapted task per framework, passing references and bounded agents | Add tasks/repeats, controlled intent generation and stronger resource-version mappings |
| Keywords/tags | Existing declarations retained separately from capabilities | Lin's cleaned tag rules and expanded tool collection |
| Maintainability and ontology | Three-entry reading path, shared query parameter renderer, preliminary-run archive and ontology v0.2.0 audit | Human vocabulary review and runtime performance profiling remain separate |
| Regression checks after cleanup | 52 existing tests + eight targeted query-contract checks passed on December 10 | Dedicated evaluator tests and semantic gold judgments still needed |

## Current snapshot

The graph has **51,665 triples**. Use `reports/corpus/summary.json` for its hash and
`reports/analysis/standard_properties_audit.json` for migration consistency.
The current graph contains 35 servers, 501 tools, 269 Skills and 719 capability
assertions, all candidates. Of those resources, the 25 newly added servers and
446 new tools have no capability mapping yet. Six Skills remain outside the query RDF but stay in
SQLite. The fixed scheme has 20 top concepts and no broader/narrower hierarchy.
The graph combines 154 detailed legacy concepts with 19 selected fixed concepts.

Standard properties are recorded for 219 Skills with a license, five with
compatibility and three with allowed-tool declarations (19 values). These are
distinct Skill counts, not query bindings or verified legal/environment facts.
All 595 source-linked property statements have a corresponding direct triple;
no generic top-level standard-field observation remains on a Skill.

The 27 atomic competency questions have 32 parameterized executions. The latest
coverage report distinguishes 27 executions with bindings and five empty ones.
CQ08 now returns 185 output-schema bindings; its previous zero was a data gap.
Structural SHACL passes; coverage flags 471 new unclassified MCP resources.
No result is presented as
a human-approved capability or a runtime test of an MCP server.

## Quality checks recorded on December 10

| Check | Result | Evidence |
| --- | --- | --- |
| Existing test suite | 52 passed; 78.222 s command wall time, 75.591 s reported by unittest | [Test summary](../../reports/validation/tests_summary.json) |
| Additional query contracts | Eight passed; numbered-query ACG terms declared | [Contract checks](../../reports/queries/contract_checks.json) |
| Ontology contract | v0.2.0; zero errors/warnings; 22 classes, 96 properties, 20 fixed concepts | [Ontology audit](../../reports/validation/ontology/summary.json) |
| SHACL structure and retained-resource coverage | PASS / PASS | [Structure](../../reports/validation/unified/report.txt), [coverage](../../reports/validation/unified/coverage.txt) |
| Competency execution | 32 executions; zero errors; 25 nonempty, seven empty | [Coverage CSV](../../reports/queries/competency_coverage.csv) |
| Test side effects | RDF, SQLite and selection configuration unchanged | Before/after hashes in the test summary |

The existing suite includes local integration checks and synthetic fixtures;
it is not a dedicated unit suite for the new retrieval evaluator. The audit is
not a full OWL consistency proof. None of these checks measures semantic accuracy,
live server availability or external task success. RDFLib deprecation warnings
appeared without test failures.

## Explain the ontology and cleanup changes

- I removed overly restrictive domains from `basedOnSource`, `observesEntity`
  and `skillPath`: these properties are shared by multiple resource types, and
  their former domains could infer unintended classes. SHACL now checks the
  intended subject alternatives.
- I aligned `repositoryUrl` with its recorded string values. Standard Skill
  declarations also have explicit string constraints.
- I shortened the entry guides to architecture → workflow → code map, and
  consolidated SPARQL parameter rendering in one implementation.
- I archived four unreviewed preliminary runs and snapshot-v1: 18 files, verified
  by hash before removing their expanded copies. The two current runs and all
  source/LLM/curation evidence remain available. No runtime speedup is claimed.

Details: [ontology guide](../../ontology/README.md),
[cleanup manifest](../../reports/maintenance/cleanup.json),
[current evaluation index](../../reports/evaluation/current.json).

## What the exclusion experiment actually established

| Result on the original 23 Skills | Count | Interpretation |
| --- | ---: | --- |
| Existing category selected | 17 | Model candidate, exact source evidence checked |
| Suggestions only | 4 | Vocabulary scope question; no automatic category creation |
| Abstention without suggestion | 2 | Placeholder or insufficiently specific allowed-category evidence |

The suggestions concern procedural generation, advertising campaign management,
experiment reproducibility, issue tracking analysis and smart-contract security
auditing. One classified Skill also supplied a suggestion: five suggestions do
not mean five suggestion-only Skills.

Remaining excluded: `zero-wfc`, `csj-reproducibility`, `era-guide`,
`template-skill`, `specialist-jira-analyst`, `defi-amm-security`.

`wiki-architect` failed exact-quote validation twice on the full body. A separate
request on its recorded description succeeded. Rejected outputs were not repaired
or silently accepted. The initial pilot remains preserved with its original
archived prompt, which differs from the current prompt.

## Eight-minute demonstration

Run from the repository root; no API call is needed.

```bash
# 1. Candidate versus retained corpus (one minute)
.venv/bin/python pipeline.py database
.venv/bin/python pipeline.py inventory

# 2. Minimal answer followed by its evidence (one minute)
.venv/bin/python pipeline.py query cq01_web_search.rq
.venv/bin/python pipeline.py query cq06_assertion_evidence.rq --name brave_web_search

# 3. Recovered Skill and LLM-specific evidence (one minute)
.venv/bin/python pipeline.py query llm_capability_evidence.rq --name refactoring-code

# 4. Direct properties and independent provenance (one minute)
.venv/bin/python pipeline.py query cq18_compatibility.rq
.venv/bin/python pipeline.py query cq12b_skill_allowed_tools.rq
# Open skill_standard_properties_evidence.rq in the editor to explain provenance.
# Its complete output is long; keep it outside this short demonstration.

# 5. Explain an empty result and current technical checks (one minute)
.venv/bin/python pipeline.py query cq08_tool_outputs.rq
.venv/bin/python pipeline.py ontology-check
.venv/bin/python pipeline.py validate --strict

# 6. Locate the saved evaluation runs (one minute)
cat reports/evaluation/current.json
```

Then open the saved Web-search `rankings.csv` and pending worksheet, followed by
`suggestions_review.csv` and `competency_gaps.csv`, for decisions (two minutes).
Show the saved test summary; rerunning the 78-second suite during the demo is
unnecessary. Keep the two `wiki-architect` saved assertions as a backup example.

Optional viewer, in a separate terminal:

```bash
.venv/bin/python pipeline.py visualize
.venv/bin/python -m http.server 8000 --bind 127.0.0.1 --directory reports/visualization
```

Open `http://127.0.0.1:8000/graph.html`. Inspect Brave and `refactoring-code`.
Ctrl+C stops the server. A favicon 404 is harmless.

## Decisions to request during the meeting

1. **Vocabulary scope:** which of the five suggestions belong in this project's
   domain? Clarify existing concept scopes before automatically adding categories.
2. **Meaning of capability:** should setup operations such as reading a Git remote
   count, or should discovery classify the primary task? This affects wiki labels.
3. **Reference process:** retain automatic-label provenance and unknowns. Human
   audits are optional; automatic scores do not approve the vocabulary.
4. **Evaluation:** extend references from benchmark data/verifiers and design a
   held-out set beyond the twelve development tasks.
   Agree equal-information conditions before comparing retrieval effectiveness.
5. **Lin's handoff:** confirm the location/schema of the expanded MCP tools and
   reviewed tag-splitting rules before scheduling a new canonical import.

## Evaluation update: December 16

| Deliverable | Current evidence | Interpretation |
| --- | --- | --- |
| Frozen candidate pool | `data/evaluation/discovery/snapshot-v2/` | 275 Skills + 55 tools; six excluded Skills remain in the denominator |
| Development retrieval | `reports/evaluation/20261216T123102314249Z/` | 12 tasks; BM25, tags, graph/manual intent and CPU embeddings; 2,420 task/resource pairs |
| Web comparison | `reports/evaluation/20261216T123224798053Z/` | Four-method rankings and 24 metric rows against 55 unreviewed assistant labels |
| SkillsBench inventory | Commit `c4fd665ad7221c9071263668fd77adf6ad3703d7` | 87 task-definition paths, 232 bundled Skill paths; no deduplication claim |
| MCP-Atlas inventory | Commit `a0b3c97962e5b5e5b5dd7c519cdd699e9804ac16` | 36 source declarations; native preparation also cached 500 public tasks and 26 filesystem/git schemas |

The graph has richer evidence than the BM25 text condition and receives manual
intents. No automatic natural-language-to-query performance is measured. Only
one candidate has declared tags, so sparse tag results cannot establish that
tag retrieval is ineffective. Embeddings now run on CPU with pinned MiniLM weights;
controlled graph ablations and a held-out task set remain pending. Four candidate
texts are truncated at 256 tokens; all current query texts fit.

December 16 update: human adjudication is optional. The scoring command defaults
to explicit assistant proposals and writes `metrics.assistant-proposal.json`/`.csv`
with `human_reviewed=false`. Both direct-only and partial-or-direct relevance
policies are reported. This is exploratory agreement, not independent accuracy;
official full-framework execution remains separate. Adapted task pilots now have
automatic outcomes. Optional human scoring uses
`--reference-kind human` and still requires genuinely adjudicated rows.
Rankings are not precision/recall scores. The existing 52-test suite passed on December 10;
dedicated evaluator unit tests and official full-harness integration remain pending.

Optional saved-result demo (one minute): show `rankings.csv`, then
`judgments_template.csv` in the small review folder. To generate another local
run without a model call:

```bash
.venv/bin/python pipeline.py evaluate run --task-id dev-tool-web --with-embeddings
```

## Adapted native-task pilots: December 16

```bash
.venv/bin/python pipeline.py evaluate native-status
```

Show `reports/evaluation/native/summary.csv`. SkillsBench's reference passes all
18 native checks; its task-specific bundled Skill also passes. Under eight actor
turns, the local docx selections leave failures (10/18 for BM25, 17/18 for KG and
embeddings). All three retrieved the same Skill, so those actor outcomes do not
rank retrieval efficacy. Tags supply no eligible Skill; missing tag data matters.

On the public MCP-Atlas Git-history task, KG with manual intent succeeds using
five tool schemas. The three reference tools and a separate post-hoc full catalog
of 24 eligible tools also succeed. BM25 and embeddings fail to supply the complete
tool combination used by the actor. These are one task and one trial per condition,
not a general benchmark result. The full environment/judge differ from official
framework execution. Source hashes, model conversations, tool outputs, checks and
the additional-control status are retained; see the
[native guide](../evaluation/native_workflow.md).

### Automatic request-to-capability selection

The new `search_resources` MCP tool maps free text to recorded capability IDs
with the configured EURECOM model. It validates IDs/schema/exact request quotes,
then returns graph matches with evidence. The saved Web exchange finds
`brave_web_search` without a manually supplied concept, but the latest exchange
also returns `fetch`, an overbroad match for Web search. This is a semantic intent
error that passes structural validation. Each query preserves its
prompt, raw response, selected concepts, code and graph hashes.

The separate native `graph_auto_intent` condition uses the original task prompt
and eligible concept catalogue, without expected answers or the manual intent.
The MCP-Atlas development case passes both checks after automatically selecting
file search, directory listing and Git-history reading. Its initial actor usage
is 6,675 prompt tokens plus 1,358 selector tokens (8,033 total); use the consolidated
table for later runs. One schema-invalid SkillsBench selector response was
rejected and retained; v1.1 uses a forced function schema. These already-inspected
cases are development evidence, not held-out results or general superiority.

The current v1.1 MCP case also succeeds: 1,943 selector plus 5,503 actor prompt
tokens (7,446 total). The v1.1 SkillsBench selector chooses local `docx`; the
actor reaches eight turns without producing the final Word file. Its trace shows
missing `defusedxml` for a Skill helper in the offline container. The verifier's
18 setup errors reflect the absent output, not 18 wrong field values. Keep this
runtime/dependency failure distinct from successful capability selection and
the earlier schema-rejected model response. Both current run folders and that
rejected development attempt are indexed in the native results navigation file.

## Five empty executions after the release import

| Query | Cause/action |
| --- | --- |
| CQ09 resources | No collected resources/list inventory |
| CQ10 prompts | No collected prompts/list inventory |
| CQ12 authentication | Existing signals are unknown/assertion-level; explicit requirements needed |
| CQ13 risks | No source-backed risk signal data |
| CQ23 disable-model-invocation | No explicit declaration; absence does not mean false |

CQ08 and CQ19 are now nonempty. CQ19 reports the 446 new tools and 25 servers
without recorded capabilities; that is pending annotation, not a structural error.
The newly imported remote observations are metadata, not services executed by
our agent. Eight cleaned keywords join to `phoenix-observability`; no name-only
tag matching was used. Source hashes, selection and a recovery archive are listed
in `reports/releases/integration.json`. New 776-candidate rankings have no labels;
the old 55-tool Web scores remain separate.

## Files to keep open

- `reports/corpus/summary.json` and `reports/queries/competency_coverage.csv`.
- `reports/llm/excluded_experiment.csv`, `suggestions_review.csv`.
- `reports/analysis/competency_gaps.csv`, `standard_properties_audit.json`.
- `ontology/capabilities_v1.ttl`, `queries/cq01_web_search.rq`.
- [Current test summary](../../reports/validation/tests_summary.json) and
  [ontology audit](../../reports/validation/ontology/summary.json).
- [Current evaluation folders](../../reports/evaluation/current.json).
- [Evaluation adaptation plan](../evaluation/benchmark_adaptation.md).
- [Executable discovery evaluation](../evaluation/discovery_workflow.md).
- [Seventh progress report](../seventh_progress_report.tex).
- [Compiled PDF](../seventh_progress_report.pdf).
- [Cleanup and recovery](../maintenance/cleanup.md) and [ontology guide](../../ontology/README.md).

## Limits and publication status

- All assertions remain candidates; quote verification is not semantic approval.
- SkillsBench/MCP-Atlas task adapters ran one case each with automatic checks.
  This is not official full-framework execution or general accuracy; manual and
  automatic intent conditions remain separate, package/tool eligibility is
  restricted and trials are insufficient for a statistical comparison.
- The December 10 regression run passed all 52 existing tests and eight targeted
  checks; dedicated evaluator tests and semantic review are still outstanding.
- The local 35.66-second benchmark describes an earlier graph and one repetition.
- URNs remain provisional; w3id publication is not deployed.
- Current local changes are not automatically the files visible on GitHub.
- Use saved evidence for the meeting; changing preparation or running extraction
  during the presentation is unnecessary.
