# Capability discovery through MCP

Implemented December 16, 2026 in `src/acg/discovery.py`. The service reads the
existing query RDF once per session and exposes four metadata-discovery tools.
It returns recorded assertions, sources and candidate status. Loading a Skill
package or executing a discovered MCP tool is a separate integration step.

## 1. Explore locally

From the repository root, no MCP SDK is needed for these JSON commands:

```bash
.venv/bin/python pipeline.py discover capabilities
.venv/bin/python pipeline.py discover capabilities --vocabulary all
.venv/bin/python pipeline.py discover find --capability spreadsheet-processing --kind AgentSkill --top-k 5
.venv/bin/python pipeline.py discover find --capability document-processing --kind AgentSkill --top-k 5
.venv/bin/python pipeline.py discover find --capability urn:acg:metadata:capability/search%2Fweb --kind MCPTool --top-k 5
.venv/bin/python pipeline.py discover resource --resource-id urn:acg:data:entity/xlsx
```

`--graph` accepts a local Turtle file configured by the operator. By default,
the service uses `data/processed/agent_capability_graph.ttl`. Resource kinds are
`AgentSkill`, `MCPTool` and `MCPServer`; they are never silently substituted.

The capability parameter accepts a full recorded concept identifier or a fixed
SKOS notation such as `spreadsheet-processing`. The `find` operation is exact,
with no automatic hierarchy expansion or natural-language interpretation. Equal matches
are ordered by canonical identifier. `top_k` is limited to 1–100; responses state
the full match count and whether the returned subset is truncated.

Fixed concepts currently annotate Skills; MCP tools retain detailed legacy
action/object concepts. Use `--vocabulary legacy` or `all` to inspect those
identifiers. The recorded `search web` concept above has one tool match. No
implicit mapping from legacy tool concepts to the fixed categories is applied.

## 2. Install and launch MCP support

Use the existing project environment:

```bash
.venv/bin/python -m pip install -r requirements-mcp.txt
.venv/bin/python pipeline.py discover serve
```

