# Executable evaluation workflow

Status: December 10, 2026. Local rankings and pinned public inventories are
available. Human relevance judgments, embedding retrieval and native external
task execution remain pending. No comparative accuracy score is claimed.

## 1. What is implemented

One module, `src/acg/evaluation.py`, is exposed through `pipeline.py evaluate`.
It reads the canonical SQLite database and the existing RDF without rebuilding
either. No additional Python package is required.

```mermaid
flowchart TD
  DB[Canonical SQLite: all Skills and tools] --> S[Frozen candidate snapshot]
  RDF[Current RDF: saved capability assertions] --> S
  S --> R[BM25, declared tags, graph with manual intent]
  T[Development tasks] --> R
  R --> C[Rankings CSV and blank judgment worksheet]
  H[Human adjudication with sources] --> M[Per-task retrieval metrics]
  C --> M
  U[Pinned SkillsBench and MCP-Atlas inventories] --> I[Review resource identity and version overlap]
  I --> E[Future native oracle and agent execution]
```

### Frozen candidates

The current snapshot includes **275 Skills and 55 tools**, including six Skills
with no RDF capability assertion. Skills and tools use separate candidate tracks.
Names, distinct descriptions, source URLs, declared tags, parent identifiers and
graph capability/action/object records are exported. Hashes pin the database,
RDF, prompt, mapping configuration, vocabulary and snapshot producer.

`snapshot-v2` includes tags from both `skill_metadata` and Lin's `release_field`
table, preserving raw tag declarations and their provenance. Only one candidate
currently has declared tags. Sparse tag coverage is a data limitation, not a
negative relevance label. Comma-containing strings remain intact in the snapshot;
the ranker tokenizes declarations without claiming to implement Lin's cleaning.

The initial `snapshot-v1` and preliminary runs are preserved in
`reports/history/evaluation/20261210_preliminary.zip`: their first tag export
omitted the release table. Use v2 for subsequent experiments. Existing snapshot
directories cannot be overwritten by `prepare`. The two current runs remain
directly accessible; `reports/evaluation/current.json` points to them.

### Retrieval implementations

| Method | Input and scoring |
| --- | --- |
| `bm25` | Name plus descriptions; Unicode alphanumeric tokens, case-folded, no stopwords/stemming, k1=1.2, b=0.75; query terms deduplicated |
| `declared_tags` | Number of distinct query tokens shared with explicitly declared tag tokens; no inferred categories |
| `graph_manual_intent` | Number of distinct recorded capability IDs matching the task's requested concepts or action/object conditions |

Only positive-scoring resources are returned. Ties use canonical ID ascending.
Graph action matching is exact after case folding; object matching is substring
containment on the same recorded capability. Candidate status is not approval.

The graph uses **manual intent adapters** and includes body-backed annotations;
BM25 here sees names and descriptions. This is an enriched-information condition,
not an equal-information comparison or an evaluated natural-language-to-SPARQL
system. Broad document categories cannot distinguish PDF extraction from Word
generation. This is deliberately visible in the development tasks. A controlled
description-only graph condition, embedding baseline and held-out task set are
still needed before making comparative research claims.

## 2. Run the local workflow

From the project root:

```bash
# Already prepared locally. Reuse it for comparisons:
# .venv/bin/python pipeline.py evaluate prepare
.venv/bin/python pipeline.py evaluate run

# Smaller first annotation exercise: 55 tools, one Web-search task.
.venv/bin/python pipeline.py evaluate run --task-id dev-tool-web

# After adding data, create a new snapshot explicitly:
.venv/bin/python pipeline.py evaluate prepare --snapshot data/evaluation/discovery/snapshot-v3
.venv/bin/python pipeline.py evaluate run --snapshot data/evaluation/discovery/snapshot-v3
```

The default task file is `data/evaluation/discovery/tasks.dev.json`: twelve
manually proposed **development** tasks. No held-out set or gold answers exist.
The reproducibility task has no selected fixed category; this is a scope boundary,
not an assertion that all resources are irrelevant.

Each timestamped directory under `reports/evaluation/` contains:

- `manifest.json`: snapshot, task, implementation and ranking hashes.
- `tasks.json`: exact tasks and manual intent used in that run.
- `rankings.csv`: all positive-scoring results, including canonical identifiers.
- `judgments_template.csv`: all candidate/task pairs, initially pending.

New runs update `reports/evaluation/current.json` by task selection. This is a
navigation pointer, not a relevance judgment or a replacement for run manifests.

