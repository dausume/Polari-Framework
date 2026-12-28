"""
@module motors.spm_radial_seed

Arc mdu (Dustin 2026-12-27): the YHorizon-JM joint actuators as reference MECHANICAL DRIVE UNITS (motor + planetary
reduction + vernier encoder), their two frameless motors as radial surface-PM design rows, the variant axes that
modulate them (magnet material and thickness, winding conductor), and the analyses (motors.custom.spm_radial, spm_fem).

Source: YHorizon-Robot/YHorizon-JM, github.com/YHorizon-Robot/YHorizon-JM @ f201eae4cb254a01fddb4b22d09b783da300e7ea
(2026-12-17), read 2026-12-27. Licences (its LICENSE file): firmware/, host-rs/, sdk/, tools/ GPL-3.0-only;
mechanical/, hardware/, images/ and docs CERN-OHL-S-2.0. Both are open and allow commercial use; both are STRONGLY
RECIPROCAL: what is distributed as a derivative carries the same licence. These rows hold FACTS read from the sources
(dimensions measured from the STEP models with FreeCAD 1.1.4, values stated in board_config.h, the README and the gear
drawings), each with where it was read; no source text or code is copied.

What the sources do NOT state is left unknown or marked assumed, never filled: the magnet material and grade (NdFeB
is assumed - the class of frameless motor; reference-only for us), the lamination steel, the winding conductor and
turns (turns are back-solved from the stated K_t), the JM2 gear materials, the JM1 gear hardness.

@consumers motors.stepper_seed (MOTORS_SEED_PAIRS), motors.spm_radial_selftest
"""
import json

from motors.yhorizon_gear_profiles_data import JM1_STAGE_1, JM2_STAGE_1, JM2_STAGE_2

PROV = 'mdu-1'
SOURCE = {'repo': 'https://github.com/YHorizon-Robot/YHorizon-JM',
          'commit': 'f201eae4cb254a01fddb4b22d09b783da300e7ea', 'commit_date': '2026-12-17', 'read': '2026-12-27',
          'licences': {'firmware/, host-rs/, sdk/, tools/': 'GPL-3.0-only',
                       'mechanical/, hardware/, images/, docs': 'CERN-OHL-S-2.0'},
          'reciprocity': 'both strongly reciprocal: derivatives we distribute carry the same licence',
          'not_used': 'YHorizon-Robot/YHorizon-HALL-Lab carries no licence (all rights reserved)'}

_FW = 'firmware/Boards/%s/board_config.h'
_ELEC_NOTE = ('K_t is per ampere of PHASE-PEAK q-axis current (the board_config comment); R and L line-to-line as '
              'the controller takes them; v_limit_ratio = CFG_V_LIMIT 0.45 (README, current loop)')

