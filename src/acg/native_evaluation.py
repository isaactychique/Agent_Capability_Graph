"""Pinned native-task assets and bounded execution adapters for external evaluation."""
import hashlib
import json
import asyncio
import re
import subprocess
import zipfile
import shutil
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

from .paths import ROOT, REPORTS
from .evaluation import digest, save

SKILLSBENCH_REVISION = 'c4fd665ad7221c9071263668fd77adf6ad3703d7'
ATLAS_REVISION = 'a0b3c97962e5b5e5b5dd7c519cdd699e9804ac16'
ATLAS_DATASET_REVISION = '8c563b55d7c967755f474299848049834d624617'
CACHE = ROOT/'data/evaluation/native/upstreams'
DELIVERIES = REPORTS/'evaluation/native/deliveries'
NATIVE = REPORTS/'evaluation/native'


def command(args, timeout=60, check=True):
    result = subprocess.run([str(value) for value in args], capture_output=True, text=True, timeout=timeout)
    if check and result.returncode:
        raise RuntimeError(f'{args[0]} failed ({result.returncode}): {(result.stderr or result.stdout)[-1500:]}')
    return result


def point(key, folder):
    path = NATIVE/'current.json'
    index = json.loads(path.read_text()) if path.exists() else {}
    index[key] = str(folder.relative_to(ROOT))
    save(path, index)


def task_source():
    folder = CACHE/'skillsbench'/SKILLSBENCH_REVISION/'offer-letter-generator'
    manifest = json.loads((folder/'manifest.json').read_text())
    for name, metadata in manifest['artifacts'].items():
        if digest(folder/name) != metadata['sha256']:
            raise ValueError(f'Native task artifact changed: {name}')
    return folder, manifest


def skills_image():
    folder, source = task_source()
    adapter = NATIVE/'skillsbench/image'
    adapter.mkdir(parents=True, exist_ok=True)
    original = (folder/'environment/Dockerfile').read_text()
    # Keep upstream task/check logic; preinstall verifier dependencies for offline execution.
    dockerfile = adapter/'Dockerfile'
    dockerfile.write_text(original+'\nRUN pip3 install --break-system-packages pytest==8.4.1\n')
    tag = 'acg-skillsbench-offer-letter:'+digest(dockerfile)[:12]
    existing = command(['docker','image','inspect',tag,'--format','{{.Id}}'], check=False)
    if existing.returncode:
        result = command(['docker','build','--tag',tag,'--file',dockerfile,folder/'environment'], timeout=600, check=False)
        (adapter/'build.log').write_text(result.stdout+'\n'+result.stderr)
        if result.returncode:
            raise RuntimeError(f'Native image build failed; see {adapter / "build.log"}')
    image_id = command(['docker','image','inspect',tag,'--format','{{.Id}}']).stdout.strip()
    return tag, image_id, dict(source=source, adapter_dockerfile_sha256=digest(dockerfile),
        adaptation='Original task inputs/oracle/verifier Python unchanged; pytest preinstalled and invoked directly instead of the upstream apt/curl/uv shell wrapper.')


def start_container(tag):
    return command(['docker','run','--detach','--network','none','--memory','4g','--cpus','1',
        '--pids-limit','256','--cap-drop','ALL','--security-opt','no-new-privileges',
        '--label','acg.native=skillsbench',tag,'sleep','infinity']).stdout.strip()


def verify_offer(container, output):
    import xml.etree.ElementTree as ET
    folder, _ = task_source()
    artifact = command(['docker','cp',f'{container}:/root/offer_letter_filled.docx',output/'offer_letter_filled.docx'],check=False)
    image = command(['docker','inspect',container,'--format','{{.Image}}']).stdout.strip()
    checker = start_container(image)
    try:
        if artifact.returncode == 0:
            command(['docker','cp',output/'offer_letter_filled.docx',f'{checker}:/root/offer_letter_filled.docx'])
        command(['docker','cp',folder/'verifier/test_outputs.py',f'{checker}:/tmp/acg_native_verifier.py'])
        result = command(['docker','exec',checker,'python3','-m','pytest','/tmp/acg_native_verifier.py',
                          '-rA','-v','--junitxml=/tmp/acg_native_results.xml'], check=False)
        (output/'verifier.log').write_text(result.stdout+'\n'+result.stderr)
        command(['docker','cp',f'{checker}:/tmp/acg_native_results.xml',output/'verifier.xml'])
    finally:
        command(['docker','rm','--force',checker],check=False)
    suites = list(ET.parse(output/'verifier.xml').getroot().iter('testsuite'))
    counts = {name:sum(int(suite.get(name,'0')) for suite in suites) for name in ('tests','failures','errors','skipped')}
    return dict(exit_code=result.returncode, counts=counts,
        isolation='Fresh checker container, original input fixtures, output artifact only',
        success=result.returncode == 0 and counts['tests'] > 0 and not counts['skipped'],
        output_sha256=digest(output/'offer_letter_filled.docx') if artifact.returncode == 0 else None,
        verifier_sha256=digest(folder/'verifier/test_outputs.py'))


