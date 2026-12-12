"""
@module maker_kits._handlers

kit-1e (D-kit-7 / D-kit-9): who handles a kit's containers - open-source robot arms (with their grippers) and a human
hand - and the grip options a container can carry. Facts are cited (suite AI-Notes/plans/research_notes/
kit_robot_grip.md, all read 2026-12-12); evidence: V = maker / repo own page, I = third party, D = derived by us
(STL bounding box, lever estimate). Unknown stays unknown (-1 / None), never guessed.
"""
import json

READ_ON = '2026-12-12'
NOTES = 'suite AI-Notes/plans/research_notes/kit_robot_grip.md'


def _h(name, label, kind, licence, open_by_rule, payload_g, payload_basis, jaw_min, jaw_max, jaw_basis, finger_mm,
       finger_basis, pull_N, pull_basis, source, notes=''):
    return dict(name=name, label=label, kind=kind, licence=licence, open_by_rule=open_by_rule,
                payload_g=float(payload_g) if payload_g is not None else -1.0, payload_basis=payload_basis,
                jaw_min_mm=float(jaw_min) if jaw_min is not None else -1.0,
                jaw_max_mm=float(jaw_max) if jaw_max is not None else -1.0, jaw_basis=jaw_basis,
                finger_mm=float(finger_mm) if finger_mm is not None else -1.0, finger_basis=finger_basis,
                pull_N=float(pull_N) if pull_N is not None else -1.0, pull_basis=pull_basis,
                source=source, read_on=READ_ON, notes=notes)


#: open_by_rule: 'yes' (licence allows commercial use and derivatives, read at source), 'software-only' (hardware terms
#: not read), 'no'. Payload is the rated payload at reach; finger_mm the jaw / finger thickness a slot must pass.
HANDLERS = [
    _h('handler-so-101', 'SO-101 arm, stock rotary jaw', 'robot-arm', 'Apache-2.0', 'yes',
       150, 'I: 150 g rated (Robonine measurement); third parties say 500 g - the lower one is used', None, None,
       'not stated by the maker (URDF jaw range -10..+100 deg, D)', 22.3, 'D: moving-jaw STL bounding box', 3.0,
       'D: lever estimate ~8 N at stall, design for 3 N', 'https://github.com/TheRobotStudio/SO-ARM100'),
    _h('handler-so-arm-102', 'SO-ARM-102 arm, parallel gripper', 'robot-arm', 'CERN-OHL-P-2.0 (hardware)', 'yes',
       300, 'V: 300 g rated', 0, 83, 'V: sim jaw span 0..0.083 m', None, 'not stated', None, 'not stated',
       'https://github.com/roboninecom/SO-ARM-102'),
    _h('handler-koch-v1-1', 'Koch v1.1 arm, rotary jaw', 'robot-arm', 'Apache-2.0', 'yes', None, 'not stated',
       None, None, 'not stated', 21.0, 'D: moving-part STL bounding box', None, 'not stated',
       'https://github.com/jess-moss/koch-v1-1'),
    _h('handler-bcn3d-moveo', 'BCN3D Moveo arm, servo two-finger gripper', 'robot-arm', 'MIT', 'yes', None,
       'not stated in README', None, None, 'not stated', 18.0, 'D: Gripper Left STL bounding box', None, 'not stated',
       'https://github.com/BCN3D/BCN3D-Moveo'),
    _h('handler-thor', 'Thor arm, servo gripper', 'robot-arm', 'CC-BY-SA-4.0', 'yes', 750,
       'V: 750 g max including the end effector', None, None, 'not stated', 15.5, 'D: GripperFinger STL bounding box',
       None, 'not stated', 'https://github.com/AngelLM/Thor'),
    _h('handler-parol6-ssg48', 'PAROL6 arm with SSG-48 gripper', 'robot-arm', 'CERN-OHL-S-2.0 (hardware)', 'yes',
       500, 'V: 0.5 to 1 kg (pose not stated) - the lower one is used; SSG-48 mass not subtracted', 0, 48,
       'V: SSG-48 48 mm stroke', None, 'not stated', None, 'not stated',
       'https://github.com/Source-Robotics/PAROL6-Desktop-robot-arm'),
    _h('handler-openmanipulator-x', 'OpenManipulator-X arm and gripper', 'robot-arm',
       'CC BY 4.0 (hardware, CAD, docs: en.robotis.com product page text, seen by Dustin 2026-12-12; page 503 at our '
       'fetch, verbatim re-check owed); Apache-2.0 (ROS software)', 'yes', 500, 'V: 500 g at 380 mm', 20, 75,
       'V: 20 to 75 mm', None, 'not stated', None, 'not stated',
       'https://emanual.robotis.com/docs/en/platform/openmanipulator_x/specification/'),
    _h('handler-openarm', 'OpenArm 2.0 arm, own parallel gripper', 'robot-arm', 'CERN-OHL-S-2.0 (hardware)', 'yes',
       4100, 'V: 4.1 kg nominal, worst posture, including the end effector', None, None, 'not stated', None,
       'not stated', None, 'not stated', 'https://docs.openarm.dev/hardware/openarm-2.0/general'),
    _h('handler-human-hand', 'Human hand (5th percentile)', 'human', 'MIL-STD-1472F (US public standard)', 'yes',
       16800, 'V: one-person lift floor to 152 cm 16.8 kg (MIL-STD-1472F Table XVII); no cited one-hand limit', None,
       None, 'n/a', 32.0, 'V: two-finger recess needs 32 mm clearance (MIL-STD-1472F)', 103.0,
       'V: one-hand standing pull, mean 103 N, 5th percentile women (MIL-STD-1472F Table XIX)',
       'MIL-STD-1472F', notes='the drawer / latch force ceiling for people is ADA 22.2 N (cited in the notes)'),
]


