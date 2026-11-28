"""Fetch GrabCAD models (STEP/STL/notes), pin them by sha256, and convert STEP/STL to FreeCAD .FCStd.

GrabCAD lists files publicly but only serves downloads to a signed-in account, so give it ONE of:

  a) the "Download files" zip of each model, saved from the browser while logged in:
       python3 grabcad_fetch.py --zip ~/Downloads/caster-76mm-1.zip caster-76mm-1 ...
     (one --zip per model, in the same order as the slugs)
  b) your logged-in browser cookie (DevTools > Network > any grabcad.com request > Request Headers > cookie):
       GRABCAD_COOKIE='...' python3 grabcad_fetch.py caster-76mm-1 hub_0-1 turntable-28

Output: ~/mech-app/incoming/grabcad/<slug>/{source/..., freecad/<name>.FCStd, PROVENANCE.json}
SolidWorks natives (.SLDPRT/.SLDASM) are kept as source only - FreeCAD cannot open them; the STEP is the geometry.
Licence: GrabCAD has no licence field. The author calls these "free and open" and the openSpin repo is MIT; that is
recorded, not assumed - confirm before redistributing.
"""
import argparse
import datetime
import hashlib
import json
import os
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

API = 'https://grabcad.com/community/api/v1/models/'
UA = 'Mozilla/5.0 (X11; Linux x86_64) Chrome/120 polari-grabcad-fetch'
KEEP = ('step', 'stp', 'stl', 'pdf', 'sldprt', 'sldasm', 'jpg', 'jpeg', 'png')
CONVERT = ('step', 'stp', 'stl')
HERE = Path(__file__).resolve().parent
FREECADCMD = os.environ.get('FREECADCMD', str(Path.home() / 'opt/freecad/bin/freecadcmd'))


def _get(url, cookie=None, raw=False):
    headers = {'User-Agent': UA}
    if cookie:
        headers['Cookie'] = cookie
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as r:
        return r.read() if raw else json.load(r)


def listing(slug, folder=None, path=''):
    d = _get(API + slug + '/files' + ('?folder_id=%d' % folder if folder else ''))
    out = [dict(path=path + f['name'], ext=f['extension'].lower(), url=f['download_url']) for f in d['files']]
    for f in d['folders']:
        out += listing(slug, f['id'], path + f['name'] + '/')
    return out


def _sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def _safe_extract(zpath, dest):
    """Untrusted zip: refuse absolute paths / '..' members, extract into a fresh directory."""
    with zipfile.ZipFile(zpath) as z:
        for m in z.infolist():
            target = (dest / m.filename).resolve()
            if not str(target).startswith(str(dest.resolve()) + os.sep) and target != dest.resolve():
                raise SystemExit('unsafe path in zip: ' + m.filename)
        z.extractall(dest)


def convert(src, out_dir):
    # a model often ships name.STEP and name.STL: the STL must not overwrite the STEP-derived (exact B-rep) file
    twin = any(src.with_suffix(s).exists() or (src.parent.parent / 'STEP' / (src.stem + s)).exists()
               for s in ('.STEP', '.step', '.stp', '.STP'))
    is_mesh = src.suffix.lower() == '.stl'
    out = out_dir / (src.stem + ('-stl' if is_mesh and twin else '') + '.FCStd')
    env = dict(os.environ, STEP_IN=str(src), FCSTD_OUT=str(out))
    r = subprocess.run([FREECADCMD, str(HERE / 'step_to_fcstd.py')], env=env, capture_output=True, text=True,
                       timeout=900)
    line = next((l for l in (r.stdout + r.stderr).splitlines() if l.startswith('STEP_TO_FCSTD ')), None)
    if r.returncode or not line or not out.exists():
        return {'input': src.name, 'ok': False, 'error': (r.stderr or r.stdout)[-800:]}
    info = json.loads(line[len('STEP_TO_FCSTD '):])
    info.update(ok=True, sha256=_sha(out), output=str(out.relative_to(out_dir.parent)))
    return info


