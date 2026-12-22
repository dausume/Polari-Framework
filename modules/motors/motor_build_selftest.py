"""
@module motors.motor_build_selftest

Selftest of the hand-build radial SRM and radial DSPM assemblies (arc srx, srx-7): derived build numbers, jigs paired
round their steps, feasibility per actor, the DSPM's magnet steps, and the seeded rows. No FEM.
Run from polari-framework/: PYTHONPATH=.:modules python3 -m motors.motor_build_selftest
"""
import sys

from motors import motor_build_data as D
from motors.custom import motor_build as MB

_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print('%s: %s %s' % ('\033[92mPASS\033[0m' if cond else '\033[91mFAIL\033[0m', label, extra if not cond else ''))


r = MB.build(None, 'rsrm')
d = MB.build(None, 'dspm')
print('== builds ==')
check('both builds run and pass their verdicts (design rated, jigs paired, two hands)', r['ok'] and d['ok'],
      (r['verdict'], d['verdict']))
n = r['numbers']
check('sheets per stack derive from the design: ceil(30 mm x 0.90 / 0.5 mm) = 54', n['sheets_per_stack'] == 54)
check('the DSPM stator is two half-stacks (the yoke split at the magnet slots), the SRM one ring',
      d['numbers']['stacks'] == 2 and n['stacks'] == 1)
check('the turns and coil resistance are the card\'s rating (177 turns, the same stator for both)',
      n['turns_per_coil'] == d['numbers']['turns_per_coil'] == 177)
check('wire length = 6 coils x (turns x mean turn + leads), stated on the BOM', 100 < n['wire_length_m'] < 140 and
      next(b for b in r['bom'] if b['part'] == 'magnet-wire')['length_m'] == n['wire_length_m'])
check('winding time derives from the stated crank rate only (hand = all turns / 60 per minute)',
      abs(n['winding_time_min']['hand'] - 6 * 177 / 60.0) < 0.1 and 'knob' in n['winding_time_min']['basis'])
check('converter: SRM 3 asymmetric half bridges (6 switches), DSPM 3 full bridges (12): it needs both directions',
      n['switches'] == 6 and d['numbers']['switches'] == 12)

print('== jigs and steps ==')
for b, nm in ((r, 'SRM'), (d, 'DSPM')):
    check('%s: every jig fitted is removed, every jig used, every jig has hand + machine routes and a mount' % nm,
          all(c['ok'] for c in b['step_checks']), [c for c in b['step_checks'] if not c['ok']])
ds = [s['title'] for s in d['steps']]
check('the DSPM build inserts both magnets in the guide and checks their sense before the coils go on',
      ds.index('Mark and insert the magnets') < ds.index('Check the magnet sense') < ds.index('Wind the six coils'))
check('the magnet guide names the sense the model uses (both into the A+ half)',
      any('INTO the half' in c for c in D.JIG_MAGNET['checks']))
check('the SRM build has no magnet step', not any('magnet' in t.lower() and 'magnet wire' not in t.lower()
                                                  for t in (s['title'] for s in r['steps'])))
check('the air gap is gauged by bought shim at the design gap (not a printed feature)',
      'shim' in D.JIG_GAP['what'] and r['numbers']['air_gap_mm'] == 0.5)

print('== feasibility ==')
for b in (r, d):
    f = b['feasibility']
    check('%s: one person and a microfactory both viable with the stated tools; the hand-cut sheets named as the '
          'dominant labour' % b['build'], f['person']['verdict'] == 'viable-now' and f['microfactory']['verdict'] ==
          'viable-now' and 'sheets' in f['person'].get('dominant_labour', ''))
no_nib = {k: dict(v, has=[m for m in v['has'] if m != 'sheet-nibbler']) for k, v in D.ACTORS.items()}
from motors.custom import clock_build as CB  # noqa: E402
fz = CB.feasibility(D.RSRM_STEPS, D.RSRM_PARTS, no_nib, D.MACHINES)
check('an actor without a sheet nibbler gets a route step for the laminations, never a silent pass',
      fz['person']['verdict'] == 'viable-after-steps' and any(m['machine'] == 'sheet-nibbler'
                                                              for m in fz['person']['missing_machines']))
check('gaps are stated (stacking factor knob, gap budget, PLA creep, no open magnetiser)',
      any('stacking factor' in g for g in d['gaps']) and any('magnetiser' in g for g in d['gaps'])
      and any('creep' in g for g in d['gaps']))

print('== seeded ==')
from jig_generation.jig_generation_seed import tables  # noqa: E402
t = tables()
ids = {j['id'] for j in D.DSPM_JIGS}
rows = [x for x in t['JigStrategy'] if x.get('family_ref') == 'jig-family:motor-build']
check('every motor jig is a JigStrategy row in jig-family:motor-build (not built: the generator is owed)',
      {x['strategy_id'] for x in rows} == ids and all(x['build_status'] == 'not-built' for x in rows)
      and any(f['name'] == 'jig-family:motor-build' for f in t['JigFamily']))
from motors.stepper_seed import MOTORS_SEED_PAIRS  # noqa: E402
an = {x['name'] for p in MOTORS_SEED_PAIRS if p[0] == 'AnalysisDefinition' for x in p[2]}
check('the motors-motor-build analysis is seeded', 'motors-motor-build' in an)
check('the analysis refuses an unknown build', not MB.motor_build(None, 'axial')['ok'])

n_ = len(_results)
print('\n%d/%d checks passed' % (sum(_results), n_))
sys.exit(0 if all(_results) else 1)
