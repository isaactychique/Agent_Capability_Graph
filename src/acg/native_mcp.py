"""One public MCP-Atlas task, pinned local fixtures and real MCP tool execution."""
import asyncio
import csv
import json
import re
import shutil
from pathlib import Path
from contextlib import AsyncExitStack
from datetime import datetime, timedelta, timezone

from .paths import ROOT, REPORTS
from .evaluation import digest, save, read_snapshot, bm25, tokens, graph_score, sentence_embedding_scores, write_csv
from .native_evaluation import CACHE, NATIVE, ATLAS_REVISION, ATLAS_DATASET_REVISION, download, command, point, agent_loop

TASK_ID = '686d2c79e1db37ea23ddda26'


def profile():
    import duckdb
    folder = CACHE/'mcp-atlas'/ATLAS_DATASET_REVISION
    manifest = json.loads((folder/'manifest.json').read_text())
    parquet = folder/'MCP-Atlas.parquet'
    if digest(parquet) != manifest['artifacts']['MCP-Atlas.parquet']['sha256']:
        raise ValueError('MCP-Atlas dataset changed')
    row = duckdb.connect().execute('SELECT PROMPT,ENABLED_TOOLS,GTFA_CLAIMS,TRAJECTORY FROM read_parquet(?) WHERE TASK=?',
                                   [str(parquet),TASK_ID]).fetchone()
    if not row:
        raise ValueError('Pinned native task is missing')
    prompt, enabled, claims, trajectory = row
    recorded = sorted({call['function']['name'] for step in json.loads(trajectory) for call in step.get('tool_calls',[])})
    pins = folder/'git_submodule_info.csv'
    url = f'https://raw.githubusercontent.com/scaleapi/mcp-atlas/{ATLAS_REVISION}/services/agent-environment/data/repos/git_submodule_info.csv'
    if not pins.is_file():
        download(url,pins)
    with pins.open(newline='') as stream:
        repo,head,path = next(row for row in csv.reader(stream) if len(row)==3 and row[2]=='/data/repos/snake-game')
    if not re.fullmatch(r'https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\.git',repo) or not re.fullmatch('[a-f0-9]{40}',head):
        raise ValueError('Unexpected fixture repository declaration')
    return dict(task_id=TASK_ID,prompt=prompt,original_enabled_tools=json.loads(enabled),claims_text=claims,recorded_tool_names=recorded,
        expected_commit=re.search(r'[a-f0-9]{40}',claims).group(),
        expected_date=re.search(r'\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2}',claims).group(),
        fixture_repo=repo,fixture_head=head,fixture_path=path,repo_pin_source=url,repo_pin_sha256=digest(pins),
        dataset_revision=ATLAS_DATASET_REVISION,dataset_sha256=digest(parquet))


def image():
    data = profile()
    template = ROOT/f'reports/evaluation/upstreams/mcp-atlas/{ATLAS_REVISION}/services/agent-environment/src/agent_environment/mcp_server_template.json'
    servers = json.loads(template.read_text())['mcpServers']
    filesystem = servers['filesystem']['args'][0]
    git = servers['git']['args'][0]
    if not re.fullmatch(r'@modelcontextprotocol/server-filesystem@[0-9.]+',filesystem) or not re.fullmatch(r'mcp-server-git==[0-9.]+',git):
        raise ValueError('Unexpected pinned MCP package declaration')
    folder = NATIVE/'mcp-atlas/image'
    folder.mkdir(parents=True,exist_ok=True)
    dockerfile = folder/'Dockerfile'
    dockerfile.write_text('FROM node:22-bookworm-slim\n'
        'RUN apt-get update && apt-get install -y python3 python3-pip git && rm -rf /var/lib/apt/lists/*\n'
        f'RUN pip3 install --break-system-packages {git} mcp==1.30.0\n'
        f'RUN npm install --global {filesystem}\n'
        f"RUN mkdir -p /data/repos && git clone {data['fixture_repo']} {data['fixture_path']} && git -C {data['fixture_path']} checkout {data['fixture_head']}\n"
        'WORKDIR /data\nCMD ["sleep","infinity"]\n')
    tag = 'acg-mcp-atlas-snake:'+digest(dockerfile)[:12]
    if command(['docker','image','inspect',tag],check=False).returncode:
        result = command(['docker','build','--tag',tag,'--file',dockerfile,folder],timeout=600,check=False)
        (folder/'build.log').write_text(result.stdout+'\n'+result.stderr)
        if result.returncode:
            raise RuntimeError(f'MCP image build failed; see {folder / "build.log"}')
    data.update(image=tag,image_id=command(['docker','image','inspect',tag,'--format','{{.Id}}']).stdout.strip(),
        native_packages=dict(filesystem=filesystem,git=git),adapter_dockerfile_sha256=digest(dockerfile),
        template_sha256=digest(template),adaptation='Only filesystem and git servers; upstream package pins and repository HEAD retained. Python 3.11/Node22 mini-image and deterministic two-claim checker replace the full Atlas harness/judge.')
    return data


