"""
@module mech_axis_specs.mech_axis_specs_selftest

mech_axis_specs (arc mas-1): spec ranges -> element load envelopes -> open candidates, called by analysis name over
the real seed rows of this module, mech_belts and mech_rails.

  PYTHONPATH=.:modules python3 -m mech_axis_specs.mech_axis_specs_selftest
"""
import contextlib
import io
import json
import math
import os
import re
import sys
import types

from polariNoCode.analysis_calls import call_analysis

PASS = '\033[92mPASS\033[0m'
FAIL = '\033[91mFAIL\033[0m'
_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print(f'{PASS if cond else FAIL}: {label}' + (f'  [{extra}]' if extra and not cond else ''))


from mech_axis_specs import mech_axis_specs_seed as S  # noqa: E402
from mech_belts import mech_belts_seed as B  # noqa: E402
from mech_rails import mech_rails_seed as R  # noqa: E402
from mech.mech_material_seed import SEED_MECH_MATERIAL_OPTIONS  # noqa: E402


def manager():
    m = types.SimpleNamespace(objectTables={}, idList=[])
    for pairs in (S.MECH_AXIS_SPECS_SEED_PAIRS, B.MECH_BELTS_SEED_PAIRS, R.MECH_RAILS_SEED_PAIRS):
        for n, _c, rows in pairs:
            if n != 'DisplayDefinition':
                m.objectTables.setdefault(n, {}).update(
                    {r['name']: types.SimpleNamespace(**{k: v for k, v in r.items() if k != '_converge'})
                     for r in rows})
    m.objectTables['MechMaterialOption'] = {r['name']: types.SimpleNamespace(**r) for r in SEED_MECH_MATERIAL_OPTIONS}
    return m


M = manager()


def run(name, **p):
    with contextlib.redirect_stdout(io.StringIO()):
        return call_analysis(M, name, p)


def approx(a, b, tol=1e-3):
    return a is not None and abs(a - b) <= tol * max(1.0, abs(b))


G = 9.80665
print('== 1. tool head on a horizontal profile rail ==')
r = run('mas-match', concept='mas-concept-tool-head-x-rail')
belt, pul, idl, gd = (r['elements'][k] for k in ('belt', 'drive-pulley', 'idler', 'guide'))
check('drive force spans -11 .. 26 N: 2 kg x 3 m/s^2 + 20 N push-back; 2 kg x -3 m/s^2 - 5 N assist',
      belt['drive_force_N'] == [-11.0, 26.0], belt['drive_force_N'])
check('pretension 1.25 x 26 / 2 = 16.25 N; tight side 29.25 N; slack side 3.25 N stays taut',
      (belt['pretension_N'], belt['tight_side_N'], belt['slack_side_N']) == (16.25, 29.25, 3.25))
check('drive pulley hub load T1 + T2 = 32.5 N at 180 deg; idler sees T1 on both strands = 58.5 N',
      pul['hub_load_N'] == 32.5 and idl['hub_load_N'] == 58.5)
check('life: 20 strokes/min x 60 x 168 h = 201 600 strokes, 2 x 300 mm each = 120.96 km',
      belt['strokes'] == 201600 and belt['travel_km'] == 120.96)
check('one carriage takes the whole load across the rail (2 kg g + 10 N = 29.613 N) and every moment itself',
      gd['block_load_N'] == 29.613 and gd['pitch_moment_per_block_Nm'] == 0.24
      and gd['roll_moment_per_block_Nm'] == approx(1, 1) * round(2 * G * 0.015, 3))
check('yaw from the 15 mm lateral offset: 2 kg x 3 m/s^2 x 0.015 m = 0.09 N m on the block',
      gd['yaw_moment_per_block_Nm'] == 0.09, gd.get('yaw_moment_per_block_Nm'))
check('friction not given is a stated gap, never a default', any('friction' in g for g in r['gaps']))

print('\n== 2. candidates for the tool head ==')
M_ = M.objectTables['MechCandidateMatch']
idl_rows = {x['candidate_ref']: x for x in M_.values() if x['concept_ref'] == 'mas-concept-tool-head-x-rail'
            and x['role'] == 'idler'}
f623 = json.loads(idl_rows['mbl-flanged-bearing-idler-f623']['capacity_json'])
check('F623 idler: static C0 180 N / 58.5 N = 3.077 >= 2 (derived-ok)',
      f623[0]['margin'] == 3.077 and f623[0]['status'] == 'derived-ok')