#: WK5515H, the YH-JM2 motor: every geometry value measured from mechanical/JM2/motor/*.STEP and the WK5515H
#: sub-assembly STEP (FreeCAD 1.1.4, 2026-12-27)
_WK5515H = dict(
    rotor='outer', slots=24, pole_pairs=14, n_magnets=28,
    stator_tip_radius_mm=27.3, gap_mm=0.29, magnet_thickness_mm=1.3, magnet_width_mm=5.0, magnet_shape='flat-block',
    active_length_mm=15.0, slot_opening_frac=0.30, rotor_back_iron_mm=1.11,
    fem_section={'bore_radius_mm': 17.25, 'yoke_radius_mm': 19.6, 'shoe_radius_mm': 26.2, 'bh': 'M400-50A',
                 'basis': 'bore, yoke and shoe radii from the stator STEP section (where the arc fill jumps); '
                          'the sheet and shell steel are NOT STATED: M400-50A curve assumed'},
    magnet='opt-ndfeb', magnet_grade_stated=False, conductor='opt-copper-magnet-wire',
    electrical=dict(kt_nm_a_peak=0.14, r_ll_ohm=1.30, l_ll_h=4.0e-3, rated_a_peak=2.5, i_max_a_peak=5.0, rated_rad_s=25.0,
                    bus_v=24.0, v_limit_ratio=0.45, note=_ELEC_NOTE),
    basis={
        'slots': 'stator section at mid-height: 24 tooth runs (circle-face intersections, r 19.6-27.3 mm)',
        'pole_pairs': 'CFG_POLE_PAIRS 14 (%s); 28 magnet solids in the sub-assembly' % (_FW % 'YH_JM2'),
        'stator_tip_radius_mm': 'stator STEP bounding box 54.6 mm across',
        'gap_mm': 'magnet inner-face centre radius 27.59 mm (block vertices in the sub-assembly) less 27.3',
        'magnet_thickness_mm': 'magnet STEP 15 x 5 x 1.3 mm block', 'magnet_width_mm': 'magnet STEP',
        'active_length_mm': 'magnet axial length 15 mm (z 0..15); the stator STEP is ONE solid merging core and coils '
                            '(z -2..17 with end turns), tooth tips present at mid-height, absent at z -1.5 / 16.5',
        'slot_opening_frac': 'tooth-tip arc fill 0.700 at r 27.29 mm, mid-height (1 - 0.70)',
        'rotor_back_iron_mm': 'EFFECTIVE: rotor shell OD 60 mm (STEP) less the magnet outer face radius 28.89 mm; '
                              'the shell has magnet pockets, so this is a thickness for the OD rule only',
        'electrical': '%s: CFG_MOTOR_KT_NM_A 0.14, R_LL 1.30, L_LL 4.0 mH, RATED_A 2.5; I_max = min(2 x rated, 20) '
                      '= 5.0 A by the README rule for boards other than YH_JM; 24 V kit supply' % (_FW % 'YH_JM2'),
        'magnet': 'NOT STATED by the source: NdFeB assumed (frameless motor class); opt-ndfeb is reference-only',
        'conductor': 'NOT STATED by the source: copper assumed'},
    stator_fill_profile_mid={'r_mm': [19.6, 20.0, 22.0, 24.0, 26.0, 26.2, 27.0, 27.29],
                             'fill': [0.458, 0.957, 0.870, 0.797, 0.736, 0.356, 0.708, 0.701],
                             'note': 'core and coils are one solid in the STEP: fill is NOT the iron fraction'})

#: WK4310H, the YH-JM1 motor, measured inside mechanical/JM1/asm (kit assembly STEP; the motor has no own STEP)
_WK4310H = dict(
    rotor='outer', slots=24, pole_pairs=14, n_magnets=28,
    stator_tip_radius_mm=21.75, gap_mm=0.55, magnet_thickness_mm=1.2, magnet_width_mm=3.6, magnet_shape='arc',
    active_length_mm=10.0, slot_opening_frac=0.295, rotor_back_iron_mm=1.0,
    fem_section={'bore_radius_mm': 12.5, 'yoke_radius_mm': 14.7, 'shoe_radius_mm': 21.3, 'bh': 'M400-50A',
                 'basis': 'bore, yoke and shoe radii from the stator STEP section (where the arc fill jumps); '
                          'the sheet and shell steel are NOT STATED: M400-50A curve assumed'},
    magnet='opt-ndfeb', magnet_grade_stated=False, conductor='opt-copper-magnet-wire',
    electrical=dict(kt_nm_a_peak=0.23, r_ll_ohm=6.02, l_ll_h=0.9e-3, rated_a_peak=1.7, i_max_a_peak=3.2, rated_rad_s=36.0,
                    bus_v=24.0, v_limit_ratio=0.45, note=_ELEC_NOTE),
    basis={
        'slots': 'stator solid (10262 mm3) section at mid-height: 24 tooth runs',
        'pole_pairs': 'CFG_POLE_PAIRS 14 (%s); 28 magnet solids of 44.45 mm3 in the kit assembly' % (_FW % 'YH_JM'),
        'stator_tip_radius_mm': 'stator solid radii 12.5-21.75 mm about the magnet-ring axis',
        'gap_mm': 'magnet radii 22.3-23.5 mm (arc segments: both ends round numbers) less 21.75',
        'magnet_width_mm': 'arc at the inner face from the volume: 44.45 mm3 / (10 mm x annulus 22.3-23.5) -> '
                           '0.161 rad x 22.3 mm', 'active_length_mm': 'magnet axial extent -5..5 mm',
        'slot_opening_frac': 'tooth-tip arc fill 0.705 at r 21.7 mm (1 - 0.705)',
        'rotor_back_iron_mm': 'rotor shell radius 24.5 mm (STEP) less the magnet outer radius 23.5',
        'electrical': '%s: CFG_MOTOR_KT_NM_A 0.23, R_LL 6.02 (phase R ~3.01 identified twice), L_LL 0.9 mH, '
                      'RATED_A 1.7 (I2t base), I_MAX 3.2' % (_FW % 'YH_JM'),
        'magnet': 'NOT STATED by the source (WK4310H "magnet-sheet version"): NdFeB assumed; reference-only',
        'conductor': 'NOT STATED by the source: copper assumed'})


