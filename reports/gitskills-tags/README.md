# GitSkills keyword export evidence

The full corpus was processed with `gitskills-tags-v1`. See
[processing rules, data dictionary and commands](../../docs/data/gitskills_tags.md).
This folder contains only small summary evidence; the tables listed in the
manifest belong to the separately packaged dataset and are not stored in Git.

- 1,877,981 source contents; 3,797,117 occurrences; 282,200 repositories;
  6,663,894 metadata field rows, verified against the existing release.
- 145,874 tag declarations across 145,718 contents.
- 758,812 transformation rows, including exceptional and empty values.
- 748,264 unique content–keyword pairs; 83,376 keywords; 144,698 contents
  with usable keywords; 439 pairs supported by both scopes.
- No-split baseline: 697,479 pairs and 82,761 keywords, matching the prior audit.
  60,694 added pairs and 9,909 removed compound-label pairs: net +50,785.
- 50 runtime input/relational checks pass. The 22 GitSkills tests pass, including
  13 tag tests and existing parser/export/results tests.
- 130 independent delivery checks pass: checksums, CSV/Parquet equivalence,
  deterministic 25-content sample rerun with explicit rules, existing release
  API digests, prior baseline reconciliation, source fixture fidelity and main head.

`summary.json` includes exact counts and verifiable real examples. The
16 real declarations in `tests/fixtures/gitskills_tags/` are regression evidence,
not fabricated examples or a representative sample. Synthetic unit cases are
explicitly labeled in the test module.

`manifest.json` identifies all external tables and their hashes; `validation.json`
contains the 50 runtime checks; `delivery_verification.json` records supplementary
local delivery checks; `test-results.txt` records the related test run.
`repository_baseline.json` records the remote baseline checked for this delivery.

The versioned data bundle is distributed through the
[GitSkills keywords v1 release](https://github.com/isaactychique/Agent_Capability_Graph/releases/tag/gitskills-keywords-v1).
Its source is the unchanged metadata release. Keywords are cleaned source tags,
not inferred capability classes; consuming these tables in the graph requires a
separate integration. No existing PR has been restored.
No MCP collection, semantic review, synonym merging, classification or graph
integration is part of this delivery. Parser limitations remain upstream facts.