def _g(name, label, access, use, dims, needs, basis):
    return dict(name=name, label=label, access_mode=access, use=use, dims_json=json.dumps(dims, sort_keys=True),
                needs=needs, basis=basis, status='proposed: not printed or tested on a robot yet')


#: R1..R4 of the research notes; the dimensions are design suggestions (D) built on MIL handle sizes (V)
GRIP_OPTIONS = [
    _g('grip-hook-slot', 'R1 front hook slot (drawer front)', 'side-drawer', 'hook-pull',
       {'slot_h_mm': 32, 'slot_w_mm': 65, 'slot_depth_min_mm': 25, 'lip_t_min_mm': 4, 'edge_r_min_mm': 3},
       {'finger_max_mm': 32}, 'D on MIL-STD-1472F two-finger recess 32 x 65 x 50 mm (V)'),
    _g('grip-pinch-block', 'R2 pinch block with V-notches and cap (top lift)', 'top-lift', 'pinch from above',
       {'across_flats_mm': 30, 'height_min_mm': 25, 'length_min_mm': 40, 'cap_overhang_min_mm': 5,
        'v_notch_mm': [1, 2]}, {'jaw_spans_mm': 30}, 'D: common parallel-jaw window 20 to 48 mm'),
    _g('grip-bail', 'R3 fixed top bail (bulky top tray)', 'top-lift', 'hook from above or pinch',
       {'section_min_mm': [20, 20], 'clearance_mm': 32, 'grip_length_min_mm': 65, 'clear_of_obstructions_mm': 50},
       {'finger_max_mm': 32, 'jaw_spans_mm': 20}, 'D on MIL-STD-1472F two-finger bar 32 / 65 / 75 mm (V)'),
    _g('grip-fiducial-face', 'R4 fiducial face + 45 deg lead-ins (every container)', 'all', 'locate and re-insert',
       {'tag': 'AprilTag tagStandard41h12 (BSD-2) or ArUco', 'tag_size_mm': None, 'lead_in_deg': 45,
        'lead_in_catch_mm': [5, 8]}, {}, 'D; tag size owed to camera tests (no cited rule)'),
]


def can_use(handler, option):
    """'yes' | 'no' | 'unknown': can this handler use this grip option, from its finger size and jaw span"""
    needs = option.get('needs') or {}
    verdicts = []
    if 'finger_max_mm' in needs:
        f = handler.get('finger_mm', -1.0)
        verdicts.append('unknown' if f < 0 else ('yes' if f <= needs['finger_max_mm'] else 'no'))
    if 'jaw_spans_mm' in needs:
        if handler.get('kind') == 'human':
            verdicts.append('yes')
        else:
            lo, hi = handler.get('jaw_min_mm', -1.0), handler.get('jaw_max_mm', -1.0)
            verdicts.append('unknown' if hi < 0 else ('yes' if lo <= needs['jaw_spans_mm'] <= hi else 'no'))
    if not verdicts:
        return 'yes'
    if 'yes' in verdicts and option['use'].startswith('hook from above or pinch'):
        return 'yes'            # either way of gripping will do
    if 'no' in verdicts:
        return 'no'
    return 'unknown' if 'unknown' in verdicts else 'yes'


def fits(option):
    return {h['name']: can_use(h, option) for h in HANDLERS}


def side_drawer_limit_g():
    """the lightest stated payload of an open-by-rule robot arm: a drawer (its bin and contents) above it is top-lift"""
    stated = [(h['payload_g'], h['name']) for h in HANDLERS
              if h['kind'] == 'robot-arm' and h['open_by_rule'] == 'yes' and h['payload_g'] > 0]
    return min(stated) if stated else (None, '')
