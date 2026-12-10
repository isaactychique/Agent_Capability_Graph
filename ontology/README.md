# Ontology and validation contracts

Updated December 10, 2026. Runtime identifiers remain provisional URNs.

| File | Role |
| --- | --- |
| `acg.ttl` | Ontology v0.2.0: classes, properties and controlled method/status values |
| `capabilities_v1.ttl` | Draft fixed SKOS vocabulary: 20 top concepts, no hierarchy |
| `shapes.ttl` | Application constraints on the data graph |
| `coverage.ttl` | Separate capability-presence checks on retained resources |

The instance graph is `data/processed/agent_capability_graph.ttl`. It is not the
ontology. Detailed task concepts coexist with selected fixed-vocabulary concepts;
the 173 graph concepts are not 173 categories in the fixed scheme.

## Checks

```bash
.venv/bin/python pipeline.py ontology-check
.venv/bin/python pipeline.py validate --strict
.venv/bin/python pipeline.py competency-questions
```

`ontology-check` writes `reports/validation/ontology/summary.json`, including hashes.
It checks declaration coverage for ACG terms used in data/shapes/queries, property
and class roles, object/literal kinds, XSD range types, domain/range typing risks,
fixed-concept membership, SKOS labels/notations/scheme/top links/cycles, and direct
triples for standard-property provenance statements. It is a bounded local audit,
not an OWL reasoner, external-vocabulary validator or semantic accuracy assessment.

SHACL validates the current data with `inference='none'` and `meta_shacl=True`.
Structure and retained-resource coverage are separate. The ontology is not
injected as `ont_graph`. Semantic review remains a human task.

## December 10 corrections

- `basedOnSource` is shared by capability claims and extracted Skill facts;
  its former domain would infer every fact to be a capability claim.
- `observesEntity` is shared by metadata observations and source occurrences;
  an occurrence must not become an observation merely by using this property.
- `skillPath` is recorded on Skills and occurrences; it must not infer that an
  occurrence is itself an AgentSkill.
- `repositoryUrl` records source text, so its range is `xsd:string`, matching
  the 268 recorded declarations. `schema:url` remains the IRI link pattern.
- SHACL now checks the permitted subject types for the shared properties and
  string datatypes for direct standard Skill declarations.

These are schema/constraint corrections. Existing resource IDs, assertions and
the RDF byte hash remain unchanged; frozen evaluation snapshots remain historical
artifacts. Future ontology migrations must document any changed data semantics.

[RDFS domains and ranges](https://www.w3.org/TR/rdf-schema/) express inferred
typing; multiple domains mean intersection, not alternatives. The permitted
subject alternatives here are checked with [SHACL](https://www.w3.org/TR/shacl/).
Domain/range warnings do not by themselves prove OWL inconsistency.

## Remaining modelling work

Review the draft category scope and proposed new concepts with the supervisors;
human-review status is still zero. Fine-grained input/output, authentication,
resources and prompt inventories depend on source collection. License strings,
compatibility and allowed-tool declarations remain source assertions rather than
legal verification, runtime guarantees or enforced authorization. The proposed
w3id namespace is not registered or deployed.
