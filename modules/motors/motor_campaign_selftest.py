"""
@module motors.motor_campaign_selftest

Task 2026-12-15 (motor design campaigns + controller compatibility): the shared winding-fit interface, the material
recipe format, the campaign adapters (solenoid, axial 6/4 SRM, coreless axial PM), the controller / firmware registry
and the SRM timing replay. Fast checks only (no FEM): the campaign runs themselves are the pilots (see
motors/README_design_campaigns.md). Run: PYTHONPATH=.:modules python3 -m motors.motor_campaign_selftest
"""
import json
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

print('== controller / firmware / hardware registry (control_compat) ==')
from motors import motor_control_seed as MCS  # noqa: E402
from motors.custom import control_compat as CC, srm_timing_replay as TR  # noqa: E402
_ix = {r['name']: r for t in (MCS.SEED_MODELS, MCS.SEED_ALGORITHMS, MCS.SEED_FIRMWARE, MCS.SEED_BINDINGS,
                              MCS.SEED_STAGES) for r in t}


def _as(m, a, f, b, st, **kw):
    return CC.assess(_ix[m], _ix[a], _ix[f], _ix[b], _ix[st], **kw)


_V = 'v2.4.0'
r_in = _as('mm:pm-r4to3:pm-card-1', 'alg:foc-current-bldc', 'fw:simplefoc-%s-esp32c3-inline' % _V,
           'bind:esp32c3-inline', 'ps:3-half-bridge-inline')
r_ls = _as('mm:pm-r4to3:pm-card-1', 'alg:foc-current-bldc', 'fw:simplefoc-%s-esp32c3-lowside' % _V,
           'bind:esp32c3-lowside', 'ps:3-half-bridge-lowside')
check('ESP32-C3 at pinned SimpleFOC v2.4.0: inline binding valid, low-side REFUSED (support table row quoted)',
      r_in['board_binding']['verdict'] == 'valid' and r_ls['status'] == 'incompatible'
      and 'NOT supported' in ' '.join(r_ls['reasons']))
check('a valid binding alone is not compatible: no measured envelope -> unverified, never upgraded',
      r_in['status'] == 'unverified' and 'NOT a timing pass' in r_in['board_binding']['note'])
r_sp = _as('mm:pm-r4to3:pm-card-1', 'alg:foc-current-bldc', 'fw:simplefoc-%s-stm32g4-lowside' % _V,
           'bind:stm32g4-lowside-split-adc', 'ps:3-half-bridge-lowside')
r_sa = _as('mm:pm-r4to3:pm-card-1', 'alg:foc-current-bldc', 'fw:simplefoc-%s-stm32g4-lowside' % _V,
           'bind:stm32g4-lowside-same-adc', 'ps:3-half-bridge-lowside')
check('STM32 low-side: a split ADC1 / ADC2 allocation is rejected, the same-ADC one is not',
      r_sp['status'] == 'incompatible' and r_sa['status'] == 'unverified')
r_a2 = _as('mm:pm-r4to3:pm-card-1', 'alg:foc-current-bldc', 'fw:simplefoc-%s-esp32c3-inline' % _V,
           'bind:esp32c3-inline-adc2', 'ps:3-half-bridge-inline')
check('ESP32-C3 sense pin on ADC2 (GPIO5) is flagged unknown, not passed', r_a2['board_binding']['verdict'] == 'unknown')
pm = {a: _as('mm:pm-r4to3:pm-card-1', a, 'fw:simplefoc-%s-esp32c3-inline' % _V, 'bind:esp32c3-inline',
             'ps:3-half-bridge-inline') for a in ('alg:foc-voltage-bldc', 'alg:foc-estimated-current-bldc',
                                                  'alg:foc-current-bldc')}
check('SimpleFOC PM profiles registered separately: voltage gets NO torque credit, estimated current is modelled '
      '(needs R, psi, Ld, Lq), FOC current is measured current', pm['alg:foc-voltage-bldc']['performance'][
          'torque_credit'] == 'none' and pm['alg:foc-estimated-current-bldc']['performance']['torque_credit'] ==
      'modelled' and pm['alg:foc-current-bldc']['performance']['torque_credit'].startswith('measured'))
r2 = _as('mm:pm-v1909:pm-card-1', 'alg:foc-voltage-bldc', 'fw:simplefoc-%s-esp32c3-inline' % _V,
         'bind:esp32c3-inline', 'ps:3-half-bridge-inline')
r2s = _as('mm:pm-v1909:pm-card-1', 'alg:foc-current-stepper', 'fw:simplefoc-%s-esp32c3-inline' % _V,
          'bind:esp32c3-inline', 'ps:dual-h-bridge-inline')
check('the 2-phase v1909 does not match BLDCMotor (3-phase) but matches the 2-phase StepperMotor class',
      r2['status'] == 'incompatible' and r2s['equation_match']['verdict'] == 'match')
st1 = _as('mm:stepper-bipolar-generic:catalogue-1', 'alg:step-dir-chopper', 'fw:step-dir-generic',
          'bind:atmega328p-step-dir', 'ps:dual-h-bridge-chopper')
st2 = _as('mm:stepper-bipolar-generic:catalogue-1', 'alg:foc-estimated-current-bldc',
          'fw:simplefoc-%s-esp32c3-inline' % _V, 'bind:esp32c3-inline', 'ps:dual-h-bridge-inline')
check('bipolar stepper: step/dir + chopper and SimpleFOC StepperMotor are separate options; missing datasheet R / L '
      'is reported, not invented', st1['equation_match']['verdict'] == 'match' and st2['status'] == 'incompatible')
srm = [_as('mm:srm-6-4-base:psi-map-1', a, 'fw:simplefoc-%s-esp32c3-inline' % _V, 'bind:esp32c3-inline',
           'ps:3-half-bridge-inline') for a in ('alg:foc-voltage-bldc', 'alg:foc-estimated-current-bldc',
                                                'alg:foc-current-bldc')]
check('stock SimpleFOC BLDC is rejected for the seeded SRM in every torque mode (no PM flux / dq model)',
      all(r['status'] == 'incompatible' and 'srm-psi-map is NOT' in r['reasons'][0] for r in srm))
ph = _as('mm:solenoid-latch-r2:psi-x-1', 'alg:peak-and-hold', 'fw:polari-peak-hold-mcu', 'bind:esp32c3-peak-hold',
         'ps:low-side-switch-flyback')
pp = _as('mm:solenoid-latch-r2:psi-x-1', 'alg:peak-and-hold-proportional', 'fw:polari-peak-hold-mcu',
         'bind:esp32c3-peak-hold', 'ps:low-side-switch-flyback')
