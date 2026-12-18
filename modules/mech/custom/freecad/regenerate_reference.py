"""@module mech.custom.freecad.regenerate_reference
Regenerate the reference CAD (STEP / FCStd under custom/reference, git-ignored) from its definitions, in dependency
order, and optionally prove it against a kept copy. Dustin 2026-12-18: math definitions + paired GD&T are the stored
form; CAD files are regenerated on demand, so they need not be stored once this proves they reproduce.

Run from framework (FreeCADCmd from POLARI_FREECAD, else `freecadcmd` on PATH):
  PYTHONPATH=.:modules python3 -m mech.custom.freecad.regenerate_reference [--against <kept reference dir>]
      [--report <json>] [folder ...]
The fixture input is exported from the seeded rows first (export_fixture_rows), so assemblies come from rows, not from
a stored INPUT.json. With --against: a STEP must be byte-identical or identical after its header, else hold the same geometry; an
FCStd, whose bytes always differ (it is a dated zip), must hold the same geometry (regenerate_geometry_compare).
Side effect: the generators also rewrite their dated record files (REFERENCE.json, COMPARE.json ...) in the same
folders, which are tracked: restore them with git unless the new records are wanted.
Not covered: the GUI captures (gridfinity-gui, mathshapes-gui, gui-step*, gui-editor, gui-relay, desk-dimensional-gui,
flat-step-parity/gui, gui-integrated-build): records of a GUI session, not part definitions; and screw-step, whose
input is one of those captures. Exit 1 when anything named was not reproduced.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
W = os.path.dirname(HERE)
FC = os.environ.get('POLARI_FREECAD') or shutil.which('freecadcmd') or shutil.which('FreeCADCmd') or ''
FIXTURES = os.path.join(tempfile.gettempdir(), 'polari-regenerate-fixture-rows-%d.json' % os.getpid())


def r(p):
    return os.path.join(W, 'reference', p)


#: (reference folder, generator script, extra environment, the script's output variable) - in dependency order
JOBS = [  # (reference folder, script, {env}, out env var)  -- in dependency order
 ('extrusion-workbench', 'extrusion_workbench.py', {}, 'CX035_EXTRUSION_WB_OUT'),
 ('extrusion-profiles/native', 'extrusion_recess_probe.py', {}, 'CX035_RECESS_OUT'),
 ('inner-brackets', 'bracket_probe.py', {}, 'CX035_BRACKET_OUT'),
 ('bracket-slot-fit', 'bracket_slot_fit.py', {}, 'CX035_BRACKET_FIT_OUT'),
 ('bracket-grub-contact', 'bracket_grub_contact.py', {}, 'CX035_GRUB_OUT'),
 ('threaded-bracket-negative', 'threaded_bracket_negative.py', {}, 'CX035_THREADED_NEGATIVE_OUT'),
 ('screw-reproduction', 'screw_reproduction_probe.py', {}, 'CX035_SCREW_REPRO_OUT'),
 ('corner-hardware/e2020', 'corner_hardware_probe.py', {'CX035_CORNER_PROFILE': 'E2020'}, 'CX035_CORNER_HARDWARE_OUT'),
 ('corner-hardware/e2020t', 'corner_hardware_probe.py', {'CX035_CORNER_PROFILE': 'E2020t'}, 'CX035_CORNER_HARDWARE_OUT'),
 ('corner-hardware/e2020-hammer', 'corner_hardware_probe.py', {'CX035_CORNER_NUT': 'M4_hammer_nut'}, 'CX035_CORNER_HARDWARE_OUT'),
 ('corner-hardware/e2020-hammer-relieved', 'corner_hardware_probe.py', {'CX035_CORNER_NUT': 'M4_hammer_nut', 'CX035_WASHER_RELIEF': '4.5'}, 'CX035_CORNER_HARDWARE_OUT'),
 ('corner-hardware/feature-frames', 'corner_feature_probe.py', {}, 'CX035_CORNER_FEATURE_OUT'),
 ('mfx-1', 'mfx1.py', {'CX035_FIXTURE_INPUT': FIXTURES}, 'CX035_MFX1_OUT'),
 ('mfx-1/negative', 'mfx1_negative.py', {}, 'CX035_NEGATIVE_OUT'),
 ('fasteners', 'fasteners_workbench.py', {}, 'CX035_FASTENERS_OUT'),
 ('gridfinity', 'gridfinity_workbench.py', {}, 'CX035_GRIDFINITY_OUT'),
 ('mfx-2', 'mfx2.py', {'CX035_FIXTURE_INPUT': FIXTURES}, 'CX035_MFX2_OUT'),
 ('mfx-3', 'mfx3.py', {'CX035_FIXTURE_INPUT': FIXTURES}, 'CX035_MFX3_OUT'),
 ('desk', 'desk_proto.py', {'CX035_FIXTURE_INPUT': FIXTURES}, 'CX035_DESK_OUT'),
 ('mathshapes-pad', 'mathshapes_pad.py', {'CX035_PAD_INPUT': r('mathshapes-pad/INPUT.json')}, 'CX035_PAD_OUT'),
 ('mathshapes-thread', 'mathshapes_thread.py', {'CX035_THREAD_INPUT': r('mathshapes-thread/INPUT.json')}, 'CX035_THREAD_OUT'),
 ('mathshapes-iso-thread', 'mathshapes_iso_thread.py', {}, 'CX035_ISO_THREAD_OUT'),
 ('relay', 'relay_probe.py', {}, 'CX035_OUT'),
 ('relay-restore', 'relay_restore_probe.py', {}, 'CX035_RESTORE_OUT'),
 ('runner-capture', 'runner_capture_probe.py', {}, 'CX035_RUNNER_OUT'),
 ('flat-step-parity/headless', 'flat_step_probe.py', {}, 'CX035_FLAT_STEP_OUT'),
]


def sha(b):
    return hashlib.sha256(b).hexdigest()


def data_section(b):
    """hash of a STEP file after its header (the header carries a timestamp and a file name)"""
    t = b.decode('latin-1')
    i = t.find('DATA;')
    return sha(t[i:].encode('latin-1')) if i >= 0 else sha(b)


def main(argv):
    against = report = None
    only = []
    it = iter(argv)
    for a in it:
        if a == '--against':
            against = os.path.abspath(next(it))
        elif a == '--report':
            report = next(it)
        else:
            only.append(a)
    if not FC:
        print('no FreeCADCmd: set POLARI_FREECAD')
        return 2
    env0 = dict(os.environ, PYTHONPATH=os.pathsep.join(p for p in sys.path if p))
    e = subprocess.run([sys.executable, '-m', 'mech.custom.freecad.export_fixture_rows', FIXTURES], env=env0,
                       capture_output=True, text=True)
    if e.returncode != 0 or not os.path.exists(FIXTURES):
        print('fixture row export failed: ' + (e.stderr or e.stdout)[-300:])
        return 2
    res, bad = [], 0
    try:
        for folder, script, extra, var in JOBS:
            if only and folder not in only:
                continue
            out = r(folder)
            os.makedirs(out, exist_ok=True)
            env = dict(os.environ, **extra)
            env[var] = os.path.dirname(out) if var == 'CX035_FLAT_STEP_OUT' else out
            t0 = time.time()
            try:
                p = subprocess.run([FC, 'freecad/' + script], cwd=W, env=env, capture_output=True, text=True,
                                   timeout=3600)
                code, tail = p.returncode, (p.stdout + p.stderr)[-400:]
            except subprocess.TimeoutExpired:
                code, tail = -9, 'timeout 3600 s'
            # FreeCADCmd exits 0 on a script exception: the text is the only sign
            failed = code != 0 or 'Exception while processing file' in tail
            row = dict(folder=folder, script=script, exit=code, failed=failed, seconds=round(time.time() - t0),
                       files={})
            rd = os.path.join(against, folder) if against else None
            for n in sorted(os.listdir(rd)) if rd and os.path.isdir(rd) else []:
                if not n.lower().endswith(('.step', '.fcstd')):
                    continue
                a, g = os.path.join(rd, n), os.path.join(out, n)
                f = dict(bytes=os.path.getsize(a), regenerated=os.path.exists(g) and os.path.getmtime(g) >= t0 - 1)
                if f['regenerated']:
                    ba, bg = open(a, 'rb').read(), open(g, 'rb').read()
                    f['identical'] = sha(ba) == sha(bg)
                    if n.lower().endswith('.step'):
                        f['data_section_identical'] = data_section(ba) == data_section(bg)
                        f['reproduced'] = f['identical'] or f['data_section_identical']
                    if not f.get('reproduced'):
                        go = FIXTURES + '.geom.json'
                        if os.path.exists(go):
                            os.remove(go)
                        q = subprocess.run([FC, os.path.join(HERE, 'regenerate_geometry_compare.py')],
                                           env=dict(os.environ, GEOM_A=a, GEOM_B=g, GEOM_OUT=go),
                                           capture_output=True, text=True, timeout=1800)
                        f['geometry'] = json.load(open(go)) if os.path.exists(go) else dict(
                            same=None, error=(q.stdout + q.stderr)[-200:])
                        f['reproduced'] = bool(f['identical'] or f['geometry'].get('same'))
                else:
                    f['reproduced'] = False
                row['files'][n] = f
            ok = not failed and all(f['reproduced'] for f in row['files'].values())
            if not ok:
                row['tail'] = tail
                bad += 1
            res.append(row)
            print('%-40s %s %4d s  %s' % (folder, 'ok  ' if ok else 'FAIL', row['seconds'], ', '.join(
                '%s: %s' % (n, 'same bytes' if f.get('identical') else 'same STEP data' if f.get(
                    'data_section_identical') else 'same geometry' if (f.get('geometry') or {}).get('same')
                    else 'DIFFERENT' if f['regenerated'] else 'NOT REGENERATED') for n, f in row['files'].items())),
                flush=True)
            if report:
                json.dump(res, open(report, 'w'), indent=1)
    finally:
        for p in (FIXTURES, FIXTURES + '.geom.json'):
            if os.path.exists(p):
                os.remove(p)
    print('%d of %d folders reproduced' % (len(res) - bad, len(res)))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
