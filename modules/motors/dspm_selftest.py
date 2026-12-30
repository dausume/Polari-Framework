"""
@module motors.dspm_selftest

Selftest of the first hybrid PM-reluctance motor, the doubly-salient PM (DSPM) 6/4 (arc srx, srx-2), at a coarse
mesh (refine 2, 6 deg steps: the shape checks, not the card numbers).
Run from polari-framework/: PYTHONPATH=.:modules python3 -m motors.dspm_selftest
"""
import json
import math
import sys
import types

from motors.custom import dspm as DS
from motors.custom import axf_srm as SR
from motors.rsrm_seed import SEED_DSPM_DESIGNS, SEED_RSRM_DESIGNS

_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print('%s: %s %s' % ('\033[92mPASS\033[0m' if cond else '\033[91mFAIL\033[0m', label, extra if not cond else ''))


NS = types.SimpleNamespace
M = NS(objectTables={'MotorDesignDefinition': {r['name']: NS(**{k: v for k, v in r.items() if not k.startswith('_')})
                                               for r in SEED_DSPM_DESIGNS + SEED_RSRM_DESIGNS}})

print('== the magnet rows ==')
mag, why = DS.magnet_props(None, 'opt-sintered-hexaferrite')
check('sintered ferrite: Br, recoil mu and Hc read from the MagneticMaterialOption row', mag and mag['br'] == 0.39
      and mag['mu_r'] == 1.1 and mag['hc'] == 260e3, why)
check('a magnet row that does not exist is refused', DS.magnet_props(None, 'no-such-magnet')[0] is None)

print('== card (coarse) ==')
c = DS.dspm_card(M, 'dspm-6s4r-sintered-lam05-mild', refine=2, step_deg=6.0)
check('the card runs', 'error' not in c, c.get('error'))
ck = c['checks']
psi = ck['psi_pm_wb']
i_max, i_min = psi.index(max(psi)), psi.index(min(psi))
check('the magnet flux linking phase A is largest at alignment (theta 0) and least half a pitch away',
      i_max == 0 and abs(ck['theta_deg'][i_min] - 45.0) <= 6.0, (i_max, ck['theta_deg'][i_min]))
fall = [psi[k] - psi[k + 1] for k in range(1, 5)]
check('inside the 30 deg of pole overlap it falls about linearly (US5304882: "linearly increasing flux linkage '
      'over the entire area of pole overlap"): equal 6 deg steps within 20 %; fringing rounds the step next to '
      'alignment (excluded)', max(fall) / min(fall) < 1.2, fall)
check('the magnets add torque over the same stator without them (same current, same copper loss)',
      c['srm_reference']['gain'] > 0.1, c['srm_reference'])
check('cogging is small next to the running torque (< 10 %)', c['detent_torque_nm'] < 0.1 * c['holding_torque_nm'])
check('the torque never reverses over the pitch (self-starting from any angle, one phase at a time)',
      c['torque_min_nm'] > 0)
check('a PM machine: back-EMF constant > 0, shorted-winding braking, holds by the detent unpowered',
      c['back_emf_v_s_rad'] > 0 and c['shorted_winding_braking'] and c['holds_unpowered'])
check('the magnets stay clear of demagnetisation at rated current (least H > -0.9 Hc)', c['demag']['ok'] is True,
      c['demag'])
check('the curve ends at the lowest of the base speed, the steel eddy edge and the thermal edge (steel loss alone '
      '= the cooling allowance)', abs(c['valid_speed_max_rps'] - min(
          [c['base_speed_rps'], c['eddy_edge_rps']] + ([c['thermal_edge_rps']] if c['thermal_edge_rps'] else []))) < 1e-3)
cv = c['curve']
check('long-term limits are hard: copper + steel loss never exceed the copper-only rating along the curve (the '
      'current is derated as the steel heats)', all(p['current_a'] ** 2 * c['phase_resistance_ohm_hot'] + p['eddy_w']
                                                    + (p['hysteresis_w'] or 0) <= c['rated_current_a'] ** 2 *
                                                    c['phase_resistance_ohm_hot'] * 1.001 for p in cv)
      and cv[-1]['current_a'] < cv[0]['current_a'])
check('mild steel has no cited hysteresis: stated unknown (lower-bound loss), never zero-filled',
      c['steel_loss']['hysteresis_status'] == 'unknown' and c['steel_loss']['hysteresis_w'] is None)
check('the card states the model limits (superposed phases, copper-only losses, literature magnet values)',
      any('superposed' in g for g in c['gaps']) and any('iron loss' in g for g in c['gaps']))

