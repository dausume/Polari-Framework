"""
@module mech.mech_step_settle_selftest

mj-4: the step-settle analysis (mech.custom.step_settle) on a hand-made plan and geometry whose numbers are closed form
(the channel and cube of mech_mjcf_scene_selftest: a 20 x 20 x 40 mm U-channel with a 10 x 10 groove, 8 mm cubes).

  unit 'main': base channel; place-unit 'sub' (cubes w1, w2 built first); place block into the groove (rests at
  z = 10 + 4 = 14 mm); fasten lid on the block (steel); place peg on the bench against the channel's side (steel: its pair is
  not in the table); place drop in mid-air, nothing under it.

Checks the scene follows the step order (the lid, fitted after the block, is not in the block's scene; the sub's
cubes are there for every later step), the neighbourhood is reach = pos_tol + r x rot_tol, a step whose friction
pair has no source is not run and names the pair, every knob is required with its basis, a rigid sub-assembly step is
not run. With mujoco importable: the block is SEATED in the groove, the drop is UNSUPPORTED; otherwise NOT RUN.

  PYTHONPATH=.:modules python3 -m mech.mech_step_settle_selftest
"""
import math
import os
import sys

import numpy as np

from mech import mech_mjcf_scene_selftest as base     # writes the channel and cube meshes, prints its own checks
from mech.custom import step_settle as ss

_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print('%s: %s' % ('PASS' if cond else 'FAIL', label) + ('  [%s]' % extra if extra and not cond else ''))


print('\n\n######## mj-4 step settle ########')
g = base.geometry()
g['variants']['chan']['material'] = 'pla'
g['variants']['cube']['material'] = 'pla'
steel = dict(g['variants']['cube'], material='steel_carbon', mass_g=512.0 * 7850e-6)
g['variants']['steelcube'] = steel
I = np.eye(3).tolist()
g['bodies'] = dict(
    channel=dict(variant='chan', pos=[0, 0, 0], rot=I),
    w1=dict(variant='cube', pos=[0, 30, 4], rot=I), w2=dict(variant='cube', pos=[0, 30, 12], rot=I),
    block=dict(variant='cube', pos=[0, 0, 14.0], rot=I),
    lid=dict(variant='steelcube', pos=[0, 0, 22.0], rot=I),
    peg=dict(variant='steelcube', pos=[14.0, 0, 4.0], rot=I),
    drop=dict(variant='cube', pos=[0, -200, 100.0], rot=I))
S = lambda seq, unit, kind, moved, mu=None: dict(seq=seq, id='%s/%03d' % (unit, seq), unit=unit, kind=kind,
                                                  moved=moved, moved_unit=mu, direction=[0, 0, -1], title=kind)
plan = dict(ok=True, units={'main': dict(parent=None), 'main/sub': dict(parent='main')}, steps=[
    S(1, 'main/sub', 'base', ['w1']), S(2, 'main/sub', 'place', ['w2']),
    S(3, 'main', 'base', ['channel']), S(4, 'main', 'place-unit', ['w1', 'w2'], 'main/sub'),
    S(5, 'main', 'place', ['block']), S(6, 'main', 'fasten', ['lid']),
    S(7, 'main', 'place', ['peg']), S(8, 'main', 'place', ['drop'])])
FR = dict(pairs={'pla|pla': dict(mu=0.35, basis='test input')})
KN = {k: dict(value=v, basis='test input') for k, v in
      dict(pos_tol_mm=0.5, rot_tol_deg=1.0, settle_time_s=0.5, rest_speed_mm_s=1.0).items()}

before, content = ss.presence(plan)
check('presence follows the step order: before the block (main/005) there are the channel and the sub-assembly\'s '
      'whole content, never the lid fitted after it',
      sorted(before['main/005'][1]) == ['channel', 'w1', 'w2'] and 'lid' not in before['main/005'][1]
      and before['main/sub/002'][1] == ['w1'] and sorted(content['main/sub']) == ['w1', 'w2'],
      extra=str(before))

