# Executable evaluation workflow

Status: updated December 16, 2026. Local rankings, pinned public inventories,
an assistant-authored Web-search review proposal and an MCP discovery interface
are available. Following the user's December 16 decision, human adjudication is
optional. The first Web task has exploratory scores against unreviewed assistant
references. CPU sentence embeddings add a fourth retrieval method. Adapted
native-task pilots now have automatic outcomes; official full-framework execution
remains separate from these pilots.

## 1. What is implemented

One module, `src/acg/evaluation.py`, is exposed through `pipeline.py evaluate`.
It reads the canonical SQLite database and the existing RDF without rebuilding
either. Core ranking needs only the existing packages; CPU embeddings use the
optional `requirements-embeddings.txt` dependencies in the same environment.

```mermaid
flowchart TD
  DB[Canonical SQLite: all Skills and tools] --> S[Frozen candidate snapshot]
  RDF[Current RDF: saved capability assertions] --> S
  S --> R[BM25, declared tags, graph with manual intent, optional CPU embeddings]
  T[Development tasks] --> R
  R --> C[Rankings CSV and blank judgment worksheet]
  H[Automatic reference with provenance / optional human labels] --> M[Per-task retrieval metrics with reference status]
  C --> M
  U[Pinned SkillsBench and MCP-Atlas inventories] --> I[Review resource identity and version overlap]
  I --> E[Adapted native reference and bounded agent execution]
```

### Frozen candidates

The historical `snapshot-v2` includes **275 Skills and 55 tools**, including six Skills
with no RDF capability assertion. Skills and tools use separate candidate tracks.
Names, distinct descriptions, source URLs, declared tags, parent identifiers and
graph capability/action/object records are exported. Hashes pin the database,
RDF, prompt, mapping configuration, vocabulary and snapshot producer.

December 16 source expansion adds `snapshot-v3-sun`: **275 Skills and 501 tools**,
including the same six Skills excluded from RDF. Its 446 additional tools have
no capability assertions yet, so KG capability retrieval has a substantial new
coverage gap. BM25/embeddings can still use their source descriptions. Do not
interpret a zero KG score as absence of tool functionality.

```bash
.venv/bin/python pipeline.py evaluate run --snapshot data/evaluation/discovery/snapshot-v3-sun --with-embeddings
```

The new twelve-task rankings are indexed as `development-all`; the previous
matrix remains indexed as `pre-sun-development-all`. The scored Web references
apply only to the original 55-tool pool and must not be reused to score the
501-tool pool as though the new candidates were irrelevant. New rankings are
unscored, not accuracy estimates. Eight normalized keywords match one current
Skill; other candidates keep existing raw tags or remain without tags. The source
release's corpus-wide keyword counts do not imply broad local tag coverage.
`reports/releases/evaluation_consistency.json` verifies candidate equivalence
after the final archive-provenance-only RDF addition, preserving the original
snapshot manifest and its recorded graph hash.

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
| `embedding_cosine` | Cosine similarity between normalized sentence embeddings of task text and the same names/descriptions as BM25; enable with `--with-embeddings` |

Only positive-scoring resources are returned. Ties use canonical ID ascending.
Graph action matching is exact after case folding; object matching is substring
containment on the same recorded capability. Candidate status is not approval.

The graph uses **manual intent adapters** and includes body-backed annotations;
BM25 here sees names and descriptions. This is an enriched-information condition,
not an equal-information comparison or an evaluated natural-language-to-SPARQL
system. Broad document categories cannot distinguish PDF extraction from Word
generation. This is deliberately visible in the development tasks. A controlled
description-only graph condition and held-out task set are still needed before
making comparative research claims. Embeddings use the same raw text fields as
BM25 but truncate long inputs at the model's declared token limit.

### CPU embedding baseline

The [configuration](../../config/embedding_model.json) selects
[`sentence-transformers/all-MiniLM-L6-v2`](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2)
at commit `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`. This small English encoder
was selected before inspecting its relevance scores; there is no fine-tuning.

| Setting | Value |
| --- | --- |
| Runtime | ONNX Runtime, CPU provider, two intra-op threads |
| Input | Canonical name + distinct source descriptions; task text as the query |
| Tokenization | Pinned tokenizer; at most 256 tokens including special tokens |
| Pooling | Attention-mask mean of token states, then L2 normalization |
| Vector dimension / similarity | 384 / cosine |
| Ranking | Scores greater than 0; ties use canonical ID; no threshold tuning |

Install optional packages into the same environment and explicitly download the
pinned public files once:

