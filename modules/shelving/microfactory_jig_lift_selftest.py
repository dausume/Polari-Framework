"""Selftest of shelving.custom.microfactory_jig_lift (mfc-lift).  python -m shelving.microfactory_jig_lift_selftest"""
import math
import sys

from shelving.custom import microfactory_hoist as H
from shelving.custom import microfactory_jig_lift as L
from shelving.custom import microfactory_tool_press as P

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


# Parker's own worked example (§5.11.2): 2-214 rubbing on the O-ring OD (piston groove), 1500 psi, 10 % compression,
# 70 durometer: FC = 0.7 x 3.93 = 2.75, FH = 48 x 0.44 = 20.90, F = 23.65 lb. Our fc slope 0.070/% x 10 % = 0.7;
# fh(1500 psi) is read from the figure (+0.5 psi read tolerance).
fc = L.FC_SLOPE[70][0] * 10
fh = L.fh_psi(1500.0)
ap, lp = L.TABLE_5_4['214'][:2]
F = fc * lp + fh * ap
check('Parker worked example reproduced: fc 0.7 lb/in at 10 %, fh(1500 psi) within 1 psi of 48, total within 3 % of '
      '23.65 lb and not below it', abs(fc - 0.7) < 1e-12 and abs(fh - 48) < 1.0 and 23.65 <= F <= 23.65 * 1.03,
      (fc, fh, F))
check('Figure 5-10: rises with pressure; below the first read point the first point bounds; beyond the figure unknown',
      all(L.fh_psi(a) < L.fh_psi(b) for a, b in ((30, 100), (100, 1000), (1000, 2800)))
      and L.fh_psi(0.0) == L.FH_READ[0][1] + L.FH_READ_TOL_PSI and L.fh_psi(3000.0) is None)
check('Figure 5-10 interpolation by hand: halfway between 200 and 302 psi',
      abs(L.fh_psi(251.0) - ((17.32 + 20.65) / 2 + 0.5)) < 1e-12, L.fh_psi(251.0))
s = L.seal('110')
b = 1.17 / math.pi * 25.4
check('seal 2-110 (rod groove): B = Lr/pi, area pi B^2/4 via eq-om-cylinder-area, fc at the gland\'s MAX squeeze '
      '17 % (Design Chart 5-2-a, 104-116), lengths/areas from Table 5-4 in mm',
      s['ok'] and abs(s['diameter_mm'] - b) < 1e-12 and abs(s['area_mm2'] - math.pi * b * b / 4) < 1e-9
      and s['squeeze_pct'] == (10, 17) and abs(s['fc_n_per_mm'] - 0.070 * 17 * L.LBF_IN) < 1e-12
      and abs(s['rub_length_mm'] - 1.17 * 25.4) < 1e-12 and abs(s['seal_area_mm2'] - 0.13 * 25.4 ** 2) < 1e-9, s)
check('seal: a size with no reciprocating gland (2-020), an unknown size, a hardness with no line are refused; the '
      'break-out ratio exists only for 70 Shore A',
      L.seal('020')['ok'] is False and L.seal('999')['ok'] is False and L.seal('110', 60)['ok'] is False
      and L.seal('110', 80)['breakout_ratio'] is None)
r = L.ram_pressure(s, 100.0, check=True)
f = L.seal_friction(s, r['p_mpa'])
check('ram pressure: p A = load + F(p) (fixed point); OSE force equation at p gives the same total',
      abs(r['p_mpa'] * s['area_mm2'] - (100.0 + f)) < 1e-9 and abs(r['force_kn_check'] * 1000 - (100.0 + f)) < 1e-6, r)
rb = L.ram_pressure(s, 100.0, breakout=True)
check('break-out: p A = load + 3 F(p); 80 Shore A has no stated ratio -> unknown',
      abs(rb['p_mpa'] * s['area_mm2'] - (100.0 + 3 * L.seal_friction(s, rb['p_mpa']))) < 1e-9
      and L.ram_pressure(L.seal('110', 80), 100.0, True)['ok'] is None, rb)
check('ram pressure beyond Figure 5-10 is refused, not extrapolated',
      L.ram_pressure(L.seal('006'), 1e5)['ok'] is False)
m = L.seal('006')
fo = L.lift_forces(100.0, s, m)
br = fo['breakout']
check('lift forces: master push = p A_master + 3 F_master(p) at break-out', fo['ok'] and abs(
    br['master_force_n'] - (br['p_mpa'] * m['area_mm2'] + 3 * L.seal_friction(m, br['p_mpa']))) < 1e-9, fo)

