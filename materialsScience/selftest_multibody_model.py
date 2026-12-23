"""
mj-11 selftest: the multibody engine family (engines.mujoco_engine) through Polari's own execution path
(model_execution.execute_model: template row -> capability gate -> bindings -> ENGINE_REGISTRY -> result on the row),
on materialsScience/templates/mujoco/primitive_bodies.xml with closed-form answers:

  free fall    a sphere with nothing under it, stepped n = 50 steps of dt = 0.002 s: MuJoCo's semi-implicit Euler
               gives z drop = g dt^2 n (n + 1) / 2 = 9.80665 x 4e-6 x 1275 = 50.01392 mm exactly (no contact)
  rest         a 0.1 m box (half 0.05) released 1 mm above a floor comes to rest with its centre at 0.05 m and the
               contact normal sum = m g

Render runs everywhere; the run is capability-gated: without mujoco it is REFUSED by the gate (that refusal is checked),
with mujoco (a scratch container, the mj-1 worker) it runs and the numbers are checked.

  PYTHONPATH=.:modules python3 -m materialsScience.selftest_multibody_model
"""
import json
import sys
import xml.etree.ElementTree as ET
from types import SimpleNamespace

from materialsScience import model_execution as mx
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


T = 'materialsScience/templates/mujoco/primitive_bodies.xml'


def world(name, physics, bodies, floor=None, run=None, template=T):
    return SimpleNamespace(name=name, display_name=name, description='', physics_ref=physics, enabled=True,
                           world_json=json.dumps(dict(template=template, context=dict(
                               model=name, timestep='0.002', gravity_z='-9.80665', floor=floor, bodies=bodies))),
                           run_json=json.dumps(run or {}), derived_from_json='{}', last_result_json='{}',
                           last_executed_at='', notes='')


M = _M()
for t in SEED_ENGINE_MODEL_TEMPLATES:
    M.add('EngineModelTemplate', SimpleNamespace(**t))
SPHERE = dict(name='ball', pos='0 0 1', free=True, type='sphere', size='0.02', mass='0.1', mu='0.5')
BOX = dict(name='box', pos='0 0 0.051', free=True, type='box', size='0.05 0.05 0.05', mass='0.5', mu='0.5')
M.add('MultibodyModelDefinition', world('w-render', 'multibody-mjcf-render', [SPHERE, BOX], floor=dict(z='0', mu='0.5')))
M.add('MultibodyModelDefinition', world('w-fall', 'multibody-mujoco-world', [SPHERE], run=dict(duration_s=0.1, record_fps=50)))
M.add('MultibodyModelDefinition', world('w-rest', 'multibody-mujoco-world', [BOX], floor=dict(z='0', mu='0.5'),
                                        run=dict(duration_s=1.0)))
M.add('MultibodyModelDefinition', world('w-escape', 'multibody-mjcf-render', [SPHERE], template='/etc/hostname.xml'))
M.add('MultibodyModelDefinition', world('w-nokey', 'multibody-mjcf-render', [SPHERE]))
_w = json.loads(M.objectTables['MultibodyModelDefinition']['w-nokey'].world_json)
del _w['context']['gravity_z']
M.objectTables['MultibodyModelDefinition']['w-nokey'].world_json = json.dumps(_w)

print('== the family is Polari\'s own ==')
names = [t['name'] for t in SEED_ENGINE_MODEL_TEMPLATES if t['engine_kind'] == 'multibody']
check('two EngineModelTemplate rows (multibody-mjcf-render, multibody-mujoco-world); the run one gated on '
      'multibody.run', names == ['multibody-mjcf-render', 'multibody-mujoco-world']
      and json.loads(SEED_ENGINE_MODEL_TEMPLATES[-1]['capability_requirements_json']) == ['multibody.run'])
check('model_execution finds a MultibodyModelDefinition by name', mx.find_model(M, 'w-render')[1] == 'MultibodyModelDefinition')