```bash
.venv/bin/python -m pip install -r requirements-embeddings.txt
.venv/bin/python pipeline.py evaluate fetch-embedding-model
.venv/bin/python pipeline.py evaluate run --with-embeddings
.venv/bin/python pipeline.py evaluate run --task-id dev-tool-web --with-embeddings
```

Subsequent runs are local. Model files live in ignored `data/models/embeddings/`;
their manifest records source URLs, sizes and SHA-256. Vector caches live in
ignored `data/evaluation/discovery/embedding_cache/`. Cache identity includes
texts, canonical IDs, configuration, model manifest, implementation and runtime
versions; cached vectors have their own checksum. No repository/model code is
downloaded for execution, and no document text is sent to an inference API.

Each run's `embedding` manifest records the configuration, model-file hashes,
package versions, CPU provider, cache identity, encoding/cache duration and
truncation counts. With the current snapshot, four of 330 candidate texts exceed
the token limit; the twelve queries do not. This runtime may emit an optional
GPU-discovery warning during import; the recorded inference provider is CPU.

## 2. Run the local workflow

From the project root, without optional embeddings:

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

## 3. Automatic-reference scoring; human review is optional

### Prepared Web-search proposal

`data/evaluation/discovery/reviews/web-v1/judgments.proposed.csv` contains the
55 original candidates with an assistant-written proposal for each. The adjacent
`manifest.json` records authorship, input hashes, evidence scope and grading
boundaries. Proposal counts are 48 grade-0, six grade-1 and one grade-2. These
unreviewed labels can now support exploratory scoring without manual approval.

Original human fields (`grade`, `reviewer`, `evidence`, `rationale`) remain blank
and every status remains `pending`. Quotes in `proposed_evidence_quote` are exact
frozen-description text; they have not been independently checked against each
upstream URL. Grade-1 proposals include documentation, news, local, image and
video search. Both interpretations of these partial matches are reported.
Grade 0 means the recorded evidence does not establish this task,
not that the resource is incapable of it.

The default `assistant-proposal` mode reads `proposed_grade` and its provenance,
not the blank human `grade` column. It verifies proposal/run/snapshot hashes,
complete candidate coverage, exact frozen-description quotations and source URLs.
These are traceability checks; they do not prove semantic correctness.

```bash
.venv/bin/python pipeline.py evaluate score --run-dir reports/evaluation/20261216T123224798053Z --judgments data/evaluation/discovery/reviews/web-v1/judgments.proposed.csv --reference-kind assistant-proposal
```

Outputs in the selected run directory:

- `metrics.assistant-proposal.json`: provenance, `human_reviewed=false`, validity
  limits and per-task retrieval metrics.
- `metrics.assistant-proposal.csv`: readable comparison table.
- `reports/evaluation/current.json`: adds a scoring pointer while retaining the
  historical pending human-label status.

The automatic scorer reports two relevance policies:

- `partial_or_direct`: grades 1 and 2 are relevant, seven proposed positives.
- `direct_only`: grade 2 is relevant, one proposed positive; grade 1 has zero
  gain for this scenario, including in nDCG.

Each policy has precision@1/3/5, recall@1/3/5, Success@k, MRR and nDCG@k.
Precision uses denominator k even when fewer results are returned. Zero-positive
tasks have null recall, MRR and nDCG. An unknown label is never filled as zero.
Automatic references need explicit labels and provenance for every candidate in
the selected task track. The other eleven tasks do not yet have such references.

These scores measure agreement with assistant-authored judgments on one development
task. They are not independent relevance validation, an agent task-completion
rate, or a SkillsBench/MCP-Atlas result. The graph sees richer information and
manual task intent; this is not yet a controlled comparison. Do not infer general
tag-retrieval quality from missing local tags.

### Reference strategy without a manual campaign

For further tasks, prefer expected resources or executable verifiers supplied by
an external benchmark, after verifying local identity/version mappings. Expected
tool-call traces may be non-exhaustive; retain accepted alternatives and unknowns.
An automated LLM judge is another option: freeze its prompt/model and input text,
hide method identities/rankings/KG assertions, save quotations and abstentions,
and record cost and reference status. This judge is not yet implemented for all
twelve tasks. Do not derive reference labels from the same capability rules the
KG retriever is being evaluated on.

### Optional human reference mode

Existing human worksheets remain available if a later review is useful. A real
review must fill `grade`, `reviewer`, `evidence`, `rationale` and `status=adjudicated`;
choosing automatic scoring never fills those fields or promotes RDF assertions.

