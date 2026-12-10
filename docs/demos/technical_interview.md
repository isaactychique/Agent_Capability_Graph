# Agent Capability Graph technical interview preparation

Snapshot verified December 10, 2026. This briefing is for presenting the project
to an experienced knowledge graph researcher or engineer. Separate implemented
behavior, observed evidence and planned work throughout the discussion.

## 1. Opening statement

> I am developing a source-backed knowledge graph for discovering MCP tools and
> Agent Skills. The challenge is to integrate heterogeneous metadata without
> confusing a description, a declared requirement and an inferred capability.
> I consolidate sources in a canonical SQLite database, project RDF with explicit
> capability assertions and provenance, validate application constraints with
> SHACL, and answer competency questions through SPARQL. The prototype is working;
> semantic annotation quality and retrieval effectiveness still require evaluation.

Do not start with the number of triples. Start with the problem, the evidence
model and one question the graph answers.

## 2. Suggested presentation structure

| Time | Topic | What to show |
| --- | --- | --- |
| 0–2 min | Problem and scope | Tool discovery, Skill discovery, declaration versus inference |
| 2–5 min | Sources and identity | One database, canonical identities, distinct source snapshots |
| 5–9 min | RDF model | Resource → assertion → capability, supporting evidence |
| 9–12 min | Extraction | Legacy patterns, fixed SKOS categories and live LLM experiment |
| 12–15 min | Validation and SPARQL | A positive result, evidence, an empty query and its explanation |
| 15–18 min | Results and evaluation | Current measurements, semantic review, planned baselines |
| 18–20 min | Limits and roadmap | Publication URIs, corpus growth, evaluation and production concerns |

## 3. Exact current status

| Measure | Current value |
| --- | ---: |
| Canonical database | 510 servers, 55 tools, 275 Skills |
| Query RDF | 10 servers, 55 tools, 269 Skills |
| Skills excluded from RDF | 6 |
| RDF triples | 43,326 |
| Capability concepts | 173: 154 legacy task concepts + 19 selected fixed concepts |
| Fixed SKOS vocabulary | 20 draft concepts |
| Capability assertions | 719 |
| LLM-backed assertions | 32, including 6 from the first pilot |
| Human-reviewed assertions | 0 |
| Competency questions / executions | 27 atomic questions / 32 examples |
| Executions with bindings / empty / errors | 25 / 7 / 0 |
| SHACL structure / retained-resource coverage | PASS / PASS |

Counts are tied to the current graph hash in `reports/corpus/summary.json`.
The 20 selectable fixed concepts do not mean the whole graph has only 20
capabilities. Not all 269 Skills were classified by an LLM.

Historical evidence: 52 tests and 8 query-contract checks passed on December 8,
before the latest LLM persistence changes. The full suite has not been rerun for
those latest changes. The local timing baseline was 35.66 seconds for sequential
build, inventory, strict SHACL and competency execution on an earlier graph.
It is one cached local sample, not the current graph's measured throughput.

## 4. Architecture and implementation choices

```mermaid
flowchart TD
  Inputs[Curated snapshots, registry records, Skill bodies, GitSkills release] --> Import[Normalize and reconcile identities]
  Import --> DB[(Canonical SQLite)]
  DB --> Build[RDF assembly]
  DB --> Rules[Detailed task patterns and fixed-category description rules]
  DB --> Prepare[Versioned LLM jobs]
  Vocab[Draft fixed SKOS vocabulary] --> Prepare
  Prepare --> Model[Explicit EURECOM model calls]
  Model --> Check[Validate IDs, exact quotes and source identity]
  Check --> Results[Durable merged results and immutable run history]
  Rules --> Build
  Results --> Build
  Build --> Filter[Filter Skills without an assertion]
  Filter --> Graph[Query RDF]
  Graph --> SHACL[Structure and coverage checks]
  Graph --> SPARQL[Competency queries and evidence queries]
  Graph --> Viewer[Offline focused graph explorer]
```

### Why SQLite and RDF coexist

SQLite is the canonical operational store: entity identities, source records,
observations, documents and verified release matches. Transactions and foreign
keys support controlled imports. RDF is the semantic projection used for explicit
relations, interoperable identifiers and graph queries. The builder does not
independently merge separate source databases every time.

Trade-off: two representations must stay synchronized. `import` changes SQLite;
`run` rebuilds RDF and validation; `competency-questions` refreshes execution
reports. Generated artifacts are not the primary source of truth.

