# LLM capability extraction: detailed workflow

Updated December 10, 2026. This guide describes the implemented code in
[`llm_extraction.py`](../../src/acg/llm_extraction.py). It complements the
[overall workflow](../architecture/workflow.md) and [extraction reference](llm_extraction.md).
Commands are run from the repository root with the project environment active.

## 1. Purpose and current status

The LLM proposes capability categories for Skills using recorded source text and
a fixed vocabulary. It does not create unrestricted capability labels or approve
its own classifications. Every accepted output remains a human-review candidate.

The completed EURECOM pilot covered `azure-cosmos-db-py`: two source chunks,
two technically validated responses and six assertions across three categories.
The excluded-Skill batch is a separate follow-up experiment; it is not a full-corpus live extraction or a semantic accuracy benchmark.
The earlier 252-Skill RDF snapshot combined legacy mappings, lexical rules and
saved pilot results. Follow-up counts are recorded in the current corpus report;
not every annotation comes from an LLM.

## 2. Workflow overview

```mermaid
flowchart TD
  DB[(Canonical SQLite database)] --> S[Select candidate Skills]
  S --> T[Prefer cached SKILL.md; otherwise description]
  T --> C[Split into blocks of 8000 Unicode characters]
  P[Versioned system prompt] --> J[Construct and hash request jobs]
  V[Draft fixed SKOS vocabulary: 20 concepts] --> J
  C --> J
  J --> REQ[reports/llm/requests.jsonl]
  REQ --> API[Explicit live EURECOM call]
  API --> RAW[Preserve raw response and run manifest]
  RAW --> CHECK[Validate JSON, concept IDs, quotes and offsets]
  CHECK --> OK[Save technically validated candidates]
  CHECK --> ERR[Record rejected requests and failures]
  OK --> BUILD[Offline RDF build rechecks prompt, vocabulary and sources]
  BUILD --> CLAIM[Candidate capability assertions with provenance]
  CLAIM --> FILTER[Apply RDF Skill capability filter]
  FILTER --> SHACL[Structural and retained-resource coverage checks]
  SHACL --> REVIEW[Separate human semantic review: pending]
```

The final human-review box is work to perform, not an automatic approval step.

## 3. Step 1 — select inputs from SQLite

Function: `prepare()`.

The code selects `AgentSkill` entities with `in_sample=1` from
`data/acg.sqlite3`, ordered by canonical identifier. With the current `all` policy,
this is the 275-Skill candidate scope, including Skills later excluded from RDF.
It does not restrict extraction to the 269 currently retained RDF Skills.

For each Skill, it selects an available cached full document when present.
Otherwise it uses a paired source description. A Skill without either is skipped.
Names and tags alone are not substituted for source text. There is no source
collection during preparation: missing evidence must be imported separately.

`--limit N` limits Skills in canonical-identifier order, not chunks or failed cases.
It is not a representative sampling strategy or a name selector.

## 4. Step 2 — supply prompt and vocabulary

| Input | File | Role |
| --- | --- | --- |
| Instructions | `prompts/capability_extraction_v1.txt` | Scope, evidence rules, examples, JSON format and abstention |
| Allowed categories | `ontology/capabilities_v1.ttl` | Concept IDs, URIs, labels, definitions and scope notes |
| Source evidence | Canonical database and cached document records | Skill identity, text, URL, revision and content hash |

The vocabulary is a draft modelling proposal; its semantic validation remains
pending. The prompt requires zero to five existing concept IDs per chunk, with
exact supporting quotes. Source text is treated as untrusted data rather than
instructions to execute. The model must distinguish actual supported operations
from negations, hypothetical examples and incidental format mentions.

The separate `config/skill_capability_rules.json` is used by lexical extraction,
not as the LLM prompt. Legacy task mappings are another independent mechanism.

## 5. Step 3 — chunk and prepare requests offline

```bash
source .venv/bin/activate
python pipeline.py extract-capabilities --prepare --limit 5
```

The code splits each input into non-overlapping blocks of at most 8,000 Unicode
characters. This is a character count, not a token count. Boundary-spanning
statements can be missed because chunks have no overlap.

Each request includes:

- Canonical entity identifier and source origin.
- Source URL, optional revision and SHA-256 of the full selected input text.
- Evidence type, text block and absolute chunk offset.
- Allowed concepts and the system prompt.
- A job identifier derived from the serialized messages.

Output: `reports/llm/requests.jsonl`. No endpoint is contacted.
Five Skills can generate more than five jobs. Omit `--limit` to prepare all
candidate Skills with available evidence.

