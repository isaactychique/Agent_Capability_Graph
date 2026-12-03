# GitSkills tags and MCP Registry audit — December 3, 2026

This report separates source records, tag declarations, normalized strings and
graph capabilities. It does not claim that these datasets have been imported
into the current graph.

## Results and counting scope

GitSkills release: 1,877,981 contents, 3,797,117 occurrences, 282,200 repositories
and 6,663,894 field-value records. Four release file checksums and relational
integrity were checked.

| Union of top-level and metadata.tags | Contents with usable labels | Distinct normalized strings | Content-label pairs |
| --- | ---: | ---: | ---: |
| A: list string members only | 131,585 | 75,689 | 684,363 |
| B: also preserve whole scalar strings | 144,698 | 82,761 | 697,479 |

These are label strings, not validated capabilities. Policy B has 47,741 singleton
label types. Type and processing anomalies overlap and must not be summed as
distinct bad-content counts. Tag declarations exist in 145,718 distinct contents;
this differs from the count with usable strings.

The previous grouping report mixed status labels with literal tag values.
Only four scope/group pairs differ in the reconciliation: top/metadata empty
and non_string_or_empty_items. In particular top "empty" was 514 in the old
grouping; the real lexical label occurs in 2 contents. Ordinary label frequencies
are unchanged. See tag_previous_report_differences.csv.

The original-text spot-check located 93 selected contents and reproduced all
93 corresponding tag field values. Selection combines anomaly examples, real
"empty" labels and 30 hash-ordered content IDs. This is not a random sample and
does not estimate population semantic accuracy.

## Registry

Snapshot traversal: December 2, 2026, 12:34:37–12:45:21 UTC; version=latest,
default deletion filter, 802 pages. This is not all historical versions, the whole
MCP ecosystem, or a December 3 live count. Pagination is not an atomic snapshot.

- 80,165 records, distinct names and distinct name/version pairs.
- 78,967 active and 1,198 deprecated status declarations.
- 29,653 names with packages, 55,020 with remotes, 5,256 with both and 748 with neither.
- 32,337 package child records and 56,796 remote child records.
- 30,051 records without a nonempty repository URL.
- 1,217 shared lexical repository groups involving 14,313 names.
- 1,237 identical-description groups involving 3,456 names.
- 529 remote URL template rows.
- 11 distinct schema URL strings, not 11 independently validated schemas.

Neither status nor a published endpoint establishes runtime availability.
Packages were not installed and MCP endpoints were not executed.

## Exploratory labels

Top-100 list-label co-occurrence yields 19 qualifying edges and 8 multi-label
connected components, plus 78 singleton components. rev5 and sp800-53 co-occur
in 984 contents (Jaccard 1); a standard/version pair is not synonymous capabilities.
Source/template labels also cluster. The thresholds are exploratory.

The 73 matched labels in the manual theme suggestions cover 69,355 policy-B
contents; 75,343 usable-tag contents are unmatched. Themes overlap; coverage
is not classification accuracy.

## Evidence and limitations

- summary.json: source scope, counts, field states and anomalies.
- supplement.json: list-only counts, reconciliation and source spot-check.
- validation.json: 4,036 passed structural/integrity checks, mostly per-page
  repetitions. This is not 4,036 semantic tests.
- registry_source_pages.csv: request URLs, counts, cursor chain and SHA256.
- registry_collection_summary.json: original collection metadata.
- gitskills_release_manifest.json: original GitSkills release manifest.
- publication_manifest.json: script hashes, selected report hashes, and
  reproduction comparison against the archived outputs.
- Remaining small CSV/JSON files: types, field states, co-occurrence and theme
  rules/coverage.

The full record-level exports and raw Registry snapshot are local artifacts, not
included in this PR. No new dataset release is claimed. Reproduction requires
those saved Registry inputs; source spot-checks also require original Markdown.
[Scripts and commands](../../scripts/data_audit/README.md) document these inputs.

No production graph, CQ definition, extraction prompt or ingestion entry point
is changed by this analysis.
