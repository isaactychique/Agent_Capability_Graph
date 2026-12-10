"""Validate RDF structure and report annotation coverage independently."""
import argparse
from pathlib import Path

from pyshacl import validate
from rdflib import Graph, Namespace, RDF

from .paths import GRAPH, SHAPES, COVERAGE_SHAPES, REPORTS

ACG = Namespace('urn:acg:ontology:')
SH = Namespace('http://www.w3.org/ns/shacl#')


def save_report(folder, name, report, text):
    folder.mkdir(parents=True, exist_ok=True)
    report.serialize(destination=folder / f'{name}.ttl', format='turtle')
    (folder / f'{name}.txt').write_text(text, encoding='utf-8')


def validate_file(graph_path, output_dir, strict=False):
    graph = Graph().parse(graph_path, format='turtle')
    if not any(graph.subjects(RDF.type, ACG.MCPServer)):
        raise ValueError('No MCPServer: refusing an empty or unrelated corpus')
    conforms, report, text = validate(graph, shacl_graph=str(SHAPES), inference='none', meta_shacl=True)
    save_report(output_dir, 'report', report, text)
    covered, quality_report, quality_text = validate(
        graph, shacl_graph=str(COVERAGE_SHAPES), inference='none', meta_shacl=True,
    )
    save_report(output_dir, 'coverage', quality_report, quality_text)
    missing = len(set(quality_report.objects(None, SH.focusNode)))
    print(f'Structure SHACL: {"PASS" if conforms else "FAIL"}')
    print(f'Task annotation coverage SHACL: {"PASS" if covered else str(missing) + " resource(s) unclassified"}')
    print(f'Reports: {output_dir}')
    print('A structural PASS does not mean that capability annotations are reviewed or complete.')
    return bool(conforms) and (bool(covered) if strict else True)


def validate_project(strict=False):
    return validate_file(GRAPH, REPORTS / 'validation/unified', strict)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('graph', type=Path, nargs='?', default=GRAPH)
    parser.add_argument('--output', type=Path, default=REPORTS / 'validation/unified')
    parser.add_argument('--strict', action='store_true')
    args = parser.parse_args()
    raise SystemExit(0 if validate_file(args.graph, args.output, args.strict) else 1)