check('solenoid: peak-and-hold needs no position map; the proportional mode does (and is refused without one)',
      ph['equation_match']['verdict'] == 'match' and 'position_map' in ' '.join(pp['reasons']))
lv = _as('mm:lavet-m0:pulse-1', 'alg:lavet-alternating-pulse', 'fw:polari-lavet-hw-timer', 'bind:atmega328p-lavet',
         'ps:h-bridge-lavet')
check('Lavet M0: hardware-timed alternating pulse on an H-bridge matches', lv['equation_match']['verdict'] == 'match')
bud = CC.timing_budget(dict(speed_rpm=3000, angle_tolerance_deg=0.5, encoder_share_deg=0.2, i_ref_a=1.2),
                       dict(L_min_h=2.9e-3, bus_v=24.0))
check('timing budget from the workload: 0.5 deg at 3000 rpm = 27.8 us, 16.7 us left after 0.2 deg encoder',
      abs(bud['angle_window_s'] - 27.78e-6) < 0.01e-6 and abs(bud['angle_after_encoder_s'] - 16.67e-6) < 0.01e-6)

print('== SRM 6/4 timing replay (fixture map, simulated) ==')
rec = TR.run(fm, 2.26, 24.0, 3000.0, -37.0, -13.2, 1.2, 0.010, None, tune_budget=4)
mcu = rec['controllers']['MCU timer/ADC/trip (design target)']
check('one impairment at a time: encoder, PWM, delay, jitter, ADC, and angle events apart from the current loop',
      {'encoder', 'pwm granularity', 'current-loop delay', 'jitter', 'adc quantization',
       'current loop at loop rate, angle ideal'} <= set(mcu['one_at_a_time'])
      and any(k.startswith('angle events timer-capture') for k in mcu['one_at_a_time']))
A = rec['assessments']
check('design-1 MCU (40 kHz chop): binding valid yet DERATED - replay misses the current limit at 1000 / 2000 rpm, '
      'reduced envelope named (a valid pin assignment is not a timing pass)',
      A['MCU timer/ADC/trip (design target)']['status'] == 'derated'
      and A['MCU timer/ADC/trip (design target)']['binding'] == 'valid', A['MCU timer/ADC/trip (design target)'])
check('BeagleV-Fire fabric profile is not replayed (unknown numbers) and not claimed to pass',
      A['BeagleV-Fire fabric (optional)']['status'] == 'unverified'
      and 'not replayed' in rec['controllers']['BeagleV-Fire fabric (optional)']['replay'])
check('reference policy and an equal tuning budget reported for every replayed controller',
      all(c['tuning']['runs_used'] == 4 for c in rec['controllers'].values() if 'tuning' in c)
      and rec['ideal_tuning']['runs_used'] == 4)

print('== solenoid screen table resolves the seat (pilot regression 2026-12-15; FEM, ~2 min) ==')
_d = dict(geometry='latch-r2', plunger_recipe='solid-low-carbon-as-drawn', yoke_recipe='solid', pulse='long',
          winding='legacy-1400')
_g, _der = SOL.gates(_d, {})
check('legacy-1400 winding: requested turns fit-checked in the latch-r2 window (1400 of max 1679)',
      _der['winding']['turns'] == 1400 and _der['winding']['max_turns'] > 1400)
_old = dict(SOL.SCREEN)
try:
    SOL.SCREEN = dict(positions=(0.0, 0.003, 0.006), fractions=(0.25, 0.6, 1.0))
    SOL._TABLES.clear()
    _ok_coarse, _bad = SOL.force_guard(SOL.table(_d, _der, 'screen'))
finally:
    SOL.SCREEN = _old
    SOL._TABLES.clear()
_ok_new, _ = SOL.force_guard(SOL.table(_d, _der, 'screen'))
check('the old (0, 3, 6) mm table interpolates a NEGATIVE force inside the stroke and is refused; the current '
      'screen table is not', not _ok_coarse and _ok_new, _bad)
_r = SOL.screen(_d, _der, {}, {'load_N': 0.0, 'supply_v': 12.0, 'ambient_c': 25.0}, {})
check('with the resolved table the latch seats at nominal (all wire corners, long pulse)',
      _r['ok'] and all(v is not None for v in _r['seat_time_s'].values()), _r.get('seat_time_s'))

print('== SRM refine: tooth hysteresis W and winding hot spot (synthetic, no FEM) ==')
from motors.custom import campaign_srm as SRMC
_P = dict(steel_bh='M400-50A')
_h_in = SRMC.hysteresis_teeth(_P, {'heat_treatment': 'none (stress relief anneal not credited)'}, 200.0, 1.0, 1e-5)
_h_ann = SRMC.hysteresis_teeth(_P, {'heat_treatment': 'stress-relief anneal 800 C'}, 200.0, 1.0, 1e-5)
_h_ex = SRMC.hysteresis_teeth(_P, {}, 500.0, 1.0, 1e-5)
_h_mi = SRMC.hysteresis_teeth(dict(steel_bh='frohlich-iron'), {}, 200.0, 0.5, 1e-5)
check('hysteresis W inside the open M400 fit domain; un-annealed counts x2; outside the domain or with no '
      'coefficients W is None (never 0)',
      _h_in['teeth_w'] and abs(_h_in['teeth_w'] - 2 * _h_ann['teeth_w']) < 1e-12
      and _h_ex['teeth_w'] is None and _h_ex['status'] == 'extrapolated'
      and _h_mi['teeth_w'] is None and _h_mi['status'] == 'missing', (_h_in, _h_ex['status'], _h_mi['status']))
_card = dict(t_winding_max_c=50.0, t_ambient_c=25.0, allowed_copper_loss_w=5.0, wire_d_mm=0.5106, turns_per_coil=112)
_geo = dict(cw=0.0039, ch=0.0095, bs=0.5585, rm=0.026, depth=0.016, ht=0.01, ns=6)
_Ps = dict(steel_bh='M400-50A', steel_stacking_factor=0.95)
_h0 = SRMC.hot_spot(_card, _geo, _Ps, 25.0, 0.0, 0.0)
_h1 = SRMC.hot_spot(_card, _geo, _Ps, 25.0, 5.0, 0.0)
_h2 = SRMC.hot_spot(_card, _geo, _Ps, 25.0, 5.0, 0.5)
check('hot spot: no loss = ambient; at the MEAN rating the hot spot sits above the surface and above the limit '
      '(conduction through an air-filled coil is not free); steel loss raises it',
      abs(_h0['hot_spot_c'] - 25.0) < 0.02 and _h1['hot_spot_c'] > _h1['surface_c'] > 25.0
      and _h1['hot_spot_c'] > 50.0 and _h2['hot_spot_c'] > _h1['hot_spot_c'],
      (_h0['hot_spot_c'], _h1['surface_c'], _h1['hot_spot_c'], _h2['hot_spot_c']))

