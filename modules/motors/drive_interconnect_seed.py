"""
@module motors.drive_interconnect_seed

Arc mdg (mdg-0, Dustin 2026-12-27): what couples a motor, a gearbox and an encoder into one mechanical drive, as rows:
the kinds of interconnect, how YH-JM1 and YH-JM2 make each one, and each unit's own duty as a request. The analysis
motors-drive-couplings evaluates them.
"""
import json
import math

from motors.spm_radial_seed import SEED_SPM_DESIGNS, SOURCE

PROV = 'mdg-0'


def _kind(name, display, a, b, carries, rule, missing, text):
    return dict(name=name, display_name=display, side_a=a, side_b=b, rule=rule, description=text,
                carries_json=json.dumps([dict(zip(('quantity', 'unit', 'given_by', 'needed_by'), c)) for c in carries]),
                not_modelled_json=json.dumps(missing), is_prior=True, provenance_id=PROV)


SEED_INTERCONNECT_KINDS = [
    _kind('mdi-shaft-motor-gearbox', 'Motor shaft into the first gear', 'motor', 'gearbox',
          [('torque', 'N m', 'motor', 'gearbox'), ('speed', 'rad/s', 'motor', 'gearbox'),
           ('bending margin', '1', 'gearbox', 'load')], 'shaft-torque',
          ['rotor and gear inertia', 'shaft and pin strength', 'planet load sharing (taken as perfect)'],
          'The motor torque each duty point needs, tooth loss included, and the tooth bending margin it leaves.'),
    _kind('mdi-shaft-motor-encoder', 'Motor shaft to the angle sensors', 'motor', 'encoder',
          [('speed', 'rad/s', 'motor', 'encoder'), ('runout', 'mm', 'motor', 'encoder'),
           ('stray field', 'T', 'motor', 'encoder')], 'shaft-sensor',
          ['runout', 'stray field of the motor at the sensor'],
          'The sensor turns at motor speed, so an extra gear ratio raises it.'),
    _kind('mdi-ratio-gearbox-encoder', 'Gear ratio to the absolute range', 'gearbox', 'encoder',
          [('ratio', '1', 'gearbox', 'encoder'), ('absolute range at the output', 'turns', 'encoder', 'load')],
          'ratio-span', ['resolution and error at the output', 'backlash'],
          'Both sensors sit on the motor side: every step of ratio divides the absolute range at the output.'),
    _kind('mdi-heat-motor-case', 'Heat of motor, gears and driver into one case', 'motor', 'case',
          [('copper loss', 'W', 'motor', 'case'), ('tooth loss', 'W', 'gearbox', 'case'),
           ('driver loss', 'W', 'driver', 'case')], 'heat',
          ['steel loss (motors-spm-speed-check holds it)', 'gear and driver heat into the case', 'mounting as a heat sink'],
          'The hot-spot limit sets the continuous torque through the shared case.'),
    _kind('mdi-envelope-parts-case', 'Diameter shared, lengths added', 'case', 'load',
          [('diameter', 'mm', 'motor', 'case'), ('length', 'mm', 'gearbox', 'case'), ('mass', 'g', 'case', 'load')],
          'envelope', ['length of each part along the axis'],
          'The finished unit against the asked envelope, and the rotor against the case.'),
    _kind('mdi-electrical-driver-motor', 'Driver to the winding', 'driver', 'motor',
          [('phase current', 'A peak', 'driver', 'motor'), ('voltage', 'V', 'driver', 'motor'),
           ('electrical frequency', 'Hz', 'motor', 'driver')], 'electrical',
          ['current loop bandwidth', 'winding resistance at temperature'],
          'The current each duty point needs against the driver limit, and the speed the bus voltage still reaches at it.'),
    _kind('mdi-structure-bearings', 'Bearings and torque reaction', 'case', 'load',
          [('radial and axial load', 'N', 'load', 'case'), ('torque reaction', 'N m', 'gearbox', 'case')], '',
          ['everything: no bearing or housing load is held'], 'Named so it is never forgotten; no rule yet.'),
]

_RM, _BOM = 'README.en.md', 'mechanical/JM1/bom/README.md'
_ARR = {
    'mdu-yh-jm1': {
        'mdi-shaft-motor-gearbox': ('the sun gear is pinned to the rotor (3 x 30 mm pin, one piece in the kit) and drives '
                                    'three planets in a fixed ring; the carrier, on three pins, is the output',
                                    _RM + ' (internals table); ' + _BOM),
        'mdi-shaft-motor-encoder': ('one sensor reads the motor shaft, which carries the central 30-tooth gear; the other '
                                    'reads the 31-tooth gear beside it', _RM + ' (vernier section); ' + _BOM),
        'mdi-ratio-gearbox-encoder': ('both sensors are on the motor side; the output has no sensor. The vernier is read '
                                      'at power-up only, then the motor sensor counts', _RM + ' (vernier section)'),
        'mdi-heat-motor-case': ('stator bonded into the 58 mm case', 'ASSUMED in thermal_json; not stated by the source'),
        'mdi-envelope-parts-case': ('motor, gearbox and sensors in one 58 x 58 mm case', _RM + ' (table)'),
        'mdi-electrical-driver-motor': ('driver board of the unit, three phases, current control at 20 kHz',
                                        _RM + ' (current loop)'),
        'mdi-structure-bearings': ('rotor and gearbox located by 2 mm dowel pins; bearings 6707VV, 6704ZZ, 2 x 6701ZZ, '
                                   '4 x 603ZZ', _BOM)},
    'mdu-yh-jm2': {
        'mdi-shaft-motor-gearbox': ('two planetary stages in series, 14-tooth sun first; how the sun is fixed to the rotor '
                                    'is not stated', 'mechanical/JM2/README.md (file list)'),
        'mdi-shaft-motor-encoder': ('one sensor reads the motor shaft, the other the second gear of a 30 / 31 pair',
                                    _RM + ' (vernier section)'),
        'mdi-ratio-gearbox-encoder': ('both sensors are on the motor side; the output has no sensor. The vernier is read '
                                      'at power-up only, then the motor sensor counts', _RM + ' (vernier section)'),
        'mdi-heat-motor-case': ('stator bonded into the case', 'ASSUMED in thermal_json; not stated by the source'),
        'mdi-envelope-parts-case': ('motor, two stages and sensors in one case', 'assembly STEP'),
        'mdi-electrical-driver-motor': ('driver board of the unit, three phases, current control at 20 kHz',
                                        _RM + ' (current loop)'),
        'mdi-structure-bearings': ('', 'not read')}}
