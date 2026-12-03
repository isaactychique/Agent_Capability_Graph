# First EURECOM capability-extraction pilot — December 3, 2026

## Outcome

A complete live pilot succeeded for **azure-cosmos-db-py**, using
`glm-5.3-flash` with `reasoning_effort=low` sent to EURECOM. Its stored 11,033-character
SKILL.md produced two requests (8,000 and 3,033 characters). Both responses passed
technical validation after deterministic exact-quote location resolution.

The model selected three draft SKOS concepts:

| Fixed concept | Supporting example from the source |
| --- | --- |
| Database management | “Build Azure Cosmos DB NoSQL services with Python/FastAPI following production-grade patterns” |
| Software development | “service layer classes with CRUD operations” |
| Software testing | “TDD patterns for Cosmos” |

Each concept had a selection in both chunks, yielding **six source-located
candidate assertions**, not six distinct capabilities. The complete quotes,
source references and offsets are retained in the saved responses and RDF.
No semantic approval or performance score is claimed.

The rebuilt graph contains 10 servers, 55 tools and 110 Skills, with **12,720
triples, 227 assertions, 154 legacy task concepts and three selected fixed-v1
capability concepts**. The full 20-concept SKOS scheme is also present; only the
three selected categories are additionally typed as ACG capabilities. Structural
SHACL passes. The known coverage warning for `template-skill` remains.

## What the pilot exposed

1. The first run used the server's default reasoning configuration. Both requests
   exceeded the client timeout of 90 seconds.
2. A second run sent `reasoning_effort=low` and limited output to 4,096 tokens.
   Both model responses arrived, but strict validation rejected incorrect quote
   offsets. Their exact quotes did occur in the source.
3. The revised prompt lets Python locate exact quotes. A new live run succeeded
   for both chunks. Original model outputs, six location corrections and earlier
   failed runs are preserved, rather than relabeling the earlier runs as successes.

Sending a reasoning-effort field and receiving a response shows that the request
was accepted; it does not independently prove how the backend implements effort.

## Exact-quote location contract

The model selects concepts and quotes. Python derives absolute Unicode offsets
when the quote occurs exactly once in the chunk. A repeated quote requires a
valid supplied location; otherwise it is rejected. Missing, invented or ambiguous
quotes are rejected. There is no fuzzy matching or replacement with similar text.

`model_response` preserves the original response; `response` contains the
source-validated selections; `offset_resolution` records original and resolved
positions with method `unique_exact_substring`. The builder replays those
resolutions against the stored chunk before applying them. A hash identifies
the prompt and full request, so results from a changed prompt cannot silently
enter the graph. Exact text matching establishes provenance, not correct meaning.

## Artifacts

- `reports/llm/pilot_summary.json`: Skill, counts, concepts and attempt history.
- `reports/llm/runs/<run_id>/`: archived requests, raw responses, errors and run manifest.
- `reports/llm/validated.jsonl`: the current technically validated pilot responses.
- `data/processed/agent_capability_graph.ttl`: integrated candidate assertions.
- `reports/validation/unified/`: refreshed structure and coverage reports.

API keys are read from the ignored local `.env`, never embedded in requests saved
as message content or manifests. The model endpoint received public source-document
chunks and the supplied controlled vocabulary.

## Demonstrate the result

```bash
.venv/bin/python pipeline.py query llm_capability_evidence.rq --name azure-cosmos-db-py
.venv/bin/python pipeline.py inventory
cat reports/llm/pilot_summary.json
cat reports/validation/unified/report.txt
```

To repeat the live pilot explicitly (this creates model calls and replaces the
latest request/result set while retaining timestamped run history):

```bash
.venv/bin/python pipeline.py extract-capabilities --prepare --limit 1
.venv/bin/python pipeline.py extract-capabilities --run --api-format openai-chat
.venv/bin/python pipeline.py run
```

## Next step

Review the six assertions, then select a varied small sample including a clear
positive, a boundary case and a placeholder/abstention case. Resolve the vocabulary
scope with Lin before scaling. This single pilot does not establish accuracy,
recall, robust abstention, runtime Skill behavior or baseline superiority.