_hp = [SRMC.hot_spot(_card, _geo, _Ps, 25.0, 5.0, 0.0, pot)['hot_spot_c'] for pot in ('air', 'epoxy',
                                                                                     'alumina-epoxy-31')]
check('potting lowers the hot spot in conductivity order (air > 832C epoxy > alumina-epoxy 31 %)',
      _hp[0] > _hp[1] > _hp[2] > 25.0, _hp)
_gp, _dp = SRMC.gates({'radii': 'baseline', 'teeth': 'A', 'steel': 'm400-50a-0.5-radial-normal',
                       'potting': 'epoxy'}, {})
_ga, _da = SRMC.gates({'radii': 'baseline', 'teeth': 'A', 'steel': 'm400-50a-0.5-radial-normal',
                       'potting': 'air'}, {})
_gx, _ = SRMC.gates({'radii': 'baseline', 'teeth': 'A', 'steel': 'm400-50a-0.5-radial-normal',
                     'potting': 'unobtainium'}, {})
check('potting is a gated design choice: thermal only (same magnetic params, one shared FEM map), potted = not '
      'rewindable, an unknown fill is refused',
      _dp['params'] == _da['params'] and _dp['serviceability'].startswith('potted')
      and _da['serviceability'] == 'rewindable' and not all(x['ok'] for x in _gx))

_gd = dict(bs=0.5585, rm=0.026, depth=0.016, ht=0.01, ns=6, tb=0.006, ri=0.018, ro=0.034)
_bd = SRMC.back_disc_loss({'status': 'derived', 'eddy_w': 0.02, 'tooth_b_peak_t': 0.2}, _gd,
                          dict(steel_bh='M400-50A'), {'heat_treatment': 'none'}, 200.0)
_k = 0.5585 * 0.026 / (2 * 0.006)
_vt = 0.5585 * 0.026 * 0.016 * 0.01 * 12
_vd = 2 * 3.141592653589793 * (0.034 ** 2 - 0.018 ** 2) * 0.006
_bm = SRMC.back_disc_loss({'status': 'derived', 'eddy_w': 0.02, 'tooth_b_peak_t': 0.2}, _gd,
                          dict(steel_bh='frohlich-iron'), {}, 200.0)
check('back-disc loss by flux balance: B = k B_tooth (k = arc width / 2 tb), eddy = tooth W/m3 x k^2 x 3 phases x '
      'disc volume, hysteresis W in the M400 domain, missing (None) for a grade without open coefficients',
      abs(_bd['b_peak_t'] - _k * 0.2) < 1e-4 and abs(_bd['eddy_w'] - 0.02 / _vt * _k * _k * 3 * _vd) < 1e-9
      and _bd['hysteresis_w'] and _bm['hysteresis_w'] is None and _bm['eddy_w'] is not None, _bd)

print('== PM campaign: hot-spot rating (thermal network) and potting ==')
from motors.custom import campaign_pm as PMC
_pm = {}
for _pot in ('air', 'epoxy', 'alumina-epoxy-31'):
    _d = {'casing': 'v1909', 'coil_pack': 'base', 'rotor_sep': 'base', 'back_iron_mm': 3.2, 'potting': _pot}
    _g, _dd = PMC.gates(_d, {})
    _pm[_pot] = (_dd, PMC.screen(_d, _dd, {}, {'speed_rpm': 300.0, 'supply_frac': 1.0, 'ambient_c': 25.0}, {}))
_dl = dict(_pm['air'][0], params=dict(_pm['air'][0]['params']))
_dl['params'].pop('thermal_path')
PMC._CACHE.clear()
_lump = PMC.screen({'casing': 'v1909', 'coil_pack': 'base', 'rotor_sep': 'base', 'back_iron_mm': 3.2}, _dl, {},
                   {'speed_rpm': 300.0, 'supply_frac': 1.0, 'ambient_c': 25.0}, {})
_al = [_pm[k][1]['allowed_copper_loss_w'] for k in ('air', 'epoxy', 'alumina-epoxy-31')]
check('PM hot-spot rating allows LESS copper loss than the mean (lumped) rating, and potting raises it in '
      'conductivity order', _al[0] < _lump['allowed_copper_loss_w'] and _al[0] < _al[1] < _al[2], (_lump[
          'allowed_copper_loss_w'], _al))
_gx, _ = PMC.gates({'casing': 'v1909', 'coil_pack': 'base', 'rotor_sep': 'base', 'back_iron_mm': 3.2,
                    'potting': 'unobtainium'}, {})
check('PM potting: unknown fill refused; potted = not rewindable',
      not all(x['ok'] for x in _gx) and _pm['epoxy'][0]['serviceability'].startswith('potted')
      and _pm['air'][0]['serviceability'] == 'rewindable')

print('== PM linkage sliced over the coil thickness (review item 7) ==')
from motors.custom import axial_flux as AXF
_sl = {}
for _cas in ('v1909', 'r4to3'):
    _P = PMC._seed(PMC.CASINGS[_cas])
    _sl[_cas] = AXF.pm_card(PMC._mgr(_P), '_campaign')['checks']['axial_slices']
check('sliced linkage > midplane linkage (field weakest at the midplane between N-S rotors); stacked-plate coils '
      'sliced about their own centre (st / 4 off the midplane), a single pack about the midplane',
      all(1.0 < v['ratio'] < 1.3 for v in _sl.values())
      and abs(_sl['v1909']['coil_centre_offset_mm'] - 1.6) < 1e-9 and _sl['r4to3']['coil_centre_offset_mm'] == 0.0
      and abs(_sl['r4to3']['planes_mm_from_midplane'][0] + _sl['r4to3']['planes_mm_from_midplane'][2]) < 1e-9,
      {k: (v['ratio'], v['planes_mm_from_midplane']) for k, v in _sl.items()})

print('== PM screen ranks a saturating back iron on the 2-D FEM correction, not the lower bound (~30 s FEM) ==')
_ds = {'casing': 'v1909', 'coil_pack': 'base', 'rotor_sep': 'base', 'back_iron_mm': 1.0, 'potting': 'air'}
_gs, _dds = PMC.gates(_ds, {})
_rs = PMC.screen(_ds, _dds, {}, {'speed_rpm': 300.0, 'supply_frac': 1.0, 'ambient_c': 25.0}, {})
_lb = AXF.pm_card(PMC._mgr(_dds['params']), '_campaign')
check('saturating 1 mm v1909 disc: screen torque constant = the FEM-corrected card (above the no-iron lower '
      'bound) and the limit names the correction',
      any('2-D saturating FEM correction' in x for x in _rs['limits'])
      and _rs['torque_at_speed_nm'] / _rs['current_used_a'] > _lb['torque_constant_nm_a'] * 1.05,
      (_rs['limits'], _lb['torque_constant_nm_a']))