The official Python SDK's v1 maintenance line is constrained with `<2` and
supports the project's Python 3.10 environment. SDK documentation:
[v1 reference](https://py.sdk.modelcontextprotocol.io/v1/).

The server uses **stdio**. An MCP client starts it as a subprocess and exchanges
protocol messages through its input/output streams. A terminal waiting for input
is normal; this command does not create a browser page or an HTTP port.

For a client supporting an `mcpServers` configuration, adapt the absolute paths:

```json
{
  "mcpServers": {
    "agent-capability-graph": {
      "command": "/home/dakiotychique17/EURECOM_PROJECT/Agent_Capability_Graph/.venv/bin/python",
      "args": [
        "/home/dakiotychique17/EURECOM_PROJECT/Agent_Capability_Graph/pipeline.py",
        "discover",
        "serve"
      ]
    }
  }
}
```

## 3. Agent-facing tools

| Tool | Recorded response |
| --- | --- |
| `list_capabilities(vocabulary="fixed")` | Identifiers, labels, definitions, fixed/legacy membership and resource counts |
| `find_by_capability(capability_id, resource_kind="AgentSkill", top_k=10)` | Exact matches, capability evidence, source URLs, review status and parent servers |
| `get_resource(resource_id)` | All recorded capability assertions, literal declarations, tool schemas when present, parent servers and exposed tools |
| `search_resources(query, resource_kind="AgentSkill", top_k=10)` | Remote LLM selects existing capability IDs from the request; exact RDF retrieval returns candidates, evidence and the saved intent audit path |

Each response contains the loaded graph's SHA-256 and triple count. Unknown
identifiers are errors; a known concept with no resource of the requested kind
returns an empty result with an explanation. The service does not check live
resource availability. Restart it after rebuilding RDF to load a new snapshot.

## 4. Reproducible client/server demonstration

```bash
.venv/bin/python pipeline.py discover demo --capability spreadsheet-processing --kind AgentSkill --top-k 5
# Preserve a separate tool/server example:
.venv/bin/python pipeline.py discover demo --capability urn:acg:metadata:capability/search%2Fweb --kind MCPTool --top-k 5 --output reports/discovery/web_demo.json
```

This command launches a local MCP subprocess, initializes a client, lists tools,
calls capability listing and resource discovery, then inspects the first returned
resource. It saves the exchange in `reports/discovery/demo.json`, including the
SDK/protocol versions, implementation hash and graph fingerprint. The selected
resource follows canonical ordering; it is not an agent relevance decision.
Use `--output PATH` to preserve a separate transcript.

The saved December 16 exchange completed with SDK 1.30.0 and protocol
2025-11-25. It ran outside the assistant's restricted execution sandbox, where
the asynchronous stdio initialization timed out. Use an ordinary local terminal
or the MCP client's subprocess launcher for the demonstration.

The saved Web exchange returns `brave_web_search` with the Brave Search parent
server and recorded assertion evidence. It does not call the Brave Search API.

The spreadsheet concept currently returns three candidate Skills. Inspect the
evidence: `azure-mgmt-applicationinsights-dotnet` was associated through the word
`workbooks`, used in an observability context. This is a concrete semantic-review
case, not an established Excel capability. Broad document categories also do
not establish PDF extraction. Candidate status remains visible in both cases.

## 5. Natural-language discovery: implemented workflow

```mermaid
flowchart TD
  Q[User request and explicit resource kind] --> I[Intent prompt v1]
  G[Loaded RDF snapshot] --> C[Concepts with recorded matches for this kind]
  C --> I
  I --> L[EURECOM LLM: bounded JSON selection]
  L --> V[Validate IDs, schema and exact request quotations]
  V --> R[Union exact recorded capability matches]
  R --> O[Rank by distinct matched concepts, then canonical ID]
  O --> E[Resources, evidence, candidate status and audit path]
```

```bash
# Explicit live LLM call; uses private ACG_LLM_* settings, not .env.example:
.venv/bin/python pipeline.py discover search --text 'Which tools can search the Web?' --kind MCPTool --top-k 5
# The same request through an actual MCP client/server exchange:
.venv/bin/python pipeline.py discover demo --text 'Which tools can search the Web?' --kind MCPTool --top-k 5 --output reports/discovery/automatic_web_demo.json
```

The first December 16 free-JSON exchange selected only `search/web`. The current
v1.1 saved exchange selects that identifier **and** `retrieve/web content`,
returning `brave_web_search` and `fetch`, their parent servers and recorded
evidence. Brave answers the discovery request; fetching a page is not Web search.
The latter is an overbroad intent selection, despite valid schema/IDs/quotes.
This concrete false positive is preserved, not silently filtered or presented
as verified relevance. The demo does not call either remote resource. Running
the command again creates a new audit and can produce a different selection.

`src/acg/intent.py` reads `prompts/discovery_intent_v1.txt`. Its input consists
only of the request, resource kind and available concept IDs/labels/definitions/
action-object descriptions. Both fixed and legacy concepts are considered; a
fixed-only catalogue would miss the current tool annotations. Native evaluation
further restricts concepts to the executable candidate pool. No resource names,
task solutions, expected values, recorded trajectories or manual intent are
added to the selector's input. Concept names can themselves contain domain words.

The model may select up to eight concepts, with an exact query quotation and
rationale for each, or abstain. Required prerequisite operations can be inferred
from the request. Validation rejects unknown/repeated IDs, extra keys, invalid
quotes and inconsistent abstention; it does not prove semantic relevance.
No fallback silently substitutes manual intent or another method.

Contract v1.1 forces one `record_intent` function call with an enum of allowed IDs
and an explicit object schema. The original free-JSON v1 trial on SkillsBench
was rejected for extra catalogue fields; its audit is preserved. The prompt
file retains its v1-family name, while each manifest records the contract revision
and exact prompt hash. Checks still run locally after the provider response.

Each explicit call writes a timestamped `reports/discovery/intent/` directory:

| Artifact | Purpose |
| --- | --- |
| `request.json`, `prompt.txt` | Exact model payload and versioned prompt |
| `response.json` | Raw provider response, including usage when available |
| `selection.json`, `result.json` | Technically validated intent and recorded resource matches |
| `selector_source.py`, `discovery_source.py` | Code snapshots used for the call |
| `manifest.json` | Graph/request/prompt/code/output hashes, endpoint/model, eligibility, timing, retries and final status |

API keys remain in HTTP headers and are not written to reports. The request and
catalogue are sent to the configured external model; credentials must be set on
the server host. Pure `capabilities`, `find` and `resource` commands remain offline.
Input limits are 4,000 query characters, 256 eligible concepts and 200 KB of input
JSON. Each request allows 4,096 completion tokens and a 90-second HTTP timeout;
only HTTP 429 is retried, at most three attempts with bounded delays. Failures
retain an error manifest and are not interpreted as zero relevant resources.

Matching counts distinct selected concepts; ties use canonical IDs. This is
neither an AND constraint nor a plan guaranteeing that every required operation
is covered. A top-k set can still miss a prerequisite. Scores are not confidence
probabilities. The selector neither creates capabilities nor edits RDF/SQLite.
Provider model aliases and temperature zero do not guarantee deterministic reruns.

## 6. Relation to evaluation

This interface exposes existing KG matches. The evaluation's BM25, tag,
manual-intent and CPU-embedding rankers remain separate. The native adapters also
offer `graph_auto_intent`, using this selector on the same eligible resource pool.
They record selector and actor token usage separately and together. The original
manual-intent runs remain available. A common MCP interface with interchangeable
BM25/tag/embedding/KG backends is still planned. No task-success score follows
from this metadata demonstration; native task checks are separate artifacts.

See the [evaluation workflow](../evaluation/discovery_workflow.md) and
[protocol](../evaluation/benchmark_adaptation.md) for controlled comparisons.
