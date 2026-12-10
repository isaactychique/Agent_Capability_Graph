# Fixed-vocabulary LLM extraction

Status: **first live EURECOM pilot succeeded on December 3, 2026**. Two
responses for one Skill produced six source-validated candidate assertions across
three fixed concepts. See [pilot report](llm_pilot.md) for all attempts, evidence
and limitations. Earlier empty model listings and HTTP 503 checks are historical.
The original exploratory ChatGPT prompt remains unavailable; the live prompt is
a separately versioned, hashed artifact.

## Vocabulary and clustering

`ontology/capabilities_v1.ttl` defines a draft scheme with 20 selectable SKOS
concepts, English labels, definitions and scope notes. Its scope is software-agent
information retrieval, files/documents, development, cloud/data operations and
supporting tasks. Its provisional URIs remain local URNs until the public
namespace migration; the w3id prefix is not registered yet.

`config/capability_clusters_v1.json` proposes lexical groupings of detailed task
labels. Run `pipeline.py vocabulary` to regenerate `reports/vocabulary/`.
The 154 legacy detailed concepts yield 113 single-match candidates, 23 ambiguous
and 18 unresolved. These are not completed human-reviewed clusters. The meeting
record's 149 concepts refer to an earlier snapshot. Every current concept is
included in the correspondence table, including unresolved cases.

The 20-concept scheme is a proposed v1 for joint approval with Lin, not a final
consensus. Detailed legacy tasks remain in the graph to preserve their evidence
and allow comparison. LLM selections use only the fixed list. Suggestions are
stored separately and never mint a new capability automatically. New fixed-v1
assertions can coexist with legacy assertions during this transition; the complete
KG is therefore not claimed to contain only 20 capability nodes.

