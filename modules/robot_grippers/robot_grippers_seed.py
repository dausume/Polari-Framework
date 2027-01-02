"""
@module robot_grippers.robot_grippers_seed

First hands, fingers and arms. NOTHING HERE IS BUILT. Frictions, vacuum and magnet figures are ASSUMED; the finger mount 'rg-finger-mount-1' and the coupling 'rg-wrist-coupling-1' are names for parts that are not designed yet.
"""
import json

PROV = 'grip-1'
J = json.dumps
MOUNT, COUPLING = 'rg-finger-mount-1', 'rg-wrist-coupling-1'
ASSUMED = 'numbers ASSUMED, 2027-01-01'


def _f(name, title, kind, notes='', mount=MOUNT, **params):
    return dict(name=name, title=title, kind=kind, params_json=J(params), finger_mount=mount, source=ASSUMED, provenance_id=PROV, notes=notes)


SEED_GRIPPER_FINGERS = [
    # a pair of flat pads for each range of widths: our fingers swing, the jaws stand parallel at one width only (econ 2027-01-01)
] + [_f('pads-%s-%d' % (how, at), 'Flat %s pads for %d to %d mm' % (how, max(0, at - 40), min(126, at + 40)), 'pads', 'pad turned in so that it stands parallel at %d mm%s' % (at, '; the pad must be a material we make ourselves' if how == 'soft' else ''), at_mm=float(at), spread_mm=40.0, **k)
     for at in (20, 60, 100) for how, k in (('hard', dict(friction=0.3, wide_mm=14.0, high_mm=12.0, thick_mm=5.0)), ('soft', dict(friction=0.6, wide_mm=25.0, high_mm=20.0, thick_mm=8.0)))] + [
    _f('vee-small', 'V fingers for pins and screws', 'vee', friction=0.2, d_min=4.0, d_max=12.0, wide_mm=12.0, thick_mm=6.0),
    _f('vee-wide', 'V fingers for shafts and bushes', 'vee', friction=0.2, d_min=12.0, d_max=40.0, wide_mm=12.0, thick_mm=6.0),
    _f('vee-all', 'V fingers from pins to shafts', 'vee', friction=0.2, d_min=4.0, d_max=40.0, wide_mm=12.0, thick_mm=6.0),
    _f('tips-thin', 'Thin tips', 'tips', friction=0.25, wide_mm=4.0, thick_mm=2.0, most_n=10.0, at_mm=10.0, spread_mm=20.0),
    _f('hooks', 'Hooked fingers that reach under', 'hook', ledge_mm=4.0, thick_mm=2.0, wide_mm=20.0, most_n=30.0),
    # for beams (Dustin 2027-01-01): a rib into the groove, or a square jaw under (and over) the beam; tried against pads in custom/beam_grip_run. Grooves measured on the CAD of the Voron 0.2 (3.0 wide) and the Milo V2.0 (6.14, C-beam 6.79)
    _f('rib-15', 'Rib for the groove of 15 mm beams', 'rib', friction=0.3, wide_mm=25.0, high_mm=12.0, at_mm=15.0, spread_mm=20.0, rib_high_mm=2.4, rib_deep_mm=3.0, most_n=30.0),
    _f('rib-20', 'Rib for the groove of 20 mm beams', 'rib', friction=0.3, wide_mm=25.0, high_mm=12.0, at_mm=20.0, spread_mm=20.0, rib_high_mm=5.7, rib_deep_mm=4.0, most_n=30.0),
    _f('rib-20-wide', 'Rib for 20 mm grooves, beams 60 to 80 wide', 'rib', friction=0.3, wide_mm=25.0, high_mm=12.0, at_mm=70.0, spread_mm=20.0, rib_high_mm=5.7, rib_deep_mm=4.0, most_n=30.0),
] + [_f('lip-%d' % at, 'Lip under beams, %d to %d mm' % (max(0, at - 20), at + 20), 'square', friction=0.3, wide_mm=25.0, high_mm=12.0, at_mm=float(at), spread_mm=20.0, ledge_mm=4.0, thick_mm=2.0, inner_high_mm=0.0, most_n=30.0) for at in (20, 70)] + [
    _f('square-%dx%d' % (at, h), 'Closed square jaw for beams %d wide, %d high' % (at, h), 'square', 'for this one beam: made for a width 10 mm off, it tipped the beam by 6 degrees', friction=0.3, wide_mm=25.0, high_mm=12.0, at_mm=float(at), spread_mm=2.0, ledge_mm=4.0, thick_mm=2.0, inner_high_mm=h + 0.5, most_n=30.0)
     for at, h in ((15, 15), (20, 20), (60, 20), (80, 20), (80, 40))] + [
    _f('inside-small', 'Fingers that open inside a hole, small', 'inside', 'our hand pushes outward as hard as inward', friction=0.2, d_min=7.0, d_max=15.0),
    _f('inside-wide', 'Fingers that open inside a hole, wide', 'inside', 'our hand pushes outward as hard as inward', friction=0.2, d_min=15.0, d_max=30.0),
    _f('suction-one', 'One suction cup', 'suction', mount='', cup_mm=30.0, cups=1, kpa=50.0, friction=0.5),
    _f('suction-two', 'Two suction cups', 'suction', mount='', cup_mm=20.0, cups=2, kpa=50.0, friction=0.5),
    _f('magnet', 'Magnet head for steel', 'magnet', 'a magnet of abundant material, ferrite, is meant; its pull is assumed', mount='', pull_n=20.0, face_mm=20.0, friction=0.2),
]


