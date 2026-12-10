# Global project review and local benchmark

This document preserves the December 8 performance/test baseline and subsequent
follow-up notes. For the December 10 cleanup, current navigation and ontology
corrections, use the [maintenance guide](cleanup.md) and
[ontology contract](../../ontology/README.md). Historical timings and tests below
are not fresh measurements of the current code.

Review date: December 8, 2026. Scope: repository organization, source inspection
and offline pipeline performance. This is not a SkillsBench/MCP-Atlas execution
or a semantic accuracy benchmark.

## 1. Why the workspace feels large

Most files belong to the Python environment, Git history and downloaded evidence.
The project itself has 42 Python modules (5,478 source lines in the measured snapshot), including source
collectors and empty package initializers. Counts and byte sizes are recorded in
`reports/benchmark/repository_inventory.json`; per-module lines/functions appear
in `reports/benchmark/source_modules.csv`. These are navigation signals, not
formal cyclomatic-complexity measures.

Do not infer that a downloaded file or generated report is redundant merely
because it is not read during a normal query. Source hashes, history snapshots
and raw model responses support provenance and reproduction.

## 2. Implemented navigation improvements

- One short [code map](../architecture/code_map.md) identifies the core modules.
- VS Code Explorer hides `.venv`, Python caches and the largest source caches.
- Default text search skips imported corpora, source-wide statistics, model run
  history and generated Turtle; explicit file access remains available.
- No source collector, current dataset, curation history or model evidence was
  deleted. No broad module relocation was performed as part of this review.

## 3. Local performance benchmark

```bash
.venv/bin/python pipeline.py benchmark
# For a more stable repeated local comparison:
.venv/bin/python pipeline.py benchmark --repetitions 3
```

The implementation measures four separate subprocesses: build, inventory,
strict SHACL and all competency-query examples. It records wall time, process
CPU time and peak resident memory when GNU time is available, plus exit codes,
Python/platform information, graph hashes and repository inventory.

Results: `reports/benchmark/summary.json`, `measurements.csv` and timestamped
`runs/` logs. The graph is rebuilt and reports refreshed. Measurements include
interpreter startup and I/O; cache state is not controlled. One repetition is a
descriptive baseline, not a statistically established performance claim.
No network, source import, model execution or test suite is included.

## 4. Review findings and priorities

| Priority | Observed issue | Recommended next action |
| --- | --- | --- |
| Addressed December 10 | Latest LLM result replacement risk | Durable per-job merge, archived prompts, targeted batches and resume are implemented; live excluded-Skill follow-up recorded separately |
| High | Lexical candidates are unreviewed and excluded Skills can still be relevant | Validate categories/rules; include all 275 candidates in retrieval evaluation |
| Medium | `capabilities.py` handles rule generation, evidence, filtering and review exports | Separate annotation generation from corpus filtering/reporting in a later measured refactor |
| Medium | `build.py` orchestrates graph assembly and report writing | Keep orchestration readable; extract report export only if behavior is preserved |
| Medium | Build loads descriptions/documents in several enrichment functions | Profile before introducing shared caches; preserve source-paired evidence and hashes |
| Medium | Raw metadata projections are built before migration to direct standard properties | Consider emitting final standard properties earlier to avoid transient observations |
| Medium | Historical report snapshots can differ from current graph | Use current summary hashes and label snapshots; do not overwrite dated reports |
| Low | Alternative prompt helper can be mistaken for the live adapter | Explicitly label its separate role; retain contribution provenance |

There is no observed need to combine all Python modules into one large script.
A smaller visible working set and clear responsibilities reduce navigation cost.
A source-level refactor should follow measured bottlenecks and explicit behavior
checks, rather than file-count targets.

## 5. Boundaries of this review

Successful pipeline execution does not validate semantic classifications, external
server functionality, live LLM behavior, benchmark fairness or every unexecuted
collector. The full unit suite was not run. No new remote dataset or benchmark
harness was installed. Existing unrelated edits and user deletions are preserved.

Before external evaluation: stabilize extraction result persistence, review the
annotation protocol and agree on a held-out task set. See
[external evaluation adaptation](../evaluation/benchmark_adaptation.md).

## 6. First measured local run

One repetition, existing local caches, December 8, 2026:

| Stage | Wall seconds | Peak RSS (MiB) | Exit |
| --- | ---: | ---: | ---: |
| build | 11.06 | 109.2 | 0 |
| inventory | 2.65 | 89.8 | 0 |
| validation | 7.50 | 91.9 | 0 |
| competency_queries | 14.45 | 89.9 | 0 |

Total sequential wall time: **35.66 seconds**. The graph's before/after byte hashes are identical for this run.

The full query catalogue was the slowest measured stage in this run. It already
loads the graph once for all examples; no repeated-per-query graph loading was
found in `competency_report()`. Profile individual query execution before
optimizing this stage. No speedup is claimed: this is the initial baseline.

## Test modernization — December 8 follow-up

The previous statement that the full suite was not run describes the initial
performance review. The subsequent authorized test cleanup groups the dated
`test_nov26.py` by responsibility, moves its shared fixture to `fixtures/queries/`,
and updates integration assertions for all database candidates and filtered RDF.

Selection tests use temporary configuration files, protecting the real corpus
selection. A newly exercised reproducibility check revealed that the overlap
list in `skill_scope=all` depended on source order; the selector now sorts it by
Skill identifier. This changes ordering, not selected identities.

See [test guide](../../tests/README.md) for commands, scope and local input
requirements. The redundant `docs/validation/competency_questions.md` navigation
stub was removed after linking its remaining caller to the canonical catalogue.
The published `docs/data_sources.md` compatibility link remains preserved.

Final follow-up result: **52 tests passed in 45.703 seconds**, plus **8 targeted
query contract checks**. Dependency deprecation warnings remain. The summary is
`reports/validation/tests_summary.json`. No live service was called.

## Durable LLM follow-up

The active result pool now merges successes per job, checkpoints progress and
resumes compatible jobs. The excluded-Skill experiment yielded 17 additional
classified candidates, four suggestion-only cases and two abstentions. See
[experiment](../llm/excluded_experiment.md). Earlier benchmark/test numbers in
this document remain dated snapshots; the full unit suite was not rerun for
this LLM persistence change.
