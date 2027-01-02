"""ao_bridge_stiff: the frame solver against closed formulas; the bridge under the tilted screwdriver on a mill as large as Bill"""
import sys

from assembly_orchestrator.custom import ao_bridge_stiff as B

ok = []


def check(what, good, got=''):
    ok.append(bool(good))
    print('%s %s%s' % ('PASS' if good else 'FAIL', what, '' if good else ' -> %s' % (got,)))


s = B.section(60, 3, 'steel')
for name, far in (('along x', (1000, 0, 0)), ('along y', (0, 1000, 0)), ('aslant', (600, 480, 640))):
    import numpy as np
    d = np.array(far) / 1000.0
    side = np.cross(d, (0.3, -0.5, 0.2))
    side /= np.linalg.norm(side)
    u = B.solve({'a': (0, 0, 0), 'b': far}, [('a', 'b', s)], ('a',), {'b': np.concatenate((100.0 * side, 1e5 * d))})['b']
    check('a bar %s, held at one end, bends and twists as the formulas say' % name, abs(u[:3] @ side / (100.0 * 1e9 / 3 / s['e'] / s['i']) - 1) < 1e-6 and abs(u[3:] @ d / (1e5 * 1000 / s['g'] / s['j']) - 1) < 1e-6, u)
u = B.solve({'a': (0, 0, 0), 'm': (500, 0, 0), 'b': (1000, 0, 0)}, [('a', 'm', s), ('m', 'b', s)], ('a', 'b'), {'m': (0, 0, -100.0, 0, 0, 0)})['m']
check('held at both ends, loaded in the middle: F L3 / 192 E I', abs(-u[2] / (100.0 * 1e9 / 192 / s['e'] / s['i']) - 1) < 1e-6, u)
SIZE, FRONT = (1500.0, 1250.0, 1350.0), 168.0
same = lambda *t: dict.fromkeys(('frame', 'beam', 'post'), B.section(*t))
g = {(t, L): B.gives(SIZE, same(*t), L, FRONT, 50.0, 10.0) for t in ((60, 3, 'aluminium'), (80, 4, 'aluminium'), (60, 3, 'steel')) for L in (600.0, 1200.0)}
for k, v in g.items():
    print('     %-22s post %4.0f: side %.2f, back %.2f mm, lean %.3f degrees' % (k[0], k[1], v['side_mm'], v['along_mm'], v['lean_deg']))
check('a longer post and a thinner tube give more', g[(60, 3, 'aluminium'), 1200.0]['side_mm'] > g[(80, 4, 'aluminium'), 1200.0]['side_mm'] > g[(80, 4, 'aluminium'), 600.0]['side_mm'])
TUBES = [(a, w, m) for a, w in ((40, 3), (50, 3), (60, 3), (80, 4), (100, 4)) for m in ('steel', 'aluminium')]
m6, m8 = (B.size_for(SIZE, TUBES, 1200.0, FRONT, 50.0, nm, 0.5, 0.3) for nm in (10.0, 25.0))
check('M6 LEVEL, post of 1200, half a mm to the side with a factor of 2 kept: %s, %.0f kg, %.0f of it moving' % (m6['tube'], m6['kg'], m6['moving_kg']), m6 is not None and m6['tube'][2] == 'aluminium', m6)
check('M8 level: %s, %.0f kg' % (m8['tube'], m8['kg']), m8 is not None and m8['kg'] > m6['kg'], m8)
b = B.gives(SIZE, same(80, 4, 'aluminium'), 1200.0, FRONT, 50.0, 10.0, braced=True)
check('diagonals hardly help: it is the post that gives, not the frame', b['side_mm'] > 0.9 * g[(80, 4, 'aluminium'), 1200.0]['side_mm'], b)
check('no tube of the row is enough: None', B.size_for(SIZE, [(40, 3, 'aluminium')], 1200.0, FRONT, 50.0, 25.0, 0.1, 0.1) is None)
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
