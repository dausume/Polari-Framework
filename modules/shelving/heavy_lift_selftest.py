"""Selftest of shelving.custom.heavy_lift.  From modules/: PYTHONPATH=.:.. python3 -m shelving.heavy_lift_selftest"""
import json
import math
import sys

from shelving.custom import arm_mounts as M
from shelving.custom import heavy_lift as H

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


def refused(fn):
    try:
        fn()
    except ValueError:
        return True
    return False


# MADE UP for this test: the pull, the rope, the lift, the blocks, and that they hold without power
FENCES = [dict(what='brake', side='motor', rope_n=4000.0), dict(what='screw', side='load', rope_n=4000.0)]
hoist = lambda **c: dict(dict(name='A', pull_n=200.0, falls_most=8, **H.FM_55_501, rope_breaks_n=5000.0, block_kg=1.0, hook_mm=[50.0, 500.0], fences=FENCES, hand_kg=0.9), **c)
lift = lambda **c: dict(dict(capacity_n=1000.0, low_mm=20.0, high_mm=150.0, holds=True, hand_kg=0.5), **c)
piece = lambda **c: dict(dict(name='bed', kg=60.0, jig='floor', bolt_mm=100.0, lug_mm=80.0, arrives_mm=0.0, over_mm=200.0, on_lift=False, jig_bears_n=2000.0, lugs_mm=[[400, 250, 80], [500, 350, 80]], clamps_mm=[[380, 300, 60]], bolts_mm=[[400, 260, 100], [500, 340, 100]]), **c)
o = lambda **c: dict(dict(arm=dict(name='plan A', holds_kg=1.1), hoists=[hoist()], lifts={'floor': lift()}, pieces=[piece()]), **c)
g, part = H.tackle(200.0, 5, 0.10)
check('A TACKLE BY HAND, as the manual reckons: four sheaves add 40 % of the load, so 500 become 700 and five falls ask 140 of the rope', abs(500 * part - 140.0) < 1e-9 and abs(g - 200.0 * 500 / 140) < 1e-9 and H.tackle(200.0, 4, 0.0)[0] == 800.0)
a = H.build(o())
w = {x['way']: x for x in a['pieces'][0]['ways']}
need = 61.0 * H.G * 1.25
n = next(i for i in range(1, 9) if H.tackle(200.0, i, 0.10)[0] >= need)
print('  60 kg with a pull of 200 N: ' + '; '.join('%s, %s, uses %.0f %%' % (x['way'], ', '.join('%d falls' % r['falls'] for r in x['hoists']) or 'no hoist', 100 * x['use']) for x in a['pieces'][0]['ways']))
check('THE FEWEST FALLS THAT DO IT: %d for %.0f N at the hook' % (n, need), a['fits'] and w['above']['hoists'][0]['falls'] == n and n > 3, w)
check('FROM ABOVE, OR HANDED TO THE LIFT IN THE JIG, both are offered; from below only what comes in on the lift', set(w) == {'above', 'handed over'} and [x['way'] for x in H.build(o(pieces=[piece(on_lift=True)]))['pieces'][0]['ways']].count('below') == 1)
for x in a['pieces'][0]['ways']:
    s = x['steps']
    bad = [i for i, q in enumerate(s) if 'bolt' in q['do'] and 'power off' not in q['only_when']]
    check('%s: the piece is let go last, only when every bolt is in, and never borne by an arm' % x['way'], s[-1]['do'].startswith('let go') and 'every bolt' in s[-1]['only_when'] and 'bolt it to the jig' in s[-2]['do'] and not bad and not any('arm' in q['bears'] for q in s))
heavy = H.build(o(pieces=[piece(kg=120.0)], lifts={}))
two = H.build(o(pieces=[piece(kg=120.0)], lifts={}, hoists=[hoist(), hoist(name='B')]))
check('TWO HOISTS TOGETHER take what one cannot: 120 kg', not heavy['fits'] and 'falls' in heavy['pieces'][0]['no']['above'][0] and two['fits'] and len(two['pieces'][0]['ways'][0]['hoists']) == 2)
thin = H.build(o(hoists=[hoist(rope_breaks_n=400.0)], lifts={}))
check('A THIN ROPE is refused by name: it must hold five times what it bears', not thin['fits'] and 'rope' in thin['pieces'][0]['no']['above'][0], thin['pieces'][0]['no'])
no = lambda fences: H.build(o(hoists=[hoist(fences=fences)], lifts={}))
two_brakes = [FENCES[0], dict(FENCES[0], what='second brake')]
check('TWO FENCES, ONE BY THE LOAD: none, the brake alone, the screw alone, two on the motor, a weak or an unknown one are all refused', a['fits'] and not any(no(x)['fits'] for x in ([], FENCES[:1], FENCES[1:], two_brakes, [FENCES[0], dict(FENCES[1], rope_n=50.0)], [FENCES[0], dict(FENCES[1], rope_n=None)]))
      and 'two fences' in no(FENCES[:1])['pieces'][0]['no']['above'][0] and no(two_brakes + FENCES[1:])['fits'], no([])['pieces'][0]['no'])