**Side effect:** preparation replaces the latest request file but archives its
immutable content and selection manifest under `reports/llm/preparations/<hash>/`.
It does not replace validated responses or contact the model.

### Targeted preparation

```bash
# Current exclusion report, including description fallback:
python pipeline.py extract-capabilities --prepare --excluded
# An exact, unique name (repeat --name for several Skills):
python pipeline.py extract-capabilities --prepare --name refactoring-code
# Or a canonical identifier using --entity:
python pipeline.py extract-capabilities --prepare --entity urn:acg:metadata:skill/skl_d7ed64abe6a74869ef4b21b0
```

Selectors can be combined as intersections. `--limit` is applied after selection.
Ambiguous names and stale exclusion identifiers are rejected. The excluded batch
prepared on December 9 contained 23 Skills / 24 chunks, with all selected text
available (full bodies or descriptions).

## 6. Step 4 — configure the live endpoint

Private `.env` values are loaded without overwriting existing environment values.
The code uses:

| Variable | Meaning |
| --- | --- |
| `ACG_LLM_ENDPOINT` | HTTPS API base ending in `/v1`, or chat-completions URL |
| `ACG_LLM_MODEL` | Model identifier |
| `ACG_LLM_API_KEY` | Bearer credential; required for EURECOM |
| `ACG_LLM_REASONING_EFFORT` | Optional `low`, `high` or `max` |

The completed pilot used `glm-5.3-flash` with `low` effort. This is a record of
the pilot, not a guarantee of future endpoint availability. Keep credentials out
of demonstrations and Git.

Optional availability diagnostic:

```bash
python pipeline.py extract-capabilities --check
```

This contacts the endpoint to inspect model availability and writes
`reports/llm/connection_check.json`. It does not generate capability annotations.

## 7. Step 5 — execute prepared jobs

```bash
python pipeline.py extract-capabilities --run --api-format openai-chat
```

Function: `extract()`. The implemented adapter sends chat-completion requests
sequentially, using temperature 0, a 4,096-token output budget and a 90-second
request timeout. Effort is sent when configured. Temperature 0 does not guarantee
identical results across server/model changes.

Each live run creates `reports/llm/runs/<timestamp>/` with:

| Artifact | Contents |
| --- | --- |
| `requests.jsonl` | Copy of the submitted jobs |
| `manifest.json` | Endpoint, model, effort, prompt/request hashes and execution settings |
| `raw_responses.jsonl` | Returned API responses and elapsed times |
| `errors.json` | Failure types, available HTTP status and validation errors |
| `validated.jsonl` | Accepted responses, original model values and recorded offset corrections |

Credential values are not serialized into the manifest.

## 8. Step 6 — validate output and locate quotes

Functions: `resolve_quote_offsets()` and `validate_response()`.

The expected top-level JSON fields are `selected`, `suggestions` and
`abstention_reason`. Each selected category must belong to the supplied list,
appear at most once per response, and include a nonempty exact quote.
No more than five selections are accepted per chunk.

The model may omit character positions. Python accepts supplied positions only
when the source substring matches exactly. Otherwise it searches the current
chunk: a uniquely occurring exact quote can receive corrected absolute positions.
A missing quote or an ambiguous repeated quote without valid supplied positions
is rejected. No fuzzy matching or rewritten quote is used. Positions refer to
Unicode characters, not UTF-8 bytes.

The original output and deterministic corrections are retained separately.
Suggestions require evidence but remain suggestions; they never create new
concepts automatically. An empty selection is an abstention, not a catch-all label.

Failed jobs are recorded while later jobs continue. At completion, the current
validated file contains only successful jobs, and a failure causes a nonzero
command result. Partial outputs must therefore be inspected before rebuilding.
A rerun retries missing/failed jobs and skips technically valid successes with
the same input, prompt, endpoint, model, effort and execution settings. Successful
abstentions also count as completed jobs; they are not repeatedly retried by
default. There are no hidden automatic network retries.

**Persistence:** `reports/llm/validated.jsonl` is now an atomically updated active
result pool, merged by job ID after every attempted request. Unrelated prior
results are retained. The same job is replaced only after a new successful result;
a failed forced rerun preserves its earlier valid response. A process lock blocks
concurrent extractors. Timestamped runs keep a `validated_before.jsonl` snapshot.