print('== NEMA adapter study (review item 9, scope interpreted) ==')
from motors.custom import nema_study as NS
_row = {'torque_speed_json': json.dumps([{'speed_rps': 1.0, 'torque_nm': 2.0}, {'speed_rps': 5.0, 'torque_nm': 1.0}])}
check('catalogue torque interpolated only inside the published curve (3 rps -> 1.5 N m; 0.5 / 6 rps -> None, never '
      'extrapolated)', abs(NS.torque_at(_row, 3.0) - 1.5) < 1e-12 and NS.torque_at(_row, 0.5) is None
      and NS.torque_at(_row, 6.0) is None)
check('adapter frame = the smallest NEMA face the case fits (80 mm -> 34, 100 mm -> 42, 120 mm -> none)',
      NS.frame_for(80.0) == '34' and NS.frame_for(100.0) == '42' and NS.frame_for(120.0) is None)
_cmp = NS.compare('srm', 80.0, 0.75, 0.011, 3000.0)
check('a NEMA 34 comparison at 3000 rpm uses only catalogue rows with a curve there and reports the ratio',
      _cmp['adapter_frame'] == '34' and _cmp['catalogue']['n_with_curve_at_speed'] >= 1
      and 0 < _cmp['torque_ratio_to_catalogue_min'] < 1, _cmp.get('catalogue'))
check('a linear campaign (solenoid) is not compared with rotary steppers',
      NS.from_campaign({'campaign': 'exp:solenoid-latch-pilot', 'candidates': [{'status': 'finalist'}]}) == [])

print('== SRM 1.25x geometry (review item 10, scope interpreted) ==')
_d1 = {'radii': 'baseline', 'teeth': 'A', 'steel': 'm400-50a-0.5-radial-normal', 'potting': 'epoxy', 'scale': 1.0}
_g1, _x1 = SRMC.gates(_d1, {})
_g2, _x2 = SRMC.gates(dict(_d1, scale=1.25), {})
_g3, _ = SRMC.gates(dict(_d1, radii='wide', scale=1.25), {})
_p1, _p2 = _x1['params'], _x2['params']
check('scale 1.25: radii and axial lengths x 1.25, air gap / lamination fixed, turns re-fit to the larger window; '
      'wide x 1.25 (case 118 mm) refused by the 100 mm envelope; an unlisted scale refused',
      abs(_p2['tooth_ro_mm'] - 1.25 * _p1['tooth_ro_mm']) < 1e-9 and abs(_p2['back_disc_mm'] - 1.25 * _p1['back_disc_mm'])
      < 1e-9 and _p2['gap_mm'] == _p1['gap_mm'] and _p2['steel_lamination_mm'] == _p1['steel_lamination_mm']
      and _p2['coil_turns'] > _p1['coil_turns'] and not all(x['ok'] for x in _g3)
      and not all(x['ok'] for x in SRMC.gates(dict(_d1, scale=1.5), {})[0]),
      (_p1['coil_turns'], _p2['coil_turns']))

print('== SRM wire gauge design choice ==')
_g4, _x4 = SRMC.gates(dict(_d1, scale=1.25, wire_awg=22), {})
_p4 = _x4['params']
check('wire_awg 22 re-fits the same 1.25x window with fewer, thicker turns; absent = the fixed AWG 24; '
      'an untabled choice (26) refused',
      all(x['ok'] for x in _g4) and _p4['wire_awg'] == 22 and _p2['wire_awg'] == 24
      and _p4['coil_turns'] < _p2['coil_turns'] and _p4['tooth_ro_mm'] == _p2['tooth_ro_mm']
      and not all(x['ok'] for x in SRMC.gates(dict(_d1, wire_awg=26), {})[0]),
      (_p2['coil_turns'], _p4['coil_turns']))

print('== SRM torque-speed and operating envelope (report logic, synthetic rows) ==')
from motors.custom import srm_torque_speed as TS, srm_operating_envelope as OE
def _duty(t):
    return [dict(duty=1.0, torque_nm=t), dict(duty=0.5, torque_nm=1.8 * t)]
_env = dict(ok=True, load_nm=0.01, rows=[
    dict(speed_rpm=sp, supply_v=24.0, cost='firmware only', rated={
        'reference angles': dict(duty=_duty(t), advance_deg=0, off_shift_deg=0),
        'best angles': dict(duty=_duty(tb), advance_deg=4, off_shift_deg=0)})
    for sp, t, tb in ((1000.0, 0.02, 0.022), (3000.0, 0.012, 0.015), (5000.0, 0.006, 0.0105), (6000.0, 0.0, 0.0))])
_sm = {(s['angles'], s['duty']): s for s in OE.summarise(_env)}
check('operating envelope: top speed at load per operating choice (a point beyond the validity edge carries 0, '
      'never extrapolated); duty and angle choices kept as separate rows',
      _sm[('reference angles', 1.0)]['top_speed_at_load_rpm'] == 3000.0
      and _sm[('best angles', 1.0)]['top_speed_at_load_rpm'] == 5000.0
      and _sm[('reference angles', 0.5)]['top_speed_at_load_rpm'] == 5000.0
      and _sm[('best angles', 0.5)]['top_speed_at_load_rpm'] == 5000.0 and len(_sm) == 4,
      {k: v['top_speed_at_load_rpm'] for k, v in _sm.items()})
print('== SRM winding thermal time behaviour and duty on-time limits (pure arithmetic, no FEM) ==')
from motors.custom import srm_winding_thermal as WT
_g = dict(ns=6, cw=0.005, ch=0.0095, bs=0.5585, ro=0.0425, ri=0.0225, ht=0.01, tb=0.006)
_cd = dict(wire_d_mm=0.6438, mean_turn_mm=92.0, turns_per_coil=91)
_ca, _ce, _cx = (WT.capacities(_cd, _g, p) for p in ('air', 'epoxy', 'alumina-epoxy-31'))
check('heat capacities: copper + stator steel from cited specific heats; epoxy potting adds its cited capacity; a '
      'potting with no cited specific heat adds nothing and says so (unknown stays unknown, conservative)',
      100 < _ca['copper_j_k'] < 125 and 330 < _ca['frame_j_k'] < 380 and _ce['potting_j_k'] > 30
      and _cx['potting_j_k'] == 0.0 and any('alumina' in x for x in _cx['not_counted'])
      and not any('potting' in x for x in _ca['not_counted']),
      (_ca['copper_j_k'], _ca['frame_j_k'], _ce['potting_j_k']))
