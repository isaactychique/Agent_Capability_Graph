# Meeting briefing — December 3, 2026

## Short progress update (first person)

I expanded the extraction scope to all 275 canonical Skills in the single SQLite
database. The query RDF now retains 252 Skills with capability assertions and
excludes 23 without supported mappings. These excluded Skills remain in SQLite
and are listed in `reports/corpus/excluded_skills.csv` for later work.

The graph contains 10 MCP servers, 55 tools, 43,149 triples and 693 capability
assertions. New versioned rules select fixed SKOS categories from source-paired
descriptions, preserving quotes, offsets, source hashes and rule hashes. These
are lexical candidates, not new LLM results or human approvals. Both structural
SHACL and coverage over the retained graph pass; filtering is not evidence of
complete extraction recall over the database.

Lin's release enrichment now verifies 151 candidate Skills, importing 885 fields
and 30 repositories before RDF filtering. Repository licenses stay separate
from Skill licenses. Import and matching reports describe the candidate corpus;
SPARQL sees only the retained graph.

Following Raphael's feedback, I separated minimal query answers from their
explanations. CQ01 now returns tools without requiring an MCP server or source
URL. I reviewed all 27 atomic questions and recorded 32 example executions, plus
targeted contract checks from earlier work. I reran all 32 query executions and
strict SHACL validation on the current graph; both completed successfully. These
checks establish executability and structure, not retrieval accuracy.

The fixed SKOS vocabulary contains 20 draft concepts. The grouping still has
23 ambiguous cases and 18 unmatched cases, so I need joint review before treating
it as an approved vocabulary.

After EURECOM group access was enabled, I completed a first live pilot on
azure-cosmos-db-py. Two responses selected database management, software
development and software testing, with six candidate assertions across the two
chunks. I preserved earlier timeouts and offset-validation failures. Exact quote
positions are now resolved by Python with a complete correction record. The
rebuilt RDF passes structural SHACL. This is a technical success on one Skill;
human review and a varied evaluation sample remain necessary.

## Five-minute demo

Run from the repository root:

```bash
source .venv/bin/activate

# 1. Selected graph and candidate/reviewed counts
python pipeline.py inventory

# 2. Minimal answer after Raphael's feedback
python pipeline.py query cq01_web_search.rq

# 3. Separate explanation; server/source fields are optional
python pipeline.py query tools_for_web_search.rq

# 4. Skill licenses versus repository snapshot licenses
python pipeline.py query skill_repository_licenses.rq

# Source-declared metadata now represented in RDF
python pipeline.py query cq22_skill_authors.rq
python pipeline.py query cq24_skill_argument_hints.rq
python pipeline.py query metadata_evidence.rq --field version

# 5. All formulations and targeted query contracts
python pipeline.py competency-questions
python tests/check_query_contracts.py

# 6. Structural report and known coverage warning
cat reports/validation/unified/report.txt
cat reports/validation/unified/coverage.txt

# 7. Live-pilot result already integrated (no new model call)
python pipeline.py query llm_capability_evidence.rq --name azure-cosmos-db-py

# Optional: current model listing; no text generation or RDF changes
python pipeline.py extract-capabilities --check
```

The last command exits with status 1 if the configured model is not listed.
That is an explicit availability diagnostic, not a failed RDF build. Do not run
live extraction repeatedly while the model remains unavailable. Metadata output
can be lengthy; focus on one or two source-backed examples during the demo.

## Evidence to show

| Topic | Artifact | Interpretation |
| --- | --- | --- |
| Question/query alignment | `docs/validation/query_semantics_review.md` | All 27 formulations, output columns, predicates and limitations |
| Query executions | `reports/queries/competency_coverage.csv` | 32 examples; row counts are not accuracy |
| Synthetic cases | `reports/queries/contract_checks.json` | Targeted failure modes, not a gold relevance set |
| Ontology declarations | `reports/queries/ontology_alignment.json` | No undeclared ACG terms; not full semantic validation |
| Metadata provenance | `docs/data/metadata_provenance.md`, `reports/metadata/summary.json` | Source declarations, not inferred capabilities |
| SKOS grouping | `ontology/capabilities_v1.ttl`, `reports/vocabulary/legacy_clusters.csv` | 20 draft concepts; no automatic equivalence approval |
| EURECOM availability | `reports/llm/connection_check.json` | Current model listing and separately retained earlier completion diagnostic |

## Decisions and questions for the meeting

1. **Pilot review:** do the six evidence passages support the three categories?
   Confirm the next varied sample and use of low reasoning effort before scaling.
2. **CQ01 scope:** do we retain the lexical `search` plus `web` object filter,
   or require a controlled task concept that explicitly distinguishes general
   Web search from restricted collections?
3. **Fixed vocabulary:** agree concept scope and review ambiguous/unmatched
   groupings. The coarse LLM categories do not automatically preserve every
   action/object distinction needed by the discovery questions.
4. **Evaluation:** choose a small fixed set of task queries and manually judged
   expected resource identities, then compare graph, keyword, tag and embedding
   retrieval on the same corpus. No benchmark scores are available yet.
5. **URI publication:** confirm the namespace request and hosting; current URNs
   remain provisional and the proposed w3id prefix is not reserved.

## Boundaries to state clearly

- No current capability assertion is human-reviewed. Source metadata declarations
  are not capability approvals.
- `template-skill` remains unclassified because its description is a placeholder.
- The release now contributes a tags declaration and a user-invocable declaration
  for matched sources. Missing fields are still not filled by inference.
- Source-key presence is different from real-world functionality or permissions.
- The current changes are local and uncommitted; do not claim the corrected
  query is already the version visible on GitHub.
- This pilot is a successful extraction on one Skill, not a validated general classifier.

## Next working sequence

Review the completed one-Skill pilot, then expand to a varied sample.
Review the vocabulary and freeze evaluation judgments before a full campaign.
Publishing the current local adjustments remains a separate Git step.

## Semantic review material

The vocabulary and 20 description rules require validation. See
[protocol](../validation/capability_validation.md),
[vocabulary worksheet](../../data/evaluation/capability_vocabulary_review.csv) and
[rule worksheet](../../data/evaluation/skill_capability_rule_review.csv). All decisions
are pending; editing these worksheets does not automatically alter the pipeline.

Weekly report: [sixth progress report](../sixth_progress_report.tex).