### Why RDF rather than only SQL

RDF expresses typed relations across servers, tools, Skills, concepts and evidence
using reusable vocabulary terms. SPARQL expresses joins and graph paths over
that model. SQL could implement much of the same prototype; the rationale is
interoperable modelling and explicit semantics, not an assertion that graph
queries are inherently faster.

### Why RDFLib rather than a triplestore

The present graph fits an in-process Python workflow and a local demonstration.
RDFLib minimizes infrastructure and makes rebuilding and inspecting artifacts
straightforward. There is currently no public SPARQL service, distributed storage
or demonstrated million-resource query performance. A future triplestore should
be selected from workload measurements, access requirements and graph lifecycle
needs rather than an arbitrary triple threshold.

Code path: `pipeline.py` → `cli.py` → `database.py` / `build.py` →
`capabilities.py` / `query.py` / `validation.py`.

## 5. Conceptual model and vocabulary reuse

| Entity | Meaning |
| --- | --- |
| `MCPServer` | Server software description, not a live client session |
| `MCPTool` | A declared operation attached to a canonical parent server |
| `AgentSkill` | An instruction package, possibly with scripts, references and assets |
| `Capability` | A normalized task/category concept, not an executable function |
| `CapabilityAssertion` | A resource/category association with method, evidence and status |
| `SourceDocument` | The source/evidence description used to support recorded information |

A Skill name, a tool name and a capability label are different things. A tag such
as `OpenTelemetry` describes source-provided topic metadata; it is not itself
proof that the resource performs tracing.

Vocabulary reuse: `schema:name`, `schema:description`, `schema:license`, SKOS
concepts/labels/schemes, PROV derivation relations, and RDF/RDFS/OWL terms for the
vocabulary. Local terms model domain-specific relationships and evidence.
The ontology uses OWL vocabulary, but an OWL reasoning pipeline is not enabled.

## 6. Why use an assertion node

The implemented capability relation is an n-ary association:

```turtle
@prefix acg: <urn:acg:ontology:> .
@prefix ex: <https://example.org/interview/> .

# Illustrative identifiers; this is a model explanation, not a copied graph slice.
ex:tool a acg:MCPTool ; acg:hasCapabilityAssertion ex:claim .
ex:claim a acg:CapabilityAssertion ;
    acg:assertedCapability ex:webSearch ;
    acg:basedOnSource ex:sourceSnapshot ;
    acg:assertionMethod acg:inferred ;
    acg:evidenceText "Search the Web" ;
    acg:reviewStatus "candidate_for_human_review" .
```

One resource can have several concepts; one association can have different
source-backed assertions. This gives a place for quotes, extraction method,
status, source hash and offsets without presenting all annotations as equally
trusted facts.

This pattern is not automatically equivalent to RDF reification. Capability
assertions are application entities; direct standard-property provenance uses
`rdf:Statement` with `rdf:subject`, `rdf:predicate`, `rdf:object` and source links.
A reified statement alone does not assert its corresponding triple; the builder
also materializes that direct triple.

Alternative designs include named graphs per source/activity and RDF-star-style
statement annotations. The prototype uses an ordinary RDF graph and explicit
nodes for compatibility with the current RDFLib/SHACL workflow. It does not
implement named-graph lifecycle management or a full PROV activity/agent model.

## 7. Identity resolution and source versioning

- Skills merge on repository plus `SKILL.md` path, not display name.
- Servers merge using repository/package evidence or explicit reviewed aliases.
  A shared monorepository alone is insufficient.
- Tools merge on canonical parent plus exact tool name. Equal names under
  different servers remain distinct tools.
- Multiple source records remain attached to the canonical identity; sources
  are not discarded just because their records merge.

This is conservative deterministic reconciliation, not probabilistic entity
resolution. Renamed or moved packages can remain unresolved; name equality is
not a safe replacement. Input hashing detects content identity, not semantic
identity or correctness.

GitSkills release: joins use file hashes and repository names. Matching to local
Skills checks repository/path plus compatible content hashes. Repository/path
alone does not justify importing another revision's fields. Git blob hashes,
repository revisions and SHA-256 content checks have different meanings.

Current identifiers use provisional URNs. A w3id-based HTTPS design is documented
but not deployed or registered. Canonicalization rules do not yet constitute a
persistent accession registry across every possible source change. Versioned
source snapshots and stable resource identity must be separated in publication.
Do not claim stable dereferenceable Linked Data publication today.

