"""
@module mech.objects.mech_gantry._shared

arc mgt (Dustin 2026-12-08): mechanical drives and gantries. A gantry axis is two independent choices, a MECHANICAL
GUIDE (what constrains the carriage to the axis) and a MECHANICAL DRIVE (what pushes it), arranged in a MECHANICAL
GANTRY LAYOUT. Everything is mech-prefixed (Dustin: terms like drive / guide / bearing / layout are reused across
disciplines).

Measured figures for cycloidal / planetary / belt are ONE author's bench numbers on the same stepper (How To
Mechatronics, video 9CDH4NMT_Pc), recorded in AI-Notes/plans/MECHANICAL_DRIVES_CATALOG.md section 2; reference only,
not a design source (no open licence).
"""
import json

PROV = 'mgt-0'
MECH_DRIVE_FUNCTIONS = ('mech-speed-reduction', 'mech-rotary-to-linear', 'mech-direct-linear', 'mech-none')
MECH_GUIDE_CONTACTS = ('mech-recirculating-ball', 'mech-ball-bushing', 'mech-rolling-wheel', 'mech-sliding',
                       'mech-ball-retainer')
MECH_LAYOUT_COUPLINGS = ('mech-independent-axes', 'mech-coupled-belt')
_HTM = 'How To Mechatronics, "cycloidal vs belt vs planetary" (YouTube 9CDH4NMT_Pc), author\'s bench measurements; ' \
       'MECHANICAL_DRIVES_CATALOG.md s2 (reference only)'


def _drive(key, display, function, gear_type='', families=(), ratio='', backlash='', back_drivable='depends',
           efficiency='', measured=None, source='', notes=''):
    return dict(name='mech-drive:' + key, display_name=display, mech_function=function, gear_type_ref=gear_type,
                part_family_refs_json=json.dumps(list(families)), ratio_note=ratio, backlash_note=backlash,
                back_drivable=back_drivable, efficiency_note=efficiency, measured_json=json.dumps(measured or {}),
                source=source, is_prior=True, provenance_id=PROV, notes=notes)


