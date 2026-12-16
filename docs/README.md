# Documentation index

## Read in this order

1. [Architecture](architecture/architecture.md): storage, identities and modelling.
2. [Workflow](architecture/workflow.md): commands and generated artifacts.
3. [Code map](architecture/code_map.md): find the implementation you need.

## Guides by task

| Task | Maintained guide |
| --- | --- |
| Understand capability generation | [Capabilities](capabilities/capabilities.md), [provenance](capabilities/capability_provenance.md) |
| Review explicit rules | [Curation history and evidence](capabilities/override_curation.md) |
| Understand selection / identifiers | [Corpus policy](architecture/corpus_policy.md), [URI design](architecture/uri_design.md) |
| Import Lin's metadata | [Sources](data/data_sources.md), [release schema](data/gitskills.md), [integration](data/gitskills_integration.md), [metadata semantics](data/metadata_provenance.md) |
| Process Lin's keyword delivery | [GitSkills tag rules, provenance and exports](data/gitskills_tags.md) |
| Inspect Lin's expanded MCP inventory | [Registry catalogue and collected tool declarations](data/mcp_catalog.md) |
| Run LLM extraction | [Workflow](llm/llm_workflow.md), [reference](llm/llm_extraction.md) |
| Inspect extraction results | [Initial pilot](llm/llm_pilot.md), [23-Skill follow-up](llm/excluded_experiment.md) |
| Check ontology / graph | [Ontology guide](../ontology/README.md), [SHACL](validation/validation.md), [human review](validation/capability_validation.md) |
| Ask competency questions | [Canonical catalogue](../queries/competency_questions.md), [query semantics](validation/query_semantics_review.md) |
| Evaluate discovery and plan the final report | [Executable workflow](evaluation/discovery_workflow.md), [evaluation protocol and report outline](evaluation/benchmark_adaptation.md) |
| Execute native-task pilots | [SkillsBench and MCP-Atlas adapters, controls and results](evaluation/native_workflow.md) |
| Connect an MCP client to the graph | [MCP capability discovery and demonstration](demos/mcp_discovery.md) |
| Present the project | [Meeting brief](demos/meeting_brief.md), [commands](demos/demo_commands.md), [interview](demos/technical_interview.md), [viewer](demos/graph_visualization.md) |
| Maintain the repository | [Cleanup and retention](maintenance/cleanup.md), [historical performance review](maintenance/project_review.md), [tests](../tests/README.md) |

## Current results

- Weekly report, December 4–10: [PDF](seventh_progress_report.pdf) / [LaTeX](seventh_progress_report.tex).
- Generated artifacts: [report index](../reports/README.md).
- Current retrieval runs: [navigation index](../reports/evaluation/current.json).
- Ontology audit: [machine-readable result](../reports/validation/ontology/summary.json).

## Historical and contributor material

`references/` contains project/earlier report PDFs. The sixth weekly report is a
dated snapshot. `lin/` preserves Lin's analysis, original questions, identity
notes and alternative prompt contract; these are linked from the relevant guides.
The December 7 [meeting follow-up](validation/meeting_followup_december_07.md) and
December 8 [exclusion diagnosis](validation/excluded_skill_diagnosis.md) describe
those earlier states. Use the current report summaries for current counts.

The published compatibility page [data_sources.md](data_sources.md) remains so
previously shared reviewer links continue to resolve.
