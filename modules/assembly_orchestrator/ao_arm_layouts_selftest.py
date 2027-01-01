"""Selftest of ao_arm_layouts: three kinds of arm on the same work; cords, the scara's loads, the screwdriver. Pure, about a minute.
From modules/:  PYTHONPATH=.:.. python3 -m assembly_orchestrator.ao_arm_layouts_selftest"""
import math
import sys

import numpy as np

from assembly_orchestrator.custom import ao_arm_layouts as L
from shelving.custom import arm_mounts as M

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


W, D = 0.30, 0.25                                            # one small station: a choice of this test
A, X, SC = L.rail_a([W / 2, -0.12, 0.45], W, 90), L.six([W / 2, -0.12, 0.45], 180), L.scara([W / 2, -0.10, 0.25], 0.2, 0.2, 120, 150, 0.2, 0.25)
rng = np.random.default_rng(5)
for lay in (A, X, SC):
    lo, hi = np.array([j['lo'] for j in lay['joints']]), np.array([j['hi'] for j in lay['joints']])
    p, R, J = L.place(lay, rng.uniform(lo, hi, (60, len(lo))))
    found = L.solve(lay, [(a, r @ L.DOWN, r @ [1.0, 0, 0]) for a, r in zip(p, R)], 40, 60, 3)
    check('%s: a pose that is there is found, %d of 60' % (lay['name'], found.sum()), found.sum() >= 59)
q = np.zeros((1, 6))
q[0] = [0.3, 0.2, -0.4, 1.0, 0.3, 0.2]
p0, _, J = L.place(X, q)
num = np.stack([(L.place(X, q + 1e-6 * np.eye(6)[k])[0][0] - p0[0]) / 1e-6 for k in range(6)], 1)
check('the Jacobian is the slope of the places', np.abs(num - J[0, :3]).max() < 1e-5)
ys = np.arange(-0.45, 0.45, 0.01)
for h in (0.3, 0.5):
    got = ys[L.solve(L.rail_a([0, 0, h], 0.3, 90), [(np.array([0, y, 0]), L.DOWN, None) for y in ys], 30, 60, 1)]
    far = M.one_side('openarm-own-a', h * 1000.0)[1] / 1000.0
    check('plan A straight down, shoulder %g m up: as far as the closed formula of arm_mounts says (%.3f)' % (h, far), len(got) and far - 0.011 < got.max() <= far + 1e-9, got)
K = L.work([W, D], [0.0, 0.06], (3, 3), (30,))
r = L.compare([A, X, SC], K, 12, 40, 1)
a, x, s = r[A['name']], r[X['name']], r[SC['name']]
ONE, ANY, DN, TILT = 'part, always the same way round', 'part, any way round', 'screw, straight down', 'screw, tilted 30 degrees'
check('PLAN A ON A RAIL DRIVES STRAIGHT DOWN BUT CANNOT TURN A PART: down %.2f, one way %.2f, any way %.2f' % (a[DN], a[ONE], a[ANY]), a[DN] > 0.9 and a[ONE] > 0.9 and a[ANY] < 0.2, a)
check('THE SCARA TURNS IT ANY WAY, and drives nothing tilted: %.2f, %.2f' % (s[ANY], s[TILT]), s[DN] > 0.9 and s[ANY] > 0.9 and s[TILT] == 0.0, s)
check('SIX JOINTS TILT MORE THAN EITHER: %.2f against %.2f and %.2f' % (x[TILT], a[TILT], s[TILT]), x[TILT] > a[TILT] + 0.1 and x[TILT] > s[TILT], x)
check('a gear at the joint takes the pull out of its cord', abs(L.cord_pull(5.9, 25, 1, 1.0) - 236) < 1e-9 and abs(L.cord_pull(5.9, 25, 5, 1.0) - 47.2) < 1e-9)
z = L.scara_loads(0.8, 0.77, 0.5, 0.6, 0.8, 6.0, 0.25, 0.25, 5.0, 0.2, 2.0, 12.0, 0.15)
check('the scara: tilt on the post by hand', abs(z['tilt_nm'] - 9.80665 * (2.07 * 0.5 + 0.6 * 0.375 + 0.8 * 0.125)) < 1e-9 and z['stays_up'] and not L.scara_loads(0.8, 0.77, 0.5, 0.6, 0.8, 6.0, 0.25, 0.25, 5.0, 0.2, 12.0, 12.0, 0.1)['stays_up'], z)
d = L.driver('M3', 10.0, 75.0, 0.7, 1000.0, 0.15, 10.0, 5.0, 10.0)
check('M3 x 10: 20 turns, 1.2 s at 1000 a minute; 34 N in the loop with a 5 to 1 gear at the bit', abs(d['turns'] - 20) < 1e-9 and abs(d['down_s'] - 1.2) < 1e-9 and abs(d['pull_n'] - 34) < 1e-9 and d['down_ok'], d)
check('M5 x 20 at the same speed asks more than the motor gives: said', not L.driver('M5', 20.0, 75.0, 0.7, 1000.0, 0.15, 10.0, 5.0, 10.0)['down_ok'])
bad = 0
for f in (lambda: L.driver('M9', 1, 1, 1, 1, 1, 1, 1, 1), lambda: L.cord_pull(1, 25, 0.5, 1), lambda: L.lock_error(0, 1, 1)):
    try:
        f()
    except ValueError:
        bad += 1
check('nonsense is refused', bad == 3)
check('A TOOTHED LOCK STANDS OFF: 12 teeth behind 30 to 1, 0.65 m out: %.1f mm' % (1000 * L.lock_error(12, 30, 0.65)), abs(L.lock_error(12, 30, 0.65) - math.pi / 360 * 0.65) < 1e-12)
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
