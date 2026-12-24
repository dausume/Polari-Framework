"""
@module shelving.custom.agent_transit

The isle side of a remote training run with Hugging Face as the transit (D-mfc-13, Dustin 2026-12-23: "A2").
The rented GPU uses no network volume (its container disk is erased when the job ends); every output is copied
to OUR storage and verified there. The transit repo is KEPT afterwards (Dustin 2026-12-23: "leaving the repo is
fine"); deleting it is an explicit option (delete=True), refused unless every check passes.

One private repo per run (if one is ever deleted: a file removed from a Hugging Face repo stays in its git
history, so only deleting the whole repo removes the data):

  stage(api, repo, inputs)   create the private repo, upload in/ (code, data, the checkpoint to resume from) and
                             the job script (in/transit/hf_transit_job.py)
  job_command(repo, train)   the Featherless Run Job command line that runs it (no network volume)
  pull(api, repo, dest)      copy out/ to our storage and verify every file; the repo stays (delete=True removes
                             it, ONLY when every check passes and the job has finished)

Verification (ok=True needs all of them; delete=True needs ok=True):
  - every file a checkpoint's manifest.json lists is present here with that sha256 and size (the job computed
    them before upload);
  - every downloaded file matches the hub's own record: the LFS sha256 where the hub gives one, otherwise the git
    blob id (sha1 of "blob <size>\\0" + content);
  - out/status.json exists (the job ended), and names only checkpoints that were pulled.
A failed check is reported by file; nothing is deleted on either side.

`api` is a huggingface_hub.HfApi (authenticated by `hf auth login` on the pulling machine, or HF_TOKEN; never
passed through Polari or an AI channel), or any object with the same methods (the selftest's fake).

@consumers
  - shelving.custom.agent_curriculum (pulled checkpoints become policy artifacts)
"""

import hashlib
import json
from pathlib import Path

JOB_SCRIPT = Path(__file__).resolve().parents[1] / 'remote' / 'hf_transit_job.py'
JOB_SCRIPT_IN_REPO = 'in/transit/hf_transit_job.py'
REPO_PREFIX = 'transit-'


def repo_id(namespace, run_name):
    if not namespace or not run_name or '/' in run_name:
        raise ValueError('repo_id needs a namespace and a run name without "/"')
    return f'{namespace}/{REPO_PREFIX}{run_name}'


