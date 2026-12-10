# Meeting follow-up — December 7, 2026

This document records the December 7 baseline. For completed extraction on the
23 excluded Skills, the merged result pool and the final migration cleanup, see
the [December 10 briefing](../demos/meeting_brief.md) and
[LLM follow-up](../llm/excluded_experiment.md). Counts and limitations below are
historical, including the then-missing excluded-Skill requests and resume mode.

## Corrections to the meeting summary

- The current catalogue has 27 atomic questions and 32 parameterized executions;
  the earlier “about 20 / 12 answered” wording is not an exact current count.
- 232 license-result bindings in the earlier query were not 232 distinct licensed
  Skills; observations, snapshots and multiple resource types can repeat values.
- The 252 annotated Skills did not all undergo LLM extraction. There are two saved
  validated pilot responses for one Skill, alongside deterministic mappings.
- All 23 excluded Skills have no matching saved LLM request in the run history.
  Their exclusion cannot be explained as a model abstention. It is the result of
  current extraction coverage and RDF filtering.

## Direct standard properties

The official [Agent Skills specification](https://agentskills.io/specification)
defines optional top-level `license`, `compatibility` and experimental
`allowed-tools` fields separately from custom `metadata`.

The graph now uses `schema:license`, `acg:compatibility` and `acg:allowedTool`
as direct properties. The old generic top-level observations for these fields
are replaced during graph construction. SQLite retains raw declarations, types
and source states. Optional RDF statement provenance links direct values to their
source snapshot; querying a value does not require joining observations.

Custom `metadata.license`, `metadata.compatibility` and `metadata.allowed-tools`
remain custom observations and are not promoted to standard declarations.
Repository licenses remain separate from Skill licenses. Allowed-tool strings
remain declarations (no invented tool links or permission enforcement).

CQ11, CQ12b and CQ18 now read direct values only. The repository/Skill license
helper reads statement provenance for the matched release blob. Other custom
metadata queries keep their observation-based path.

## Exclusions and suggestions

Audit: `reports/analysis/llm_exclusion_audit.json`. The two validated pilot
responses select database management, development and testing categories and
contain zero suggestion objects. There is no evidence for extending the
vocabulary based on those suggestions. Earlier failed jobs are not semantic
abstentions and should not be treated as such.

Next experiment: explicitly prepare source-backed requests for excluded Skills,
retain successful historical results, and inspect suggestions and abstentions
before deciding vocabulary changes. The current CLI replaces latest results;
a resumable/merged execution mode is needed before a broad production run.
No new model call was made for this follow-up.

## Evaluation and Lin's incoming datasets

See [benchmark adaptation](../evaluation/benchmark_adaptation.md). Begin with a
local discovery comparison on a frozen candidate corpus, then adapt a small
public SkillsBench/MCP-Atlas task subset after mapping resource identities.
No execution-benchmark scores are claimed.

Lin's tag splitting rules and expanded MCP tool collection remain his deliverables.
Preserve raw strings and scope when incorporating cleaned tags. New MCP inputs
must use the canonical import path and parent/tool reconciliation, not a second
working database.

## Executed migration and current gap classification

Build snapshot: 41,245 triples; 252 Skills, 55 tools, 10 servers and 693
capability assertions. Structural and retained-resource coverage SHACL pass.
All 32 competency executions completed without errors. Seven executions are
empty, not eight; 25 return bindings. Binding counts are not distinct Skills.

| Empty execution | Classification | Required action |
| --- | --- | --- |
| CQ08 output schemas | Data gap | Collect exposed output schemas |
| CQ09 server resources | Data gap | Collect resources/list |
| CQ10 prompt templates | Data gap | Collect prompts/list |
| CQ12 authentication | Data and mapping gap | Acquire known requirements; current assertion signals are only unknown |
| CQ13 risk signals | Data gap | Collect explicit source-backed signals |
| CQ19 unclassified resources | Expected after filtering | Inspect all candidates and the exclusion report |
| CQ23 disable-model-invocation | Data gap | Import explicit declarations; absence is not false |

Every queried property already exists in the ontology. No absent predicate was
identified for these executions. Authentication collection still needs a
source-backed mapping to the entity-level property; unknown values are not
promoted to requirements.

The direct-property audit reports 212 distinct Skills with a license, five with
compatibility and three with allowed-tool declarations (19 values). CQ11 returns
232 bindings across resource types; it is not a count of licensed Skills.
No generic top-level observation remains for the three migrated fields. There
are 571 source-linked property statements, each backed by its direct triple.

Reproduce the offline checks:

```bash
.venv/bin/python pipeline.py run
.venv/bin/python pipeline.py competency-questions
.venv/bin/python pipeline.py analyze
```

The analysis command does not collect tools, run a benchmark or contact a model.
