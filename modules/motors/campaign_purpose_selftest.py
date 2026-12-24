"""srx-6: the two small purpose campaigns (pure SRM): axial pushed for torque, radial for speed. Gates only (no FEM)."""
import itertools
import json
import importlib
import sys

from experiment_optimization.motor_campaign_seed import SEED_MOTOR_CAMPAIGNS as C, SEED_MOTOR_PARAMETERS as P
from motors.custom import campaign_srm as A

n = [0, 0]


def check(msg, ok):
    n[0] += 1; n[1] += bool(ok)
    print(('PASS' if ok else 'FAIL') + ': ' + msg)


check('a swept key wins over the held default; a held key fills in',
      A.with_defaults({'teeth': 'A'}, {'design_defaults': {'teeth': 'B', 'steel': 's'}}) == {'teeth': 'A', 'steel': 's'})
check('no design_defaults leaves the design as it is', A.with_defaults({'x': 1}, {}) == {'x': 1})
for name, cond in (('exp:srm-axial-torque', [300.0, 600.0]), ('exp:srm-radial-speed', None),
                   ('exp:dspm-axial-torque', [300.0, 600.0]), ('exp:dspm-radial-speed', None)):
    c = next(x for x in C if x['name'] == name)
    fx = json.loads(c['fixed_json'])
    ad = importlib.import_module(c['adapter'].split(':')[0])
    ps = [p for p in P if p['campaign_ref'] == name and p['role'] == 'design']
    combos = list(itertools.product(*[json.loads(p['values_json']) for p in ps]))
    check('%s: 3 levers x 2 levels = 8 designs, cap 8' % name, len(ps) == 3 and len(combos) == 8 and
          c['max_candidates'] == 8)
    sp = next((p for p in P if p['campaign_ref'] == name and p['param'] == 'speed_rpm'), None)
    check('%s: its purpose speed corners %s' % (name, cond),
          (json.loads(sp['values_json']) if sp else None) == cond)
    ok = all(all(g['ok'] for g in ad.gates({p['param']: v for p, v in zip(ps, k)}, fx)[0]) for k in combos)
    check('%s: every design passes every gate (held choices filled from design_defaults)' % name, ok)
# the hybrid screen on a stub card (no FEM): the score has no floor and no cap; demagnetisation is a margin
from motors.custom import campaign_dspm as D
import motors.custom.dspm as DS
stub = dict(curve=[dict(speed_rps=0.0, torque_nm=0.08), dict(speed_rps=10.0, torque_nm=0.06),
                   dict(speed_rps=20.0, torque_nm=0.02)],
            demag=dict(margin=0.05), valid_speed_max_rps=20.0, base_speed_rps=20.0, eddy_edge_rps=90.0,
            thermal_edge_rps=None, holding_torque_nm=0.08, srm_reference=dict(mean_nm=0.06, gain=0.33),
            back_emf_v_s_rad=0.1, turns_per_coil=100, rated_current_a=1.0, mass_kg=0.5, magnet={}, gaps=[])
check('torque_at interpolates the card curve and is 0 past its end',
      abs(D.torque_at(stub, 900.0) - 0.04) < 1e-12 and D.torque_at(stub, 1500.0) == 0.0)
_orig, _lim = DS.dspm_card, D.limited
DS.dspm_card = lambda *a, **k: stub
D.limited = lambda c, *a, **k: dict(c, limits_applied=[])      # the limits have their own check below
try:
    der = dict(params={'x': 1})
    ra = D.screen({}, der, {'machine': 'radial'}, {}, {})
    ax = D.screen({}, der, {'machine': 'axial', 'supply_v': 21.0}, {'speed_rpm': 600.0}, {})
finally:
    DS.dspm_card, D.limited = _orig, _lim
# srx-6b: the hybrid curve under the driver cap + hot spot, on a stub thermal model hot = amb + 10 (i^2 R + p_fe)
A_ = D.A
_s = (A_._card, A_.fmap_geo, A_.hot_spot)
A_._card = lambda *a, **k: dict(t_winding_max_c=100.0)
A_.fmap_geo = lambda P: {}
A_.hot_spot = lambda sc, g, P, amb, pcu, pfe, *a: dict(hot_spot_c=amb + 10.0 * (pcu + pfe))
try:
    cl = dict(phase_resistance_ohm_hot=1.0, curve=[
        dict(speed_rps=0.0, torque_nm=0.2, current_a=4.0, eddy_w=0.0),      # cap 3 A -> 9 W -> 130 C: hot spot binds
        dict(speed_rps=10.0, torque_nm=0.1, current_a=2.0, eddy_w=1.0),     # 5 W -> 90 C: card rating stands
        dict(speed_rps=20.0, torque_nm=0.1, current_a=1.0, eddy_w=7.0)])    # steel alone: 40 + 70 = 110 C, none
    L = D.limited(cl, dict(params={}), {}, {'ambient_c': 40.0})
