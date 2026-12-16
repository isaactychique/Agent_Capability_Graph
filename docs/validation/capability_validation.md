# Capability vocabulary and rule validation

Updated December 16, 2026: **structural checks passed; independent semantic validation pending**.
No reviewer approval or retrieval accuracy is implied by a SHACL PASS.

Human review is optional following the user's decision to avoid a manual
annotation campaign. Technical validation remains active. Automatic-reference
retrieval scores are available for one Web task and retain their unreviewed
origin; see the [evaluation workflow](../evaluation/discovery_workflow.md).

## What exists and what it proves

| Check | Current evidence | Limit |
| --- | --- | --- |
| Structural SHACL | `reports/validation/unified/report.txt` | Shapes, types, provenance fields and constraints |
| Annotation presence | `reports/validation/unified/coverage.txt` | Coverage of retained resources only |
| Source matching and offsets | Import/builder checks, source hashes and quotes | A quote exists; its interpretation may be wrong |
| SPARQL execution | `reports/queries/competency_coverage.csv` | Executable query examples, not relevance judgments |
| Optional vocabulary review | `data/evaluation/capability_vocabulary_review.csv` | Pending human decisions; not a pipeline prerequisite |
| Optional description-rule review | `data/evaluation/skill_capability_rule_review.csv` | Pending human decisions and examples |
| Exploratory retrieval comparison | Web-run `metrics.assistant-proposal.json` | Agreement with assistant references, not independent relevance validation |

## Vocabulary origin and approval

`ontology/capabilities_v1.ttl` is an AI-assisted modelling proposal following the
meeting request for 15–25 domain-scoped categories. It contains 20 SKOS concepts.
The original roughly 149 detailed tasks motivated reducing label diversity;
the 20 categories are not the result of a validated clustering experiment.

If human review is undertaken, examine each concept's definition, scope, overlap
and relevance to the competency questions. The optional CSV lists all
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

An optional rule review records:

1. A source-backed justification tied to the concept definition.
2. A positive description quote and its source identity.
3. A negative/counterexample, including incidental mentions or negated tasks.
4. Reviewer's decision, date and rationale.

For a human audit, examine fixed-category assertions against their full source
context when feasible. A smaller audit can use a fixed, documented stratified sample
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

- Prefer external benchmark reference resources and executable verifiers with
  verified identity/version mappings. Retain their source and exact revision.
- Exploratory assistant/LLM labels must record evidence, origin and uncertainty.
  Do not construct reference labels from the KG predictions being evaluated.
- Include all six currently excluded Skills and review the 17 recovered candidates.
  Exclusion is missing supported mapping, not a negative gold label. The original
  23-Skill LLM follow-up produced four suggestion-only results and two abstentions.
- If human review is resumed, two reviewers can label a shared subset independently,
  retain disagreements, measure agreement and adjudicate. This is optional.
- Report multi-label precision, recall and F1 only when an appropriate independent
  concept reference exists. Separately report extracted
  coverage (currently 269/275 = 97.8%), the six exclusions and the two actual model
  abstentions as separate measures. Coverage is not
  accuracy. State which gold labels are unknown and how they are handled.
- For retrieval, fix tasks and expected relevant resources. Compare RDF discovery
  with keyword, declared-tag and embedding baselines on the same candidate pool;
  report precision@k, recall@k and the definition of top-k success.
- Separate development examples used to tune rules from held-out evaluation
  examples. Record false positives, false negatives, incidental mentions,
  overlaps and source limitations.

Every evaluation report must identify its reference source and validation scope.
The current assistant-reference metrics are exploratory; no independent concept
classification benchmark is claimed. Native-task success is now measured on one
adapted task per framework with automatic checks; see the
[native workflow](../evaluation/native_workflow.md). This does not validate all
capability annotations or constitute general benchmark accuracy.

## Reproducible technical checks

```bash
.venv/bin/python pipeline.py run
.venv/bin/python pipeline.py validate --strict
.venv/bin/python pipeline.py competency-questions
```

A coverage PASS after filtering concerns the retained RDF. It does not show that
all source Skills were successfully classified or that candidate labels are true.
