"""Local pipeline timing and repository inventory, not semantic evaluation."""
import ast
import csv
import hashlib
import json
import platform
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from .paths import ROOT, GRAPH, REPORTS


def inventory(folder):
    groups=[]
    for name in ['src','docs','queries','config','tests','reports','data','.venv','.git']:
        files=[p for p in (ROOT/name).rglob('*') if p.is_file()]
        groups.append(dict(directory=name,files=len(files),bytes=sum(p.stat().st_size for p in files)))
    modules=[]
    for p in sorted((ROOT/'src').rglob('*.py')):
        text=p.read_text();tree=ast.parse(text)
        modules.append(dict(path=str(p.relative_to(ROOT)),lines=len(text.splitlines()),
                            functions=sum(isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) for n in ast.walk(tree)),
                            classes=sum(isinstance(n,ast.ClassDef) for n in ast.walk(tree))))
    result=dict(groups=groups,python_modules=len(modules),python_lines=sum(m['lines'] for m in modules),
                note='Includes source and generated files; function counts and lines are navigation signals, not measured complexity.')
    (folder/'repository_inventory.json').write_text(json.dumps(result,indent=2)+'\n')
    with (folder/'source_modules.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=['path','lines','functions','classes']);w.writeheader();w.writerows(modules)
    return result


def benchmark(repetitions=1):
    if repetitions<1:raise ValueError('repetitions must be positive')
    folder=REPORTS/'benchmark';folder.mkdir(exist_ok=True)
    run_id=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    run=folder/'runs'/run_id;run.mkdir(parents=True)
    before=hashlib.sha256(GRAPH.read_bytes()).hexdigest() if GRAPH.exists() else None
    stages=[('build',['build']),('inventory',['inventory']),('validation',['validate','--strict']),
            ('competency_queries',['competency-questions'])]
    measurements=[]
    timing=shutil.which('/usr/bin/time')
    for repeat in range(1,repetitions+1):
        for name,args in stages:
            command=[sys.executable,str(ROOT/'pipeline.py'),*args]
            usage=run/f'{repeat}_{name}.usage'
            wrapped=[timing,'-f','%U\t%S\t%M','-o',str(usage),*command] if timing else command
            started=time.perf_counter()
            with (run/f'{repeat}_{name}.log').open('w') as log:
                result=subprocess.run(wrapped,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
            row=dict(repetition=repeat,stage=name,wall_seconds=round(time.perf_counter()-started,4),
                     user_cpu_seconds=None,system_cpu_seconds=None,peak_rss_kib=None,exit_code=result.returncode)
            if timing and usage.exists():
                parts=usage.read_text().splitlines()[-1].split('\t')
                if len(parts)==3:
                    row.update(user_cpu_seconds=float(parts[0]),system_cpu_seconds=float(parts[1]),peak_rss_kib=int(parts[2]))
            measurements.append(row)
            print(f'{name}: {row["wall_seconds"]:.2f}s; exit={result.returncode}',flush=True)
            if result.returncode:
                (run/'measurements.json').write_text(json.dumps(measurements,indent=2)+'\n')
                raise RuntimeError(f'Benchmark stopped at {name}; inspect {run.relative_to(ROOT)}')
    repo=inventory(folder)
    report=dict(run_id=run_id,date_utc=datetime.now(timezone.utc).isoformat(),
                python=platform.python_version(),platform=platform.platform(),
                repetitions=repetitions,measurements=measurements,
                graph_sha256_before=before,graph_sha256_after=hashlib.sha256(GRAPH.read_bytes()).hexdigest(),
                graph_summary=json.loads((REPORTS/'corpus/summary.json').read_text()),
                repository=repo,scope='Offline build/inventory/SHACL/query execution. No source import, network, LLM or semantic benchmark.',
                limitations='Sequential stages include interpreter startup and file I/O. Existing caches; no controlled cold start. Single samples are descriptive, not stable performance estimates. Build refreshes generated artifacts and RDF serialization may change its byte hash.')
    (run/'summary.json').write_text(json.dumps(report,indent=2)+'\n')
    (folder/'summary.json').write_text(json.dumps(report,indent=2)+'\n')
    with (folder/'measurements.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=measurements[0]);w.writeheader();w.writerows(measurements)
    print(f'Report: {folder.relative_to(ROOT)}/summary.json')
