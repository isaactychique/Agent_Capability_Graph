# Competency-query semantics review — December 2, 2026

This implementation review follows Raphael's feedback on CQ01. A query must
answer its stated question without requiring unrelated provenance or server
bindings. Minimal discovery answers and explanation helpers are separate.

The following matrix covers all 27 atomic questions. It records wording,
projected variables, referenced ontology/schema predicates and interpretation
limits. It is an engineering review, not joint supervisor approval or a gold
relevance benchmark. Source declarations remain source claims, not verified
runtime behavior.

| ID | Question | Query | Answer columns | Predicates | Review / limitations |
| --- | --- | --- | --- | --- | --- |
| CQ01 | Which tools can search the Web according to their recorded capabilities? | cq01_web_search.rq | ?tool ?toolName | acg:MCPTool, acg:assertedCapability, acg:capabilityAction, acg:capabilityObject, acg:hasCapabilityAssertion, schema:name | Changed: no server/source joins; DISTINCT tool identities; substring web is a lexical approximation, review restricted scope. |
| CQ05 | Which tools have the task action A? | cq05_tools_by_action.rq | ?tool ?toolName | acg:MCPTool, acg:assertedCapability, acg:capabilityAction, acg:hasCapabilityAssertion, schema:name | Changed: distinct tools for action, independent of server/source; object scope available in helper. |
| CQ07 | What input schemas are recorded for tools? | cq07_tool_inputs.rq | ?tool ?toolName ?schema ?representation | acg:MCPTool, acg:inputSchema, acg:inputSchemaDescription, schema:name | Input schemas versus schema descriptions distinguished; not a normalized parameter model. |
| CQ07b | Which parameter names are explicitly recorded as required for tools? | cq07b_tool_required_parameters.rq | ?tool ?toolName ?requiredParameter | acg:MCPTool, acg:requiredParameter, schema:name | Only explicitly recorded required parameter names; no schema parsing inference. |
| CQ08 | What output schemas are recorded for tools? | cq08_tool_outputs.rq | ?tool ?toolName ?schema | acg:MCPTool, acg:outputSchema, schema:name | Only recorded output schemas; empty answers are collection gaps. |
| CQ02 | Which Skill descriptions mention format F? | cq02_skill_formats.rq | ?skill ?skillName | acg:AgentSkill, schema:description, schema:name | Changed wording: description mention, not format support; literal match; no evidence join or exclusion heuristic. |
| CQ03 | Which dependencies are declared for Skill S? | cq03_skill_dependencies.rq | ?skill ?name ?field ?value | acg:AgentSkill, acg:MetadataObservation, acg:dependency, acg:hasObservedValue, acg:observedFieldName, acg:observesEntity, schema:name | Changed: distinct populated declared dependency values; no compatibility or installation inference. |
| CQ12b | Which tools are declared as allowed for Skills? | cq12b_skill_allowed_tools.rq | ?skill ?name ?field ?value | acg:AgentSkill, acg:MetadataObservation, acg:allowedTool, acg:hasObservedValue, acg:observedFieldName, acg:observesEntity, schema:name | Changed: populated allowed-tool declarations; not effective permissions; raw arrays remain declarations. |
| CQ16 | Which Skills bundle files of kind B? | cq16_skill_bundles.rq | ?skill ?skillName ?bundleKind | acg:AgentSkill, acg:hasAssets, acg:hasReferences, acg:hasScripts, acg:supportingFile, schema:name | Changed path-only branch scope: flags or paths suffice; one requested bundle kind. |
| CQ21 | Which Skills have a declaration for source label field F? | cq21_skill_tags.rq | ?skill ?name ?field ?value | acg:AgentSkill, acg:MetadataObservation, acg:hasObservedValue, acg:observedFieldName, acg:observesEntity, schema:name | Changed: populated raw tags/category declarations; no empty fields presented as values. |
| CQ22 | Who is the declared author of each Skill? | cq22_skill_authors.rq | ?skill ?name ?field ?value | acg:AgentSkill, acg:MetadataObservation, acg:hasObservedValue, acg:observedFieldName, acg:observesEntity, schema:name | Changed: populated declared authors, including raw structured values; not resolved identities. |
| CQ23 | What value is recorded for invocation setting F of each Skill? | cq23_skill_invocation.rq | ?skill ?name ?field ?value | acg:AgentSkill, acg:MetadataObservation, acg:hasObservedValue, acg:observedFieldName, acg:observesEntity, schema:name | Changed: populated invocation declarations; explicit false retained; string false remains text. |
| CQ24 | What argument hints are recorded for Skills? | cq24_skill_argument_hints.rq | ?skill ?name ?field ?value | acg:AgentSkill, acg:MetadataObservation, acg:hasObservedValue, acg:observedFieldName, acg:observesEntity, schema:name | Changed: populated argument hints, not typed input parameters. |
| CQ25 | Which distinct Skill identities share the same recorded name? | cq25_shared_skill_names.rq | ?name ?skillA ?skillB | acg:AgentSkill, schema:name | Changed: identity pairs sharing a name, without unrelated repository answer columns. |
| CQ18 | What compatibility constraints are recorded for Skills? | cq18_compatibility.rq | ?skill ?name ?field ?value | acg:AgentSkill, acg:MetadataObservation, acg:compatibility, acg:hasObservedValue, acg:observedFieldName, acg:observesEntity, schema:name | Changed: populated compatibility only; dependency question remains CQ03. |
| CQ09 | Which resources are exposed by MCP servers? | cq09_server_resources.rq | ?server ?serverName ?resource ?resourceName | acg:MCPServer, acg:exposesResource, schema:name | Server/resource relation; identities now retained; names provide context. |
| CQ10 | Which prompt templates are exposed by MCP servers? | cq10_server_prompts.rq | ?server ?serverName ?prompt ?promptName | acg:MCPServer, acg:exposesPrompt, schema:name | Server/prompt relation; identities now retained; names provide context. |
| CQ14 | Which transports are documented for MCP servers? | cq14_server_transports.rq | ?server ?serverName ?transport | acg:MCPServer, acg:transport, schema:name | Recorded server transports; identities retained; not a connectivity check. |
| CQ04 | Which capabilities are associated with resource R? | cq04_resource_capabilities.rq | ?entity ?entityName ?capability ?capabilityLabel | acg:assertedCapability, acg:hasCapabilityAssertion, schema:name, skos:prefLabel | Changed: resource/capability relation independent of provenance fields; optional labels. |
| CQ06 | What source evidence supports capability assertions for resource R? | cq06_assertion_evidence.rq | ?entity ?entityName ?claim ?source ?evidence ?quote ?revision ?capability ?method ?review | acg:assertedCapability, acg:assertionMethod, acg:basedOnSource, acg:evidenceText, acg:hasCapabilityAssertion, acg:reviewStatus, acg:revision, schema:name, schema:url | Retained provenance explicitly requested by question; source binding is intentional; name can match several entities. |
| CQ11 | Which licenses are documented for graph resources? | cq11_licenses.rq | ?skill ?name ?entityType ?field ?value | acg:AgentSkill, acg:MCPServer, acg:MCPTool, acg:MetadataObservation, acg:hasObservedValue, acg:observedFieldName, acg:observesEntity, schema:license, schema:name | Changed: populated license declarations for typed resources; field scope retained; no legal interpretation. |
| CQ12 | Which authentication requirements are recorded for graph resources? | cq12_permissions.rq | ?entity ?entityName ?authentication | acg:authenticationRequirement, schema:name | Authentication requirements only; does not infer actual enforcement. |
| CQ13 | Which security risk signals are documented? | cq13_security_signals.rq | ?entity ?entityName ?signal ?description | acg:hasRiskSignal, schema:description, schema:name | Risk signals only as recorded; identities retained; no score inferred. |
| CQ15 | Which software versions are documented? | cq15_versions.rq | ?skill ?name ?field ?value | acg:AgentSkill, acg:MCPServer, acg:MCPTool, acg:MetadataObservation, acg:hasObservedValue, acg:observedFieldName, acg:observesEntity, schema:name, schema:softwareVersion | Changed: populated versions with field scope; commit revision is not software version. |
| CQ17 | Which repositories provide graph resources? | cq17_repositories.rq | ?entity ?entityName ?repository | acg:repositoryUrl, schema:codeRepository, schema:name | Repository relation; entity IRIs retained to avoid same-name collapse. |
| CQ19 | Which graph resources lack a task annotation? | cq19_unclassified.rq | ?entity ?name ?type | acg:AgentSkill, acg:MCPServer, acg:MCPTool, acg:hasCapabilityAssertion, schema:name | No recorded task assertion; not proof of no capability. |
| CQ20 | How many capability assertions have each review status? | cq20_review_status.rq | ?status ?assertionCount | acg:CapabilityAssertion, acg:reviewStatus | Counts distinct typed assertions with recorded statuses; missing status requires structural validation. |

