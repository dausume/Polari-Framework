"""
@module materialsScience.multibody_live

mj-12 realtime route: a MultibodyModelDefinition run LIVE, frame by frame, into the same MultibodyBodySimState rows a
recording persists (materialsScience.multibody_views), so the simSpace3D viewer's LIVE mode shows each frame as it
lands and REPLAY scrubs the same run afterwards.

Polari has no background runner (simulations.design_space_rows), so this is the bounded-batch pattern:

  start_multibody_live(manager, model, run_name='', duration_s='')  -> a SimulationRun (running) + frame 0 rows
  step_multibody_live(manager, run, frames='10', budget_s='5')      -> up to `frames` more frames, within budget_s
  stop_multibody_live(manager, run)                                 -> status canceled, world released

The world is held in this process (engines.mujoco_engine.World), stepped exactly as the recorded run steps it, so live
frame k equals recorded frame k. If the process lost it (a restart), the next step rebuilds the world and replays it
to the last stored frame, and goes on only if that replayed frame equals the stored row (MuJoCo steps the same
compiled world identically); otherwise it refuses.

Each call is also an AnalysisDefinition (multibody-live-start / -step / -stop) with its SolutionDefinition.
"""
import json
import time

from materialsScience.multibody_views import SCENE, SIM, frame_rows

#: Worlds held at once in one process (each holds an MjModel + MjData). A knob, not a measured limit.
MAX_LIVE_WORLDS = 4
_LIVE = {}


def _run_row(manager, name):
    t = ((getattr(manager, 'objectTables', {}) or {}).get('SimulationRun', {}) or {})
    for o in (t.values() if isinstance(t, dict) else t):
        if getattr(o, 'name', None) == name:
            return o
    return None


def _open(manager, model):
    from materialsScience.engines import mujoco_engine
    from materialsScience.model_execution import find_model, prepare_model
    row, cls = find_model(manager, model)
    if row is None or cls != 'MultibodyModelDefinition':
        return None, {'ok': False, 'error': "no MultibodyModelDefinition named '%s'" % model}
    prep = prepare_model(manager, model)
    if not prep.get('ok'):
        return None, prep
    if prep.get('engine') != 'multibody.mujoco-world':
        return None, {'ok': False, 'error': "'%s' runs on %s, not multibody.mujoco-world: nothing to step" % (
            model, prep.get('engine'))}
    inputs = prep['inputs']
    if not float(inputs.get('record_fps') or 0.0) > 0:
        return None, {'ok': False, 'error': "'%s' has no run.record_fps: a live run needs a frame rate" % model,
                      'suggestion': {'knob': 'run.record_fps'}}
    o = mujoco_engine.open_world(inputs)
    if not o['ok']:
        return None, o
    return dict(world=o['world'], model=model, duration_s=float(inputs.get('duration_s') or 0.0)), None


def _write(manager, live, frame, step, run):
    from materialsScience.multibody_body_sim_state import MultibodyBodySimState
    w = live['world']
    for r in frame_rows(list(w.ids), live['extents'], frame, step, run, live['model'], live['meshes']):
        MultibodyBodySimState(**r, manager=manager)


def start_multibody_live(manager, model='', run_name='', duration_s=''):
    """A live run of a MultibodyModelDefinition: frame 0 rows now; step_multibody_live for the rest."""
    from materialsScience.multibody_views import _unique
    from simulations.simulation_run import SimulationRun
    if len(_LIVE) >= MAX_LIVE_WORLDS:
        return {'ok': False, 'error': '%d live worlds already held: stop one first (%s)' % (
            len(_LIVE), ', '.join(sorted(_LIVE))), 'suggestion': {'knob': 'multibody_live.MAX_LIVE_WORLDS'}}
    live, err = _open(manager, model or '')
    if err:
        return err
    if duration_s not in ('', None):
        live['duration_s'] = float(duration_s)
    live['extents'] = live['world'].extents()
    live['meshes'] = live['world'].mesh_placements()
    run = _unique(manager, run_name or 'multibody-live-%s' % model)
    _write(manager, live, live['world'].sample(), 0, run)
    w = live['world']
    SimulationRun(name=run, simulation_ref=SIM, status='running', started_at=time.strftime('%Y-%m-%dT%H:%M:%SZ',
                                                                                           time.gmtime()),
                  total_steps=0, recorded_steps=1, last_recorded_step=0,
                  label='%s live (%s fps, %d bodies)' % (model, w.fps, len(w.ids)),
                  parameter_overrides_json=json.dumps({'model': model, 'duration_s': live['duration_s']}),
                  manager=manager)
    live['frames'] = 1
    _LIVE[run] = live
    return {'ok': True, 'run': run, 'frames': 1, 'time_s': 0.0, 'duration_s': live['duration_s'], 'scene': SCENE,
            'view': '/api/simspace/%s/snapshot?run=%s' % (SCENE, run)}


def _stored_frame(manager, run, step, bodies):
    t = ((getattr(manager, 'objectTables', {}) or {}).get('MultibodyBodySimState', {}) or {})
    by_body = {}
    for o in (t.values() if isinstance(t, dict) else t):
        if getattr(o, 'simulation_run_ref', None) == run and getattr(o, 'step', None) == step:
            by_body[o.body] = [o.px, o.py, o.pz, o.qw, o.qx, o.qy, o.qz]
    return [by_body.get(b) for b in bodies]


