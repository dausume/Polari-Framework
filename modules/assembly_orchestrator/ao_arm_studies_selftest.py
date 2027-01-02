"""Selftest of ao_bench_study and ao_arm_studies: benches for an assembly, by product and sub-assembly. Pure, some seconds. From modules/:  PYTHONPATH=.:.. python3 -m assembly_orchestrator.ao_arm_studies_selftest"""
import sys

from assembly_orchestrator.custom import ao_arm_studies as A
from assembly_orchestrator.custom import ao_bench_study as B
from robot_grippers.custom.example_parts import ARM, SHELF

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


rows, by = B.rows_from_seed(), {p['name']: dict(p, count=1) for p in ARM + SHELF}
pick = lambda *n: [by[x] for x in n]
MOTOR = dict(name='motor unit', size_mm=(230.0, 117.0, 117.0), g=4250.0, shape='box', steel=False, flat_mm=None, free_below_mm=0.0, count=1)          # as our drive for joint 1
ODD = dict(name='odd clip', size_mm=(30.0, 15.0, 9.0), g=3.0, shape='box', steel=False, flat_mm=None, free_below_mm=0.0, grips=[(15.0, 1.0)], count=1)
# made up of real parts: three sub-assemblies of a small machine, turned over once
STEPS = [dict(name='wrist', parts=pick('wrist_block', 'wrist_crank', 'pin 5x36', 'M3x16'), screws=6, kg=0.16), dict(name='plates', parts=pick('forearm_plate', 'upper_arm_left', 'M4x12') + [ODD], screws=10, kg=0.43), dict(name='base', parts=pick('base_plate', 'M5x25') + [MOTOR], screws=4, kg=4.6)]
TURNS = [dict(before='base', kg=0.6)]
BENCH = dict(arms=2, carries_kg=0.5, suction=1, racks=False, shaped=True, driver='gantry', hoist_kg=10.0, cradle=True)
todo = B.jobs(STEPS, TURNS)
check('every step is gripped and screwed, all but the first set in, the turn before its step, lifted out at the end', [(j['step'], j['job']) for j in todo] == [('wrist', 'grip'), ('wrist', 'screw'), ('plates', 'grip'), ('plates', 'screw'), ('plates', 'set in'), ('base', 'turn'), ('base', 'grip'), ('base', 'screw'), ('base', 'set in'), ('finished', 'lift out')] and abs(todo[-1]['kg'] - 5.19) < 1e-9)
r = B.judge(BENCH, todo, rows, 3.0)
check('a full bench lacks nothing; the heavy motor hangs on the hoist, the odd clip gets fingers of its own', not r['lacks'] and r['by']['heavy part'] == {'hoist, an arm hooks it on': 1} and r['to_design'] == ['odd clip'], r)
w = B.why_each(BENCH, todo, rows, 3.0)
check('EVERY DEVICE SAYS WHAT IT IS FOR: no hoist, %s' % '; '.join(x[2] for x in w['no hoist']['lacks'][:2]), all(w[k]['lacks'] for k in ('no suction arm', 'no shaped fingers', 'no screwdriver', 'no hoist')) and any('too heavy' in x[2] for x in w['no hoist']['lacks']), w)
check('two arms of 0.5 kg turn 0.6 kg without a cradle, one does not', not w['no cradle']['lacks'] and any(x[1] == 'turn' for x in B.judge(dict(BENCH, arms=1, cradle=False), todo, rows, 3.0)['lacks']))
check('one arm fewer costs changes of fingers, or nothing', w['one arm fewer']['more_changes'] >= 0 and not w['one arm fewer']['lacks'])
d = [B.judge(dict(BENCH, driver='arm', carries_kg=c), todo, rows, 3.0)['lacks'] for c in (0.5, 3.5)]
check('our 3 kg screwdriver goes on an arm that carries 3.5, not on one of 0.5', any('screwdriver weighs' in x[2] for x in d[0]) and not any(x[1] == 'screw' for x in d[1]), d)
big = B.judge(dict(BENCH, suction=0), [dict(step='x', job='grip', parts=pick('base_plate'))], rows, 3.0)
check('fingers made for small odd parts are no excuse for a plate', big['lacks'] and not big['to_design'], big)
board = [dict(name='board', size_mm=(89.6, 57.3, 18.6), g=50.0, count=1, shape='box', d_mm=None, steel=False, flat_mm=None, free_below_mm=0.0, grips=[(16.3, 1.3), (22.3, 0.9)])]
e = [B.judge(dict(BENCH, suction=0, shaped=False, racks=k), [dict(step='x', job='grip', parts=board)], rows, 3.0)['lacks'] for k in (False, True)]
check('a part whose outline gives the jaws nothing lying flat is taken standing in a rack', e[0] and not e[1], e)
s = A.one(STEPS, TURNS, rows, 3.0, (0.5,), 10.0)
for q in s['subs']:
    print('     %-8s %s; never changing fingers: %s' % (q['name'], A.words(q['fewest']), A.words(q['no_change'])))
