# Evaluation plan: capability discovery and downstream task execution

Status: protocol researched December 7; first discovery implementation and pinned
public inventories added December 10, 2026; scope clarified from meeting notes
on December 16. See the
[executable workflow](discovery_workflow.md). Adapted pinned-task pilots now run
with automatic checks; see the [native execution guide](native_workflow.md).
No human-judged accuracy or official full-framework benchmark score is claimed.

## Research question and scope

The [initial project description](../references/Agent_Capability_Graph_Project_Description.pdf),
pages 1–2, asks whether semantic capability discovery improves selection compared
with keyword, tag and embedding search. It calls for precision, recall, top-k
accuracy and qualitative failure analysis, with ideas adapted from SkillsBench
and MCP-Atlas. The meeting notes shared on December 16 also request an MCP discovery
interface and an outline for the final report and defense.

Evaluate two separate outcomes:

1. **Discovery:** does each method retrieve relevant Skills or MCP tools from
   the same frozen candidate population?
2. **Task execution:** can a fixed agent complete a task using the retrieved
   resources, and how much time, context and tool use does it consume?

The local development tasks currently measure neither outcome conclusively:
one Web task has exploratory scores against unreviewed assistant labels, and
one native-task pilot per framework has recorded actor outcomes. Following the
user's December 16 decision, a manual
annotation campaign is optional; automatic references retain explicit provenance
and do not become human-approved gold.
The visualization already provides an inspection interface; its presence is a
prototype deliverable, not evidence of retrieval or execution quality.

### Implementation status and intended deliverables

| Component | Current state | Next deliverable |
| --- | --- | --- |
| Keywords | BM25 over names and descriptions; first automatic-reference scores | Broader reference coverage and held-out comparisons |
| Tags | Declared-tag token overlap; sparse local coverage | Integrate Lin's cleaned, source-backed tags and freeze a new snapshot |
| Embeddings | Implemented CPU ONNX all-MiniLM-L6-v2, pinned revision and normalized cosine ranking | Reference coverage beyond the Web development task and held-out comparisons |
| Knowledge graph | Manual-intent reference plus automatic query-time concept selection in native pilots; local exploratory reference scores | Held-out automatic-intent comparisons and controlled information conditions |
| MCP discovery server | Exact lookup and natural-language capability selection through stdio, with saved exchanges and model audits | Common interface with operator-selected retrieval backends |
| SkillsBench / MCP-Atlas | Pinned task assets, passing fixture references, bounded agents and automatic task checks | More tasks/repeats, stronger identity mappings and controlled intent conditions |
| Final report / defense | Weekly reports and demonstration guides exist | Research report following the outline below, with measured results and limitations |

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
evaluation command. Docker task adapters are now implemented separately; the
official BenchFlow runner and full MCP-Atlas harness are not installed/executed.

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

### Tasks and reference labels

Propose 30 development/evaluation tasks, covering Web search, PDF extraction,
spreadsheets, databases, cloud, version control and negative/boundary cases. This
is a target, not an already annotated dataset. Keep development tasks separate
from a held-out test set. Prefer benchmark-provided expected resources and
verifiers with exact identity/version mappings. For exploratory local scoring,
assistant/LLM references must record authorship, input evidence, prompt/model
where available and limitations. A new judge should not see rankings, method
names or KG annotations. Use graded labels (0, 1, 2), with explicit unknowns;
report direct-only and partial-or-direct scenarios. Human adjudication is
optional and is recorded separately if actually performed.

A task should record `task_id`, `text`, `resource_kind`, `split`,
`relevant_resource_ids`, `source_evidence`, `reference_origin` and `judgment_status`.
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
For this protocol, **top-k accuracy** means the proportion of evaluated tasks
with at least one relevant candidate in the first k results: the task average
of Success@k. This is retrieval success, not the agent's task-completion rate.
If reporting ordinary binary accuracy over task/resource pairs, define the
positive threshold and denominator and also report class balance; numerous
irrelevant candidates can make accuracy misleading. For tasks requiring several
resources, additionally measure coverage of all required functions and accepted
alternative resources; finding one relevant tool is insufficient.
Measure latency and API/compute cost, per-domain support and a bootstrap interval
over task scores when the sample is large enough. Inspect incidental mentions,
category overlap, missing source data, excluded relevant Skills and missing tags.

Add ablations: graph without lexical category rules, graph without LLM pilot
assertions, and graph with both. This separates metadata/schema changes from
annotation improvements. Do not claim a full LLM retrieval experiment from one
Skill's saved annotations.

## MCP discovery interface — implemented first stage

Expose discovery to an MCP client so an agent can ask which recorded resource
matches a capability. The [MCP tools specification](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)
defines tool listing and invocation with input schemas. The implemented minimal
interface is:

| Tool | Purpose |
| --- | --- |
| `list_capabilities(vocabulary="fixed")` | Return concept identifiers, labels, definitions and vocabulary membership, distinguishing fixed concepts from legacy detailed concepts |
| `find_by_capability(capability_id, resource_kind, top_k)` | Find recorded Skills or MCP tools associated with that concept, using a documented ranking |
| `get_resource(resource_id)` | Return the selected resource's recorded metadata, capability assertions, sources and review status |
| `search_resources(query, resource_kind, top_k)` | Select existing concepts automatically with the configured LLM, then retrieve exact recorded matches and evidence |