SEED_MECH_DRIVE_KINDS = [
    # ---- speed reducers (rotary in, rotary out)
    _drive('spur-gear-train', 'Spur / helical gear train', 'mech-speed-reduction', 'spur', ratio='~3-6:1 per stage',
           backlash='set by tooth clearance', back_drivable='yes', source='gears module (GEARS_PLAN s2)'),
    _drive('planetary', 'Planetary gearbox', 'mech-speed-reduction', 'planetary', ratio='~3-10:1 per stage',
           back_drivable='yes',
           measured={'ratio': '16:1 (two 4:1 stages)', 'efficiency': '~78-95 % depending on fit',
                     'backlash_arcmin': '~60, 30 with tighter printing', 'after_endurance': 'backlash 30 -> 60 arcmin',
                     'bought_parts_usd': '~23'}, source=_HTM),
    _drive('cycloidal', 'Cycloidal drive', 'mech-speed-reduction', 'cycloidal', ratio='~10-100:1 in one stage',
           back_drivable='poorly',
           measured={'ratio': '15:1', 'efficiency': '~60-66 %', 'backlash_arcmin': '~60 tight, 150 loose',
                     'after_endurance': 'failed at ~2 h, disk wear', 'bought_parts_usd': '~28'}, source=_HTM,
           notes='Faze4 (CERN-OHL-S-2.0) cycloidal disk STEP held in ~/mech-app/incoming/drives'),
    _drive('strain-wave', 'Strain-wave (harmonic) drive', 'mech-speed-reduction', ratio='~30-160:1 in one stage',
           backlash='near zero (flexspline preloaded)', back_drivable='poorly',
           source='MECHANICAL_DRIVES_CATALOG.md s2 (wave drive with rolling elements, Mishin Machine, reference only)',
           notes='no gear type, no geometry yet: a named kind'),
    _drive('worm', 'Worm gear', 'mech-speed-reduction', 'worm', ratio='~10-100:1', back_drivable='often not',
           efficiency='low at high ratio (sliding contact)', source='gears module (GEARS_PLAN s2)'),
    _drive('belt-reduction', 'Timing-belt reduction', 'mech-speed-reduction', families=('belt-gt2', 'pulley-gt2'),
           ratio='pulley teeth ratio, ~2-5:1 per stage', back_drivable='yes',
           measured={'ratio': '16:1 (two 4:1 stages)', 'efficiency': '~70 % loose, 95-97 % tensioned',
                     'backlash_arcmin': '~45, 25 with more tension', 'after_endurance': 'backlash 25 -> 35 arcmin',
                     'bought_parts_usd': '~7.50'}, source=_HTM,
           notes='scored by the mech belt search (mech-timing-belt analyses)'),
    _drive('capstan', 'Capstan (cable) drive', 'mech-speed-reduction', ratio='drum diameter ratio, ~5-20:1',
           backlash='near zero', back_drivable='yes',
           source='MECHANICAL_DRIVES_CATALOG.md s2 (Aaed Musa, reference only)',
           notes='parked by Dustin 2026-12-01 (no open-source design found): a named kind'),
    # ---- rotary to linear (what drives a gantry axis)
    _drive('belt-linear', 'Timing belt (linear axis)', 'mech-rotary-to-linear', families=('belt-gt2', 'pulley-gt2'),
           ratio='travel per motor rev = pulley teeth x belt pitch', back_drivable='yes',
           notes='the CoreXY / H-bot drive'),
    _drive('lead-screw', 'Lead screw (trapezoidal)', 'mech-rotary-to-linear', families=('leadscrew-tr8',),
           ratio='travel per rev = lead', back_drivable='depends (low lead tends not to)',
           efficiency='sliding nut: well below a ball screw'),
    _drive('ball-screw', 'Ball screw', 'mech-rotary-to-linear', families=('ballscrew-sfu',),
           ratio='travel per rev = lead', back_drivable='yes (rolling balls)', backlash='nut preload sets it'),
    _drive('rack-pinion', 'Rack and pinion', 'mech-rotary-to-linear', 'rack-pinion',
           ratio='travel per rev = pi x pinion pitch diameter', back_drivable='yes',
           notes='long travel (router gantries)'),
    _drive('direct-linear-motor', 'Linear motor (no mechanical transmission)', 'mech-direct-linear',
           notes='electromagnetic force acts on the carriage directly; listed so the axis records that it has no '
                 'mechanical drive'),
    _drive('none', 'No drive (guide only)', 'mech-none',
           notes='a mech-guide-only axis: moved by hand or by something else (drawer slides)'),
]


def _guide(key, display, contact, families, precision, stiffness, notes='', gaps=()):
    return dict(name='mech-guide:' + key, display_name=display, mech_guide_contact=contact,
                part_family_refs_json=json.dumps(list(families)), precision_note=precision, stiffness_note=stiffness,
                gaps_json=json.dumps(list(gaps)), is_prior=True, provenance_id=PROV, notes=notes)


SEED_MECH_GUIDE_KINDS = [
    _guide('profile-rail', 'Profile linear rail + carriage (MGN)', 'mech-recirculating-ball', ['rail-mgn'],
           'high', 'high; takes moment loads in one carriage', 'bolted to a flat reference surface'),
    _guide('round-rod-bushing', 'Round rod + linear ball bushing (LMxUU)', 'mech-ball-bushing', ['rod', 'lm-bushing'],
           'medium', 'rods supported only at their ends sag: the span limits stiffness', 'two rods per axis'),
    _guide('v-wheel-extrusion', 'V-wheels on aluminium extrusion', 'mech-rolling-wheel', ['extrusion'],
           'medium-low', 'eccentric spacers set the preload', 'the extrusion is the rail',
           gaps=['no V-wheel part family: no openly licensed dimension source held yet (NopSCADlib has none)']),
    _guide('plain-slide', 'Plain sliding bushing / dovetail', 'mech-sliding', [], 'depends on fit',
           'high under static load; stick-slip', 'PTFE / bronze / printed bushings'),
    _guide('drawer-slide', 'Ball-retainer drawer slide', 'mech-ball-retainer', ['drawer-slide'], 'low', 'low',
           'furniture guide (shelving drawers)'),
]


def _layout(key, display, coupling, xy_motors, drives, racking, examples):
    return dict(name='mech-layout:' + key, display_name=display, mech_coupling=coupling, xy_motor_count=xy_motors,
                allowed_xy_drives_json=json.dumps(drives), racking_note=racking, examples=examples, is_prior=True,
                provenance_id=PROV)


