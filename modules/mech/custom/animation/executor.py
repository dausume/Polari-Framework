"""
@module mech.custom.animation.executor

Executor interface for render jobs, with a local implementation (N parallel Blender processes on this machine).
A cluster executor is a second implementation of the same five calls; nothing else changes:

  dispatch(job_id) -> handle      start a job (inputs: store/jobs/<id>/job.json + the meshes/assets it names by hash)
  poll(handle) -> 'running' | 'done' | 'failed'
  fetch(handle) -> result dir     where segment.mp4, stills/, result.json landed (a cluster one copies them back)
  verify(job_id, dir) -> (ok, why) result.json names this job's hash and every file hash matches
  capabilities() -> dict          blender version, cpu/gpu, free memory: matched against job.blender_min

run_jobs() drives any executor: skips jobs whose verified result already exists in the store (a segment rendered
anywhere is not rendered again), retries a failed or hash-mismatched job up to `retries` times, then reports it.
Host loss in a cluster implementation = poll() returning 'failed' -> retried on another host.
"""
import json
import os
import shutil
import subprocess
import time
from pathlib import Path

import hashlib

JOB_SCRIPT = Path(__file__).with_name('blender_job.py')


def blender_path(explicit=None, manager=None):
    """The Blender of this device, or None (iwd-7b). No path is written here: a stated path, then the device's
    NodeInstalledTool row (needs `manager`), then the knob POLARI_BLENDER, then the PATH."""
    from resources.custom.tool_lookup import program_for
    hit = program_for('blender', manager=manager, explicit=explicit)
    return hit['path'] if hit else None


def _sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def verify(store, job_id, rdir):
    rdir = Path(rdir)
    try:
        res = json.loads((rdir / 'result.json').read_text())
    except (OSError, ValueError):
        return False, 'no result.json'
    if res.get('job_sha256') != job_id:
        return False, 'result belongs to job %s' % str(res.get('job_sha256'))[:12]
    if _sha(Path(store) / 'jobs' / job_id / 'job.json') != job_id:
        return False, 'job spec changed'
    for name, meta in (res.get('files') or {}).items():
        p = rdir / name
        if not p.exists() or p.stat().st_size != meta['bytes'] or _sha(p) != meta['sha256']:
            return False, 'hash mismatch ' + name
    if 'segment.mp4' not in (res.get('files') or {}):
        return False, 'no segment'
    return True, ''


class Executor:
    def capabilities(self):
        raise NotImplementedError

    def dispatch(self, job_id):
        raise NotImplementedError

    def poll(self, handle):
        raise NotImplementedError

    def fetch(self, handle):
        raise NotImplementedError


class LocalExecutor(Executor):
    """Each job runs as its own Blender process in its own work dir ('host' dir); results are moved into the store."""

    def __init__(self, store, workers=2, blender=None, threads=2, host_dir=None, timeout_s=3600, manager=None,
                 script=None):
        self.store, self.workers, self.threads = Path(store), int(workers), int(threads)
        # the job script Blender runs (default: the assembly segment job); any script keeping the same contract
        # (job.json + store + out dir -> segment.mp4 + result.json) can use this executor, e.g. motor field videos
        self.script = Path(script) if script else JOB_SCRIPT
        self.blender = blender_path(blender, manager=manager)
        self.host_dir = Path(host_dir) if host_dir else self.store / 'work'
        self.timeout_s = timeout_s
        self.procs = {}

    def capabilities(self):
        ver = None
        if self.blender:
            try:
                out = subprocess.run([self.blender, '-b', '--factory-startup', '--version'], capture_output=True, text=True, timeout=60).stdout
                ver = out.split('\n')[0].replace('Blender ', '').strip()
            except Exception:  # noqa: BLE001
                ver = None
        mem = None
        try:
            for ln in Path('/proc/meminfo').read_text().splitlines():
                if ln.startswith('MemAvailable'):
                    mem = int(ln.split()[1]) // 1024
        except OSError:
            pass
        return dict(blender=ver, cpus=os.cpu_count(), gpu='not used (Workbench on the host OpenGL)', free_mib=mem, workers=self.workers)

    def dispatch(self, job_id):
        wd = self.host_dir / ('%s-%d' % (job_id[:16], int(time.time() * 1e6) % 10 ** 9))
        wd.mkdir(parents=True, exist_ok=True)
        log = (wd / 'blender.log').open('w')
        cmd = ['nice', '-n', '10'] + (['/usr/bin/time', '-v'] if Path('/usr/bin/time').exists() else [])
        cmd += [self.blender, '-b', '--factory-startup', '-noaudio', '-t', str(self.threads), '--python-exit-code', '1',
                '--python', str(self.script), '--', str(self.store / 'jobs' / job_id / 'job.json'), str(self.store), str(wd / 'out')]
        p = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, env=dict(os.environ, TZ='UTC', LC_ALL='C'))
        self.procs[wd] = (p, time.time(), log)
        return wd

    def poll(self, handle):
        p, t0, log = self.procs[handle]
        rc = p.poll()
        if rc is None:
            if time.time() - t0 > self.timeout_s:
                p.kill()
                return 'failed'
            return 'running'
        log.close()
        return 'done' if rc == 0 else 'failed'

    def fetch(self, handle):
        return Path(handle) / 'out'

    def peak_mib(self, handle):
        try:
            for ln in (Path(handle) / 'blender.log').read_text().splitlines():
                if 'Maximum resident set size' in ln:
                    return int(ln.split()[-1]) // 1024
        except OSError:
            pass
        return None


def result_dir(store, job_id):
    return Path(store) / 'results' / job_id


def run_jobs(store, job_ids, executor, retries=2, corrupt_hook=None):
    """Run every job without a verified result. Returns dict(rendered, reused, failed, stats)."""
    store = Path(store)
    todo, reused = [], []
    for j in dict.fromkeys(job_ids):
        ok, _ = verify(store, j, result_dir(store, j))
        (reused if ok else todo).append(j)
    attempts = {j: 0 for j in todo}
    running, done, failed, stats = {}, [], {}, {}
    queue = list(todo)
    t_wall = time.time()
    while queue or running:
        while queue and len(running) < executor.workers:
            j = queue.pop(0)
            attempts[j] += 1
            running[executor.dispatch(j)] = j
        time.sleep(0.2)
        for h in list(running):
            st = executor.poll(h)
            if st == 'running':
                continue
            j = running.pop(h)
            rdir = executor.fetch(h)
            if corrupt_hook:
                corrupt_hook(j, rdir, attempts[j])
            ok, why = (verify(store, j, rdir) if st == 'done' else (False, 'process failed (see %s)' % (Path(h) / 'blender.log')))
            if ok:
                dst = result_dir(store, j)
                if dst.exists():
                    shutil.rmtree(dst)
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(rdir), str(dst))
                res = json.loads((dst / 'result.json').read_text())
                stats[j] = dict(res['timings'], peak_mib=getattr(executor, 'peak_mib', lambda h: None)(h), attempts=attempts[j])
                shutil.rmtree(h, ignore_errors=True)
                done.append(j)
            elif attempts[j] <= retries:
                queue.append(j)
                stats.setdefault('_retries', []).append(dict(job=j, why=why))
            else:
                failed[j] = why
    return dict(rendered=done, reused=reused, failed=failed, stats=stats, wall_s=round(time.time() - t_wall, 2))