def start(tag):
    return command(['docker','run','--detach','--network','none','--memory','2g','--cpus','1',
        '--pids-limit','256','--cap-drop','ALL','--security-opt','no-new-privileges',
        '--label','acg.native=mcp-atlas',tag]).stdout.strip()


async def sessions(container, stack):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    result = {}
    declarations = {'filesystem':['mcp-server-filesystem','/data'],'git':['mcp-server-git']}
    for server,args in declarations.items():
        streams = await stack.enter_async_context(stdio_client(StdioServerParameters(command='docker',args=['exec','-i',container]+args)))
        session = await stack.enter_async_context(ClientSession(*streams,read_timeout_seconds=timedelta(seconds=30)))
        await session.initialize()
        for tool in (await session.list_tools()).tools:
            result[server+'_'+tool.name] = (session,tool)
    return result


def reference():
    data = image()
    folder = NATIVE/'mcp-atlas/reference'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    folder.mkdir(parents=True)
    container = start(data['image'])
    try:
        first = command(['docker','exec',container,'git','-C',data['fixture_path'],'log','--reverse','--format=%H|%aI']).stdout.splitlines()[0]
        commit,date = first.split('|')
        checks = dict(commit=commit==data['expected_commit'],date=datetime.fromisoformat(date)==datetime.fromisoformat(data['expected_date']))

        async def inspect():
            async with AsyncExitStack() as stack:
                available = await sessions(container,stack)
                return {name:dict(description=tool.description,input_schema=tool.inputSchema) for name,(_,tool) in available.items()}

        tools = asyncio.run(inspect())
        save(folder/'tool_schemas.json',tools)
        save(folder/'manifest.json',dict(profile=data,checks=checks,success=all(checks.values()),
            implementation_sha256=digest(__file__),tool_schemas_sha256=digest(folder/'tool_schemas.json'),
            scope='Pinned public MCP-Atlas task fixture checked against its two published values; real MCP initialization/listing. No agent outcome yet.'))
        point('mcp-atlas-reference',folder)
    finally:
        command(['docker','rm','--force',container],check=False)
    print(f'MCP-Atlas reference: {folder}; checks={checks}; native_tools={len(tools)}')
    return folder


def verify(final, data):
    try:
        answer = json.loads(re.search(r'\{.*\}',final or '',re.S).group())
    except (ValueError,TypeError,AttributeError):
        answer = {}
    checks = dict(commit=answer.get('commit')==data['expected_commit'],date=False)
    try:
        checks['date'] = datetime.fromisoformat(answer['date'].replace('Z','+00:00'))==datetime.fromisoformat(data['expected_date'])
    except (ValueError,TypeError,KeyError,AttributeError):
        pass
    return dict(checks=checks,claim_coverage=sum(checks.values())/2,task_success=all(checks.values()))