_LINEAR = ['mech-drive:belt-linear', 'mech-drive:lead-screw', 'mech-drive:ball-screw', 'mech-drive:rack-pinion',
           'mech-drive:direct-linear-motor', 'mech-drive:none']
SEED_MECH_LAYOUT_KINDS = [
    _layout('single-axis', 'Single linear axis (linear stage)', 'mech-independent-axes', 1, _LINEAR, '',
            'Z axes, drawer slides, linear stages'),
    _layout('cartesian', 'Cartesian (one motor per axis)', 'mech-independent-axes', 2, _LINEAR,
            'each axis carries the next axis\'s mass', 'bed-slinger printers, small mills'),
    _layout('corexy', 'CoreXY (two motors drive X and Y together)', 'mech-coupled-belt', 2, ['mech-drive:belt-linear'],
            'crossed belt paths keep the carriage square', 'Voron 2.4 / Trident'),
    _layout('h-bot', 'H-bot (single belt, two motors)', 'mech-coupled-belt', 2, ['mech-drive:belt-linear'],
            'belt force applies a racking moment to the X beam', 'simple plotters'),
    _layout('bridge-dual-y', 'Bridge gantry (X beam on two Y axes)', 'mech-independent-axes', 3, _LINEAR,
            'the two Y sides must move together: two Y motors or one motor with a cross shaft', 'CNC routers'),
]


def _axis(axis, guide, guide_size, guide_count, drive, drive_size, travel_mm, motors=1, guide_family='',
          drive_family=''):
    return dict(axis=axis, guide_ref='mech-guide:' + guide, guide_family=guide_family, guide_size_key=guide_size,
                guide_count=guide_count, drive_ref='mech-drive:' + drive, drive_family=drive_family,
                drive_size_key=drive_size, travel_mm=travel_mm, motor_count=motors)


SEED_MECH_GANTRIES = [
    dict(name='mech-gantry:corexy-mgn9-gt2', display_name='CoreXY on MGN9 rails, GT2 belts (Voron-style XY)',
         layout_ref='mech-layout:corexy',
         axes_json=json.dumps([_axis('x', 'profile-rail', '9H', 1, 'belt-linear', '20T-b5', 300, 1, 'rail-mgn',
                                     'pulley-gt2'),
                               _axis('y', 'profile-rail', '9C', 2, 'belt-linear', '20T-b5', 300, 1, 'rail-mgn',
                                     'pulley-gt2')]),
         is_prior=True, provenance_id=PROV, notes='rails and pulleys from the mech catalogue'),
    dict(name='mech-gantry:z-tr8-rod8', display_name='Z stage: TR8x8 lead screw on 8 mm rods + LM8UU',
         layout_ref='mech-layout:single-axis',
         axes_json=json.dumps([_axis('z', 'round-rod-bushing', '8', 2, 'lead-screw', 'TR8x8', 250, 1, 'rod',
                                     'leadscrew-tr8')]), is_prior=True, provenance_id=PROV, notes=''),
    dict(name='mech-gantry:bridge-sfu1610-mgn15', display_name='Bridge gantry: SFU1610 ball screws on MGN15 rails',
         layout_ref='mech-layout:bridge-dual-y',
         axes_json=json.dumps([_axis('x', 'profile-rail', '15C', 2, 'ball-screw', 'SFU1610', 400, 1, 'rail-mgn',
                                     'ballscrew-sfu'),
                               _axis('y', 'profile-rail', '15C', 2, 'ball-screw', 'SFU1610', 600, 2, 'rail-mgn',
                                     'ballscrew-sfu')]), is_prior=True, provenance_id=PROV, notes=''),
    dict(name='mech-gantry:drawer-guide-only', display_name='Drawer: ball-retainer slides, no drive (guide only)',
         layout_ref='mech-layout:single-axis',
         axes_json=json.dumps([_axis('x', 'drawer-slide', '400', 2, 'none', '', 400, 0, 'drawer-slide', '')]),
         is_prior=True, provenance_id=PROV, notes='the shelving drawer case'),
    dict(name='mech-gantry:vwheel-belt', display_name='V-wheels on extrusion, GT2 belt (shows the V-wheel gap)',
         layout_ref='mech-layout:single-axis',
         axes_json=json.dumps([_axis('x', 'v-wheel-extrusion', '', 1, 'belt-linear', '20T-b5', 500, 1, '',
                                     'pulley-gt2')]), is_prior=True, provenance_id=PROV, notes=''),
]