## 8. Standard properties and custom metadata

Core discovery uses direct values:

```turtle
@prefix acg: <urn:acg:ontology:> .
@prefix schema: <https://schema.org/> .
@prefix ex: <https://example.org/interview/> .
ex:skill schema:license "MIT" ;
         acg:compatibility "Python 3.10+" ;
         acg:allowedTool "Read" .
```

These are illustrative declarations, not asserted facts about a particular Skill.
Direct properties keep queries simple. Optional statement provenance records
where values came from. Custom `metadata.*` declarations retain scope and raw
values; they are not silently promoted to authoritative standard declarations.

Important interpretation boundaries:

- A repository's license does not become a Skill's license by inheritance.
- License strings can name licenses or reference files; SPDX normalization and
  legal verification have not been completed.
- `allowedTool` is a declaration string/list member, not permission enforcement
  or a verified link to an MCP tool instance.
- Compatibility is a declaration, not a tested environment guarantee.
- Missing booleans are unknown, not automatically false.

The interview review identified 20 residual generic `MetadataObservation` nodes
from the original curated mapper. The December 10 cleanup extended migration and
the audit to both generic and Skill-specific observations. The rebuilt graph has
zero generic top-level observations for these standard Skill fields and 595
source-linked property statements, each backed by its direct triple. Raw
declarations remain in SQLite; custom nested metadata retains its own scope.

## 9. Capability extraction and the fixed SKOS vocabulary

### Three different artefacts

1. `capability_vocabulary.json`: patterns for detailed task extraction.
2. `capabilities_v1.ttl`: 20 broad, selectable SKOS concepts.
3. `skill_capability_rules.json`: lexical description patterns proposing those
   fixed categories; not learned rules or validated semantic classifiers.

The fixed vocabulary is an AI-assisted modelling proposal following the meeting
request to control label proliferation. It was not provided by GitSkills and
was not obtained through a validated statistical clustering experiment.

