"""open_driver_coupling and open_driver_seat: the magnetic clutch against a field on a grid; screws that seat, stiff and soft; a control that runs away"""
import math
import sys

from robot_mounts.custom import offset_head as H
from robot_mounts.custom import open_driver as O
from robot_mounts.custom import open_driver_coupling as K
from robot_mounts.custom import open_driver_seat as S

ok = []


def check(what, good, got=''):
    ok.append(bool(good))
    print('%s %s%s' % ('PASS' if good else 'FAIL', what, '' if good else ' -> %s' % (got,)))


D = K.DISC
pole = math.pi * (D['r_out'] + D['r_in']) / 2.0 / D['pairs']
pairs = [(K.shear(*a, K.BR), K.field_check(*a, K.BR)) for a in ((D['magnet_mm'], D['gap_mm'], pole, D['arc']), (3.0, 0.8, 12.57, 0.6), (5.0, 1.0, 20.0, 0.8))]
check('THE FORMULA AGREES WITH A FIELD SOLVED ON A GRID within 10 percent: ' + ', '.join('%.1f and %.1f kPa' % (a / 1e3, b / 1e3) for a, b in pairs), all(abs(a / b - 1) < 0.1 for a, b in pairs), pairs)
fine = [K.field_check(D['magnet_mm'], D['gap_mm'], pole, D['arc'], K.BR, n) for n in (40, 80)]
check('a finer grid changes that by under 3 percent', abs(fine[0] / fine[1] - 1) < 0.03, fine)
check('no magnet, no torque; twice the field, four times the torque', K.pull_nm(br=0.0) == 0.0 and abs(K.pull_nm(br=0.4) / K.pull_nm(br=0.2) - 4.0) < 1e-9)
lo, hi = K.spread(10.0, 60.0)
M = O.MOTORS['block 2']
check('from 10 to 60 degrees it lets go between %.3f and %.3f N m: always above the motor\'s own peak of %.3f' % (lo, hi, M['most_nm']), lo > M['most_nm'], (lo, hi))
check('it is %.1f long, %.0f g, and pulls %.0f N on the washer between the discs' % (K.long_mm(), 1e3 * K.kg(), K.pull_n()), K.long_mm() < 7.1 and K.kg() < 0.03 and K.pull_n() < 30, K.long_mm())

R = O.gears(O.STAGES_M8, M, 2.0)
g = {'M4': next(x for x in R['gears'] if round(x['ratio']) == 24), 'M6': next(x for x in R['gears'] if x['rings'] == ('reduces', 'reduces', 'locked')), 'M8': max(R['gears'], key=lambda x: x['ratio'])}
J, W = K.inertia(), K.washer_nm()
run = lambda z, cp, deg=45.0, fast=None, **k: S.run_screw(z, g[z], M, 2, fast or S.FAST_RPM[z], S.SLOW_RPM[z], coupling=cp, disc_kgm2=J, washer_nm=W, deg=deg, pairs=D['pairs'], **k)
sweep = {(z, deg, round(c, 3)): run(z, c, deg, turns=0.3, most_s=30.0) for z in g for deg in (20.0, 45.0, 90.0) for c in (lo, hi)}
for z in g:
    v = [x['most_nm'] for k, x in sweep.items() if k[0] == z]
    print('     %s, stiff to soft joints: %.1f to %.1f N m' % (z, min(v), max(v)))