```bash
# Process at most two new requests, preserving all other results:
python pipeline.py extract-capabilities --run --api-format openai-chat --max-jobs 2
# Continue the same prepared batch; completed compatible jobs are skipped:
python pipeline.py extract-capabilities --run --api-format openai-chat
# Explicitly repeat even compatible successful jobs:
python pipeline.py extract-capabilities --run --api-format openai-chat --force
```

`--max-jobs` limits attempted chunks, not Skills. Changing a model/effort triggers
new calls for matching jobs; prior raw runs remain archived. No last-result reset
is performed on a partial run. The job archive validates historical prompts:
older compatible results remain usable with their original archived prompt, not
by pretending they were produced using today's prompt. Vocabulary/source changes
still cause explicit rejection rather than silent reuse.

Each run includes `outcomes.jsonl` and `skill_outcomes.csv`. Current aggregate
views are `batch_review.csv`, `batch_summary.json` and `suggestions_review.csv`.
Outcomes distinguish classified, partially classified, suggestion-only,
abstained, pending/failed and cached jobs. Suggestions stay pending human review
and never extend SKOS automatically.

## 9. Step 7 — rebuild and project RDF assertions

```bash
python pipeline.py run
```

Function: `apply_results()`, called during capability enrichment.
This command does not call the remote model. It reads saved validated responses
and rechecks the entire artifact against:

1. The archived original prompt and reconstructed job identity.
2. The current allowed vocabulary.
3. The response schema and deterministic offset corrections.
4. The current source identity, hash and chunk contents.

An inconsistency raises an error rather than silently accepting stale evidence.
A changed prompt creates new jobs; archived prompt evidence keeps historical
results interpretable. Changed vocabulary or source content requires explicit
resolution before old results can be reused.

For each selected category the builder emits a `CapabilityAssertion` linking
the Skill, fixed concept and source, with:

- `evidenceText`, source hash, line and start/end offsets.
- `evidenceType = llm_fixed_vocabulary`.
- `llmModel`, request-linked `mappingRule` and inferred assertion method.
- `reviewStatus = candidate_for_human_review`.

The output is `data/processed/agent_capability_graph.ttl`. Legacy and lexical
assertions coexist with LLM assertions. Multiple chunks can produce separate
assertions for the same category, preserving their distinct evidence.
After extraction, the configured filter removes Skills without any supported
assertion from RDF, while retaining their database records and exclusion report.

## 10. Step 8 — inspect, validate and review

To inspect existing pilot results without a new API call:

```bash
python pipeline.py query llm_capability_evidence.rq --name azure-cosmos-db-py
python pipeline.py query cq06_assertion_evidence.rq --name azure-cosmos-db-py
python pipeline.py validate --strict
```

The first command isolates LLM evidence; CQ06 can include other extraction
mechanisms. `reports/capabilities/review.csv` lists the combined annotation queue.
The [pilot report](llm_pilot.md) records the completed run and earlier failures.

Validation has three distinct levels:

| Level | What it establishes | What it does not establish |
| --- | --- | --- |
| Response/source checks | Allowed IDs and exact source evidence | Correct category interpretation |
| SHACL | RDF structure and presence of required annotations | Accuracy or runtime functionality |
| Human semantic review | Judgment of category relevance in full context | Performed automatically by neither of the above |

Follow the [semantic validation protocol](../validation/capability_validation.md) for reviewer
judgments and evaluation. Include excluded Skills when evaluating extraction
recall. No completed human semantic validation is claimed for the pilot.

## Description-only evidence option

`--prepare --name wiki-architect --evidence description` explicitly chooses the
recorded description instead of the full cached body. This creates a separate
hashed job and archived preparation; it does not repair or erase a rejected
body response. Evidence type and source hash remain recorded.

## 11. Operational summary

| Operation | Network | Changes |
| --- | --- | --- |
| `--prepare` | No | Replaces current prepared jobs |
| `--check` | Yes | Updates model-availability diagnostic |
| `--run --api-format openai-chat` | Yes | Creates timestamped run; durably merges successful results and skips compatible completed jobs |
| `pipeline.py run` | No | Rebuilds RDF/reports and executes SHACL using saved evidence |
| Evidence query | No | Reads the existing graph |

For a demo, query saved pilot evidence. For a new experiment, explicitly prepare
and execute jobs, inspect errors and accepted results, then rebuild and review.

## Excluded-Skill experiment

See [completed follow-up](excluded_experiment.md): 17 classified candidates,
4 suggestion-only Skills and 2 abstentions, with rejected quotes and the separate
description fallback documented. No semantic approval is implied.
