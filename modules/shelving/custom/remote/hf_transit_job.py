#!/usr/bin/env python3
#    Copyright (C) 2020  Dustin Etts
#    GNU GPLv3 — see LICENSE.

"""The job side of a training run with Hugging Face as the transit (D-mfc-13, Dustin 2026-12-23: "A2").

Runs INSIDE the rented container (a Featherless GPU Cloud Run Job), with NO network volume: the container disk
is erased when the job ends, so nothing stays on their systems and nothing keeps billing. Standalone: the
standard library and `huggingface_hub` only, no Polari imports.

  1. download in/ from the run's private transit repo (code, data, the checkpoint to resume from);
  2. run the training command, with CKPT_DIR, RESUME_DIR and RUN_DIR in its environment;
  3. every --interval seconds, upload each checkpoint folder the trainer has marked finished (a file named
     `.complete` inside it), with a manifest.json of every file's sha256, to out/ckpt/<name>/;
  4. when the command exits, or on SIGTERM (time limit, credit at zero, cancel): a last upload pass, then
     out/status.json (exit code, times, checkpoints uploaded) and out/log.txt.

The isle side (shelving.custom.agent_transit.pull) copies out/ to our own storage and verifies every file
against the manifests and the hub's own hashes. The transit repo is kept (Dustin 2026-12-23).

Token: a Hugging Face token with write access to the transit repo, passed as a Featherless SECRET
(`--secret HF_TOKEN=...` -> a file under $FEATHERLESS_SECRETS_PATH, per docs.cloud.featherless.ai) or the env
var HF_TOKEN. Never printed.

  featherless-cloud exec --template featherless/rocm-pytorch --gpu-count 1 --timeout <s> --secret HF_TOKEN=... \\
    -- bash -c "pip install -q huggingface_hub && curl -fsSL <this file's URL> -o /tmp/j.py && \\
                python /tmp/j.py --repo <ns>/transit-<run> -- python in/code/train.py"
"""

import argparse
import hashlib
import json
import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

COMPLETE = '.complete'
MANIFEST = 'manifest.json'


def read_token():
    d = os.environ.get('FEATHERLESS_SECRETS_PATH')
    if d and (Path(d) / 'HF_TOKEN').is_file():
        return (Path(d) / 'HF_TOKEN').read_text().strip()
    return os.environ.get('HF_TOKEN') or None


def sha256_file(p, chunk=1 << 20):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(chunk), b''):
            h.update(b)
    return h.hexdigest()


def manifest(folder):
    """{relative path: {sha256, size}} for every file in a checkpoint folder (the manifest itself excluded)."""
    folder = Path(folder)
    out = {}
    for p in sorted(folder.rglob('*')):
        if p.is_file() and p.name != MANIFEST:
            out[p.relative_to(folder).as_posix()] = {'sha256': sha256_file(p), 'size': p.stat().st_size}
    return out


class Transit:
    def __init__(self, api, repo, run_dir, interval=60.0, log=print):
        self.api, self.repo, self.run = api, repo, Path(run_dir)
        self.interval, self.log = interval, log
        self.ckpt = self.run / 'out' / 'ckpt'
        self.uploaded = []
        self.failed = []
        self._lock = threading.Lock()

    def fetch_inputs(self):
        names = [f.path for f in self.api.list_repo_tree(self.repo, 'in', recursive=True)
                 if getattr(f, 'blob_id', None) is not None]
        for name in names:
            self.api.hf_hub_download(self.repo, name, local_dir=str(self.run))
        return names

    def upload_ready(self):
        """Upload every finished, not yet uploaded checkpoint. Returns the names uploaded this pass."""
        done = []
        with self._lock:
            if not self.ckpt.is_dir():
                return done
            for d in sorted(p for p in self.ckpt.iterdir() if p.is_dir()):
                if d.name in self.uploaded or not (d / COMPLETE).exists():
                    continue
                (d / MANIFEST).write_text(json.dumps(manifest(d), indent=1, sort_keys=True))
                try:
                    self.api.upload_folder(repo_id=self.repo, folder_path=str(d), path_in_repo=f'out/ckpt/{d.name}',
                                           commit_message=f'checkpoint {d.name}')
                    self.uploaded.append(d.name)
                    done.append(d.name)
                    self.log(f'[transit] uploaded checkpoint {d.name}')
                except Exception as exc:  # noqa: BLE001 - retried next pass; recorded in status
                    self.failed.append({'checkpoint': d.name, 'error': type(exc).__name__})
                    self.log(f'[transit] upload of {d.name} failed ({type(exc).__name__}); retrying next pass')
        return done

    def finish(self, status):
        self.upload_ready()
        out = self.run / 'out'
        out.mkdir(parents=True, exist_ok=True)
        status = dict(status, checkpoints=list(self.uploaded), upload_failures=self.failed)
        (out / 'status.json').write_text(json.dumps(status, indent=1, sort_keys=True))
        for name in ('log.txt', 'status.json'):
            if (out / name).exists():
                self.api.upload_file(path_or_fileobj=str(out / name), path_in_repo=f'out/{name}',
                                     repo_id=self.repo, commit_message=f'run {name}')
        return status


def run(api, repo, command, run_dir, interval=60.0, log=print):
    """The whole job. Returns the training command's exit code."""
    t = Transit(api, repo, run_dir, interval, log)
    t.run.mkdir(parents=True, exist_ok=True)
    started = time.time()
    inputs = t.fetch_inputs()
    log(f'[transit] {len(inputs)} input files from {repo}')
    t.ckpt.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, CKPT_DIR=str(t.ckpt), RESUME_DIR=str(t.run / 'in' / 'ckpt'), RUN_DIR=str(t.run))
    env.pop('HF_TOKEN', None)   # the trainer does not need the transit token
    logf = open(t.run / 'out' / 'log.txt', 'w')
    child = subprocess.Popen(command, cwd=str(t.run), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             text=True, bufsize=1)
    stop = threading.Event()
    signalled = []

    def on_term(signum, _frame):
        signalled.append(signum)
        child.terminate()
    old = signal.signal(signal.SIGTERM, on_term)

    def pump():
        for line in child.stdout:
            sys.stdout.write(line)
            logf.write(line)
            logf.flush()

    def poll():
        while not stop.wait(interval):
            t.upload_ready()
    threads = [threading.Thread(target=pump, daemon=True), threading.Thread(target=poll, daemon=True)]
    for th in threads:
        th.start()
    code = child.wait()
    stop.set()
    threads[0].join(timeout=10)
    logf.close()
    signal.signal(signal.SIGTERM, old)
    t.finish({'exit_code': code, 'started': started, 'ended': time.time(), 'command': command,
              'stopped_by_signal': bool(signalled), 'inputs': inputs})
    return code


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--repo', required=True, help='<namespace>/transit-<run>: the run\'s private transit repo')
    ap.add_argument('--run-dir', default='/tmp/run', help='on the container disk (erased when the job ends)')
    ap.add_argument('--interval', type=float, default=60.0, help='seconds between checkpoint upload passes')
    ap.add_argument('command', nargs=argparse.REMAINDER)
    a = ap.parse_args(argv)
    cmd = a.command[1:] if a.command[:1] == ['--'] else a.command
    if not cmd:
        ap.error('give the training command after --')
    token = read_token()
    if not token:
        ap.error('no HF_TOKEN secret: pass --secret HF_TOKEN=... to the Run Job')
    from huggingface_hub import HfApi
    return run(HfApi(token=token), a.repo, cmd, a.run_dir, a.interval)


if __name__ == '__main__':
    sys.exit(main())