#: phase inductance the field gives at the turns the stated K_t implies, against the stated one (tooth width 0.35-0.55)
L_NOTE = {
    'spm-yh-wk4310h-ref': 'about 2.3-2.6 mH per phase against 0.45 stated. K_t is kept: it fits the slot (copper share '
                          'about 0.4) and the measured 5 N m.',
    'spm-yh-wk5515h-ref': 'about 0.26-0.30 mH per phase against 2.0 stated. K_t is kept: the turns the stated '
                          'inductance needs would not fit the slot at the stated resistance. JM2 torque is '
                          'LOW CONFIDENCE until K_t is measured.'}


def _design(name, display, P, note):
    return dict(name=name, display_name=display, topology='radial-outer-rotor-spm', motor_kind='pm-synchronous',
                ladder_rung='M3', tolerance_tier='T2', params_json=json.dumps(P), drive_json=json.dumps(
                    {'controller': 'FOC, current inner loop (YHorizon-JM firmware 1.8)', 'bus_v': P['electrical']['bus_v']}),
                build_requirements_json=json.dumps({'source': SOURCE}),
                description='Frameless outer-rotor surface-PM motor, 24 slots / 28 poles, tooth-wound three-phase '
                            'stator. %s Reference design from the open YHorizon-JM actuator (CERN-OHL-S-2.0 hardware, '
                            'GPL-3.0 firmware): modelled and modulated; its NdFeB magnets are reference-only for us.'
                            % note,
                is_prior=True, provenance_id=PROV,
                notes='Turns are not published: k_w N_ph is back-solved from the stated K_t (motors-spm-card). The stated '
                      'inductance does NOT agree with that K_t in the 2-D field (2026-12-27): %s' % L_NOTE[name])


SEED_SPM_DESIGNS = [
    _design('spm-yh-wk5515h-ref', 'WK5515H frameless (YH-JM2 motor), reference', _WK5515H,
            '54.6 mm stator, 15 mm magnets, 0.29 mm gap.'),
    _design('spm-yh-wk4310h-ref', 'WK4310H frameless (YH-JM1 motor), reference', _WK4310H,
            '43.5 mm stator, 10 mm magnets, 0.55 mm gap.'),
]

# ---------------------------------------------------------------- the drive units

_JM1_GEAR_DRAWINGS = 'mechanical/JM1/gears/YH-JM{太阳轮,行星轮,内齿圈}开源版本.pdf (kit gear set)'
_MATERIALS_COMMON = [
    {'part': 'magnets', 'material': 'NdFeB (assumed)', 'stated_by_source': False,
     'sourcing': 'reference-only (opt-ndfeb; D-orl-22 rare: commercial + recycled only): studied and modulated, the '
                 'magnet variant axis carries the abundant substitutes'},
    {'part': 'stator laminations', 'material': 'not stated', 'stated_by_source': False, 'sourcing': 'unknown'},
    {'part': 'winding', 'material': 'copper (assumed)', 'stated_by_source': False, 'sourcing': 'see the conductor axis'},
]

#: the shared heat path; every value here is a KNOB except the two case sizes set per unit
_FINS = {'material': 'al-6061', 'h_mm': 15.0, 't_mm': 1.5, 'pitch_mm': 8.0}
_THERMAL = dict(limit_c=100.0, ambient_c=40.0, potting='epoxy', liner='epoxy', liner_mm=0.2, bond='epoxy', bond_mm=0.1,
                steel='steel-low-carbon', tooth_width_frac=0.45, max_copper_share=0.75, sheet_mm=0.5,
                shell_sigma_s_m=8.41e6,
                cooling=[{'name': 'still air, bare case'}, {'name': 'still air, 8 mm fins', 'fins': _FINS},
                         {'name': 'fan 2.6 m/s, 8 mm fins', 'fins': _FINS, 'air_m_s': 2.6}],
                assumed='winding limit 100 C (magnet and enamel limits are not stated by the source), 40 C ambient, '
                        '0.5 mm sheet (as the M400-50A curve), solid rotor shell at the conductivity of 1010 steel '
                        '(engines.bh_curves), epoxy-potted winding, 0.2 mm epoxy liner, 0.1 mm epoxy stator bond, tooth width 0.45 of the '
                        'slot pitch, fins 15 x 1.5 mm at 8 mm pitch with the axis vertical (not part of the '
                        'published unit)')