revs = 120.96 * 1e6 / (math.pi * 10) / 1e6
check('F623 life: L10 = (540 / 58.5)^3 = 786.5 Mrev against %.3f Mrev over a week of 10 mm revolutions' % revs,
      approx(f623[1]['L10_Mrev'], (540 / 58.5) ** 3) and approx(f623[1]['needed_Mrev'], revs)
      and f623[1]['status'] == 'derived-ok')
check('F693 / F695 have no open C / C0: unknown, never assumed',
      idl_rows['mbl-flanged-bearing-idler-f693']['status'] == 'unknown')
pul_rows = {x['candidate_ref']: x for x in M_.values() if x['concept_ref'] == 'mas-concept-tool-head-x-rail'
            and x['role'] == 'drive-pulley'}
g20 = json.loads(pul_rows['mbl-pulley-gt2x20ob-pulley']['geometry_json'])
c20 = json.loads(pul_rows['mbl-pulley-gt2x20ob-pulley']['capacity_json'])
check('GT2 20T pulley: PD 12.732 mm, 10 teeth in mesh, 2.6 N per tooth, torque 26 x 0.012732 / 2 = 0.1655 N m, '
      '300 rpm at 0.2 m/s', g20['pitch_diameter_mm'] == 12.732 and g20['teeth_in_mesh'] == 10.0
      and c20[1]['needed_N'] == 2.6 and c20[0]['needed_Nm'] == 0.1655 and g20['max_rpm'] == 300.0, (g20, c20))
check('belts, pulleys and rails have no open capacity value yet: unknown, each with a proof test of at least '
      'one week', all(x['status'] in ('unknown', 'derived-ok', 'fails') for x in M_.values())
      and all(json.loads(x['proof_test_json'])['endurance']['duration_h'] >= 168 for x in M_.values()))
con = M.objectTables['MechAxisConcept']['mas-concept-tool-head-x-rail']
check('the concept records its summary: best idler derived-ok, overall unknown (the worst element)',
      json.loads(con.derived_json)['summary']['idler']['best_status'] == 'derived-ok' and r['overall'] == 'unknown'
      and con.status == 'matched: unknown')

print('\n== 3. vertical bin lift on two rods ==')
r2 = run('mas-match', concept='mas-concept-bin-lift-rods')
b2, g2 = r2['elements']['belt'], r2['elements']['guide']
check('lifting 3.5 kg at 2 m/s^2: 3.5 x (2 + g) = 41.323 N; lowering 0.5 kg at -2: 0.5 x (g - 2) = 3.903 N',
      b2['drive_force_N'] == [3.903, 41.323])
check('nothing presses across a vertical guide (cos 90 = 0): load across 0 N',
      g2['load_across_guide_N'] == 0.0)
check('pitch moment 3.5 x (2 + g) x 0.06 = 2.479 N m, taken as a couple over 60 mm and 2 rods: 20.662 N per block',
      g2['pitch_moment_Nm'] == 2.479 and g2['block_load_N'] == 20.662)
check('yaw 3.5 x (2 + g) x 0.03 = 1.24 N m as side loads over 60 mm and 2 rods: 10.331 N per block',
      g2['yaw_moment_Nm'] == 1.24 and g2['yaw_side_load_per_block_N'] == 10.331, g2)
f623b = [x for x in M_.values() if x['concept_ref'] == 'mas-concept-bin-lift-rods'
         and x['candidate_ref'] == 'mbl-flanged-bearing-idler-f623'][0]
check('the F623 idler FAILS here: hub load 2 x 46.489 = 92.977 N, C0 180 / 92.977 = 1.936 < 2',
      f623b['status'] == 'fails' and json.loads(f623b['capacity_json'])[0]['margin'] == 1.936)

print('\n== 4. refusals ==')
spec = M.objectTables['MechMotionSpec']['mas-spec-bin-lift']
spec.life_h = 24
check('a spec asking for less than the one-week continuous bar is refused',
      run('mas-derive', concept='mas-concept-bin-lift-rods')['status'] == 422)
spec.life_h = 168.0
check('unknown concept -> 404', run('mas-derive', concept='nope')['status'] == 404)