## Executions and contract checks

`pipeline.py competency-questions` executes every formulation on the recorded KG,
with separate parameter examples (32 executions). Targeted synthetic checks cover
CQ01 without a server/source, exclusion of URL-fetch and documentation-only
operations, explanation membership, CQ05 independence, literal C++ mentions,
path-only bundles, explicit false values and empty metadata. Run `.venv/bin/python tests/check_query_contracts.py` to reproduce them. Their report is
`reports/queries/contract_checks.json`. These checks cover known failure modes;
they do not prove all real-world classifications or all query semantics correct.

## Remaining joint work

- Review whether broad Web-object substring matching is appropriate; a restricted
  Web collection or an unrelated label containing `web` can still be a false match.
- Human-label expected resource identities for fixed task-oriented queries.
- Distinguish discovery questions about format support from description mentions;
  verified operation-by-format modeling remains future work.
- Approve the 20-concept SKOS scope and resolve ambiguous/unmatched groupings.
- Compare retrieval baselines only after freezing evaluation judgments.

The referenced ACG terms were checked against `ontology/acg.ttl`; no undeclared
ACG terms were found. See `reports/queries/ontology_alignment.json`. This is a
term-declaration check, not a proof of correct ranges, complete data, or legal
interpretation of license declarations.

Three existing query regression tests were updated to the minimal-answer contract
and passed (QueryTests plus the direct-projection and resource-scope cases).
DuckDB and Requests were installed in the existing `.venv` for their GitSkills
imports. This was a targeted run, not the complete repository test suite.
The EURECOM adapter's missing-key guard was checked without network access.

The full-release integration extends CQ11 to `acg:CodeRepository`; its resource
type column distinguishes repository declarations from Skill declarations.
`skill_repository_licenses.rq` provides a separate scope comparison without
inheriting repository values. Source encoding and field types remain explicit.