finally:
    A_._card, A_.fmap_geo, A_.hot_spot = _s
c0, c1, c2 = L['curve']
check('hybrid limits: the hot spot is solved to the limit (i = sqrt(6) A, torque in proportion to current)',
      abs(c0['current_a'] - 6 ** 0.5) < 1e-3 and abs(c0['torque_nm'] - 0.2 * 6 ** 0.5 / 4) < 1e-4)
check('hybrid limits: a point inside both limits keeps the card current',
      c1['current_a'] == 2.0 and c1['torque_nm'] == 0.1 and c1['limited_by'] == 'card rating')
check('hybrid limits: steel loss alone over the limit leaves no torque', c2['torque_nm'] == 0.0)
check('radial hybrid scores the speed it reaches (1200 rpm here), no cap; the limiting edge is named',
      ra['score'] == 1200.0 and ra['speed_edge'] == 'back-EMF base speed')
check('axial hybrid scores torque at speed (0.06 N m at 600 rpm), no floor', abs(ax['score'] - 0.06) < 1e-9)
check('demagnetisation is a margin (0.9 Hc rule: a 5 % margin is below the 10 % rule, so it fails)',
      abs(ax['margins']['demagnetisation'] + 0.05) < 1e-9)
DS2 = __import__('motors.custom.axf_srm', fromlist=['srm_card'])
srm_stub = dict(curve=stub['curve'], valid_speed_max_rps=20.0, base_speed_rps=20.0, holding_torque_nm=0.06,
                turns_per_coil=144, rated_current_a=1.0, mass_kg=0.4, rotor_inertia_g_cm2=10.0,
                checks=dict(validity_edges=[dict(regime='eddy penetration', edge_rps=90.0)]))
_o2 = DS2.srm_card
DS2.srm_card = lambda *a, **k: srm_stub
try:
    rs = D.screen({}, dict(params={'y': 2}), {'machine': 'radial', 'hybrid': False}, {}, {})
finally:
    DS2.srm_card = _o2
check('pure SRM speed campaign: scores its reach (1200 rpm), no cap; an edge above the reach does not bind',
      rs['score'] == 1200.0 and rs['speed_edge'] == 'base speed' and rs['margins'] == {})
# srx-6 commutation angles: the per-corner search picks the pair that is best AFTER the hot-spot derate, never a
# pair past the half rotor pitch; on a stub drive whose raw torque rises with dwell but whose heat derate punishes it
import types as _ty
A_ = D.A
_s2 = (A_._corner_run, A_._hot_spot_derate, A_._policy, A_.fmap_geo)
A_._policy = lambda g: (-37.0, -13.0)
A_.fmap_geo = lambda P: {}


def _cr(fmap, card, P, corner, fixed, fidelity, on=None, off=None):
    dwell = off - on
    return dict(T_mean_nm=0.001 * dwell), 3.0, on, off


def _hd(fmap, card, g, P, design, corner, fx, rpm, on, off, i_ref):
    dwell = off - on
    t = 0.001 * dwell * (1.0 if dwell <= 27.0 else 0.5)           # past 27 deg of dwell the hot spot halves it
    return dict(T_mean_nm=t), i_ref, {}, {}, dict(ok=True, derated=dwell > 27.0)


A_._corner_run, A_._hot_spot_derate = _cr, _hd
try:
    out = A_._angle_search(_ty.SimpleNamespace(nr=4), {}, {}, {}, {}, {'speed_rpm': 5400.0},
                           dict(angle_search=dict(on_advance_deg=[0.0, 2.0, 4.0, 8.0, 10.0],
                                                  off_advance_deg=[-6.0, -3.0, 0.0, 3.0], passes=2)), 'screen')
finally:
    A_._corner_run, A_._hot_spot_derate, A_._policy, A_.fmap_geo = _s2
_, _, on_, off_, pol_, _ = out
check('angle search: best pair after the hot-spot derate (dwell 27 deg: on -37, off -10, a diagonal move), not the longest dwell',
      (on_, off_) == (-37.0, -10.0) and pol_['kind'] == 'searched')
check('angle search: turn-on past the half rotor pitch (-45 deg for 4 rotor poles) is never run',
      all(x['torque_nm'] is None for x in pol_['tried'] if x['on_advance_deg'] >= 8.0))
check('angle search: the reference pair is reported beside the chosen one',
      pol_['reference'] == dict(theta_on_deg=-37.0, theta_off_deg=-13.0) and abs(pol_['reference_torque_nm'] - 0.024) < 1e-12)
c_rss = next(x for x in C if x['name'] == 'exp:srm-radial-speed')
check('the SRM speed campaign runs on the same card-level adapter as the hybrid one, hybrid off',
      c_rss['adapter'] == 'motors.custom.campaign_dspm:ADAPTER' and json.loads(c_rss['fixed_json'])['hybrid'] is False)
print('%d/%d checks passed' % (n[1], n[0]))
sys.exit(0 if n[0] == n[1] else 1)