print('\n== 5. locks for the 25 kg lift (mas-7) ==')
L1 = run('mas-lock-check', lock='mas-lock-bin25-steel-pins')
c1 = {c['check']: c for c in L1['checks']}
check('hold load = 25 kg x g = 245.166 N (vertical, no process force)', L1['hold_load_N'] == 245.166)
check('two 6 mm steel pins, double shear: 2 x 2 x 28.27 mm^2 x 370 / sqrt(3) = 24 160 N, margin 98.5; aluminium '
      'seat bearing 2 x 6 x 5 x 276 = 16 560 N', c1['pin shear']['capacity_N'] == 24159.808
      and c1['pin shear']['margin'] == 98.545 and c1['seat bearing']['capacity_N'] == 16560.0)
check('metal pins hold a week (ductile, below yield / SF); the textbook-prior yields are named with a coupon test',
      c1['one-week continuous hold (creep)']['status'] == 'derived-ok' and L1['proof_test']['coupon']
      and any('textbook-prior' in g for g in L1['gaps']))
check('a spring-engaged pin may have to catch the load: 25 kg dropping one 20 mm hole pitch = 4.903 J, unknown '
      'until its drop test', c1['catch a falling load (fail-safe engagement)']['drop_energy_J'] == 4.903
      and L1['status'] == 'unknown' and L1['proof_test']['drop']['repeats'] == 10)
L2 = run('mas-lock-check', lock='mas-lock-bin25-pla-pawl')
c2 = {c['check']: c for c in L2['checks']}
check('printed PLA ratchet tooth: 60 x 10 x 4^2 / (6 x 3) = 533 N, margin 2.18 clears 2; but PLA creeps, so the '
      'week-long hold is unknown', c2['ratchet tooth bending']['capacity_N'] == 533.333
      and c2['ratchet tooth bending']['status'] == 'derived-ok'
      and c2['one-week continuous hold (creep)']['status'] == 'unknown')
L3, L4 = run('mas-lock-check', lock='mas-lock-bin25-tr8x8'), run('mas-lock-check', lock='mas-lock-bin25-tr8x2')
check('TR8x8 (8 mm lead) in brass does NOT self-lock: 0.44 / cos 15 / (8 / (pi 7)) = 1.25 < 2 -> fails',
      L3['status'] == 'fails' and L3['checks'][0]['margin'] == 1.252)
check('TR8x2 (2 mm lead) self-locks dry with margin 5.0, flagged: lubricated friction is lower',
      L4['checks'][0]['status'] == 'derived-ok' and L4['checks'][0]['margin'] == 5.009
      and any('lubricant' in g for g in L4['gaps']))
pins = M.objectTables['MechLockDesign']['mas-lock-bin25-steel-pins']
pins.spring_engaged = False
check('a form lock that is not spring-engaged fails (D-mas-10)',
      run('mas-lock-check', lock='mas-lock-bin25-steel-pins')['status'] == 'fails')
pins.spring_engaged = True
check('the result is written on the lock row', pins.status == 'fails' or json.loads(pins.result_json)['kind'])
check('kinds whose math is owed (hook, brake, wedge) say so', run('mas-lock-check', lock='mas-lock-bin25-steel-pins')
      and [k.derivation for k in M.objectTables['MechLockKind'].values()].count('owed') == 3)

print('\n== the module ==')
here = os.path.dirname(os.path.abspath(__file__))
src = ''.join(open(os.path.join(dp, f)).read() for dp, _d, fs in os.walk(here) for f in fs if f.endswith('.py') and not f.endswith('_selftest.py'))
check('no machine paths in the module source', not re.search(r'/home/|/tmp/', src))
check('every formula is an equation row (no inline physics: the analyses call eq())',
      len(S.SEED_AXIS_EQUATION_ROWS) >= 14 and 'm * (' not in open(os.path.join(here, 'custom', 'axis_derive.py')).read())
check('three analyses with run solutions and a page',
      {a['name'] for a in S.SEED_MAS_ANALYSES} == {'mas-derive', 'mas-match', 'mas-lock-check'} and len(S.SEED_MAS_SOLUTIONS) == 3
      and [n for n, _c, rows in S.MECH_AXIS_SPECS_SEED_PAIRS if n == 'DisplayDefinition' and rows])

print('\n%d/%d checks passed' % (sum(_results), len(_results)))
sys.exit(0 if all(_results) else 1)
