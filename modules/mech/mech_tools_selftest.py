"""
@module mech.mech_tools_selftest

iwd-7b: the mech code that starts Blender or FreeCAD carries no path of its own and asks the one lookup
(resources.custom.tool_lookup): a stated path, the device's NodeInstalledTool row, the knob, then the PATH.

Stdlib only: made-up programs in a temporary folder stand in for Blender and FreeCAD; nothing real is looked for or
started. Checked: the Blender lookup, FreeCAD's interpreter (its own knob, or the python beside the freecad program,
and the plain reason when there is none: a snap, or a start script in front of the real program), the freecadcmd in
a worker command, the mechanical app's engine rows, and that no home-folder program path is left in the source.

  PYTHONPATH=.:modules python3 -m mech.mech_tools_selftest
"""
import os
import re
import tempfile
import types
from unittest.mock import patch

from mech.custom import assembly_geometry as ag
from mech.custom import freecad_motion as fm
from mech.custom.animation import executor
from resources.custom import installed_tools as it

_results = []
HERE = os.path.dirname(os.path.abspath(__file__))
KNOBS = ('POLARI_BLENDER', 'POLARI_FREECAD', 'POLARI_FREECAD_PYTHON', 'CX035_FREECADCMD')


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print(f'{"PASS" if cond else "FAIL"}: {label}' + (f' — {extra}' if extra and not cond else ''))


def _program(folder, name):
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, name)
    with open(path, 'w') as fh:
        fh.write('#!/bin/sh\n')
    os.chmod(path, 0o755)
    return path


def _env(path_dir, **knobs):
    """The environment of a device: only `path_dir` on the PATH and only the knobs given."""
    env = {k: v for k, v in os.environ.items() if k not in KNOBS}
    env.update(PATH=path_dir, **knobs)
    return patch.dict(os.environ, env, clear=True)


def _mgr(node, **tools):
    rows = {'%s@%s' % (t, node): dict(name='%s@%s' % (t, node), tool=t, node_name=node, state='found',
                                      program_path=p, version='', found_by='stated', last_seen_at='t')
            for t, p in tools.items()}
    return types.SimpleNamespace(objectTables={'NodeInstalledTool': rows})


