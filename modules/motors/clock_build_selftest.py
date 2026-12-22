"""
@module motors.clock_build_selftest

Selftest of the hand-build clock assemblies (arc cjg): the printable trains, the layout, the hands, the Lavet pick
on the cell and drive, the solenoid ratchet and tick load, the jigs paired around their steps, feasibility per actor,
the routing rows and the seeds. The solenoid corners (slow) are skipped: the pick is checked once the geometry run
picks one. Run from polari-framework/: PYTHONPATH=.:modules python3 -m motors.clock_build_selftest
"""
import math
import sys
import types

from motors import clock_build_data as D
from motors.custom import clock_build as B
from motors.custom import clock_build_solenoid as S

_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print('%s: %s %s' % ('\033[92mPASS\033[0m' if cond else '\033[91mFAIL\033[0m', label, extra if not cond else ''))


print('== trains keep time ==')
tr = B.trains()
tk = B.timekeeping(tr)
check('seconds 1 rpm, minute 1/60 rpm, motion work 12:1 (solve_train on the rows)', all(c['ok'] for c in tk), tk)
check('module 1.0 everywhere (printable), the only shifted pair sums to zero shift (centre distance kept)',
      all(g['module_mm'] == 1.0 for g in D.SEED_GEARS) and abs(sum(D.SHIFTS.values())) < 1e-12)
check('both motion-work pairs share one centre distance (hour pipe concentric with the minute arbor)',
      B.centre_distance('h1-cannon-pinion', 'h1-motion-wheel') ==
      B.centre_distance('h1-motion-pinion', 'h1-hour-wheel') == 20.0)

print('== layout ==')
lay = B.layout()
check('every wheel clears every foreign arbor and same-plane wheel', lay['ok'] and lay['worst_clearance_mm'] >= 0,
      lay.get('refusal'))
check('the meshing arbors sit at their centre distances',
      all(abs(math.dist(lay['arbor_xy_mm'][a], lay['arbor_xy_mm'][b]) - B.centre_distance(ga, gb)) < 0.01
          for a, b, ga, gb in B.CHAIN))
check('the motion stud has a position clear of the movement arbors', lay['motion_stud_xy_mm'] is not None)

print('== the Lavet build ==')
r = B.lavet_build()
m = r['motor']
check('the pick passes every campaign gate and steps at all 8 corners', m['gates_ok'] and m['all_step'],
      [g for g in m['gates'] if not g['ok']])
check('the hands are drivable: worst-corner motor torque > the hands\' imbalance at the rotor',
      r['drivability']['ok'] and r['drivability']['margin'] > 1.0, r['drivability']['total_at_rotor_nm'])
check('the seconds hand is counterweighted, so only the minute and hour hands load the rotor',
      r['drivability']['hands'][0]['at_rotor_nm'] == 0.0)
p15, p7 = r['power']['15.625 ms'], r['power']['7.8125 ms']
check('battery life on one cell is stated at both crystal pulses, an upper bound, the shorter pulse longer-lived',
      p15['gates_ok'] and p7['gates_ok'] and p7['worst_years'] > p15['worst_years'] > 0.5
      and 'UPPER' in p15['bound'])
check('the wire length and the winding time derive from the turns', m['wire_length_m'] > 0
      and r['winding_time_min']['hand_min'] == round(m['turns'] / 60.0, 1))
lives = {p['part']: p for p in r['part_life']}
check('the fired-ferrite stator passes fatigue; printed PLA parts are a named gap, not a pass',
      lives['stator']['passes'] is True and lives['back-plate']['passes'] is None and lives['back-plate']['gap'])
check('every jig is fitted before and removed after the step it aligns, has two routes and a mount, and is used',
      all(c['ok'] for c in r['step_checks']), [c for c in r['step_checks'] if not c['ok']])
check('no step needs more than two hands', max(s['hands'] for s in D.LAVET_STEPS) <= 2)
f = r['feasibility']
check('one person: viable after the stator firing (kiln) is closed by a shared kiln or a bought stator; the '
      'microfactory: viable now', f['person']['verdict'] == 'viable-after-steps'
      and [x['machine'] for x in f['person']['missing_machines']] == ['kiln-cone-10']
      and f['microfactory']['verdict'] == 'viable-now')
check('the verdict holds', r['ok'], r['verdict'])

print('== the solenoid build ==')
s = S.solenoid_build(corners=False)
check('one tooth per pulse: pitch inside the 6 mm pawl tick, overtravel under half a pitch', s['ratchet']['ok'])
check('the derived hand load at the plunger is at the task\'s low band (within 1 %: the task band came from the '
      'rough tick estimate x 4)', abs(s['tick_load']['force_at_plunger_n'] / s['tick_load']['task_band_n'][0] - 1)
      < 0.01)
check('until the geometry run picks a design, the solenoid verdict is unknown, not a pass',
      D.SOLENOID_PICK is not None or (s['solenoid']['picked'] is False and s['ok'] is False))
check('solenoid jigs paired; one person viable with home tools (no kiln)',
      all(c['ok'] for c in s['step_checks']) and s['feasibility']['person']['verdict'] == 'viable-now')

print('== rows ==')
from mech.custom.part_route import _put_row  # noqa: E402,F401
mgr = types.SimpleNamespace(objectTables={})
try:
    w = B.write_rows(mgr, 'cjg-lavet-h1', D.LAVET_UNITS, D.LAVET_STEPS)
    ok = len(w['routings']) == len(D.LAVET_UNITS) and len(w['operations']) == len(D.LAVET_STEPS)
except Exception as e:  # noqa: BLE001
    ok, w = False, repr(e)
check('a RoutingDefinition per unit and a RoutingOperation per step', ok, w if not ok else '')

print('== seeded ==')
from jig_generation.jig_generation_seed import tables  # noqa: E402
from gears.gear_seed import SEED_GEAR_TRAINS  # noqa: E402
from motors.stepper_seed import MOTORS_SEED_PAIRS  # noqa: E402
js = [x for x in tables()['JigStrategy'] if x['family_ref'] == 'jig-family:clock-build']
ids = {j['id'] for j in D.LAVET_JIGS + D.SOL_JIGS}
check('every clock jig is a JigStrategy row with a hand and a machine route',
      {x['strategy_id'] for x in js} == ids and all(x['hand_route'] and x['machine_route'] for x in js))
check('the trains are gear seed rows', {D.LT, D.MW} <= {t['name'] for t in SEED_GEAR_TRAINS})
an = [x for p in MOTORS_SEED_PAIRS if p[0] == 'AnalysisDefinition' for x in p[2]]
check('the motors-clock-build analysis is seeded', any(a['name'] == 'motors-clock-build' for a in an))

n = len(_results)
print('\n%d/%d checks passed' % (sum(_results), n))
sys.exit(0 if all(_results) else 1)
