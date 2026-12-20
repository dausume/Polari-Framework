"""
@module mech.mech_hand_push_selftest

G14 (JIG_STRATEGIES_R1; Dustin 2026-12-20 "Anyone can assemble is the ideal assumption"): the hand-assembly push
limits, cited from MIL-STD-1472H Figure 23 (p. 104) with the two-thirds female correction of 5.1.4.3.3, and the
choice of limit by the path's direction against gravity. Every expected number is the printed table value with the
arithmetic in the label.

  PYTHONPATH=.:modules python3 modules/mech/mech_hand_push_selftest.py
"""
import math
import sys
from types import SimpleNamespace as NS

_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print('%s: %s' % ('PASS' if cond else 'FAIL', label) + ('  [%s]' % extra if extra and not cond else ''))


from mech import mech_assembly_steps_seed as seed  # noqa: E402
from mech.custom import assembly_proof as ap  # noqa: E402
from mech.custom.capability_coverage import limit_view, uncited_reasons  # noqa: E402

rows = {r['key']: r for r in seed.SEED_HAND_LIMITS}
print('== the rows ==')
check('three push rows on hand-assembly, group force-torque: push_force_n, push_down_force_n, push_up_force_n',
      all(k in rows and rows[k]['capability_ref'] == 'hand-assembly' and rows[k]['group'] == 'force-torque'
          for k in ('push_force_n', 'push_down_force_n', 'push_up_force_n')))
check('Figure 23 as printed, Push column: left 187, 133, 116, 98, 98; right 222, 187, 160, 160, 151 N',
      [v for v in seed.FIG23_ARM_N['push'].values()] == [(187, 222), (133, 187), (116, 160), (98, 160), (98, 151)])
check('Up column: left 40, 67, 76, 76, 67; right 62, 80, 107, 89, 89 N',
      [v for v in seed.FIG23_ARM_N['up'].values()] == [(40, 62), (67, 80), (76, 107), (76, 89), (67, 89)])
check('Down column: left 58, 80, 93, 93, 80; right 76, 89, 116, 116, 89 N',
      [v for v in seed.FIG23_ARM_N['down'].values()] == [(58, 76), (80, 89), (93, 116), (93, 116), (80, 89)])
check('push_force_n = weakest Push 98 N x 2/3 = 65.3333 N', math.isclose(rows['push_force_n']['value'], 65.3333))
check('push_down_force_n = weakest Down 58 N x 2/3 = 38.6667 N',
      math.isclose(rows['push_down_force_n']['value'], 38.6667))
check('push_up_force_n = weakest Up 40 N x 2/3 = 26.6667 N', math.isclose(rows['push_up_force_n']['value'], 26.6667))
check('each row is cited (basis cited, source MIL-STD-1472H with the figure, paragraph and file sha1, not a prior): '
      'uncited_reasons is empty, so the grade is valid',
      all(uncited_reasons(limit_view(NS(**rows[k]))) == [] and 'Figure 23' in rows[k]['source']
          and '5.1.4.3.3' in rows[k]['source'] and '10f27aa5' in rows[k]['source']
          for k in ('push_force_n', 'push_down_force_n', 'push_up_force_n')))
check('the two rates stay stated knobs (provisional), untouched',
      rows['hand_speed_mm_s']['basis'] == 'knob' and rows['driver_speed_rev_s']['basis'] == 'knob')
cap = seed.SEED_HAND_CAPABILITY[0]
check('the capability notes now say the push limits are cited and lifting is still a gap, and follow the code',
      'MIL-STD-1472H' in cap['notes'] and 'lifting limit is still absent' in cap['notes'] and cap['_converge'] == ('notes',))

print('\n== the direction picks the limit ==')
c45 = math.sqrt(0.5)
check('straight down (cos 1) -> push_down_force_n', ap.push_key(1.0)[0] == 'push_down_force_n')
check('45 degrees from down exactly (cos 0.7071) -> down; just past it -> the horizontal push',
      ap.push_key(c45)[0] == 'push_down_force_n' and ap.push_key(c45 - 1e-6)[0] == 'push_force_n')
check('horizontal (cos 0) -> push_force_n', ap.push_key(0.0)[0] == 'push_force_n')
check('straight up (cos -1) -> push_up_force_n', ap.push_key(-1.0)[0] == 'push_up_force_n')
check('direction unknown -> the weakest, push_up_force_n', ap.push_key(None)[0] == 'push_up_force_n')

print('\n== hand_limit reads the rows (a capability swap needs no new code) ==')
m = NS(objectTables={'ManufacturingLimit': {r['name']: NS(**r) for r in seed.SEED_HAND_LIMITS}})
lim = ap.hand_limit(m, 'push_down_force_n', 'N')
check('hand_limit(push_down_force_n) = 38.6667 N, credibility valid, source named',
      math.isclose(lim['value'], 38.6667) and lim['credibility'] == 'valid' and 'MIL-STD-1472H' in lim['source'])
empty = ap.hand_limit(NS(objectTables={'ManufacturingLimit': {}}), 'push_force_n', 'N')
check('with no row the limit is unknown (value None, invalid), never 0', empty['value'] is None
      and empty['credibility'] == 'invalid')

n_, ok = len(_results), sum(_results)
print('\n%d/%d checks passed' % (ok, n_))
if ok != n_:
    sys.exit(1)
