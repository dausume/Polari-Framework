"""Selftest: materialsScience.solenoid_lifetime (continuous-operation life, arc swa)."""
import math
from materialsScience import solenoid_lifetime as SL

R = []


def check(name, ok):
    R.append(bool(ok))
    print('%s %s' % ('PASS' if ok else 'FAIL', name))


def main():
    t = SL.thermal_limit(39.6, [('a', 40.0), ('b', 54.0)])
    check('under every limit: thermal is not life-limiting', t['life_h'] == math.inf)
    check('over a limit: life 0', SL.thermal_limit(41.0, [('a', 40.0)])['life_h'] == 0.0)
    c = SL.creep_life('m', 1e6, 1e-4, 0.33, 0.01, 0.2e-3, 40, 's')
    u = 1e-4 * (c['life_h'] / 3.0) ** 0.33 * 0.01
    check('creep life is where the creep displacement reaches the limit', abs(u - SL.CREEP_LIMIT_FRACTION * 0.2e-3) < 1e-12)
    e = SL.enamel_life(158.0 - 6.5, 158.0, 20000.0, 6.5, 's')
    check('enamel: one halving interval below TI doubles the 20 000 h life', abs(e['life_h'] - 40000.0) < 1e-6)
    w1 = SL.wear_life(1e-3, 0.1, 0.006, 1.0, 0.03, 0.5e-3, 0.05e-3, 's')
    w4 = SL.wear_life(1e-3, 0.1, 0.006, 0.25, 0.03, 0.5e-3, 0.05e-3, 's')
    check('wear life scales inversely with the stroke rate', abs(w4['life_h'] / w1['life_h'] - 4.0) < 1e-9)
    s = SL.stop_impact_life(1.0, 200e9, 7870, 128e6)
    check('impact stress v sqrt(E rho) below the fatigue limit: no fatigue failure',
          s['life_h'] == math.inf and abs(s['sigma_pa'] - math.sqrt(200e9 * 7870)) < 1)
    check('impact above the fatigue limit without an S-N curve is a GAP', SL.stop_impact_life(5.0, 200e9, 7870, 128e6)['status'] == 'gap')
    d = SL.device_life([t, w1, SL._res('x', None, 'gap', status='gap')])
    check('device life = the shortest computed mechanism (%s)' % d['limiting'], d['limiting'] == 'wear' and d['life_h'] == w1['life_h'])
    check('a GAP never makes a pass: verdict not proven when computed lives exceed the goal',
          SL.device_life([t, SL._res('x', None, 'gap', status='gap')])['verdict'].startswith('not proven'))
    check('a computed life under 168 h fails the goal',
          SL.device_life([SL._res('y', 10.0, 'b')])['verdict'] == 'fails the 1-week goal')
    print('%d/%d passed' % (sum(R), len(R)))


if __name__ == '__main__':
    main()