#: the gearbox and the position sensing of each unit, as their own rows (mdg-0)
SEED_GEARBOXES = [
    dict(name='gbx-yh-jm1', display_name='YH-JM1 gearbox, one planetary stage 8:1',
         stages_json=json.dumps([dict(
             kind='planetary', configuration='ring-fixed', sun_teeth=12, planet_teeth=36, ring_teeth=84, planets=3,
             module_mm=0.5, sun_shift=0.38, planet_shift=-0.38, ring_shift=0.38, face_width_mm=5.0,
             tooth_profiles=JM1_STAGE_1,
             material='45 steel, hardened; profile-modified; wire-EDM cut to the drawing',
             basis='%s: tooth counts, module 0.5, profile shifts +0.38 / -0.38 / +0.38, face 5 +/-0.02; three planets '
                   '= three identical 943 mm3 solids in the kit assembly STEP' % _JM1_GEAR_DRAWINGS)]),
         source_json=json.dumps(SOURCE), is_prior=True, provenance_id='mdg-0'),
    dict(name='gbx-yh-jm2', display_name='YH-JM2 gearbox, two planetary stages 240/7',
         stages_json=json.dumps([
             dict(kind='planetary', configuration='ring-fixed', sun_teeth=14, planet_teeth=16, ring_teeth=46,
                  planets=3, module_mm=0.5, face_width_mm=5.0, material=None, tooth_profiles=JM2_STAGE_1,
                  basis='mechanical/JM2/gears file names (teeth x module) and README; three planets = three identical '
                        'solids in the assembly STEP; face 5 mm measured from the gear STEPs; material not stated'),
             dict(kind='planetary', configuration='ring-fixed', sun_teeth=15, planet_teeth=45, ring_teeth=105,
                  planets=3, module_mm=0.6, face_width_mm=9.0, material=None, tooth_profiles=JM2_STAGE_2,
                  basis='as stage 1; face = the narrowest member (planet 9, ring 9.5, sun 10 mm); the product 4.2857 x 8 = 240/7 matches CFG_GEAR_RATIO')]),
         source_json=json.dumps(SOURCE), is_prior=True, provenance_id='mdg-0'),
]
SEED_ENCODERS = [
    dict(name='enc-yh-jm1', display_name='YH-JM1 position sensing, two sensors on a 30 / 31 vernier',
         sensing_json=json.dumps(dict(
             sensors='2 x MT6701 magnetic angle sensors', vernier_teeth=[30, 31], gear_material='POM',
             magnet='5 x 2 mm diametral disc per encoder',
             basis='README: 30/31-tooth vernier, 31 motor turns, 3.875 output turns span; mechanical/JM1/bom/README.md '
                   'POM encoder gears')),
         source_json=json.dumps(SOURCE), is_prior=True, provenance_id='mdg-0'),
    dict(name='enc-yh-jm2', display_name='YH-JM2 position sensing, two sensors on a 30 / 31 vernier',
         sensing_json=json.dumps(dict(
             sensors='2 x KTH7812', vernier_teeth=[30, 31], vernier_module_mm=0.5,
             basis='README: +/-0.452 output turns (+/-162.75 deg) span; gear files 30 x 0.5 / 31 x 0.5')),
         source_json=json.dumps(SOURCE), is_prior=True, provenance_id='mdg-0'),
]