_hs = dict(r_coil_to_tooth_k_w=7.14, h_a_w_k=0.2727)
_net = WT.network(_hs, 12, _ce)
_ss = WT.steady(_net, 2.0, 0.5)
check('steady state of the network = the hot-spot formula (surface rise + coil-to-tooth rise); two real time '
      'constants, the winding one far shorter than the frame one',
      abs(_ss[0] - (2.5 / 0.2727 + 2.0 * 7.14 / 12)) < 1e-9 and abs(WT.rise_at(_net, 2.0, 0.5, 1e6)[0] - _ss[0]) < 1e-6
      and _net['tau_s'][0] < 0.1 * _net['tau_s'][1], _net['tau_s'])
_lim = 10.0
check('burst from ambient: never when the steady rise is under the limit; finite and shorter at higher loss; '
      'the rise at the reported time is the limit',
      WT.burst_time(_net, 2.0, 0.2, _lim) is None and WT.burst_time(_net, 8.0, 0.5, _lim) < WT.burst_time(
          _net, 4.0, 0.5, _lim) and abs(WT.rise_at(_net, 8.0, 0.5, WT.burst_time(_net, 8.0, 0.5, _lim))[0] - _lim) < 1e-6,
      (WT.burst_time(_net, 4.0, 0.5, _lim), WT.burst_time(_net, 8.0, 0.5, _lim)))
_pk = [WT.periodic_peak(_net, 5.0, 0.4, 0.5, t) for t in (0.01, 10.0, 100.0, 1e6)]
_sv = WT.steady(_net, 5.0, 0.4)[0]
check('periodic peak under duty: very short on-periods give duty x the steady rise (the cycle-averaged bound), '
      'the peak grows with the on-period and ends at the continuous steady rise',
      abs(_pk[0] - 0.5 * _sv) < 0.01 and _pk[0] < _pk[1] < _pk[2] < _pk[3] and abs(_pk[3] - _sv) < 1e-6, _pk)
_mt = WT.max_on_time(_net, 5.0, 0.4, 0.5, 12.0)
check('longest repeatable on-period: its periodic peak sits at the limit; unlimited when continuous running is '
      'under the limit; 0 when even the averaged loss is over; the loss scale for a stated on-period restores the limit',
      abs(WT.periodic_peak(_net, 5.0, 0.4, 0.5, _mt) - 12.0) < 1e-3 and WT.max_on_time(_net, 1.0, 0.1, 0.5, 12.0) is None
      and WT.max_on_time(_net, 5.0, 0.4, 0.5, 0.4 * _sv) == 0.0
      and abs(WT.periodic_peak(_net, 5.0 * WT.loss_scale_for(_net, 5.0, 0.4, 0.5, 60.0, _lim),
                               0.4 * WT.loss_scale_for(_net, 5.0, 0.4, 0.5, 60.0, _lim), 0.5, 60.0) - _lim) < 1e-9, _mt)
# a phase that stops following the chop level (voltage-limited): loss flat above 1.2 A, i^2 below
_loss = lambda i: min(i, 1.2) ** 2
_calls = []
def _at(i):
    _calls.append(i)
    return 1.0 / _loss(i), i
_i1 = OE._solve_current(_at, 2.0, 2.4)
_i2 = OE._solve_current(lambda i: (4.0 / i ** 2, i), 2.2, 2.0)
_i3 = OE._solve_current(lambda i: (0.5, i), 2.0, 2.4)
check('chop-level solver: finds a passing level just under the limit even where the loss does not follow i^2; '
      'stops at the cap when the cap passes; None when nothing passes (never a rated point from a failing level)',
      _i1 is not None and 0.97 < _i1 <= 1.0 and len(_calls) <= 9 and _i2 == 2.0 and _i3 is None, (_i1, _i2, _i3))
_env3 = dict(ok=True, design={'radii': 'wide'}, turns_per_coil=91, ambient_c=40.0, load_nm=0.01, rated_current_a=1.17,
             map_edge_current_a=2.4, eddy_edge_rpm=5773.0,
             winding_thermal=WT.describe(_net, _ce), rows=[dict(speed_rpm=3000.0, supply_v=24.0, cost='firmware only', rated={
                 'reference angles': dict(duty=_duty(0.02), advance_deg=0, off_shift_deg=0),
                 'best angles': dict(duty=_duty(0.02), advance_deg=0, off_shift_deg=0),
                 OE.SEARCHED: dict(duty=[dict(duty=1.0, torque_nm=0.02, advance_deg=0, off_shift_deg=0),
                                         dict(duty=0.5, torque_nm=0.036, advance_deg=8, off_shift_deg=0, i_ref_a=1.3,
                                              burst_from_ambient_s=1190.0, max_repeat_on_time_s=None,
                                              rated_for_on_time=[dict(on_time_s=60.0, torque_nm=0.035, i_ref_a=1.29),
                                                                 dict(on_time_s=600.0, torque_nm=0.0, i_ref_a=None)])])})])
_env3['summary'] = OE.summarise(_env3)
_md3 = OE.to_markdown(_env3)
check('envelope report: angles searched per duty is its own row set with its own angles; on-time table says '
      'SIMULATED, names what heat capacity is not counted, prints "no limit" for an unlimited on-period and "-" '
      'for an on-period that was not rated',
      len(_env3['summary']) == 6 and '50 %: advance 8, off +0' in _md3 and 'On-time limits (SIMULATED' in _md3
      and 'printed formers' in _md3 and '| no limit |' in _md3 and '0.0350 at 1.29 A | - |' in _md3)

_md = TS.to_markdown(dict(ok=True, design={'radii': 'wide'}, turns_per_coil=91, case_od_mm=97.0,
                          mount_adapter='NEMA 42', rating='continuous', policy='reference',
                          series=[dict(supply_v=24.0, ambient_c=25.0, points=[
                              dict(speed_rpm=1000.0, ok=True, usable_torque_nm=0.02, i_ref_a=1.0, hot_spot_c=49.0,
                                   truncated_regime=False),
                              dict(speed_rpm=6000.0, ok=True, usable_torque_nm=0.0, i_ref_a=1.0, hot_spot_c=40.0,
                                   truncated_regime=True)])],
                          catalogue_frames={'42': [dict(torque_at_speed_nm=None, n_with_curve_at_speed=0)] * 2}))
check('torque-speed table: SIMULATED in the title, a truncated point says why, a missing catalogue curve is not '
      'invented', 'SIMULATED' in _md and 'beyond eddy edge' in _md and 'no published curve' in _md)

_ca = TS.catalogue_at((600.0, 1e6), ('23', '34'))
_cm = TS.compare_markdown(dict(ok=True, design={'radii': 'wide'}, case_od_mm=97.0, mount_adapter='NEMA 42',
                               rating='continuous', policy='reference', rpms=[600.0, 1e6], frames=['23', '34'],
                               ours=[dict(motor='this design, 24 V, 25 C ambient',
                                          torque_nm={'600': 0.061, '1e+06': None})], catalogue=_ca, note='n'))