check('a lift that lets go without power, or may, bears nothing', all('below' not in [w['way'] for w in H.build(o(lifts={'floor': lift(holds=v)}, pieces=[piece(on_lift=True)]))['pieces'][0]['ways']] for v in (False, None)))
low = H.build(o(hoists=[hoist(hook_mm=[50.0, 250.0])]))
check('a hook that cannot lift it clear, a lift that is too weak or too short, a jig that does not bear it, or not known: each is said', not low['fits'] and 'clear' in low['pieces'][0]['no']['above'][0]
      and 'lift gives' in H.build(o(lifts={'floor': lift(capacity_n=100.0)}))['pieces'][0]['no']['below'][0] and 'bolted at' in H.build(o(lifts={'floor': lift(high_mm=90.0)}))['pieces'][0]['no']['below'][0]
      and 'jig bears' in H.build(o(pieces=[piece(jig_bears_n=100.0)]))['pieces'][0]['jig_why'] and 'not known' in H.build(o(pieces=[piece(jig_bears_n=None)]))['pieces'][0]['jig_why'])
space = dict(work_mm=[900.0, 600.0], levels_mm=[0.0, 60.0, 175.0], air_mm=664.0, arm='openarm-own-a', shoulders_mm=[414.0], allow={'top': ['turning plate']}, mounts_most=1, on_rail_most=1, jigs=[], side_mm=24.0,
             plate=dict(arms_apart_mm=300.0, lift_kg=a['plate_lift_kg']), off_mm=60.0, offset_mm=150.0, carriage_mm=150.0, gap_mm=150.0, span_mm=460.0, nearest_mm=330.0, hold_mm=552.0, across_mm=617.0, shift_mm=0.6,
             load_factor=2.0, bench_mm=900.0, door_mm=[600.0, 400.0])
ways = {x['way']: x for x in a['pieces'][0]['ways']}
check('AN ARM THAT HOLDS 1.1 kg PLACES 60: %.0f times its own load; it must get at one lug, the clamp and both bolts' % a['pieces'][0]['amplifies'], abs(a['pieces'][0]['amplifies'] - 60.0 / 1.1) < 1e-9 and ways['handed over']['hands_mm'] == [[400, 250, 80], [380, 300, 60], [400, 260, 100], [500, 340, 100]]
      and len(ways['above']['hands_mm']) == 3 and sum('arm' in q['do'] for q in ways['handed over']['steps']) >= 4)
big = H.build(o(hoists=[hoist(hand_kg=3.0)], lifts={'floor': lift(hand_kg=3.0)}, pieces=[piece(on_lift=True)]))
check('a hook or a clamp too heavy for the arm is refused by name; so is a piece without a lug, or two hoists on one lug', not big['fits'] and 'hook' in big['pieces'][0]['no']['above'][0] and 'clamp' in big['pieces'][0]['no']['below'][0]
      and 'lug' in H.build(o(pieces=[piece(lugs_mm=[])], lifts={}))['pieces'][0]['no']['above'][-1] and not H.build(o(pieces=[piece(kg=120.0, lugs_mm=[[1, 1, 1]])], lifts={}, hoists=[hoist(), hoist(name='B')]))['fits'])
hands = dict(space, jigs=[dict(name='floor', on='bottom', box_mm=[[350, 550], [200, 400], [0, 60]], works_mm=ways['handed over']['hands_mm'])])
check('THE ARM GETS TO THE HOOKS: the same places as working points of the jig, reached from the turning plate, and not from a rail at one end', M.build(hands)['fits'] and not M.build(dict(hands, allow={'x-': ['standing']}))['fits'])
light, m = M.build(dict(space, plate=dict(arms_apart_mm=300.0, lift_kg=0.0))), M.build(space)
check('THE GANTRY IS BUILT FOR IT: %.0f kg on the plate; %.1f kg of wood instead of %.1f' % (a['plate_lift_kg'], m['front'][0]['kg'], light['front'][0]['kg']), a['plate_lift_kg'] == 61.0 and m['front'][0]['lifts_kg'] == 61.0 and m['front'][0]['kg'] > light['front'][0]['kg'])
# a Voron 0.2 as it grows, econ 2026-12-31: frame 1.2, with bed 2.1, drives 2.7, electronics 3.9, whole 6.4 kg
GROWS = [dict(name=n_, piece_kg=k_, moves=m_) for n_, k_, m_ in (('frame', 1.2, 'whole'), ('bed', 0.9, 'piece'), ('turned for the drives', 0.0, 'whole'), ('drives', 0.6, 'piece'), ('power supply', 0.5, 'piece'), ('turned with electronics', 0.7, 'whole'), ('turned at the end', 2.5, 'whole'))]
w1, w2 = H.who_lifts(GROWS, 1.1, 1), H.who_lifts(GROWS, 1.1, 2)
print('  a Voron 0.2, plan A: ' + '; '.join('%s %.1f kg %s' % (q['name'], q['kg'], q['by']) for q in w2))
check('IT IS THE HALF-MADE MACHINE THAT GROWS TOO HEAVY, not its parts', all(q['by'] == 'one arm' for q, g_ in zip(w1, GROWS) if g_['moves'] == 'piece') and all(q['by'] == 'hoist' for q, g_ in zip(w1, GROWS) if g_['moves'] == 'whole')
      and [q['by'] for q in w2 if q['name'] == 'turned for the drives'] == ['2 arms'] and w2[-1]['by'] == 'hoist' and abs(w2[-1]['built_kg'] - 6.4) < 1e-9, w2)
