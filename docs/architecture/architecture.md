# Architecture and data model

Updated December 16, 2026. Start here for design choices; use the
[workflow](workflow.md) for commands and [code map](code_map.md) for implementation.

## One working store, one query projection

```mermaid
flowchart LR
  C[Curated snapshots] --> I[Import and reconcile]
  R[Registry snapshots] --> I
  P[Verified GitSkills release matches] --> I
  S[Verified Sun MCP and keyword releases] --> I
  I --> D[(Canonical SQLite)]
  D --> B[RDF build and capability annotation]
  L[Saved validated LLM results] --> B
  V[Rules and draft SKOS vocabulary] --> B
  B --> G[One query RDF graph]
  G --> Q[SPARQL / SHACL / viewer]
  G --> API[MCP capability discovery]
  REQ[User request] --> INT[LLM intent: existing graph concepts only]
  G --> INT
  INT --> API
  API --> CLIENT[MCP client: recorded resources and evidence]
  D --> E[Frozen evaluation candidates]
  G --> E
  E --> M[Retrieval rankings and human judgments]
  E --> N[Selected resources for native-task adapters]
  U[Pinned public tasks and fixtures] --> N
  N --> F[Docker agents and automatic task checks]
```

- `data/imports/`: retained input snapshots and ignored release cache.
- `data/acg.sqlite3`: all canonical entities and source observations.
- `data/processed/agent_capability_graph.ttl`: selected discovery projection.
- `reports/`: outputs and preserved evidence; not parallel working databases.

SQLite currently holds 535 servers, 501 tools and 275 Skills. The query projection
retains 35 servers, 501 tools and 269 Skills. The six remaining Skills stay in
SQLite and in the evaluation candidate pool. Current counts and hashes are
maintained in `reports/corpus/summary.json`, not inferred from upstream statistics.

The December 16 release expansion adds 25 canonical servers and all 446 selected
tools/list declarations. Their capabilities remain unclassified; 719 assertions
still cover the previously annotated resources. Structural validity and annotation
coverage are separate. Normalized source keywords use `schema:keywords`, with
metadata observations linking them to the rule version and verified release.

## Canonical identities

| Resource | Reconciliation rule |
| --- | --- |
| Server | Explicit reviewed alias, or compatible repository/package evidence; a shared repository alone is insufficient |
| Tool | Canonical parent server plus exact tool name |
| Skill | Repository plus Skill path; a shared display name is insufficient |

Duplicates contribute additional source observations and distinct tools rather
than overwriting previous values. Ambiguous identities stop import for review.
All recorded tools of a selected server remain associated with that parent.
Canonical identifiers are currently provisional URNs; see [URI design](uri_design.md).

## SQLite responsibilities

| Tables | Purpose |
| --- | --- |
| `entity`; `servers`, `tools`, `skills`, `sample` views | Canonical identities, parent links and candidate scope |
| `source_record`, `observation` | Source IDs, original payloads, values and evidence states |
| `skill_document`, `skill_metadata` | Cached full bodies and typed/scoped declarations |
| `release_match`, `release_field`, `release_repository` | Verified release matches and separate repository declarations |
| `tool_annotation`, `imported_observation`, `content_inventory` | Tool evidence and source inventories |
| `metadata` | Import manifest and frozen selection configuration |

Import builds a temporary database, checks foreign keys/integrity, then replaces
it atomically. Builds read that stored snapshot; they do not repeatedly join the
full Parquet release or reopen source package archives. Historical source locators
are resolved by `paths.raw_path()` without rewriting their fingerprints.

The `in_sample` flag identifies build candidates, not final RDF membership.
Current policy uses all Skills and servers with recorded tools. The old
`additional_skill_count` setting applies only when explicitly choosing sample
mode. Change `config/corpus_selection.json`, then import to apply a policy change.

## RDF modelling

See [ontology guide](../../ontology/README.md) for file roles and checks.

