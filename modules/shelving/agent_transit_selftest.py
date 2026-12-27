"""D-mfc-13 selftest: training data with Hugging Face as a transit only.

No network: an in-memory fake of the HfApi methods used, and a tiny local "trainer" subprocess. Run from
modules/: PYTHONPATH=.:.. python3 -m shelving.agent_transit_selftest
"""

import hashlib
import json
import os
import shutil
import signal
import sys
import tempfile
import threading
from pathlib import Path

from shelving.custom import agent_transit as AT
from shelving.custom.remote import hf_transit_job as JOB

PASS = FAIL = 0
LFS_FROM = 64   # the fake stores files of at least this many bytes as LFS (hub sha256); smaller ones by git blob id


def check(label, cond, extra=''):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f'PASS: {label}')
    else:
        FAIL += 1
        print(f'FAIL: {label} {extra}')


class _File:
    def __init__(self, path, data):
        self.path, self.size = path, len(data)
        self.blob_id = hashlib.sha1(b'blob %d\0' % len(data) + data).hexdigest()
        self.lfs = {'sha256': hashlib.sha256(data).hexdigest(), 'size': len(data)} if len(data) >= LFS_FROM else None


class _Model:
    def __init__(self, i):
        self.id = i


class FakeHub:
    def __init__(self):
        self.repos, self.private, self.calls = {}, {}, []

    def create_repo(self, repo, private=None, exist_ok=False):
        if repo in self.repos and not exist_ok:
            raise RuntimeError('exists')
        self.repos.setdefault(repo, {})
        self.private[repo] = private

    def upload_file(self, path_or_fileobj, path_in_repo, repo_id, commit_message=''):
        self.repos[repo_id][path_in_repo] = Path(path_or_fileobj).read_bytes()

    def upload_folder(self, repo_id, folder_path, path_in_repo, commit_message=''):
        for p in Path(folder_path).rglob('*'):
            if p.is_file():
                self.repos[repo_id][f'{path_in_repo}/{p.relative_to(folder_path).as_posix()}'] = p.read_bytes()

    def list_repo_tree(self, repo, path=None, recursive=False, expand=False):
        return [_File(k, v) for k, v in sorted(self.repos[repo].items()) if not path or k.startswith(path + '/')]

    def hf_hub_download(self, repo, filename, local_dir=None):
        out = Path(local_dir) / filename
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(self.repos[repo][filename])
        return str(out)

    def delete_repo(self, repo):
        self.calls.append(('delete_repo', repo))
        del self.repos[repo]

    def list_models(self, author=None):
        return [_Model(r) for r in self.repos if r.startswith(author + '/')]


TRAINER = r'''
import os, time, pathlib
ck = pathlib.Path(os.environ["CKPT_DIR"])
resume = pathlib.Path(os.environ["RESUME_DIR"]) / "weights.bin"
start = resume.read_bytes() if resume.exists() else b""
print("resumed from", len(start), "bytes", flush=True)
print("hf token visible:", "HF_TOKEN" in os.environ, flush=True)
for step in (1, 2):
    d = ck / f"{step:04d}"
    (d / "sub").mkdir(parents=True)
    (d / "weights.bin").write_bytes(start + bytes(range(step * 50 % 256)) * 2)
    (d / "sub" / "cfg.json").write_text('{"step": %d}' % step)
    (d / ".complete").write_text("")
    time.sleep(0.4)
(ck / "0003").mkdir()
(ck / "0003" / "partial.bin").write_bytes(b"x" * 100)    # never marked complete
if os.environ.get("HANG"):
    time.sleep(60)
print("done", flush=True)
'''


def _job(hub, repo, tmp, env=None):
    lines = []
    old = {k: os.environ.get(k) for k in (env or {})}
    os.environ.update(env or {})
    try:
        code = JOB.run(hub, repo, [sys.executable, '-c', TRAINER], tmp / 'run', interval=0.15,
                       log=lambda s: lines.append(s))
    finally:
        for k, v in old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    return code, lines