def reference():
    tag, image_id, provenance = skills_image()
    output = NATIVE/'skillsbench/reference'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    output.mkdir(parents=True)
    container = start_container(tag)
    try:
        folder, _ = task_source()
        command(['docker','cp',folder/'oracle/solve.sh',f'{container}:/tmp/acg_oracle.sh'])
        oracle = command(['docker','exec',container,'bash','/tmp/acg_oracle.sh'],check=False)
        (output/'oracle.log').write_text(oracle.stdout+'\n'+oracle.stderr)
        verification = verify_offer(container, output)
        report = dict(framework='skillsbench', task='offer-letter-generator', kind='oracle_reference',
            image=tag, image_id=image_id, oracle_exit_code=oracle.returncode,
            verification=verification, provenance=provenance,
            scope='Adapted execution of pinned native task and unchanged verifier; not the BenchFlow runner or a leaderboard score.')
        save(output/'manifest.json', report)
        point('skillsbench-reference', output)
    finally:
        command(['docker','rm','--force',container],check=False)
    print(f'SkillsBench reference: {output}; success={verification["success"]}; checks={verification["counts"]}')
    return output


def eligible_packages(snapshot):
    from .evaluation import read_snapshot
    from .rdf.curated import entity_uri
    candidates, metadata = read_snapshot(snapshot)
    records = json.loads((ROOT/'data/imports/curated/records.json').read_text())['records']
    packages = {}
    for record in records:
        fields = {field['field']:field['value'] for field in record['fields']}
        value = fields.get('package_archive')
        if record['type'] != 'AgentSkill' or not value or not (ROOT/value).is_file():
            continue
        archive = ROOT/value
        with zipfile.ZipFile(archive) as zipped:
            files = [item.filename for item in zipped.infolist() if not item.is_dir()]
            roots = {str(Path(name).parent) for name in files if name.endswith('/SKILL.md')}
            if len(roots) != 1:
                continue
            prefix = roots.pop()+'/'
            relative = {name[len(prefix):] for name in files if name.startswith(prefix)}
            if relative != set(fields.get('bundled_files',[])):
                continue
        packages[str(entity_uri(record['id']))] = dict(archive=value, sha256=digest(archive),
            prefix=prefix, revision=record.get('revision'), files=len(relative))
    pool = [candidate for candidate in candidates if candidate['kind']=='AgentSkill' and candidate['id'] in packages]
    return pool, packages, metadata


def extract_package(metadata):
    folder = ROOT/'data/evaluation/native/packages'/metadata['sha256']
    if digest(ROOT/metadata['archive']) != metadata['sha256']:
        raise ValueError('Skill archive changed after candidate selection')
    if (folder/'SKILL.md').is_file():
        with zipfile.ZipFile(ROOT/metadata['archive']) as zipped:
            expected = {item.filename[len(metadata['prefix']):]:item for item in zipped.infolist()
                        if not item.is_dir() and item.filename.startswith(metadata['prefix'])}
            actual = {str(path.relative_to(folder)) for path in folder.rglob('*') if path.is_file()}
            if actual != set(expected) or any(digest(folder/name) != hashlib.sha256(zipped.read(item)).hexdigest() for name,item in expected.items()):
                raise ValueError('Extracted Skill cache changed; reset that derived cache before running')
        return folder
    folder.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(ROOT/metadata['archive']) as zipped:
        for item in zipped.infolist():
            if item.is_dir() or not item.filename.startswith(metadata['prefix']):
                continue
            relative = Path(item.filename[len(metadata['prefix']):])
            if relative.is_absolute() or '..' in relative.parts or (item.external_attr>>16)&0o170000 == 0o120000:
                raise ValueError('Unsafe Skill package member')
            target = folder/relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(zipped.read(item))
    return folder


