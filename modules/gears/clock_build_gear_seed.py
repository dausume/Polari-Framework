"""
@module gears.clock_build_gear_seed

Arc cjg (2026-12-22): the printable (module 1.0, FDM) gear trains of the hand-build clocks: the Lavet movement
(clock-train-h1, 30 rpm rotor to 1 rpm seconds and 1/60 rpm minute) and the 12:1 motion work both clocks share
(clock-motion-h1). Rows for GearTrainDefinition / ShaftNodeDefinition / GearDefinition / GearMeshDefinition; the
build analysis is motors.custom.clock_build. The M0 train (module 0.3) is not hand-buildable, so this one is new.

@consumers gears.gear_seed (appended to its seed lists), motors.clock_build_data
"""

PROV = 'cjg-build'
M = 1.0                                   # module, mm (FDM)
FACE = 3.0                                # gear face width, mm (printed)

MODULE_BASIS = ('knob: module 1.0 mm for printed gears. The FDM dimensional band is 0.15-0.20 mm (model regimes, '
                'per-level bands); at module 1.0 that is 10-13 % of the 1.57 mm tooth thickness, at the M0\'s 0.3 mm it '
                'would exceed a third of it (gr-2 already flags 0.3 as below what our cast tolerance holds)')


def _gear(name, display, train, teeth, shaft, shift=0.0, inp=False, out=False, note=''):
    return dict(name=name, display_name=display, train_ref=train, gear_type_ref='spur', teeth=teeth, module_mm=M,
                face_width_mm=FACE, pressure_angle_deg=20.0, shaft_ref=shaft, material_ref='pla',
                backlash_mm_prior=0.15, is_input=inp, is_output=out, is_prior=True, provenance_id=PROV,
                notes=(note + ' ' if note else '') + 'profile shift x = %+.2f. %s' % (shift, MODULE_BASIS))


def _mesh(name, train, a, b, note=''):
    return dict(name=name, train_ref=train, driving_gear_ref=a, driven_gear_ref=b, efficiency_override=None,
                center_distance_mm_override=None, is_internal=False, is_prior=True, provenance_id=PROV,
                notes=note or 'No override: the spur type prior band is used and flagged; no printed-gear mesh '
                              'efficiency is cited')


def _shaft(train, shaft, desc, inp=False, out=False, bearing='plain hole in the printed plate'):
    return dict(name='%s:%s' % (train, shaft), train_ref=train, shaft=shaft, is_input=inp, is_output=out,
                is_fixed=False, bearing_item_ref='', description=desc + ' Pivots: ' + bearing + '.',
                is_prior=True, provenance_id=PROV, notes='')


LT = 'clock-train-h1'                     # the Lavet movement train
MW = 'clock-motion-h1'                    # the 12:1 motion work (both clocks)

#: profile shifts, the 8-tooth motion pinion only (an 8-tooth 20-degree involute undercuts without one); the wheel
#: takes the opposite shift so the centre distance stays m (z1 + z2) / 2 = 20 mm, equal to the 10:30 pair's, which
#: motion work needs (both pairs share the cannon and the stud axes)
SHIFTS = {'h1-motion-pinion': 0.5, 'h1-hour-wheel': -0.5}

