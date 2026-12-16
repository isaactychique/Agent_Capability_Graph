# MCP Registry and tool declaration delivery

This module turns an existing Registry snapshot into reusable tables and collects
live tool **declarations**, without executing business tools. A Registry entry is
not a verified capability, and a missing tool observation is not proof of no tools.
The standalone collection/export delivery remains separate from graph building.
Since December 16, `src/acg/releases.py` consumes its published release into the
canonical pipeline without recontacting the observed servers.

## Canonical integration — December 16

The `mcp-registry-tools-v1` ZIP is pinned by SHA-256, with per-table verification.
`pipeline.py collect --source sun-releases` downloads/verifies it and synchronizes
the canonical database; `pipeline.py import` reuses the cache offline.
`config/release_integration.json` selects up to 25 additional canonical servers.

Eligibility requires an active/latest registration, at least one complete
successful tools/list observation, and valid named tools with descriptions,
object input schemas and no collector malformed-field flags. Tools from failed
or partial observations are not silently included. Other targets/statuses remain
available in the source cache. The unit is a successful observed view, not all
possible authenticated tool inventories or verified Registry software versions.

Compatible selected-server identities are enriched first. Additional registrations
are ordered by SHA-256 of their names, independent of benchmark task text. The
lot contains 25 additional canonical servers and 446 tool declarations; no reliable
existing-server match was found in this delivery. Repository-only/name-only
cross-source guessing is not introduced. Existing identity rules require an
explicit alias, repository/package evidence or compatible repository/name.
Tools deduplicate by canonical parent and exact tool name; differing observations
remain source records, including target/attempt/page indices and raw JSON.

The graph now has 35 servers and 501 tools. Machine-readable input/output schemas
use `acg:inputSchema` / `acg:outputSchema` with `rdf:JSON`; legacy Zod/prose remains
in `acg:inputSchemaDescription`. Declared Boolean tool annotations are retained.
This import does not assign capabilities: all 446 new tools and their 25 servers
remain unclassified. Structure SHACL passes; coverage therefore fails. Keyword
retrieval can use their descriptions, but capability discovery cannot yet use
them. No business tool was called or server package installed by the import.

Reports: `reports/releases/mcp_import.json`, `delivery_mcp.json`, and
`integration.json`. The recovery ZIP recorded there preserves the previous graph
and SQLite. Old retrieval/native evaluations remain historical artifacts.

## Source scope and time

The reused snapshot was collected on 2026-12-02 from 12:34:37 to 12:45:21 UTC:
802 pages, 80,165 distinct registration names, with `version=latest` and the default
exclusion of deleted records. The saved OpenAPI describes that default; the saved
requests contain no `updated_since` override. This is neither all historical
versions nor the whole MCP ecosystem. Each saved page has a SHA-256, byte count,
request URL, cursor and row count. The page hashes match the previous local audit.
Individual response timestamps were not present in the saved page wrappers; only
the snapshot collection interval is known. Registry publication/update timestamps
are retained in the original response JSON and are not collection timestamps.

The snapshot contains 32,337 package declarations and 56,796 remote declarations.
There are 89,881 source targets, including explicit placeholder targets for 748
registrations that declare neither packages nor remotes. Every registration and
every declared connection/package remains in the denominator.

Live tool observations carry their own start/end and per-page receive timestamps.
A live server's reported software version is preserved in the handshake but is
**not automatically matched** to the Registry software version.

## Setup and stable entry point

The main release importer uses the existing project `.venv` and DuckDB; it does
not need collector execution. For reproducing the standalone collector, its
client-library requirements are separate from Registry-listed server packages.
Use the same project environment with a compatible interpreter:

```bash
.venv/bin/pip install -r src/acg/mcp_catalog/requirements.txt
PYTHONPATH=src .venv/bin/python -m acg.mcp_catalog --help
```

Normalize the **existing** raw pages, `summary.json` and `openapi.json`:

```bash
PYTHONPATH=src .venv/bin/python -m acg.mcp_catalog normalize \
  --snapshot /path/to/registry-snapshot --output /path/to/new-run
```

The output must be new; no source files are modified. Normalization validates page
order, cursor chaining, filters, counts, latest markers, unique names and all target
associations. No Registry API call is made by this command.

Collect public remotes, optionally limiting a pilot to N unobserved connections:

```bash
PYTHONPATH=src .venv/bin/python -m acg.mcp_catalog collect \
  --run /path/to/run --limit 100 --concurrency 16 --timeout 25 --attempts 1
PYTHONPATH=src .venv/bin/python -m acg.mcp_catalog collect \
  --run /path/to/run --concurrency 32 --timeout 30 --attempts 2
```

The second command skips all existing observations by default. To retry selected
result classes explicitly:

```bash
PYTHONPATH=src .venv/bin/python -m acg.mcp_catalog collect \
  --run /path/to/run --retry-status failed --retry-status partial \
  --concurrency 16 --timeout 60 --attempts 2
```