| Pattern | Representation |
| --- | --- |
| MCP structure | Server → `exposesTool` → tool; optional resource/prompt inventories |
| Capability | Resource → assertion → capability concept; evidence, method and review status remain on the assertion |
| Server capability | Derived assertion supported by exposed-tool assertion(s) |
| Standard Skill declarations | Direct `schema:license`, `acg:compatibility`, `acg:allowedTool` |
| Standard-property provenance | `SkillPropertyStatement` with RDF subject/predicate/object and source; direct triple materialized separately |
| Custom metadata | Scoped observations preserving source values and types |
| Repository license | Separate repository node and observation; no Skill inheritance |

Detailed action/object tasks coexist with a draft fixed SKOS scheme. The latter
has 20 top concepts and no hierarchy. The complete graph contains 173 concepts;
those are not 173 fixed vocabulary categories. All capability assertions remain
candidates. Source quotes and checksums establish traceability, not correctness.

## Capability production

1. Versioned explicit rules retain curation history and matched source evidence.
2. Deterministic patterns generate detailed task mappings from stored descriptions
   and bodies; `capability_mappings.json` is generated output.
3. Description rules propose fixed-vocabulary categories.
4. An optional explicit API stage produces saved, technically validated LLM
   candidates. Ordinary builds make no model calls.
5. Python materializes server derivations and filters Skills without assertions.

See [provenance](../capabilities/capability_provenance.md),
[LLM workflow](../llm/llm_workflow.md), and [corpus policy](corpus_policy.md).

## Checks and evaluation boundary

SHACL validates the current data graph without OWL inference. The ontology audit
also inspects local declarations, datatype/domain/range usage, SKOS and direct
property statements. Neither validates semantic relevance or running servers.
RDFS domains/ranges express inferred typing; permitted shapes are handled by SHACL.

Evaluation freezes all canonical Skills/tools, including RDF exclusions. BM25,
source tags, enriched graph/manual-intent rankings and optional CPU sentence
embeddings are development conditions. The embedding encoder uses the same raw
names/descriptions as BM25, with recorded token truncation. Model files and
vectors are cached locally; inference does not send source text to a model API.
Human adjudication is optional. One Web task has exploratory scores using
unreviewed assistant references; independent gold and controlled baselines remain
pending. Cached source inventories are separate from the implemented native-task
adapters: one SkillsBench task uses its unchanged Python checks; one MCP-Atlas
task uses pinned real filesystem/git servers and two published claim values.
These are adapted pilots, not official full-framework execution or general accuracy.
See [evaluation workflow](../evaluation/discovery_workflow.md).
Native commands/results: [execution guide](../evaluation/native_workflow.md).

## MCP discovery service

`pipeline.py discover` delegates to `discovery.py`. A catalogue loads one Turtle
snapshot into RDFLib, fingerprints the same bytes and indexes capability
assertions. Local JSON commands and the four MCP tools share that catalogue.
Matching uses an exact recorded concept, with canonical-ID ordering and an
explicit result limit; it does not infer a hierarchy or generate natural-language
SPARQL. A stdio server retains its snapshot until restarted.

The optional `search_resources` tool delegates to `intent.py` and the versioned
`prompts/discovery_intent_v1.txt`. It sends the request and available concept
descriptions to the configured LLM, validates selected IDs and exact request
quotations, then unions recorded matches. Ranking counts distinct selected
concepts with canonical-ID ties. Source/graph/prompt hashes, raw responses and
token usage are saved under `reports/discovery/intent/`. This query-time operation
does not modify capability annotations. It can abstain; errors do not imply that
the corpus contains no relevant resource. Native adapters expose the separate
`graph_auto_intent` condition alongside manual intent and other retrieval methods.

The official SDK is an optional dependency installed through
`requirements-mcp.txt` in the same `.venv`. `discover demo` launches an actual
client/server exchange and writes `reports/discovery/demo.json`. This service
discovers metadata; Skill-package loading, external tool calls and native
benchmark task execution remain separate. See the [guide](../demos/mcp_discovery.md).
