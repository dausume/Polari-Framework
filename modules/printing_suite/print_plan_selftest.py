"""print_plan_selftest — hours, energy, learned failure rates and the choice of packing.  From the framework root: PYTHONPATH=.:modules:polariApiServer"""
import json
import sys
from types import SimpleNamespace as NS

from printing_suite import print_plan_seed as Q
from printing_suite.custom import print_plan as P

bad = n = 0


def check(what, ok, said=''):
    global bad, n
    n += 1
    bad += not ok
    print('  [%s] %s%s' % ('PASS' if ok else 'FAIL', what, '' if ok else '  -> %r' % (said,)))


def world(outcomes=(), machines=(), power=()):
    t = lambda rows: {i: r for i, r in enumerate(rows)}
    return NS(objectTables={'PrintPartTime': t(Q.SEED_PRINT_PART_TIMES), 'PrinterPower': t(list(Q.SEED_PRINTER_POWER) + list(power)), 'PrintPlanKnobs': t(Q.SEED_PRINT_PLAN_KNOBS), 'PrintPartOutcome': t(outcomes), 'FabMachine': t(machines),
                            'SlicerProfile': t([dict(printer='voron-0.2-120', bed_x_mm=120, bed_y_mm=120, bed_z_mm=115), dict(printer='prusa-core-one', bed_x_mm=250, bed_y_mm=220, bed_z_mm=270)])})