check('direct torque comparison at the same rpm: one row per catalogue motor of the chosen frames, datasheet '
      'torque at that rpm, "-" (never extrapolated) outside a published curve; this design marked SIMULATED',
      len(_ca) >= 2 and {r['frame'] for r in _ca} == {'23', '34'} and any(r['torque_nm']['600'] for r in _ca)
      and all(r['torque_nm']['1e+06'] is None for r in _ca) and 'SIMULATED' in _cm and '| 0.061 | - |' in _cm,
      len(_ca))

print('== motor families: constraint sets and cited service limits (Dustin 2026-12-17) ==')
from motors.custom import motor_families as MF, axf_thermal as _TH
_fams = {f['name']: MF.family(f['name']) for f in MF.SEED_MOTOR_FAMILIES}
check('two families: MPSRS (PLA, 50 C) and the hot series (no PLA, 100 C); every former / potting a family lists '
      'has a cited conductivity and a cited limit for that role at or above the family limit',
      _fams['mfam-mpsrs']['t_winding_max_c'] == 50.0 and _fams['mfam-hot-100']['t_winding_max_c'] == 100.0
      and 'Mostly Printed' in _fams['mfam-mpsrs']['display_name']
      and 'pla' in _fams['mfam-hot-100']['constraints']['forbidden_materials']
      and all(_TH.k_of(m) > 0 and MF.limit_of(m, role) >= f['t_winding_max_c']
              for f in _fams.values() for role, key in (('former', 'formers'), ('potting', 'pottings'))
              for m in f['constraints'][key]))
check('every family has a primary route makeable from widely available materials (an open-make former and an '
      'open-make potting); commercial compounds are extras; the wire enamel is named as the open item',
      all(MF.primary_route(f)['ok'] for f in _fams.values())
      and 'epoxy-832ht' not in MF.primary_route(_fams['mfam-hot-100'])['pottings']
      and 'OPEN ITEM' in MF.SEED_MOTOR_FAMILIES[1]['description'],
      {k: MF.primary_route(f) for k, f in _fams.items()})
_base = {'radii': 'wide', 'teeth': 'A', 'steel': 'm400-50a-0.5-radial-normal', 'scale': 1.0, 'wire_awg': 22}
_hot = {'family': 'mfam-hot-100'}
def _gt(d, fx):
    g_, der_ = SRMC.gates(dict(_base, **d), fx)
    return all(x['ok'] for x in g_), [x['why'] for x in g_ if not x['ok']], der_
_ok1, _w1, _d1h = _gt(dict(potting='epoxy-832ht', former='geopolymer-mk-fireclay'), _hot)
_ok2, _w2, _d2h = _gt(dict(potting='air', former='al-6061'), _hot)
_ok3, _w3, _ = _gt(dict(potting='alumina-epoxy-31', former='al-6061'), _hot)
_ok4, _w4, _ = _gt(dict(potting='air'), _hot)
_ok5, _w5, _ = _gt(dict(potting='air', former='aln-epoxy-52'), _hot)
_ok6, _w6, _d6 = _gt(dict(potting='air'), {})
_ok7, _w7, _ = _gt(dict(potting='air'), {'t_winding_max_c': 100.0})
check('hot series gate: geopolymer former + 832HT potting pass at the family limit 100 C with aluminium hub '
      'density; an aluminium former passes but its rating is marked an upper bound; alumina-epoxy (Tg 87 C), PLA '
      'and a material with no cited limit are refused with the reason (never derated, never assumed)',
      _ok1 and _d1h['params']['t_winding_max_c'] == 100.0 and _d1h['params']['body_density_kg_m3'] == 2700.0
      and _ok2 and any('UPPER bound' in n for n in _d2h['family_notes']) and not _d1h['family_notes']
      and not _ok3 and '87 C' in _w3[0] and not _ok4 and 'not allowed' in _w4[0]
      and not _ok5 and 'unknown' in ' '.join(_w5), (_w3, _w4, _w5))
check('the MPSRS pilot is unchanged with no family (PLA former, 50 C); raising the limit alone with a PLA former is '
      'refused: a hotter winding needs a former cited for it',
      _ok6 and _d6['params']['t_winding_max_c'] == 50.0 and _d6['former'] == 'pla' and not _ok7 and '50 C' in _w7[0],
      _w7)
_cdh = dict(wire_d_mm=0.6438, mean_turn_mm=92.0, turns_per_coil=91, t_winding_max_c=100.0, t_ambient_c=40.0,
            allowed_copper_loss_w=16.0)
_gh = dict(ns=6, cw=0.005, ch=0.0095, bs=0.5585, rm=0.0325, depth=0.02, ht=0.01)
_Ph = dict(steel_bh='M400-50A', steel_stacking_factor=0.95)
_h_pla, _h_geo, _h_al = (SRMC.hot_spot(_cdh, _gh, _Ph, 40.0, 14.0, 1.0, 'epoxy-832ht', f)
                         for f in (None, 'geopolymer-mk-fireclay', 'al-6061'))
check('hot spot uses the design\'s former wall: PLA (default) hotter than geopolymer hotter than aluminium at the '
      'same loss; the stack is recorded',
      _h_pla['hot_spot_c'] > _h_geo['hot_spot_c'] > _h_al['hot_spot_c'] and _h_pla['stack']['former'] == 'pla'
      and _h_al['stack']['former'] == 'al-6061', (_h_pla['hot_spot_c'], _h_geo['hot_spot_c'], _h_al['hot_spot_c']))

print('== winding insulation: wire coat vs spool-embedded (Dustin 2026-12-17) ==')
from motors.custom import winding_insulation as WI
from mech.custom.material_enamels import enamel_new_materials
_en = {m['name']: m for m in enamel_new_materials()}
check('wire-enamel material rows: one per chemistry / thermal class, each with a cited thermalClass; only the '
      'oleoresinous one is open-make; every wire-coat insulation points at one of them with the same class',
      len(_en) == 7 and all(any(v['property'] == 'thermalClass' and v['source'] for v in m['sections'][0][3])
                            for m in _en.values())
      and [n for n, m in _en.items() if 'open-make' in m['tags']] == ['wire-enamel-oleoresinous']
      and all(e['material_ref'] in _en and 'thermal-class-%d' % e['thermal_class_c'] in _en[e['material_ref']]['tags']
              for e in WI.INSULATIONS.values() if e['route'] == 'wire-coat'))
