"""
mj-12 selftest: the live (real-time) route, materialsScience.multibody_live. Host checks (no mujoco) cover the wiring
and refusals; with mujoco (a scratch container) a live run must give exactly the recorded run's frames, also after the
held world is lost and rebuilt, and must refuse to go on when the stored rows no longer match the world.

  PYTHONPATH=.:modules python3 -m materialsScience.selftest_multibody_live
"""
import importlib
import json
import sys
from types import SimpleNamespace

import materialsScience.multibody_body_sim_state as mbs
import simulations.simulation_run as sr
from materialsScience import model_execution as mx
from materialsScience import multibody_live as ml
from materialsScience import multibody_views as mv
from materialsScience.engine_model_seed import SEED_ENGINE_MODEL_TEMPLATES
from materialsScience.engines import mujoco_engine as me

_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print('%s: %s' % ('PASS' if cond else 'FAIL', label) + ('  [%s]' % extra if extra and not cond else ''))


class _DB:
    def saveInstanceInDB(self, row):
        pass


class _M:
    def __init__(self):
        self.objectTables, self.db = {}, _DB()

    def add(self, cls, row):
        self.objectTables.setdefault(cls, {})[row.name] = row


def _row_class(cls):
    def make(manager=None, **k):
        r = SimpleNamespace(**k)
        manager.add(cls, r)
        return r
    return make


T = 'materialsScience/templates/mujoco/primitive_bodies.xml'
SPHERE = dict(name='ball', pos='0 0 1', free=True, type='sphere', size='0.02', mass='0.1', mu='0.5')


def world(name, run):
    return SimpleNamespace(name=name, display_name=name, description='', physics_ref='multibody-mujoco-world',
                           enabled=True, world_json=json.dumps(dict(template=T, context=dict(
                               model=name, timestep='0.002', gravity_z='-9.80665', floor=None, bodies=[SPHERE]))),
                           run_json=json.dumps(run), derived_from_json='{}', last_result_json='{}',
                           last_executed_at='', notes='')


M = _M()
for t in SEED_ENGINE_MODEL_TEMPLATES:
    M.add('EngineModelTemplate', SimpleNamespace(**t))
RUN = dict(duration_s=0.1, record_fps=50)
M.add('MultibodyModelDefinition', world('fall', RUN))
M.add('MultibodyModelDefinition', world('nofps', dict(duration_s=0.1)))
_keep = (mbs.MultibodyBodySimState, sr.SimulationRun)
mbs.MultibodyBodySimState = _row_class('MultibodyBodySimState')
sr.SimulationRun = _row_class('SimulationRun')

