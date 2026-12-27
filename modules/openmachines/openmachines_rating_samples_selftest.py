"""Selftest of openmachines_rating_samples (mfc-0).  python -m openmachines.openmachines_rating_samples_selftest"""
import sys

from openmachines import openmachines_rating_samples as R

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


S = {s['name']: s for s in R.SAMPLES}
check('classes are the rulings\': shelf 1, 5, 10, 25, 50, 75, 100 kg; array 150, 200, 300 kg',
      R.SHELF_CLASSES_KG == (1, 5, 10, 25, 50, 75, 100) and R.ARRAY_CLASSES_KG == (150, 200, 300)
      and R.ARRAY_GOAL_CLASSES_KG == (500, 1000, 1500) and R.SHELF_MAX_KG == 100)
check('every sample names a known page, quotes it, and has a unit', all(
    s['page'] in R.PAGES and s['quote'] and s['unit'] in ('lb', 'kg') for s in R.SAMPLES))
check('lb converts exactly (1 lb = 0.45359237 kg): 2 lb = 0.90718474 kg, 157 lb = 71.21400209 kg',
      abs(S['ose-mass:mt-filter']['mass_kg'] - 0.90718474) < 1e-12
      and abs(S['ose-mass:sh2-wall-panel-avg']['mass_kg'] - 71.21400209) < 1e-8)
check('a figure without a unit, a requirement and an ambiguous row total are rejected, each with a reason',
      len(R.REJECTED) == 3 and all(r['why'] and r['page'] in R.PAGES for r in R.REJECTED)
      and not any('139' in s['quote'] or 'under 25' in s['quote'] for s in R.SAMPLES))
B = {b['class_kg']: b for b in R.by_class()}
pick = {c: (b['sample'] or {}).get('name') for c, b in B.items()}
check('per class the heaviest stated mass at or under it', pick == {
    1: 'ose-mass:mt-filter', 5: 'ose-mass:d3d-steel-frame', 10: 'ose-mass:mt-battery',
    25: 'ose-mass:mt-valve', 50: 'ose-mass:pc2-engine-106', 75: 'ose-mass:sh2-wall-panel-avg',
    100: 'ose-mass:pc-cat-diesel', 150: 'ose-mass:pc2-frame', 200: 'ose-mass:pc7-whole', 300: 'ose-mass:pc7-whole',
    500: 'ose-mass:pc7-whole', 1000: 'ose-mass:pc7-whole', 1500: 'ose-mass:pc7-whole'},
      pick)
check('the nearest above is kept: 25 kg -> the 17.5 HP engine (27.2 kg); 100 kg -> the PC II frame (129.7 kg)',
      B[25]['above']['name'] == 'ose-mass:mt-engine' and B[100]['above']['name'] == 'ose-mass:pc2-frame')
check('class_of: smallest class holding a mass; none above 100 kg; unknown stays unknown',
      R.class_of(0.131) == 1 and R.class_of(5.0) == 5 and R.class_of(5.01) == 10 and R.class_of(129.7) == 150
      and R.class_of(300.1) == 500 and R.class_of(1500.1) is None
      and R.class_of(None) is None)
check('the hand-lift rule is OSE\'s, converted exactly: 100 lb = 45.359 kg per person, 150 lb = 68.039 kg for two',
      abs(R.HUMAN_LIFT['per_person_kg'] - 45.359237) < 1e-9 and abs(R.HUMAN_LIFT['two_people_kg'] - 68.0388555) < 1e-7)
check('level: 100 kg and below is shelf work, 150-300 kg array work only',
      R.level_of(R.class_of(99)) == 'shelf' and R.level_of(R.class_of(100)) == 'shelf'
      and R.level_of(R.class_of(100.5)) == 'array' and R.level_of(R.class_of(400)) == 'array-goal'
      and R.level_of(R.class_of(1600)) is None)
L = R.LIFETRAC_BRACKET
check('the tractor bracket: v20.12 (the last built), every input cited, floor = 2 track units + 1 Power Cube '
      '(453.6 kg), the goal classes reach past the highest cited figure (1200 kg)',
      L['version'] == 'v20.12' and all(i.get('quote') or i.get('ref') in S for i in L['inputs'])
      and abs(L['floor_kg'] - 1000 * R.LB) < 1e-9 and max(i['high_kg'] for i in L['inputs']) < R.ARRAY_GOAL_CLASSES_KG[-1]
      and 'not a computed mass' in L['reading'])
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
