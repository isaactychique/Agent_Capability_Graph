# Corpus selection policy

The canonical database is `data/acg.sqlite3`; the query graph is
`data/processed/agent_capability_graph.ttl`.

## Skills

`config/corpus_selection.json` sets `skill_scope` to `all`. Every canonical Skill
is considered for extraction, without the previous 100-additional-Skill limit.
The query graph subsequently excludes Skills without capability assertions. Imports recompute
the inventory so future imported Skills are included. Identities are reconciled
by repository and Skill path, never by display name alone. Source records and
metadata observations remain available when identities are merged.

## MCP servers and tools

`server_scope` is `with_tools`. Only canonical servers linked to recorded tools
are included. A descriptive registry entry alone is insufficient. All recorded
tools belonging to each included server are retained. Server identity uses the
existing repository/package rules and reviewed aliases; tools merge only under
the same canonical parent and exact tool name. Source observations are retained.
This policy does not prove that a server works at runtime.

Servers without tools remain in SQLite for provenance and future enrichment.
They do not appear in the query graph. Tool names shared by different servers
remain separate identities.

`reports/corpus/server_tools.csv` provides one row per canonical server/tool pair,
sorted by server name and then tool name. RDF triples themselves have no ordering.

## Rebuild

```bash
.venv/bin/python pipeline.py import
.venv/bin/python pipeline.py run
```

Import refreshes selection and verified GitSkills metadata enrichment from the
local release cache. Build regenerates capability mappings; these are candidate
annotations, not human approvals. No live LLM requests are required by this workflow.

## Historical baseline before the capability filter

December 3, 2026: 275 Skills, 10 servers, 55 tools, 39,321 triples and
229 capability assertions. Structural SHACL passes; 164 Skills remain
unclassified. Verified release metadata covers 151 Skills, 885 field rows
and 30 repositories. These counts describe that dated snapshot.

## Capability requirement for the query graph

`require_skill_capability: true` retains a Skill in RDF only if at least one
capability assertion exists after legacy rules, saved validated LLM results,
and fixed-vocabulary description rules have been applied. All 275 canonical
Skills remain in SQLite as extraction candidates. This is a query-corpus filter,
not deletion of source data. Future builds reconsider excluded Skills.

`config/skill_capability_rules.json` is a manually authored, versioned set of
regular expressions selecting existing fixed SKOS concepts. It is separate from
legacy task extraction and label-clustering proposals. Rules inspect source-paired
descriptions, not names, tags or arbitrary body mentions. An explicit negation
before a match in the same clause blocks the match. This limited check cannot
resolve every negation, example or instruction context. A lexical category match
is a candidate classification, not a human decision or runtime verification.
Multiple matching categories are allowed. Existing valid assertions are retained.

Each generated assertion records the exact quote, source URL, description hash,
character offsets, line, fixed concept and SHA-256 of the rule configuration.
No API request or new LLM generation occurs during this step. Both lexical and
LLM candidate annotations remain subject to semantic review.

Skills without a supported assertion are listed in
`reports/corpus/excluded_skills.csv`. Their RDF metadata observations and owned
fact assertions are removed with them to avoid dangling references. Their source
records and metadata remain in SQLite. Metadata import reports describe the
candidate corpus before this RDF filter; RDF counts describe retained resources.
A coverage PASS after filtering describes the retained subset, not extraction
recall over all source Skills.

Current filtered build (December 10): **269 retained Skills / six excluded**,
10 servers, 55 tools, 43,326 triples, 173 capability concepts and 719 assertions.
Both structural and retained-resource coverage SHACL pass. All assertions remain
candidates. Exact current counts/hash: `reports/corpus/summary.json`.