SEED_INTERCONNECTS = [
    dict(name='%s/%s' % (u, k), display_name='%s of %s' % (next(
        r['display_name'] for r in SEED_INTERCONNECT_KINDS if r['name'] == k), u), unit_ref=u, kind_ref=k,
         arrangement=a, basis=b, interface_ref='', is_prior=True, provenance_id=PROV)
    for u, ks in _ARR.items() for k, (a, b) in ks.items()]


def _rated(design, ratio):
    e = json.loads(next(d for d in SEED_SPM_DESIGNS if d['name'] == design)['params_json'])['electrical']
    return dict(point='firmware rating', output_torque_nm=e['rated_a_peak'] * e['kt_nm_a_peak'] * ratio,
                output_speed_rad_s=e['rated_rad_s'] / ratio, seconds=None,
                basis='firmware rated current x stated K_t x ratio, and rated motor speed / ratio; ideal gearing. The '
                      'source does not say this current is continuous')


_LIMITS = json.dumps({'min_bending_margin': 1.0,
                      'basis': 'KNOB: 1.0 is the fatigue limit itself with no reserve and planets sharing perfectly'})
_SUPPLY = json.dumps({'bus_v': 24.0, 'basis': '24 V kit supply'})

_NOT_JOINED = ('its own model answers in its own shape (cards, campaigns); it does not yet answer as the motor engine '
               'asks (open_motor: one shape, card and field detail, ask at an operating point)')
_CARD_MODEL = 'motors.custom.motor_engine_card:open_motor'
#: what a kind joined through its own card does not answer yet
_CARD_GAPS = ('peak torque and current',
              'the case and cooling of a drive unit (the card uses its own heat path)', 'a free winding',
              'shape parameter rows')


def _card(ref, **kwargs):
    return {'card_ref': {'default': ref, 'kwargs': kwargs,
                         'meaning': 'the own model\'s card function, read by motors.custom.motor_engine_card',
                         'basis': 'the model that already exists for this kind'}}


def _drive(drive_ref, gates_ref, card, **fixed_from):
    """the knobs of a kind that also answers at detail drive (the campaign's step-by-step drive simulation)"""
    return dict(card, drive_ref={'default': drive_ref, 'meaning': 'the campaign function run at each speed',
                                 'basis': 'the drive simulation that already exists for this kind'},
                gates_ref={'default': gates_ref, 'meaning': 'the campaign gates and derived values of a design',
                           'basis': 'as drive_ref'},
                drive_speeds_rpm={'default': [300.0, 600.0, 1000.0, 1500.0, 2000.0, 3000.0, 4000.0, 5400.0],
                                  'meaning': 'speeds the drive simulation is asked at, one run each',
                                  'basis': 'KNOB: the corner speeds of the four srx-6 purposes (300, 600, 1500, 3000, '
                                           '5400) with points between; the top stays under the 0.5 mm sheet eddy '
                                           'edge (5772 rpm)'},
                drive_fixed_from={'default': {k: 'experiment_optimization.motor_campaign_seed:' + v
                                              for k, v in fixed_from.items()},
                                  'meaning': 'simulation settings taken from the seeded campaign constants when the '
                                             'design row fixes none (grid, commutation angle search)',
                                  'basis': 'the settings the srx-6 finalist replays ran with'},
                drive_ambient_c={'default': 40.0, 'meaning': 'ambient when the campaign design fixes none',
                                 'basis': 'KNOB: the hot corner of the srx-6 searches'})

_SPM_PARAMS = {
    'slots': 'stator slots', 'pole_pairs': 'rotor pole pairs', 'stator_tip_radius_mm': 'stator radius at the gap',
    'gap_mm': 'air gap', 'magnet_thickness_mm': 'magnet thickness, radial', 'magnet_width_mm': 'magnet width',
    'active_length_mm': 'stack length', 'rotor_back_iron_mm': 'rotor shell thickness behind the magnets',
    'fem_section': 'bore, yoke and shoe radii and the sheet curve of the stator section',
    'magnet': 'MagneticMaterialOption of the magnets', 'conductor': 'MagneticMaterialOption of the winding',
    'stator_tooth_generator': 'MechanicalStatorToothGenerator of the teeth (blank = the default one)',
    'electrical': 'what the source states: torque constant, resistance, inductance, currents, bus'}