The scheme uses `skos:ConceptScheme`, `skos:Concept`, `skos:inScheme`, labels,
definitions and scope notes as described in the
[W3C SKOS Reference](https://www.w3.org/TR/skos-reference/). No semantic equivalence
between fine-grained tasks and broad categories is asserted from a lexical match.

## Prepare the prompt and inputs offline

```bash
.venv/bin/python pipeline.py vocabulary
.venv/bin/python pipeline.py extract-capabilities --prepare --limit 5
```

Remove `--limit` to prepare all selected Skills. Full bodies are preferred;
descriptions are a fallback. Inputs come from the canonical database. Documents
are chunked into non-overlapping 8,000-character blocks; boundary-spanning evidence
can be missed. Each job records the prompt, vocabulary, identity, source, revision,
document hash and absolute chunk offset. A job ID hashes its complete messages.
The earlier offline example prepared 8 requests for 5 Skills. The latest pilot
prepared 2 requests for 1 Skill and obtained 2 technically validated live responses.

Prompt: `prompts/capability_extraction_v1.txt`.
Requests: `reports/llm/requests.jsonl`. Source instructions are treated as data.
The response must contain selected IDs, exact quotes and optional proposed offsets, an optional
suggestion list, and an abstention reason. Unknown IDs, repeated IDs and invalid JSON are rejected. Quote offsets are
resolved only by exact, unambiguous matching and rechecked before RDF application. Provenance validity does not prove
that the selected category is semantically correct.

## Live execution — requires endpoint confirmation

Only the explicit `openai-chat` adapter is implemented. If EURECOM exposes a
different protocol, add its adapter after obtaining its contract. Do not infer
compatibility from the endpoint name. Once compatibility has been confirmed,
set these variables in the local shell, using the actual endpoint/model:

- `ACG_LLM_ENDPOINT`: HTTPS API base ending in `/v1`, or full chat-completions URL. The adapter appends `/chat/completions` to the base.
- `ACG_LLM_MODEL`: exact available model name.
- `ACG_LLM_API_KEY`: optional bearer credential; never commit or paste it in chat.

```bash
.venv/bin/python pipeline.py extract-capabilities --run --api-format openai-chat
.venv/bin/python pipeline.py run
```

`pipeline.py run` alone does not call a remote model. It consumes validated saved
responses when present. Extraction must be requested explicitly. Temperature is
set to zero; this is not a guarantee of reproducibility across server/model changes.

Saved artifacts include request inputs, raw responses, validated selections and
error types under timestamped `reports/llm/runs/`. `validated.jsonl` is the latest
run consumed by the builder. Credentials are not stored in those artifacts.
Failures are reported and partial results are explicit; an empty selection is
abstention, not a new catch-all category.

The builder rechecks current vocabulary, prompt/job identity, source hash and
quote offsets against SQLite before applying a saved response. It emits only
candidate assertions with the fixed SKOS concept, recorded model, source and
location. SHACL checks scheme membership. `perform / <category label>` denotes
a coarse fixed-v1 category; legacy action/object tasks retain their original scope.
Suggestions require joint manual review before any vocabulary version change.

## December evaluation plan

Freeze a corpus snapshot, task-oriented query list and manually judged expected
resource sets before tuning. Compare KG retrieval with keyword, source-tag and
embedding baselines on the same candidate corpus. Missing source tags are missing
features, not negative relevance labels. Use a development/test split and freeze
embedding model, normalization, ranking and tie handling.

Report precision, recall, precision@k, recall@k and hit@k with explicit denominators;
clarify whether "top-k accuracy" means at least one relevant answer in the top k.
Do not conflate query executability or SHACL conformity with retrieval quality.
Inspect failures due to missing documents, insufficient evidence, overly broad
categories, lexical ambiguity and ranking. No baseline comparison scores have
been measured yet; the existing small extraction worksheet is not a retrieval
benchmark or a representative accuracy estimate.

## Separate contract preserved after the merge

Lin's `src/acg/capability_prompt.py` reads
`prompts/capability_extraction_description_v1.txt`. It expects description-only
inputs and returns `assignments` with concept URIs, unlike the active pipeline's
`selected` IDs and document offsets. Its HTTPS-only vocabulary loader does not
yet accept the draft scheme's URNs. It is an independent offline proposal for
review, not the adapter invoked by `pipeline.py extract-capabilities`.
See [handoff](../lin/capability_extraction.md). No live EURECOM execution is implied
by the presence of either contract.

## EURECOM pilot configuration

The server details below come from Thibault's supplied message, not an observed
successful API call. `.env.example` contains configuration names only; the CLI
loads `.env` from the project root for live extraction. Exported environment
variables take precedence; `.env.example` is never loaded. Only simple key/value
settings are read, without executing shell commands.

```bash
export ACG_LLM_ENDPOINT='https://llm.tools.eurecom.fr/v1'
export ACG_LLM_MODEL='glm-5.3-flash'
read -rs -p 'New EURECOM API key: ' ACG_LLM_API_KEY
export ACG_LLM_API_KEY
printf '\n'
.venv/bin/python pipeline.py extract-capabilities --prepare --limit 1
.venv/bin/python pipeline.py extract-capabilities --run --api-format openai-chat
```

A key previously placed in source code has been removed. Revoke that key and
use a newly generated key in the shell; do not reuse it for the pilot.
EURECOM announced low/high/max reasoning variants. The optional
`ACG_LLM_REASONING_EFFORT` is sent as `reasoning_effort` when explicitly set;
this parameter spelling has not yet been confirmed against the deployment.
Leave it unset initially to use the server default rather than assume support.

The adapter records endpoint, model, optional effort, request hash, prompt hash
and timestamp in each run's `manifest.json`, without credentials. Empty final
content and incomplete completions are rejected. Raw responses may include
reasoning output and are stored locally for inspection. No live result is claimed
until the run completes and the response/evidence checks pass. Inspect errors
and classifications before rebuilding RDF with any saved candidates.

## Connection diagnostic

The key is stored in the ignored local `.env`, not `.env.example`. Before student-group activation, the checked
endpoint returned an empty `/v1/models` list and HTTP 503 for a bounded diagnostic
chat request to `glm-5.3-flash`. No capability-extraction artifacts were generated.
These results do not distinguish student-group access from backend/model
availability; confirm both with the EURECOM administrator before extraction.

## Reproducible availability check

```bash
.venv/bin/python pipeline.py extract-capabilities --check
```

This reads the same private configuration as extraction, issues only GET /models,
and writes `reports/llm/connection_check.json`. It performs no text generation and
changes no RDF or validated-extraction artifact. Exit 0 means the configured model
is listed; exit 1 means it is not (or discovery failed). A model listing alone does
not prove that completions will succeed. A prior completion diagnostic is retained
separately instead of being presented as a fresh completion check.

## Pilot update: deterministic quote positions

`resolve_quote_offsets` accepts only exact source text. It derives positions for
unique quotes and rejects an ambiguous quote unless its supplied offsets already
match exactly. The original `model_response`, normalized `response` and all
`offset_resolution` entries are saved. The builder replays the resolution and
checks the original source again. Six such resolutions were recorded in the
successful pilot; incorrect model offsets were not silently treated as valid.
The live request now has `max_tokens=4096`; the pilot sends reasoning effort low.

Detailed step-by-step guide: [LLM workflow](llm_workflow.md).

## Durable extraction and excluded-Skill follow-up (December 10)

The earlier description of a latest-run result file is superseded: validated
responses are merged by job ID and checkpointed after every job, with a pre-run
snapshot and timestamped raw evidence. Historical results are validated using
their archived original prompts. Compatible completed jobs are skipped on rerun;
failed or missing jobs are retried. See the [detailed workflow](llm_workflow.md).

```bash
python pipeline.py extract-capabilities --prepare --excluded
python pipeline.py extract-capabilities --run --api-format openai-chat --max-jobs 2
python pipeline.py extract-capabilities --run --api-format openai-chat
```

Use `--name` or `--entity` with `--prepare` for a targeted selection. Review
`reports/llm/batch_review.csv` and `suggestions_review.csv` before interpreting
classifications. A classified outcome is a model proposal, not human approval.