async def agent_loop(prompt, tools, call, max_turns=8, checkpoint=None, system_prompt=None):
    """One fixed bounded actor; keys stay in the host request header, never in logs."""
    from .llm_extraction import connection_settings
    endpoint, model, key, effort = connection_settings()
    messages = [dict(role='system',content=system_prompt or 'Complete the user task using the provided tools. Selected Skill text is supporting task context; package files are in /skills. Input files are in /root. Save requested outputs before finishing.'),
                dict(role='user',content=prompt)]
    trace, total_usage, used_calls = [], {}, 0

    def complete():
        payload = dict(model=model,messages=messages,temperature=0,
                       max_tokens=4096,reasoning_effort=effort or 'low')
        if tools:
            payload['tools'] = tools
        headers = {'Content-Type':'application/json'}
        if key:
            headers['Authorization'] = 'Bearer '+key
        with urlopen(Request(endpoint,data=json.dumps(payload).encode(),headers=headers),timeout=120) as response:
            return json.load(response)

    for turn in range(max_turns):
        from urllib.error import HTTPError
        for attempt in range(3):
            try:
                response = await asyncio.to_thread(complete)
                break
            except HTTPError as exc:
                if exc.code != 429 or attempt == 2:
                    raise
                try:
                    delay = min(30,max(1,float(exc.headers.get('Retry-After',20*(attempt+1)))))
                except ValueError:
                    delay = 30
                trace.append(dict(event='rate_limit_retry',turn=turn+1,attempt=attempt+1,delay_seconds=delay))
                await asyncio.sleep(delay)
        message = response['choices'][0]['message']
        for name,value in response.get('usage',{}).items():
            if isinstance(value,int):
                total_usage[name] = total_usage.get(name,0)+value
        actor = {key:value for key,value in message.items() if key in ('role','content','tool_calls','reasoning_content') and value is not None}
        actor.setdefault('role','assistant')
        messages.append(actor)
        calls = message.get('tool_calls') or []
        trace.append(dict(turn=turn+1,response_id=response.get('id'),resolved_model=response.get('model'),message=actor,usage=response.get('usage')))
        if not calls:
            return dict(status='finished',final=message.get('content'),messages=messages,trace=trace,
                        usage=total_usage,model=model,reasoning_effort=effort or 'low',max_turns=max_turns)
        for tool in calls:
            if used_calls >= 16:
                return dict(status='tool_limit',final=None,messages=messages,trace=trace,usage=total_usage,
                            model=model,reasoning_effort=effort or 'low',max_turns=max_turns)
            used_calls += 1
            try:
                result = await call(tool['function']['name'],json.loads(tool['function']['arguments']))
            except Exception as exc:
                result = 'Tool execution error: '+type(exc).__name__
            messages.append(dict(role='tool',tool_call_id=tool['id'],content=str(result)[:20000]))
        if checkpoint:
            save(checkpoint,dict(status='in_progress',messages=messages,trace=trace,usage=total_usage,model=model))
    return dict(status='turn_limit',final=None,messages=messages,trace=trace,usage=total_usage,
                model=model,reasoning_effort=effort or 'low',max_turns=max_turns)


