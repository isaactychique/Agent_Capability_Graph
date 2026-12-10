"""Resumable per-connection attempts with an explicit target-to-connection map."""
import asyncio
import collections
import json
import os
import time
import importlib.metadata
from pathlib import Path
from urllib.parse import urlsplit
import duckdb
from .common import digest, identity, now, save, run_lock
from .transport import observe


async def collect(folder, concurrency=32, limit=None, retry_statuses=(), timeout=30, max_attempts=2):
    with run_lock(folder):
        return await _collect(folder,concurrency,limit,retry_statuses,timeout,max_attempts)


async def _collect(folder, concurrency=32, limit=None, retry_statuses=(), timeout=30, max_attempts=2):
    folder=Path(folder)
    db=duckdb.connect(str(folder/'catalog.duckdb'),read_only=True)
    rows=db.execute("SELECT connection_id,min(url),min(transport),count(*) FROM targets WHERE initial_reason='ready_public_remote' GROUP BY connection_id ORDER BY connection_id").fetchall();db.close()
    completed=folder/'observations';completed.mkdir(exist_ok=True)
    attempts=folder/'attempts';attempts.mkdir(exist_ok=True)
    selected=[]
    for cid,url,transport,count in rows:
        path=completed/(cid+'.json')
        if path.exists():
            saved=json.loads(path.read_text())
            if saved['status'] not in retry_statuses:continue
        selected.append((cid,url,transport,count))
    if limit is not None:selected=selected[:limit]
    config=dict(started_at=now(),concurrency=concurrency,limit=limit,timeout_seconds=timeout,max_attempts_per_invocation=max_attempts,retry_statuses=list(retry_statuses),selected_connections=len(selected),total_public_connections=len(rows),credentials='none; trust_env=false; no package execution',allowed_rpc=['initialize','notifications/initialized','tools/list','ping'])
    config['run_id']=identity(config['started_at'],config['selected_connections'])
    config['targets_sha256']=digest(folder/'targets.jsonl') if (folder/'targets.jsonl').exists() else None
    config['engine_sha256']={name:digest(Path(__file__).parent/name) for name in ('common.py','collect.py','transport.py')}
    config['client_versions']={name:importlib.metadata.version(name) for name in ('mcp','httpx','httpcore')}
    save(folder/'collection_config.json',config)
    save(folder/'run_history'/(config['run_id']+'.json'),config)
    (folder/'collection_complete.json').unlink(missing_ok=True)
    queue=asyncio.Queue()
    grouped=collections.defaultdict(collections.deque)
    for row in selected:grouped[urlsplit(row[1]).hostname].append(row)
    for host in grouped:queue.put_nowait(host)
    next_host=collections.defaultdict(float)
    counters=collections.Counter();done=0
    async def worker():
        nonlocal done
        while True:
            try:host=queue.get_nowait()
            except asyncio.QueueEmpty:return
            cid,url,transport,count=grouped[host].popleft()
            await asyncio.sleep(max(0,next_host[host]-time.monotonic()))
            for sequence in range(max_attempts):
                started=now();aid=identity(cid,started,sequence)
                save(attempts/(aid+'.json'),dict(connection_id=cid,attempt_id=aid,associated_targets=count,run_id=config['run_id'],started_at=started,finished_at=None,method=transport,status='failed',reason='unfinished_attempt',pages=[],pagination_complete=False,handshake=None,http_statuses=[],error_types=[],registry_software_version_verified=False))
                result=await observe(url,transport,timeout=timeout)
                result.update(connection_id=cid,attempt_id=aid,associated_targets=count,run_id=config['run_id'])
                save(attempts/(aid+'.json'),result)
                save(completed/(cid+'.json'),result)
                delay=result.get('retry_after_seconds')
                retryable=result['reason'] in ('timeout','rate_limited','server_http_error')
                if not retryable or sequence+1>=max_attempts:break
                if delay is None and result['reason']=='rate_limited':break
                if delay and delay>60:break
                await asyncio.sleep(max(delay or 0,2**(sequence+1)))
            next_host[host]=time.monotonic()+1
            done+=1;counters[result['status']]+=1
            if grouped[host]:queue.put_nowait(host)
            queue.task_done()
            if done%100==0 or queue.empty():
                state=dict(updated_at=now(),completed_this_run=done,selected_connections=len(selected),status_counts=dict(counters),remaining=len(selected)-done)
                save(folder/'progress.json',state)
                print(json.dumps(state),flush=True)
    try:
        await asyncio.gather(*(worker() for _ in range(concurrency)))
    except asyncio.CancelledError:
        save(folder/'run_history'/(config['run_id']+'.json'),dict(config,interrupted_at=now(),completed_before_interruption=done))
        raise
    completion=dict(finished_at=now(),selected_connections=len(selected),completed_this_run=done,status_counts=dict(counters),run_id=config['run_id'])
    save(folder/'collection_complete.json',completion)
    save(folder/'run_history'/(config['run_id']+'.json'),dict(config,completion=completion))