def _mmg(topology, label, kind, own, status, model='', params=None, teeth=(), details=(), gaps=(), source=''):
    return dict(name='mmg-' + topology, label=label, topology=topology, motor_kind=kind, model_ref=model,
                own_model=own, parameters_json=json.dumps(params or {}),
                stator_tooth_generators_json=json.dumps(list(teeth)), details_json=json.dumps(list(details)),
                status=status, source=source, gaps_json=json.dumps(list(gaps)),
                basis=('MODEL behind the motor engine.' if model != _CARD_MODEL else
                       'MODEL behind the motor engine at card detail, through its own card.')
                if status == 'built' else _NOT_JOINED, provenance_id=PROV)


#: the kinds of motor: the motor engine looks a design's topology up here
SEED_MOTOR_GENERATORS = [
    _mmg('radial-outer-rotor-spm', 'Radial flux, outer rotor, surface magnets', 'permanent-magnet',
         'motors.custom.spm_radial', 'built', 'motors.custom.motor_engine_spm:open_motor', _SPM_PARAMS,
         ('mst-parallel-shoe', 'mst-straight-open'), ('card', 'field'),
         ('magnet eddy loss', 'cogging', 'field weakening', 'uneven phase heat at standstill', 'heat into the mounting'),
         'YHorizon-JM1 and JM2 motors (CERN-OHL-S-2.0) as reference designs'),
    _mmg('axial-dual-rotor-coreless', 'Axial flux, two rotors, coreless stator', 'permanent-magnet',
         'motors.custom.axial_flux', 'built', _CARD_MODEL, _card('motors.custom.axial_flux:pm_card'), (), ('card',),
         _CARD_GAPS, 'our own design rows (axf-*)'),
    _mmg('axial-dual-stator', 'Axial flux switched reluctance, two stators', 'switched-reluctance',
         'motors.custom.axf_srm', 'built', _CARD_MODEL, _drive('motors.custom.campaign_srm:refine', 'motors.custom.campaign_srm:gates', _card('motors.custom.axf_srm:srm_card'),
                angle_search='ANGLE_SEARCH'), (), ('card', 'drive'),
         _CARD_GAPS, 'our own design rows (axf-srm-*)'),
    _mmg('radial-dual-salient', 'Radial flux switched reluctance', 'switched-reluctance', 'motors.custom.rsrm',
         'built', _CARD_MODEL, _drive('motors.custom.campaign_rsrm:refine', 'motors.custom.campaign_rsrm:gates', _card('motors.custom.rsrm:rsrm_card', write='no'),
                angle_search='ANGLE_SEARCH'), (), ('card', 'drive'), _CARD_GAPS,
         'our own design rows (rsrm-*)'),
    _mmg('radial-dspm', 'Radial flux doubly salient with stator magnets', 'hybrid', 'motors.custom.dspm', 'built',
         _CARD_MODEL, _drive('motors.custom.campaign_dspm:drive_screen', 'motors.custom.campaign_dspm:gates', _card('motors.custom.dspm:dspm_card'),
                drive_sim='DRIVE_SIM', angle_search_hybrid='HYBRID_ANGLE_SEARCH'), (), ('card', 'drive'), _CARD_GAPS,
         'our own design rows (dspm-*)'),
    _mmg('axial-dspm', 'Axial flux doubly salient with stator magnets', 'hybrid', 'motors.custom.dspm_axial',
         'built', _CARD_MODEL, _drive('motors.custom.campaign_dspm:drive_screen', 'motors.custom.campaign_dspm:gates', _card('motors.custom.dspm:dspm_card'),
                drive_sim='DRIVE_SIM', angle_search_hybrid='HYBRID_ANGLE_SEARCH'), (), ('card', 'drive'), _CARD_GAPS,
         'our own design rows (dspm-axial-*)'),
]

