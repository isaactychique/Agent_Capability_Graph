"""Import declared Skill metadata into SQLite and project source-backed RDF.

No LLM or network access. Full frontmatter and normalized declarations remain
separate observations; raw JSON preserves lists, booleans and nested values.
"""
import hashlib
import json
import re

from rdflib import Literal, Namespace, RDF, URIRef
import yaml

FIELDS = {'license','licence','skill_license','version','tags','category','author',
          'allowed-tools','allowed_tools','compatibility','dependencies','dependency',
          'user-invocable','disable-model-invocation','argument-hint','model','context'}
ACG = Namespace('urn:acg:ontology:')
SCHEMA = Namespace('https://schema.org/')
PROV = Namespace('http://www.w3.org/ns/prov#')
PROPERTIES = {'license':SCHEMA.license,'licence':SCHEMA.license,'skill_license':SCHEMA.license,
    'version':SCHEMA.softwareVersion,'tags':ACG.declaredTag,'category':ACG.declaredCategory,
    'author':ACG.declaredAuthor,'allowed-tools':ACG.allowedTool,'allowed_tools':ACG.allowedTool,
    'compatibility':ACG.compatibility,'dependencies':ACG.dependency,'dependency':ACG.dependency,
    'user-invocable':ACG.userInvocable,'disable-model-invocation':ACG.disableModelInvocation,
    'argument-hint':ACG.argumentHint,'model':ACG.modelPreference,'context':ACG.contextPreference}

TABLE = '''CREATE TABLE skill_metadata (
 entity_id TEXT NOT NULL REFERENCES entity(canonical_id), field TEXT NOT NULL,
 value_json TEXT NOT NULL, source_url TEXT NOT NULL, revision TEXT,
 document_sha256 TEXT, basis TEXT NOT NULL,
 PRIMARY KEY(entity_id,field,source_url,basis)
)'''


class DeclarationLoader(yaml.SafeLoader):
    """Reject duplicate YAML keys rather than silently replacing declarations."""
    def construct_mapping(self, node, deep=False):
        keys = [self.construct_object(key, deep=deep) for key, _ in node.value]
        if len(keys) != len(set(keys)):
            raise ValueError('Duplicate YAML key')
        return super().construct_mapping(node, deep=deep)


def serialize(value):
    # YAML date scalars are preserved as their textual declaration; they are not
    # promoted to a software version or author identity.
    return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str, allow_nan=False)


def import_metadata(db):
    db.execute(TABLE)
    errors = []
    def put(entity, field, value, source, revision, digest, basis):
        db.execute('INSERT OR REPLACE INTO skill_metadata VALUES(?,?,?,?,?,?,?)',
                   (entity,field,serialize(value),source,revision,digest,basis))
    # Existing source-backed normalized declarations remain available when the
    # full document is absent. Do not invent a source for an unlocated value.
    for entity,field,value,source,revision in db.execute('''SELECT o.canonical_id,o.field,
            o.value_json,o.source_url,o.revision FROM observation o JOIN entity e
            ON e.canonical_id=o.canonical_id WHERE e.kind='AgentSkill' ''').fetchall():
        if field in FIELDS and source and value is not None:
            parsed=json.loads(value)
            if parsed is not None:
                put(entity,field,parsed,source,revision,None,'normalized_record')
    for entity,source,revision,digest,text in db.execute('''SELECT entity_id,source_url,
            revision,content_sha256,markdown FROM skill_document
            WHERE status='available' AND markdown IS NOT NULL''').fetchall():
        match=re.match(r'\A\ufeff?---[^\S\r\n]*\r?\n(.*?)\r?\n(?:---|\.\.\.)[^\S\r\n]*(?:\r?\n|\Z)',text,re.S)
        if not match:
            continue
        try:
            meta=yaml.load(match[1],Loader=DeclarationLoader)
            if not isinstance(meta,dict):
                raise ValueError('Frontmatter must be a mapping')
            for scope,values in [('',meta),('metadata.',meta.get('metadata'))]:
                if not isinstance(values,dict):
                    continue
                for field,value in values.items():
                    if field in FIELDS:
                        put(entity,scope+field,value,source,revision,digest,'yaml_frontmatter')
        except (yaml.YAMLError,ValueError,TypeError) as exc:
            errors.append(dict(entity=entity,source=source,error=type(exc).__name__))
    db.execute('INSERT INTO metadata VALUES(?,?)',('skill_metadata_import_errors',serialize(errors)))


