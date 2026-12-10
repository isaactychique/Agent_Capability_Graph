# Why 23 Skills were excluded

Diagnostic snapshot: December 8, 2026. This is AI-assisted analysis of stored
source evidence, not a human-approved classification or new model execution.

## Confirmed facts

- All 23 excluded Skills have a nonempty description.
- Eight have a cached full `SKILL.md`; fifteen do not.
- No excluded Skill has a saved request in the inspected LLM run history.
- Exclusion means that the active pipeline emitted no capability assertion.
  It does not mean that no capability could be assigned.

## Suspected primary causes

| Count | Cause | Examples |
| --- | --- | --- |
| 15 | Lexical rules miss a plausible semantic task | `refactoring-code`, `wiki-architect`, `install-atk`, `using-memory` |
| 5 | Non-English descriptions; possible domain-scope issues as well | German legal Skills, Chinese reproducibility Skill, Japanese security/administration Skills |
| 2 | Possible vocabulary scope gap | `google-ads-campaigns`, `zero-wfc` |
| 1 | Unfilled template, no usable task description | `template-skill` |

These categories are diagnostic hypotheses and may overlap in reality. In
particular, the 15 missing full bodies are a separate evidence-availability axis,
not fifteen proven data-caused exclusions. An English paraphrase can fail a rule
even when both its description and body clearly describe the task.

### Concrete examples

`refactoring-code` says “Improve code structure while preserving behavior”.
This is evidence for considering code quality, but the rule expects specific
expressions such as `code quality` or `refactoring`; the Skill's name is not used
as classification evidence. No automatic remapping was performed.

`wiki-architect` describes generation of documentation structures and has a
4,038-character cached body. Its exclusion cannot be attributed to an absent
description or absent document; the current extractors do not map its wording.

`template-skill` has a 140-character body with placeholder instructions. Here,
abstaining is justified by lack of an actual task, rather than a missing file.

`google-ads-campaigns` describes advertising account/campaign operations. Assigning
it to a generic category without checking the category definition would hide a
possible scope gap. `zero-wfc` similarly concerns procedural world generation.

## Detailed evidence

- [Per-Skill diagnosis](../../reports/analysis/excluded_skill_diagnosis.csv):
  description presence, body status/size, source URL, exact evidence quote,
  suspected cause and tentative existing-concept proposal where appropriate.
- [Summary and input hashes](../../reports/analysis/excluded_skill_diagnosis_summary.json).
- [Saved LLM audit](../../reports/analysis/llm_exclusion_audit.json).

Suggested concepts are reviewer proposals only. They are not written into the
RDF and must not be used as ground-truth labels in evaluation.

## Next actions

1. Review the 15 likely lexical misses against the fixed concept definitions.
2. Process non-English text semantically with a multilingual model, retaining
   original quotes; do not infer labels from an unverified translation alone.
3. Collect the 15 missing full bodies where source identity can be verified;
   use existing descriptions when sufficient evidence is already available.
4. Run an explicit, source-traced LLM experiment on excluded candidates while
   preserving prior validated results. Inspect suggestions and abstentions.
5. Review the two possible scope gaps before extending the vocabulary. Keep the
   placeholder unclassified unless real content replaces the template.

No new LLM call, graph rebuild or rule change was made for this diagnosis.

## Subsequent live experiment

This December 8 diagnosis is a historical pre-model snapshot. The subsequent
[live experiment](../llm/excluded_experiment.md) recorded 17 fixed-category
candidates, four suggestion-only cases and two abstentions. Original exclusions
and diagnosis hypotheses are preserved for comparison.