#: the shapes of stator tooth: a design names one (stator_tooth_generator), blank = the default row
SEED_STATOR_TOOTH_GENERATORS = [
    dict(name='mst-parallel-shoe', label='Parallel-sided tooth with a shoe at the gap', tooth_kind='parallel-shoe',
         applies_to_json=json.dumps(['radial-outer-rotor-spm']), status='built', is_default=True,
         prepare_ref='motors.custom.spm_fem:tooth_prepare_parallel_shoe',
         regions_ref='motors.custom.spm_fem:tooth_regions_body_and_shoe',
         parameters_json=json.dumps(dict(
             tooth_width_frac=dict(default=None, meaning='tooth body width / slot pitch (fem_section)',
                                   basis='from the design, else the drive unit\'s heat path'),
             slot_opening_frac=dict(default=None, meaning='slot opening / slot pitch at the gap',
                                    basis='from the design: measured on the published stators'))),
         refuses='a design that states no slot opening',
         source='the YHorizon-JM stators: tooth body between yoke and shoe radius, shoe from there to the gap',
         gaps_json=json.dumps(['shoe drawn as a block: no taper, no tip radius']),
         basis='MODEL. Tooth body and shoe as two blocks in the unrolled section.', provenance_id=PROV),
    dict(name='mst-straight-open', label='Straight tooth, no shoe, open slot', tooth_kind='straight',
         applies_to_json=json.dumps(['radial-outer-rotor-spm']), status='built', is_default=False,
         prepare_ref='motors.custom.spm_fem:tooth_prepare_straight_open',
         regions_ref='motors.custom.spm_fem:tooth_regions_body_and_shoe',
         parameters_json=json.dumps(dict(
             tooth_width_frac=dict(default=None, meaning='tooth width / slot pitch, the same from yoke to gap',
                                   basis='from the design, else the drive unit\'s heat path'))),
         refuses='nothing; the slot opening is not a parameter: it is the whole slot',
         source='the same section with the shoe as wide as the tooth: a tooth a wound coil slides onto',
         gaps_json=json.dumps(['the coil still stops at the shoe radius: the room the missing shoe frees is not '
                               'given to the winding']),
         basis='MODEL. One block from yoke to gap; slot opening = 1 - tooth width.', provenance_id=PROV),
    dict(name='mst-tapered', label='Tapered tooth, parallel-sided slot', tooth_kind='tapered',
         applies_to_json=json.dumps(['radial-outer-rotor-spm']), status='not-built', is_default=False, prepare_ref='',
         regions_ref='', parameters_json='{}', refuses='everything: not built',
         source='',
         gaps_json=json.dumps(['the coil window, the steel mass, the analytic iron path and the heat path all take '
                               'the tooth as one width: each must take its shape from the generator first']),
         basis='A named seam, not built.', provenance_id=PROV),
]
SEED_DRIVE_REQUESTS = [
    dict(name='mdr-yh-jm1-own-duty', display_name='What YH-JM1 is published to do',
         description='The generator is judged by landing near JM1 when asked for this.',
         duty_json=json.dumps([
             _rated('spm-yh-wk4310h-ref', 8.0),
             dict(point='load run', output_torque_nm=5.0, output_speed_rad_s=None, seconds=300.0,
                  basis='README load run, over five minutes at 32 V; speed not stated')]),
         envelope_json=json.dumps({'diameter_mm': 58.0, 'length_mm': 58.0, 'mass_g': 360.0, 'basis': 'README table'}),
         supply_json=_SUPPLY, cooling='',
         position_json=json.dumps({'absolute_output_turns': 1.0, 'resolution_deg': None,
                                   'basis': 'KNOB: one full output turn, so the joint knows where it is at power-up; the '
                                            'unit gives 3.875'}),
         limits_json=_LIMITS, material_policy='reference-allowed', is_prior=True, provenance_id=PROV,
         notes=json.dumps(SOURCE)),
    dict(name='mdr-yh-jm2-own-duty', display_name='What YH-JM2 is published to do',
         description='JM2 torque is low confidence until its K_t is measured.',
         duty_json=json.dumps([_rated('spm-yh-wk5515h-ref', 240.0 / 7.0)]),
         envelope_json=json.dumps({'diameter_mm': None, 'length_mm': None, 'mass_g': None, 'basis': 'not stated'}),
         supply_json=_SUPPLY, cooling='',
         position_json=json.dumps({'absolute_output_turns': 0.904, 'resolution_deg': None,
                                   'basis': 'README +/-0.452 output turns: under one full turn'}),
         limits_json=_LIMITS, material_policy='reference-allowed', is_prior=True, provenance_id=PROV,
         notes=json.dumps(SOURCE)),
]

_OPENARM = ('OpenArm 2.0 (Enactic, Apache-2.0): website/docs/hardware/openarm-2.0/motor.mdx (rated and peak torque, rated '
            'speed, diameter, height, weight of the actuator each joint uses), general.mdx (peak payload: moved over 3 s '
            'and held 1 s), openarm_description joint_limits.yaml (joint ranges)')


def _openarm(key, joints, rated_nm, rated_rpm, peak_nm, d_mm, l_mm, g, turns, range_basis):
    return dict(name='mdr-openarm-' + key, display_name='OpenArm 2.0 %s (%s)' % (key.replace('-', ' '), joints),
                description='What the arm asks of the drive at this joint, read from the actuator it is built with: a '
                            'substitute is judged against the same numbers.',
                duty_json=json.dumps([
                    dict(point='rated', output_torque_nm=rated_nm, output_speed_rad_s=rated_rpm * 2 * math.pi / 60,
                         seconds=None, basis='rated torque at rated speed of the fitted actuator (motor.mdx), %g rpm'
                                             % rated_rpm),
                    dict(point='peak', output_torque_nm=peak_nm, output_speed_rad_s=None, seconds=4.0,
                         basis='peak torque of the fitted actuator (motor.mdx); 4 s from the peak payload definition '
                               '(3 s move, 1 s hold, general.mdx); speed not stated')]),
                envelope_json=json.dumps({'diameter_mm': d_mm, 'length_mm': l_mm, 'mass_g': g,
                                          'basis': 'the fitted actuator (motor.mdx)'}),
                supply_json=json.dumps({'bus_v': 24.0, 'basis': 'motor.mdx rated voltage'}), cooling='',
                position_json=json.dumps({'absolute_output_turns': turns, 'resolution_deg': None, 'basis': range_basis}),
                limits_json=_LIMITS, material_policy='reference-allowed', is_prior=True, provenance_id=PROV,
                notes=json.dumps({'source': _OPENARM, 'bus': 'CAN (motor.mdx control interface)'}))


#: the joints of an open arm as requests: what a substitute drive is checked against
SEED_DRIVE_REQUESTS += [
    _openarm('wrist-joint', 'joints 5, 6, 7', 3.0, 120.0, 7.0, 56.0, 46.0, 300.0, 0.5,
             'joint_limits.yaml: the widest of the three turns 3.1416 rad'),
    _openarm('elbow-joint', 'joints 3, 4', 9.0, 36.0, 27.0, 57.0, 53.3, 362.0, 0.5,
             'joint_limits.yaml: the wider of the two turns 3.1416 rad'),
    _openarm('shoulder-joint', 'joints 1, 2', 20.0, 100.0, 40.0, 98.0, 61.7, 896.0, 0.7778,
             'joint_limits.yaml: joint 1 turns 4.887 rad'),
]

