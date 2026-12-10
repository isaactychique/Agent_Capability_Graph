# Evaluation plan: capability discovery and downstream task execution

Status: protocol researched December 7; first discovery implementation and pinned
public inventories added December 10, 2026. See the
[executable workflow](discovery_workflow.md). No human-judged accuracy result or
native external benchmark run is available.

## Official sources and what they measure

[SkillsBench](https://github.com/benchflow-ai/skillsbench) evaluates agents using
Skill packages on executable tasks. Its current repository documents a BenchFlow
runner, oracle checks and task verifiers. It can support a downstream comparison
where retrieval chooses which Skill packages an agent receives. It does not
supply relevance judgments for our 275 local Skill identities.

[MCP-Atlas](https://github.com/scaleapi/mcp-atlas) evaluates agents using real MCP
servers, with public task data, tool calls and answers, sandboxed execution and
judge-based scoring. Its public README describes a 500-task set; this must not
be confused with the full benchmark's public/private population. The approach
can support tool-selection experiments, but local MCP identities must first be
matched to benchmark server/tool versions. Merely evaluating our SPARQL is not
an MCP-Atlas run.

Both upstreams evolve. Pin a commit/release and dataset revision before importing
tasks. Record license, dependencies and access constraints. Do not copy upstream
leaderboard scores as results for this project. Research links were inspected;
public repository metadata and one task definition are now cached by the
evaluation command. No external harness or execution dependency was installed.

## Phase A — local discovery benchmark (proposed first implementation)

### Frozen candidate corpus

Include all 275 canonical Skill candidates and all 55 canonical tools, with
separate Skill and tool tracks. Include the six currently excluded Skills (the
initial exclusion experiment concerned 23): the graph system
must receive an empty score for resources it cannot retrieve rather than quietly
shrinking the denominator. Pin SQLite/RDF hashes, descriptions, source hashes,
vocabulary/rules, corpus-selection config and query adapters.

Use the same canonical identities and text fields for all systems. Primary text
track: names and descriptions available to all systems. Separate an enriched
track with full bodies/metadata, clearly documenting each system's information
budget. Missing tags are not filled from inferred capabilities.

### Tasks and gold judgments

Propose 30 development/evaluation tasks, covering Web search, PDF extraction,
spreadsheets, databases, cloud, version control and negative/boundary cases. This
is a target, not an already annotated dataset. Keep development tasks separate
from a held-out test set. Have Isaac and Lin independently assess relevance,
record source evidence and adjudicate disagreements. Use graded labels (0, 1, 2)
with documented definitions, plus unknown when evidence is insufficient.

A task should record `task_id`, `text`, `resource_kind`, `split`,
`relevant_resource_ids`, `source_evidence`, `reviewers` and `judgment_status`.
Empty/unreviewed judgments must not be used as negative gold labels.

### Comparable retrieval systems

1. Keyword baseline: BM25 over the frozen common text, with recorded tokenization.
2. Declared-tag baseline: case-normalized source tags only; retain raw tags and
   source scope. Use Lin's reviewed splitting rules when available; do not infer
   tags or split punctuation inside structured tool permissions.
3. Embedding baseline: a pinned embedding model/revision, same text and cosine
   similarity; record pooling, normalization and chunk aggregation.
4. Graph retrieval: an explicit task-to-capability/query adapter, with no gold
   answers injected. For Boolean SPARQL results, report set precision/recall.
   For top-k comparison, specify and freeze a deterministic ranking (for example,
   number of matched requested concepts, then canonical ID). Do not use Turtle
   serialization order as ranking.
5. Optional hybrid: combine scores using weights tuned only on development tasks.

If task-to-query mapping uses an LLM, account for that cost and evaluate it as a
separate component; a hand-written oracle query must be identified as such.

### Metrics and failure analysis

Report precision@1/3/5, recall@1/3/5, MRR and nDCG where gold labels permit them.
Define Success@k as at least one relevant candidate retrieved; it differs from
precision@k. With fewer than k results, define precision denominator as k and
state this choice. Report zero-relevant and unknown-gold cases separately.
Measure latency and API/compute cost, per-domain support and a bootstrap interval
over task scores when the sample is large enough. Inspect incidental mentions,
category overlap, missing source data, excluded relevant Skills and missing tags.

Add ablations: graph without lexical category rules, graph without LLM pilot
assertions, and graph with both. This separates metadata/schema changes from
annotation improvements. Do not claim a full LLM retrieval experiment from one
Skill's saved annotations.

## Phase B — adapt an external executable benchmark

Select a small public subset with a verified overlap against our Skill packages
or MCP tools. Store explicit upstream-to-local identity mappings; task relevance
cannot be inferred from similar names alone.

Keep the agent model, prompt, execution budget and sandbox fixed. Change only
the retriever that supplies top-k Skill packages/tool definitions. Include a
no-retrieval baseline and an oracle-resource condition to separate discovery
failures from execution failures. Use upstream task verifiers or claims scoring,
plus retrieval metrics, latency and budget. An oracle execution must pass before
interpreting an agent failure. Unavailable credentials/servers are environment
failures, not incorrect graph answers.

For SkillsBench, first validate one compatible public task with its native runner,
then implement a resource-provider adapter. For MCP-Atlas, first map a public
task's required servers/tools to pinned local identities and expose only the
selected tool schemas under equal distractor and tool-call budgets. There is no
such adapter implemented yet; document exclusions and version differences.

## Deliverables and ownership

- Isaac: direct-property graph/query migration, gap analysis and LLM audit.
- Lin: reviewed tag cleaning/splitting rules and expanded MCP tool dataset.
- Joint: relevance judgments, held-out tasks, benchmark subset and identity mapping.

The first implementation supplies BM25, declared-tag and manually adapted graph
rankings on twelve development tasks, with pending exhaustive relevance sheets.
The graph currently has a richer information budget; controlled conditions and
the embedding baseline remain to implement. Next decision: review a small task
track, adjudicate relevance, and define a separate held-out set. Semantic accuracy
and downstream task success remain unmeasured.