def _freecad(manager=None):
    ag._FREECAD.clear()
    return ag.freecad_python(manager)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        empty = os.path.join(tmp, 'empty')
        os.makedirs(empty)
        path_dir = os.path.join(tmp, 'bin')
        old_blender = _program(path_dir, 'blender')
        good_blender = _program(os.path.join(tmp, 'opt', 'blender-x'), 'blender')
        app_cmd = _program(os.path.join(tmp, 'app', 'usr', 'bin'), 'freecadcmd')
        app_py = _program(os.path.join(tmp, 'app', 'usr', 'bin'), 'python')
        starter = _program(os.path.join(tmp, 'starter'), 'freecadcmd')       # a start script: no python beside it
        snap = _program(os.path.join(tmp, 'snap'), 'freecad.cmd')
        plain = os.path.join(tmp, 'notes.txt')
        open(plain, 'w').close()

        # ---- Blender
        with _env(empty):
            check('Blender: a device without it gives None', executor.blender_path() is None)
            check('Blender: a stated path is used', executor.blender_path(good_blender) == good_blender)
            check('Blender: a stated path that is not there gives None, never another Blender',
                  executor.blender_path(os.path.join(tmp, 'gone')) is None)
        with _env(path_dir):
            check('Blender: found on the PATH', executor.blender_path() == old_blender)
            check('Blender: a wrong stated path is not replaced by the one on the PATH',
                  executor.blender_path(os.path.join(tmp, 'gone')) is None)
        with _env(path_dir, POLARI_BLENDER=good_blender):
            check('Blender: the knob POLARI_BLENDER wins over the PATH (two Blenders on one device)',
                  executor.blender_path() == good_blender)
        with _env(path_dir), patch.object(it, 'this_node', lambda: 'this-device'):
            mgr = _mgr('this-device', blender=good_blender)
            check("Blender: the device's row wins over the PATH", executor.blender_path(manager=mgr) == good_blender)
            ex = executor.LocalExecutor(os.path.join(tmp, 'store'), manager=mgr)
            check('Blender: the executor takes the row through its manager', ex.blender == good_blender, ex.blender)
            check('Blender: the executor without a manager takes the PATH',
                  executor.LocalExecutor(os.path.join(tmp, 'store')).blender == old_blender)

        # ---- FreeCAD's interpreter
        with _env(empty):
            py, why = _freecad()
            check('FreeCAD: a device without it says so plainly', py is None and 'freecad is not installed here' in why
                  and 'POLARI_FREECAD' in why, why)
            ok, why2 = ag.freecad_available()
            check('FreeCAD: freecad_available gives the same reason', ok is False and why2 == why)
        with _env(empty, POLARI_FREECAD=app_cmd):
            py, why = _freecad()
            check('FreeCAD: the python beside the freecad program (unpacked AppImage layout)', py == app_py and 'beside' in why, why)
            os.environ['POLARI_FREECAD'] = plain
            check('FreeCAD: found once, then remembered for the process', ag.freecad_python()[0] == app_py)
        with _env(empty, POLARI_FREECAD=starter):
            py, why = _freecad()
            check('FreeCAD: a start script with no python beside it is said, with the knob that fixes it',
                  py is None and 'no python sits beside it' in why and 'POLARI_FREECAD_PYTHON' in why and starter in why, why)
        with _env(os.path.join(tmp, 'snap')):
            py, why = _freecad()
            check("FreeCAD: a snap (freecad.cmd on the PATH) is found, and its missing python is said",
                  py is None and snap in why and 'found by path' in why, why)
        with _env(empty, POLARI_FREECAD=starter, POLARI_FREECAD_PYTHON=app_py):
            py, why = _freecad()
            check('FreeCAD: the knob POLARI_FREECAD_PYTHON names the interpreter outright', py == app_py and 'knob' in why, why)
        with _env(empty, POLARI_FREECAD=app_cmd, POLARI_FREECAD_PYTHON=plain):
            py, why = _freecad()
            check('FreeCAD: a knob that names no program is said, never passed over',
                  py is None and 'which is not a program' in why, why)
        with _env(empty), patch.object(it, 'this_node', lambda: 'this-device'):
            mgr = _mgr('this-device', freecad=app_cmd)
            py, why = _freecad(mgr)
            check("FreeCAD: the device's row gives the program, the python is beside it", py == app_py and 'found by row' in why, why)
            check('FreeCAD: the row of another device is not used', _freecad(_mgr('another-device', freecad=app_cmd))[0] is None)
        # ---- a result names its install (iwd-7e); the worker is a stand-in, no FreeCAD is started
        asked = []

        def fake_worker():
            def call(op, **kw):
                asked.append(op)
                return dict(version=['1', '1', '4', '44227 +813 (Git)'])
            return call
        with _env(empty), patch.object(it, 'this_node', lambda: 'this-device'), patch.object(ag, 'worker', fake_worker):
            _freecad(_mgr('this-device', freecad=app_cmd))
            eng = ag.freecad_install()
            check('install: a result names tool, version, program, python, how found and the row',
                  eng == dict(tool='freecad', version='1.1.4', revision='44227 +813 (Git)', python=app_py, program=app_cmd,
                              found_by='row', row='freecad@this-device'), eng)
            ag.freecad_install()
            check('install: the worker is asked its version once per process', asked == ['version'], asked)
            check('install: a stored record keeps the version and the row',
                  ag.freecad_known() == dict(freecad='1.1.4', freecad_row='freecad@this-device'), ag.freecad_known())
        _freecad()
        check('install: before the worker has said its version a record keeps nothing, and no worker is started',
              ag.freecad_known() == {})
        with _env(empty, POLARI_FREECAD_PYTHON=app_py), patch.object(ag, 'worker', fake_worker):
            _freecad()
            eng = ag.freecad_install()
            check('install: an interpreter named by its knob says so, with no program and no row',
                  eng['found_by'] == 'knob POLARI_FREECAD_PYTHON' and eng['program'] == '' and eng['row'] == ''
                  and eng['python'] == app_py and eng['version'] == '1.1.4', eng)
        with _env(empty, POLARI_FREECAD=app_cmd), patch.object(ag, 'worker', fake_worker):
            _freecad()
            check('install: found by the knob of the program', ag.freecad_install()['found_by'] == 'knob'
                  and ag.freecad_install()['program'] == app_cmd)
        ag._FREECAD.clear()

        # ---- the freecadcmd in a worker command
        with _env(empty):
            check('motion command: the bare name where FreeCAD is not installed',
                  fm.freecad_command('/x/s.py').endswith(' freecadcmd /x/s.py'), fm.freecad_command('/x/s.py'))
        with _env(empty, POLARI_FREECAD=app_cmd):
            check('motion command: the program of this device', fm.freecad_command('/x/s.py').endswith(' %s /x/s.py' % app_cmd))

        # ---- the mechanical app's engine rows read the same lookup
        try:
            from mechanical.custom import app_rows as mechanical_api  # moved from mechanical.mechanical_api (cea-4)
        except Exception as exc:                                  # noqa: BLE001
            mechanical_api = None
            check('engine rows: the mechanical app is importable', False, repr(exc))
        if mechanical_api is not None:
            with _env(os.path.join(tmp, 'snap')), patch.object(it, 'this_node', lambda: 'this-device'):
                rows = {r['engine']: r for r in mechanical_api.engine_rows(_mgr('this-device', blender=good_blender))}
                check('engine rows: Blender from the row of this device', rows['blender']['state'] == 'found'
                      and rows['blender']['where'] == good_blender, rows.get('blender'))
                check("engine rows: FreeCAD under its snap name (the manifest's probe_also)", rows['freecad']['state'] == 'found'
                      and rows['freecad']['where'] == snap, rows.get('freecad'))
            with _env(empty):
                rows = {r['engine']: r for r in mechanical_api.engine_rows(types.SimpleNamespace(objectTables={}))}
                check('engine rows: missing is said as before', rows['blender']['state'] == 'missing'
                      and rows['blender']['where'] == '(not on this host)', rows.get('blender'))

    # ---- no program path under a home folder is left in the source
    written = re.compile(r"""(expanduser\(\s*['"]~/opt|Path\.home\(\)\s*/\s*['"]opt)""")
    files = ('custom/animation/executor.py', 'custom/animation/tree.py', 'custom/assembly_geometry.py', 'custom/freecad_motion.py',
             'custom/freecad/assembly_worker.py', 'custom/freecad/rotation_roundtrip_probe.py')
    left = [f for f in files if written.search(open(os.path.join(HERE, f)).read())]
    check('no program path under a home folder is written in the source', not left, left)

    failures = _results.count(False)
    print(f'\n{len(_results) - failures}/{len(_results)} checks passed')
    raise SystemExit(1 if failures else 0)


if __name__ == '__main__':
    main()
