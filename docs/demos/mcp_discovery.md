# Capability discovery through MCP

Implemented December 16, 2026 in `src/acg/discovery.py`. The service reads the
existing query RDF once per session and exposes three metadata-discovery tools.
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
SKOS notation such as `spreadsheet-processing`. Matching is exact, with no
automatic hierarchy expansion or natural-language interpretation. Equal matches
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

## 5. Relation to evaluation

This interface exposes existing KG matches. The evaluation's BM25, tag,
manual-intent and CPU-embedding rankers remain separate. A common free-text MCP search tool with
interchangeable backends is still planned. No agent task-success score or native
SkillsBench/MCP-Atlas execution follows from this metadata demonstration.

See the [evaluation workflow](../evaluation/discovery_workflow.md) and
[protocol](../evaluation/benchmark_adaptation.md) for controlled comparisons.