_g0, _dn = _gt(dict(potting='air', former='geopolymer-mk-fireclay'), _hot)[::2]
_g1, _w_ol, _do = _gt(dict(potting='air', former='geopolymer-mk-fireclay', insulation='oleoresinous-105'), _hot)
_g2, _w_e, _de = _gt(dict(insulation='embedded-geopolymer-mk-fireclay'), _hot)
_g3, _w_ep, _ = _gt(dict(insulation='embedded-epoxy-832ht'), _hot)
_g4i, _w_ss, _ = _gt(dict(insulation='embedded-sodium-silicate'), _hot)
_g5, _w_mp, _dmp = _gt(dict(potting='air', insulation='embedded-epoxy-832ht'), {'family': 'mfam-mpsrs'})
check('route 1 (wire coat): only the wire diameter changes - a thicker coat fits fewer turns in the same window; '
      'the coat\'s thermal class is gated against the winding limit',
      _g0 and _g1 and _do['winding']['turns'] < _dn['winding']['turns'] and _do['potting'] == 'air'
      and _do['former'] == 'geopolymer-mk-fireclay' and '+0.0508 mm' in _do['winding']['wire']['enamel_basis'],
      (_dn['winding']['turns'], _do['winding']['turns']))
check('route 2 (spool-embedded): bare wire, the spool matrix is both former and fill, the turn separation is '
      'stated as an adjustable value; the matrix is judged as a structure (832HT epoxy refused at 100 C, Tg 89 C; '
      'sodium silicate unknown: no cited conductivity or limit)',
      _g2 and _de['potting'] == _de['former'] == 'geopolymer-mk-fireclay' and 'BARE wire' in
      _de['winding']['wire']['enamel_basis'] and any('adjustable value' in n for n in _de['family_notes'])
      and not _g3 and '89 C' in _w_ep[0] and not _g4i and 'unknown' in ' '.join(_w_ss), (_w_ep, _w_ss))
_gp, _, _dp = _gt(dict(potting='air'), {})
check('no insulation named = the earlier nominal magnet wire: turns and stack unchanged',
      _gp and _dp['winding']['turns'] == _d6['winding']['turns'] and _dp['insulation']['route'] == 'nominal'
      and 'NOMINAL enamel build' in _dp['winding']['wire']['enamel_basis'])

print('== ganged units on one shaft (stack) ==')
_cs = dict(_cdh, outer_diameter_mm=97.0, body_length_mm=41.0)
_f1, _f4, _f8 = (SRMC.stack_cooling_factor(_cs, n) for n in (1, 4, 8))
_hs1, _hs6 = (SRMC.hot_spot(_cs, _gh, _Ph, 40.0, 14.0, 1.0, 'air', 'geopolymer-mk-fireclay', n) for n in (1, 6))
check('a gang of n keeps each unit\'s rim and a 1/n share of the two end faces: one unit = all of its surface, '
      'the share falls with n but never below the rim alone; the same loss runs hotter in a stack; a non-integer '
      'or oversized stack is refused',
      _f1 == 1.0 and _f1 > _f4 > _f8 > 41.0 / (41.0 + 48.5) and _hs6['hot_spot_c'] > _hs1['hot_spot_c']
      and abs(_hs6['h_a_w_k'] / _hs1['h_a_w_k'] - SRMC.stack_cooling_factor(_cs, 6)) < 1e-3
      and not _gt(dict(potting='air', stack=2.5), {})[0] and not _gt(dict(potting='air', stack=40), {})[0]
      and _gt(dict(potting='air', stack=6), {})[0], (_f4, _f8))

from motors.custom import motor_gangs as MG
_gg = {g['name']: g for g in MG.SEED_MOTOR_GANGS}
_g6 = MG.gang('mgang-hot-oleoresinous-x6')
check('motor gang rows: 3 hot-series units x the standard gang counts 2 / 4 / 6 / 8, each naming its unit design, family, coupling, '
      'clocking, drive, driver current per unit, interface and acceptance tests, and what is not modelled; every '
      'unit design passes the hot family gates; a gang the model cannot represent (staggered, spaced, belt-summed, '
      'shared driver) is refused with the reason, never evaluated as if aligned and touching',
      len(_gg) == 12 and sorted({g['unit_count'] for g in _gg.values()}) == [2, 4, 6, 8] and all('not modelled' in g['notes'] and json.loads(g['acceptance_json']) for g in _gg.values())
      and all(all(x['ok'] for x in SRMC.gates(dict(json.loads(g['unit_design_json']), stack=g['unit_count']),
                                              {'family': g['family_ref']})[0]) for g in _gg.values())
      and MG.check(_g6) == [] and all(MG.check(dict(_g6, **kw)) for kw in (
          dict(clocking='staggered'), dict(unit_spacing_mm=5.0), dict(coupling='belt-summed'),
          dict(drive='phases-parallel'))) and not MG.evaluate('mgang-nope')['ok'])

print('== solenoid prototype build sheet (review item 8, scope interpreted) ==')
from motors.custom import solenoid_prototype_sheet as SPS
_geo = {'coil': {'r_inner_m': 0.0048, 'r_outer_m': 0.00885, 'length_m': 0.01665},
        'plunger': {'radius_m': 0.004, 'length_m': 0.024},
        'frame': [{'id': 'pole', 'r0': 0.0, 'r1': 0.004, 'z0': 0.0, 'z1': 0.0117}]}
_w = {'turns': 1314, 'max_turns': 1314, 'layers': 18, 'process': 'smooth-contact-wound', 'r_20c_ohm': 31.09,
      'conductor_length_m': 56.6, 'wire': {'label': '0.200 mm'}}
def _fc(key, tau_pl):
    res = {'ok': True, 'seat_time_s': {'nominal': 0.04}, 'energy_per_actuation_j': 0.39, 'peak_current_a': 0.32,
           'hot_spot_c': 50.0, 'static_force_at_rest_n': 0.09, 'force_required_at_rest_n': 0.05,
           'eddy_tau_s': {'plunger': tau_pl, 'pole': 0.017}}
    return {'key': key, 'status': 'finalist', 'design': {'pulse': 'long'},
            'derived': {'gen_spec': {'geometry': _geo}, 'winding': _w, 'plunger_mass_kg': 0.0095},
            'corners': [{'fidelity': 'refined', 'corner': {'supply_v': 12.0}, 'result': res}]}
_spec = SPS.build_spec({'campaign': 'exp:solenoid-latch-pilot', 'candidates': [_fc('solid', 0.029),
                                                                               _fc('bundle', 0.0005)]})
check('prototype sheet: picks the finalist with the shortest plunger eddy time constant, every acceptance test has '
      'a prediction, units and EMPTY measured columns, slow solid parts are flagged',
      _spec['ok'] and _spec['key'] == 'bundle'
      and all(t['units'] and t['measured_value'] == '' for t in _spec['acceptance_tests'])
      and any('pole eddy' in x for x in _spec['cautions']) and 'nothing here is measured' in _spec['evidence'],
      _spec.get('cautions'))

