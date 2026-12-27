"""
mj-12 selftest, viewer support: render-session camera sets in the snapshot (simSpace.compilers.render_cameras), the
asset route's whitelist (multibody_asset_api.resolve_asset), body meshes on the rows (multibody_views.body_display),
one render track per body, and (with mujoco, a scratch container) the raw-mesh placement against MuJoCo's own
compiled vertices, scale included.

  PYTHONPATH=.:modules python3 -m materialsScience.selftest_multibody_scene_extras
"""
import json
import math
import os
import struct
import sys
import tempfile
from types import SimpleNamespace

from materialsScience import multibody_views as mv
from materialsScience.engines import mujoco_engine as me
from materialsScience.multibody_asset_api import resolve_asset
from simSpace.compilers import render_cameras as rc
from simSpace.compilers.compile_3d import compile_3d
from simulations.seed_data import SEED_PENDULUM_BINDINGS, SEED_PENDULUM_SIMSPACES

_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print('%s: %s' % ('PASS' if cond else 'FAIL', label) + ('  [%s]' % extra if extra and not cond else ''))


def close(a, b, tol=1e-9):
    return all(abs(x - y) < tol for x, y in zip(a, b))


print('== body meshes on the rows ==')
EXT = {'peg': [[-0.01, -0.01, 0.0], [0.01, 0.01, 0.05]], 'plate': [[-0.05, -0.02, -0.003], [0.05, 0.02, 0.003]]}
MESH = {'peg': [dict(asset='peg 1.stl', mesh='peg', scale=[0.001] * 3, pos=[0.0, 0.0, 0.01], quat=[1, 0, 0, 0])],
        'plate': []}
REC = {'format': 'multibody-recording/1', 'fps': 10, 'bodies': ['peg', 'plate'], 'extent_m': EXT, 'meshes_m': MESH,
       'frames': [[0.0, [0.2, 0.3, 0.45, 1, 0, 0, 0], [0, 0, 0.003, 1, 0, 0, 0]],
                  [0.1, [0.2, 0.3, 0.44, 1, 0, 0, 0], [0, 0, 0.003, 1, 0, 0, 0]]]}
rows = mv.view_rows(REC, 'run-a', 'shelf world')
peg = rows[0]
d = json.loads(peg['display_json'])
check('a body with mesh geoms is drawn as its meshes at scale 1, with its box as the stand-in',
      peg['shape_ref'] == 'meshes' and (peg['scale_x'], peg['scale_y'], peg['scale_z']) == (1.0, 1.0, 1.0)
      and close(d['box']['center'], [0, 0, 0.025]) and close(d['box']['size'], [0.02, 0.02, 0.05]))
check('each mesh URL is the asset route, model and file name quoted',
      d['meshes'][0]['url'] == '/api/multibody/shelf%20world/asset/peg%201.stl', extra=d['meshes'][0]['url'])
pl = rows[1]
check('a body without meshes stays the extent cube (scale = its extent)', pl['shape_ref'] == 'cube'
      and close([pl['scale_x'], pl['scale_y'], pl['scale_z']], [0.1, 0.04, 0.006]) and pl['display_json'] == '{}')

print('\n== one render track per body ==')
scene = next(s for s in SEED_PENDULUM_SIMSPACES if s['name'] == mv.SCENE)
mgr = SimpleNamespace(objectTypingDict={}, objectTables={
    'MultibodyBodySimState': {r['name']: SimpleNamespace(**r) for r in rows},
    'SimSpaceBindingDefinition': {b['name']: SimpleNamespace(**b) for b in SEED_PENDULUM_BINDINGS}})
warn = []
objs, _c, _v = compile_3d(mgr, SimpleNamespace(**scene), warn, [], run_filter='run-a')
by = {o['label']: o for o in objs}
check('two bodies of one class in one frame carry distinct, step-stable track keys',
      by['run-a/peg/0'].get('trackKey') == by['run-a/peg/1'].get('trackKey') == 'peg'
      and by['run-a/plate/0'].get('trackKey') == 'plate', extra=str([(k, o.get('trackKey')) for k, o in by.items()]))
check('the mesh list reaches the viewer in userData (binding name kept)',
      by['run-a/peg/0']['userData'].get('meshes') and by['run-a/peg/0']['userData'].get('bindingName'))
check('the binding scales by scale_* (1 for meshes, the extent for the cube)',
      close(by['run-a/peg/0']['scale'], [1, 1, 1]) and close(by['run-a/plate/0']['scale'], [0.1, 0.04, 0.006]))

print('\n== render-session cameras ==')
from mech.custom.animation import director
check('the snapshot\'s sensor is the offline render\'s (director.SENSOR_MM)', rc.SENSOR_MM == director.SENSOR_MM)
check('35 mm on a 36 mm sensor (horizontal fit): hfov = 2 atan(18/35) = 54.432 deg',
      abs(rc.hfov_deg(35.0) - math.degrees(2 * math.atan(18 / 35))) < 1e-12 and abs(rc.hfov_deg(35.0) - 54.432) < 1e-3)
cam = lambda n, s, lens=35.0: SimpleNamespace(name=n, session_ref=s, x_m=1.0, y_m=-2.0, z_m=0.5, target_x_m=0.0,
                                              target_y_m=0.0, target_z_m=0.1, lens_mm=lens, enabled=True)