The natural-language KG adapter is implemented with a versioned prompt and saved
input/output/code/graph hashes. Native adapters expose it as `graph_auto_intent`,
separate from manual intent. Its input excludes manual decompositions and answer
claims. Extending the same MCP schema to operator-selected BM25/tag/embedding
backends remains future work; an agent must not choose its evaluation condition.
Query-time LLM selection also adds model usage to KG retrieval costs and does not
remove the richer source information already encoded in graph annotations.

For example, an agent seeking PDF extraction can list the available concepts,
request matching resources, and inspect the evidence before selecting a package
or tool. Spreadsheet manipulation supplies a second demonstration case. Keep
resource kinds explicit: a Skill result must not silently become an MCP-tool
result. A format mention or broad document-processing category alone does not
establish that a resource can perform the requested operation.

Return stable resource identifiers, kinds, names, capability labels, evidence
URLs/quotations and annotation status. For MCP tools, also return the parent
server and recorded schemas when present. Include the corpus/snapshot identity
and retrieval method so a response can be reproduced. Empty results should
identify the absence of a supported match in the recorded corpus.

This discovery service returns descriptions and references. Using a selected
resource additionally requires loading the actual Skill package or connecting
to the relevant MCP server. The first discovery demonstration should show
request → retrieval → source inspection; the later execution experiment should
show retrieval → resource loading → agent action → task verification.

The service is implemented in `src/acg/discovery.py`, exposed through
`pipeline.py discover capabilities|find|resource|search|serve|demo`. Optional MCP SDK
support uses `requirements-mcp.txt` in the same project environment. The
[MCP guide](../demos/mcp_discovery.md) gives client configuration and a saved
local stdio demonstration. The separate native-task adapters execute selected
resources; this metadata service itself does not delegate execution. See
[native task evaluation](native_workflow.md).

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
selected tool schemas under equal distractor and tool-call budgets. First adapters
now implement one task each, with the environment/verifier deviations documented
in the [native workflow](native_workflow.md). Do not label their outcomes as full
framework leaderboard results.

## Deliverables and ownership

- Isaac: direct-property graph/query migration, gap analysis and LLM audit.
- Lin: reviewed tag cleaning/splitting rules and expanded MCP tool dataset.
- Joint: automatic-reference provenance, held-out tasks, benchmark subset and identity mapping.

The first implementation supplies BM25, declared-tag and manually adapted graph
rankings on twelve development tasks, plus first exploratory scores for the
Web-search task against 55 assistant-authored references.
The graph currently has a richer information budget; controlled conditions and
the description-only graph condition remain to implement. The four-method
comparison now includes the pinned CPU embedding baseline. Next steps are extending references
without deriving them from KG predictions and defining a separate held-out set.
Independent semantic classification accuracy remains unmeasured. Downstream task
outcomes are recorded for one pilot per framework; this is insufficient for a
general task-success comparison.

## Next milestones

1. Use the existing automatic-reference scores on the 55-tool Web task as an
   exploratory first comparison. Preserve the reference provenance and both
   relevance scenarios; no manual campaign is required to continue.
2. Use the implemented MCP discovery interface with an agent client and inspect
   returned evidence. The saved stdio exchange demonstrates protocol integration;
   an autonomous agent selection remains to evaluate. Record missing or ambiguous
   PDF/spreadsheet support instead of manufacturing successful examples.
3. Use the implemented embedding baseline, integrate cleaned tags and prepare a
   new versioned snapshot for controlled information conditions. Keep unseen test
   tasks separate from the development tasks and vocabulary tuning.
4. Extend the completed native pilots beyond one task/trial, add repeated actor
   runs and extend the automatic-intent development pilot to held-out cases. Preserve original failures and
   distinguish task failure, missing metadata and environment errors.
5. Write the final report around the measured outcomes, then prepare a defense
   demonstration that distinguishes data modelling, retrieval and execution.

## Proposed final report and defense outline

This is an outline for discussion, not a completed final report. It follows the
deliverables in the original project description and the meeting notes.

| Section | Content and supporting artifacts |
| --- | --- |
| 1. Introduction | Capability-discovery problem, research question, scope and contributions |
| 2. Background and related work | Agent Skills, MCP, RDF/SPARQL, SKOS, SHACL, existing discovery methods, SkillsBench and MCP-Atlas |
| 3. Source analysis and dataset | GitSkills and MCP sources, field analysis, corpus selection, identity reconciliation, duplicates, missing values and provenance; distinguish full-source statistics from imported data |
| 4. Ontology and capability modelling | Entities and relations, competency questions, URI design, fixed/legacy capabilities, extraction rules/LLM prompt, evidence and human review |
| 5. Implementation | Canonical database, import/build pipeline, RDF generation, SHACL, query interface, visualization and implemented MCP discovery endpoints |
| 6. Experimental methodology | Frozen candidates, task splits, relevance judgments, four retrieval methods, information controls, metrics and any native benchmark adaptation |
| 7. Results and discussion | Actual retrieval scores, any measured task success, failures, missing tags/data, vocabulary limitations, agent/environment errors and threats to validity |
| 8. Conclusion and future work | Answer supported by the experiments, remaining limitations and justified extensions |

Use the defense narrative: research question → source evidence → ontology and
pipeline → discovery demonstration → baseline comparison → conclusions and
limitations. Keep commands, complete queries, prompts, mappings and detailed
per-task results in appendices or linked repository artifacts. Mark planned
components explicitly until they are implemented and evaluated.