SEED_DRIVE_UNITS = [
    dict(name='mdu-yh-jm1', display_name='YH-JM1 joint actuator (YHorizon-JM), reference drive unit',
         description='Frameless WK4310H outer-rotor PM motor driving one 8:1 planetary stage (ring fixed, three '
                     'planets), dual magnetic encoders on a 30 / 31 tooth vernier for absolute output position at '
                     'power-up, FOC driver on CAN. 58 x 58 mm, 360 g.',
         motor_design_ref='spm-yh-wk4310h-ref',
         gearbox_ref='gbx-yh-jm1', encoder_ref='enc-yh-jm1', request_ref='mdr-yh-jm1-own-duty',
         electronics_json=json.dumps(dict(
             mcu='GD32F303CCT6, 112 MHz', gate_driver='FD6288', power_switches='6 x HSBB6066 (60 V abs max)',
             bus='Classic CAN 2.0 1 Mbps, Motor CAN Protocol V1.0', supply_v=24.0,
             current_loop='20 kHz dq PI, 350 Hz default bandwidth; I_max 3.2 A short-term, 1.7 A derated (I2t)',
             basis='README (current actuator, current loop); hardware/JM1/BOM_YH-JM1.xlsx not read')),
         envelope_json=json.dumps({'diameter_mm': 58.0, 'length_mm': 58.0, 'mass_g': 360.0, 'basis': 'README table'}),
         materials_json=json.dumps(_MATERIALS_COMMON + [
             {'part': 'structural parts (7 CNC)', 'material': '6061 aluminium (rear shell may be printed)',
              'stated_by_source': True, 'sourcing': 'abundant elements (Al, Mg, Si)'},
             {'part': 'sun / planets / ring', 'material': '45 steel, hardened', 'stated_by_source': True,
              'sourcing': 'abundant elements (Fe, C, Mn)'},
             {'part': 'encoder gears', 'material': 'POM', 'stated_by_source': True, 'sourcing': 'polymer'},
             {'part': 'bearings', 'material': '6707VV, 6704ZZ, 2 x 6701ZZ, 4 x 603ZZ, 4x7x2 flanged',
              'stated_by_source': True, 'sourcing': 'bought standard parts'}]),
         measured_json=json.dumps([
             {'what': 'output torque, load run', 'value': '5 N m for over five minutes', 'conditions': '32 V, weight '
              'plates on a lever arm', 'kind': 'measured', 'source': 'README'},
             {'what': 'repeatability', 'value': '5 arcmin (~0.0833 deg)', 'kind': 'measured', 'source': 'README'},
             {'what': 'current-loop step, d axis +/-0.28 A', 'value': '0.34 ms 10-90 % rise, 8.2 % overshoot at '
              '425 Hz; 0.92 ms at 350 Hz', 'kind': 'measured', 'source': 'README bench results (firmware 1.5)'},
             {'what': 'output torque at 48 V', 'value': '6-8 N m bucket-load; peak above 10 N m', 'kind': 'estimate',
              'source': 'README: stated as estimates, not measured'}]),
         thermal_json=json.dumps(dict(_THERMAL, case_d_mm=58.0, case_l_mm=58.0,
                                      short_run={'output_torque_nm': 5.0, 'seconds': 300.0,
                                                 'source': 'README load run, 32 V'})),
         source_json=json.dumps(SOURCE), is_reference_only=True, is_prior=True, provenance_id=PROV,
         notes='Robot-arm and control-bus use of this unit: isle (hand-off 2026-12-27).'),
    dict(name='mdu-yh-jm2', display_name='YH-JM2 joint actuator, 80 series (YHorizon-JM), reference drive unit',
         description='Frameless WK5515H outer-rotor PM motor driving two planetary stages, 240/7 (~34.3:1), dual '
                     'KTH7812 encoders on a 30 / 31 tooth vernier.',
         motor_design_ref='spm-yh-wk5515h-ref',
         gearbox_ref='gbx-yh-jm2', encoder_ref='enc-yh-jm2', request_ref='mdr-yh-jm2-own-duty',
         electronics_json=json.dumps(dict(
             mcu='GD32F303, 8 MHz crystal', bus='Classic CAN 2.0 1 Mbps', supply_v=24.0,
             current_loop='300 Hz default bandwidth; I_max = min(2 x rated, 20 A) with I2t derating',
             basis='README; hardware/JM2 BOM not read')),
         envelope_json=json.dumps({'diameter_mm': None, 'length_mm': None, 'mass_g': None,
                                   'basis': 'not stated; the assembly STEP bounds 80 x 78 x 81 mm'}),
         materials_json=json.dumps(_MATERIALS_COMMON + [
             {'part': 'structural parts (12)', 'material': 'not stated', 'stated_by_source': False,
              'sourcing': 'unknown'},
             {'part': 'gears (8)', 'material': 'not stated', 'stated_by_source': False, 'sourcing': 'unknown'}]),
         measured_json=json.dumps([]), source_json=json.dumps(SOURCE),
         thermal_json=json.dumps(dict(_THERMAL, case_d_mm=78.0, case_l_mm=81.4)),   # assembly STEP bounds
         is_reference_only=True, is_prior=True, provenance_id=PROV, notes='Robot-arm and control-bus use of this unit: isle (hand-off 2026-12-27).'),
]

# ---------------------------------------------------------------- variant axes (MotorVariantAxis rows)

_TOP = json.dumps(['radial-outer-rotor-spm'])


def _opt(value, label, patch, availability, basis='', notes=''):
    return dict(value=value, label=label, patch=patch, availability=availability, basis=basis, notes=notes)


