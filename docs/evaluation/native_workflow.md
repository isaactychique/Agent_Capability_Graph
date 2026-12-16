# Native-task execution pilots

Updated December 16, 2026. These adapters execute pinned public tasks with real
resources and automatic checks. They extend the [local discovery evaluation](discovery_workflow.md).
They are adapted task experiments, not official BenchFlow/MCP-Atlas leaderboard runs.

## Setup and public assets

Use the existing project environment and an accessible Docker daemon:

```bash
.venv/bin/python -m pip install -r requirements-native.txt
.venv/bin/python pipeline.py evaluate native-prepare --framework skillsbench
.venv/bin/python pipeline.py evaluate native-prepare --framework mcp-atlas
```

Preparation downloads source files only. Sources are cached under ignored
`data/evaluation/native/upstreams/`; source URLs, licenses/revisions and checksums
are retained under `reports/evaluation/native/deliveries/`. Do not interpret
prepared assets as execution results.

| Source | Pinned revision / selection |
| --- | --- |
| SkillsBench repository | `c4fd665ad7221c9071263668fd77adf6ad3703d7`, `offer-letter-generator` |
| MCP-Atlas repository | `a0b3c97962e5b5e5b5dd7c519cdd699e9804ac16` |
| MCP-Atlas dataset | `8c563b55d7c967755f474299848049834d624617`, 500 public tasks, declared CC-BY-4.0 |
| MCP-Atlas pilot task | `686d2c79e1db37ea23ddda26`, find the initial commit/date of a local snake-game repository |

The actor uses existing private `ACG_LLM_*` settings. Keys stay in host HTTP
headers, outside containers and reports. The request budget is eight turns and
at most 16 tool calls per condition by default, temperature 0 and 4,096 maximum
completion tokens per response. HTTP 429 retries are bounded and logged. A
remaining provider/environment error has `task_success=null`, not a failed answer.

## 1. SkillsBench: Word offer letter

```bash
.venv/bin/python pipeline.py evaluate native-reference --framework skillsbench
.venv/bin/python pipeline.py evaluate native-run --framework skillsbench --max-turns 8
```

The original task asks the agent to fill a Word template from JSON, including
split placeholders, nested tables, headers/footers and relocation conditions.
Eight source files are downloaded. The original oracle and verifier Python are
preserved byte-for-byte; the oracle passes all **18 checks**.

The adapter builds the original Ubuntu task image with pytest 8.4.1 preinstalled.
It invokes the unchanged Python checks directly instead of executing the upstream
apt/curl/uv shell wrapper. Agent conditions run in fresh containers with network
disabled and only task inputs plus selected packages. Verification runs in a
separate fresh container with the original inputs and the output document only.
No project directory, Docker socket or model key is mounted into the task.

Candidate eligibility is restricted to curated Skill archives whose complete
file inventory is available locally. This is a smaller native-executable track,
not an evaluation over all 275 Skills. The manifest freezes eligible IDs, archive
hashes, source revisions, image ID, retrieval settings and context presentation.

| Condition | Agent resources |
| --- | --- |
| `none` | Terminal and task libraries; no Skill context |
| `bm25` / `declared_tags` / `graph_manual_intent` / `embedding_cosine` | Top-one eligible Skill with positive score; an empty ranking supplies no Skill |
| `graph_auto_intent` | The original task is mapped to existing capabilities by the LLM, then the top-one exact-match Skill is supplied |
| `upstream_skill` | SkillsBench's own task-specific bundled docx instructions, as a positive resource control |

Selected `SKILL.md` text is supplied as user task context and the complete package
is copied under `/skills`. Actor instructions/tool schema/budget remain fixed.
The local Anthropic docx Skill and the bundled SkillsBench docx Skill are different
versions; their names do not establish identity. The positive control is explicitly
separate. KG retrieval uses a manual document-processing intent, not evaluated
natural-language query generation. Tags are sparse and may return no package.

Artifacts per condition include the conversation/tool results, usage, output
DOCX, verifier log/XML and a result JSON. `summary.csv` reports binary task success;
passing 17 of 18 checks is not full task success. Individual check counts must not
be presented as a task-level accuracy estimate.

## 2. MCP-Atlas: actual filesystem and git servers