# ---- arc mgt-2: a motor joined to a gantry axis, with or without mechanical reducers in between ----
#: a vertical belt lift, the sample axis for comparing direct drive with reducers (rail and pulley from the catalogue)
SEED_MECH_GANTRIES.append(
    dict(name='mech-gantry:lift-belt-mgn12', display_name='Vertical belt lift on an MGN12 rail, GT2 20T',
         layout_ref='mech-layout:single-axis',
         axes_json=json.dumps([_axis('z', 'profile-rail', '12C', 1, 'belt-linear', '20T-b5', 300, 1, 'rail-mgn',
                                     'pulley-gt2')]), is_prior=True, provenance_id='mgt-2',
         notes='sample axis for mech-axis-drivetrain: direct vs planetary vs cycloidal on the same lift'))

#: KNOBS of the drivetrain check (each stated, none hidden)
#: usable fraction of the published pull-out torque: a stepper loaded to its pull-out curve misses steps; 0.5 is a
#: common design margin, a KNOB (no source held)
MECH_STEPPER_TORQUE_MARGIN = 0.5
#: efficiency of the axis's own rotary-to-linear drive
MECH_LINEAR_EFFICIENCY = {
    'mech-drive:belt-linear': (0.95, 'knob', 'one belt stage >= the two-stage tensioned belt reduction measured at '
                                             '95-97 %% (%s); the low end is used' % _HTM),
    'mech-drive:ball-screw': (0.90, 'knob', 'rolling-ball nut; no openly licensed vendor figure held'),
    'mech-drive:lead-screw': (None, 'derived', 'eta = tan(lambda)(1 - mu\' tan(lambda)) / (tan(lambda) + mu\'), '
                                               'lead angle from the thread, mu\' = mu / cos(15 deg) (ISO trapezoid)'),
}
#: thread friction for a lead-screw nut (steel screw, brass / polymer nut, lubricated), a KNOB (no source held)
MECH_LEADSCREW_FRICTION = 0.15
GRAVITY_M_S2 = 9.80665


def _stage(drive, ratio, efficiency, basis, source):
    return dict(drive_ref='mech-drive:' + drive, ratio=ratio, efficiency=efficiency, basis=basis, source=source)


_PLANETARY16 = _stage('planetary', 16, 0.78, 'measured', 'the 16:1 printed planetary, low end of the measured '
                                                         '78-95 %% (%s)' % _HTM)
_CYCLOIDAL15 = _stage('cycloidal', 15, 0.60, 'measured', 'the 15:1 printed cycloidal, low end of the measured '
                                                         '60-66 %% (%s)' % _HTM)


def _train(key, display, gantry, axis, motor, mass, vertical=False, accel=0.0, stages=(), notes=''):
    return dict(name='mech-train:' + key, display_name=display, gantry_ref='mech-gantry:' + gantry, axis=axis,
                motor_class='MotorCatalogEntry', motor_ref='cat:' + motor, mech_stages_json=json.dumps(list(stages)),
                moving_mass_kg=mass, vertical=vertical, target_accel_m_s2=accel, is_prior=True,
                provenance_id='mgt-2', notes=notes)