try:
    print('== wiring ==')
    check('three analyses, each callable_ref resolves to a function of multibody_live',
          [a['name'] for a in ml.SEED_ANALYSES] == [ml.START, ml.STEP, ml.STOP]
          and all(callable(getattr(importlib.import_module(a['callable_ref'].split(':')[0]),
                                   a['callable_ref'].split(':')[1])) for a in ml.SEED_ANALYSES))
    rec = {'format': 'multibody-recording/1', 'fps': 10, 'bodies': ['a', 'b'],
           'frames': [[0.0, [0, 0, 1, 1, 0, 0, 0], [1, 0, 1, 1, 0, 0, 0]],
                      [0.1, [0, 0, .9, 1, 0, 0, 0], [1, 0, .9, 1, 0, 0, 0]]],
           'extent_m': {'a': [[-.1, -.1, -.1], [.1, .1, .1]]}}
    check('frame_rows gives exactly view_rows\' rows for a frame (one code path for both routes)',
          mv.frame_rows(rec['bodies'], rec['extent_m'], rec['frames'][1], 1, 'r', 'm') == mv.view_rows(rec, 'r', 'm')[2:])
    check('an unknown model is refused', not ml.start_multibody_live(M, 'nope')['ok'])
    check('an unknown run is refused', not ml.step_multibody_live(M, 'nope')['ok'])
    M.add('SimulationRun', SimpleNamespace(name='done', status='complete', parameter_overrides_json='{}'))
    check('a run that is not running is refused', 'not running' in ml.step_multibody_live(M, 'done').get('error', ''))

    if not me.capability()['available']:
        r = ml.start_multibody_live(M, 'fall')
        check('without mujoco a live start is refused (capability gate), and no run is made',
              not r['ok'] and not [x for x in M.objectTables.get('SimulationRun', {}) if x.startswith('multibody-live')],
              extra=str(r))
    else:
        print('\n== live = recorded (mujoco %s) ==' % me.capability()['version'])
        recd = mx.execute_model(M, 'fall')
        frames = recd['result']['recording']['frames']
        check('the recorded run has 6 frames at t = 0 .. 0.1 s', len(frames) == 6, extra=len(frames))

        def live_frames(run):
            t = M.objectTables['MultibodyBodySimState']
            rows = sorted((o for o in t.values() if o.simulation_run_ref == run), key=lambda o: o.step)
            return [[o.time, [o.px, o.py, o.pz, o.qw, o.qx, o.qy, o.qz]] for o in rows]

        check('a model without run.record_fps is refused, naming the knob',
              ml.start_multibody_live(M, 'nofps').get('suggestion', {}).get('knob') == 'run.record_fps')
        s = ml.start_multibody_live(M, 'fall')
        a = ml.step_multibody_live(M, s['run'], frames='3')
        b = ml.step_multibody_live(M, s['run'], frames='10')
        check('start writes frame 0; steps of 3 then the rest give 3 + 2 new frames and complete at 0.1 s',
              s['ok'] and a['new_frames'] == 3 and a['state'] == 'running' and b['new_frames'] == 2
              and b['state'] == 'complete' and M.objectTables['SimulationRun'][s['run']].status == 'complete',
              extra='%s %s' % (a, b))
        check('every live frame equals the recorded frame exactly', live_frames(s['run']) == frames,
              extra=str(live_frames(s['run'])[:2]))
        check('the completed live run reports the same end state as the recorded run',
              b['bodies']['ball']['end_pos_m'] == recd['result']['bodies']['ball']['end_pos_m'])

        s2 = ml.start_multibody_live(M, 'fall')
        ml.step_multibody_live(M, s2['run'], frames='2')
        ml._LIVE.clear()                                     # the process lost the held world (a restart)
        c = ml.step_multibody_live(M, s2['run'], frames='10')
        check('a lost world is rebuilt and replayed, and the run goes on to the same frames',
              c['ok'] and c['resumed'] and c['state'] == 'complete' and live_frames(s2['run']) == frames, extra=str(c))

        s3 = ml.start_multibody_live(M, 'fall')
        ml.step_multibody_live(M, s3['run'], frames='2')
        ml._LIVE.clear()
        bad = M.objectTables['MultibodyBodySimState']['%s/ball/2' % s3['run']]
        bad.pz += 1e-6
        d = ml.step_multibody_live(M, s3['run'])
        check('a rebuilt world that does not reproduce the stored frame is refused', not d['ok']
              and 'does not reproduce' in d['error'], extra=str(d))

        s4 = ml.start_multibody_live(M, 'fall')
        e = ml.stop_multibody_live(M, s4['run'])
        check('stop cancels the run, keeps its rows and releases the world',
              e['status'] == 'canceled' and s4['run'] not in ml._LIVE and len(live_frames(s4['run'])) == 1)

        ml._LIVE.clear()
        held = [ml.start_multibody_live(M, 'fall') for _ in range(ml.MAX_LIVE_WORLDS)]
        over = ml.start_multibody_live(M, 'fall')
        check('past MAX_LIVE_WORLDS held worlds a start is refused, naming the knob',
              all(h['ok'] for h in held) and not over['ok']
              and over['suggestion']['knob'] == 'multibody_live.MAX_LIVE_WORLDS')
        ml._LIVE.clear()
finally:
    mbs.MultibodyBodySimState, sr.SimulationRun = _keep

print('\n%d/%d checks passed' % (sum(_results), len(_results)))
sys.exit(0 if all(_results) else 1)