```bash
.venv/bin/python pipeline.py evaluate native-reference --framework mcp-atlas
.venv/bin/python pipeline.py evaluate native-run --framework mcp-atlas --max-turns 8
```

The public Parquet contains 500 tasks. Six recorded solution paths use only
local filesystem/git/memory/fetch servers. The selected initial-commit task uses
filesystem and git. Its fixture URL and HEAD come from the upstream pinned
`git_submodule_info.csv`; the expected commit and timestamp come from its two
published answer claims. They are not inserted into the actor prompt.

A small Docker image installs the upstream pinned filesystem/git server versions
and clones the fixture at its recorded HEAD. The reference checks both published
values and initializes the actual MCP servers, exposing 26 live tool schemas.
The actor invokes selected tools through official SDK stdio sessions.

The candidate track is the exact parent-server/tool-name intersection between
the frozen local metadata and these live interfaces. This validates interface
availability but does not assert that the original metadata source revisions
are identical to the native runtime version. Live schemas and source hashes are
recorded. The local-only pool differs from the original `ENABLED_TOOLS` distractor
set; it is an adapted pilot scope.

The original four rankers and the additional `graph_auto_intent` condition select
at most five tools. `none` is a no-tool control;
`reference_tools` supplies the published trajectory's tools as a resource control.
That trajectory is one recorded solution path, not an exhaustive relevance label
set. KG intent is manually specified as directory listing and Git-history reading.
That manual decomposition is used only by `graph_manual_intent`; automatic intent
receives the original prompt and available concepts from the eligible pool.

An output-format instruction requests JSON with `commit` and ISO-8601 `date`.
The checker compares the commit and the timezone-normalized timestamp against
the two published values. It reports claim coverage and requires both for task
success. This deterministic checker replaces the upstream LLM-as-judge for this
one task; it is not the native global Atlas coverage score. The mini-image also
differs from Atlas's full server environment, as recorded in the manifest.

The `full_catalog` control supplies all 24 locally eligible interfaces without
retrieval. It was added after the initial six-condition pilot and is reported
separately as a post-hoc control. Future default MCP runs include it. `none` is
a zero-tool sanity control, not the full-catalog no-retrieval baseline.

## 3. Find results and interpret them

Open `reports/evaluation/native/current.json` for reference and actor-run folders.
Run `.venv/bin/python pipeline.py evaluate native-status` to display saved
outcomes and refresh `summary.csv`/`.json` without invoking the actor again.
Each actor run contains `manifest.json`, `results.json`, `summary.csv` and one
subdirectory per condition. Image identities, source fixtures, selected resources,
model responses, tool outputs and usage support result inspection.
`retrieval_rankings.csv` records the four methods' eligible-candidate scores;
existing pilot files were replayed offline from frozen text and saved vectors,
with recorded selections checked and `retrieval_replay.json` marking that origin.
Runner/baseline source snapshots preserve the actual code for inspection.

Only one task per framework and one trial per condition are covered. Outcomes
cannot establish broad retrieval superiority. When methods select the same
resource, differences in actor outcomes cannot be attributed to retrieval alone.
Model variability, limited tool budgets, missing runtime dependencies and generic
versus task-specific Skill instructions require separate failure analysis.

The first SkillsBench trial before explicit Skill-context injection was interrupted
by HTTP 429; its results are retained separately. The later uniform-context matrix
is the comparison to present. Completed conditions remain separate from any
environment errors. These task verifiers are external evaluation checks; the
project's unit regression suite was not rerun or expanded for this work.

### First observed outcomes

SkillsBench's main matrix is `skillsbench/runs/20261216T131628984230Z/` under
`reports/evaluation/native/`. Ten complete local packages were eligible; BM25,
KG and embeddings all selected the same local docx Skill. None of those agent
conditions fully passed within eight turns. The task-specific upstream Skill
passed all 18 checks. Remaining header placeholders explain the 17/18 results;
the BM25 actor output also missed several split/nested-table fields (10/18).
The same selected resource produced different actor traces, so this cannot rank
the three retrieval methods by efficacy or show that the local Skill is incapable.