#: the leaders of the srx-6 searches (one per kind, start S1, 24 V class) as design rows: the campaign's own design
#: choices and fixed conditions, which is what the drive simulation takes. SIMULATED designs, nothing built.
_LEADERS = json.loads(r'''[
 {
  "name": "srx6-srm-axial-torque-s1",
  "display_name": "Axial SRM 6/4, torque leader of the 24 V search",
  "topology": "axial-dual-stator",
  "motor_kind": "switched-reluctance",
  "design": {
   "radii": "wide",
   "teeth": "B",
   "steel": "m400-50a-0.5-radial-normal",
   "scale": 1.0,
   "former": "geopolymer-mk-fireclay",
   "potting": "epoxy-832ht",
   "wire_awg": 22
  },
  "fixed": {
   "bus_v": 24.0,
   "case_wall_mm": 6.0,
   "design_defaults": {
    "former": "geopolymer-mk-fireclay",
    "radii": "wide",
    "scale": 1.0,
    "steel": "m400-50a-0.5-radial-normal",
    "teeth": "A"
   },
   "driver_i_max_a": 3.0,
   "driver_phases": 3,
   "driver_topology": "asymmetric-half-bridge",
   "family": "mfam-hot-100",
   "h_w_m2k": 10.0,
   "load_torque_nm": 0.01,
   "max_case_od_mm": 100.0,
   "process": "smooth-contact-wound",
   "t_winding_max_c": 50.0,
   "wire_awg": 24
  },
  "score": 0.13390239375985913,
  "purpose": "srm-axial-torque",
  "adapter": "motors.custom.campaign_srm"
 },
 {
  "name": "srx6-srm-radial-speed-s1",
  "display_name": "Radial SRM 6/4, speed leader of the 24 V search",
  "topology": "radial-dual-salient",
  "motor_kind": "switched-reluctance",
  "design": {
   "envelope": "full",
   "teeth": "A",
   "steel": "mild-sheet-0.5-radial-normal",
   "scale": 1.0,
   "former": "geopolymer-mk-fireclay",
   "potting": "air",
   "split": 0.55,
   "wire_awg": 20
  },
  "fixed": {
   "ambient_c": 40.0,
   "bus_v": 24.0,
   "case_wall_mm": 6.0,
   "design_defaults": {
    "envelope": "full",
    "former": "geopolymer-mk-fireclay",
    "potting": "air",
    "scale": 1.0,
    "steel": "m400-50a-0.5-radial-normal",
    "teeth": "A"
   },
   "driver_i_max_a": 3.0,
   "driver_phases": 3,
   "driver_topology": "asymmetric-half-bridge",
   "family": "mfam-hot-100",
   "h_w_m2k": 10.0,
   "hybrid": false,
   "load_torque_nm": 0.01,
   "machine": "radial",
   "max_case_od_mm": 100.0,
   "process": "smooth-contact-wound",
   "supply_v": 21.6,
   "t_winding_max_c": 50.0,
   "wire_awg": 24
  },
  "score": 0.02381946097956412,
  "purpose": "srm-radial-speed",
  "adapter": "motors.custom.campaign_rsrm"
 },
 {
  "name": "srx6-dspm-axial-torque-s1",
  "display_name": "Axial hybrid 6/4, torque leader of the 24 V search",
  "topology": "axial-dspm",
  "motor_kind": "hybrid",
  "design": {
   "radii": "wide",
   "teeth": "B",
   "steel": "m400-50a-0.5-radial-normal",
   "scale": 1.0,
   "former": "geopolymer-mk-fireclay",
   "potting": "air",
   "magnet": "opt-sintered-hexaferrite",
   "magnet_mm": 6.0,
   "wire_awg": 22
  },
  "fixed": {
   "ambient_c": 40.0,
   "bus_v": 24.0,
   "case_wall_mm": 6.0,
   "design_defaults": {
    "former": "geopolymer-mk-fireclay",
    "magnet": "opt-sintered-hexaferrite",
    "potting": "air",
    "radii": "wide",
    "scale": 1.0,
    "steel": "m400-50a-0.5-radial-normal",
    "teeth": "A"
   },
   "driver_i_max_a": 3.0,
   "driver_phases": 3,
   "driver_topology": "asymmetric-half-bridge",
   "family": "mfam-hot-100",
   "h_w_m2k": 10.0,
   "load_torque_nm": 0.01,
   "machine": "axial",
   "max_case_od_mm": 100.0,
   "process": "smooth-contact-wound",
   "supply_v": 21.6,
   "t_winding_max_c": 50.0,
   "wire_awg": 24
  },
  "score": 0.142139,
  "purpose": "dspm-axial-torque",
  "adapter": "motors.custom.campaign_dspm"
 },
 {
  "name": "srx6-dspm-radial-speed-s1",
  "display_name": "Radial hybrid 6/4, speed leader of the 24 V search",
  "topology": "radial-dspm",
  "motor_kind": "hybrid",
  "design": {
   "envelope": "full",
   "teeth": "B",
   "steel": "m400-50a-0.5-radial-normal",
   "scale": 1.0,
   "former": "geopolymer-mk-fireclay",
   "potting": "air",
   "split": 0.55,
   "magnet_mm": 6.0,
   "magnet": "opt-sintered-hexaferrite",
   "wire_awg": 20
  },
  "fixed": {
   "ambient_c": 40.0,
   "bus_v": 24.0,
   "case_wall_mm": 6.0,
   "design_defaults": {
    "envelope": "full",
    "former": "geopolymer-mk-fireclay",
    "magnet_mm": 6.0,
    "potting": "air",
    "scale": 1.0,
    "split": 0.5,
    "steel": "m400-50a-0.5-radial-normal",
    "teeth": "A"
   },
   "driver_i_max_a": 3.0,
   "driver_phases": 3,
   "driver_topology": "asymmetric-half-bridge",
   "family": "mfam-hot-100",
   "h_w_m2k": 10.0,
   "load_torque_nm": 0.01,
   "machine": "radial",
   "max_case_od_mm": 100.0,
   "process": "smooth-contact-wound",
   "supply_v": 21.6,
   "t_winding_max_c": 50.0,
   "wire_awg": 24
  },
  "score": 0.06956912141604663,
  "purpose": "dspm-radial-speed",
  "adapter": "motors.custom.campaign_dspm"
 }
]''')
SEED_CAMPAIGN_LEADER_DESIGNS = [dict(
    name=x['name'], display_name=x['display_name'], topology=x['topology'], motor_kind=x['motor_kind'],
    description='Best design of the srx-6 coordinate search for purpose %s (start S1), kept as the campaign describes '
                'it. Search score %.4g N m (worst corner, SIMULATED).' % (x['purpose'], x['score']),
    params_json=json.dumps({'campaign': {'adapter': x['adapter'], 'design': x['design'], 'fixed': x['fixed'],
                                         'source': 'srx-6 search 2026-12-23/24, purpose %s, start S1' % x['purpose']}}),
    drive_json=json.dumps({'bus_v': x['fixed']['bus_v'], 'driver_i_max_a': x['fixed']['driver_i_max_a'],
                           'kind': x['fixed']['driver_topology']}),
    ladder_rung='', tolerance_tier='', build_requirements_json='{}', is_prior=False, provenance_id=PROV,
    notes='arc mdg: campaign leader as a design row for the motor engine drive detail') for x in _LEADERS]