check('what is not stated is asked for: a sheave without its source, a wrong order', refused(lambda: H.build(o(hoists=[hoist(loss_basis='')]))) and refused(lambda: H.build({})) and refused(lambda: H.build(o(pieces=[]))))
arm = dict(name='plan A', holds_kg=1.1, hand_bears_n=2000.0)
check('ONE ROPE STRAIGHT TO THE HAND leaves the arm nothing to bear, two falls 10 % of the load, five 40: up and down by hand', H.felt(1, 0.1) == 0.0 and all(abs((n_ / (1 - .1 * (n_ - 1)) - n_ / (1 + .1 * (n_ - 1))) / (n_ / (1 - .1 * (n_ - 1)) + n_ / (1 + .1 * (n_ - 1))) - H.felt(n_, 0.1)) < 1e-12 for n_ in (2, 5)))
rows = {kg: next((w for w in H.build(o(arm=arm, hoists=[hoist(even_pull=True)], pieces=[piece(kg=kg)]))['pieces'][0]['ways'] if w['way'] == 'on the arm'), None) for kg in (10.0, 20.0, 30.0, 40.0, 60.0)}
print('  a line on the arm itself: ' + '; '.join('%.0f kg %s' % (k, '%d falls, the arm bears %.1f kg' % (v['hoists'][0]['falls'], v['hoists'][0]['arm_bears_kg']) if v else 'no') for k, v in rows.items()))
opt = H.build(o(arm=arm, hoists=[hoist(even_pull=True)], pieces=[piece(kg=10.0)]))['pieces'][0]
check('A LINE ON THE ARM IS AN OPTION for lighter pieces; fastening to the piece stays first; 60 kg only that way', rows[10.0] and not rows[60.0] and opt['ways'][0]['way'] != 'on the arm' and opt['ways'][-1]['way'] == 'on the arm' and opt['ways'][-1]['steps'][-1]['do'].startswith('let go'))
check('it is refused with its reason when the hand is not known to bear it, or the hoist not known to keep a set pull', 'hand bears' in a['pieces'][0]['no']['on the arm'][0] and 'set pull' in H.build(o(arm=arm))['pieces'][0]['no']['on the arm'][0], a['pieces'][0]['no'])
strong = [dict(x, rope_n=1e6) for x in FENCES]
ours = {n_: max(kg for kg in range(1, 1001) if H._hoist(hoist(pull_n=v, rope_breaks_n=1e9, falls_most=4, fences=strong), float(kg))[0]) for n_, v in (('A, joint 1', 1000.0), ('B7, joint 1', 1670.0))}
print('  our own drive units with ONE MOTOR FAILED, drum of 20 mm, four falls at most (simulated motors; econ): ' + ', '.join('%s: %d kg' % v for v in ours.items()) + ' - once they have their fences')
bare = H.build(o(hoists=[hoist(pull_n=1000.0, fences=[])], lifts={}))
check('OUR DRIVE UNITS HAVE NO FENCE: strong enough, and still refused, for a power cut would drop the piece', not bare['fits'] and 'power off' in bare['pieces'][0]['no']['above'][0])
from shelving.custom import microfactory_hoist as MH  # noqa: E402
lead = {n_: MH.screw(8.0, p, st, mu_static=0.10) for n_, p, st in (('Tr8x2', 2.0, 1), ('Tr8x4', 2.0, 2), ('Tr8x8', 2.0, 4))}
least = {n_: math.tan(math.radians(v['lead_angle_deg'])) * math.cos(MH.FLANK_HALF_ANGLE_RAD) for n_, v in lead.items()}
check('A SCREW LOCKS ONLY WHILE ITS FRICTION STAYS UP: above %s' % ', '.join('%.2f for %s' % (v, n_) for n_, v in least.items()), lead['Tr8x2']['self_locking'] and not lead['Tr8x4']['self_locking'] and not lead['Tr8x8']['self_locking'] and abs(MH.screw(8.0, 2.0, 1, mu_static=least['Tr8x2'])['backdrive_margin']) < 1e-9)
j = H.lift_build(order_json=json.dumps(o()))
check('by name, as JSON', j['ok'] and j['fits'] and json.dumps(j) and not H.lift_build(order_json='{}')['ok'] and not H.lift_build(order_json='[1]')['ok'])
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