print('== refusals ==')
P = json.loads(SEED_DSPM_DESIGNS[0]['params_json'])
wide = dict(SEED_DSPM_DESIGNS[0], name='dspm-wide', params_json=json.dumps(dict(P, magnet_arc_deg=35.0)))
Mw = NS(objectTables={'MotorDesignDefinition': {'dspm-wide': NS(**wide)}})
check('a magnet wider than its slot is refused', 'error' in DS.dspm_card(Mw, 'dspm-wide', refine=2, step_deg=6.0))
check('the SRM card refuses a DSPM design (its card is motors-dspm-card)',
      'error' in SR.srm_card(M, 'dspm-6s4r-sintered-lam05-mild'))

print('== axial DSPM (srx-4) ==')
from motors.custom import dspm_axial as AX, axf_srm as SR_  # noqa: E402
from motors.axial_flux_seed import SEED_AXF_DESIGNS  # noqa: E402
PA = json.loads(next(d for d in SEED_AXF_DESIGNS if d['name'] == 'axf-srm-6s4r-lam05-mild')['params_json'])
PA['magnet_arc_deg'] = 13.2
ga = SR_.geometry(PA)
lin = dict(mu_r=1000.0)
dphi = math.radians(0.5)
r0, _ = AX.solve(ga, PA, mag, 80, 1.5, math.radians(15), lin, 2, with_magnets=False)
rp, _ = AX.solve(ga, PA, mag, 80, 1.5, math.radians(15) + dphi, lin, 2, with_magnets=False)
rm_, _ = AX.solve(ga, PA, mag, 80, 1.5, math.radians(15) - dphi, lin, 2, with_magnets=False)
t_e = 1.5 / 2 * (rp['psi'] - rm_['psi']) / (2 * dphi)
check('axial band torque (lower-gap minus upper-gap Maxwell band, x mean radius) = the energy method (I/2) dpsi/dphi '
      'at linear iron, sign included, within 2 %', abs(r0['torque'] / t_e - 1) < 0.02, (r0['torque'], t_e))
pl = [AX.solve(ga, PA, mag, 80, 0.0, math.radians(a), lin, 2)[0]['psi'] for a in (0, 45)]
ps = [AX.solve(ga, PA, mag, 80, 0.0, math.radians(a), lin, 2, sense='same')[0]['psi'] for a in (0, 45)]
check('magnet sense: top disc into the A+ half, bottom out of it links the magnet flux (aligned >> unaligned); '
      'both discs alike links none (the two discs cancel through the rotor)',
      pl[0] > 3 * abs(pl[1]) and pl[0] > 1e-3 and max(abs(x) for x in ps) < 1e-3 * pl[0], (pl, ps))
ca = DS.dspm_card(M, 'dspm-axial-6s4r-sintered-lam05-mild', refine=1, step_deg=15.0)
check('the axial card runs (refine 1, 15 deg: a shape check) and states the axial model', 'error' not in ca and
      ca.get('model_ref') == AX.MODEL_REF and ca.get('topology') == 'axial-dspm', ca.get('error'))
check('axial: the magnets add torque over the same axial stator without them', 'error' not in ca and
      ca['srm_reference']['gain'] > 0.1, ca.get('srm_reference'))
check('the SRM card refuses an axial DSPM too (stator rating only)',
      'error' in SR.srm_card(M, 'dspm-axial-6s4r-sintered-lam05-mild'))

print('== seeded ==')
from motors.stepper_seed import MOTORS_SEED_PAIRS  # noqa: E402
names = {r['name'] for p in MOTORS_SEED_PAIRS if p[0] == 'MotorDesignDefinition' for r in p[2]}
an = {r['name'] for p in MOTORS_SEED_PAIRS if p[0] == 'AnalysisDefinition' for r in p[2]}
kinds = {r['name'] for p in MOTORS_SEED_PAIRS if p[0] == 'MotorKindDefinition' for r in p[2]}
check('both ferrite routes (sintered and bonded) are design rows, radial and axial, kept as variants',
      {'dspm-6s4r-sintered-lam05-mild', 'dspm-6s4r-bonded-lam05-mild', 'dspm-axial-6s4r-sintered-lam05-mild',
       'dspm-axial-6s4r-bonded-lam05-mild'} <= names)
check('the motors-dspm-card analysis and the doubly-salient-pm kind are seeded', 'motors-dspm-card' in an
      and 'doubly-salient-pm' in kinds)

n = len(_results)
print('\n%d/%d checks passed' % (sum(_results), n))
sys.exit(0 if all(_results) else 1)
