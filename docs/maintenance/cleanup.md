# Repository maintenance and retention

Updated December 10, 2026. The aim is a small working set with recoverable
evidence. Read [architecture](../architecture/architecture.md),
[workflow](../architecture/workflow.md), then the [code map](../architecture/code_map.md).

## What changed

| Area | Change |
| --- | --- |
| Documentation | Shorter root/index/architecture/workflow/query guides; corrected old 110/252-Skill descriptions |
| Evaluation navigation | `reports/evaluation/current.json` points to the full development run and first 55-tool review |
| Preliminary outputs | Four unreviewed evaluator runs and snapshot-v1 compressed into one verified archive |
| Generated caches | 23 interpreter/LaTeX cache files removed; Python may regenerate bytecode afterward |
| Code | One shared RDF-literal parameter renderer for individual and catalogue queries |
| Ontology | Shared-property domains corrected; URL text range aligned; SHACL strengthened; repeatable audit added to existing validation module |
| Editor | Heavy caches, raw LLM history and external benchmark metadata hidden from the normal Explorer view |

The active run folders `20261210T120254609300Z` and
`20261210T120559818989Z` remain unchanged. Current source imports, canonical
SQLite/RDF, frozen snapshot-v2, curation history, source downloads, LLM requests,
raw responses and tests are retained. The Python environment is retained.

## Archive and recovery

`reports/history/evaluation/20261210_preliminary.zip` contains 18 files from the
four preliminary runs and superseded snapshot. Files were checked by SHA-256
after compression and before removal of their expanded copies. No graded or
reviewed worksheet was archived. The audit manifest lists every original path,
size and hash in `reports/maintenance/cleanup.json`.

To inspect/recover into an empty temporary directory:

```bash
python3 -m zipfile -l reports/history/evaluation/20261210_preliminary.zip
python3 -m zipfile -e reports/history/evaluation/20261210_preliminary.zip /tmp/acg-evaluation-history
```

ZIP members preserve repository-relative paths. Old run manifests contain their
original absolute snapshot location; restore the corresponding members before
attempting historical scoring. Do not copy old outputs over current worksheets.

## Keep, regenerate, archive

| Material | Policy |
| --- | --- |
| Source snapshots, curation history, raw LLM runs, preparation archives | Keep: provenance inputs; never delete just because normal queries do not read them |
| Current RDF/SQLite/reports | Keep for demos; regenerate through documented commands when inputs are available |
| Human judgments and reviewed mappings | Keep separately from blank generated templates; never infer approval from a generated file |
| Frozen evaluation snapshots and referenced runs | Keep; do not overwrite immutable candidates |
| Superseded, unreviewed development outputs | Archive with hashes and restore paths; preserve references to active runs |
| `__pycache__`, LaTeX auxiliaries | Regenerable; safe to remove when not in use |
| `.venv`, `.git`, private configuration | Not application source; manage separately, never indiscriminately purge |

Helpers in `queries/` often differ from numbered minimal questions by evidence
or output contract. They are retained intentionally. Lin's alternative prompt
contract is contributor material with existing tests, not the live LLM adapter.
No source module was deleted merely to reduce the module count.

## Verification and limits

The ontology audit, strict SHACL and 32 competency executions were rerun after
the changes. The RDF content and resource counts are unchanged. Documentation
links and Python syntax are checked separately. No new extraction, import,
external benchmark, full unit suite or performance benchmark is run as part of
this cleanup. The December 8 timings/tests remain historical evidence.

No runtime speedup is claimed. This pass reduces duplicated logic, stale
documentation and visible preliminary artifacts. The remaining collectors and
provenance code have distinct responsibilities; broad relocation would change
imports and recovery paths without an established benefit.
