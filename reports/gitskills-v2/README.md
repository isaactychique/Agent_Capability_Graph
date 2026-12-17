# GitSkills v2 release statistics

[Download the full dataset or sample](https://github.com/isaactychique/Agent_Capability_Graph/releases/tag/gitskills-keywords-v2) · [Data guide](../../docs/data/gitskills_v2/README.md) · [Results and comparison](../../docs/data/gitskills_v2/RESULTS.md)

The reports describe a standalone metadata release. The graph snapshot and the v1 imports keep their existing inputs.

| Report | Unit of analysis |
|---|---|
| [Field coverage](field_coverage.csv) | Declarations and extracted values by source scope and field |
| [Field frequencies](field_frequencies.csv) | Ten most frequent values per selected field across both scopes |
| [Keyword sources](keyword_sources.csv) | Contributions by source path, including recognized nested keywords |
| [Summary](summary.json) | Coverage, changes from v1 and recorded cleaning actions |
| [Validation](validation.json) | Structural checks and violation counts |
| [Manifest](manifest.json) | Input digests, code hashes, runtime and full archive contents |
| [Rules](rules.json) | Normalization patterns and selected whole-term rewrites |

## Reading the frequencies

The [query](../../docs/data/gitskills_v2/field_frequencies.sql) uses the exact names of eleven fields at the top level and directly under metadata. Each file hash contributes once per value. The denominator counts files with a usable value of that type. Percentages can sum to more than 100. Ties are ordered by value. Remove the position filter for a complete ranking.

The trigger ranking excludes explicit negative conditions. Capability counts include only author labels under the plural field. The full dataset includes more paths and evidence types. Repeated templates can dominate rankings, and individual declarations do not establish compatibility, permission or behavior.

To regenerate the table, run the query in the unpacked release with DuckDB and export the result as CSV with a header. Other files are copies of the full release reports.
