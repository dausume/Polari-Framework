"""
@module motors.campaign_rsrm_selftest

Selftest of the radial 6/4 SRM campaign adapter (arc srx, srx-3): gates (no FEM), the axial key view, the seeded
campaign rows, and one screening corner (~25 s FEM) of the control design.
Run from polari-framework/: PYTHONPATH=.:modules python3 -m motors.campaign_rsrm_selftest
"""
import math
import sys

from motors.custom import campaign_rsrm as C, campaign_srm as A

_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print('%s: %s %s' % ('\033[92mPASS\033[0m' if cond else '\033[91mFAIL\033[0m', label, extra if not cond else ''))


FX = dict(A.FIXED)
ctl = C.CONTROLS[0]

print('== gates (no FEM) ==')
g, der = C.gates(ctl, FX)
check('the control (matched, split 0.5, teeth B, mild sheet) passes every gate; turns are the real fit',
      all(x['ok'] for x in g) and der['winding']['turns'] > 0, [x for x in g if not x['ok']])
check('matched envelope: case OD 80 mm = the axial baseline case (2 x 34 + 2 x 6)',
      abs(der['case_od_mm'] - (2 * A.RADII['baseline'][1] + 2 * A.FIXED['case_wall_mm'])) < 1e-9)
check('the design params name the radial topology for campaign_srm\'s hooks',
      der['params']['_topology'] == 'radial' and A._radial(der['params']))
g2, der2 = C.gates(dict(ctl, envelope='full'), FX)
check('full envelope: more turns in the bigger slot, case 92 mm', der2['winding']['turns'] > der['winding']['turns']
      and abs(der2['case_od_mm'] - 92.0) < 1e-9)
g3, _ = C.gates(dict(ctl, steel='unobtainable-amorphous'), FX)
check('an unavailable steel is rejected at sourcing', any(x['gate'] == 'sourcing' and not x['ok'] for x in g3))
g4, _ = C.gates(ctl, dict(FX, driver_topology='three-phase-bldc-half-bridge'))
check('a BLDC 3-PWM stage fails the controller requirement',
      any(x['gate'] == 'controller requirement' and not x['ok'] for x in g4))
g5, _ = C.gates(dict(ctl, split=0.7), FX)
check('a split outside the swept set is refused as an unknown choice', g5[0]['gate'] == 'design' and not g5[0]['ok'])
g6, _ = C.gates(dict(ctl, envelope='full', scale=1.5), FX)
check('a 1.5 x full machine (case 132 mm) is refused at the 100 mm envelope',
      any(x['gate'] == 'mount / clearance' and not x['ok'] for x in g6))

print('== the view campaign_srm reads ==')
v = C.view(der['params'])
check('one coil per tooth (6), tooth width bs x rm at the coil mean radius, depth = the stack, return path = the '
      'yoke ring', v['n_coils'] == 6 and v['depth'] == v['L'] and
      abs(v['v_return'] - math.pi * (v['r_so'] ** 2 - v['r_sy'] ** 2) * v['L']) < 1e-15)
check('the axial path is untouched: an axial design has no _topology and keeps two stators (12 coils)',
      not A._radial(A.params_for(A.CONTROLS[0], 10, A.fixed_for({}))) and
      A._geo(A.params_for(A.CONTROLS[0], 10, A.fixed_for({}))).get('n_coils') is None)

print('== seeded campaign ==')
from experiment_optimization.motor_campaign_seed import SEED_MOTOR_CAMPAIGNS, SEED_MOTOR_PARAMETERS  # noqa: E402
camp = next((c for c in SEED_MOTOR_CAMPAIGNS if c['name'] == 'exp:rsrm-6-4-pilot'), None)
check('exp:rsrm-6-4-pilot names this adapter and the axial pilot\'s fixed values', camp and
      camp['adapter'] == 'motors.custom.campaign_rsrm:ADAPTER' and
      camp['fixed_json'] == next(c for c in SEED_MOTOR_CAMPAIGNS if c['name'] == 'exp:srm-6-4-pilot')['fixed_json'])
cond = {p['param']: p['values_json'] for p in SEED_MOTOR_PARAMETERS if p['campaign_ref'] == 'exp:rsrm-6-4-pilot'
        and p['role'] == 'condition'}
cond_ax = {p['param']: p['values_json'] for p in SEED_MOTOR_PARAMETERS if p['campaign_ref'] == 'exp:srm-6-4-pilot'
           and p['role'] == 'condition'}
check('the same conditions as the axial pilot (speed, supply sag, ambient)', cond == cond_ax and len(cond) == 3)

print('== one screening corner (FEM) ==')
r = C.screen(ctl, der, FX, dict(speed_rpm=1500.0, supply_v=24.0, ambient_c=25.0), {})
check('the control screens: usable torque > 0 at 1500 rpm, the winding hot spot at or under the 50 C limit',
      r.get('ok') and r['usable_torque_nm'] > 0 and r['hot_spot_c'] <= 50.0 + 1e-6, r.get('error'))
check('the hot spot rated the chop level (it derated here) and the radial limits are stated',
      r['hot_spot_derate']['derated'] and any('rotor steel loss' in x for x in r['limits']))
check('energy closes in the drive simulation (< 2 %)', abs(r['energy_closure_rel']) < 0.02, r['energy_closure_rel'])

n = len(_results)
print('\n%d/%d checks passed' % (sum(_results), n))
sys.exit(0 if all(_results) else 1)