def ontology_check():
    """Audit the local vocabulary contract; not an OWL consistency proof."""
    import hashlib
    import json
    import re
    from collections import Counter
    from rdflib import Literal, OWL, RDFS, SKOS, URIRef, XSD
    from .paths import ROOT, ONTOLOGY

    ontology = Graph().parse(ONTOLOGY, format='turtle')
    data = Graph().parse(GRAPH, format='turtle')
    vocabulary_path = ROOT/'ontology/capabilities_v1.ttl'
    vocabulary = Graph().parse(vocabulary_path, format='turtle')
    shapes = Graph().parse(SHAPES) + Graph().parse(COVERAGE_SHAPES)
    errors, warnings = [], []
    base = str(ACG)
    declared = set(ontology.subjects())
    used = {value for graph in (data, shapes) for triple in graph for value in triple
            if isinstance(value, URIRef) and str(value).startswith(base)}
    for path in (ROOT/'queries').glob('*.rq'):
        used.update(ACG[name] for name in re.findall(r'(?<![\w:])acg:([A-Za-z][\w-]*)', path.read_text()))
    for term in sorted(used-declared):
        errors.append(dict(check='undeclared_term', term=str(term)))
    object_properties = set(ontology.subjects(RDF.type, OWL.ObjectProperty))
    datatype_properties = set(ontology.subjects(RDF.type, OWL.DatatypeProperty))
    properties = object_properties | datatype_properties | set(ontology.subjects(RDF.type, RDF.Property))
    classes = set(ontology.subjects(RDF.type, OWL.Class)) | set(ontology.subjects(RDF.type, RDFS.Class))
    for predicate in set(data.predicates()):
        if str(predicate).startswith(base) and predicate not in properties:
            errors.append(dict(check='undeclared_property_role', term=str(predicate)))
    for cls in set(data.objects(None, RDF.type)):
        if str(cls).startswith(base) and cls not in classes:
            errors.append(dict(check='undeclared_class_role', term=str(cls)))
    for prop in object_properties & datatype_properties:
        errors.append(dict(check='conflicting_property_types', term=str(prop)))
    for subject, predicate, obj in data:
        wrong = ((predicate in object_properties and isinstance(obj, Literal)) or
                 (predicate in datatype_properties and not isinstance(obj, Literal)))
        if wrong:
            errors.append(dict(check='property_value_kind', subject=str(subject), term=str(predicate)))
    # Domain/range are inference rules, not closed-world validation constraints.
    # Flag unintended additional typing without claiming logical inconsistency.
    type_cache = {}
    def types(node):
        if node not in type_cache:
            explicit = set(data.objects(node, RDF.type)) | set(ontology.objects(node, RDF.type))
            type_cache[node] = explicit | {parent for cls in explicit
                for parent in ontology.transitive_objects(cls, RDFS.subClassOf)}
        return type_cache[node]
    for predicate, expected in ontology.subject_objects(RDFS.domain):
        missing = [str(s) for s in set(data.subjects(predicate, None)) if expected not in types(s)]
        if missing:
            warnings.append(dict(check='domain_additional_typing', term=str(predicate),
                                 expected=str(expected), count=len(missing), examples=sorted(missing)[:3]))
    for predicate, expected in ontology.subject_objects(RDFS.range):
        for obj in set(data.objects(None, predicate)):
            if str(expected).startswith(str(XSD)):
                valid = isinstance(obj, Literal) and (obj.datatype == expected or
                    (expected == XSD.string and obj.datatype is None and obj.language is None))
                if not valid:
                    errors.append(dict(check='datatype_range', term=str(predicate), value=str(obj)))
            elif isinstance(obj, URIRef) and str(expected).startswith(base) and expected not in types(obj):
                warnings.append(dict(check='range_additional_typing', term=str(predicate),
                                     expected=str(expected), value=str(obj)))
    concepts = set(vocabulary.subjects(RDF.type, SKOS.Concept))
    scheme = URIRef('urn:acg:vocabulary:v1:scheme')
    if (scheme, RDF.type, SKOS.ConceptScheme) not in vocabulary:
        errors.append(dict(check='missing_fixed_concept_scheme'))
    for concept in set(data.objects(None, ACG.assertedCapability)):
        if str(concept).startswith('urn:acg:vocabulary:v1:') and concept not in concepts:
            errors.append(dict(check='unknown_fixed_capability', term=str(concept)))
    notations = Counter(str(n) for c in concepts for n in vocabulary.objects(c, SKOS.notation))
    for notation, count in notations.items():
        if count > 1:
            errors.append(dict(check='duplicate_skos_notation', value=notation))
    if not concepts:
        errors.append(dict(check='empty_fixed_vocabulary'))
    for concept in sorted(concepts):
        labels = list(vocabulary.objects(concept, SKOS.prefLabel))
        if not labels or not all(isinstance(label, Literal) for label in labels) or len({label.language for label in labels}) != len(labels):
            errors.append(dict(check='skos_preferred_labels', term=str(concept)))
        if (concept, SKOS.inScheme, scheme) not in vocabulary or not any(vocabulary.objects(concept, SKOS.definition)):
            errors.append(dict(check='skos_definition_or_scheme', term=str(concept)))
        if any(concept in set(vocabulary.transitive_objects(parent, SKOS.broader))
               for parent in vocabulary.objects(concept, SKOS.broader)):
            errors.append(dict(check='skos_cycle', term=str(concept)))
        if (concept, SKOS.topConceptOf, scheme) in vocabulary and (scheme, SKOS.hasTopConcept, concept) not in vocabulary:
            errors.append(dict(check='skos_top_inverse', term=str(concept)))
    for concept in vocabulary.objects(scheme, SKOS.hasTopConcept):
        if concept not in concepts or (concept, SKOS.topConceptOf, scheme) not in vocabulary:
            errors.append(dict(check='skos_top_inverse', term=str(concept)))
    statements = set(data.subjects(RDF.type, ACG.SkillPropertyStatement))
    for statement in sorted(statements):
        triple = tuple(data.value(statement, p) for p in (RDF.subject, RDF.predicate, RDF.object))
        if any(term is None for term in triple) or triple not in data:
            errors.append(dict(check='statement_missing_direct_triple', term=str(statement)))
    report = dict(status='PASS' if not errors and not warnings else 'REVIEW',
        ontology_version=str(ontology.value(URIRef(base), OWL.versionInfo)),
        classes=len(set(ontology.subjects(RDF.type, OWL.Class))),
        properties=len(object_properties | datatype_properties),
        fixed_concepts=len(concepts), hierarchy_edges=len(list(vocabulary.triples((None,SKOS.broader,None)))),
        checked_property_statements=len(statements), errors=errors, warnings=warnings,
        input_sha256={str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                      for p in (ONTOLOGY, vocabulary_path, SHAPES, COVERAGE_SHAPES, GRAPH)},
        limits='Local term/type/domain/range/SKOS/materialization audit. Not OWL reasoning or semantic/human validation. Run validate --strict for SHACL and competency-questions for answers.')
    folder = REPORTS/'validation/ontology'
    folder.mkdir(parents=True, exist_ok=True)
    (folder/'summary.json').write_text(json.dumps(report, indent=2)+'\n')
    print(f'Ontology contract: {report["status"]}; errors={len(errors)}, warnings={len(warnings)}; {folder}')
    return not errors and not warnings


if __name__ == '__main__':
    main()
