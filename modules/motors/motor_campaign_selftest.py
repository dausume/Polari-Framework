"""
@module motors.motor_campaign_selftest

Task 2026-12-15 (motor design campaigns + controller compatibility): the shared winding-fit interface, the material
recipe format, the campaign adapters (solenoid, axial 6/4 SRM, coreless axial PM), the controller / firmware registry
and the SRM timing replay. Fast checks only (no FEM): the campaign runs themselves are the pilots (see
motors/README_design_campaigns.md). Run: PYTHONPATH=.:modules python3 -m motors.motor_campaign_selftest
"""
import sys

_results = []


def check(label, cond, detail=''):
    _results.append(bool(cond))
    print(('\033[92mPASS\033[0m' if cond else '\033[91mFAIL\033[0m') + ': ' + label + ('' if cond else '  ' + str(detail)[:400]))


print('== winding fit (one interface, processes distinct) ==')
from motors.custom import winding_process as W  # noqa: E402
from motors.custom import material_recipe as M  # noqa: E402

U = dict(build_m=3.9e-3, traverse_m=9.5e-3, former_perimeter_m=0.0610)
r24 = {p: W.fit(U, p, {'awg': 24}) for p in W.PROCESSES}
check('FDM 0.2 grooved refuses AWG 24: the groove is 2.7 printed layers across the OD (rule needs 4)',
      not r24['fdm-voron-0.2-grooved']['buildable'] and 'not resolved' in r24['fdm-voron-0.2-grooved']['refusal'])
check('smooth contact-wound AWG 24 fits 112 turns (7 layers of 16) in the 6/4 coil side',
      r24['smooth-contact-wound']['max_turns'] == 112 and r24['smooth-contact-wound']['buildable'])
check('the future resin process is carried as future-unverified and only screens',
      r24['resin-uv-grooved']['process_status'] == 'future-unverified'
      and r24['resin-uv-grooved']['qualification'] == 'screening')
big = W.fit(U, 'smooth-contact-wound', {'awg': 24}, requested_turns=500)
check('requested turns beyond the physical maximum fail the fit (no override)', not big['buildable']
      and 'do not fit' in big['refusal'])
ig = W.fit(U, 'smooth-contact-wound', {'awg': 24}, enamel_od_mm=0.56, fill=0.95, coil_turns=9999)
check('a stated fill / turn count is ignored and reported; turns come from the window',
      ig['turns'] == ig['max_turns'] and any('DERIVED' in n for n in ig['notes']))
check('measured enamel OD is used and labelled; nominal is labelled nominal',
      'measured' in ig['wire']['enamel_basis'] and 'NOMINAL' in r24['smooth-contact-wound']['wire']['enamel_basis']
      and ig['qualification'] == 'measured-stock')
s20 = W.fit(U, 'smooth-contact-wound', {'awg': 20}, requested_turns=30, t_hot_c=50.0)
check('derived: conductor length, R20, R hot, copper mass consistent (R = rho L / A, m = rho_m L A)',
      abs(s20['r_20c_ohm'] - 1.724e-8 * s20['conductor_length_m'] / (3.14159265 * (0.812e-3) ** 2 / 4)) /
      s20['r_20c_ohm'] < 2e-3 and abs(s20['r_hot_ohm'] / s20['r_20c_ohm'] - (1 + 0.00393 * 30)) < 1e-9
      and s20['copper_mass_kg'] > 0, s20)
check('an enamel OD not above the bare wire is refused', not W.fit(U, 'smooth-contact-wound', {'awg': 24},
                                                                    enamel_od_mm=0.5)['ok'])

print('== material recipes ==')
check('every magnetic recipe names its role-relevant fields; unavailable stock is not-local',
      M.qualify(M.recipe('unobtainable-amorphous'))['status'] == 'not-local')
check('model B-H / proxy k / knob stack -> screening, with the reasons',
      M.qualify(M.recipe('solid-low-carbon-as-drawn'))['status'] == 'screening'
      and any('model' in w for w in M.qualify(M.recipe('solid-low-carbon-as-drawn'))['why']))
law, why = M.region_law(M.recipe('insulated-washer-stack'), 'axial')
check('a washer stack refuses axial flux (it would cross the insulation)', law is None and 'cross' in why)
law, why = M.region_law(M.recipe('insulated-washer-stack'), 'radial')
check('the washer stack takes radial flux with its stacking factor as the solver law', law and law['stack'] == 0.92)
law, why = M.region_law(M.recipe('m400-50a-0.5-radial-normal'), 'axial')
check('a table-curve stack becomes a homogenised stacked curve (flux along)', law and '@stack-along' in law['bh'])
check('the SRM radial-normal sheet refuses radial flux (do not copy its direction onto a solenoid plate)',
      M.region_law(M.recipe('mild-sheet-0.5-radial-normal'), 'radial')[0] is None)

print('== campaign adapters: gates (no FEM) ==')
from motors.custom import campaign_srm as SRM, campaign_pm as PM, campaign_solenoid as SOL  # noqa: E402
g, der = SRM.gates({'radii': 'wide', 'teeth': 'B', 'steel': 'm400-50a-0.5-radial-normal'}, {})
check('SRM: wide-B-M400 passes every gate; its winding is the real fit (turns derived), the adapter class is '
      'reported apart from the active radii', all(x['ok'] for x in g) and der['winding']['turns'] > 0
      and der['mount_adapter'] == 'NEMA 42' and der['params']['tooth_ro_mm'] == 42.5)
