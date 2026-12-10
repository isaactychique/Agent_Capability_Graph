# SHACL validation

```bash
.venv/bin/python pipeline.py validate
.venv/bin/python pipeline.py validate --strict
.venv/bin/python pipeline.py ontology-check
```

The code is in `src/acg/validation.py`, and the shapes are in `ontology/`.
The pySHACL engine also validates the shapes with Meta-SHACL. OWL reasoning is
not enabled. A graph without an MCP server is rejected.

The separate ontology audit checks local term declarations, property kinds,
datatype/domain/range usage, fixed SKOS and direct-property provenance. Its
summary is `reports/validation/ontology/summary.json`. This bounded audit is
not a full OWL consistency proof. See the [ontology guide](../../ontology/README.md)
for v0.2.0 corrections and interpretation.

`shapes.ttl` requires a single name per resource, sources, parent servers for tools,
normalized tasks, and assertion methods and statuses. A server's derived assertions
must point to an assertion for the same task on one of its exposed tools.
Shared source/occurrence properties have explicit alternative subject shapes;
direct standard Skill values have string datatype constraints.

`coverage.ttl` separately identifies servers, tools, and Skills without an assertion.
This absence means a classification is missing, not that the resource lacks capabilities.
The current query graph excludes 6 Skills without assertions, including
`template-skill`. They remain in SQLite. Coverage now passes on the retained
269 Skills; this does not establish extraction recall over all 275 candidates.

The files `reports/validation/unified/report.txt` and `report.ttl` cover structure;
`coverage.txt` and `coverage.ttl` cover annotation coverage.
Without `--strict`, only a structural validation failure causes exit code 1.
With `--strict`, an unclassified resource also causes exit code 1.
Neither check turns a candidate annotation into a reviewed annotation.

Tests are grouped under `tests/`. Install the main dependencies and those in
`src/acg/ingestion/requirements.txt` for the complete suite, then run:

```bash
python -m unittest discover -s tests -v
```


## Keeping reports current

`build` regenerates RDF and annotation reports but does not rerun SHACL.
`mappings` regenerates the mapping artifact and document-candidate reports. After either vocabulary or
review changes, use `pipeline.py run` to rebuild the graph and refresh both
validation reports. Existing SHACL files describe the graph at their last
validation run; do not assume they validate a subsequently rebuilt graph.

A reviewed entity override is applied only if its evidence matches. SHACL checks
shape constraints and coverage; it does not establish that an extraction is
semantically correct or that a tool was executed successfully.


Full-document candidates additionally use `shape:SkillFact` and
`shape:LocatedEvidence`: allowed fact kinds, source links, candidate status,
SHA-256 format, nonnegative character offsets and positive line numbers are
checked. Quote equality to stored source text is enforced by the Python builder;
SHACL does not have access to the document text in SQLite.

## Declared Skill metadata

`shape:SkillMetadata` checks metadata observation provenance, field name, scope,
basis, raw JSON datatype and optional source hash. `shape:SkillInvocation` checks
boolean invocation projections and literal tag/category/author/hint properties.
Missing optional metadata does not fail validation. A declaration is not verified
host behavior or a capability assertion.

## Semantic validation of vocabulary and rules

See the [review and evaluation protocol](capability_validation.md). The 20 SKOS
concepts and lexical description rules remain proposals. Dedicated review
worksheets are provided under `data/evaluation/`; they contain no human approval.