The MCP main matrix is `mcp-atlas/runs/20261216T132324598198Z/`. KG with manual
intent and reference tools both returned the two expected values. BM25 omitted
Git-history access; embeddings selected Git tools but no filesystem locator.
Neither completed the task. Tags returned no tools. The separate full-catalog
control in `mcp-atlas/runs/20261216T132606347132Z/` also succeeded. KG supplied
five tool schemas versus 24 for the full catalog; observed prompt-token totals
were 6,565 versus 18,245 in these individual runs. This is an observation, not
a general cost or superiority claim, and the KG received a manual task intent.

## 4. Automatic-intent development condition

```bash
# Explicit live selector + bounded actor; no manual annotation campaign:
.venv/bin/python pipeline.py evaluate native-run --framework mcp-atlas --condition graph_auto_intent --max-turns 8
.venv/bin/python pipeline.py evaluate native-run --framework skillsbench --condition graph_auto_intent --max-turns 8
.venv/bin/python pipeline.py evaluate native-status
```

Future default matrices include `graph_auto_intent` as a separate condition.
The selector receives only the original task and concepts recorded on the native
eligible resources. Frozen candidate capability IDs must match the loaded graph;
stale associations are rejected. No expected values, recorded trajectory, manual
decomposition or relevance labels enter the selector. Known benchmark tasks
already informed development; this is not a held-out evaluation or a guarantee
against possible upstream model training exposure.

The [MCP guide](../demos/mcp_discovery.md#5-natural-language-discovery-implemented-workflow)
details the intent contract and audit artifacts. Retrieval ranks by the number
of distinct selected concepts, with canonical-ID ties. It is a union ranking,
not an AND constraint or an automatic coverage planner. The native adapters
continue to execute selected resources directly; they reuse the same selector
and matching policy as MCP search, without routing the benchmark through the
discovery stdio server. The separate Web demo exercises that protocol path.

`current.json` keeps `*-automatic-intent` pointers separate from the original
actor matrices. Result JSON records `intent.usage`, actor `usage`, and
`total_usage_including_intent`; the consolidated CSV distinguishes selector,
actor and total prompt tokens. Compare total usage, not actor-only totals, when
discussing the automatic method. Selector latency and retries are recorded in
its audit. A selector schema/provider failure is `intent_error` with
`task_success=null`; an abstention is a valid empty selection, followed by a
bounded actor condition. Neither changes RDF candidate status.

The first automatic MCP run selected filesystem search, directory listing and
Git-history reading, supplied five interfaces and passed both task checks.
Actor prompt tokens were 6,675, plus 1,358 for intent selection (8,033 total).
The first SkillsBench intent response copied catalogue fields into the selection
instead of supplying the required query quotes/rationales; it was rejected before
actor execution. Its raw response and error manifest remain available. Contract
v1.1 forces one `record_intent` call with a catalogue-enumerated schema and still
validates it locally. Earlier successful free-JSON calls retain their v1 hashes.
No invalid response is silently repaired or treated as a failed task.

Current v1.1 outcomes (December 16):

| Framework | Retrieval and actor outcome | Selector / actor / total prompt tokens |
| --- | --- | --- |
| MCP-Atlas | Five tools supplied; both commit/date checks pass | 1,943 / 5,503 / 7,446 |
| SkillsBench | Local `docx` selected; eight-turn limit, no final output DOCX | 2,680 / 25,784 / 28,464 |

The current MCP run is
`mcp-atlas/runs/20261216T181655589192Z/`; the Word run is
`skillsbench/runs/20261216T181541471027Z/`, both under
`reports/evaluation/native/`. The Word actor attempted the Skill's helper script,
which required unavailable `defusedxml`; installation failed in the intentionally
offline container. It then pursued a standard-library alternative but never
saved the required final artifact before the budget expired. The fresh verifier
reports 18 setup errors because the document is missing, not 18 incorrect
placeholder values. Selecting a relevant package is not sufficient for execution.
Its dependency/runtime gap is separate from the earlier invalid selector schema.

The original v1 MCP success and schema-rejected Word attempt remain indexed as
`mcp-atlas-automatic-intent-v1` and `skillsbench-automatic-intent-schema-error`.
They are development history, not independent trials of the current contract.
The rejected attempt's provider usage remains in its selector audit; a blank
cost in the consolidated table means unavailable there, not a free model call.
No image/dependency change was introduced merely to make the new condition pass;
future dependency provisioning must be versioned and applied across conditions.