print('     joining: %s; whole: %s' % (A.words(s['joining']['fewest']), A.words(s['whole']['fewest'])))
check('BY SUB-ASSEMBLY: each has its smallest bench, and the whole needs at least as much as any', all(q['fewest'] for q in s['subs']) and s['whole']['fewest']['devices'] >= max(q['fewest']['devices'] for q in s['subs']), s)
check('the wrist needs no hoist, the base does', not s['subs'][0]['fewest']['bench']['hoist_kg'] and s['subs'][2]['fewest']['bench']['hoist_kg'] > 0)
t = A.shared({'a': s, 'b': s})
check('benches shared by several products are counted', len(t[0][1]) >= 2 and sum(len(v) for _, v in t) == 6, t)
from shelving.custom import printed_unit as P  # noqa: E402

shelf, no_turns = A.shelf_steps(P.unit(**P.FRAMED), P.FRAMED_SCREW)
q = A.one(shelf, no_turns, rows, 3.0, (0.5,), 25.0)
n = {p['name']: p['count'] for s_ in shelf for p in s_['parts']}
print('     shelf: %s; %.1f and %.1f kg; case: %s; drawers: %s; whole: %s' % (n, shelf[0]['kg'], shelf[1]['kg'], A.words(q['subs'][0]['fewest']), A.words(q['subs'][1]['fewest']), A.words(q['whole']['fewest'])))
check("THE PRINTED SHELF FROM ITS OWN GENERATOR, screws and all: %d screws, %d nuts, %d drawers, and a bench for it" % (n['screw'], n['nut'], n['drawer']), n['drawer'] == 6 and n['screw'] == shelf[0]['screws'] > 20 and q['whole']['fewest'], q)
check('what is to be studied is listed, and every product without a parts list says what is missing', {'voron-0.2', 'voron-2.4', 'bill-bootstrap-mill', 'milo-v2.0', 'openarm-plan-a'} <= {p['name'] for p in A.PRODUCTS} and all(bool(p['kit']) != bool(p['missing']) for p in A.PRODUCTS))
rod = [dict(name='long smooth bar', size_mm=(850.0, 16.0, 16.0), g=1170.0, count=1, shape='round', d_mm=16.0, steel=False, flat_mm=None, free_below_mm=0.0, lies='flat'), dict(name='block of concrete', size_mm=(600.0, 600.0, 100.0), g=66800.0, count=1, shape='box', d_mm=None, steel=False, flat_mm=None, free_below_mm=0.0, lies='flat')]
heavy = [dict(name='base', parts=rod, screws=0, kg=68.0)]
weak, strong = (A.one(heavy, [], rows, 3.0, (c,), 100.0, 100.0) for c in (0.5, 3.0))
check('A STRONGER ARM IS NEVER WORSE OFF: a bar no finger holds goes on the hoist with either; a casting of 67 kg needs a hoist that lifts it', weak['whole']['fewest'] and strong['whole']['fewest'] and not A.one(heavy, [], rows, 3.0, (0.5,), 25.0)['whole']['fewest'], (weak, strong))
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
