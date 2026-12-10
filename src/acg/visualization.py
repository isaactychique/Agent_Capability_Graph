"""Export an offline, self-contained RDF explorer; no server or external assets."""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from rdflib import Graph, Literal, Namespace, RDF
from .paths import GRAPH, REPORTS

A=Namespace('urn:acg:ontology:');S=Namespace('https://schema.org/');K=Namespace('http://www.w3.org/2004/02/skos/core#')


def export(output=None):
    graph=Graph().parse(GRAPH)
    labels={};nodes={};claims={};links=[]
    for kind in ('MCPServer','MCPTool','AgentSkill','Capability'):
        for node in sorted(set(graph.subjects(RDF.type,A[kind])),key=str):
            label=str(graph.value(node,S.name) or graph.value(node,K.prefLabel) or node)
            labels[str(node)]=label
            nodes[str(node)]=dict(id=str(node),label=label,kind=kind,
                description=str(graph.value(node,S.description) or ''),
                properties=[dict(property=str(p),value=str(o)) for p,o in sorted(graph.predicate_objects(node),key=lambda x:(str(x[0]),str(x[1]))) if isinstance(o,Literal)])
    for server,tool in graph.subject_objects(A.exposesTool):
        if str(server) in nodes and str(tool) in nodes:links.append(dict(source=str(server),target=str(tool),kind='exposes tool'))
    for owner,claim in graph.subject_objects(A.hasCapabilityAssertion):
        cap=graph.value(claim,A.assertedCapability)
        if str(owner) not in nodes or str(cap) not in nodes:continue
        sources=[]
        for source in sorted(graph.objects(claim,A.basedOnSource),key=str):
            if str(source) not in nodes:
                nodes[str(source)]=dict(id=str(source),label=str(graph.value(source,S.url) or source),kind='Source',description='',properties=[])
            sources.append(dict(id=str(source),urls=sorted(map(str,graph.objects(source,S.url)))))
        claims[str(claim)]=dict(id=str(claim),owner=str(owner),capability=str(cap),
            quote=str(graph.value(claim,A.evidenceText) or ''),method=str(graph.value(claim,A.assertionMethod) or ''),
            status=str(graph.value(claim,A.reviewStatus) or ''),evidence_type=str(graph.value(claim,A.evidenceType) or ''),
            sources=sources,supporting=sorted(map(str,graph.objects(claim,A.derivedFromAssertion))))
    data=dict(nodes=nodes,links=links,claims=claims,triples=len(graph),
              sha256=hashlib.sha256(GRAPH.read_bytes()).hexdigest(),created=datetime.now(timezone.utc).isoformat())
    # Escape script delimiters even when source descriptions contain HTML.
    payload=json.dumps(data,ensure_ascii=False).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    template=Path(__file__).with_name('viewer.html').read_text()
    document=template.replace('/*__GRAPH_DATA__*/',payload)
    output=Path(output) if output else REPORTS/'visualization/graph.html'
    output.parent.mkdir(parents=True,exist_ok=True)
    temp=output.with_suffix(output.suffix+'.part');temp.write_text(document,encoding='utf-8');temp.replace(output)
    print(f'Offline RDF explorer: {output.resolve()}')
    print(f'{len(graph)} triples; {len(claims)} capability assertions. Open the HTML file in a browser.')
    return output