def project(graph, db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='skill_metadata'").fetchone():
        raise ValueError('Skill metadata table missing; run pipeline.py import before building')
    from .rdf.registry import add_source
    count=0
    for entity,field,encoded,url,revision,digest,basis in db.execute('''SELECT m.* FROM
            skill_metadata m JOIN entity e ON e.canonical_id=m.entity_id WHERE e.in_sample=1'''):
        subject=URIRef(entity); value=json.loads(encoded); bare=field.removeprefix('metadata.')
        source=add_source(graph,url,revision)
        identity=json.dumps([entity,field,url,revision,digest,basis],ensure_ascii=False)
        node=URIRef('urn:acg:skill-metadata:'+hashlib.sha256(identity.encode()).hexdigest())
        graph.add((node,RDF.type,ACG.MetadataObservation))
        graph.add((node,RDF.type,ACG.SkillMetadataObservation))
        graph.add((node,ACG.observesEntity,subject));graph.add((node,ACG.reviewedSource,source))
        graph.add((node,ACG.observedFieldName,Literal(field)))
        graph.add((node,ACG.metadataScope,Literal('metadata' if field.startswith('metadata.') else 'top_level')))
        graph.add((node,ACG.metadataBasis,Literal(basis)))
        graph.add((node,ACG.rawValueJson,Literal(encoded,datatype=RDF.JSON)))
        graph.add((node,ACG.observationStatus,ACG.emptyValue if value is None or value=='' or value==[] or value=={} else ACG.present))
        graph.add((subject,ACG.documentedBy,source))
        if digest:graph.add((node,ACG.sourceContentSha256,Literal(digest)))
        if value is not None:
            literal=Literal(encoded,datatype=RDF.JSON) if isinstance(value,(dict,list)) else Literal(value)
            graph.add((node,ACG.hasObservedValue,literal))
        prop=PROPERTIES[bare]; graph.add((node,ACG.observedProperty,prop))
        # Custom metadata fields are not authoritative standard declarations.
        if field.startswith('metadata.') and bare in ('license','licence','skill_license','compatibility','allowed-tools','allowed_tools'):
            count += 1
            continue
        values=value if isinstance(value,list) else [value]
        for item in values:
            if bare in ('user-invocable','disable-model-invocation'):
                if type(item) is bool:graph.add((subject,prop,Literal(item)))
            elif isinstance(item,str) and item.strip():
                # Allowed-tool strings remain declarations, never inferred tool links.
                graph.add((subject,prop,Literal(item)))
        count+=1
    from .paths import REPORTS
    folder=REPORTS/'metadata';folder.mkdir(parents=True,exist_ok=True)
    fields={field:total for field,total in db.execute('''SELECT field,COUNT(*) FROM skill_metadata m JOIN entity e ON e.canonical_id=m.entity_id WHERE e.in_sample=1 GROUP BY field''')}
    errors=db.execute("SELECT value_json FROM metadata WHERE key='skill_metadata_import_errors'").fetchone()
    summary={'selected_observations':count,'selected_fields':fields,
             'import_errors':json.loads(errors[0]) if errors else [],
             'meaning':'Source declarations; direct projections require supported types; no capability inference.'}
    if db.execute("SELECT 1 FROM sqlite_master WHERE name='release_field'").fetchone():
        summary['release_field_rows']=db.execute('SELECT count(*) FROM release_field').fetchone()[0]
        summary['note']='Document/normalized observations and release observations can describe the same field; do not treat them as independent Skills.'
    (folder/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    return count