check('THE ROTOR DISC\'S 15 DEGREE STEPS ARE ENOUGH: every screw ends tight, no length told, the coupling never slips', all(x['ended'] == 'tight' and x['slips'] == 0 for x in sweep.values()), {k: x for k, x in sweep.items() if x['ended'] != 'tight' or x['slips']})
there = -(2.8 - 0.15 * 3.0) / (0.85 * 3.0) * 20.0 / 360.0
second = run('M4', lo, 20.0, turns=there)
check('a screw all but tight, driven once more from rest, ends tight in %.1f s' % second['seconds'], second['ended'] == 'tight' and second['slips'] == 0 and second['most_nm'] < 3.0, second)
drag = W / (sum(S._table()) / 360.0)
check('a load of %.2f of the motor\'s torque is the washer alone; the law calls everything under %.2f nothing' % (drag, S.LAW['free_share']), drag < S.LAW['free_share'] < 0.15)
wrong = [run('M6', lo, 45.0, turns=0.3, law=dict(pole=v)) for v in (50.0, 80.0)]
check('an observer a quarter slower or faster does as well', all(x['ended'] == 'tight' and 9.5 < x['most_nm'] < 11.0 for x in wrong), wrong)
check('never more than 1.25 of the screw\'s torque', all(x['most_nm'] < 1.25 * S.AL.TIGHTEN_NM[k[0]] for k, x in sweep.items()), sweep)
check('M6 and M8 get at least 0.8 of theirs; M4 in its weak gear only 0.6', all(x['most_nm'] > (0.6 if k[0] == 'M4' else 0.8) * S.AL.TIGHTEN_NM[k[0]] for k, x in sweep.items()), sweep)
away = {(z, c): run(z, c, fast=5400.0, runaway=True, turns=2.0) for z in ('M4', 'M6') for c in (None, lo, hi)}
most = {z: (away[z, None]['most_nm'], max(away[z, lo]['most_nm'], away[z, hi]['most_nm'])) for z in ('M4', 'M6')}
check('THE CONTROL RUNS AWAY: M6 %.1f N m without the coupling, %.1f with; M4 %.1f and %.1f' % (most['M6'] + most['M4']), all(b < 0.8 * a for a, b in most.values()), most)
m = {z: H.strength(most[z][1], H.SCREWS[z]['s'])['margins'] for z in most}
check('teeth and bit of the flat head outlast that, M6 %.2f, M4 %.2f' % tuple(min(m[z][k] for k in ('outer_tooth', 'middle_tooth', 'pin', 'bit')) for z in ('M6', 'M4')), all(min(m[z][k] for k in ('outer_tooth', 'middle_tooth', 'pin', 'bit')) > 1.0 for z in m), m)
check('without it they would not', min(H.strength(most['M4'][0], 3.0)['margins'].values()) < 1.0 and min(H.strength(most['M6'][0], 5.0)['margins'].values()) < 1.0)
check('its middle bush is then just at what bronze is ASSUMED to bear: said', 0.9 < m['M6']['pin_bush'] < 1.1, m['M6'])
least = {t: K.command_most(t, M['most_nm']) for t in (20.0, 60.0, 80.0)}
hot = [S.run_screw(z, g[z], M, 2, S.FAST_RPM[z], S.SLOW_RPM[z], turns=3.0, coupling=K.spread(80.0, 80.0)[0], disc_kgm2=J, washer_nm=W, pairs=4, most_s=60.0, law=dict(most_share=least[80.0])) for z in ('M4', 'M6', 'M8')]
check('A WARM COUPLING: at 80 degrees the control asks %.2f of the torque and nothing slips; M4 %.1f, M6 %.1f, M8 %.1f N m' % ((least[80.0],) + tuple(x['most_nm'] for x in hot)), least[20.0] == 1.0 and least[80.0] < 1.0 and all(x['ended'] == 'tight' and x['slips'] == 0 for x in hot), (least, hot))
fast = [run('M4', c, deg, 5400.0, turns=0.3, most_s=8.0) for c in (lo, hi) for deg in (20.0, 45.0)]
check('driven too fast an M4 makes the coupling slip, and the tool stops with a fault by itself: ' + ', '.join(x['ended'] for x in fast), all(x['ended'] != 'time' for x in fast) and any('FAULT' in x['ended'] for x in fast), fast)
strip = S.run_screw('M6', g['M6'], M, 2, 3000.0, 570.0, turns=0.2, coupling=lo, disc_kgm2=J, deg=1000.0, most_s=30.0)
check('a screw that turns on without getting tight is a fault: %s' % strip['ended'], 'FAULT' in strip['ended'], strip)
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