def run_skills(snapshot, embedding_config, conditions=None, max_turns=8):
    from .evaluation import bm25, tokens, graph_score, sentence_embedding_scores, write_csv
    if not 1 <= max_turns <= 30:
        raise ValueError('Native max_turns must be between 1 and 30')
    index = json.loads((NATIVE/'current.json').read_text())
    reference_report = json.loads((ROOT/index['skillsbench-reference']/'manifest.json').read_text())
    if not reference_report['verification']['success']:
        raise ValueError('Native oracle reference must pass before agent comparisons')
    folder, source = task_source()
    prompt = (folder/'task.md').read_text().split('---',2)[2].strip()
    pool, packages, snapshot_metadata = eligible_packages(snapshot)
    task = dict(id='skillsbench-offer-letter',kind='AgentSkill',text=prompt,
                capabilities=['urn:acg:vocabulary:v1:document-processing'])
    embedding, embedding_metadata = sentence_embedding_scores(pool,[task],embedding_config)
    scores = {
        'bm25':bm25(prompt,[candidate['name']+'\n'+'\n'.join(candidate['descriptions']) for candidate in pool]),
        'declared_tags':[len(set(tokens(prompt)) & set(tokens(' '.join(candidate['tags'])))) for candidate in pool],
        'graph_manual_intent':[graph_score(task,candidate) for candidate in pool],
        'embedding_cosine':[embedding[task['id']][candidate['id']] for candidate in pool],
    }
    tag, image_id = reference_report['image'], reference_report['image_id']
    actual_image = command(['docker','image','inspect',tag,'--format','{{.Id}}']).stdout.strip()
    if actual_image != image_id:
        raise ValueError('Docker image changed since the oracle run')
    output = NATIVE/'skillsbench/runs'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    output.mkdir(parents=True)
    shutil.copyfile(__file__,output/'runner_source.py')
    shutil.copyfile(Path(__file__).with_name('evaluation.py'),output/'baseline_source.py')
    selected_conditions = conditions or ['none','bm25','declared_tags','graph_manual_intent','graph_auto_intent','embedding_cosine','upstream_skill']
    if not selected_conditions or len(set(selected_conditions)) != len(selected_conditions) or set(selected_conditions)-set(scores)-{'graph_auto_intent','none','upstream_skill'}:
        raise ValueError('Unknown or repeated native condition')
    automatic_intent = None
    intent_error = None
    if 'graph_auto_intent' in selected_conditions:
        from .intent import native_scores
        try:
            scores['graph_auto_intent'], automatic_intent = native_scores(pool, prompt, 'AgentSkill')
        except (ValueError, RuntimeError) as exc:
            intent_error = str(exc)
    save(output/'manifest.json',dict(framework='skillsbench',task_id='offer-letter-generator',
        revision=SKILLSBENCH_REVISION,snapshot_sha256=snapshot_metadata['candidate_sha256'],
        source=source,image_id=image_id,eligible_candidate_ids=[c['id'] for c in pool],
        eligible_packages=packages,embedding=embedding_metadata,manual_graph_intent=task['capabilities'],
        automatic_graph_intent=automatic_intent,automatic_intent_error=intent_error,
        top_k=1,max_turns=max_turns,conditions=selected_conditions,implementation_sha256=digest(__file__),
        resource_presentation='Selected SKILL.md text in user context plus complete package files in /skills; empty selection has no Skill context.',
        scope='Adapted native task/verifier; local package-complete candidate subset, manually specified KG intent, one task and one run per condition.'))
    write_csv(output/'retrieval_rankings.csv',['method','rank','resource_id','name','score','returned'],[
        dict(method=method,rank=rank,resource_id=candidate['id'],name=candidate['name'],score=value,returned=value>0)
        for method,values in scores.items()
        for rank,(candidate,value) in enumerate(sorted(zip(pool,values),key=lambda row:(-row[1],row[0]['id'])),1)])
    summaries = []
    terminal = [dict(type='function',function=dict(name='run_command',description='Run a command inside the isolated task container.',
        parameters={'type':'object','properties':{'command':{'type':'string'}},'required':['command'],'additionalProperties':False}))]
    for condition in selected_conditions:
        if condition == 'graph_auto_intent' and intent_error:
            result_folder = output/condition
            result_folder.mkdir()
            summary = dict(condition=condition, selected_resources=[], status='intent_error',
                           error=intent_error, task_success=None, verifier={})
            summaries.append(summary)
            save(result_folder/'result.json', summary)
            save(output/'results.json', summaries)
            print(f'{condition}: intent_error; task_success=None', flush=True)
            continue
        if condition not in list(scores)+['none','upstream_skill']:
            raise ValueError('Unknown native condition')
        result_folder = output/condition
        result_folder.mkdir()
        selected = []
        if condition in scores:
            ranked = sorted(zip(pool,scores[condition]),key=lambda row:(-row[1],row[0]['id']))
            selected = [candidate for candidate,value in ranked[:1] if value>0]
        container = start_container(tag)
        try:
            skill_context = []
            command(['docker','exec',container,'mkdir','-p','/skills'])
            if condition=='upstream_skill':
                command(['docker','cp',folder/'environment/skills/docx',f'{container}:/skills/docx'])
                skill_context.append(dict(name='upstream-docx',path='/skills/docx',instructions=(folder/'environment/skills/docx/SKILL.md').read_text()))
            for candidate in selected:
                package = extract_package(packages[candidate['id']])
                slug = re.sub(r'[^a-zA-Z0-9_-]','_',candidate['name'])
                command(['docker','cp',package,f'{container}:/skills/{slug}'])
                skill_context.append(dict(id=candidate['id'],name=candidate['name'],path='/skills/'+slug,instructions=(package/'SKILL.md').read_text()))

            async def invoke(name, arguments):
                if name != 'run_command' or not isinstance(arguments.get('command'),str):
                    raise ValueError('Invalid terminal tool call')
                result = await asyncio.to_thread(command,['docker','exec',container,'timeout','30','bash','-lc',arguments['command']],40,False)
                return f'exit_code={result.returncode}\n{result.stdout}\n{result.stderr}'

            try:
                actor_prompt = prompt+'\n\nSelected Skill packages (supporting context):\n'+json.dumps(skill_context,ensure_ascii=False)
                actor = asyncio.run(agent_loop(actor_prompt,terminal,invoke,max_turns,result_folder/'conversation.json'))
                save(result_folder/'conversation.json',actor)
                verification = verify_offer(container,result_folder)
                summary = dict(condition=condition,selected_resources=[c['id'] for c in selected],
                    actor_status=actor['status'],task_success=verification['success'],
                    verifier=verification,usage=actor['usage'],status='completed')
                if condition == 'graph_auto_intent':
                    summary['intent'] = automatic_intent
                    summary['total_usage_including_intent'] = {
                        name: actor['usage'].get(name, 0)+automatic_intent['usage'].get(name, 0)
                        for name in set(actor['usage']) | set(automatic_intent['usage'])
                        if type(actor['usage'].get(name, 0)) is int and type(automatic_intent['usage'].get(name, 0)) is int}
            except Exception as exc:
                # Never persist raw request headers or provider error response bodies.
                summary = dict(condition=condition,selected_resources=[c['id'] for c in selected],
                    status='environment_error',error_type=type(exc).__name__,error_code=getattr(exc,'code',None),task_success=None)
            save(result_folder/'result.json',summary)
            summaries.append(summary)
            save(output/'results.json',summaries)
            print(f'{condition}: {summary["status"]}; task_success={summary["task_success"]}',flush=True)
            if summary['status']=='environment_error':
                break
        finally:
            command(['docker','rm','--force',container],check=False)
    write_csv(output/'summary.csv',['condition','status','task_success','actor_status','selected_resources'],
              [dict(condition=r['condition'],status=r['status'],task_success=r['task_success'],
                    actor_status=r.get('actor_status',''),selected_resources=';'.join(r['selected_resources'])) for r in summaries])
    point('skillsbench-automatic-intent' if selected_conditions == ['graph_auto_intent'] else 'skillsbench-agent',output)
    print(f'Adapted SkillsBench comparison: {output}')
    return output