The twelve-task worksheet has 2,420 pairs. Start with `--task-id dev-tool-web`
to obtain a 55-pair worksheet instead. Run folders preserve previous artifacts.

## 3. Human relevance judgments and scoring

Copy the chosen run's worksheet into `data/evaluation/discovery/` before editing.
Read `candidates.json` for descriptions and sources; raw declarations remain in
the pinned canonical database. Grade relevance to the task, independently of
the retriever's capability annotation:

| Grade | Meaning |
| --- | --- |
| blank | Unknown or not reviewed; blocks scoring |
| 0 | Reviewed evidence does not support relevance to this task |
| 1 | Partially relevant to the task |
| 2 | Directly relevant to the task |

Both 1 and 2 count as relevant for binary metrics; nDCG uses graded gain
`2^grade - 1`. Record a reviewer, source evidence and rationale, then set status
to `adjudicated` after resolving disagreements. A status string is an audit
convention; it does not authenticate a reviewer or verify the source itself.

```bash
# Replace paths with the actual run and reviewed worksheet:
.venv/bin/python pipeline.py evaluate score \
  --run-dir reports/evaluation/RUN_TIMESTAMP \
  --judgments data/evaluation/discovery/judgments.reviewed.csv
```

The scorer requires complete judgments for each selected task's entire candidate
track, rejects duplicates and unknown IDs, and verifies run/snapshot hashes.
It writes per-task precision@1/3/5, recall@1/3/5, Success@k, MRR and nDCG@k.
Precision uses denominator k even when fewer results are returned. Zero-positive
tasks have null recall, MRR and nDCG and must be discussed separately. There is
no automatic relevance labeling, aggregate confidence interval or accuracy score
from an unreviewed worksheet. The scorer has not yet been exercised on real gold.

## 4. SkillsBench and MCP-Atlas: actual integration boundary

```bash
.venv/bin/python pipeline.py evaluate fetch-upstreams
```

This explicit network operation resolves each repository's current `main` to
a commit, then downloads metadata at that commit. It never imports or executes
upstream Python, tasks, containers, Skills or tool commands. No credential is read.

The December 10 inventory contains:

| Framework | Pinned commit | Downloaded inventory |
| --- | --- | --- |
| SkillsBench | `c4fd665ad7221c9071263668fd77adf6ad3703d7` | 87 `tasks/**/task.md` paths and 232 bundled `SKILL.md` paths; README, license and one offer-letter task definition |
| MCP-Atlas | `a0b3c97962e5b5e5b5dd7c519cdd699e9804ac16` | 36 versioned server declarations, README and license |

SkillsBench counts are paths at this revision, not deduplicated Skills. MCP-Atlas
task records and individual live tool schemas have not been imported; its tasks
are distributed separately. A zero task-path count in our MCP-Atlas inventory
does not mean its public dataset has no tasks.

Files live under `reports/evaluation/upstreams/FRAMEWORK/COMMIT/`. Each contains
an `inventory.json`, a hash/source manifest, downloaded metadata, and a pending
`identity_review.csv`. Similar names are not accepted as identity matches.

The [SkillsBench documentation](https://github.com/benchflow-ai/skillsbench)
describes native BenchFlow task packages, an oracle and a verifier; Docker is
available for local execution. The [MCP-Atlas documentation](https://github.com/scaleapi/mcp-atlas)
describes its containerized servers, agent harness and claim-based judge.
Our development offer-letter query is inspired by the public task; it is **not**
a native SkillsBench run and contains no task fixtures or expected output.

Next steps:

1. Review one bundled SkillsBench package and one MCP-Atlas server/tool mapping,
   including repository, path, exact version, schema and runtime requirements.
2. Obtain the actual task fixtures and upstream verifiers at pinned revisions.
3. Pass the native oracle or reference condition in an isolated environment.
4. Adapt retrieval to supply packages or tool definitions while keeping model,
   prompt and execution budget fixed. Include no-retrieval and oracle-resource
   conditions alongside BM25 and graph retrieval.
5. Report retrieval metrics separately from task success, environment failures
   and judge scores. No external benchmark execution has happened yet.

## Current execution evidence

The local preparation and ranking commands have run successfully. Both public
inventories were downloaded. No unit test suite, embedding model, agent harness,
Docker task, verifier or paid model call was run during this implementation.
See the [broader protocol](benchmark_adaptation.md) for the planned controls.
