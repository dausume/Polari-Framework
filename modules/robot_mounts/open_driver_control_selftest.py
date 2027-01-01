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


w = {(m, d): wrong(7.5, d, m) for m in (0.0, 15.0) for d in (1, -1)}
check('ONE DISC SERVES BOTH MOTORS, BOTH WAYS, with the change-over 7.5 degrees before aligned', not any(w.values()), w)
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
half = {n: C.unknown_screw(g, M, n, L, 2, 22.5, 0.15, 0.4, 0.5)['seconds'] for n, L in (('M3', 10.0), ('M4', 16.0), ('M5', 20.0))}
check('a stiffer joint, tight after 22.5 degrees instead of 45, costs time: ' + ', '.join('%s %.1f s' % i for i in half.items()), all(half[n] > u[n]['seconds'] for n in u))
e = O.every_s(9.0, 4)
check('four motors, limited by the inner ones: an M5 of 9 s every %.0f s' % e, 43 < e < 45)
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
