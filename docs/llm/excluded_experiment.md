# Excluded-Skill LLM follow-up

Reporting date: December 10, 2026. Runtime artifacts use UTC timestamps.
Status: live EURECOM experiment completed; human semantic review pending.

## Scope and protocol

The experiment targets the 23 Skills excluded in the December 8 snapshot,
identified by `reports/analysis/excluded_skill_diagnosis.csv`. The immutable
original preparation contains 24 jobs (one Skill spans two chunks). Full cached
bodies are preferred; descriptions are used when bodies are unavailable. The
current prompt and fixed 20-concept vocabulary are included in every request.
No free-form suggested category is automatically added to SKOS.

Two initial jobs were run first, followed by the remaining jobs. Compatible
successful results were skipped when continuing. The two initial pilot results
remain in the active result pool. Active results are checkpointed after each job;
raw requests, responses, errors and prior pool snapshots remain under `runs/`.

The pilot had used a different prompt. Historical responses are now validated
with the original archived request, while vocabulary and source identities are
still checked against the current data. No old response is relabelled as having
been generated using the new prompt.

## Results across the original 23 Skills

| Outcome | Skills |
| --- | ---: |
| At least one fixed category proposed | 17 |
| Suggestions only; no allowed category selected | 4 |
| Explicit abstention, no suggestion | 2 |

There are 24 newly validated jobs across these Skills and two preserved pilot
jobs, for 26 active results. These are technically validated model proposals,
not human-approved labels or measured classification accuracy.

The detailed result is [excluded_experiment.csv](../../reports/llm/excluded_experiment.csv);
its [JSON summary](../../reports/llm/excluded_experiment.json) aggregates original
and fallback preparations. `batch_review.csv` and `batch_summary.json` instead
refer to the latest prepared batch only, which is currently the one-Skill fallback.

## Rejected quotations and evidence fallback

`wiki-architect` produced an exact quote for writing, but two selections cited
“Scan the repository file tree and README”, which did not occur exactly in its
source. The entire response was rejected. A rerun produced the same issue; those
outputs were not patched or partially accepted.

A separate request used the same Skill's recorded description:

```bash
python pipeline.py extract-capabilities --prepare --name wiki-architect --evidence description
python pipeline.py extract-capabilities --run --api-format openai-chat
```

This request passed technical validation. The failed body jobs remain failed in
their original runs; the successful fallback does not rewrite their outcome.

## Vocabulary suggestions requiring discussion

Five suggestion objects were recorded:

- Procedural content generation (`zero-wfc`).
- Advertising campaign management (`google-ads-campaigns`, which also received an existing category).
- Experiment reproducibility (`csj-reproducibility`).
- Issue tracking analysis (`specialist-jira-analyst`).
- Smart-contract security auditing (`defi-amm-security`).

Review definitions and scope before deciding whether to add a concept, broaden
an existing concept or leave the domain outside the software-agent vocabulary.
See [suggestion review](../../reports/llm/suggestions_review.csv). These are model
suggestions, not established ontology gaps or automatically accepted concepts.

## Remaining abstentions

- `template-skill`: placeholder content; no actual task to classify.
- `era-guide`: a brief Japanese description of e-Rad usage assistance; the model
  found no directly supported allowed category. A full body is not cached, so
  this remains an evidence/scope question, not proof of no capability.

Together with the four suggestion-only Skills, these remain outside the query
RDF under the current capability-presence filter.

## Semantic checks before approval

Exact quotes demonstrate provenance, not correct interpretation. In particular:

- `act` was classified as software testing from a generic task/acceptance-criteria
  description. Confirm that the source really concerns software testing.
- Version-control labels on wiki Skills may reflect setup commands such as
  resolving a Git remote rather than the Skill's primary task. Agree on whether
  supporting operations should count as discovery capabilities.
- Legal-domain Skills can fit broad writing/planning wording while lying outside
  the intended software-agent domain. Check vocabulary scope explicitly.

Use the existing human-review worksheets; none of these classifications has
been approved automatically. No benchmark accuracy is inferred from 17 matches.

## Durable execution commands

```bash
# Current exclusions (after a rebuild, this list can be smaller):
python pipeline.py extract-capabilities --prepare --excluded
# Optional bounded execution:
python pipeline.py extract-capabilities --run --api-format openai-chat --max-jobs 2
# Continue prepared jobs, skip compatible successes:
python pipeline.py extract-capabilities --run --api-format openai-chat
# Build and inspect saved evidence offline:
python pipeline.py run
python pipeline.py competency-questions
python pipeline.py analyze
python pipeline.py visualize
```

Do not re-prepare when merely retrying failed jobs: preparation changes the
current request set. The immutable preparations and run requests preserve older
batches. `--force` repeats successful jobs and is not required for normal resume.
The current result pool stores one active version per job; previous versions
remain in timestamped archives.

## Rebuilt RDF snapshot

Following the December 10 standard-property cleanup, the query RDF contains
**269 Skills, 55 tools, 10 servers, 43,326
triples and 719 capability assertions**. Six Skills remain excluded. Structural
and retained-resource coverage SHACL pass. No assertion is human-reviewed.