def status():
    """Show saved outcomes and refresh the comparison table, without live calls."""
    from .evaluation import write_csv
    path = NATIVE/'current.json'
    if not path.exists():
        raise ValueError('No native pilot results available')
    rows, sources = [], {}
    for label,relative in json.loads(path.read_text()).items():
        folder = ROOT/relative
        print(f'\n{label}: {relative}')
        if (folder/'results.json').is_file():
            sources[relative] = dict(manifest_sha256=digest(folder/'manifest.json'),results_sha256=digest(folder/'results.json'))
            for result in json.loads((folder/'results.json').read_text()):
                verification = result.get('verifier',result.get('verification',{}))
                success = result.get('task_success',verification.get('task_success'))
                counts = verification.get('counts')
                detail = f"; checks={counts['tests']-counts['failures']-counts['errors']-counts['skipped']}/{counts['tests']}" if counts else ''
                print(f"  {result['condition']}: {result['status']}; task_success={success}{detail}")
                rows.append(dict(framework='skillsbench' if label.startswith('skillsbench') else 'mcp-atlas',
                    condition=result['condition'],status=result['status'],task_success=success,
                    checks_passed=counts['tests']-counts['failures']-counts['errors']-counts['skipped'] if counts else '',
                    checks_total=counts['tests'] if counts else '',claim_coverage=verification.get('claim_coverage',''),
                    observed_reference_tool_coverage=result.get('observed_reference_tool_coverage',''),
                    provided_resources=1 if result['condition']=='upstream_skill' else len(result.get('selected_resources',result.get('selected_tools',[]))),
                    prompt_tokens=result.get('usage',{}).get('prompt_tokens',''),
                    selector_prompt_tokens=result.get('intent',{}).get('usage',{}).get('prompt_tokens','' if result['condition']=='graph_auto_intent' else 0),
                    total_prompt_tokens=result.get('total_usage_including_intent',result.get('usage',{})).get('prompt_tokens',''),
                    post_hoc_control='full-catalog-control' in label,run=relative))
        else:
            manifest = json.loads((folder/'manifest.json').read_text())
            print('  reference_success='+str(manifest.get('success',manifest.get('verification',{}).get('success'))))
    if rows:
        write_csv(NATIVE/'summary.csv',list(rows[0]),rows)
        save(NATIVE/'summary.json',dict(created_at_utc=datetime.now(timezone.utc).isoformat(),sources=sources,rows=rows,
            scope='One adapted task per framework, one trial per condition; not aggregate benchmark accuracy. Full-catalog control was added post hoc.'))
        print(f'\nComparison table: {NATIVE / "summary.csv"}')