J = ss.jobs(plan, g, FR, 'bench-test', KN)
jb = {j['part']: j for j in J.get('jobs', [])}
sk = {s['step']: s for s in J.get('skipped', [])}
check('jobs built for the place steps the table covers (w2, block, drop); the lid is a fasten step, never released',
      J['ok'] and sorted(jb) == ['block', 'drop', 'w2'], extra=str(J.get('error') or sorted(jb)))
r = 4.0 * math.sqrt(3)                                    # half diagonal of an 8 mm cube
reach = 0.5 + r * math.radians(1.0)
check('reach = pos_tol + r x rot_tol = 0.5 + %.4f x %.6f = %.4f mm' % (r, math.radians(1.0), reach),
      abs(jb['block']['reach_mm'] - reach) < 1e-9 and abs(jb['block']['half_diagonal_mm'] - r) < 1e-9)
check('the block\'s scene holds only its neighbours: the channel (touching) and not the sub\'s cubes 26 mm away',
      jb['block']['near'] == ['channel'] and jb['block']['present'] == 3)
check('the drop in mid-air has nothing in reach and no surface (it is 96 mm above the bench)',
      jb['drop']['near'] == [] and jb['drop']['floor'] is None)
check('the peg (steel, on the bench) is NOT RUN and names its pair: no stated friction for pla|steel_carbon',
      sk.get('main/007', {}).get('verdict') == 'not-run' and sk['main/007'].get('pair') == 'pla|steel_carbon')
check('the place-unit step is NOT RUN (a rigid sub-assembly release is not built yet)',
      sk.get('main/004', {}).get('verdict') == 'not-run')
check('every knob is required with its basis; the friction table is required; down other than -z is refused',
      all(ss.jobs(plan, g, FR, 'b', dict(KN, **{k: dict(value=1.0)}))['knob'] == k for k in ss.KNOBS)
      and ss.jobs(plan, g, dict(mu=0.3, basis='x'), 'b', KN)['knob'] == 'friction'
      and ss.jobs(plan, g, FR, 'b', KN, down=(0, -1, 0))['knob'] == 'down')
check('the released part is free with its B-rep mass; the present parts are named as held',
      abs(jb['block']['mass_kg'] - 512.0 * base.RHO / 1000.0) < 1e-12 and 'held fixed' in J['held'])

from types import SimpleNamespace
from mech.custom import material_core as mc
from mech.mech_material_seed import SEED_MECH_MATERIAL_OPTIONS as OPTIONS
rows = mc.core_seed_rows(OPTIONS)                         # the material model as the seed builds it
TT = {cls: {r['name']: SimpleNamespace(**r) for r in rs} for cls, rs in rows.items()}
TT['MechMaterialOption'] = {o['name']: SimpleNamespace(**o) for o in OPTIONS}
MGR = SimpleNamespace(objectTables=TT)
C = ss.friction_from_core(MGR, ['pla', 'steel_carbon', 'aluminium-6061-t6', 'bench-test'])
P = C['pairs']
check('friction from the material model (material_view.interaction): PLA on PLA 0.12 (its own frictionStaticSelf, '
      'Santana et al. 2021) and PLA on steel 0.20 (Stoimenov et al. 2024) VALID; aluminium on PLA 0.20 a derived '
      'reference estimate, PROVISIONAL; the bench material is a named gap',
      P['pla|pla']['mu'] == 0.12 and P['pla|pla']['grade'] == 'valid' and 'doi 10.1177/1464420720978997' in P['pla|pla']['basis']
      and P['pla|steel_carbon']['mu'] == 0.20 and P['pla|steel_carbon']['grade'] == 'valid'
      and P['aluminium-6061-t6|pla']['mu'] == 0.20 and P['aluminium-6061-t6|pla']['grade'] == 'provisional'
      and P['aluminium-6061-t6|pla']['basis'].startswith('derived')
      and any(x.startswith('bench-test|pla') for x in C['gaps']), (sorted(P), C['gaps'][:2]))