All 20 concepts are top concepts. There are currently no `skos:broader` or
`skos:narrower` links. SKOS supports labelled concepts and concept schemes;
merely serializing a list in SKOS does not validate its coverage or granularity.
See the [W3C SKOS Reference](https://www.w3.org/TR/skos-reference/).

Legacy fine-grained tasks coexist with broad categories. LLM categories use
`capabilityAction = perform` and a category label as their object. Therefore a
fine action/object query such as `search` + `web` does not automatically retrieve
all resources classified under `information-retrieval`. This is a real modelling
and query-alignment issue, not an inference feature already solved by SKOS.

### Current assertion composition

| Evidence type | Capability assertions |
| --- | ---: |
| Fixed-category lexical rules | 464 |
| Direct Skill description mappings | 102 |
| Curated description mappings | 47 |
| Tool-derived server assertions | 47 |
| LLM selections | 32 |
| Static registration evidence | 17 |
| Skill-body task matches | 5 |
| Secondary description mappings | 5 |

These sum to 719. `curatorMapped` is an extraction/mapping method and does not
mean `reviewed`; all current assertions remain candidates.

## 10. LLM experiment and reliability controls

Sources come from cached full bodies, otherwise descriptions, split into
non-overlapping 8,000-character chunks. Each job contains the fixed vocabulary,
source identity/hash, chunk offset and versioned prompt. The model selects up to
five allowed concept IDs, supplies exact quotes, or abstains/suggests a category.

Validation checks schema, allowed IDs, duplicate selections, source identity and
quote offsets. Python can resolve an incorrectly located quote only through a
unique exact substring match. It does not repair paraphrased quotations.
Technically valid output can still be semantically wrong.

The EURECOM adapter uses an explicit API call. Saved responses are merged by job
ID and checkpointed, and compatible successes are reused on resume. Failed jobs
do not erase prior successes. Historical responses use their archived original
prompt; current source/vocabulary compatibility remains checked. This is
provenance-aware reuse, not a claim of deterministic model generation.

The 23-Skill follow-up produced 17 fixed-category candidates, four suggestion-only
cases and two abstentions. There are five suggestions in total, because one
classified Skill also suggested a missing domain category. Two full-body outputs
for `wiki-architect` were rejected for an inexact citation; a separately recorded
description request succeeded. Nothing was silently patched into the raw output.

Six resources remain excluded: `zero-wfc`, `csj-reproducibility`, `era-guide`,
`template-skill`, `specialist-jira-analyst` and `defi-amm-security`.
Suggestions are pending human review; no automatic vocabulary expansion occurred.

## 11. Server capability derivation

The builder computes an existential projection of tool assertions to the server:
if an exposed tool has an assertion for concept C, the server receives a derived
assertion for C, linked to the supporting tool assertions and sources.

This is materialized in Python, not OWL inference. It means “available through
at least one recorded exposed tool”, not “every tool does this” or “the server
was executed successfully”. The server's status is still candidate; validation
checks that the supporting tool belongs to that server and uses the same concept.
A future approval policy must propagate reviewed/rejected supporting evidence
rather than assuming candidate derivation is itself approval.

## 12. Validation semantics and their limits

The pipeline passes the graph and shapes to pySHACL with `inference='none'` and
`meta_shacl=True`. Meta-SHACL checks the shape graph. The current call does not
supply the ontology as an inference graph; RDFS/OWL domain/range declarations
must not be described as if the validator materialized all inferred types.

| Layer | What it establishes | What remains unknown |
| --- | --- | --- |
| Parsing and joins | Accepted syntax, identities and hash-compatible source matches | Meaning and truth of descriptions |
| Evidence checks | Exact quotes and valid locations in recorded text | Whether a quote entails the selected category |
| Structural SHACL | Application constraints on types, links and cardinalities | Classification accuracy |
| Coverage SHACL | An assertion exists for every targeted retained resource | Recall over all original candidates |
| Query execution | SPARQL is executable on this snapshot | Correctness/completeness of expected answers |
| Human/task evaluation | Still pending | Semantic accuracy and practical discovery benefit |

RDF graph absence does not itself imply real-world falsehood. The application
uses explicit presence constraints and filtering over a finite snapshot. Do not
say that running SHACL globally turns RDF into a closed-world knowledge system.
The SHACL standard defines graph validation against conditions, not factual truth:
[W3C SHACL](https://www.w3.org/TR/shacl/).

Constraints are not automatically comprehensive: the current shapes do not prove
lexical evidence correctness, full SKOS integrity, publication identifier stability
or operational tool behavior.

## 13. SPARQL explanation and a live example

CQ01 traverses assertion nodes, restricts action to `search`, and checks whether
the recorded object contains `web`. It does not require server membership or
source bindings to establish answer membership. Labels are optional and DISTINCT
prevents multiple supporting assertions producing duplicate answer bindings.

```sparql
PREFIX acg: <urn:acg:ontology:>
PREFIX schema: <https://schema.org/>
SELECT DISTINCT ?tool ?toolName WHERE {
  ?tool a acg:MCPTool ;
        acg:hasCapabilityAssertion/acg:assertedCapability ?capability .
  ?capability acg:capabilityAction ?action ; acg:capabilityObject ?object .
  FILTER(LCASE(STR(?action)) = "search")
  FILTER(CONTAINS(LCASE(STR(?object)), "web"))
  OPTIONAL { ?tool schema:name ?toolName }
}
```

Current answer: `brave_web_search`. The recorded object match is a lexical
operationalization, not proof of unrestricted Web scope. A restricted web
collection or an unrelated substring is a potential false positive. A refined
controlled object model would improve this boundary.

CQ02 currently asks about format mentions in descriptions. Its PDF rows are not
five verified PDF-capable packages. Keep that wording precise during the demo.
Current license CQ11 has 239 bindings across typed resources; a separate audit
counts 219 distinct licensed Skills. Bindings, resources, observations and
assertions are different counting units.

The seven empty executions are output schemas, resources, prompts,
authentication requirements, risk signals, unclassified retained resources, and
the disable-model-invocation parameter. The unclassified query is intentionally
empty after filtering. Other gaps are recorded source/mapping gaps; predicates
already exist. Unknown authentication signals must not be promoted to known
entity requirements.

## 14. Difficult questions and defensible answers

**What is your contribution beyond a JSON-to-RDF converter?**
Canonical identity reconciliation, distinction between source declarations and
capability candidates, evidence/version tracking, controlled extraction,
question-driven modelling and an auditable validation/query workflow. Improved
retrieval over simpler baselines remains a hypothesis, not a measured result.

**Why not use embeddings alone?**
Embeddings can recover paraphrases missed by lexical rules. RDF supports explicit
relations and inspectable constraints/provenance. Their practical strengths must
be compared on the same held-out tasks; a hybrid may perform better.

**What is the real meaning of a capability?**
A task/category concept associated with a resource under recorded evidence and a
specified extraction method. The association is conditional knowledge about
recorded support, not an executable guarantee.

**Why SKOS instead of modelling every capability as an OWL class?**
The current need is controlled classification with labels, definitions and scope,
without claiming necessary/sufficient operational conditions. An expressive OWL
model is justified only by reasoning requirements that the project can formalize
and evaluate. SKOS does not eliminate the need for semantic review.

**Why not `owl:sameAs` for duplicates?**
Reconciliation maps source records to canonical entities. It is not safe to assert
universal semantic identity from equal labels or repository membership. Explicit
canonicalization is easier to audit under the current identity evidence.

**Can you claim complete provenance?**
The project records considerable source/extraction provenance, but that is not
universal completeness. Legacy rule authorship is partly unknown; named activity
provenance, all external collection effects and persistent publication versions
are not fully modelled. State exactly which fields each path records.

**Why filter unclassified Skills? Does that inflate quality?**
It makes the discovery view actionable but can hide relevant resources. All
candidates remain in SQLite and the exclusion report. Evaluation must use all
275 candidates and score excluded relevant Skills as missed retrievals. A coverage
PASS on the retained graph is not evidence of full extraction recall.

**How do you know the ontology is sufficient?**
Each competency question has a formulation using existing predicates, which shows
expressibility for the chosen operationalizations. It does not establish domain
completeness, query correctness or adequate source coverage.

**Is the graph really reasoning?**
The current runtime mainly materializes deterministic application rules and LLM
candidates; OWL/RDFS reasoning is disabled. A SPARQL property path is a query
traversal, not automatically a new entailed fact.

**Are the URIs stable and dereferenceable?**
They are provisional local URNs. HTTPS/w3id publication is designed but pending.
Long-term identity persistence across reimports and renames needs strengthening.

**Are hashes enough for reproducibility?**
No. They identify content; reproducibility also needs accessible snapshots,
versions, configuration and compatible runtime. File hashes are byte-level;
RDF graph equivalence is not the same as Turtle serialization identity. One
observed stable rebuild is not a guarantee of canonical serialization.
The [RDF concepts specification](https://www.w3.org/TR/rdf11-concepts/) distinguishes
graphs from their concrete serializations.

**Can it scale to the full GitSkills corpus?**
The release has millions of contents but only a verified local subset is imported.
No full-corpus RDF/triplestore load or sustained throughput benchmark has been
performed. Streaming/batched imports and selective graph projections should be
measured before making a scale claim.

**What are your strongest current results?**
A working end-to-end local pipeline, source-backed query answers, successful
SHACL checks, a diagnostic account of exclusions and a live controlled-vocabulary
LLM experiment with preserved successes and rejected evidence. Retrieval accuracy
and downstream effectiveness have not yet been established.

## 15. Evaluation plan to defend

Maintenance follow-up: ontology v0.2.0 removes three overly restrictive shared
property domains and aligns repository URL text with its datatype range. SHACL
checks allowed subject alternatives. `pipeline.py ontology-check` complements
SHACL with a bounded schema/data/SKOS audit; it is not an OWL consistency proof.
See [ontology guide](../../ontology/README.md) for the modelling rationale.

Separate three evaluations:

1. **Extraction:** independently reviewed multi-label categories, exact source
   evidence, agreement/adjudication, per-concept precision/recall/F1 and abstentions.
2. **Discovery:** same candidate identities and information budget for graph,
   keyword/BM25, source-tag and pinned embedding baselines; fixed development and
   held-out tasks; precision@k, recall@k, MRR and nDCG where judgments permit them.
3. **Task execution:** adapt public SkillsBench/MCP-Atlas tasks only after mapping
   their resources to local identities. Hold agent/model/budget constant and vary
   the retriever. Include no-retrieval and oracle-resource controls.

A hand-written SPARQL oracle is not a complete natural-language discovery system.
Task-to-concept/query translation must be specified and measured too. A Boolean
SPARQL set needs an explicit ranking policy before top-k comparison.
December 10 implementation: a frozen 330-resource pool and twelve development
tasks now have BM25, declared-tag and manually adapted graph rankings. Six
excluded Skills remain in the candidate pool. The graph currently uses richer
evidence; the equal-information condition above remains a planned control.
Human relevance sheets are pending; a one-task, 55-tool Web-search exercise
provides a smaller first review. Only one candidate currently has declared tags.

Public inventories are pinned for SkillsBench (87 task-definition paths and
232 bundled Skill paths) and MCP-Atlas (36 server declarations). These counts
do not establish verified local identity matches or native task execution.
Embeddings, held-out judgments and native oracle runs remain pending.
No accuracy or external execution score is available yet. See the
[executable workflow](../evaluation/discovery_workflow.md) and
[adaptation plan](../evaluation/benchmark_adaptation.md).

## 16. Demonstration sequence

Prepare the viewer before the interview; avoid a live network call as the only
way to show evidence. All commands below use the current generated graph unless
explicitly stated otherwise.

```bash
# 1. Resource counts and annotation coverage
.venv/bin/python pipeline.py database
.venv/bin/python pipeline.py inventory
# 2. Minimal answer, then source-backed explanation
.venv/bin/python pipeline.py query cq01_web_search.rq
.venv/bin/python pipeline.py query cq06_assertion_evidence.rq --name brave_web_search
# 3. Direct metadata and independent evidence helper
.venv/bin/python pipeline.py query cq18_compatibility.rq
.venv/bin/python pipeline.py query skill_standard_properties_evidence.rq
# 4. A valid empty result and its documented gap
.venv/bin/python pipeline.py query cq08_tool_outputs.rq
# 5. Candidate LLM evidence, not an asserted human approval
.venv/bin/python pipeline.py query llm_capability_evidence.rq --name refactoring-code
# 6. Technical conformance
.venv/bin/python pipeline.py validate --strict
```

Viewer:

```bash
.venv/bin/python pipeline.py visualize
.venv/bin/python -m http.server 8000 --bind 127.0.0.1 --directory reports/visualization
```

Open `http://127.0.0.1:8000/graph.html`. Start with Brave, then inspect
`refactoring-code` and `pdf`. The viewer is a focused projection, not every RDF
triple. Stop the server with Ctrl+C.

If a demo question has an empty result, explain the recorded gap; do not claim
that the real ecosystem has no corresponding functionality.

## 17. Statements to avoid

| Avoid | Say instead |
| --- | --- |
| “SHACL proves the capabilities are correct” | “SHACL validates explicit structural/application constraints” |
| “All Skills were classified by the model” | “Annotations combine legacy rules, lexical patterns and LLM results” |
| “The vocabulary has 20 hierarchical categories” | “The current fixed vocabulary has 20 top concepts; no broader/narrower hierarchy yet” |
| “Curator mapped means reviewed” | “Method and review status are separate; current assertions are candidates” |
| “The graph scales to millions” | “The upstream corpus has millions of records; the projected prototype is much smaller” |
| “All metadata observations are gone” | “Standard Skill fields use direct properties; custom metadata still uses scoped observations” |
| “We beat keyword search” | “The comparative evaluation protocol is prepared; results are pending” |
| “The data is licensed because the repo says MIT” | “Skill and repository license declarations remain separate” |

## 18. Last preparation checklist

- Explain one real resource → assertion → capability → source path without notes.
- Know the distinction between schema, instances, vocabulary and shapes.
- Explain direct properties, n-ary assertions and statement provenance separately.
- Show a false-positive risk and a justified abstention, not only positive examples.
- Keep one slide/section for what is implemented and one for planned evaluation.
- Distinguish your integration work from Lin's upstream collection and analysis.
- Explain the AI-assisted origin of modelling proposals and the pending validation.
- Keep the current summary and saved viewer available if network access fails.

## 19. Source code and evidence index

| Topic | Main file |
| --- | --- |
| Canonical identities | `src/acg/database.py` |
| RDF orchestration | `src/acg/build.py` |
| Standard-property provenance | `src/acg/standard_properties.py` |
| Capability methods and derivation | `src/acg/capabilities.py` |
| Versioned/resumable LLM extraction | `src/acg/llm_extraction.py` |
| Validation settings | `src/acg/validation.py` |
| Main constraints | `ontology/shapes.ttl`, `ontology/coverage.ttl` |
| Controlled concepts | `ontology/capabilities_v1.ttl` |
| Question semantics | `queries/competency_questions.md`, `queries/cq01_web_search.rq` |
| Current counts | `reports/corpus/summary.json` |
| LLM follow-up | `reports/llm/excluded_experiment.json` |
| Query evidence | `reports/queries/competency_coverage.csv` |
| Historical tests/timing | `reports/validation/tests_summary.json`, `reports/benchmark/summary.json` |