def _purpose(name, label, description, requests, standing, standing_basis, looked_up_by, numbers_from, optimise=None):
    return dict(name=name, label=label, description=description, request_refs_json=json.dumps(list(requests)),
                optimise_json=json.dumps(optimise or {}), material_policy='', looked_up_by=looked_up_by,
                numbers_from=numbers_from, status='quantified' if requests else 'no-request', standing=standing,
                standing_basis=standing_basis, provenance_id=PROV)


_MARGIN = {'quantity': 'continuous torque margin', 'point': 'the worst continuous duty point of the request',
           'basis': 'KNOB: what heat allows at the requested speed over what is asked; the larger the better'}
#: what mechanical drives are for. Not a fixed list: confirmed use cases and asserted ones, each saying on what
SEED_DRIVE_PURPOSES = [
    _purpose('mdp-arm-drive-unit', 'Drive unit of a robot arm',
             'A compact geared drive with absolute output position, turning one axis of an arm.',
             ('mdr-yh-jm1-own-duty', 'mdr-yh-jm2-own-duty', 'mdr-openarm-wrist-joint', 'mdr-openarm-elbow-joint',
              'mdr-openarm-shoulder-joint'), 'confirmed',
             'the published YHorizon-JM1 and JM2 units are built and run as this (their README load runs); the '
             'OpenArm 2.0 joints are built and run with bought actuators',
             'robot arm assemblies (isle: openmachines, controlspace)',
             'the two published units\' own stated duty; the OpenArm 2.0 joints from its own documents', _MARGIN),
    _purpose('mdp-small-servo-arm-joint', 'Joint of a small servo arm (SO-101 class)',
             'A joint driven by a serial-bus hobby-class servo in a printed arm.', (), 'confirmed',
             'the SO-101 arm (TheRobotStudio SO-ARM100, Apache-2.0) is built and run this way',
             'small printed arm assemblies',
             'its simulation file gives a force limit of 2.94 N m per joint (so101_new_calib.xml, class sts3215); no '
             'speed, duration or continuous torque is stated in the repository, so there is no request row yet'),
    _purpose('mdp-gantry-axis', 'Axis of a gantry (printer, mill, plotter)',
             'A drive moving a carriage along a linear axis through a belt, screw or rack.', (), 'asserted',
             'Dustin 2026-12-28: a mechanical drive "also serves gantries, printers" (as isle relayed it); no drive '
             'unit of ours has been checked against a gantry axis',
             'gantry assemblies (mech: gantry and axis specification rows)',
             'the load ranges of an axis specification; not linked to a request row yet'),
    _purpose('mdp-lift-axis', 'Lift axis holding a load against gravity',
             'A drive raising and holding a load, where holding torque without heat and safe lowering matter.', (),
             'asserted', 'asserted by econ 2026-12-28 from the lift routes of the axis specifications; no drive unit '
             'of ours has been checked against one',
             'lift and shelf assemblies (mech: axis specification rows, lift routes)',
             'the lift scenarios of an axis specification; not linked to a request row yet'),
]

_AX = 'axial-dual-stator'
_AXPM = 'axial-dual-rotor-coreless'
_SPM = 'radial-outer-rotor-spm'
_NO_AXIS = 'no MotorVariantAxis for this role on this kind yet'


def _role(role, label, decides, axes, not_mapped):
    return dict(name='mmr-' + role, role=role, label=label, description='', axes_json=json.dumps(axes),
                not_mapped_json=json.dumps(not_mapped), decides=decides, provenance_id=PROV)