g2 = dict(g, variants=dict(g['variants'], alucube=dict(g['variants']['cube'], material='aluminium-6061-t6',
                                                         mass_g=512.0 * 2700e-6)),
          bodies=dict(g['bodies'], peg=dict(g['bodies']['peg'], variant='alucube')))
T2 = dict(C, pairs=dict(P, **{'bench-test|pla': dict(mu=0.3, basis='test input', grade='valid'),
                              'aluminium-6061-t6|bench-test': dict(mu=0.3, basis='test input', grade='valid')}))
J2 = ss.jobs(plan, g2, T2, 'bench-test', KN)
j2 = {j['part']: j for j in J2.get('jobs', [])}
check('an aluminium peg against the PLA channel RUNS and its job names the estimate it rests on '
      '(aluminium-6061-t6|pla); the PLA block\'s job rests on valid values only (PLA on PLA 0.12)',
      J2['ok'] and j2.get('peg', {}).get('estimates') == ['aluminium-6061-t6|pla'] and j2['block']['estimates'] == []
      and j2['block']['pairs_used']['pla|pla']['mu'] == 0.12, extra=str(J2.get('error') or j2.get('peg', {}).get('estimates')))
J3 = ss.jobs(plan, g, None, 'bench-test', KN, manager=MGR)
check('with no table the jobs read the material model; with neither a table nor a manager they refuse',
      J3['ok'] and J3['friction']['read'].startswith('materialsScience.material_view.interaction')
      and ss.jobs(plan, g, None, 'bench-test', KN)['knob'] == 'friction')
check('the floor (bench) material is required', ss.jobs(plan, g, FR, '', KN)['knob'] == 'floor_material')

try:
    import mujoco
except ImportError:
    mujoco = None
if mujoco is None:
    print('NOT RUN: mujoco is not importable here (run in the worker image or a scratch container)')
else:
    R = ss.run(dict(J, jobs=[jb['block'], jb['drop']]))
    rb = {x['part']: x for x in R['results']}
    b = rb['block']
    check('the block released in the groove is SEATED: moved %.4f mm, turned %.4f deg, normal sum %.4f N vs m g '
          '%.4f N (mujoco %s)' % (b['displacement_mm'], b['rotation_deg'], b['contact_normal_sum_n'], b['m_g_n'],
                                  b['mujoco']),
          b['verdict'] == 'seated' and abs(b['support_ratio'] - 1.0) < 0.02 and b['touching'] == ['channel'],
          extra=str(b))
    from types import SimpleNamespace as _NS
    from materialsScience import model_execution as _mx
    from materialsScience.engine_model_seed import SEED_ENGINE_MODEL_TEMPLATES as _TPL

    class _DB:
        def saveInstanceInDB(self, row):
            pass
    _W = _NS(objectTables={'EngineModelTemplate': {t['name']: _NS(**t) for t in _TPL},
                           'MultibodyModelDefinition': {jb['block']['world']['name']: _NS(**jb['block']['world'])}},
             db=_DB())
    _w = _mx.execute_model(_W, jb['block']['world']['name'])
    _wd = _w['result']['bodies']['block']['displacement_mm'] if _w.get('ok') else None
    check('the block\'s step as a MultibodyModelDefinition (mj-11) runs through Polari\'s multibody engine family '
          '(model_execution) to the same displacement as the settle run: %s mm vs %s mm' % (_wd, b['displacement_mm']),
          _w.get('ok') and abs(_wd - b['displacement_mm']) < 1e-4, extra=str(_w.get('error')))
    check('the drop with nothing under it is UNSUPPORTED (moved past reach %.4f mm at t = %.4f s)' % (reach, rb['drop']['time_s']),
          rb['drop']['verdict'] == 'unsupported' and rb['drop']['touching_at_release'] == [], extra=str(rb['drop']))

n = len(_results)
print('\n%d/%d checks passed' % (sum(_results), n))
sys.exit(0 if all(_results) and all(base._results) else 1)