def _h(name, title, **k):
    return dict(dict(name=name, title=title, provenance_id=PROV), **k)


SEED_GRIPPER_HANDS = [
    _h('own-motor-gripper', 'Our gripper, motor behind the elbow', force_n=25.0, opens_mm=126.0, finger_mount=MOUNT, drive_place='in-arm', open_motor='yes', source='econ 2027-01-01, drawn, not built: 25 to 28 N at the tip with fingers of 102 mm, 20 to 22 with 130; 97 mm free at 30 degrees, 126 at 40, 153 at 50 (beyond 45 not checked)',
       notes='rod along the forearm, bevel wheel on the wrist, worm; item:polari:own-motor-gripper. The need was 16 N. Holding with the power off counts only after its weight test. Mount proposed by econ: flat seat on the finger plate, two 4 mm pins 20 apart, one M4, from the front'),
    _h('gripper-in-hand', 'A hand with its motor inside', force_n=16.0, opens_mm=66.0, finger_mount=MOUNT, drive_place='in-hand', coupling=COUPLING, open_motor='yes', source='a wish, not designed: our smallest motor unit weighs 0.9 kg, much at the end of an arm'),
    _h('suction-one-head', 'Head with one cup', drive_place='none', fixed_finger_ref='suction-one', coupling=COUPLING, open_motor='yes', source='a wish, not designed; the pump stands off the arm'),
    _h('suction-two-head', 'Head with two cups', drive_place='none', fixed_finger_ref='suction-two', coupling=COUPLING, open_motor='yes', source='a wish, not designed; the pump stands off the arm'),
    _h('magnet-head', 'Magnet head', drive_place='none', fixed_finger_ref='magnet', coupling=COUPLING, open_motor='yes', holds_without_power='yes', source='a wish, not designed; how it lets go is open'),
    _h('openarm-maker-hand', "The OpenArm maker's hand", drive_place='in-hand', open_motor='no', source="the maker's design, DM4310 motor", notes='kept to compare; its motor is closed, so it is never chosen'),
]
_ROD = "the gripper's power comes through the wrist by rod and bevel wheel; taking the hand off means opening that drive"
SEED_ARM_HAND_SEATS = [
    dict(name='plan-a-gripper', title='Plan A with our gripper', arm_ref='openarm-plan-a', hand_ref='own-motor-gripper', why_fixed=_ROD, carries_kg=0.5, source='arm sized for 0.5 kg at the hand (ao_arm_layouts)', provenance_id=PROV),
    dict(name='plan-a-suction', title='Plan A given to suction', arm_ref='openarm-plan-a', hand_ref='suction-two-head', why_fixed='a dedicated arm: hose fixed along it, no coupling to carry', carries_kg=0.5, source='a proposal', provenance_id=PROV),
    dict(name='six-joint-coupling', title='Six-joint arm with a coupling', arm_ref='six-joint-hybrid', coupling=COUPLING, carries_kg=0.5, source='arm sized for 0.5 kg; coupling not designed', provenance_id=PROV),
    dict(name='scara-coupling', title='SCARA with a coupling', arm_ref='scara-200-200', coupling=COUPLING, carries_kg=0.5, source='arm sized for 0.5 kg; coupling not designed', provenance_id=PROV),
]
SEED_GRIPPER_ANALYSES = [dict(name=n, domain='robot_grippers', callable_ref='robot_grippers.custom.gripper_checks:' + fn, description=d, params_json=J(p), enabled=True, is_prior=True, provenance_id=PROV, notes='') for n, fn, p, d in (
    ('gripper-swaps', 'swaps', {'seat': "seat name or ''"}, 'What each arm can hold in turn: what is fixed, what can be swapped, and why not.'),
    ('gripper-parts', 'parts_held', {'parts_json': 'JSON list of parts', 'seat': "seat name or ''", 'safety': 2.0}, 'Which fingers hold each part, on which arm, best first, or why none does.'),
    ('gripper-bench', 'bench', {'parts_json': 'JSON list of parts', 'seats_json': 'JSON list of seat names', 'safety': 2.0}, 'A set of arms and a parts list: how to outfit each arm so that most parts need no change, and what then needs one.'))]


def _pairs():
    from polariNoCode.analysis_calls import AnalysisDefinition
    from robot_grippers.robot_grippers_basis import ArmHandSeat, GripperFinger, GripperHand
    return [('GripperFinger', GripperFinger, SEED_GRIPPER_FINGERS), ('GripperHand', GripperHand, SEED_GRIPPER_HANDS), ('ArmHandSeat', ArmHandSeat, SEED_ARM_HAND_SEATS), ('AnalysisDefinition', AnalysisDefinition, SEED_GRIPPER_ANALYSES)]


ROBOT_GRIPPERS_SEED_PAIRS = _pairs()