#: the material roles a motor has, asked the same way for every kind; each names the axis row holding its choices there
SEED_MOTOR_MATERIAL_ROLES = [
    _role('magnet', 'Magnet material', 'flux per pole, demagnetisation margin, sourcing tier',
          {_SPM: 'spm-magnet'}, {_AXPM: _NO_AXIS, 'radial-dspm': _NO_AXIS, 'axial-dspm': _NO_AXIS,
                                _AX: 'no magnets', 'radial-dual-salient': 'no magnets'}),
    _role('conductor', 'Winding conductor', 'resistance, heat, mass',
          {_SPM: 'spm-conductor'}, {k: _NO_AXIS for k in (_AX, _AXPM, 'radial-dual-salient', 'radial-dspm',
                                                         'axial-dspm')}),
    _role('core-steel', 'Core steel', 'saturation, steel loss', {_AX: 'axf-steel'},
          {_SPM: 'the sheet grade is one assumed curve in the design (fem_section.bh): no axis yet',
           _AXPM: 'coreless stator', 'radial-dual-salient': _NO_AXIS, 'radial-dspm': _NO_AXIS, 'axial-dspm': _NO_AXIS}),
    _role('sheet', 'Core sheet thickness', 'eddy loss, stacking factor', {_AX: 'axf-sheet'},
          {_SPM: _NO_AXIS, _AXPM: 'coreless stator', 'radial-dual-salient': _NO_AXIS, 'radial-dspm': _NO_AXIS,
           'axial-dspm': _NO_AXIS}),
    _role('anneal', 'Final anneal of the core steel', 'hysteresis loss after cutting', {_AX: 'axf-anneal'},
          {_SPM: _NO_AXIS, _AXPM: 'coreless stator', 'radial-dual-salient': _NO_AXIS, 'radial-dspm': _NO_AXIS,
           'axial-dspm': _NO_AXIS}),
    _role('potting', 'Winding potting', 'heat path out of the winding, temperature class',
          {_AX: 'axf-potting', _AXPM: 'axf-potting'},
          {_SPM: _NO_AXIS, 'radial-dual-salient': _NO_AXIS, 'radial-dspm': _NO_AXIS, 'axial-dspm': _NO_AXIS}),
    _role('former', 'Coil former or stator plate', 'temperature class, heat path', {_AX: 'axf-former', _AXPM: 'axf-former'},
          {_SPM: 'wound on the teeth: no former', 'radial-dual-salient': _NO_AXIS, 'radial-dspm': _NO_AXIS,
           'axial-dspm': _NO_AXIS}),
]

def _shape(key, path, label, unit, trades, seen, default_from='', range_ref='', basis=''):
    return dict(name='msp-%s-%s' % (_SPM, key), topology=_SPM, key=key, path=path, label=label, unit=unit,
                trades=trades, seen_by_json=json.dumps(list(seen)), default_from=default_from,
                range_ref=range_ref and 'spm-shape-space:' + range_ref, provenance_id=PROV,
                basis=basis or 'a dimension of the design row; the trend engine moves it by a small share each way')


_BOTH, _FIELD = ('card', 'field'), ('field',)
#: the shape numbers of a kind of motor a search may move. Only the radial surface-magnet motor has rows: the other
#: kinds get theirs when they join the motor engine
SEED_MOTOR_SHAPE_PARAMETERS = [
    _shape('magnet-thickness', 'magnet_thickness_mm', 'Magnet thickness', 'mm',
           'more flux and demagnetisation margin against magnet mass and a larger rotor', _BOTH, range_ref='magnet_mm'),
    _shape('magnet-width', 'magnet_width_mm', 'Magnet width along the gap', 'mm',
           'more flux against magnet mass and leakage between neighbours', _BOTH, range_ref='magnet_arc'),
    _shape('gap', 'gap_mm', 'Running gap', 'mm', 'more flux against the clearance the build can hold', _BOTH),
    _shape('rotor-shell', 'rotor_back_iron_mm', 'Rotor shell behind the magnets', 'mm',
           'less saturation in the shell against rotor mass and inertia', _FIELD, range_ref='back_iron_mm'),
    _shape('slot-opening', 'slot_opening_frac', 'Slot opening / slot pitch', '',
           'an easier winding against a weaker gap field (Carter)', ('card',),
           basis='the analytic card reads it; the field model takes the opening from the tooth shape instead'),
    _shape('stator-yoke-radius', 'fem_section.yoke_radius_mm', 'Outer radius of the stator yoke', 'mm',
           'less saturation in the yoke against coil height', _BOTH, range_ref='yoke_mm'),
    _shape('tooth-tip-radius', 'fem_section.shoe_radius_mm', 'Radius where the tooth tip starts', 'mm',
           'a thinner tip saturates, a thicker one takes coil height', _BOTH, range_ref='shoe_mm'),
    _shape('tooth-width', 'fem_section.tooth_width_frac', 'Tooth body width / slot pitch', '',
           'steel for the flux against room for copper', _FIELD,
           default_from='the unit thermal row (tooth_width_frac) when the design states none',
           range_ref='tooth_width_frac',
           basis='the card takes its copper room from the unit thermal row, so only the field model sees the design\'s '
                 'tooth width'),
]