_MAG_AVAIL = 'availability from the magnet row: reference-only / buyable / our own make route'
SEED_SPM_VARIANT_AXES = [
    dict(name='spm-magnet', display_name='Rotor magnet material (same geometry)', axis_key='magnet',
         topologies_json=_TOP, default_option='ndfeb', options_json=json.dumps([
             _opt('ndfeb', 'NdFeB (reference only)', {'magnet': 'opt-ndfeb'}, 'commercial', _MAG_AVAIL,
                  'D-orl-22: rare -> commercial + recycled only; the as-built reference'),
             _opt('sintered-hexaferrite', 'sintered hexaferrite', {'magnet': 'opt-sintered-hexaferrite'}, 'commercial',
                  _MAG_AVAIL, 'buyable now; our kiln-sinter rung once powder lands (the row notes); thin sintered '
                  'segments are brittle'),
             _opt('srfe12o19', 'SrFe12O19 (strontium hexaferrite)', {'magnet': 'opt-srfe12o19'}, 'unknown', _MAG_AVAIL),
             _opt('bafe12o19', 'BaFe12O19 (barium hexaferrite)', {'magnet': 'opt-bafe12o19'}, 'unknown', _MAG_AVAIL),
             _opt('bonded-hexaferrite-geopolymer', 'geopolymer-bonded hexaferrite',
                  {'magnet': 'opt-bonded-hexaferrite-geopolymer'}, 'open-make', _MAG_AVAIL),
             _opt('sfo-bonded-aligned', 'bonded aligned SrFe12O19', {'magnet': 'opt-sfo-bonded-aligned'}, 'unknown',
                  _MAG_AVAIL),
             _opt('mnal-tau', 'MnAl tau phase', {'magnet': 'opt-mnal-tau'}, 'unknown', _MAG_AVAIL),
             _opt('alnico', 'AlNiCo', {'magnet': 'opt-alnico'}, 'unknown', _MAG_AVAIL, 'low coercivity: demag check'),
             _opt('fe16n2-sps', "alpha''-Fe16N2 SPS bulk (isotropic, measured)", {'magnet': 'opt-fe16n2-sps-bulk'},
                  'unknown', _MAG_AVAIL),
         ])),
    dict(name='spm-magnet-thickness', display_name='Magnet thickness (outer rotor grows outward, stator unchanged)',
         axis_key='hm', topologies_json=_TOP, default_option='x1', options_json=json.dumps([
             _opt('x1', 'as built', {}, 'open-make', 'the reference geometry'),
             _opt('x2', 'twice as thick', {'magnet_thickness_mm': {'x': 2}}, 'open-make',
                  'rotor OD grows by 2 x the added thickness'),
             _opt('x3', 'three times as thick', {'magnet_thickness_mm': {'x': 3}}, 'open-make',
                  'rotor OD grows by 2 x the added thickness'),
         ])),
    dict(name='spm-conductor', display_name='Winding conductor (same slot copper area and turns)', axis_key='cond',
         topologies_json=_TOP, default_option='copper', options_json=json.dumps([
             _opt('copper', 'copper magnet wire', {'conductor': 'opt-copper-magnet-wire'}, 'commercial',
                  'the assumed as-built conductor'),
             _opt('aluminium', 'aluminium magnet wire', {'conductor': 'opt-aluminum-wire'}, 'commercial',
                  'abundant; R x 1.64, rated current / 1.28 at equal copper loss'),
         ])),
]
_FE = {'magnet': 'opt-sintered-hexaferrite'}
_STAGE_333 = {'sun_teeth': 18, 'ring_teeth': 42, 'planets': 3}
#: routes to win back the torque an abundant ferrite magnet gives up (mdu-5): evaluated by motors-spm-ferrite-routes in
#: the 2-D field, NOT part of the analytic sweep (its own topology tag keeps it out)
SEED_SPM_VARIANT_AXES.append(dict(
    name='spm-ferrite-route', display_name='Ferrite routes toward the as-built torque', axis_key='ferrite-route',
    topologies_json=json.dumps(['radial-outer-rotor-spm-field']), default_option='swap', options_json=json.dumps([
        _opt('swap', 'ferrite, nothing else changed', dict(_FE), 'commercial'),
        _opt('slim-teeth', 'narrower teeth, more copper', dict(_FE, tooth_width_frac=0.2), 'commercial',
             'ferrite leaves the steel far from saturation'),
        _opt('slim-thick', 'narrower teeth, magnets three times as thick',
             dict(_FE, tooth_width_frac=0.2, magnet_thickness_x=3), 'commercial'),
        _opt('slim-thick-long', 'the same, twice the stack', dict(_FE, tooth_width_frac=0.2, magnet_thickness_x=3,
                                                                  stack_x=2), 'commercial'),
        _opt('geared', 'narrower teeth and an extra 3.33:1 planetary stage',
             dict(_FE, tooth_width_frac=0.2, extra_stage=_STAGE_333), 'commercial'),
        _opt('spoke-6', 'flux-concentrating rotor, 6 mm magnets',
             dict(_FE, spoke={'radial_mm': 6.0, 'magnet_frac': 0.35}), 'commercial',
             'tangential magnets between steel poles, no steel shell outside them'),
        _opt('spoke-10', 'flux-concentrating rotor, 10 mm magnets',
             dict(_FE, spoke={'radial_mm': 10.0, 'magnet_frac': 0.35}), 'commercial'),
        _opt('spoke-10-long', 'flux-concentrating rotor, 10 mm magnets, 1.5 times the stack',
             dict(_FE, spoke={'radial_mm': 10.0, 'magnet_frac': 0.35}, stack_x=1.5), 'commercial'),
    ])))