print('== Lavet clock stepper at 3.5 V on a printed spool (adapter lav-3, arc srf step 4 + cjg power) ==')
from motors.custom import campaign_lavet as LAV  # noqa: E402
from motors.custom import motor_designer as _MD  # noqa: E402
from experiment_optimization.motor_campaign_seed import (SEED_MOTOR_CAMPAIGNS as _SMC,  # noqa: E402
                                                         SEED_MOTOR_PARAMETERS as _SMP)
_lc = next(c for c in _SMC if c['name'] == 'exp:lavet-clock-3v5')
_lp = [q for q in _SMP if q['campaign_ref'] == _lc['name']]
check('the Lavet campaign row names the lav-3 adapter; 8 design choices (3 x 3 x 3 x 2^5 = 864 = its cap) and 3 '
      'condition axes, every one with a basis; the supply corners are the cell row\'s closed-circuit range',
      _lc['adapter'] == 'motors.custom.campaign_lavet:ADAPTER' and _lc['max_candidates'] == 864
      and json.loads(next(q for q in _lp if q['param'] == 'supply_v')['values_json']) == [3.0, 3.4]
      and sum(q['role'] == 'design' for q in _lp) == 8 and sum(q['role'] == 'condition' for q in _lp) == 3
      and all(q['bounds_basis'] for q in _lp))
_lm0 = LAV._manager(LAV.base_params())
_la = _MD._lavet_amplitudes(_lm0, LAV.base_params())[:2]
_ln, _ldir, _ = LAV._steps(_la, 0.0)
check('the M0 row through the adapter\'s stepper steps every pulse unloaded, as motor_designer.clock_sim does',
      _ln == 4 and _ldir in (1, -1) and _MD.clock_sim(_lm0, '_campaign', pulses=4)['stepsTaken'] == 4)
_ld = dict(wire_awg=42, coil_traverse_mm=12.0, coil_build_mm=1.0, gap_asym_mm=0.2, pulse_ms=30.0,
           stator_material='opt-fired-ferrite-ceramic', rotor_material='opt-sintered-hexaferrite')
_lgc = LAV.gates(dict(_ld, stator_material='opt-geopolymer-ferrite',
                      rotor_material='opt-bonded-hexaferrite-geopolymer'), {})[0]
check('the cast geopolymer stator and bonded rotor (the M0 castings) are refused by the part-life gate: mag-16 '
      'fatigue over the 10-year duty, each part named with its safety factor',
      any(x['gate'] == 'part life (fatigue)' and not x['ok'] and 'lavet-v2-stator' in x['why']
          and 'lavet-v2-rotor-magnet' in x['why'] for x in _lgc), [x for x in _lgc if 'life' in x['gate']])
_lg, _lder = LAV.gates(_ld, {})
_lc1 = dict(supply_v=3.0, ambient_c=40.0, load_torque_nm=1e-6)
_lr = LAV.screen(_ld, _lder, {}, _lc1, None)
_tm = _lr['max_load_torque_nm']
check('a printed-spool design steps at the high load; its largest stepping load is a true edge (0.9x steps every '
      'pulse, 1.1x misses); the margin is that edge over the load',
      all(x['ok'] for x in _lg) and _lr['steps_taken'] == 4 and _tm > 1e-6
      and LAV._steps((_lr['detent_amp_j'], _lr['coil_amp_j']), 0.9 * _tm, _lr['step_direction'])[0] == 4
      and LAV._steps((_lr['detent_amp_j'], _lr['coil_amp_j']), 1.1 * _tm, _lr['step_direction'])[0] < 4
      and abs(_lr['margins']['load_torque'] - (_tm / 1e-6 - 1)) < 1e-3, (_tm, _lr.get('margins')))
_lr15 = LAV.screen(dict(_ld, pulse_ms=15.0), _lder, {}, _lc1, None)
check('energy per step scales with the pulse (the current settles in microseconds) and every result says the pulse '
      'length is not validated by this quasi-static model',
      1.95 < _lr['energy_per_step_j'] / _lr15['energy_per_step_j'] < 2.05
      and any('pulse length not validated' in x for x in _lr['limits']))
_ls = dict(_ld, wire_awg=44, coil_build_mm=3.0, stator_material='opt-electrical-steel')
_lsr = LAV.screen(_ls, LAV.gates(_ls, {})[1], {}, dict(_lc1, load_torque_nm=5e-8), None)
check('a design whose detent out-holds its coil is scored 0 with that reason, not a missing number',
      _lsr['ok'] and _lsr['score'] == 0.0 and any('does not step even unloaded' in x for x in _lsr['limits']))
_lgi = LAV.gates(dict(_ld, wire_awg=40), {'supply_i_max_a': 0.01})[0]
check('the supply ceiling is a gate with its margin (AWG 40 at a 0.01 A ceiling is refused)',
      any(x['gate'] == 'controller / supply' and not x['ok'] and x['margin'] < 0 for x in _lgi))

check('the coil sees the cell voltage less the cited bridge drop, the score is per joule FROM THE CELL (base drive '
      'included, so more than the coil\'s own energy), and the result carries a life on the cell, labelled an upper '
      'bound',
      abs(_lr['cell_v'] - 3.0) < 1e-12 and 0.4 < _lr['bridge_drop_v'] < 0.7
      and abs(_lr['coil_v'] - (3.0 - _lr['bridge_drop_v'])) < 1e-12
      and _lr['energy_per_step_from_cell_j'] > _lr['energy_per_step_j']
      and _lr['life_years'].get('capacity_mah', 0) > 0
      and any('upper bound' in x for x in _lr['limits']), (_lr.get('bridge_drop_v'), _lr.get('life_years')))
_lgb = LAV.gates(dict(_ld, wire_awg=40, coil_traverse_mm=6.0, coil_build_mm=1.0), {})[0]
check('a low-resistance coil is refused because its transistors would need more base current than a logic output '
      'gives (the no-microcontroller drive), with the margin',
      any(x['gate'].startswith('base drive') and not x['ok'] and x['margin'] < 0 for x in _lgb),
      [x for x in _lgb if x['gate'].startswith('base')])
_lgp = LAV.gates(dict(_ld, wire_awg=40, coil_traverse_mm=6.0, coil_build_mm=1.0,
                      driver='drv:lavet-hc-hbridge-predriver'), {})[0]
check('the same coil passes the base-drive gate on the pre-driver drive row (logic gives IC / 100)',
      any(x['gate'].startswith('base drive') and x['ok'] for x in _lgp))

# == end of sections ==
n = len(_results)
print('\n%d/%d checks passed' % (sum(_results), n))
sys.exit(0 if all(_results) else 1)
