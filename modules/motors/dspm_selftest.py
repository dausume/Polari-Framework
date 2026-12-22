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
check('the curve ends at the lower of the base speed and the steel eddy edge',
      abs(c['valid_speed_max_rps'] - min(c['base_speed_rps'], c['eddy_edge_rps'])) < 1e-3)
check('the card states the model limits (superposed phases, copper-only losses, literature magnet values)',
      any('superposed' in g for g in c['gaps']) and any('iron loss' in g for g in c['gaps']))

print('== refusals ==')
P = json.loads(SEED_DSPM_DESIGNS[0]['params_json'])
wide = dict(SEED_DSPM_DESIGNS[0], name='dspm-wide', params_json=json.dumps(dict(P, magnet_arc_deg=35.0)))
Mw = NS(objectTables={'MotorDesignDefinition': {'dspm-wide': NS(**wide)}})
check('a magnet wider than its slot is refused', 'error' in DS.dspm_card(Mw, 'dspm-wide', refine=2, step_deg=6.0))
check('the SRM card refuses a DSPM design (its card is motors-dspm-card)',
      'error' in SR.srm_card(M, 'dspm-6s4r-sintered-lam05-mild'))

print('== seeded ==')
from motors.stepper_seed import MOTORS_SEED_PAIRS  # noqa: E402
names = {r['name'] for p in MOTORS_SEED_PAIRS if p[0] == 'MotorDesignDefinition' for r in p[2]}
an = {r['name'] for p in MOTORS_SEED_PAIRS if p[0] == 'AnalysisDefinition' for r in p[2]}
kinds = {r['name'] for p in MOTORS_SEED_PAIRS if p[0] == 'MotorKindDefinition' for r in p[2]}
check('both ferrite routes (sintered and bonded) are design rows, kept as variants',
      {'dspm-6s4r-sintered-lam05-mild', 'dspm-6s4r-bonded-lam05-mild'} <= names)
check('the motors-dspm-card analysis and the doubly-salient-pm kind are seeded', 'motors-dspm-card' in an
      and 'doubly-salient-pm' in kinds)

n = len(_results)
print('\n%d/%d checks passed' % (sum(_results), n))
sys.exit(0 if all(_results) else 1)