def run(snapshot, embedding_config, conditions=None, max_turns=8):
    if not 1 <= max_turns <= 30:
        raise ValueError('Native max_turns must be between 1 and 30')
    index = json.loads((NATIVE/'current.json').read_text())
    reference_folder = ROOT/index['mcp-atlas-reference']
    ref = json.loads((reference_folder/'manifest.json').read_text())
    if not ref['success']:
        raise ValueError('Native fixture reference must pass')
    data = ref['profile']
    if command(['docker','image','inspect',data['image'],'--format','{{.Id}}']).stdout.strip() != data['image_id']:
        raise ValueError('MCP runtime image changed since reference execution')
    schemas = json.loads((reference_folder/'tool_schemas.json').read_text())
    if digest(reference_folder/'tool_schemas.json') != ref['tool_schemas_sha256']:
        raise ValueError('Native MCP schemas changed')
    candidates,snapshot_metadata = read_snapshot(snapshot)
    qualified = {}
    for candidate in candidates:
        for server in ('filesystem','git'):
            if candidate['parent_id']==f'urn:acg:data:entity/{server}':
                name = server+'_'+candidate['name']
                if name in schemas:
                    qualified[candidate['id']] = name
    pool = [candidate for candidate in candidates if candidate['id'] in qualified]
    task = dict(id=TASK_ID,kind='MCPTool',text=data['prompt'],action_objects=[
        dict(action='read',object='git history'),dict(action='list',object='directory')])
    embedding,embedding_metadata = sentence_embedding_scores(pool,[task],embedding_config)
    scores = {'bm25':bm25(task['text'],[c['name']+'\n'+'\n'.join(c['descriptions']) for c in pool]),
        'declared_tags':[len(set(tokens(task['text']))&set(tokens(' '.join(c['tags'])))) for c in pool],
        'graph_manual_intent':[graph_score(task,c) for c in pool],
        'embedding_cosine':[embedding[TASK_ID][c['id']] for c in pool]}
    folder = NATIVE/'mcp-atlas/runs'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    folder.mkdir(parents=True)
    chosen = conditions or ['none','full_catalog','bm25','declared_tags','graph_manual_intent','graph_auto_intent','embedding_cosine','reference_tools']
    if not chosen or len(set(chosen)) != len(chosen) or set(chosen)-set(scores)-{'graph_auto_intent','none','full_catalog','reference_tools'}:
        raise ValueError('Unknown or repeated native condition')
    automatic_intent = None
    intent_error = None
    if 'graph_auto_intent' in chosen:
        from .intent import native_scores
        try:
            scores['graph_auto_intent'], automatic_intent = native_scores(pool, data['prompt'], 'MCPTool')
        except (ValueError, RuntimeError) as exc:
            intent_error = str(exc)
    shutil.copyfile(__file__,folder/'runner_source.py')
    shutil.copyfile(Path(__file__).with_name('native_evaluation.py'),folder/'shared_runner_source.py')
    shutil.copyfile(Path(__file__).with_name('evaluation.py'),folder/'baseline_source.py')
    # Older fixture-only references can be refreshed without rebuilding the image.
    recorded_tools = data.get('recorded_tool_names') or profile()['recorded_tool_names']
    save(folder/'manifest.json',dict(framework='mcp-atlas',profile=data,reference_tool_names=recorded_tools,
        snapshot_sha256=snapshot_metadata['candidate_sha256'],mapping=qualified,
        mapping_status='Exact parent/name overlap with live pinned tool interfaces; local source revisions are not asserted identical.',
        embedding=embedding_metadata,manual_graph_intent=task['action_objects'],automatic_graph_intent=automatic_intent,
        automatic_intent_error=intent_error,top_k=5,max_turns=max_turns,eligible_candidates=len(pool),
        implementation_sha256=digest(__file__),conditions=chosen,
        scope='Adapted single native task, local filesystem/git subset; tool pool differs from original ENABLED_TOOLS. Not full Atlas harness, judge or leaderboard.'))
    write_csv(folder/'retrieval_rankings.csv',['method','rank','resource_id','name','score','returned'],[
        dict(method=method,rank=rank,resource_id=candidate['id'],name=candidate['name'],score=value,returned=value>0)
        for method,values in scores.items()
        for rank,(candidate,value) in enumerate(sorted(zip(pool,values),key=lambda row:(-row[1],row[0]['id'])),1)])
    results = []
    for condition in chosen:
        if condition == 'graph_auto_intent' and intent_error:
            output = folder/condition
            output.mkdir()
            result = dict(condition=condition, selected_tools=[], status='intent_error',
                          error=intent_error, verification=dict(task_success=None))
            results.append(result)
            save(output/'result.json', result)
            save(folder/'results.json', results)
            print(f'{condition}: intent_error; task_success=None', flush=True)
            continue
        if condition in scores:
            ranked = sorted(zip(pool,scores[condition]),key=lambda row:(-row[1],row[0]['id']))
            names = [qualified[c['id']] for c,value in ranked[:5] if value>0]
        elif condition=='reference_tools':
            names = recorded_tools
        elif condition=='none':
            names = []
        elif condition=='full_catalog':
            names = sorted(qualified.values())
        else:
            raise ValueError('Unknown native condition')
        output = folder/condition
        output.mkdir()
        container = start(data['image'])
        try:
            async def act():
                async with AsyncExitStack() as stack:
                    available = await sessions(container,stack)
                    tools = [dict(type='function',function=dict(name=name,description=schemas[name]['description'] or '',parameters=schemas[name]['input_schema'])) for name in names]

                    async def call(name,arguments):
                        if name not in names:
                            raise ValueError('Tool was not selected')
                        session,tool = available[name]
                        reply = await session.call_tool(tool.name,arguments)
                        return json.dumps(reply.model_dump(mode='json',exclude_none=True),ensure_ascii=False)

                    prompt = data['prompt']+'\nReturn your final answer as JSON with keys "commit" (full identifier) and "date" (ISO 8601 including timezone).'
                    return await agent_loop(prompt,tools,call,max_turns,output/'conversation.json',
                        system_prompt='Complete the user task using only the available MCP tools. Ground the final JSON answer in their outputs. If the required information cannot be accessed, return null values.')

            try:
                actor = asyncio.run(act())
                save(output/'conversation.json',actor)
                result = dict(condition=condition,selected_tools=names,status='completed',actor_status=actor['status'],
                    observed_reference_tool_coverage=len(set(names)&set(recorded_tools))/len(recorded_tools),
                    verification=verify(actor['final'],data),usage=actor['usage'])
                if condition == 'graph_auto_intent':
                    result['intent'] = automatic_intent
                    result['total_usage_including_intent'] = {
                        name: actor['usage'].get(name, 0)+automatic_intent['usage'].get(name, 0)
                        for name in set(actor['usage']) | set(automatic_intent['usage'])
                        if type(actor['usage'].get(name, 0)) is int and type(automatic_intent['usage'].get(name, 0)) is int}
            except Exception as exc:
                result = dict(condition=condition,selected_tools=names,status='environment_error',error_type=type(exc).__name__,
                    error_code=getattr(exc,'code',None),verification=dict(task_success=None))
            results.append(result)
            save(output/'result.json',result)
            save(folder/'results.json',results)
            print(f'{condition}: {result["status"]}; task_success={result["verification"]["task_success"]}',flush=True)
            if result['status']=='environment_error':
                break
        finally:
            command(['docker','rm','--force',container],check=False)
    write_csv(folder/'summary.csv',['condition','status','task_success','claim_coverage','selected_tools'],
        [dict(condition=r['condition'],status=r['status'],task_success=r['verification']['task_success'],
              claim_coverage=r['verification'].get('claim_coverage'),selected_tools=';'.join(r['selected_tools'])) for r in results])
    point('mcp-atlas-automatic-intent' if chosen == ['graph_auto_intent'] else 'mcp-atlas-agent',folder)
    print(f'Adapted MCP-Atlas comparison: {folder}')
    return folder