def _offline_meta(slug):
    """GrabCAD refuses (403/rate limit) - a zip is self-contained, so record what is known and say it was offline."""
    return dict(name=slug, author={'name': 'unknown (GrabCAD offline)', 'cached_slug': ''}, updated_at='',
                raw_description='')


def fetch(slug, root, cookie=None, zpath=None, category=''):
    try:
        meta, files = _get(API + slug), listing(slug)
    except urllib.error.HTTPError:
        if not zpath:
            raise
        meta, files = _offline_meta(slug), []
    base = root / category / slug if category else root / slug
    if base.exists():
        shutil.rmtree(base)
    src_dir, fc_dir = base / 'source', base / 'freecad'
    src_dir.mkdir(parents=True)
    fc_dir.mkdir()
    if zpath:
        _safe_extract(zpath, src_dir)
    else:
        for f in files:
            if f['ext'] not in KEEP:
                continue
            dest = src_dir / f['path']
            dest.parent.mkdir(parents=True, exist_ok=True)
            try:
                dest.write_bytes(_get(f['url'], cookie, raw=True))
            except urllib.error.HTTPError as exc:
                raise SystemExit('%s: download refused (%s) - cookie missing/expired? use --zip instead'
                                 % (f['path'], exc.code))
    got = sorted(p for p in src_dir.rglob('*') if p.is_file())
    record = dict(
        slug=slug, name=meta['name'], author=meta['author']['name'], author_slug=meta['author']['cached_slug'],
        url='https://grabcad.com/library/' + slug, updated_at=meta['updated_at'],
        description=meta.get('raw_description', ''), category=category,
        notes={str(p.relative_to(src_dir)): p.read_text(errors='replace')[:4000] for p in got
               if p.suffix.lower() == '.txt' and p.stat().st_size < 20000 and '<html' not in
               p.read_text(errors='replace')[:200].lower()},
        licence='unstated on GrabCAD; author: "free and open"; openSpin repo (github.com/davidmalawey/openSpin) MIT'
                ' - confirm before redistribution',
        fetched=datetime.datetime.now(datetime.timezone.utc).isoformat(), via='zip' if zpath else 'cookie',
        listed=[f['path'] for f in files],
        files=[dict(path=str(p.relative_to(src_dir)), bytes=p.stat().st_size, sha256=_sha(p)) for p in got],
        freecad=[convert(p, fc_dir) for p in got if p.suffix.lower().lstrip('.') in CONVERT])
    (base / 'PROVENANCE.json').write_text(json.dumps(record, indent=2) + '\n')
    return record


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('slugs', nargs='+', help='GrabCAD library slugs, e.g. caster-76mm-1')
    ap.add_argument('--zip', action='append', default=[], help='browser-downloaded zip, one per slug, same order')
    ap.add_argument('--out', default=str(Path.home() / 'mech-app/incoming/grabcad'))
    ap.add_argument('--list', action='store_true', help='only list the files each model has')
    a = ap.parse_args()
    if a.list:
        for s in a.slugs:
            for f in listing(s):
                print(s, f['path'])
        return
    cookie = os.environ.get('GRABCAD_COOKIE')
    if a.zip and len(a.zip) != len(a.slugs):
        sys.exit('give one --zip per slug')
    if not a.zip and not cookie:
        sys.exit('downloads need a signed-in GrabCAD account: pass --zip files or set GRABCAD_COOKIE (see --help)')
    root = Path(a.out)
    for i, s in enumerate(a.slugs):
        r = fetch(s, root, cookie, Path(a.zip[i]).expanduser() if a.zip else None)
        for c in r['freecad']:
            print('%-16s %-28s %s' % (s, c['input'], ('%d solids, %.0f mm3, bbox %s' % (
                c['solids'], c['volume_mm3'], c['bbox_mm'])) if c['ok'] else 'FAILED ' + c['error'][-200:]))
        print('%-16s %d files pinned -> %s' % (s, len(r['files']), root / s / 'PROVENANCE.json'))


if __name__ == '__main__':
    main()