def main():
    tmp = Path(tempfile.mkdtemp(prefix='transit-selftest-'))
    try:
        hub = FakeHub()
        repo = AT.repo_id('ns', 'smolvla-s1-r1')
        (tmp / 'code').mkdir()
        (tmp / 'code' / 'train.py').write_text('# trainer')
        (tmp / 'resume').mkdir()
        (tmp / 'resume' / 'weights.bin').write_bytes(b'R' * 80)
        try:
            AT.stage(hub, 'ns/my-model', {})
            refused = False
        except ValueError:
            refused = True
        staged = AT.stage(hub, repo, {tmp / 'code': 'code', tmp / 'resume': 'ckpt'})
        check('D-mfc-13: stage makes a PRIVATE repo named transit-<run>, uploads the job script and the inputs '
              'under in/, and refuses any other repo name',
              refused and hub.private[repo] is True and AT.JOB_SCRIPT_IN_REPO in hub.repos[repo]
              and 'in/code/train.py' in hub.repos[repo] and 'in/ckpt/weights.bin' in hub.repos[repo]
              and staged == [AT.JOB_SCRIPT_IN_REPO, 'in/code', 'in/ckpt'], staged)

        cmd = AT.job_command(repo, ['python', 'in/code/train.py'], timeout_s=5400)
        flat = ' '.join(cmd)
        check('D-mfc-13: the Run Job command mounts NO network volume, carries the token only as the '
              'Featherless secret name, and sets the time limit',
              '--volume' not in cmd and '--secret' in cmd and 'HF_TOKEN=<your transit token>' in cmd
              and '--timeout 5400' in flat and 'FEATHERLESS_SECRETS_PATH' in flat and repo in flat)
        try:
            AT.job_command(repo, ['x'], timeout_s=90000)
            lim = False
        except ValueError:
            lim = True
        check('D-mfc-13: a time limit over 24 h is refused (Featherless maximum 86,400 s)', lim)

        code, lines = _job(hub, repo, tmp, env={'HF_TOKEN': 'hf_SELFTEST'})
        out = sorted(k for k in hub.repos[repo] if k.startswith('out/'))
        log = hub.repos[repo]['out/log.txt'].decode()
        check('D-mfc-13: the job fetches in/, resumes from in/ckpt, uploads both FINISHED checkpoints with '
              'manifests, never the unfinished one, then log and status',
              code == 0 and 'resumed from 80 bytes' in log
              and 'out/ckpt/0001/weights.bin' in out and 'out/ckpt/0002/sub/cfg.json' in out
              and 'out/ckpt/0001/manifest.json' in out and not any('0003' in k for k in out)
              and 'out/status.json' in out, out)
        check('D-mfc-13: the trainer never sees the transit token', 'hf token visible: False' in log, log)
        st = json.loads(hub.repos[repo]['out/status.json'])
        check('D-mfc-13: status.json records the exit code and the checkpoints uploaded',
              st['exit_code'] == 0 and st['checkpoints'] == ['0001', '0002'] and not st['stopped_by_signal'], st)

        # tampered on the hub after upload: kept, nothing deleted
        bad = FakeHub()
        bad.repos = {repo: dict(hub.repos[repo])}
        man = json.loads(bad.repos[repo]['out/ckpt/0002/manifest.json'])
        bad.repos[repo]['out/ckpt/0002/weights.bin'] = b'Z' * man['weights.bin']['size']
        r = AT.pull(bad, repo, tmp / 'pull_bad')
        check('D-mfc-13: a file that differs from its manifest KEEPS the repo (no delete) and says which',
              not r['ok'] and not r['deleted'] and repo in bad.repos
              and any('0002: weights.bin differs' in k for k in r['kept_because']), r['kept_because'])

        nostat = FakeHub()
        nostat.repos = {repo: {k: v for k, v in hub.repos[repo].items() if k != 'out/status.json'}}
        r = AT.pull(nostat, repo, tmp / 'pull_nostat')
        check('D-mfc-13: no status.json (job still running or killed first) KEEPS the repo',
              not r['ok'] and not r['deleted'] and repo in nostat.repos
              and any('status.json absent' in k for k in r['kept_because']), r['kept_because'])

        r = AT.pull(hub, repo, tmp / 'store')
        ck = {c['name']: c for c in r['checkpoints']}
        kinds = set(r['files'].values())
        check('D-mfc-13: a clean pull verifies every file (LFS sha256 and git blob id both exercised) and lands '
              'the checkpoints in OUR storage; the repo is KEPT by default',
              r['ok'] and not r['deleted'] and repo in hub.repos and hub.calls == []
              and kinds == {'ok (lfs sha256)', 'ok (git blob id)'}
              and set(ck) == {'0001', '0002'} and (tmp / 'store/out/ckpt/0002/weights.bin').is_file(), r)
        r = AT.pull(bad, repo, tmp / 'pull_bad2', delete=True)
        check('D-mfc-13: delete=True is refused when a check fails (the repo stays)',
              not r['deleted'] and repo in bad.repos and bad.calls == [])
        r = AT.pull(hub, repo, tmp / 'store2', delete=True)
        check('D-mfc-13: delete=True on a clean pull removes the whole repo, after the copy is verified',
              r['ok'] and r['deleted'] and repo not in hub.repos and hub.calls == [('delete_repo', repo)])
        pub = FakeHub()
        AT.stage(pub, AT.repo_id('ns', 'open'), {tmp / 'code': 'code'}, private=False)
        used = AT.hub_usage_bytes(bad, [repo])
        check('D-mfc-13: a repo can be staged public (open-source runs); the pull reports the bytes on the hub '
              'and usage sums current files (a lower bound)',
              pub.private['ns/transit-open'] is False and r['out_bytes_on_hub'] > 0
              and used == sum(len(v) for v in bad.repos[repo].values()))
        check('D-mfc-13: transit_repos lists only transit repos on the hub',
              AT.transit_repos(bad, 'ns') == [repo] and AT.transit_repos(hub, 'ns') == [])

        # redistribution: a pulled checkpoint published as a model
        from shelving.custom import agent_curriculum as AC
        pol = AC.policy_artifact('grasp', 1, status='behaviour_cloned', architecture='SmolVLA fine-tune')
        ckdir = tmp / 'store/out/ckpt/0002'
        st1 = AC.stage('grasp-1kg-box', 'grasp', {'mass_class_kg': 1, 'part_family': 'box'})
        pubhub = FakeHub()
        refusals = []
        for kw in (dict(base_model='lerobot/smolvla_base', licence=''),
                   dict(base_model='lerobot/smolvla_base', licence='proprietary'),
                   dict(base_model='lerobot/pi0_base', licence='apache-2.0'),
                   dict(base_model='openvla/openvla-7b', licence='apache-2.0'),
                   dict(base_model='someone/unknown', licence='apache-2.0')):
            try:
                AT.publish_policy(pubhub, ckdir, 'ns', pol, **kw)
                refusals.append(False)
            except ValueError:
                refusals.append(True)
        check('D-mfc-13: publishing refuses a missing or non-open licence, an excluded base (pi0, Gemma terms), '
              'an unclear base (OpenVLA) and a base not on the cleared list', all(refusals) and not pubhub.repos,
              refusals)
        repo_p, art = AT.publish_policy(pubhub, ckdir, 'ns', pol, base_model='lerobot/smolvla_base',
                                        licence='apache-2.0', stage=st1, runs=[repo], library_name='lerobot')
        files = pubhub.repos[repo_p]
        card = files['README.md'].decode()
        check('D-mfc-13: a verified checkpoint is published PUBLIC as <ns>/polari-<skill>-v<version> with its '
              'weights, manifest and a model card (licence, base model, "not evaluated yet"); the marker file is '
              'left out; the artifact points at it',
              repo_p == 'ns/polari-grasp-v1' and pubhub.private[repo_p] is False
              and 'weights.bin' in files and 'sub/cfg.json' in files and 'manifest.json' in files
              and '.complete' not in files and 'license: apache-2.0' in card
              and 'base_model: lerobot/smolvla_base' in card and 'not evaluated yet' in card
              and 'mass_class_kg=1' in card and repo in card
              and art['file_ref'] == 'https://huggingface.co/ns/polari-grasp-v1' and art['licence'] == 'apache-2.0'
              and not (ckdir / 'README.publish.md').exists(), sorted(files))
        try:
            AT.publish_policy(pubhub, ckdir, 'ns', pol, base_model='lerobot/smolvla_base', licence='apache-2.0')
            again = False
        except Exception:  # noqa: BLE001
            again = True
        (ckdir / 'weights.bin').write_bytes(b'tampered')
        try:
            AT.publish_policy(FakeHub(), ckdir, 'ns', AC.policy_artifact('grasp', 2), base_model='lerobot/smolvla_base',
                              licence='apache-2.0')
            tamper = False
        except ValueError:
            tamper = True
        check('D-mfc-13: a published version is never overwritten, and a checkpoint that no longer matches its '
              'manifest is never published', again and tamper)

        # stopped by SIGTERM (time limit / credit at zero): still uploads what finished, and writes status
        hub2 = FakeHub()
        repo2 = AT.repo_id('ns', 'term')
        AT.stage(hub2, repo2, {tmp / 'code': 'code'})
        threading.Timer(1.5, lambda: os.kill(os.getpid(), signal.SIGTERM)).start()
        shutil.rmtree(tmp / 'run', ignore_errors=True)
        code2, _ = _job(hub2, repo2, tmp, env={'HANG': '1'})
        st2 = json.loads(hub2.repos[repo2]['out/status.json'])
        check('D-mfc-13: on SIGTERM the job stops the trainer, uploads the finished checkpoints and writes '
              'status (stopped_by_signal)',
              st2['stopped_by_signal'] and st2['checkpoints'] == ['0001', '0002'] and code2 != 0, st2)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f'{PASS}/{PASS + FAIL} checks passed')
    return 0 if FAIL == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
