"""offset_head_rest: fork, key between the two heads, tray"""
import sys

from robot_mounts.custom import offset_head as H
from robot_mounts.custom import offset_head_rest as R

ok = []


def check(what, good, got=''):
    ok.append(bool(good))
    print('%s %s%s' % ('PASS' if good else 'FAIL', what, '' if good else ' -> %s' % (got,)))


p = H.stop(50.0, 8.0, 0.35)
f = {z: R.fork(p['on_n'], p['off_n'], z) for z in ('M6', 'M4')}
most = {z: max(v for k, v in x.items() if k.endswith('mpa')) for z, x in f.items()}
check('pressing on and pulling off stress fork and plate under 60 MPa: %.0f and %.0f' % (most['M6'], most['M4']), max(most.values()) < 60.0, f)
check('THE WRONG HEAD DOES NOT GO IN: %.1f of steel in the way' % R.wrong(), R.wrong() >= 0.5)
check('keys too near each other are seen', R.wrong(dict(low_mm={'M6': 1.0, 'M4': 1.2})) < 0)
check('both grooves leave a lip above and below', all(v >= 1.0 and H.STOP['plate_mm'] - v - R.FORK['wide_mm'] >= 1.0 for v in R.FORK['low_mm'].values()))
t = {'M6': R.tray('M6', 40.0, 4, 4), 'M4': R.tray('M4', 16.0, 8, 4)}
print('     %s' % {z: {k: (round(v, 2) if isinstance(v, float) else v) for k, v in x.items()} for z, x in t.items()})
check('neighbours stand free of the cup, and under the case', all(x['pitch_mm'] > 2 * H.SCREWS[z]['dk'][1] / 2 + 1.0 and x['under_case_mm'] > 5 for z, x in t.items()), t)
check('the cup may come down 0.8 off and still finds the head: no finer than the pocket asks', all(x['off_mm'] > 0.8 for x in t.values()), t)
check('only leaving the head ends with an empty nose', [s for _, s in R.sequence()].count('free') == 1 and R.sequence()[-1][1] == 'free')
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
