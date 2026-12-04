import datetime
import hashlib
import json
from pathlib import Path

VERSION = 'mcp-catalog-v1'


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)


def identity(*parts):
    return hashlib.sha256(canonical(parts).encode()).hexdigest()


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(4*1024*1024), b''):
            h.update(chunk)
    return h.hexdigest()


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + '.part')
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')
    temp.replace(path)


from contextlib import contextmanager

@contextmanager
def run_lock(folder, shared=False):
    """Prevent concurrent mutation or publication while collection is active."""
    import fcntl
    path=Path(folder)/'.collection.lock'
    with path.open('a') as lock:
        try:
            fcntl.flock(lock, (fcntl.LOCK_SH if shared else fcntl.LOCK_EX) | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RuntimeError('Another collector is active; use the existing checkpoint after it stops') from exc
        try:
            yield
        finally:
            fcntl.flock(lock,fcntl.LOCK_UN)