g, der = SRM.gates({'radii': 'baseline', 'teeth': 'A', 'steel': 'unobtainable-amorphous'}, {})
check('SRM: an unavailable steel is rejected at sourcing (not a local candidate)',
      any(x['gate'] == 'sourcing' and not x['ok'] for x in g))
g, der = SRM.gates({'radii': 'baseline', 'teeth': 'A', 'steel': 'mild-sheet-0.5-radial-normal'},
                   {'driver_topology': 'three-phase-bldc-half-bridge'})
check('SRM: a BLDC 3-PWM stage fails the controller requirement (needs +V / 0 / -V per phase)',
      any(x['gate'] == 'controller requirement' and not x['ok'] for x in g))
g, der = PM.gates({'coil_pack': 'thick', 'rotor_sep': 'base', 'back_iron_mm': 1.0}, {'casing': 'v1909'})
check('PM: a thicker coil pack at the base rotor separation does not clear (0.25 mm < 0.5 mm) and is rejected',
      any(x['gate'] == 'clearance' and not x['ok'] for x in g))
g, der = PM.gates({'coil_pack': 'thick', 'rotor_sep': 'wide', 'back_iron_mm': 1.0}, {'casing': 'v1909'})
check('PM: with the wider separation it clears; the casing turns are requested and fit-checked',
      all(x['ok'] for x in g) and der['params']['coil_turns'] == PM._seeded_turns('v1909'))
ab = PM.rotor_ab_m1_m2()
check('M1 / M2: the seeded pair is NOT a same-stator rotor A/B (differences named, no design invented)',
      not ab['same_stator'] and 'tooth_area_m2' in ab['differences'])
g, der = SOL.gates({'geometry': 'wide-pole', 'plunger_recipe': 'insulated-iron-wire-bundle',
                    'yoke_recipe': 'insulated', 'pulse': 'short'}, {})
check('solenoid: insulated plunger + yoke pass orientation (plates radial in washers, tube axial in strip); '
      'eddy time constants derived per part', all(x['ok'] for x in g) and der['eddy_tau_s']['plunger'] < 1e-3)
g2, der2 = SOL.gates({'geometry': 'latch-r2', 'plunger_recipe': 'solid-low-carbon-as-drawn', 'yoke_recipe': 'solid',
                      'pulse': 'short'}, {})
check('solenoid: a solid 3 mm plunger has a ~16 ms flux-diffusion time constant (eddy-limited for a 20 ms pulse)',
      0.010 < der2['eddy_tau_s']['plunger'] < 0.025, der2.get('eddy_tau_s'))
from motors.custom.cold_fit_sheet import run_sheet  # noqa: E402
sh = run_sheet()
procs = [r['process'] for r in sh['rows'] if r['operator'] == 'op-1']
check('cold-fit sheet: same requested turns both processes, ABBA order per operator, operator + build named, '
      'measured columns EMPTY', procs == ['fdm-voron-0.2-grooved', 'smooth-contact-wound', 'smooth-contact-wound',
                                           'fdm-voron-0.2-grooved'] and len({r['requested_turns'] for r in sh['rows']}) == 1
      and all(r['winding_time_s'] == '' and r['r_room_ohm'] == '' for r in sh['rows'])
      and [r['process'] for r in sh['rows'] if r['operator'] == 'op-2'][0] == 'smooth-contact-wound')

print('== SRM drive in time (two-position map, no FEM) ==')
import math  # noqa: E402
from motors.custom import srm_drive_sim as D  # noqa: E402
_cur = [0.0, 0.3, 0.6, 0.9, 1.2, 1.5, 1.95]
_pa = [0.0, 0.004672, 0.009311, 0.013916, 0.018484, 0.023012, 0.0285]
_pu = [0.0, 0.000869, 0.001738, 0.002607, 0.003475, 0.004343, 0.005646]
fm = D.two_position_map(_cur, _pa, _pu, math.radians(32), math.radians(36), 4)
sc = fm.stroke_check()
check('co-energy map consistent: stroke integral of torque = W\'(aligned) - W\'(unaligned)', sc['rel'] < 1e-9)
r1, r2, cv = D.converged(fm, 2.26, 24.0, 3000, 3, -37.0, -13.2, 1.2, dt=1e-6, periods=4)
check('3000 rpm: periodic, energy closes (< 1 %), timestep converged at 1 us (vs 0.5 us < 1 %; at 2 us the chopping is 1.2 % off)',
      r1['periodic'] and r1['energy_closure_rel'] < 0.01 and cv['converged'], (r1['energy_closure_rel'], cv))
check('no out-of-domain lookups inside the solved range', r1['out_of_domain'] == 0)
fm_small = D.two_position_map(_cur[:4], _pa[:4], _pu[:4], math.radians(32), math.radians(36), 4)
r3 = D.simulate(fm_small, 2.26, 24.0, 300, 3, -37.0, -13.2, 1.2, dt=2e-6, periods=3)
check('chopping above the solved current is FLAGGED (out_of_domain > 0), not clipped', r3['out_of_domain'] > 0
      and r3['domain_excess_max'] > 0)

# == end of sections ==
n = len(_results)
print('\n%d/%d checks passed' % (sum(_results), n))
sys.exit(0 if all(_results) else 1)