```bash
# Optional, only with an actually adjudicated worksheet:
.venv/bin/python pipeline.py evaluate score --run-dir reports/evaluation/RUN_TIMESTAMP --judgments data/evaluation/discovery/judgments.reviewed.csv --reference-kind human
```

Human mode rejects unreviewed references and writes `metrics.json`/`.csv`
separately. There is no human-adjudicated score or aggregate confidence interval.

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

SkillsBench counts are paths at this revision, not deduplicated Skills. The
December 10 metadata inventories do not include MCP-Atlas task records or live
schemas. Later native preparation downloaded its 500-task dataset and collected
26 filesystem/git schemas separately. A zero task-path count in the initial
inventory never meant the dataset had no tasks.

Files live under `reports/evaluation/upstreams/FRAMEWORK/COMMIT/`. Each contains
an `inventory.json`, a hash/source manifest, downloaded metadata, and a pending
`identity_review.csv`. Similar names are not accepted as identity matches.

The [SkillsBench documentation](https://github.com/benchflow-ai/skillsbench)
describes native BenchFlow task packages, an oracle and a verifier; Docker is
available for local execution. The [MCP-Atlas documentation](https://github.com/scaleapi/mcp-atlas)
describes its containerized servers, agent harness and claim-based judge.
Our development offer-letter query is inspired by the public task; it is **not**
a native SkillsBench run and contains no task fixtures or expected output.

The [native workflow](native_workflow.md) now implements a Word-generation task
and a local Git-history task. Both references pass; bounded agents run with
retrieved resources and automatic checks. The original framework environments,
resource versions and judges are not all identical to our adapters; the guide
records these limits. The native adapters now include `graph_auto_intent`, which
selects recorded concepts from the original task via the configured LLM. Manual
intent remains a separate condition. Further work needs more tasks/repeats,
stronger mappings and held-out comparisons. The local `evaluate run` four-method
rankings are unchanged; this additional condition currently belongs to discovery
search and the native adapters, not the original twelve-task local ranking matrix.

The [MCP discovery guide](../demos/mcp_discovery.md) documents the implemented
capability-list/find/resource interface and local client/server demonstration.
This metadata service is separate from native benchmark task execution.

## Current execution evidence

The local preparation and ranking commands have run successfully. Both public
inventories were downloaded. The pinned encoder runs locally on CPU. The later
native stage executes Docker tasks, real MCP tools and the configured EURECOM
actor, as documented separately; it does not run the official full harnesses.
See the [broader protocol](benchmark_adaptation.md) for the planned controls.

December 16 additions: a 55-row assistant proposal was prepared without filling
human gold, and the MCP stdio demonstration completed initialization, tool listing
and three tool calls using SDK 1.30.0 and protocol 2025-11-25. The exchange is
saved in `reports/discovery/demo.json`. It completed outside the assistant's
restricted sandbox; the same asynchronous initialization timed out inside it.
No native task execution occurred during that early metadata-only stage. Following the
user's decision to skip a human campaign, automatic-reference scoring then
produced 18 metric rows: three methods, three k values and two relevance policies
for the Web task. Human fields remain blank and references remain unreviewed.

The latest four-method runs are:

- All twelve tasks: `reports/evaluation/20261216T123102314249Z/`.
- Web task and 24 metric rows: `reports/evaluation/20261216T123224798053Z/`.

The unchanged Web labels were reused because candidate and task identities are
the same; the target run's method list is allowed to change. Source-reference
run hashes and target snapshot/task hashes remain verified. The older three-method
Web run and its metrics remain available as historical evidence.

For this single exploratory task, BM25 and exact manual-intent KG retrieval place
the proposed direct match first. The encoder places news search first and the
general Web-search tool at rank 15. This is a useful failure case, not evidence
of general KG superiority. Inclusive and direct-only relevance yield different
scores. Missing tag metadata also limits what the tag comparison can establish.
No unit suite was rerun for the embedding addition.

Later native-stage outcomes and source/runtime evidence are in
`reports/evaluation/native/`; inspect `current.json` or run
`pipeline.py evaluate native-status`. These automatic task outcomes do not turn
unreviewed RDF annotations into approved facts. Project unit regressions were
not rerun; the 18 upstream checks are task-evaluation checks inside Docker.

Two preliminary embedding runs are preserved in
`reports/history/evaluation/20261216_embedding_preliminary.zip`, with a sidecar
SHA-256 and per-file hashes in its `ARCHIVE_MANIFEST.json`. The two current run
directories above remain expanded and indexed; original December 10 references
and results were not removed.
