"""Selftest of shelving.custom.microfactory_rating.  python -m shelving.microfactory_rating_selftest"""
import sys

from shelving.custom import microfactory_rating as M
from openmachines import openmachines_rating_samples as RS

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


B = M.benchmarks()
check('one benchmark per class, lowest first, at the class\'s full mass; geometry and insertion unknown (None)',
      [b['class_kg'] for b in B] == list(RS.CLASSES_KG) and all(b['mass_kg'] == b['class_kg'] for b in B)
      and all(b['geometry'] is None and b['insertion_force_n'] is None for b in B))
check('each benchmark names its level and the OSE part it stands for',
      B[0]['level'] == 'shelf' and B[0]['stands_for'] == 'ose-mass:mt-filter' and B[7]['level'] == 'array'
      and B[-1]['level'] == 'array-goal')
check('solve order: lowest first; nothing above an unsolved class',
      M.next_to_solve(set()) == 1 and M.next_to_solve({1, 5}) == 10 and M.may_solve(10, {1, 5})
      and not M.may_solve(25, {1, 10}) and M.next_to_solve(set(RS.CLASSES_KG)) is None)
R = M.hoist_requirements(1.0, 'rope')
check('1 kg by rope: EU static 1.25 x 9.80665 = 12.258 N, dynamic 10.787 N, rope 49.03 N; OSHA rope 49.03 N, '
      'brake 1.25 x full-load torque',
      abs(R['eu']['static_n']['value'] - 12.2583125) < 1e-9 and abs(R['eu']['dynamic_n']['value'] - 10.787315) < 1e-9
      and abs(R['eu']['member_breaking_n']['value'] - 49.03325) < 1e-9
      and abs(R['osha']['member_breaking_n']['value'] - 49.03325) < 1e-9
      and R['osha']['holding_brake_x_full_load']['value'] == 1.25, R)
Rb = M.hoist_requirements(1.0, 'belt', n_brakes=2)
check('a belt has no coefficient in these texts: a named gap, never a number; two brakes are 1.0 each',
      Rb['eu']['member_breaking_n']['value'] is None and 'belt' in Rb['eu']['member_breaking_n']['why']
      and Rb['osha']['holding_brake_x_full_load']['value'] == 1.0)
m = M.motors_needed(9.80665, 4.0)
check('ganging with one fault: need 12.258 N at 4 N each -> 4 working + 1 spare; unknown per-motor force -> None',
      m['n'] == 5 and m['working'] == 4 and m['margin_with_k_failed'] > 0
      and M.motors_needed(9.80665, None)['n'] is None and 'declared' in m['k_basis'])
check('every factor quotes its text and names its source section',
      all(v[2] and '§' in v[3] or '(' in v[3] for f in M.FACTORS.values() for v in f.values()))
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
