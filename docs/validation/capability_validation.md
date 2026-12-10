# Capability vocabulary and rule validation

Status, December 3, 2026: **structural checks passed; semantic validation pending**.
No reviewer approval or retrieval accuracy is implied by a SHACL PASS.

## What exists and what it proves

| Check | Current evidence | Limit |
| --- | --- | --- |
| Structural SHACL | `reports/validation/unified/report.txt` | Shapes, types, provenance fields and constraints |
| Annotation presence | `reports/validation/unified/coverage.txt` | Coverage of retained resources only |
| Source matching and offsets | Import/builder checks, source hashes and quotes | A quote exists; its interpretation may be wrong |
| SPARQL execution | `reports/queries/competency_coverage.csv` | Executable query examples, not relevance judgments |
| Vocabulary review | `data/evaluation/capability_vocabulary_review.csv` | Pending human decisions |
| Description-rule review | `data/evaluation/skill_capability_rule_review.csv` | Pending human decisions and examples |
| Semantic benchmark | Not conducted | No precision, recall or top-k accuracy reported |

## Vocabulary origin and approval

`ontology/capabilities_v1.ttl` is an AI-assisted modelling proposal following the
meeting request for 15–25 domain-scoped categories. It contains 20 SKOS concepts.
The original roughly 149 detailed tasks motivated reducing label diversity;
the 20 categories are not the result of a validated clustering experiment.

Isaac and Lin should review each concept's definition, scope, overlap and relevance
to the competency questions, then request supervisor review. The CSV lists all
concepts and their source-file hash. Reviewer, decision, date and rationale start
empty or pending: generating the worksheet is not an approval.

Decisions should be accept, revise or reject. Record why a category is distinct,
which source tasks justify it, and examples outside its scope. Resolve overlaps
before freezing a reviewed vocabulary version. Preserve the old file/hash and
record a change note when definitions or identifiers change.

## Description-rule approval

`config/skill_capability_rules.json` was authored with AI assistance. It selects
fixed categories using description patterns, not trained parameters. Rules such
as `Azure -> cloud-management` are deliberately broad and can confuse topic
mentions with a performed task. Their present status is candidate.

For every rule, complete the linked worksheet with:

1. A source-backed justification tied to the concept definition.
2. A positive description quote and its source identity.
3. A negative/counterexample, including incidental mentions or negated tasks.
4. Reviewer's decision, date and rationale.

Check every fixed-category assertion using the rule against its full source
context when feasible. Otherwise draw a fixed, documented stratified sample
covering every triggered concept, both source origins, existing and newly
classified Skills, and ambiguous/multi-category cases. Report sample sizes per
stratum; do not generalize a convenience sample to the whole corpus.

The rule worksheet is a review record only; editing it does not change builder
behavior. Apply accepted revisions explicitly to the versioned config, rebuild,
then refresh SHACL and query execution reports. Rejected rules must be removed
or revised in config; a rejected CSV row alone does not disable them.

## Evaluation protocol

Freeze the graph hash, source snapshot, vocabulary hash, rule hash, prompt/model
configuration and the task-oriented query set before evaluating.

- Independently label the 275 candidate Skills with zero or more allowed concepts,
  or an explicit insufficient-evidence/out-of-scope state. Keep source evidence.
- Include all six currently excluded Skills and review the 17 recovered candidates.
  Exclusion is missing supported mapping, not a negative gold label. The original
  23-Skill LLM follow-up produced four suggestion-only results and two abstentions.
- Have two reviewers label a shared subset independently, retain disagreements,
  measure agreement using a specified multi-label method, and adjudicate.
- Report multi-label precision, recall and F1, per-concept support, plus extracted
  coverage (currently 269/275 = 97.8%), the six exclusions and the two actual model
  abstentions as separate measures. Coverage is not
  accuracy. State which gold labels are unknown and how they are handled.
- For retrieval, fix tasks and expected relevant resources. Compare RDF discovery
  with keyword, declared-tag and embedding baselines on the same candidate pool;
  report precision@k, recall@k and the definition of top-k success.
- Separate development examples used to tune rules from held-out evaluation
  examples. Record false positives, false negatives, incidental mentions,
  overlaps and source limitations.

A semantic validation report can be published only after those judgments and
measurements exist. No such completed benchmark is claimed today.

## Reproducible technical checks

```bash
.venv/bin/python pipeline.py run
.venv/bin/python pipeline.py validate --strict
.venv/bin/python pipeline.py competency-questions
```

A coverage PASS after filtering concerns the retained RDF. It does not show that
all source Skills were successfully classified or that candidate labels are true.
