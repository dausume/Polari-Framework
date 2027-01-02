"""offset_head: sizes, strength at the torque of an M6, gears that mesh without cutting each other"""
import math
import sys

from robot_mounts.custom import offset_head as H

ok = []


def check(what, good, got=''):
    ok.append(bool(good))
    print('%s %s%s' % ('PASS' if good else 'FAIL', what, '' if good else ' -> %s' % (got,)))


q = H.lay_out()
check('the screwdriver stands 50 beside the screw, the head is 19 high and 25.25 wide at the screw: under the 29 of the pocket', q['beside_mm'] == 50.0 and q['high_mm'] == 19.0 and abs(q['end_r'] * 2 - 25.25) < 1e-9, q)
check('a plate of 14 with the screw in its middle passes between head end and middle gear, and beside a screwdriver 75 across', q['past_r'] > 7.0 and q['beside_mm'] - 37.5 > 7.0, q['past_r'])
s = H.strength(10.0, 5.0)
check('M6 at 10 N m: 1000 N at the teeth, under 300 MPa', abs(s['tooth_n'] - 1000.0) < 1e-9 and 250 < s['outer_tooth'] < 300, s)
check('everything bears an M6 1.4 times and more; the weakest is named', s['margin'] > 1.4, s['margins'])
print('     M6 margins %s' % {k: round(v, 1) for k, v in s['margins'].items()})
t = H.strength(25.0, 6.0)
check('AN M8 IS TOO MUCH FOR IT: 25 N m leave less than 1', t['margin'] < 1.0, t['margins'])
try:
    H.lay_out(dict(module_mm=0.8, outer=14))
    bad = False
except ValueError:
    bad = True
check('a gear too small for the bit\'s hole is refused', bad)
g = H.outlines()


def inside(p, poly):
    c, j = False, len(poly) - 1
    for i in range(len(poly)):
        (x1, y1), (x2, y2) = poly[i][:2], poly[j][:2]
        if (y1 > p[1]) != (y2 > p[1]) and p[0] < (x2 - x1) * (p[1] - y1) / (y2 - y1) + x1:
            c = not c
        j = i
    return c


cut = [sum(inside(p, b) for p in a) + sum(inside(p, a) for p in b) for a, b in ((g[0][2], g[1][2]), (g[1][2], g[2][2]))]
check('the three gears as drawn do not cut each other', cut == [0, 0], cut)
touch = min(math.dist(p[:2], r[:2]) for p in g[0][2] for r in g[1][2])
check('and do mesh: they come within 0.5 of each other', touch < 0.5, touch)
tips = [max(math.hypot(p[0] - x, p[1]) for p in line) for _, x, line in g]
check('the teeth run free of the case by the gap', abs(q['end_r'] - 1.0 - tips[0] - 0.25) < 0.05 and q['middle_r'] - 1.0 - tips[1] > 0.2, tips)
e = H.envelope(((34.0, 0.0, 76.5),))
check('the envelope begins at the screw and ends with the screwdriver beside it', abs(e[0][0] - 12.625) < 1e-9 and e[-1][3] == 50.0 and e[-1][1] == 24.0, e[-1])
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