def download(url, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix+'.part')
    with urlopen(Request(url, headers={'User-Agent':'ACG-native-evaluation'}), timeout=60) as response, temporary.open('wb') as stream:
        for block in iter(lambda: response.read(1024*1024), b''):
            stream.write(block)
    temporary.replace(destination)
    return dict(url=url, sha256=digest(destination), bytes=destination.stat().st_size)


def prepare(framework):
    """Download source data only; upstream scripts are not executed here."""
    if framework == 'skillsbench':
        revision = SKILLSBENCH_REVISION
        folder = CACHE/framework/revision/'offer-letter-generator'
        tree_url = f'https://api.github.com/repos/benchflow-ai/skillsbench/git/trees/{revision}?recursive=1'
        with urlopen(Request(tree_url, headers={'User-Agent':'ACG-native-evaluation'}), timeout=60) as response:
            tree = json.load(response)
        if tree.get('truncated'):
            raise ValueError('Incomplete SkillsBench tree')
        prefix = 'tasks/offer-letter-generator/'
        artifacts = {}
        for entry in tree['tree']:
            if entry['type'] != 'blob' or not entry['path'].startswith(prefix):
                continue
            relative = entry['path'][len(prefix):]
            if '..' in Path(relative).parts or Path(relative).is_absolute():
                raise ValueError('Unexpected upstream artifact path')
            url = f"https://raw.githubusercontent.com/benchflow-ai/skillsbench/{revision}/{entry['path']}"
            artifacts[relative] = download(url, folder/relative)
        manifest = dict(framework=framework, revision=revision, task_id='offer-letter-generator',
            source_tree_url=tree_url, artifacts=artifacts, cache=str(folder.relative_to(ROOT)),
            execution_status='prepared_not_executed')
    elif framework == 'mcp-atlas':
        revision = ATLAS_DATASET_REVISION
        folder = CACHE/framework/revision
        artifacts = {}
        for name in ('README.md','MCP-Atlas.parquet'):
            url = f'https://huggingface.co/datasets/ScaleAI/MCP-Atlas/resolve/{revision}/{name}?download=true'
            artifacts[name] = download(url, folder/name)
        manifest = dict(framework=framework, repository_revision=ATLAS_REVISION,
            dataset_revision=revision, artifacts=artifacts, cache=str(folder.relative_to(ROOT)),
            dataset_license_declaration='cc-by-4.0', execution_status='prepared_not_executed')
    else:
        raise ValueError('Unknown native framework')
    manifest['prepared_at_utc'] = datetime.now(timezone.utc).isoformat()
    save(folder/'manifest.json', manifest)
    delivery = DELIVERIES/framework
    delivery.mkdir(parents=True, exist_ok=True)
    save(delivery/'manifest.json', manifest)
    print(f'Prepared native {framework} assets: {folder}')
    return folder
