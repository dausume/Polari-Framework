"""
mj-12 selftest: a multibody RECORDING replayed through simSpace3D (materialsScience.multibody_views + the compile_3d
rotation / frame support). Pure: no mujoco, no server.

  PYTHONPATH=.:modules python3 -m materialsScience.selftest_multibody_views
"""
import json
import math
import random
import sys
from types import SimpleNamespace

from materialsScience import multibody_views as mv
from simSpace.compilers.compile_3d import compile_3d, quat_to_euler_xyz
from simulations.seed_data import SEED_PENDULUM_BINDINGS, SEED_PENDULUM_SIMSPACES

_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print('%s: %s' % ('PASS' if cond else 'FAIL', label) + ('  [%s]' % extra if extra and not cond else ''))


def qmat(q):
    w, x, y, z = q
    return [[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
            [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
            [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]]


def euler_mat(e):
    """three.js Euler order 'XYZ': R = Rx Ry Rz"""
    ax, ay, az = e
    cx, sx, cy, sy, cz, sz = math.cos(ax), math.sin(ax), math.cos(ay), math.sin(ay), math.cos(az), math.sin(az)
    Rx = [[1, 0, 0], [0, cx, -sx], [0, sx, cx]]
    Ry = [[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]
    Rz = [[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]]
    mm = lambda A, B: [[sum(A[i][k] * B[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
    return mm(mm(Rx, Ry), Rz)


def mv3(R, v):
    return [sum(R[i][k] * v[k] for k in range(3)) for i in range(3)]


h = math.sqrt(0.5)
REC = {'format': 'multibody-recording/1', 'fps': 10.0, 'bodies': ['plate', 'peg'],
       'extent_m': {'plate': [[-0.05, -0.02, -0.003], [0.05, 0.02, 0.003]], 'peg': None},
       'frames': [[0.0, [0.0, 0.0, 0.1, 1.0, 0.0, 0.0, 0.0], [0.2, 0.3, 0.5, 1.0, 0.0, 0.0, 0.0]],
                  [0.1, [0.0, 0.0, 0.09, h, 0.0, 0.0, h], [0.2, 0.3, 0.45, 1.0, 0.0, 0.0, 0.0]]]}

print('== recording -> rows ==')
rows = mv.view_rows(REC, 'run-a', 'w')
check('one row per body per frame, world values unchanged (metres, z-up), extent from the engine (absent = 0)',
      len(rows) == 4 and rows[2]['name'] == 'run-a/plate/1' and rows[2]['pz'] == 0.09 and rows[2]['qz'] == h
      and abs(rows[0]['extent_x_m'] - 0.1) < 1e-12 and rows[1]['extent_x_m'] == 0.0)
check('an unknown recording format is refused', mv.view_rows({'format': 'x'}, 'r') is None)

print('\n== simSpace3D compile (the multibody-worlds scene) ==')
scene = next((s for s in SEED_PENDULUM_SIMSPACES if s['name'] == mv.SCENE), None)
check('the multibody-worlds scene and its binding are seeded on import', scene is not None
      and any(b['class_name'] == 'MultibodyBodySimState' for b in SEED_PENDULUM_BINDINGS))
other = mv.view_rows(REC, 'run-b', 'w')
mgr = SimpleNamespace(objectTypingDict={}, objectTables={
    'MultibodyBodySimState': {r['name']: SimpleNamespace(**r) for r in rows + other},
    'SimSpaceBindingDefinition': {b['name']: SimpleNamespace(**b) for b in SEED_PENDULUM_BINDINGS}})
warn = []
objs, _c, _v = compile_3d(mgr, SimpleNamespace(**scene), warn, [], run_filter='run-a')
by = {o['label']: o for o in objs}
check('?run= keeps that run\'s rows only: %d objects' % len(objs), len(objs) == 4 and set(by) ==
      {r['name'] for r in rows}, extra=str(warn))
p = by['run-a/peg/1']
check('z-up world -> y-up view: (x, y, z) = (0.2, 0.3, 0.45) is drawn at (0.2, 0.45, -0.3)',
      all(abs(a - b) < 1e-12 for a, b in zip(p['position'], [0.2, 0.45, -0.3])), extra=str(p['position']))
pl = by['run-a/plate/1']
R = euler_mat(pl['rotation'])
check('the plate turned +90 deg about world z: its local x points along world +y = view (0, 0, -1); the emitted '
      'Euler XYZ (the viewer\'s convention) gives exactly that', all(abs(a - b) < 1e-9 for a, b in
                                                                     zip(mv3(R, [1, 0, 0]), [0, 0, -1])),
      extra=str(mv3(R, [1, 0, 0])))
check('unturned body: world up (+z) is view up (+y)', all(abs(a - b) < 1e-9 for a, b in zip(
    mv3(euler_mat(by['run-a/plate/0']['rotation']), [0, 0, 1]), [0, 1, 0])))
check('the box stand-in is scaled to the body\'s extent (per axis, body frame)',
      all(abs(a - b) < 1e-12 for a, b in zip(pl['scale'], [0.1, 0.04, 0.006])), extra=str(pl.get('scale')))
check('the scrubber reads the recording\'s time', pl.get('temporalValue') == 0.1)

print('\n== quaternion -> Euler XYZ ==')
rnd = random.Random(7)
worst = 0.0
for _ in range(500):
    q = [rnd.gauss(0, 1) for _ in range(4)]
    n = math.sqrt(sum(c * c for c in q))
    q = [c / n for c in q]
    A, B = qmat(q), euler_mat(quat_to_euler_xyz(q))
    worst = max(worst, max(abs(A[i][j] - B[i][j]) for i in range(3) for j in range(3)))
for q in ([h, 0, h, 0], [h, 0, -h, 0]):                  # gimbal: y = +-90 deg
    A, B = qmat(q), euler_mat(quat_to_euler_xyz(q))
    worst = max(worst, max(abs(A[i][j] - B[i][j]) for i in range(3) for j in range(3)))
check('500 random rotations and both gimbal poles come back as the same matrix: worst %.1e' % worst, worst < 1e-9)

print('\n== persist_recording ==')
made = {'MultibodyBodySimState': [], 'SimulationRun': []}
import materialsScience.multibody_body_sim_state as mbs
import simulations.simulation_run as sr
_keep = (mbs.MultibodyBodySimState, sr.SimulationRun)
mbs.MultibodyBodySimState = lambda manager=None, **k: made['MultibodyBodySimState'].append(k)
sr.SimulationRun = lambda manager=None, **k: made['SimulationRun'].append(k)
try:
    M = SimpleNamespace(objectTables={'MultibodyModelDefinition': {'w': SimpleNamespace(
        name='w', last_result_json=json.dumps({'ok': True, 'recording': REC}))}, 'SimulationRun': {
        'x': SimpleNamespace(name='multibody-w')}})
    out = mv.persist_recording(M, 'w')
    none = mv.persist_recording(SimpleNamespace(objectTables={'MultibodyModelDefinition': {'v': SimpleNamespace(
        name='v', last_result_json='{}')}}), 'v')
finally:
    mbs.MultibodyBodySimState, sr.SimulationRun = _keep
check('a recorded run becomes one SimulationRun (a fresh name: multibody-w is taken) + 4 body rows, and names its '
      'snapshot', out['ok'] and out['run'] == 'multibody-w-2' and len(made['MultibodyBodySimState']) == 4
      and made['SimulationRun'][0]['simulation_ref'] == 'multibody-world'
      and out['view'].endswith('?run=multibody-w-2'), extra=str(out))
check('a run without a recording is refused, naming run.record_fps', not none['ok']
      and none['suggestion']['knob'] == 'run.record_fps')

print('\n%d/%d checks passed' % (sum(_results), len(_results)))
sys.exit(0 if all(_results) else 1)