#: the space motors-spm-shape-search looks in (mdu-7): ranges are KNOBS, each with why it ends where it does; its own
#: topology tag keeps it out of the analytic sweep
SEED_SPM_VARIANT_AXES.append(dict(
    name='spm-shape-space', display_name='Shape space inside the as-built envelope', axis_key='shape-space',
    topologies_json=json.dumps(['radial-outer-rotor-spm-search']), default_option='', options_json=json.dumps([
        _opt('slots_pole_pairs', 'slots, pole pairs', {'choices': [[24, 14], [24, 10], [36, 21], [36, 15]]}, 'open-make',
             'tooth-wound three-phase pairs of winding factor 0.933 that repeat at least every half turn'),
        _opt('rotor', 'magnets on the surface, or between steel poles', {'choices': ['surface', 'spoke']}, 'open-make'),
        _opt('extra_stage', 'extra planetary stage: none, or sun and ring teeth',
             {'choices': [None, [18, 42], [18, 54], [15, 57]]}, 'open-make', 'buildable with three planets: 3.33, 4, 4.8'),
        _opt('magnet_mm', 'surface magnet thickness', {'low': 1.0, 'high': 5.0}, 'open-make',
             'thinner is fragile; thicker eats the stator'),
        _opt('magnet_arc', 'surface magnet width / pole pitch', {'low': 0.6, 'high': 0.98}, 'open-make'),
        _opt('back_iron_mm', 'rotor shell', {'low': 0.6, 'high': 2.5}, 'open-make'),
        _opt('spoke_depth_mm', 'radial depth of the between-pole magnets', {'low': 3.0, 'high': 8.0}, 'open-make'),
        _opt('spoke_magnet_frac', 'between-pole magnet width / pole pitch', {'low': 0.25, 'high': 0.6}, 'open-make'),
        _opt('yoke_mm', 'stator yoke', {'low': 0.8, 'high': 4.0}, 'open-make'),
        _opt('shoe_mm', 'tooth tip', {'low': 0.4, 'high': 1.5}, 'open-make'),
        _opt('tooth_width_frac', 'tooth width / slot pitch', {'low': 0.15, 'high': 0.6}, 'open-make',
             'under about 0.8 mm a stamped tooth is fragile'),
        _opt('stage_efficiency', 'efficiency charged for the extra stage', {'value': 0.974}, 'open-make',
             'the JM1 stage at peak load (motors-drive-unit-card), tooth sliding only'),
        _opt('demag_share', 'magnet area allowed past coercivity', {'max': 0.01}, 'open-make',
             'sharp-corner singularities always give a little'),
    ])))
for _a in SEED_SPM_VARIANT_AXES:
    _a.update(is_prior=True, provenance_id=PROV, description=_a['display_name'] + ' (arc mdu)')

