# Table and column guide

All files use UTF-8. Parquet is authoritative. Physical types and sizes are in `manifest.json`. `file_sha` identifies a content in the pinned metadata snapshot. `scope` is `top` or `metadata`. `field` retains the parent field spelling. JSON arrays stored in text columns can be parsed with `json.loads`. Arrays of sources are distinct and sorted.

## Search tables

**content_keywords.parquet** has one row per `file_sha, keyword`.

| Column | Meaning |
|---|---|
| `keyword` | Final search term, including all applicable rewrites |
| `scopes_json` | Scopes that provided the term |
| `evidence_count` | Number of retained segments, including repeated mentions |
| `rule_version` | Processing version |
| `fields_json` | Contributing paths including recognized provider child keys |
| `from_tags`, `from_keywords`, `from_topics` | Overlapping evidence families |
| `possible_list` | Every contributing event resembles a long label or an undelimited list |
| `expanded_abbreviation` | At least one event relied on context for expansion |

**keyword_statistics.parquet** has one row per `keyword`. `content_count` counts associated file hashes. `evidence_count` sums retained segments. `tag_contents`, `keyword_contents` and `topic_contents` count files supported by those families. `cross_scope_contents` counts files with evidence from both scopes. `raw_form_count` counts distinct segmented texts, including whitespace and case. `base_form_count` counts distinct forms after basic cleanup, before word and abbreviation rewrites.

## Supplementary evidence

**content_classifications.parquet** has one row per `file_sha, kind, label`. `kind` identifies a domain, category, platform, tool, technique, language, framework, graph identifier or other facet. `label` is the processed value. Case and punctuation can be significant for identifiers. `language` can mean a programming or natural language.

**activation_phrases.parquet** has one row per `file_sha, role, kind, phrase`. `role` is `activation` or `negative`, reflecting the source property. `kind` identifies a trigger, intent, usage field or recognized context. `phrase` is evidence text. Matching contexts can contain commands, patterns or short phrases. Do not execute them. Both supplementary link tables include `scopes_json`, `fields_json` and `evidence_count` with the same meaning as in the main table.

**capability_evidence.parquet** has one row per `file_sha, scope, field, member_path, segment_index`. `kind` records the field purpose. `evidence_text` is nullable. `evidence_type` distinguishes an `author_label`, `supporting_text`, `external_id` and `reference`. A reference intentionally has null text. Join the original metadata field with the same `value_sha256` to recover its typed declaration. An ID or a label can denote a permission, product or technical feature. No ontology mapping or successful behavior is asserted.

## Lineage and comparison

**source_fields.parquet** has one row per selected `file_sha, scope, field`. `field_key` is the comparison key, with `@nested` and `@graph` marking containers. `value_type`, `value_state` and `value_encoding` are source properties. `value_sha256` hashes the exact source `value_json` text in UTF-8. `events` and `kept` count recorded and accepted text events. `withheld` marks a precautionary exclusion. `keyword_value_json` holds the exact original JSON of direct, eligible keyword fields. Nested parents and supplementary objects remain in metadata v1.

**transformations.parquet** has one row per `file_sha, scope, field, member_path, segment_index`.

| Column | Meaning |
|---|---|
| `family` | keyword, classification, activation, exclusion, capability or reference |
| `kind` | Specific source role within a family |
| `source_path` | Display path, including a recognized child under a provider |
| `member_path` | Relative pointer in parent JSON, with escaped keys, zero-based indices, empty root and optional `/@json` for decoded supplementary arrays |
| `segment_index` | Zero-based segment within that member after parsing |
| `raw_segment` | Text before lexical normalization, after structural parsing. For a verified fragment repair this is the exact joined name. Nontext and withheld entries have no copied text |
| `base` | Pre-rewrite form for a keyword, or the processed intermediate of a supplementary value |
| `normalized` | Emitted value for a kept event, null otherwise |
| `status` | `kept`, `source_reference`, `withheld` or a diagnostic code for a skipped item |
| `flags_json` | Applied actions and caution flags |
| `context_basis` | Paths used for conditional expansion, null if no expansion |

Status counts and action totals are in `summary.json`. Individual flags can co-occur. The source index covers selected declarations, including containers that yielded no eligible text. Free-text descriptions are deliberately read from the original content table on demand.

**pair_changes.parquet** has one row per `file_sha, keyword` in the exact symmetric difference. `change_type` is `added` or `removed` relative to v1. A spelling replacement appears twice. Unchanged pairs are omitted.

## Supporting files

* `field_coverage.csv` groups source declarations by scope, field and field key. It reports declarations, distinct declared files, files with at least one kept event, kept events and withheld declarations. References alone do not count as kept text.
* `keyword_sources.csv` groups accepted direct keywords by display path and kind. It reports events, distinct contents, distinct terms and distinct content–term pairs.
* `summary.json` contains measured statistics. `validation.json` lists structural checks and violation counts. `rules.json` stores the implemented exceptions and patterns for inspection. `SHA256SUMS` includes the manifest and every other release file except itself.
