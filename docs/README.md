# Project documentation

Documentation is grouped by subject. Start with the
[complete workflow](architecture/workflow.md) or the
[demo commands](demos/demo_commands.md).

| Directory | Subject and entry points |
| --- | --- |
| `architecture/` | [Workflow](architecture/workflow.md), [database architecture](architecture/architecture.md), [corpus policy](architecture/corpus_policy.md), [URI design](architecture/uri_design.md) |
| `capabilities/` | [Capabilities](capabilities/capabilities.md), [provenance](capabilities/capability_provenance.md), [rule curation](capabilities/override_curation.md) |
| `llm/` | [Detailed extraction workflow](llm/llm_workflow.md), [reference](llm/llm_extraction.md), [pilot results](llm/llm_pilot.md) |
| `data/` | [Sources](data/data_sources.md), [release schema](data/gitskills.md), [keyword processing](data/gitskills_tags.md), [MCP catalogue and tool inventory](data/mcp_catalog.md), [integration](data/gitskills_integration.md), [metadata provenance](data/metadata_provenance.md) |
| `validation/` | [SHACL](validation/validation.md), [semantic review protocol](validation/capability_validation.md), [query semantics](validation/query_semantics_review.md) |
| `demos/` | [Commands](demos/demo_commands.md), [meeting brief](demos/meeting_brief.md) |
| `lin/` | [Metadata recommendations](lin/metadata_mapping.md), original questions, extraction proposal and identity analysis |
| `history/` | [Historical report index](history/README.md) |
| `references/` | Project description and earlier reference PDFs |

## Current reports and question catalogue

- Latest weekly report: [PDF](sixth_progress_report.pdf) / [LaTeX](sixth_progress_report.tex).
- [Canonical competency questions](../queries/competency_questions.md) remain beside their SPARQL files in `queries/`.
- [Generated report index](../reports/README.md) remains beside its artifacts in `reports/`.
- [Vocabulary review worksheet](../data/evaluation/capability_vocabulary_review.csv).
- [Description-rule review worksheet](../data/evaluation/skill_capability_rule_review.csv).

The repository-level README, this index and the report/query indexes stay at
their respective entry points. Source files, JSON manifests, PDFs and LaTeX files
retain their existing locations. Historical documents describe historical states.