SPM_ANALYSES = [
    ('motors-spm-card', 'motors.custom.spm_radial:spm_card',
     {'design': "a MotorDesignDefinition of topology 'radial-outer-rotor-spm' (default spm-yh-wk5515h-ref)"},
     'Radial surface-PM motor card: Carter-corrected gap field from the magnet row, star-of-slots winding factor, '
     'torque constant (turns back-solved from the as-built K_t when the source states none), resistance and rated '
     'current by conductor, voltage-limited speed, a demagnetisation estimate at peak current. MODEL, NOT MEASURED.'),
    ('motors-spm-variants', 'motors.custom.spm_radial:spm_variants',
     {'design': 'base radial-outer-rotor-spm design (default spm-yh-wk5515h-ref)',
      'axes': 'comma list of axis keys (magnet, hm, cond; default all)'},
     'Every combination of the SPM variant axes (magnet material, magnet thickness, conductor) on a base design, each '
     'kept with its status (ok / bound / refused / unknown) and its sourcing: the non-abundant reference beside its '
     'abundant substitutes, never dropped.'),
    ('motors-spm-field-check', 'motors.custom.spm_fem:field_check',
     {'design': 'radial-outer-rotor-spm design with a fem_section (default spm-yh-wk5515h-ref)',
      'magnets': 'comma list of MagneticMaterialOption names (default NdFeB and sintered hexaferrite)',
      'thickness': 'magnet thickness multipliers (default 1,3)',
      'tooth_width_fracs': 'tooth body width / slot pitch values to sweep (default 0.45,0.35,0.55)',
      'load': "'yes' (default) also solves torque at the peak current for the first tooth width"},
     '2-D saturating field check of the surface-PM card: torque-constant ratios between magnets with real steel '
     'curves beside the analytic ratios, over a range of tooth widths (the published models do not show it). MODEL.'),
    ('motors-spm-ferrite-routes', 'motors.custom.spm_fem:ferrite_routes',
     {'design': 'radial-outer-rotor-spm design with a fem_section (default spm-yh-wk4310h-ref)',
      'routes': 'comma list of spm-ferrite-route options (default all)',
      'load': "'yes' (default) adds the saturated torque ratio and the demagnetised share at the peak current"},
     'Ways for a ferrite motor to reach the as-built magnet\'s torque at equal copper heat: slimmer teeth, thicker '
     'magnets, a longer stack, a flux-concentrating rotor, an extra gear stage. MODEL.'),
    ('motors-spm-speed-check', 'motors.custom.spm_iron:speed_check',
     {'unit': 'MechanicalDriveUnitDefinition (default mdu-yh-jm1)',
      'routes': 'comma list of spm-ferrite-route options (default swap,slim-teeth,geared)',
      'speeds_x': 'multiples of the rated output speed (default 1)', 'cooling': 'a cooling case name of the unit',
      'bound': "steel loss 'high' (default) or 'low'"},
     'Continuous output torque of the as-built motor and of ferrite routes at the SAME output speed, steel loss '
     'included, with the turns and driver current that speed needs. MODEL.'),
    ('motors-spm-shape-search', 'motors.custom.spm_search:search',
     {'unit': 'MechanicalDriveUnitDefinition (default mdu-yh-jm1)', 'magnet': 'MagneticMaterialOption name',
      'extra_stage': 'any (default) or none', 'n_start': 'spread points', 'n_refine': 'points around the best',
      'seed': 'random seed'},
     'Re-shape a drive unit motor for one magnet inside the as-built envelope and score its continuous output torque '
     'at the as-built output speed; every point kept. MODEL.'),
    ('motors-drive-unit-thermal', 'motors.custom.spm_thermal:thermal_card',
     {'unit': 'MechanicalDriveUnitDefinition with a thermal_json (default mdu-yh-jm1)',
      'motor_design': 'swap in a variant radial-outer-rotor-spm design (same envelope)',
      'limit_c': 'winding hot-spot limit override, C', 'ambient_c': 'ambient override, C',
      'potting': 'winding matrix override (axf_thermal material, e.g. air, epoxy, alumina-epoxy-31)'},
     'Continuous current and torque of a drive unit where the winding hot spot meets its limit, for each cooling case '
     'in the row (bare case, fins, fins and fan), beside the firmware rating. MODEL.'),
    ('motors-drive-unit-card', 'motors.custom.spm_radial:drive_unit_card',
     {'unit': 'MechanicalDriveUnitDefinition (default mdu-yh-jm1)',
      'motor_design': 'swap in a variant radial-outer-rotor-spm design (same envelope)',
      'gear_material': 'GearRatingBasis the teeth are rated against (default grb-medium-carbon-steel-proxy)',
      'lubricant': 'GearRatingBasis of the lubricant (default grb-lube-50cp)'},
     'Mechanical drive unit card: the motor card through the planetary stages (ratio, build rules, planet clearance), '
     'output torque and speed (ideal, and after tooth sliding loss), tooth bending and contact stress at rated and '
     'peak motor torque (gears.custom.gear_strength), the vernier encoder\'s absolute span, published test results beside '
     'the model.'),
]
