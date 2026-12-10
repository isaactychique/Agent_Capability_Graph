"""Direct standard Skill properties with statement-level source provenance.

SQLite retains every declaration. Only top-level standard fields are migrated;
custom metadata.* observations retain their original scope and representation.
"""
import hashlib
import json
from rdflib import Literal, Namespace, RDF, URIRef
from .rdf.curated import ACG, SCHEMA

PROV = Namespace('http://www.w3.org/ns/prov#')
STANDARD = {'license': SCHEMA.license, 'licence': SCHEMA.license,
            'skill_license': SCHEMA.license, 'compatibility': ACG.compatibility,
            'allowed-tools': ACG.allowedTool, 'allowed_tools': ACG.allowedTool}


def migrate_standard_properties(graph):
    """Materialize direct values and replace generic top-level observations."""
    migrated = 0
    observations=set(graph.subjects(RDF.type,ACG.MetadataObservation)) | set(graph.subjects(RDF.type,ACG.SkillMetadataObservation))
    for obs in sorted(observations,key=str):
        field = str(graph.value(obs, ACG.observedFieldName))
        prop = STANDARD.get(field)
        if prop is None:
            continue
        skill = graph.value(obs, ACG.observesEntity)
        if (skill,RDF.type,ACG.AgentSkill) not in graph:
            continue
        raw = graph.value(obs, ACG.rawValueJson)
        encoding = graph.value(obs, ACG.valueEncoding)
        source = graph.value(obs, ACG.reviewedSource)
        observed=graph.value(obs,ACG.hasObservedValue)
        if raw is not None:
            value=json.loads(str(raw))
        elif observed is not None:
            value=json.loads(str(observed)) if observed.datatype==RDF.JSON else observed.toPython()
        else:
            value=None
        # Encoded YAML trees are preserved in SQLite, not promoted as strings.
        values = [] if str(encoding) == 'typed_json' else (value if isinstance(value, list) else [value])
        for item in values:
            if not isinstance(item, str) or not item.strip():
                continue
            if source is None:raise ValueError('Standard Skill declaration has no source')
            literal = Literal(item)
            graph.add((skill, prop, literal))
            key = '\0'.join(map(str, (obs, prop, literal)))
            stmt = URIRef('urn:acg:skill-property:'+hashlib.sha256(key.encode()).hexdigest())
            graph.add((stmt, RDF.type, ACG.SkillPropertyStatement))
            graph.add((stmt, RDF.type, RDF.Statement))
            for pred,obj in [(RDF.subject,skill),(RDF.predicate,prop),(RDF.object,literal),
                             (PROV.wasDerivedFrom,source)]:
                if obj is not None:graph.add((stmt,pred,obj))
            for old,new in [(ACG.observedFieldName,ACG.sourceField),
                            (ACG.metadataBasis,ACG.declarationBasis),
                            (ACG.sourceContentSha256,ACG.declarationSha256),
                            (ACG.gitBlobSha,ACG.gitBlobSha)]:
                for obj in graph.objects(obs,old):graph.add((stmt,new,obj))
            if not any(graph.objects(stmt,ACG.declarationBasis)):
                graph.add((stmt,ACG.declarationBasis,Literal('curated_record')))
        graph.remove((obs,None,None));graph.remove((None,None,obs))
        migrated += 1
    return migrated
