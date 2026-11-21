"""Persist build journals separately from immutable assembly definitions (POSIX).

Callers supply the last-read journal hash to avoid overwriting another operator.
Assessments are derived on demand and are never completion authorities.
"""
import fcntl
import json
import os
from pathlib import Path
import re
import tempfile
from .assembly_inventory import sha
from .assembly_package import load_package
from .assembly_tree import AssemblyRun
from .process import require


def run_folder(root, run_id):
    require(isinstance(run_id, str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', run_id), 'invalid run identity')
    root = Path(root).resolve()
    path = root / 'runs' / run_id
    require(path.resolve().is_relative_to(root), 'run escapes package')
    return path


def atomic_json(path, data):
    fd, name = tempfile.mkstemp(prefix='.journal-', dir=path.parent)
    try:
        with os.fdopen(fd, 'w') as stream:
            json.dump(data, stream, indent=2, allow_nan=False)
            stream.write('\n'); stream.flush(); os.fsync(stream.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def start_run(root, run_id):
    _, _, plan, tree = load_package(root)
    folder = run_folder(root, run_id)
    folder.mkdir(parents=True, exist_ok=False)
    run = AssemblyRun(tree, plan, run_id=run_id)
    path = folder / 'journal.json'
    atomic_json(path, run.snapshot())
    return {'snapshot': run.snapshot(), 'journal_sha256': sha(path)}


def record_event(root, run_id, event, *, expected_journal_sha256, evidence_resolver=None):
    folder = run_folder(root, run_id)
    require(folder.is_dir(), 'unknown build run')
    path = folder / 'journal.json'
    require(path.resolve().is_relative_to(Path(root).resolve()), 'journal escapes package')
    with (folder / '.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        require(sha(path) == expected_journal_sha256, 'journal changed; refresh before recording')
        _, _, plan, tree = load_package(root)
        snap = json.loads(path.read_text())
        require(snap['run_id'] == run_id, 'run identity mismatch')
        run = AssemblyRun.restore(tree, plan, snap, evidence_resolver)
        event = dict(event); action = event.pop('action')
        require(action in ('complete', 'reopen'), 'unknown build event')
        getattr(run, action)(**event)
        result = run.snapshot()
        atomic_json(path, result)
        return {'snapshot': result, 'journal_sha256': sha(path)}
