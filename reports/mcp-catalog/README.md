# MCP Registry and tool inventory evidence

Data and checksums: [MCP Registry tools v1](https://github.com/isaactychique/Agent_Capability_Graph/releases/tag/mcp-registry-tools-v1).
See [run guide, schema and limits](../../docs/data/mcp_catalog.md).

The 2026-12-02 latest-only Registry snapshot retains 80,165 names and all 89,881
source targets. All 802 page checksums match the prior audit. It is not the whole
ecosystem or every historical version. Original registration version and live
server software version are not automatically equated.

All 50,226 eligible anonymous connection identities have
saved observations. Targets with required credentials/configuration remain explicit.
Package declarations are retained but no third-party package was installed or run.
No business tools were invoked. Some anonymous lists may expose fewer tools than
authenticated configurations. Absence of observed tools is not proof of no tools.

27,037 registrations have observed tool declarations.
The latest target-associated table has 399,073 rows, representing
389,639 connection-observation tool objects
before expanding shared endpoints to source targets. Neither is a count of globally
unique tool names or verified capabilities. The 56,311
attempt records include retries and 138 unfinished
attempt markers left by checkpoint interruptions; those are not endpoint failures.

## Tables

| Table | Rows |
| --- | ---: |
| `servers` | 80,165 |
| `packages` | 32,337 |
| `remotes` | 56,796 |
| `targets` | 89,881 |
| `source_pages` | 802 |
| `collection_results` | 89,881 |
| `tools` | 399,073 |
| `attempts` | 56,311 |
| `tool_pages` | 27,104 |
| `server_coverage` | 80,165 |
| `redactions` | 3,285 |
| `package_readiness` | 32,337 |
| `tool_name_statistics` | 194,716 |
| `tool_count_distribution` | 246 |
| `field_completeness` | 5 |

## Latest target states

| State | Targets |
| --- | ---: |
| not_attempted | 32,337 |
| success | 27,322 |
| needs_authentication | 19,324 |
| failed | 9,520 |
| needs_configuration | 1,294 |
| partial | 35 |
| empty_list | 26 |
| unsupported_tools | 23 |

## Validation and publication

22 protocol/export/privacy/recovery/network-boundary tests pass. The runtime output
has 15 relational checks, all passing. The supplementary delivery
report records 361 passed checks covering file hashes, exact CSV/Parquet
serialization, complete target coverage, privacy-pattern consistency and 200 real
source-to-public tool checks. Registry structural checks also pass.

The public export records 3,285 credential-pattern/value redactions
with paths and original-value hashes. Raw source/run caches remain local and are
excluded from the release. Automated masking
is based on declared secret fields and known patterns, not a universal secret detector.
No local credentials were supplied to the collector.

The release bundle contains the public CSV/Parquet tables, manifests,
run metadata, validation and checksums. The manifest's data files are external
assets, not ordinary Git files.
