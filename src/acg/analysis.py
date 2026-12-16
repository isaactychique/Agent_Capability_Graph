"""Offline audit of competency gaps and saved LLM evidence; never calls a model."""
import csv
import hashlib
import json
from rdflib import Graph, Namespace, RDF
from .paths import ROOT, GRAPH, REPORTS, ONTOLOGY

ACG = Namespace('urn:acg:ontology:')
GAPS = {
 'CQ08': ('outputSchema','data_gap','Collect tools/list output schemas where actually exposed.'),
 'CQ09': ('exposesResource','data_gap','Collect resources/list with server and resource identities.'),
 'CQ10': ('exposesPrompt','data_gap','Collect prompts/list with server and prompt identities.'),
 'CQ12': ('authenticationRequirement','data_and_mapping_gap','Existing requiresAuthentication signals are assertion-level and unknown; collect explicit source-backed requirements before mapping to entities.'),
 'CQ13': ('hasRiskSignal','data_gap','Collect documented risk signals with source and assessment method; do not infer risk from absence.'),
 'CQ19': ('hasCapabilityAssertion','expected_empty_after_filter','Inspect excluded_skills.csv and database candidates, not only the retained graph.'),
 'CQ23': ('disableModelInvocation','data_gap','No false default: collect explicit disable-model-invocation declarations.')}


def analyze():
    graph = Graph().parse(GRAPH); ontology = Graph().parse(ONTOLOGY)
    hint_counts = {name:sum(1 for _ in graph.subject_objects(ACG[name]))
                   for name in ('readOnlyHint','destructiveHint','openWorldHint')}
    folder = REPORTS/'analysis'; folder.mkdir(exist_ok=True)
    gap_rows=[]
    for row in csv.DictReader((REPORTS/'queries/competency_coverage.csv').open()):
        if row['status'] != 'executed' or int(row['rows']) != 0:
            continue
        pred,kind,action=GAPS.get(row['cq'], ('','needs_investigation','Inspect query bindings, input source and mapper.'))
        if row['cq']=='CQ13' and any(hint_counts.values()):
            kind='mapping_gap'
            action='MCP hints are already recorded; define an explicit, source-backed mapping to operational RiskSignal observations. A declared hint is not a verified vulnerability or runtime security score.'
        if row['cq']=='CQ23':
            kind='selected_corpus_data_gap'
        declared=bool(pred and any(ontology.triples((ACG[pred],None,None))))
        gap_rows.append(dict(cq=row['cq'],query=row['query'],parameters=row['parameters'],
                             classification=kind,ontology_property=pred,property_declared=declared,
                             graph_fact_count=sum(1 for _ in graph.triples((None,ACG[pred],None))) if pred else 0,
                             next_action=action))
    with (folder/'competency_gaps.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=['cq','query','parameters','classification','ontology_property','property_declared','graph_fact_count','next_action']);w.writeheader();w.writerows(gap_rows)
    excluded=list(csv.DictReader((REPORTS/'corpus/excluded_skills.csv').open()))
    excluded_ids={r['entity'] for r in excluded};jobs={};responses=[]
    for run in sorted((REPORTS/'llm/runs').iterdir()):
        path=run/'requests.jsonl'
        if path.exists():
            for line in path.read_text().splitlines():
                j=json.loads(line);jobs[j['job_id']]=j['input']['entity']
        path=run/'validated.jsonl'
        if path.exists():
            for line in path.read_text().splitlines():
                r=json.loads(line);responses.append(dict(run=run.name,entity=r['input']['entity'],
                    selected=r['response']['selected'],suggestions=r['response']['suggestions'],
                    abstention_reason=r['response']['abstention_reason']))
    matched=excluded_ids & set(jobs.values())
    report=dict(excluded_skills=len(excluded_ids),excluded_with_saved_request=sorted(matched),
                saved_validated_responses=responses,
                suggestion_count=sum(len(r['suggestions']) for r in responses),
                note='No new model calls. No request/output means no evidence of an LLM abstention.')
    (folder/'llm_exclusion_audit.json').write_text(json.dumps(report,indent=2)+'\n')
    standard_fields={'license','licence','skill_license','compatibility','allowed-tools','allowed_tools'}
    schema=Namespace('https://schema.org/')
    statements=list(graph.subjects(RDF.type,ACG.SkillPropertyStatement))
    property_audit=dict(
        standard_generic_observations_remaining=sum(str(graph.value(o,ACG.observedFieldName)) in standard_fields and (graph.value(o,ACG.observesEntity),RDF.type,ACG.AgentSkill) in graph for o in set(graph.subjects(RDF.type,ACG.MetadataObservation)) | set(graph.subjects(RDF.type,ACG.SkillMetadataObservation))),
        property_statements=len(statements),
        statement_without_direct_triple=[str(st) for st in statements if tuple(graph.value(st,p) for p in (RDF.subject,RDF.predicate,RDF.object)) not in graph],
        direct_property_counts={str(p):dict(skills=len({s for s in graph.subjects(p,None) if (s,RDF.type,ACG.AgentSkill) in graph}),skill_values=sum(1 for s,o in graph.subject_objects(p) if (s,RDF.type,ACG.AgentSkill) in graph)) for p in (schema.license,ACG.compatibility,ACG.allowedTool)})
    (folder/'standard_properties_audit.json').write_text(json.dumps(property_audit,indent=2)+'\n')
    summary=dict(graph_sha256=hashlib.sha256(GRAPH.read_bytes()).hexdigest(),
                 coverage_sha256=hashlib.sha256((REPORTS/'queries/competency_coverage.csv').read_bytes()).hexdigest(),
                 zero_result_executions=len(gap_rows),excluded_without_saved_llm_request=len(excluded_ids-matched),
                 suggestions=report['suggestion_count'],
                 known_authentication_values=sorted({str(v) for v in graph.objects(None,ACG.requiresAuthentication)}))
    summary['recorded_mcp_hint_counts']=hint_counts
    (folder/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps(summary,indent=2))
