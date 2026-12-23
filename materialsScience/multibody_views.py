"""
@module materialsScience.multibody_views

mj-12 (Dustin 2026-12-22): a multibody run re-rendered through Polari's 3D views. A run of a MultibodyModelDefinition
with run.record_fps > 0 carries a RECORDING (engines.mujoco_engine: multibody-recording/1). Here it becomes rows the
views read, the pattern waxprint and the pendulum use:

  persist_recording(manager, model, run_name=None)
      -> one SimulationRun (simulation_ref 'multibody-world') + one MultibodyBodySimState per (body, frame)
  view_rows(recording, run, model)
      PURE: the same rows as dicts (selftests, other routes)

and a simSpace3D scene, 'multibody-worlds', whose binding replays them with the scrubber (?run=<run>): position and
quaternion from the rows, the world's z-up turned into the view's y-up by the binding's frame (simSpace compile_3d), a
cube scaled to each body's extent standing in for its mesh until simSpace loads the MJCF's STL assets.

Importing this module appends the scene + binding to the shared simSpace seed lists (the crystal_scene_seed idiom).
"""
import json

from simulations.seed_data import SEED_PENDULUM_BINDINGS, SEED_PENDULUM_SIMSPACES

SCENE = 'multibody-worlds'
SIM = 'multibody-world'
CLS = 'MultibodyBodySimState'


def frame_rows(bodies, extents, frame, step, run, model=''):
    """One frame [t, pose per body] -> one row dict per body (shared by the recording and the live runner)."""
    rows = []
    t = frame[0]
    for b, pose in zip(bodies, frame[1:]):
        e = (extents or {}).get(b)
        size = [e[1][i] - e[0][i] for i in range(3)] if e else [0.0, 0.0, 0.0]
        rows.append(dict(name='%s/%s/%d' % (run, b, step), simulation_run_ref=run, model_ref=model, body=b,
                         step=step, time=t, px=pose[0], py=pose[1], pz=pose[2], qw=pose[3], qx=pose[4],
                         qy=pose[5], qz=pose[6], shape_ref='cube', extent_x_m=size[0], extent_y_m=size[1],
                         extent_z_m=size[2]))
    return rows


def view_rows(recording, run, model=''):
    """multibody-recording/1 -> [row dict] (one per body per frame). Refuses an unknown format."""
    if not recording or recording.get('format') != 'multibody-recording/1':
        return None
    rows = []
    for step, fr in enumerate(recording['frames']):
        rows += frame_rows(recording['bodies'], recording.get('extent_m'), fr, step, run, model)
    return rows


def _unique(manager, base):
    names = {getattr(o, 'name', None) for o in ((getattr(manager, 'objectTables', {}) or {}).get('SimulationRun', {})
                                                 or {}).values()}
    n, i = base, 2
    while n in names:
        n, i = '%s-%d' % (base, i), i + 1
    return n


def persist_recording(manager, model, run_name=None):
    """The model's last result's recording -> SimulationRun + MultibodyBodySimState rows. -> {ok, run, rows}."""
    from materialsScience.model_execution import find_model
    from materialsScience.multibody_body_sim_state import MultibodyBodySimState
    from simulations.simulation_run import SimulationRun
    row, cls = find_model(manager, model)
    if row is None or cls != 'MultibodyModelDefinition':
        return {'ok': False, 'error': "no MultibodyModelDefinition named '%s'" % model}
    res = json.loads(getattr(row, 'last_result_json', '') or '{}')
    rec = res.get('recording')
    rows = view_rows(rec, 'pending', model)
    if rows is None:
        return {'ok': False, 'error': "'%s' has no recording: run it with run.record_fps > 0" % model,
                'suggestion': {'knob': 'run.record_fps'}}
    run = _unique(manager, run_name or 'multibody-%s' % model)
    for r in view_rows(rec, run, model):
        MultibodyBodySimState(**r, manager=manager)
    n = len(rec['frames'])
    SimulationRun(name=run, simulation_ref=SIM, status='complete', total_steps=n, recorded_steps=n,
                  last_recorded_step=n - 1, label='%s (%s fps, %d bodies)' % (model, rec['fps'], len(rec['bodies'])),
                  manager=manager)
    return {'ok': True, 'run': run, 'rows': len(rows), 'frames': n, 'scene': SCENE,
            'view': '/api/simspace/%s/snapshot?run=%s' % (SCENE, run)}


SCENE_ROW = {
    'name': SCENE,
    'description': 'Multibody worlds (MuJoCo, mj-12): every recorded body of a run, replayed with the scrubber. '
                   'Pick a run (?run=); each body is drawn as a box of its extent until its mesh loads.',
    'dimensionality': '3d',
    'coordinate_system': 'math',
    'unit_scale': 1.0,
    'viewport_json': json.dumps({'center': [0, 0.2, 0], 'extent': [1.0, 0.6, 1.0]}),
    'bound_classes_json': json.dumps([{'className': CLS}]),
    'definition': json.dumps({'freestanding': []}),
    'owning_module': 'materialsScience',
}

BINDING_ROW = {
    'name': '%s-3d' % CLS, 'class_name': CLS, 'dimensionality': '3d', 'enabled': True,
    'binding_json': json.dumps({
        'enabled': True, 'dimensionality': '3d', 'kind': 'object',
        'frame': 'z-up',
        'position': {'kind': 'fields', 'fields': {'x': 'px', 'y': 'py', 'z': 'pz'}},
        'rotation': {'kind': 'quaternion', 'fields': {'w': 'qw', 'x': 'qx', 'y': 'qy', 'z': 'qz'}},
        'scale': {'kind': 'per-axis', 'fields': {'x': 'extent_x_m', 'y': 'extent_y_m', 'z': 'extent_z_m'}},
        'visual': {'shapeRef': {'fromField': 'shape_ref', 'default': 'cube'}, 'styleRef': 'matte-blue'},
        'clickAction': 'navigate-to-instance', 'defaultVisible': True,
        'temporal': {'kind': 'time', 'field': 'time', 'unit': 's', 'cumulative': False},
    }),
}

if not any(s.get('name') == SCENE for s in SEED_PENDULUM_SIMSPACES):
    SEED_PENDULUM_SIMSPACES.append(SCENE_ROW)
    SEED_PENDULUM_BINDINGS.append(BINDING_ROW)