V, KIT = 'voron-0.2-120', Q.SHELF_2X2
W = world()
off = [(r['name'], s, r['wait_s'] + c * r['each_s']) for r in Q.SEED_PRINT_PART_TIMES for c, s in json.loads(r['slices_json']) if abs(r['wait_s'] + c * r['each_s'] - s) > 0.08 * s]
check('wait + n x each gives every slice back within 8 %', not off, off)
check('nothing printed, nothing assumed: refused, not taken as 0', not P.print_plan(W, KIT, V, change_min=30, goal='speed')['ok'] and P.failure_rates(W, V)['rates']['nut'] is None)
check('refused: no change time; balance without a price for an hour', not P.print_plan(W, KIT, V, goal='speed', assume_fail_pct=2)['ok'] and not P.print_plan(W, KIT, V, change_min=30, assume_fail_pct=2)['ok'])
z = P.print_plan(W, KIT, V, change_min=30, goal='speed', assume_fail_pct=0)
one, same, best = (z['strategies'][s] for s in P.STRATEGIES)
check('without failures: 63 plates one by one, packing is faster, and expected = if all goes well', one['plates'] == 63 and same['hours_expected'] < one['hours_expected'] and abs(one['hours_expected'] - one['hours_if_all_goes_well']) < 1e-6 and same['lost_g_expected'] < 1e-4, (one, same))
c = P.plate_cost([dict(n=1, wait_s=0, each_s=3600, grams=100, p=0.5)], 0, 1.0, 1.0)
check('one part, half fail, noticed at the end: two runs and 100 g lost on average', abs(c['print_s'] - 7200) < 1e-6 and abs(c['lost_g'] - 100) < 1e-6, c)
c2 = P.plate_cost([dict(n=10, wait_s=0, each_s=60, grams=1, p=0.1)], 0, 0.0, 1.0)
check('failures that spoil only themselves cost only themselves: 10 things at 10 % lose 1.11 g', abs(c2['lost_g'] - 10 * 0.1 / 0.9) < 1e-9 and c2['starts'] > 1, c2)
lo, hi = (P.print_plan(W, {'nut': 24}, V, change_min=30, goal='least loss', assume_fail_pct=2)['advice']['nut']['a_plate'], P.print_plan(W, {'nut': 24}, V, change_min=30, goal='speed', assume_fail_pct=2)['advice']['nut']['a_plate'])
check('least loss prints one at a time, speed prints many', lo == 1 and hi >= 12, (lo, hi))
a = [P.print_plan(W, {'side': 5}, V, change_min=30, goal='speed', assume_fail_pct=q)['advice']['side']['a_plate'] for q in (0.1, 10)]
check('sides of nine hours: together when nothing fails, alone when a tenth fails', a[0] > 1 and a[1] == 1, a)
M = [dict(name='A', model=V), dict(name='B', model=V)]
O = [dict(machine='A', model=V, part='side', tried=30, failed=6, stopped_plate='yes'), dict(machine='B', model=V, part='side', tried=30, failed=0)]
R = [P.failure_rates(world(O, M), machine=m, part='side')['rates']['side'] for m in 'AB']
check('two machines of one model part ways after 30 prints each', R[0]['rate'] > 0.15 > 0.06 > R[1]['rate'] and R[0]['low'] < R[0]['rate'] < R[0]['high'], [r['rate'] for r in R])
new = P.failure_rates(world(O, M + [dict(name='C', model=V)]), machine='C', part='side')['rates']['side']
check('a new machine starts at its model, between the two', R[1]['rate'] < new['rate'] < R[0]['rate'] and new['own_prints'] == 0, new['rate'])
few = P.failure_rates(world([dict(machine='A', model=V, part='nut', tried=1, failed=1)], M), machine='A', part='nut', assume_fail_pct=2)['rates']['nut']
check('one failed print does not mean everything fails', 0.02 < few['rate'] < 0.35, few['rate'])
sv = P.failure_rates(world([dict(O[0], printed_at='2027-01-01')], [dict(name='A', model=V, serviced_at='2027-02-01')]), machine='A', part='side')['rates']['side']
check('prints before a service count for the model, no longer for the machine itself', sv['own_prints'] == 0 and sv['steps']['model'][0] == 30, sv)
lp = P.failure_rates(world([dict(machine='A', model=V, part='nut', tried=24, failed=1, lost_with_plate=20, stopped_plate='yes')], M), machine='A', part='nut')
check('things lost with the plate are not counted as their own failures', lp['rates']['nut']['own_prints'] == 4 and abs(lp['share_that_stops_the_plate'] - 2 / 3) < 1e-9, lp)
mine = P.print_plan(world(O, M, [dict(model=V, machine='A', print_power=50.0, warm_wh=5.0, unit='W', is_prior=False)]), {'side': 1}, machine='A', change_min=0, goal='speed', price_per_kwh=0.2)
check('a meter reading of the machine itself wins; energy costs what is stated', mine['power']['unit'] == 'W' and abs(mine['strategies'][P.STRATEGIES[0]]['energy_cost'] - 0.2 * mine['strategies'][P.STRATEGIES[0]]['energy_k_unit_h']) < 1e-12)
mx = P.print_plan(W, {'side': 1, 'nut': 2}, V, change_min=30, goal='speed', assume_fail_pct=1, plates_json=[{'side': 1, 'nut': 2}])['strategies']
check('a mixed plate from the plate planner is judged beside the others; wrong counts are refused', mx['the plates given']['plates'] == 1 and not P.print_plan(W, {'side': 1}, V, change_min=30, goal='speed', assume_fail_pct=1, plates_json=[{'nut': 1}])['ok'])
check('what does not fit or was never sliced is refused', not P.print_plan(W, {'cup': 1}, V, change_min=1, goal='speed', assume_fail_pct=1)['ok'] and not P.print_plan(W, {'side': 1}, V, change_min=1, goal='speed', assume_fail_pct=1, bed_mm_json=[100, 100, 100])['ok'])
v24 = P.print_plan(W, KIT, 'voron-2.4-350', change_min=30, goal='speed', assume_fail_pct=0, bed_mm_json=[350, 350, 310], price_per_kwh=0.2, price_per_kg=20)['strategies'][P.STRATEGIES[1]]
check('the large Voron: one shelf costs its grams and its kilowatt-hours', abs(v24['filament_cost'] - v24['filament_g'] * 0.02) < 1e-9 and 2300 < v24['filament_g'] < 2400 and v24['plates'] == 9 and abs(v24['energy_cost'] - 0.2 * v24['energy_k_unit_h']) < 1e-9, v24)
print('\n%d/%d checks passed' % (n - bad, n))
sys.exit(bool(bad))