T = dict(mgr.objectTables)
T['RenderSession'] = {
    's1': SimpleNamespace(name='s1', simulation_ref='run-a', model_ref='', fps=10, width=1280, height=720, enabled=True,
                          camera_schedule_json=json.dumps([{'t0_s': 0, 't1_s': 0.05, 'camera': 'front'},
                                                           {'t0_s': 0.05, 't1_s': 0.1, 'camera': 'side'},
                                                           {'t0_s': 0.1, 't1_s': 0.2, 'camera': 'ghost'}])),
    's2': SimpleNamespace(name='s2', simulation_ref='', model_ref='shelf world', fps=10, width=1280, height=720,
                          enabled=True, camera_schedule_json='[]'),
    's3': SimpleNamespace(name='s3', simulation_ref='run-z', model_ref='other', fps=10, width=1, height=1,
                          enabled=True, camera_schedule_json='[]')}
T['RenderCamera'] = {'front': cam('front', 's1'), 'side': cam('side', 's1'), 'top': cam('top', 's2', 50.0)}
m2 = SimpleNamespace(objectTypingDict={}, objectTables=T)
w2 = []
sets = rc.camera_sets(m2, 'run-a', objs, w2)
check('sessions bound by run (s1) and by the rows\' model (s2) are offered; an unrelated one (s3) is not',
      [s['session'] for s in sets] == ['s1', 's2'], extra=str([s['session'] for s in sets]))
f = sets[0]['cameras'][0]
check('camera poses go through the binding\'s z-up frame: (1, -2, 0.5) -> (1, 0.5, 2), up +z -> +y',
      sets[0]['frame'] == 'z-up' and close(f['position'], [1, 0.5, 2]) and close(f['target'], [0, 0.1, 0])
      and close(f['up'], [0, 1, 0]), extra=str(f))
check('the schedule keeps entries for known cameras, and warns about the unknown one',
      [e['camera'] for e in sets[0]['schedule']] == ['front', 'side'] and any('ghost' in x for x in w2), extra=str(w2))
check('no run: no camera sets', rc.camera_sets(m2, None, objs, []) == [])

print('\n== asset route whitelist ==')
tmp = tempfile.mkdtemp()
good = os.path.join(tmp, 'peg.stl')
open(good, 'wb').write(b'\0' * 84)
txt = os.path.join(tmp, 'notes.txt')
open(txt, 'w').write('x')
M = SimpleNamespace(objectTables={'MultibodyModelDefinition': {'w': SimpleNamespace(name='w', world_json=json.dumps(
    {'assets': {'peg.stl': good, 'notes': txt, 'gone.stl': os.path.join(tmp, 'gone.stl')}}))}})
check('a declared .stl on disk is served', resolve_asset(M, 'w', 'peg.stl') == (good, None))
check('undeclared, non-STL, missing file and unknown model are each refused with a reason',
      all(resolve_asset(M, *a)[0] is None and resolve_asset(M, *a)[1] for a in (
          ('w', '../etc/passwd'), ('w', 'notes'), ('w', 'gone.stl'), ('x', 'peg.stl'))))

if me.capability()['available']:
    import mujoco
    import numpy as np
    print('\n== raw mesh placement = MuJoCo\'s compiled mesh (mujoco %s) ==' % me.capability()['version'])
    V = np.array([[100, 20, 30], [160, 30, 35], [110, 90, 40], [120, 40, 120]], float)   # mm, far from origin
    F = [(0, 2, 1), (0, 1, 3), (1, 2, 3), (0, 3, 2)]
    blob = b'\0' * 80 + struct.pack('<I', len(F))
    for a, b, c in F:
        n = np.cross(V[b] - V[a], V[c] - V[a])
        n /= np.linalg.norm(n)
        blob += struct.pack('<12fH', *n, *V[a], *V[b], *V[c], 0)
    xml = ('<mujoco><asset><mesh name="t" file="t.stl" scale="0.001 0.0012 0.0009"/></asset><worldbody>'
           '<body name="b" pos="0.3 -0.2 0.5" quat="0.9 0.1 0.3 0.2"><freejoint/>'
           '<geom type="mesh" mesh="t" pos="0.01 0.02 -0.03" quat="0.8 0.2 -0.1 0.3"/></body></worldbody></mujoco>')
    m = mujoco.MjModel.from_xml_string(xml, {'t.stl': blob})
    d = mujoco.MjData(m)
    w = me.World(m, d, {'b': m.body('b').id}, ['b'], {}, 10.0, mesh_files=me._mesh_files(xml))
    p = w.mesh_placements()['b'][0]
    k = m.geom_dataid[0]
    vc = m.mesh_vert[m.mesh_vertadr[k]:m.mesh_vertadr[k] + m.mesh_vertnum[k]]
    Rg = np.zeros(9)
    mujoco.mju_quat2Mat(Rg, m.geom_quat[0])
    body_c = [m.geom_pos[0] + Rg.reshape(3, 3) @ v for v in vc]
    R = np.zeros(9)
    mujoco.mju_quat2Mat(R, np.array(p['quat']))
    placed = [np.array(p['pos']) + R.reshape(3, 3) @ (np.array(p['scale']) * v) for v in V]
    err = max(min(float(np.linalg.norm(a - b)) for b in body_c) for a in placed)
    check('the raw file placed by (scale, pos, quat) lands on MuJoCo\'s compiled vertices in the body frame: '
          'worst %.1e m (float32 STL)' % err, err < 1e-7 and p['asset'] == 't.stl' and p['scale'] ==
          [0.001, 0.0012, 0.0009], extra=str(p))
    check('mesh_files reads name, file and a 1-value scale', me._mesh_files(
        '<mujoco><asset><mesh file="a/peg.stl" scale="0.001"/></asset></mujoco>') ==
        {'peg': {'file': 'a/peg.stl', 'scale': [0.001] * 3}})

print('\n%d/%d checks passed' % (sum(_results), len(_results)))
sys.exit(0 if all(_results) else 1)