SEED_TRAINS = [
    dict(name=LT, display_name='Hand-build Lavet movement: 30 rpm rotor to the seconds (1 rpm) and minute (1/60 rpm)',
         description='Four printed spur stages at module 1.0: 10:50 and 10:60 take the 30 rpm rotor (one 180-degree '
                     'step per second) to exactly 1 rpm (the seconds hand), 10:60 and 10:100 take that to 1/60 rpm '
                     '(the minute hand): 5 x 6 x 6 x 10 = 1800.',
         input_shaft='h1-rotor', output_shaft='h1-minute', input_torque_nm=1e-6, input_speed_rpm=30.0,
         motor_design_ref='clock-lavet-3v5-h2', tolerance_tier='T0', is_prior=True, provenance_id=PROV,
         notes='input_torque_nm is the campaign\'s high load knob (clock-train-m0 input_torque_nm); the drivability '
               'check replaces it with the motor\'s largest stepping torque'),
    dict(name=MW, display_name='Hand-build motion work 12:1 (minute to hour), shared by both clocks',
         description='Cannon pinion 10 on the minute arbor drives the 30-tooth motion wheel on a stud (3:1); its '
                     '8-tooth pinion drives the 32-tooth hour wheel on the hour pipe (4:1). Both pairs sum to 40 teeth '
                     'so the hour pipe is concentric with the minute arbor.',
         input_shaft='h1-cannon', output_shaft='h1-hour', input_torque_nm=1e-4, input_speed_rpm=1.0 / 60.0,
         motor_design_ref='', tolerance_tier='T0', is_prior=True, provenance_id=PROV,
         notes='input torque: a knob in the range of the minute arbor\'s torque; the build analysis drives it from '
               'the solved movement'),
]
SEED_SHAFTS = [
    _shaft(LT, 'h1-rotor', 'The Lavet rotor arbor (30 rpm): the bought sintered magnet and the printed pinion.', inp=True),
    _shaft(LT, 'h1-arbor-a', 'First intermediate arbor (6 rpm).'),
    _shaft(LT, 'h1-second', 'Seconds arbor (1 rpm): the seconds hand on a subdial.'),
    _shaft(LT, 'h1-arbor-b', 'Second intermediate arbor (1/6 rpm).'),
    _shaft(LT, 'h1-minute', 'Minute (centre) arbor (1/60 rpm): carries the cannon pinion of the motion work.', out=True),
    _shaft(MW, 'h1-cannon', 'The cannon pinion, friction-fit on the minute arbor (lets the hands be set).', inp=True),
    _shaft(MW, 'h1-stud', 'The motion wheel stud on the front plate (fixed stud, the wheel turns on it).'),
    _shaft(MW, 'h1-hour', 'The hour pipe, turning on the cannon, concentric with the minute arbor.', out=True),
]
SEED_GEARS = [
    _gear('h1-rotor-pinion', 'Rotor pinion (10t)', LT, 10, 'h1-rotor', inp=True),
    _gear('h1-wheel-a', 'First wheel (50t)', LT, 50, 'h1-arbor-a'),
    _gear('h1-pinion-a', 'First pinion (10t)', LT, 10, 'h1-arbor-a'),
    _gear('h1-second-wheel', 'Seconds wheel (60t)', LT, 60, 'h1-second'),
    _gear('h1-second-pinion', 'Seconds pinion (10t)', LT, 10, 'h1-second'),
    _gear('h1-wheel-b', 'Third wheel (60t)', LT, 60, 'h1-arbor-b'),
    _gear('h1-pinion-b', 'Third pinion (10t)', LT, 10, 'h1-arbor-b'),
    _gear('h1-minute-wheel', 'Minute wheel (100t)', LT, 100, 'h1-minute', out=True),
    _gear('h1-cannon-pinion', 'Cannon pinion (10t)', MW, 10, 'h1-cannon', inp=True),
    _gear('h1-motion-wheel', 'Motion wheel (30t)', MW, 30, 'h1-stud'),
    _gear('h1-motion-pinion', 'Motion pinion (8t)', MW, 8, 'h1-stud', shift=SHIFTS['h1-motion-pinion']),
    _gear('h1-hour-wheel', 'Hour wheel (32t)', MW, 32, 'h1-hour', shift=SHIFTS['h1-hour-wheel'], out=True),
]
SEED_MESHES = [
    _mesh('h1-mesh-1', LT, 'h1-rotor-pinion', 'h1-wheel-a'),
    _mesh('h1-mesh-2', LT, 'h1-pinion-a', 'h1-second-wheel'),
    _mesh('h1-mesh-3', LT, 'h1-second-pinion', 'h1-wheel-b'),
    _mesh('h1-mesh-4', LT, 'h1-pinion-b', 'h1-minute-wheel'),
    _mesh('h1-mw-1', MW, 'h1-cannon-pinion', 'h1-motion-wheel'),
    _mesh('h1-mw-2', MW, 'h1-motion-pinion', 'h1-hour-wheel'),
]