def _sha256(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def git_blob_id(p):
    data = Path(p).read_bytes()
    return hashlib.sha1(b'blob %d\0' % len(data) + data).hexdigest()


#: Hugging Face storage (huggingface.co/docs/hub/storage-limits, read 2026-12-23): a FREE account has
#: best-effort public storage and 100 GB private, with no pay-as-you-go line (pay-as-you-go private storage,
#: $18/TB/month, is listed only above PRO / Team / Enterprise allowances). Old versions still referenced by
#: the history count toward usage. What a free account sees at the 100 GB limit is not stated there.
HF_FREE_PRIVATE_BYTES = 100 * 10**9


def stage(api, repo, inputs, private=True):
    """Create the transit repo (private by default) and upload the inputs. inputs: {local folder: path under in/}, e.g.
    {'./policy_code': 'code', './demos': 'data', './ckpt/0042': 'ckpt'}. Returns the paths uploaded."""
    if not str(repo).split('/')[-1].startswith(REPO_PREFIX):
        raise ValueError(f'transit repos are named {REPO_PREFIX}<run> (so a cleanup can never touch another repo)')
    api.create_repo(repo, private=bool(private), exist_ok=False)
    api.upload_file(path_or_fileobj=str(JOB_SCRIPT), path_in_repo=JOB_SCRIPT_IN_REPO, repo_id=repo,
                    commit_message='transit job script')
    done = [JOB_SCRIPT_IN_REPO]
    for local, sub in inputs.items():
        if not Path(local).is_dir():
            raise ValueError(f'input {local} is not a folder')
        api.upload_folder(repo_id=repo, folder_path=str(local), path_in_repo=f'in/{sub}',
                          commit_message=f'input {sub}')
        done.append(f'in/{sub}')
    return done


def job_command(repo, train_command, gpu_count=1, timeout_s=3600, template='featherless/rocm-pytorch',
                interval_s=60):
    """The Run Job command line (a list, for display or subprocess). NO --volume: nothing is kept on their side.
    The token is the Featherless secret HF_TOKEN, read inside the container; it never appears here."""
    if not 1 <= int(timeout_s) <= 86400:
        raise ValueError('a Run Job time limit is 1..86400 s (docs.cloud.featherless.ai, exec)')
    boot = ('export HF_TOKEN="$(cat "$FEATHERLESS_SECRETS_PATH/HF_TOKEN")" && '
            'pip install -q huggingface_hub && '
            f'python -c "from huggingface_hub import hf_hub_download as d; '
            f"d('{repo}', '{JOB_SCRIPT_IN_REPO}', local_dir='/tmp/run')\" && "
            f'python /tmp/run/{JOB_SCRIPT_IN_REPO} --repo {repo} --run-dir /tmp/run --interval {interval_s} -- '
            + ' '.join(train_command))
    return ['featherless-cloud', 'exec', '--template', template, '--gpu-count', str(gpu_count),
            '--timeout', str(int(timeout_s)), '--secret', 'HF_TOKEN=<your transit token>', '--', 'bash', '-c', boot]


def pull(api, repo, dest, delete=False):
    """Copy out/ to `dest` and verify. The repo stays unless delete=True AND everything passes. Returns a report:
    ok, deleted, kept_because [...], files {path: verdict}, checkpoints [{name, files, bytes}], status."""
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    tree = [f for f in api.list_repo_tree(repo, 'out', recursive=True, expand=True)
            if getattr(f, 'blob_id', None) is not None]
    files, problems = {}, []
    for f in tree:
        local = Path(api.hf_hub_download(repo, f.path, local_dir=str(dest)))
        lfs = getattr(f, 'lfs', None)
        hub_sha = (lfs.get('sha256') if isinstance(lfs, dict) else getattr(lfs, 'sha256', None)) if lfs else None
        if not local.is_file() or local.stat().st_size != f.size:
            files[f.path] = 'size mismatch'
        elif hub_sha:
            files[f.path] = 'ok (lfs sha256)' if _sha256(local) == hub_sha else 'lfs sha256 mismatch'
        else:
            files[f.path] = 'ok (git blob id)' if git_blob_id(local) == f.blob_id else 'git blob id mismatch'
    problems += [f'{p}: {v}' for p, v in files.items() if not v.startswith('ok')]

    checkpoints = []
    ck_root = dest / 'out' / 'ckpt'
    names = sorted({p.split('/')[2] for p in files if p.startswith('out/ckpt/') and p.count('/') >= 3})
    for name in names:
        mpath = ck_root / name / 'manifest.json'
        if not mpath.is_file():
            problems.append(f'checkpoint {name}: no manifest.json')
            continue
        man = json.loads(mpath.read_text())
        nbytes = 0
        for rel, rec in man.items():
            p = ck_root / name / rel
            if not p.is_file():
                problems.append(f'checkpoint {name}: {rel} missing')
            elif p.stat().st_size != rec['size'] or _sha256(p) != rec['sha256']:
                problems.append(f'checkpoint {name}: {rel} differs from its manifest')
            else:
                nbytes += rec['size']
        checkpoints.append({'name': name, 'files': len(man), 'bytes': nbytes, 'path': str(ck_root / name)})

    status = None
    sp = dest / 'out' / 'status.json'
    if sp.is_file():
        status = json.loads(sp.read_text())
        missing = [c for c in status.get('checkpoints', []) if c not in names]
        if missing:
            problems.append(f'status.json names checkpoints not pulled: {missing}')
    else:
        problems.append('out/status.json absent: the job has not finished (or was killed before writing it); '
                        'pull again later')

    ok = not problems
    deleted = False
    if ok and delete:
        api.delete_repo(repo)
        deleted = True
    return {'ok': ok, 'deleted': deleted, 'kept_because': problems, 'files': files,
            'out_bytes_on_hub': sum(f.size for f in tree),
            'checkpoints': checkpoints, 'status': status, 'repo': repo, 'dest': str(dest)}


def hub_usage_bytes(api, repos):
    """Bytes of the CURRENT files of these repos (a lower bound: history the hub still keeps also counts)."""
    return sum(f.size for r in repos for f in api.list_repo_tree(r, recursive=True)
               if getattr(f, 'blob_id', None) is not None)


def transit_repos(api, namespace):
    """The transit repos on the hub (one per run; kept by default)."""
    return sorted(m.id for m in api.list_models(author=namespace)
                  if m.id.split('/')[-1].startswith(REPO_PREFIX))
