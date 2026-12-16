# Collected data sources and project entry points

Updated: 2026-12-16. Links identify the providers; the imports and canonical
SQLite records retain the actual collection URLs, revisions and evidence.

## Initial collected corpus

The maintained manifest `data/sources/expanded_sources.json` defines the initial
10 MCP servers and 10 Skills, using these repositories:

- [Model Context Protocol reference servers](https://github.com/modelcontextprotocol/servers)
- [Brave Search MCP server](https://github.com/brave/brave-search-mcp-server)
- [GitHub MCP server](https://github.com/github/github-mcp-server)
- [Cloudflare MCP](https://github.com/cloudflare/mcp)
- [AWS MCP](https://github.com/awslabs/mcp)
- [Anthropic Skills](https://github.com/anthropics/skills)
- [Microsoft Skills](https://github.com/microsoft/skills)
- [Google Skills](https://github.com/google/skills)
- [Vercel Agent Skills](https://github.com/vercel-labs/agent-skills)

README evidence and pinned Skill packages are collected; these are software
metadata snapshots, not a runtime enumeration of deployed servers.

## Registry and additional Skill imports

- [Official MCP Registry](https://registry.modelcontextprotocol.io): server records.
- Model Context Protocol and Brave repositories above: exposed-tool registration evidence.
- Anthropic, Microsoft and Vercel repositories above: direct Skill metadata and bodies.
- [GitSkills](https://huggingface.co/datasets/mvaccargiu/gitskills): secondary sample;
  accepted graph inputs are distinct from the independently analyzed full dataset.

The normalized colleague corpus includes 502 distinct server records, 17 tools
and 272 Skills before merging with the initial source. Full source-level counts
and quarantine information are in `reports/imports/registry/source_counts.csv`.
Before the December 16 release expansion, these merged to 510 servers, 55 tools
and 275 Skills. The canonical store now has 535 servers, 501 tools and 275 Skills.
Of those, 243 Skills have complete imported documents; 32 secondary-import
Skills lack a usable pinned direct body. Full GitSkills statistics do not mean
millions of Skills were imported into the RDF graph.

Lin's full GitSkills analysis pins dataset revision
`ebab17454a7c236f8f26b183567f1a126f42e3f8`; see `reports/gitskills/run_manifest.json`
and [the analysis README](../../reports/gitskills/README.md). Large raw and derived
tables are outside Git. Additional metadata semantics and ontology extensions
remain a joint review item informed by Lin's field analysis.

## Sun's published release assets

- [GitSkills metadata v1](https://github.com/isaactychique/Agent_Capability_Graph/releases/tag/gitskills-metadata-v1): four Parquet tables; 151 current Skills matched by verified content identity, 885 field observations, 30 repository records. Skill and repository licenses remain distinct.
- [GitSkills keywords v1](https://github.com/isaactychique/Agent_Capability_Graph/releases/tag/gitskills-keywords-v1): cleaned tags plus lexical rules and transformation evidence. Eight keywords join to one current Skill; [integration](gitskills_tags.md).
- [MCP Registry tools v1](https://github.com/isaactychique/Agent_Capability_Graph/releases/tag/mcp-registry-tools-v1): 80,165 registration records and 399,073 target-associated tool rows. These are not unique ecosystem tools. A bounded lot adds 25 canonical servers / 446 tools; [policy and provenance](mcp_catalog.md).

Archives and extracted Parquet caches are ignored under `data/imports/sun_releases/`;
SHA-256 manifests and selected-row reports live under `reports/releases/`. These
are source caches feeding one canonical SQLite/RDF pipeline, not extra working
databases. The full million-content GitSkills corpus is not imported as millions
of graph Skills.

## Project links

- [Ontology](../../ontology/acg.ttl)
- [Fixed capability vocabulary v1 — draft SKOS](../../ontology/capabilities_v1.ttl)
- [27 atomic competency questions and their SPARQL formulations](../../queries/competency_questions.md)
- [Current selected graph](../../data/processed/agent_capability_graph.ttl)
- [LLM prompt, automation and evaluation plan](../llm/llm_extraction.md)
- [Current reports](../../reports/README.md)

## Ready-to-copy Mattermost update

The current collected sources, links and corpus boundaries are documented in
`docs/data/data_sources.md`. The ontology is in `ontology/acg.ttl`, the proposed fixed
20-concept SKOS vocabulary in `ontology/capabilities_v1.ttl`, and the proposed
27 atomic competency questions in `queries/competency_questions.md`, with linked SPARQL
queries. The December 10 graph contains 10 servers, 55 tools and 269 Skills.
The EURECOM pilot and targeted follow-up on 23 excluded Skills have completed;
all classifications remain candidate annotations. The graph combines 154
detailed task concepts with 19 selected concepts from the 20-concept fixed draft.
Ontology contracts, SHACL and competency execution have been checked. Local
retrieval rankings and pinned public benchmark inventories are available;
the Web task has exploratory automatic-reference scores and one adapted native
task per framework has run with automatic checks. Full-framework leaderboard
execution and independent classification validation remain outside these pilots.

This is a message draft, not a message that has been sent. Links to new files on
GitHub require those changes to be published first.

## Native evaluation sources

- [SkillsBench](https://github.com/benchflow-ai/skillsbench), revision
  `c4fd665ad7221c9071263668fd77adf6ad3703d7`: the offer-letter task, original Word
  template/JSON input, oracle, bundled Skill and Python verifier.
- [MCP-Atlas repository](https://github.com/scaleapi/mcp-atlas), revision
  `a0b3c97962e5b5e5b5dd7c519cdd699e9804ac16`: server-version declarations and
  pinned repository fixtures.
- [MCP-Atlas public task data](https://huggingface.co/datasets/ScaleAI/MCP-Atlas),
  revision `8c563b55d7c967755f474299848049834d624617`: 500 tasks with prompts,
  enabled tool lists, answer claims and recorded trajectories, declared CC-BY-4.0.

These are evaluation inputs, not additions to the canonical production corpus.
URL/hash manifests are in `reports/evaluation/native/deliveries/`; see the
[native workflow](../evaluation/native_workflow.md) for task selection and
adaptation boundaries. Automatic reference data does not approve RDF annotations.

## Complete processed GitSkills release

Lin's [GitSkills metadata v1](https://github.com/isaactychique/Agent_Capability_Graph/releases/tag/gitskills-metadata-v1)
provides contents, occurrences, repositories (including repository licenses), and
typed/scoped metadata fields. The [data guide](gitskills.md) describes the
columns and encodings. Our [integration](gitskills_integration.md) now uses verified
source-content matches for 51 selected Skills; full-corpus counts do not describe
the selected graph. The original source remains the pinned GitSkills dataset,
and release derivation/attribution is retained in the verified manifest.
