"""Selftest of shelving.custom.microfactory_hoist (mfc-2).  python -m shelving.microfactory_hoist_selftest"""
import math
import sys

from shelving.custom import microfactory_hoist as H

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


C = {'series': [
    {'supply_v': 24.0, 'ambient_c': 25.0, 'points': [
        {'speed_rpm': 500, 'ok': True, 'usable_torque_nm': 0.05}, {'speed_rpm': 1000, 'ok': True, 'usable_torque_nm': 0.03},
        {'speed_rpm': 3000, 'ok': False, 'error': 'eddy edge'}]},
    {'supply_v': 21.6, 'ambient_c': 40.0, 'points': [
        {'speed_rpm': 500, 'ok': True, 'usable_torque_nm': 0.04}, {'speed_rpm': 1000, 'ok': True, 'usable_torque_nm': 0.035}]}]}
W = H.worst_curve(C)
check('worst condition per speed; a refused point stays refused (never 0, never filled)',
      W == [(500.0, 0.04, '21.6 V / 40 C'), (1000.0, 0.03, '24 V / 25 C'), (3000.0, None, 'eddy edge')], W)
S = H.screw(10.0, 2.0, 1, mu_kinetic=0.25, mu_static=0.30, mu_basis='test')
dm = 10.0 - 2.0 / 2
t = 2.0 / (math.pi * dm)
mk = 0.25 / math.cos(math.radians(15))
eta = t * (1 - mk * t) / (t + mk)
check('Tr10x2 by hand: d_m 9 mm, tan(lambda) = 2/(pi 9), eta = t(1-mu\'t)/(t+mu\'); self-locking at mu_s 0.30',
      abs(S['mean_diameter_mm'] - dm) < 1e-9 and abs(S['efficiency'] - eta) < 1e-9 and S['self_locking'] is True, S)
check('unknown friction -> efficiency and locking unknown, with the reason',
      H.screw(10.0, 2.0)['efficiency'] is None and H.screw(10.0, 2.0)['self_locking'] is None)
R = H.hoist(1.0, W, S)
f500 = 2 * math.pi * 0.04 * eta / 0.002
need = 9.80665 * 1.25
work = math.ceil(need / f500)
check('1 kg: thrust per motor 2 pi T eta / L at the worst torque; motors = ceil(12.258 N / F) + 1 spare',
      abs(R['rows'][0]['thrust_per_motor_n'] - f500) < 1e-9 and R['rows'][0]['motors'] == work + 1
      and R['rows'][2]['ok'] is False, R['rows'])
best = min((r for r in R['rows'] if r['ok']), key=lambda r: (r['motors'], -r['margin_with_one_failed']))
check('the fewest-motor speed is chosen (ties: largest margin, longevity first); every standard gets its margin with one failed',
      R['fewest'] is not None and R['fewest']['rpm'] == best['rpm'] and set(R['per_standard']) == {'eu', 'osha'}
      and all(v['margin'] >= 0 for v in R['per_standard'].values()))
check('holding: self-locking reported beside the OSHA brake rule, not replacing it',
      R['holding']['self_locking'] is True and '1910.179' in R['holding']['brake_rule'])
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