def _resume(manager, run, row):
    """Rebuild a lost world and replay it to the last stored frame; refuse unless that frame matches the rows."""
    try:
        params = json.loads(getattr(row, 'parameter_overrides_json', '') or '{}')
    except ValueError:
        params = {}
    if not params.get('model'):
        return None, {'ok': False, 'error': "run '%s' is not a multibody live run" % run}
    live, err = _open(manager, params['model'])
    if err:
        return None, err
    last = int(getattr(row, 'last_recorded_step', 0) or 0)
    w = live['world']
    fr = w.sample()
    for _ in range(last):
        fr = w.next_frame()
    if _stored_frame(manager, run, last, list(w.ids)) != fr[1:]:
        return None, {'ok': False, 'error': "run '%s': the rebuilt world does not reproduce stored frame %d (the "
                                            "model changed?); start a new live run" % (run, last)}
    live['duration_s'] = float(params.get('duration_s', live['duration_s']))
    live['extents'] = w.extents()
    live['meshes'] = w.mesh_placements()
    live['frames'] = last + 1
    _LIVE[run] = live
    return live, None


def step_multibody_live(manager, run='', frames='10', budget_s='5'):
    """Up to `frames` more frames of a live run (fewer if budget_s wall seconds pass); complete at duration_s."""
    row = _run_row(manager, run or '')
    if row is None:
        return {'ok': False, 'error': "no SimulationRun named '%s'" % run}
    if getattr(row, 'status', '') != 'running':
        return {'ok': False, 'error': "run '%s' is %s, not running" % (run, getattr(row, 'status', ''))}
    live = _LIVE.get(run)
    resumed = False
    if live is None:
        live, err = _resume(manager, run, row)
        if err:
            return err
        resumed = True
    w, n, t0 = live['world'], 0, time.perf_counter()
    end = live['duration_s']
    while n < max(1, int(frames or 1)) and time.perf_counter() - t0 < float(budget_s or 5):
        fr = w.next_frame(until_s=end)
        if fr is None:
            break
        _write(manager, live, fr, live['frames'], run)
        live['frames'] += 1
        n += 1
    done = w.d.time >= end - 1e-12
    row.recorded_steps = live['frames']
    row.last_recorded_step = live['frames'] - 1
    row.total_steps = int(round(w.d.time / float(w.m.opt.timestep)))
    out = {'ok': True, 'run': run, 'new_frames': n, 'frames': live['frames'], 'time_s': round(float(w.d.time), 9),
           'resumed': resumed, 'state': 'complete' if done else 'running'}
    if done:
        row.status = 'complete'
        row.completed_at = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
        out['bodies'] = w.summary()
        _LIVE.pop(run, None)
    return out


def stop_multibody_live(manager, run=''):
    """Cancel a live run: its rows stay (replayable); the held world is released."""
    row = _run_row(manager, run or '')
    if row is None:
        return {'ok': False, 'error': "no SimulationRun named '%s'" % run}
    _LIVE.pop(run, None)
    if getattr(row, 'status', '') == 'running':
        row.status = 'canceled'
        row.completed_at = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
    return {'ok': True, 'run': run, 'status': row.status, 'frames': int(getattr(row, 'recorded_steps', 0) or 0)}


START, STEP, STOP = 'multibody-live-start', 'multibody-live-step', 'multibody-live-stop'


def _analysis(name, fn, desc, params):
    return {'name': name, 'domain': 'materialsScience', 'callable_ref': 'materialsScience.multibody_live:' + fn,
            'description': desc, 'params_json': json.dumps(params), 'enabled': True, 'is_prior': False,
            'provenance_id': 'mj-12-multibody-live',
            'notes': 'Dustin 2026-12-22: runs re-rendered in Polari 3D views, real time or replay. Bounded batches '
                     '(no background runner in Polari).'}


SEED_ANALYSES = [
    _analysis(START, 'start_multibody_live',
              'Start a live run of a MultibodyModelDefinition (multibody.mujoco-world, run.record_fps > 0): a '
              'SimulationRun and frame 0 rows in the multibody-worlds scene.',
              {'model': 'MultibodyModelDefinition name', 'run_name': 'default multibody-live-<model>',
               'duration_s': "simulated seconds (default the model's run.duration_s)"}),
    _analysis(STEP, 'step_multibody_live',
              'Up to `frames` more frames of a live run, within budget_s wall seconds; call until state = complete.',
              {'run': 'SimulationRun name', 'frames': 'frames per call (default 10)',
               'budget_s': 'wall seconds per call (default 5)'}),
    _analysis(STOP, 'stop_multibody_live', 'Cancel a live run; its rows stay replayable.',
              {'run': 'SimulationRun name'}),
]


def live_seed_pairs():
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    from simulations.design_space_rows import _solution
    sols = [_solution(a['name'], json.loads(a['params_json']), a['description']) for a in SEED_ANALYSES]
    return [('AnalysisDefinition', AnalysisDefinition, SEED_ANALYSES), ('SolutionDefinition', SolutionDefinition, sols)]