print('\n== render (needs only Jinja2) ==')
r = mx.execute_model(M, 'w-render')
x = ET.fromstring(r['result']['xml']) if r.get('ok') else None
row = M.objectTables['MultibodyModelDefinition']['w-render']
check('the world renders through execute_model: two bodies with free joints, the floor, the timestep from the context',
      r['ok'] and [b.get('name') for b in x.iter('body')] == ['ball', 'box'] and x.find('.//geom[@name="floor"]') is not None
      and x.find('option').get('timestep') == '0.002' and len(list(x.iter('freejoint'))) == 2, extra=str(r.get('error')))
check('the result persists ON the row with its provenance (template, context and MJCF sha256; jinja2)',
      json.loads(row.last_result_json)['provenance']['template'] == T and row.last_executed_at
      and all(len(r['result']['provenance'][k]) == 64 for k in ('template_sha256', 'context_sha256', 'mjcf_sha256')))
e = mx.execute_model(M, 'w-escape')
check('a row naming a template outside the framework\'s templates/mujoco/ folders is refused (rows are editable data)',
      not e['ok'] and 'outside' in str(e.get('error')), extra=str(e))
k = mx.execute_model(M, 'w-nokey')
check('a context missing a key the template needs is refused by name (gravity_z)',
      not k['ok'] and 'gravity_z' in str(k.get('error')), extra=str(k))

print('\n== run (capability-gated) ==')
cap = me.capability()
if not cap['available']:
    g = mx.execute_model(M, 'w-fall')
    check('without mujoco the run is REFUSED by the capability gate before any engine work, with its suggestion',
          not g['ok'] and g.get('error') == 'required capability layer unavailable' and g.get('suggestions'), extra=str(g))
    print('NOT RUN: the free-fall and rest numbers (mujoco is not importable here)')
else:
    f = mx.execute_model(M, 'w-fall')
    want = 9.80665 * 0.002 ** 2 * 50 * 51 / 2 * 1000.0
    got = f['result']['bodies']['ball']['displacement_mm'] if f.get('ok') else None
    check('free fall: dropped %.5f mm in 50 steps = g dt^2 n(n+1)/2 = %.5f mm (mujoco %s)' % (got or -1, want, cap['version']),
          f['ok'] and abs(got - want) < 1e-5, extra=str(f.get('error')))
    rec = f['result'].get('recording') if f.get('ok') else None
    zs = [fr[1][2] for fr in rec['frames']] if rec else []
    wz = [1.0 - 9.80665 * 0.002 ** 2 * n * (n + 1) / 2 for n in (0, 10, 20, 30, 40, 50)]
    check('recording (mj-12) at 50 fps: 6 frames at t = 0, 0.02 .. 0.1 s, each z = 1 - g dt^2 n(n+1)/2 at its step '
          '(n = 10 k) within 1e-9 m, unit quaternion w = 1', rec and rec['format'] == 'multibody-recording/1'
          and [fr[0] for fr in rec['frames']] == [0.0, 0.02, 0.04, 0.06, 0.08, 0.1]
          and all(abs(a - b) < 1e-9 for a, b in zip(zs, wz)) and len(zs) == 6
          and all(fr[1][3:] == [1.0, 0.0, 0.0, 0.0] for fr in rec['frames']), extra=str(rec and rec['frames'][:2]))
    s = mx.execute_model(M, 'w-rest')
    b = s['result']['bodies']['box'] if s.get('ok') else {}
    check('rest: the box centre ends at z = %.5f m (half size 0.05), contact normal sum %.5f N vs m g %.5f N' % (
        (b.get('end_pos_m') or [0, 0, -1])[2], b.get('contact_normal_sum_n', -1), b.get('m_g_n', -1)),
          s['ok'] and abs(b['end_pos_m'][2] - 0.05) < 2e-4 and abs(b['support_ratio'] - 1.0) < 1e-3, extra=str(s.get('error')))

n = len(_results)
print('\n%d/%d checks passed' % (sum(_results), n))
sys.exit(0 if all(_results) else 1)
