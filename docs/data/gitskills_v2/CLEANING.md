# How a declaration becomes a search label

Each final label is materialized in `content_keywords.keyword`. These rules describe the build. They do not require a separate lookup during import.

## 1. Select the right evidence

Resolve field names case-insensitively after removing spaces, underscores and hyphens. Keep the actual spelling and the scope. A field named `metadata.clawdbot.tags` at the top level is a literal dotted key. Its source path starts with `top.`. Do not recover keys by splitting display paths. Use `file_sha, scope, field` and `member_path`.

* Direct terms include singular and plural tag, keyword and topic fields, plus `x-tags`, `skills_tags`, `metadata.clawdbot.tags` and `shareable-skills.tags`. Selected language maps and explicit name, label, items and concepts leaves are supported.
* Look one provider level deeper for explicit `tags`, `keywords` and `topics`, including `metadata.hermes.tags` and `metadata.openclaw.keywords`. Inspect eligible mapping children in the metadata scope and a bounded set of provider and catalog objects at the top level. Do not process the top-level `metadata` container again. Schema, permission, filter, example and negative namespaces have guards. Matching, activation and routing contexts have separate rules. This is a bounded extraction, not arbitrary recursion over every string.
* Classifications include categories, domains, platforms, tools, technology, techniques, framework names, document types, labels and specialized tag fields. Technical names, languages, skill aliases and structured graph identifiers preserve spelling after basic trimming and width handling. EDAM identifiers must match the expected URI shape. Routing categories remain distinct.
* Keep trigger conditions, intent and usage text separate. Preserve ordinary sentence punctuation and casing. Explicit trigger-keyword lists may be segmented. Exclusion fields and recognized negative children get `role = 'negative'`. Free-text statements can still contain negation.
* Keep declared capabilities, actions, task descriptions and short descriptions as evidence. Most prose stays intact. Short capability labels can use word normalization. Ignore configuration booleans as capability assertions. Keep schema, input, output and example references keyed to the source. Descriptions remain accessible through `contents.parquet`.

## 2. Recover the declared structure

1. Read the stored JSON without evaluating its content. Preserve the source type, encoding and checksum. Only string members are eligible for labels. In typed lists, accept string items and flag the rest. Do not turn booleans, dates or numbers into keywords.
2. Recover a string-encoded JSON array first. For flat bracket lists such as `[aws, iam, security]`, unwrap one matched pair only when there is a delimiter and no nested bracket structure. Keep malformed arrays and object-like text out of the keyword table. Recognize multi-line lists only when every nonempty line starts with a bullet.
3. Split direct list members on `,`, `，` and `、`. Also recognize repeated pipes in simple lists with at least two pipes and no path or bracket structure. Do not use whitespace as a list boundary. Retain semicolons, including `TL;DR`. This is a lexical rule, not a quoted CSV or natural-language parser.
4. A special source defect stores the name as a first word followed by hyphen-prefixed fragments. Rejoin only an all-string list with one alphanumeric head, exclusively hyphen-prefixed alphanumeric tails, and an exact match to the name on the same content. Never look up other contents by name. Flag the result `exact_name_join` and retain the original declaration. Unsupported suffix fragments stay outside the main table.

## 3. Standardize the term itself

Use Unicode NFC and selective full-width ASCII folding. Remove BOM, zero-width space and soft hyphen, convert hyphen and nonbreaking hyphen variants, collapse whitespace, remove balanced surrounding quotes, then case-fold. A single terminal period on a long word or phrase may be removed. `base` records the cleaned form before that step, separator rewriting and exact form rules.

A standalone sequence of letter or digit tokens joined by ordinary hyphens, underscores or spaces becomes a single space-separated label. Require the complete expression to fit. Protect numeric suffixes, common language codes, versioned products, technical identifiers and strings with other punctuation. Protect double underscores. Periods, plus signs, hashes and slashes retain meaning.