_LOAD = 'the moving mass and target acceleration are STATED sample loads, not measured'
SEED_MECH_AXIS_DRIVETRAINS = [
    _train('corexy-x-ms17hd6', 'CoreXY X: two NEMA 17 (Moons MS17HD6P4200) on GT2 20T', 'corexy-mgn9-gt2', 'x',
           'moons:ms17hd6p4200', 1.0, accel=10.0, notes=_LOAD + ' (toolhead + X beam)'),
    _train('z-tr8-4118m', 'Z stage: NEMA 17 (Lin 4118M-01) on a TR8x8 lead screw', 'z-tr8-rod8', 'z',
           'lin-engineering:4118m-01', 3.0, vertical=True, accel=0.5, notes=_LOAD + ' (a bed)'),
    _train('bridge-y-st5918', 'Bridge Y: two NEMA 23 (Nanotec ST5918L3008-A) on SFU1610 ball screws',
           'bridge-sfu1610-mgn15', 'y', 'nanotec:st5918l3008-a', 15.0, accel=2.0, notes=_LOAD + ' (bridge + spindle)'),
    _train('lift-direct', 'Belt lift, direct: NEMA 17 (Moons MS17HD6P4200) straight onto the GT2 pulley',
           'lift-belt-mgn12', 'z', 'moons:ms17hd6p4200', 5.0, vertical=True, accel=1.0, notes=_LOAD),
    _train('lift-planetary16', 'Belt lift through a 16:1 planetary: same motor, same load', 'lift-belt-mgn12', 'z',
           'moons:ms17hd6p4200', 5.0, vertical=True, accel=1.0, stages=[_PLANETARY16], notes=_LOAD),
    _train('lift-yh-jm1-8', 'Belt lift through the published YH-JM1 8:1 planetary stage: same motor, same load',
           'lift-belt-mgn12', 'z', 'moons:ms17hd6p4200', 5.0, vertical=True, accel=1.0,
           stages=[dict(drive_ref='mech-drive:planetary', gearbox_ref='gbx-yh-jm1')],
           notes=_LOAD + '. The reducer is a MechanicalGearboxDefinition row: its ratio, efficiency, tooth margin and '
                         'inertia come from mech-gearbox-check, not from a stated figure.'),
    _train('lift-cycloidal15', 'Belt lift through a 15:1 cycloidal: same motor, same load', 'lift-belt-mgn12', 'z',
           'moons:ms17hd6p4200', 5.0, vertical=True, accel=1.0, stages=[_CYCLOIDAL15], notes=_LOAD),
]

#: ball screw family, from the vendored NopSCADlib leadnuts.scad SFU1610 tuple (GPL-3.0-or-later, commit 00ec289):
#: ["SFU1610", ..., bore 16, shank 28, height 42.5, flange_dia 48, flange_t 10, flange_offset 0, holes 6,
#:  hole_d 6, hole_circle_r 38/2, M6 cap screw, pitch 5, lead 10, flat 40]
SEED_BALLSCREW_FAMILY = dict(
    name='ballscrew-sfu', display_name='Ball screw SFU (rolled) + flanged ball nut', category='transmission',
    archetype_ref='at-leadscrew', standard='', standard_url='', variant_axes_json='["size", "cut_length"]',
    size_key_rule='SFU<d><lead>-L<cut_length>',
    dimension_table_json=json.dumps({'SFU1610': {'d': 16, 'lead': 10, 'nut_shank_d': 28, 'nut_length': 42.5,
                                                 'flange_d': 48, 'flange_t': 10, 'flange_offset': 0, 'holes': 6,
                                                 'hole_d': 6, 'hole_circle_d': 38, 'screw': 'M6', 'flat': 40,
                                                 'preferred': 1}}),
    length_rule_json=json.dumps({'kind': 'continuous', 'min': 100, 'max': 1500, 'step': 50,
                                 'notes': 'cut to length; max is a KNOB (no source states one)'}),
    interfaces_json=json.dumps([
        {'kind': 'thread', 'key': 'SFU{d}{lead}', 'role': 'male', 'count': 1, 'dims': ['d', 'lead'],
         'dof_free': ['rz'], 'origin_rule': 'the screw from z=0 to z=L; tz coupled to rz by the lead'},
        {'kind': 'hole_pattern', 'key': 'M6', 'role': 'socket', 'count': 1, 'dims': ['holes', 'hole_d',
                                                                                     'hole_circle_d'],
         'dof_free': [], 'origin_rule': 'nut flange bolt circle'}]),
    generator='', generator_version='', dimension_source_ref='nopscadlib:leadnuts.scad',
    material_default_ids_json='["steel_carbon"]', material_alternative_ids_json='[]', material_legacy_ids_json='[]',
    is_prior=True, provenance_id=PROV,
    notes='arc mgt: one size (SFU1610) because it is the only ball nut in the vendored source; SFU1204 / 1605 need a '
          'cited source before they are added')