DRIVE_ANALYSES = [
    ('motors-own-motor-for-request', 'motors.custom.motor_engine_fit:motor_for_request',
     {'request': 'MechanicalDriveRequest (default mdr-openarm-wrist-joint)',
      'designs': 'our MotorDesignDefinition rows, comma-separated (default every design of the chosen kinds)',
      'topologies': 'motor kinds, comma-separated (default every kind joined through its own card; the axial hybrid '
                    'takes about twelve minutes a design)',
      'bus_v': "supply (default the request's)",
      'detail': 'card (default) or drive: the step-by-step drive simulation, minutes a design, only for design rows '
                'that hold a campaign description'},
     'Which of our own motor designs could drive a request, and through what gear ratio: the shaft power on each '
     'motor\'s continuous curve against the power the request asks, with the ratio window, size and mass. Ideal '
     'reduction. Every design kept. Read-only. MODEL.'),
    ('motors-shape-trends', 'motors.custom.motor_shape_trends:shape_trends',
     {'purpose': 'MechanicalDrivePurpose the trends are taken for (default mdp-arm-drive-unit)',
      'unit': 'MechanicalDriveUnitDefinition whose motor is moved (default mdu-yh-jm1)',
      'request': "one of the purpose's MechanicalDriveRequest rows (default as motors-material-search)",
      'parameters': 'shape parameter keys, comma-separated (default every row of the motor kind)',
      'patch': 'JSON patch on the design the trends are taken at, e.g. another magnet (default none: as built)',
      'step': 'share each number is moved by, each way (default 0.05)',
      'check': "'yes' (default) repeats at half the step and marks a trend noisy when the two disagree by over 0.1",
      'detail': 'motor engine detail: card (default) or field (about a minute per run)',
      'write': "'yes' (default) keeps each trend as a MechanicalMotorShapeTrend row"},
     'The SPECIFIC motor search, first step: move each shape number of a kind of motor a small share each way at one '
     'design, for one use case, and keep which way the result moved and by how much (d ln result / d ln number). '
     'MODEL.'),
    ('motors-shape-trends-kept', 'motors.custom.motor_shape_trends:trends_kept',
     {'purpose': 'MechanicalDrivePurpose (blank = all)', 'topology': 'motor kind (blank = all)',
      'unit': 'MechanicalDriveUnitDefinition (blank = all)'},
     'The trends kept so far, strongest first, with the manipulation they suggest next for each use case and motor. '
     'Read-only.'),
    ('motors-material-search', 'motors.custom.motor_material_search:material_search',
     {'purpose': 'MechanicalDrivePurpose the materials are searched for (default mdp-arm-drive-unit)',
      'unit': 'MechanicalDriveUnitDefinition whose motor, gearbox and case are used (default mdu-yh-jm1)',
      'request': "one of the purpose's MechanicalDriveRequest rows (default the unit's own if the purpose lists it, "
                 'else the first)',
      'roles': 'material roles to vary, comma-separated (default every role mapped for the motor kind)',
      'material_policy': "reference-allowed or abundant-only (default the purpose's, else the request's)",
      'detail': 'motor engine detail: card (default) or field (about a minute per combination)',
      'limit': 'rows to list (default 60); every combination is counted',
      'save': 'index of a listed row to save', 'save_as': 'MechanicalMotorCandidate row to write it as'},
     'The COMMON motor search: every combination of material choices, by role, for a purpose, on any kind of motor the '
     'motor engine answers for. It never looks at the motor\'s geometry. Each combination kept with its status, its '
     'continuous torque margin at the request and its sourcing. MODEL.'),
    ('motors-purpose-solutions', 'motors.custom.motor_material_search:purpose_solutions',
     {'purpose': 'MechanicalDrivePurpose (blank = list every purpose)'},
     'What a larger assembly looks up: a purpose, whether it is confirmed or asserted, the requests that put numbers on '
     'it, the drive units that serve it and the motor candidates saved for it. Read-only.'),
    ('motors-drive-couplings', 'motors.custom.drive_couplings:drive_couplings',
     {'unit': 'MechanicalDriveUnitDefinition (default mdu-yh-jm1)',
      'request': "MechanicalDriveRequest (default the unit's own request_ref)",
      'motor_design': 'swap in a variant radial-outer-rotor-spm design (same envelope)',
      'detail': 'motor engine detail: card (default) or field (steel loss counted, under a minute more)'},
     'What the motor, gearbox, encoder, driver and case of a drive unit exchange, checked against a request: each '
     'interconnect ok, not met or unknown, with the values on both sides. MODEL.'),
    ('motors-drive-control-numbers', 'motors.custom.drive_control_numbers:drive_control_numbers',
     {'unit': 'MechanicalDriveUnitDefinition (default mdu-yh-jm1)'},
     'What a control model of a drive unit needs, in SI units, each number with its source and kind (stated, '
     'measured, model, unknown): phase resistance and inductance, torque constant, gear ratio, inertia at the motor '
     'shaft, friction, efficiency, backlash, output limits and position sensing. Unknown is None with words, never 0. '
     'Read-only.'),
    ('motors-engine-motor', 'motors.custom.motor_engine:motor_analysis',
     {'unit': 'MechanicalDriveUnitDefinition whose case, cooling and motor are used (default mdu-yh-jm1)',
      'motor_design': "another MotorDesignDefinition in that case (default the unit's own)",
      'patch': "JSON of design params to change, as a MotorVariantAxis option patch, e.g. {\"magnet\": \"opt-sintered-hexaferrite\"}",
      'detail': 'card (default: analytic, copper heat only) or field (2-D field, steel loss counted, under a minute)',
      'cooling': 'a cooling case name of the unit (default still air with fins)',
      'bus_v': "bus voltage (default the design's own)",
      'torque_nm': 'motor torque to ask about', 'speed_rad_s': 'motor speed to ask about',
      'copper_share': 'free winding: copper share of the slot (with design_speed_rad_s, detail field)',
      'design_speed_rad_s': 'free winding: the speed the bus must still reach, which sets the turns',
      'save_as': 'write the answer as the MechanicalMotorCandidate row of this name'},
     'One motor in the shape every family will answer in: continuous and peak torque, current, heat and efficiency from '
     'standstill to no-load, sizes, masses, inertia, winding, limits and what is left out. MODEL, NOT MEASURED.'),
]
