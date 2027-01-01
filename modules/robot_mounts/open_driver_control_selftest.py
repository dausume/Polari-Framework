"""Selftest of open_driver_control: disc, change-over, screw of unknown length. Pure, seconds. From modules/:  PYTHONPATH=.:.. python3 -m robot_mounts.open_driver_control_selftest"""
import sys

from robot_mounts.custom import open_driver as O
from robot_mounts.custom import open_driver_control as C

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


ALL = [i * 0.25 + 0.1 for i in range(1440)]
check('six readings in a period, never all on, never all off', len(C.PIECE) == 6 and not {(0, 0, 0), (1, 1, 1)} & set(C.PIECE) and all(C.piece(C.read(a, 0.0)) == int(a % 90 // 15) for a in ALL))
check('a dead sensor shows within one period, on or off', all(any(C.piece(tuple(v if i == dead else b for i, b in enumerate(C.read(a, 0.0)))) is None for a in ALL if a < 90) for dead in range(3) for v in (0, 1)))


def wrong(change, way, offset):
    t = C.table(change, way, offset)
    return sum(t[C.piece(C.read(a, -change))] != C.phase_true(a, change, way, offset) for a in ALL) / len(ALL)


off = C.shared(C.CHANGE)
check('one row, set for driving in, misses the changes the other way by %.0f degrees' % off, off == 4.0 and all(wrong(C.CHANGE, 1, m) == 0 and wrong(C.CHANGE, -1, m) > 0.1 for m in (0.0, 15.0)))
back = all(C.table_back(C.CHANGE, m)[C.piece(C.read(a, -C.CHANGE + C.second_row(C.CHANGE)))] == C.phase_true(a, C.CHANGE, -1, m) for a in ALL for m in (0.0, 15.0))
check('A SECOND ROW, %.0f degrees on, makes taking out exact too, for both motors' % C.second_row(C.CHANGE), back)
w = {(m, d): wrong(7.5, d, m) for m in (0.0, 15.0) for d in (1, -1)}
check('one row would do for both ways only with the change-over at 7.5 degrees', not any(w.values()), w)
check('forward it is exact at any change-over angle', all(wrong(c, 1, m) == 0 for c in (5.0, 9.0, 12.0) for m in (0.0, 15.0)))
check('backward not: at 9 degrees the changes miss the edges by %.0f, one place in %.0f has the wrong phase' % (C.shared(9.0), 1 / wrong(9.0, -1, 0.0)), C.shared(9.0) == 3.0 and wrong(9.0, -1, 0.0) > 0 and C.shared(7.5) == C.shared(15.0) == 0)


def ahead(a, way):
    """degrees from here to the aligned place of the phase that carries current, in the way of turning; phase p is aligned at 30 p and every 90 from there"""
    return (way * (30.0 * C.phase_true(a, 7.5, way, 0.0) - a)) % 90


check('THE PHASE WITH CURRENT ALWAYS PULLS THE RIGHT WAY: its aligned place lies 7.5 to 37.5 degrees ahead, forward and back', all(7.5 <= ahead(a, d) <= 37.5 for a in ALL for d in (1, -1)))
M = O.MOTORS['block 2']
g = O.gears(O.STAGES, M, 2.0)
known = {n: O.screw(g, n, L, 0.15, 0.5, O.seat_rpm(n, 2, 45.0))['seconds'] for n, L in (('M3', 10.0), ('M4', 16.0), ('M5', 20.0))}
u = {n: C.unknown_screw(g, M, n, L, 2, 45.0, 0.15, 0.4, 0.5) for n, L in (('M3', 10.0), ('M4', 16.0), ('M5', 20.0))}
check('A SCREW OF UNKNOWN LENGTH: ' + ', '.join('%s %.1f s at %.0f a minute (told its length %.1f)' % (n, x['seconds'], x['motor_rpm'], known[n]) for n, x in u.items()), all(x['ok'] and known[n] < x['seconds'] < 2.5 * known[n] for n, x in u.items()), u)
check('braking helps: never slower than the speed without a brake', all(x['motor_rpm'] > O.seat_rpm(n, 2, 45.0) for n, x in u.items()))
low = g['gears'][-1]
bit = {k: v[0] * low['ratio'] * low['efficiency'] for k, v in C.OFF_NM.items()}
check('M5 (6.0) WITH TWO MOTORS, sure at the bit by where the disc sits: exact %.1f, 1 late %.1f, 1 early %.1f, one row for both ways 2 late %.1f N m' % (bit[0], bit[1], bit[-1], bit[2]), bit[0] > 6 and bit[1] > 6 and bit[-1] < 6 and bit[2] < 6)
half = {n: C.unknown_screw(g, M, n, L, 2, 22.5, 0.15, 0.4, 0.5)['seconds'] for n, L in (('M3', 10.0), ('M4', 16.0), ('M5', 20.0))}
check('a stiffer joint, tight after 22.5 degrees instead of 45, costs time: ' + ', '.join('%s %.1f s' % i for i in half.items()), all(half[n] > u[n]['seconds'] for n in u))
e = O.every_s(9.0, 4)
check('four motors, limited by the inner ones: an M5 of 9 s every %.0f s' % e, 43 < e < 45)
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