`attempts/` retains attempt records; before network activity, a durable unfinished
marker is written and replaced by the completed result. `observations/` atomically stores the latest
observation for each connection. A retry can replace a previous latest result
(including with failure), while the earlier raw pages remain in attempt history.
A file lock rejects concurrent collectors on the same run directory. `--limit` selects
lexically ordered connection hashes, not a representative random sample.

After collection stops, export into a new directory:

```bash
PYTHONPATH=src .venv/bin/python -m acg.mcp_catalog export \
  --run /path/to/run --output /path/to/new-export
PYTHONPATH=src .venv/bin/python -m unittest discover \
  -s tests -p test_mcp_catalog.py -v
```

Export takes a shared run lock and refuses to publish while a collector holds the
write lock. Only a stopped-run export should be published. `collection_runs.json` records run configuration, client versions and collector code
hashes. Earlier pilot/checkpoint records are explicitly identified; their legacy
attempts may have no run ID. `summary.json` explicitly gives
observed versus eligible connection counts regardless of a pilot completion file.

## Collection policy

The official Python MCP client supports initialization, initialized notification,
Streamable HTTP, legacy SSE and `tools/list` pagination. JSON and SSE responses are
accepted. Empty client capabilities do not offer local roots, model sampling or
interactive elicitation. A request guard allows only initialization, initialized
notification, `tools/list`, ping and JSON-RPC responses; it rejects business calls.

Only public HTTP(S) remote declarations without templates, embedded URL credentials
or explicitly required header configuration are eligible. Optional or unspecified
header requirements are probed anonymously without sending declared header values.
An anonymous tool list can differ from an authenticated/configured view; completeness
only describes the observed cursor chain, not every possible authorization scope. The
collector never sources credentials, proxies or configuration from the user's
environment. HTTP clients use `trust_env=False` and no authentication provider.
DNS addresses are checked and the numeric public address is pinned for the TCP
connection while preserving the original hostname for TLS verification. The SDK
restricts redirects to its same-origin transport policy. This is not a general
purpose untrusted-code execution environment; no server code is downloaded or run.

Limits: at most 128 concurrent connections, one observation per host at a time with
at least a one-second gap between observations, bounded per-target time, at most
100 tool-list pages, 8 MiB per HTTP response stream and 16 MiB of accumulated tool
page payloads. Limits produce failed/partial records, not silent truncation.
For legacy SSE the response-stream byte cap applies to the whole SSE connection.
Repeated/invalid cursors and duplicate/malformed tool declarations are flagged.

Automatic retries are bounded and apply to timeout, HTTP 5xx and rate limiting.
Numeric `Retry-After` values up to 60 seconds are respected; longer or unparseable
values defer the connection rather than retrying early. Explicit later retries
are operator-controlled. HTTP 403 is recorded as access denied, not assumed to be
an authentication requirement. HTTP 401 is recorded as authentication required.
No OAuth login, credential guessing or access-control bypass is performed.

Identical eligible `(transport, URL)` connections share an observation to reduce
repeat traffic. Each source target retains its own association and tool identity.
This reuse asserts only that those declarations specify the same connection;
it does not prove equal software versions or capabilities across registrations.

## Package path

Package declarations are retained and inspected, but **not installed or started**
in this delivery. `package_readiness` records package type, declared version,
runtime hint, argument declarations and required/secret environment-variable names.
No package entry is dropped or labeled as having no tools.

Package execution is outside this collector’s supported scope. No package-derived
live tool inventory is included; runtime, environment and argument declarations
remain available in the package tables.

## Data dictionary and identity

Every table has CSV and Parquet forms. Prefer Parquet for typed reading. CSV JSON
columns contain quoted JSON and can include newlines; use a CSV parser.

| Table | Identity and content |
| --- | --- |
| `servers` | `server_id` hashes `(name, registry_version)`; status, latest marker, description/title/repository, package/remote counts, source page and zero-based row, full `raw_response_json`. |
| `packages` | `target_id` joins targets; server, zero-based package index, registry type, identifier, declared package version, transport and `raw_package_json`. |
| `remotes` | `target_id` joins targets; server, zero-based remote index, transport, URL and `raw_remote_json`. |
| `targets` | One row per declared package/remote, plus no-connection placeholders; `target_id` hashes `(server_id, source_kind, source_index)`. Includes Registry name/version, `connection_id` for eligible remotes, and initial status/reason. |
| `collection_results` | Exactly one row per target, even if unattempted; latest attempt, status/reason, method/times, page/tool counts, pagination completeness and `registry_software_version_verified=false`. |
| `attempts` | Unique `attempt_id`; connection identity, start/end times, transport, status/reason, error class names, HTTP status list, handshake JSON, pages/tools observed, retry/cleanup metadata. Session IDs, auth headers and full exception strings are not logged. |
| `tool_pages` | Unique `(attempt_id,page_index)`; requested and returned cursors, receive time and `raw_result_json`. All attempts are retained, not just latest success. |
| `tools` | Latest-observation declarations expanded to source targets. `tool_id` hashes `(target_id, attempt_id, page_index, tool_index)`; source server/name/version, method/time, name, description, input/output schemas, annotations, complete `raw_tool_json`, malformed-field flags, pagination and version-match status. Tool names are never cross-server keys. |
| `server_coverage` | One row per server with source counts, tools observed, failure/configuration/unattempted counts. `no_tools_observed_not_proof_of_absence` explicitly avoids a false negative capability claim. |
| `package_readiness` | One row per package target: runtime description, whether version is declared (not verified), argument and environment declarations, execution status and reason. |
| `source_pages` | Original page filename, request URL, cursor, row count, byte count and SHA-256. |
| `tool_name_statistics` | Statistical grouping by observed tool name: declaration rows, registrations, connections and distinct public objects. A grouped name is not an identity or capability equivalence. |
| `tool_count_distribution` | Number of targets for each `(status, observed tool count)` combination. |
| `field_completeness` | Total, present, non-null and basic-type-valid counts for name, description, input/output schemas and annotations; unit is target-associated tool rows. This is not JSON Schema semantic validation. |
| `redactions` | Table/row/column/JSON path plus original-value SHA-256 for credential literals removed from public representations. No original secret is included. |

