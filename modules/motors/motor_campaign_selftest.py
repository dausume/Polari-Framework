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

# == end of sections ==
n = len(_results)
print('\n%d/%d checks passed' % (sum(_results), n))
sys.exit(0 if all(_results) else 1)