# a synthetic drive unit: 3 motors (one failed), direct drive
W = [(100.0, 0.12, 0.5, 'slow'), (1000.0, 0.10, 2.0, 'a'), (2000.0, 0.08, 3.0, 'b'), (3000.0, None, None, 'refused')]
U = P.drive_unit(W, 3)
S = H.screw(8.0, 1.5, 1, mu_kinetic=0.25, mu_static=0.30, mu_basis='test')
res = L.lift(1.0, 0.5, s, s, S, U, 20.0)
m2 = s
load = 1.5 * L.G_N * 1.25
t_in = P.screw_input_torque(res['forces']['breakout']['master_force_n'], S)
ch = res.get('chosen') or {}
ratio = 1.0
check('lift (2-110 both rams): load = (mass + platform) g 1.25; master torque by T = F L / (2 pi eta); slave speed = screw feed x area '
      'ratio; least energy chosen', res['ok'] and abs(res['load_n'] - load) < 1e-9
      and abs(res['master_input_torque_nm'] - t_in) < 1e-12
      and abs(ch['slave_mm_s'] - ch['rpm'] / 60 * 1.5 * ratio) < 1e-9
      and abs(res['master_stroke_mm'] - 20.0 / ratio) < 1e-9, res)
check('lift: a feed at or under 1 ft/min (5.08 mm/s) is outside the friction data and refused',
      all(r['slave_mm_s'] > 5.08 and r['master_mm_s'] > 5.08 for r in res['rows'])
      and len(res['refused_speeds']) == 1 and '1 ft/min' in res['refused_speeds'][0]['why'], res['refused_speeds'])
check('holding: the master screw\'s self-locking is reported; leakage stays unknown',
      res['holding']['self_locking'] is True and 'unknown' in res['holding']['leak'])
g0 = L.seal_friction(s, 0.0) * 3
check('gravity return: the empty platform must beat 3 x the slave\'s seal friction at zero pressure',
      res['gravity_return']['ok'] == (0.5 * L.G_N > g0) and abs(res['gravity_return']['slave_breakout_at_zero_n'] - g0) < 1e-12)
un = L.lift(1.0, None, s, s, S, U, 20.0)
check('lift: an unknown platform mass gives ok None (never 0 kg), rows for the payload alone, return unknown',
      un['ok'] is None and un['platform']['kg'] is None and un['gravity_return']['ok'] is None and un.get('rows'))
bud = L.platform_budget_kg(1.0, s, s, S, U, 20.0)
check('platform budget: feasible just below, infeasible just above',
      bud is not None and L.lift(1.0, bud, s, s, S, U, 20.0).get('rows')
      and not L.lift(1.0, bud * 1.001 + 1e-6, s, s, S, U, 20.0).get('rows'), bud)
check('lift: unknown screw friction, unknown mass and a dead unit give no answer',
      L.lift(1.0, 0.5, s, s, H.screw(8.0, 1.5), U, 20.0)['ok'] is None and L.lift(None, 0.5, s, s, S, U, 20.0)['ok'] is None
      and L.lift(1.0, 0.5, s, s, S, P.drive_unit(W, 1), 20.0)['ok'] is False)
ser = L.lift_series(1.0, 0.5, ['006', '110', '210'], S, U, 20.0)
check('series: every slave x master pair, feasible first', len(ser) == 9 and
      [bool(x['result'].get('rows')) for x in ser] == sorted([bool(x['result'].get('rows')) for x in ser], reverse=True))

cap = L.payload_capacity_n(0.5, s, s, S, U, 20.0)
check('payload capacity: the heaviest payload raised x g x 1.25; just above it the lift fails; unknown platform -> None',
      cap['ok'] and L.lift(cap['payload_kg'], 0.5, s, s, S, U, 20.0).get('rows')
      and not L.lift(cap['payload_kg'] * 1.001 + 1e-6, 0.5, s, s, S, U, 20.0).get('rows')
      and abs(cap['capacity_n'] - cap['payload_kg'] * L.G_N * 1.25) < 1e-9
      and L.payload_capacity_n(None, s, s, S, U, 20.0)['ok'] is None, cap)
ft = L.force_tolerance_n(50.0, s, m)
fb = L.lift_forces(50.0, s, m)['breakout']
check('force tolerance: slave break-out + master break-out x A_slave / A_master, by hand; labelled a lower bound',
      abs(ft['tol_n'] - (fb['slave_seal_n'] + fb['master_seal_n'] * s['area_mm2'] / m['area_mm2'])) < 1e-9
      and ft['kind'] == 'lower bound', ft)

print('%d/%d' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
