"""One command for the project: build, inventory, validate, query and source updates."""
import argparse
from pathlib import Path


def main():
    from . import query
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='action', required=True)
    for action in ('build', 'inventory', 'validate', 'run'):
        command = commands.add_parser(action)
        if action in ('build', 'run'):
            command.add_argument('--refresh-selection', action='store_true')
        if action in ('validate', 'run'):
            command.add_argument('--strict', action='store_true', help='Fail if a resource has no task annotation')
    query_parser = commands.add_parser('query', help='Execute a SPARQL query from queries/')
    query.add_arguments(query_parser)
    override_parser = commands.add_parser('overrides', help='Trace, audit and reconstruct explicit capability rules')
    override_parser.add_argument('operation', choices=['bootstrap','audit','propose','refresh','record','rebuild'])
    override_parser.add_argument('--section', choices=['skills','tools','static_tools','entities'])
    override_parser.add_argument('--key')
    override_parser.add_argument('--proposal', type=Path)
    override_parser.add_argument('--replace', action='store_true', help='Explicitly restore ledger state over unrecorded file edits')
    extraction = commands.add_parser('extract-capabilities', help='Prepare or run fixed-vocabulary LLM extraction')
    mode = extraction.add_mutually_exclusive_group(required=True)
    mode.add_argument('--prepare', action='store_true')
    mode.add_argument('--run', action='store_true')
    mode.add_argument('--check', action='store_true', help='Check accessible models without generating text')
    extraction.add_argument('--api-format', choices=['openai-chat'])
    extraction.add_argument('--limit', type=int, help='Maximum Skills when preparing')
    extraction.add_argument('--evidence', choices=['auto','description'], default='auto', help='Evidence policy for prepared jobs')
    extraction.add_argument('--excluded', action='store_true', help='Prepare only currently excluded Skills')
    extraction.add_argument('--name', action='append', help='Exact unique Skill name to prepare; repeatable')
    extraction.add_argument('--entity', action='append', help='Canonical Skill identifier to prepare; repeatable')
    extraction.add_argument('--force', action='store_true', help='Rerun cached jobs; replace their active result only on success')
    extraction.add_argument('--max-jobs', type=int, help='Maximum new requests in this execution')
    commands.add_parser('competency-questions', help='Record execution coverage for the atomic competency catalogue')
    viewer = commands.add_parser('visualize', help='Export a self-contained offline RDF explorer')
    viewer.add_argument('--output', type=Path)
    discovery = commands.add_parser('discover', help='Inspect recorded capabilities/resources or serve them over MCP stdio')
    discovery.add_argument('operation', choices=['capabilities', 'find', 'resource', 'search', 'serve', 'demo'])
    discovery.add_argument('--graph', type=Path, default=query.GRAPH)
    discovery.add_argument('--vocabulary', choices=['fixed', 'legacy', 'all'], default='fixed')
    discovery.add_argument('--capability', help='Recorded concept identifier or fixed SKOS notation')
    discovery.add_argument('--kind', choices=['AgentSkill', 'MCPTool', 'MCPServer'], default='AgentSkill')
    discovery.add_argument('--top-k', type=int, default=10)
    discovery.add_argument('--resource-id', help='Canonical resource identifier returned by discovery')
    discovery.add_argument('--text', help='Natural-language request for search or demo; explicitly calls the configured remote LLM')
    discovery.add_argument('--output', type=Path, help='MCP demonstration transcript; default reports/discovery/demo.json')
    bench = commands.add_parser('benchmark', help='Measure offline pipeline stages and inventory repository files')
    bench.add_argument('--repetitions', type=int, default=1)
    evaluation = commands.add_parser('evaluate', help='Frozen discovery benchmark and public SkillsBench/MCP-Atlas inventory')
    evaluation.add_argument('operation', choices=['prepare','run','score','fetch-upstreams','fetch-embedding-model','native-prepare','native-reference','native-run','native-status'])
    evaluation.add_argument('--framework', choices=['skillsbench','mcp-atlas'], default='skillsbench')
    evaluation.add_argument('--snapshot', type=Path, default=Path('data/evaluation/discovery/snapshot-v2'))
    evaluation.add_argument('--tasks', type=Path, default=Path('data/evaluation/discovery/tasks.dev.json'))
    evaluation.add_argument('--run-dir', type=Path)
    evaluation.add_argument('--judgments', type=Path)
    evaluation.add_argument('--reference-kind', choices=['assistant-proposal', 'human'], default='assistant-proposal',
                            help='Scoring reference: unreviewed assistant proposals (default) or optional adjudicated human grades')
    evaluation.add_argument('--task-id', action='append', help='Select development tasks for evaluate run; repeatable')
    evaluation.add_argument('--with-embeddings', action='store_true', help='Add local CPU sentence-embedding cosine retrieval; model must be downloaded explicitly first')
    evaluation.add_argument('--embedding-config', type=Path, default=Path('config/embedding_model.json'))
    evaluation.add_argument('--condition', action='append', help='Native agent condition; repeatable')
    evaluation.add_argument('--max-turns', type=int, default=8, help='Bounded actor turns per native condition')
    commands.add_parser('analyze', help='Audit unanswered questions and saved LLM exclusions/suggestions offline')
    commands.add_parser('ontology-check', help='Audit ontology terms, data types, fixed SKOS and direct-property provenance')
    commands.add_parser('vocabulary', help='Export proposals clustering legacy tasks into the fixed SKOS v1 vocabulary')
    commands.add_parser('mappings', help='Refresh capability proposals from the entire database')
    commands.add_parser('database', help='Show counts for the single database and selected sample')
    import_parser = commands.add_parser('import', help='Synchronize both input sources into data/acg.sqlite3')
    import_parser.add_argument('--refresh-selection', action='store_true')
    commands.add_parser('normalize', help='Rebuild registry metadata from the existing cache, offline')
    collect_parser = commands.add_parser('collect', help='Refresh source snapshots over the network')
    collect_parser.add_argument('--source', choices=['curated', 'registry', 'skill-documents', 'gitskills-release', 'sun-releases'], required=True)
    collect_parser.add_argument('--registry-pages', type=int, default=5)
    collect_parser.add_argument('--limit', type=int, help='Maximum pinned Skill documents to collect')
    args = parser.parse_args()
    if args.action == 'discover':
        from .discovery import execute
        execute(args, discovery)
        return
    if args.action == 'ontology-check':
        from .validation import ontology_check
        raise SystemExit(0 if ontology_check() else 1)
    if args.action == 'evaluate':
        from . import evaluation
        if args.operation == 'prepare':
            evaluation.prepare(args.snapshot)
        elif args.operation == 'run':
            try:
                evaluation.run(args.snapshot, args.tasks, args.task_id,
                               args.embedding_config if args.with_embeddings else None)
            except (ValueError, RuntimeError, OSError) as exc:
                parser.error(str(exc))
        elif args.operation == 'score':
            if not args.run_dir or not args.judgments:
                parser.error('evaluate score requires --run-dir and --judgments')
            try:
                evaluation.score(args.run_dir, args.judgments, args.reference_kind)
            except ValueError as exc:
                parser.error(str(exc))
        elif args.operation == 'fetch-embedding-model':
            try:
                evaluation.fetch_embedding_model(args.embedding_config)
            except (ValueError, OSError) as exc:
                parser.error(str(exc))
        elif args.operation == 'native-prepare':
            from .native_evaluation import prepare
            prepare(args.framework)
        elif args.operation == 'native-reference':
            if args.framework == 'skillsbench':
                from .native_evaluation import reference
            else:
                from .native_mcp import reference
            reference()
        elif args.operation == 'native-run':
            if args.framework == 'skillsbench':
                from .native_evaluation import run_skills as run_native
            else:
                from .native_mcp import run as run_native
            run_native(args.snapshot,args.embedding_config,args.condition,args.max_turns)
        elif args.operation == 'native-status':
            from .native_evaluation import status
            status()
        else:
            evaluation.fetch_upstreams()
        return
    if args.action == 'overrides':
        from . import override_history as history
        if args.operation == 'propose':
            if not args.section or not args.key: parser.error('propose requires --section and --key')
            history.propose(args.section,args.key)
        elif args.operation in ('record','refresh'):
            if not args.proposal: parser.error('record/refresh requires --proposal')
            if args.operation == 'record': history.record(args.proposal)
            else: history.refresh_proposal(args.proposal)
        elif args.operation == 'rebuild': history.rebuild(args.replace)
        else: getattr(history,args.operation)()
        return
    if args.action == 'extract-capabilities':
        from .llm_extraction import prepare, extract, check_connection
        if (args.excluded or args.name or args.entity or args.limit is not None or args.evidence!='auto') and not args.prepare:
            parser.error('Skill selectors and --limit require --prepare')
        if (args.force or args.max_jobs is not None) and not args.run:
            parser.error('--force and --max-jobs require --run')
        if args.check:
            raise SystemExit(0 if check_connection() else 1)
        if args.prepare:
            prepare(args.limit,excluded=args.excluded,names=args.name,entity_ids=args.entity,evidence=args.evidence)
        else:
            if not args.api_format: parser.error('--api-format is required for a live run')
            extract(args.api_format,force=args.force,max_jobs=args.max_jobs)
        return
    if args.action == 'competency-questions':
        from .query import competency_report
        competency_report()
        return
    if args.action == 'visualize':
        from .visualization import export
        export(args.output)
        return
    if args.action == 'benchmark':
        from .benchmark import benchmark
        benchmark(args.repetitions)
        return
    if args.action == 'analyze':
        from .analysis import analyze
        analyze()
        return
    if args.action == 'vocabulary':
        from .vocabulary import cluster_capabilities
        cluster_capabilities()
        return
    if args.action == 'mappings':
        from .capabilities import generate_mappings
        generate_mappings()
        return
    if args.action == 'database':
        import json
        from .database import export_store_report
        print(json.dumps(export_store_report(), indent=2))
        return
    if args.action == 'import':
        from .database import synchronize
        synchronize(args.refresh_selection)
        return
    if args.action == 'query':
        query.execute(args, query_parser)
        return
    if args.action in ('normalize', 'collect'):
        if args.action == 'collect' and args.source == 'sun-releases':
            from .releases import collect
            collect()
        elif args.action == 'collect' and args.source == 'gitskills-release':
            from .gitskills_release import download
            download()
        elif args.action == 'collect' and args.source == 'skill-documents':
            from .skill_documents import collect_documents
            collect_documents(args.limit)
        elif args.action == 'collect' and args.source == 'curated':
            from .ingestion.curated import main as collect_curated
            collect_curated()
        else:
            from .ingestion.registry.run import main as registry
            registry(['--collect', '--registry-pages', str(args.registry_pages)] if args.action == 'collect' else [])
        from .database import synchronize
        synchronize()
        return
    if args.action in ('build', 'run'):
        from .build import build
        build(args.refresh_selection)
    if args.action in ('inventory', 'run'):
        from .inventory import inventory
        inventory()
    if args.action in ('validate', 'run'):
        from .validation import validate_project
        raise SystemExit(0 if validate_project(strict=args.strict) else 1)