| Input pattern or example | Stored search label | Explanation |
|---|---|---|
| `social-media`, `social_media`, `social media` | `social media` | Word separators |
| `access-control`, `access_control`, `access control` | `access control` | Word separators |
| `machine-learning`, `Machine Learning` | `machine learning` | Case and separators |
| `machine_learning` | `machine learning` | Synthetic boundary test for an underscore |
| `CI_CD`, `ci-cd`, `cicd`, `CI/CD` | `ci/cd` | Restricted whole-label rule |
| `NodeJS`, `node-js`, `Node.js` | `node.js` | Technical name |
| `C`, `C++`, `C#` | `c`, `c++`, `c#` | Distinct symbols |
| `GPT-4`, `CVE-2025-1234`, `zh-CN` | `gpt-4`, `cve-2025-1234`, `zh-cn` | Identifier examples |
| `AI`, `artificial-intelligence`, `人工智能` | `ai` | Limited whole-label equivalence |
| `AI agents` | `ai agents` | No substring replacement or hierarchy inference |

This table illustrates behavior. [Observed results](RESULTS.md) lists measured spellings in the current run. The whole-label exceptions are implemented in the cleaning step and recorded in `rules.json`. They cover a small number of names and multilingual equivalents. No broad translation, stemming, singularization, fuzzy matching or automatic semantic classification is applied.

### Abbreviations with context

Only a whole direct keyword is expanded, using the same `file_sha`. The supporting field path is stored in `context_basis`. A trigger or exclusion cannot supply the evidence. The exact regular expressions are in `rules.json`.

| Short form | Target | Supporting cue examples |
|---|---|---|
| `ml` | machine learning | Explicit phrase, model training terminology, scikit-learn, PyTorch or TensorFlow |
| `tts` | text to speech | Text-to-speech or speech synthesis |
| `nlp` | natural language processing | Explicit English or Chinese term |
| `llm` | large language model | Explicit English or Chinese term |

Otherwise keep the short form. Leave ambiguous terms such as `CV` unchanged. Context rules are heuristics. Names, descriptions and co-declared terms may be incomplete or misleading. Inspect `expanded_abbreviation` when a stricter comparison is needed.

## 4. Handle uncertainty

* Reject empty segments, nulls, template markers, punctuation-only fragments, URL-like values, malformed structures and unsupported types from the direct table. Retain their reason codes. Only recognized object leaves produce labels.
* Hold back terms over 100 characters, more than 14 initial words, or more than 10 normalized words. A direct keyword with at least eight initial words and three hyphens is also held back. This protects the search index from long undelimited lists and prose. Long free-text evidence follows a separate policy.
* Flag retained terms with at least six normalized words, or at least three initial words and two hyphens or underscores, as `possible_list`. The pair flag is true only when all supporting events carry the flag. Keep the phrase intact. The optional stricter view drops these pairs.
* Withhold a whole source declaration when a precautionary pattern matches credential-like material. No matched text is copied. A match can be a placeholder. This screen cannot guarantee absence of all sensitive or personal information. Only the direct field allow-list has a raw JSON copy. Use the original release for other parent objects.

## 5. Count once, retain all evidence

Group by `(file_sha, keyword)` across fields and both scopes. A label supported by tags, keywords and topics counts once for that content. Keep scope sets, contributing field paths, source-family flags and the number of supporting segments. Distinct content counts per source or spelling can overlap. The original keywords release remains unchanged. The two sides of the v1 comparison use the same underlying file hashes.

## Examples from the snapshot

In `nehcuh/vibesop-py`, Prompt Chain Validator supplies five tags and four keywords. The pair `prompt-chain` and `prompt chain` yields one label. The pair `container-validation` and `容器验证` yields another. Seven distinct associations remain, with both sources recorded for each merged term.

In `activepieces`, Docker appears as a tool and a platform. Both records survive because the classification key includes the type. Identifiers such as `file_read` retain their spelling.

In `design-production`, the trigger `design specs` is a positive cue. The author lists early ideation under anti-triggers. The negative role preserves that constraint for retrieval.

In `pdf-toolkit`, the label `pdf-merge` becomes `pdf merge` in capability evidence. It remains an author claim. These tables do not assert successful execution or assign concepts from the project's capability vocabulary.