IDs are scoped to this frozen Registry snapshot. When combining different snapshots,
include the snapshot manifest/hash in the outer key. Names are unique only in the
validated latest-only input, not a universal identity across snapshots or versions.

Source and tool JSON columns preserve complete structured objects, including extra
fields and explicit nulls, except explicitly journaled credential redactions. This
is structural JSON preservation, not byte-for-byte HTTP response preservation.
Unredacted original pages and connection observations stay in the local source/run
cache; do not publish those private caches without review. The public redaction
journal retains paths and hashes for tracing. Schema property definitions named
`token`/`password` remain intact; literal credential values are removed. A source
schema or description is a declaration and must not be executed as an instruction.

## Status meanings

| Status | Meaning |
| --- | --- |
| `success` | At least one valid tool name was observed and the tool-list cursor chain completed. |
| `empty_list` | The initialized endpoint returned a complete empty list for this observation. |
| `unsupported_tools` | Tools capability was not advertised, or tools/list returned method-not-found after initialization. |
| `needs_authentication` | Explicitly required credential header, embedded URL credential, or observed HTTP 401. |
| `needs_configuration` | Template/invalid/private endpoint, missing non-auth headers or no declared connection. |
| `failed` | Connection, HTTP, protocol or resource-limit failure; inspect reason. |
| `partial` | Received pages with incomplete pagination, malformed/duplicate tools, or applicable limits/errors. Raw received evidence is retained. |
| `not_attempted` | No observation yet, or package execution is not authorized. |

Tool objects may still be retained with non-success statuses. Always inspect the
status and pagination flag. Statistics distinguish target-associated tool rows
from actual connection attempts; sharing an endpoint can repeat the same observed
tool under multiple target identities. Do not sum those rows as unique ecosystem
tools. A complete list at one time is not runtime capability verification.

## Read and trace

```python
import duckdb
con = duckdb.connect()
folder = '/path/to/export'
print(con.execute('''
 SELECT status, reason, count(*) AS targets
 FROM read_parquet(?) GROUP BY ALL ORDER BY targets DESC
''', [folder + '/collection_results.parquet']).fetchall())
print(con.execute('''
 SELECT t.registry_name,t.tool_name,t.description,t.input_schema_json,
        t.output_schema_json,t.annotations_json,r.status,r.pagination_complete
 FROM read_parquet(?) t JOIN read_parquet(?) r USING(target_id)
 ORDER BY t.registry_name,t.tool_name LIMIT 20
''', [folder + '/tools.parquet', folder + '/collection_results.parquet']).fetchall())
```

Trace `tool.target_id → targets → remotes/packages`, then
`tool.attempt_id → attempts/tool_pages`. Trace the Registry entry via
`server_id → servers.source_page/source_row → source_pages.sha256`.
Raw tool fields remain in `raw_tool_json`; handshake details are in `handshake_json`.

## Download and verify

Download the CSV/Parquet bundle and its SHA-256 checksum from the
[MCP Registry tools v1 release](https://github.com/isaactychique/Agent_Capability_Graph/releases/tag/mcp-registry-tools-v1).

```bash
shasum -a 256 -c mcp-registry-tools-v1.zip.sha256
unzip mcp-registry-tools-v1.zip
cd mcp-registry-tools-v1
shasum -a 256 -c SHA256SUMS
```

Git contains the collector, data dictionary, tests and summary evidence. The release
contains the sanitized data tables, collection metadata, manifests and checksums.
Unredacted source and run caches are excluded from the release.

## Protocol references

- [MCP lifecycle](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle)
- [MCP transports](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports)
- [Tool listing and pagination](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)

The file-lock implementation supports macOS/Linux (POSIX).
Client library versions are pinned in the module requirements. Tests use explicitly
synthetic fixtures; observed production values are stored separately in data tables.
