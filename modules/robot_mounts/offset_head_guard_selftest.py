"""offset_head_guard: the lowest gear is shut while the flat head is on, one broken sensor never hides a head, speed for the last half turn"""
import itertools
import sys

from robot_mounts.custom import offset_head as H
from robot_mounts.custom import offset_head_guard as G
from robot_mounts.custom import open_driver as O

ok = []


def check(what, good, got=''):
    ok.append(bool(good))
    print('%s %s%s' % ('PASS' if good else 'FAIL', what, '' if good else ' -> %s' % (got,)))


l = G.lock()
check('THE HEAD SHUTS THE LOWEST GEAR: the third ring stops %.1f short of the case, and on the carrier it is free of the rods' % l['short_of_case_mm'], l['shut'] and l['free_of_rods_mm'] > 2.0, l)
check('held there the ring is still on the carrier, so the tool does not lose its grip', l['ring_stops_mm'] < O.RING['carrier_mm'], l)
check('without head the ring goes all the way', l['opens'] and l['ring_stops_mm'] + l['travel_mm'] > O.RING['stroke_mm'], l)
check('plate and pins have room in the ring on the nose', l['room_behind_mm'] > 0, l)
check('pins as short as 4 would not shut it: said', not G.lock(dict(pin_in=4.0))['shut'])
check('the stop has the pins the lock asks for', H.STOP['pin_in'] == G.GUARD['pin_in'])

n = G.GUARD['rods'] * G.GUARD['spring_n']
t = [H.stop(50.0, 8.0, 0.35, behind_n=v)['margin'] for v in (n, n + 10.0)]
check('the hooks hold against the springs 1.5 times, and still when a solenoid of 10 N tries the shut gear', t[0] > 1.5 and t[1] > 1.1, t)

from robot_mounts.custom import open_driver_tilt as T
nose = T.balance()['nose_mm']
check('rods of %.1f behind the nose ring reach the third ring: free of it without head, %.1f further with' % (G.rod_mm(nose, False), l['travel_mm']), abs(nose - 8.0 - G.rod_mm(nose, False) - 83.1 - G.GUARD['clear_mm']) < 1e-9 and abs(G.rod_mm(nose) - G.rod_mm(nose, False) - 3.5) < 1e-9)
check('the spindle begins no further back than the last carrier ends', nose - 40.0 >= G.LAST_CARRIER_MM, nose)
check('the rods press on the third ring\'s solid rim, not on its teeth', G.GUARD['rod_r'] - G.GUARD['rod_d'] / 2.0 >= 22.6 and G.GUARD['rod_r'] + G.GUARD['rod_d'] / 2.0 <= 24.6 <= G.GUARD['plate_r'][1])

names = {b: G.state(b) for b in itertools.product((0, 1), repeat=3)}
check('of eight readings one is free, one is head, six are faults; all off and all on are faults', list(names.values()).count('fault') == 6 and names[0, 0, 0] == names[1, 1, 1] == 'fault', names)
one = [G.state(tuple(v if i == j else b for j, b in enumerate((0, 0, 1)))) for i in range(3) for v in (0, 1)]
check('head on, any ONE sensor stuck at either value: never free', 'free' not in one, one)
two = [G.state(tuple(dict(zip(p, v)).get(j, b) for j, b in enumerate((0, 0, 1)))) for p in itertools.combinations(range(3), 2) for v in itertools.product((0, 1), repeat=2)]
check('nor any two', 'free' not in two, two)
check('taking and leaving a head must show', G.changed((1, 1, 0), (0, 0, 1), True) and G.changed((0, 0, 1), (1, 1, 0), False) and not G.changed((1, 1, 0), (1, 1, 0), True))

M = O.MOTORS['block 2']
S = O.gears(O.STAGES_M8, M, 2.0)
g6, row = G.gears(S, M, 'M6')
g4, _ = G.gears(S, M, 'M4')
check('with the head no gear left gives more than 10.1 N m at full current (%.1f); without it 39' % max(r['peak_nm'] for r in row), max(r['peak_nm'] for r in row) < 10.1 and max(r['peak_nm'] for r in G.gears(S, M, 'M8', False)[1]) > 39, row)
m = H.strength(max(r['peak_nm'] for r in row), 5.0)
check('the head bears that 1.5 times and more', m['margin'] > 1.5, m['margins'])
check('M6 gets %.1f N m for sure, 85 percent of the 10 asked; M4 %.1f of 3: LESS THAN FULL, said' % (g6['sure_nm'], g4['sure_nm']), 8.4 < g6['sure_nm'] < 8.6 and 2.1 < g4['sure_nm'] < 2.2, (g6, g4))
o = {z: G.order((0, 0, 1), True, z, S, M, 2) for z in ('M6', 'M4')}
print('     %s' % {z: {k: (round(v, 2) if isinstance(v, float) else v) for k, v in x.items()} for z, x in o.items()})
check('with what the rotors add the head still bears M6 1.3 times, the M4 bit 1.5 times', all(H.strength(x['most_nm'], H.SCREWS[z]['s'])['margin'] > n for (z, x), n in zip(o.items(), (1.3, 1.5))), o)
wild = g6['peak_nm'] + G.over_nm(5400.0, 'M6', 2)
check('AT FULL SPEED THE ROTORS WOULD BREAK IT: %.0f N m; the lock alone is not enough' % wild, H.strength(wild, 5.0)['margin'] < 1.0, wild)
check('the plan and the nose must agree', not G.order((1, 1, 0), True, 'M6', S, M, 2)['turn'] and not G.order((0, 0, 1), False, 'M8', S, M, 2)['turn'] and G.order((1, 1, 0), False, 'M8', S, M, 2)['turn'])
check('a fault turns nothing; an M8 on the head is refused', not G.order((0, 1, 0), False, 'M8', S, M, 2)['turn'] and not G.order((0, 0, 1), True, 'M8', S, M, 2)['turn'])
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
