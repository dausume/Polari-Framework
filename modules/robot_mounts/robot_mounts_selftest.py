"""Selftest of robot_mounts (rm-1): the rows, the arithmetic of a mount, an arm's mounts together, the doors.
Host only; no server, no engine. Every number below is a selftest choice worked by hand, not a fact of any arm.
From modules/:  PYTHONPATH=.:.. python3 -m robot_mounts.robot_mounts_selftest"""
import importlib
import inspect
import json
import sys
from types import SimpleNamespace

from robot_mounts import robot_mounts_basis as B, robot_mounts_seed as S
from robot_mounts.custom import mount_map as MM

ok = []


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


def args(cls):
    return [p for p in inspect.signature(getattr(cls.__init__, '__wrapped__', cls.__init__)).parameters.values()
            if p.name not in ('self', 'manager')]


def bad(fn):
    try:
        fn()
    except ValueError as exc:
        return str(exc)
    return ''


M = SimpleNamespace(objectTables={c.__name__: {} for c in B.ROBOT_MOUNTS_CLASSES})


def row(cls, **k):
    d = {p.name: p.default for p in args(cls)}
    unknown = set(k) - set(d)
    assert not unknown, unknown
    d.update(k)
    M.objectTables[cls.__name__][d['name']] = SimpleNamespace(**d)


# ---- the rows
check('the three rows are RoboticJointMount and its two variants; every argument has a default, manager comes last, '
      'and no number has a default value: a radius, a length, a zero offset not stated is None, a direction and a '
      'number of cable runs not stated is 0 (refused), never a guess',
      [c.__name__ for c in B.ROBOT_MOUNTS_CLASSES] == ['RoboticJointMount', 'JointMechanicalDriveMount', 'RoboticCableBoxJointMount']
      and all(p.default is not inspect.Parameter.empty for c in B.ROBOT_MOUNTS_CLASSES for p in args(c))
      and all(list(inspect.signature(getattr(c.__init__, '__wrapped__', c.__init__)).parameters)[-1] == 'manager'
              for c in B.ROBOT_MOUNTS_CLASSES)
      and all(p.default is None for c in B.ROBOT_MOUNTS_CLASSES for p in args(c) if p.annotation is float)
      and {p.name: p.default for p in args(B.RoboticJointMount)}['direction'] == 0
      and {p.name: p.default for p in args(B.RoboticCableBoxJointMount)}['cable_runs'] == 0)
check('a drive unit is named, never described: no row of this module holds a motor, gearbox or encoder figure',
      not [p.name for c in B.ROBOT_MOUNTS_CLASSES for p in args(c)
           if any(w in p.name for w in ('gear', 'motor', 'encoder', 'torque', 'inertia', 'resistance'))]
      and 'drive_unit_ref' in [p.name for p in args(B.RoboticJointMount)])

# ---- a drive unit at the joint
SRC = 'selftest choice'
row(B.RoboticJointMount, name='sh', arm_ref='arm-a', axis_ref='shoulder', drive_unit_ref='unit-1', variant='drive-at-joint',
    direction=1, zero_offset_rad=0.0, source=SRC)
row(B.JointMechanicalDriveMount, name='sh-at', mount_ref='sh', body_on='base', output_on='upper-arm', source=SRC)
t = MM.transmission(MM.read(M, 'sh'))
a = MM.at_axis(t, rated_torque_nm=3.0, max_speed_rad_s=4.0)
check('a drive unit AT the joint: its shaft is the axis, so the ratio is exactly 1, nothing couples, nothing is lost, '
      'and its torque and speed at the axis are its own (3 N m, 4 rad/s). Its mass rides on the link its body is fixed '
      'to (base). Whether its output bearing carries the link load was not stated, and the answer says so',
      t['ratio'] == 1.0 and t['coupling'] == {} and t['efficiency'] == 1.0 and t['stiffness_at_axis_nm_per_rad'] is None
      and a == dict(torque_nm=3.0, speed_rad_s=4.0, torque_within_taut_limit=None) and t['mass_rides_on'] == 'base'
      and len(t['unknown']) == 1 and 'bearing' in t['unknown'][0], (t, a))

# ---- a drive unit in a cable box
row(B.RoboticJointMount, name='el', arm_ref='arm-a', axis_ref='elbow', drive_unit_ref='unit-1', variant='cable-box',
    direction=-1, zero_offset_rad=0.1, source=SRC)
CABLE = dict(name='el-cable', mount_ref='el', box_on='base', drive_pulley_radius_m=0.01, joint_pulley_radius_m=0.03,
             cable_runs=2, cable_length_m=0.5, cable_stiffness_n='100000', pretension_n='50',
             passes_json=json.dumps([dict(axis_ref='shoulder', radius_m=0.02, sign=1)]), routing_pulleys=2,
             efficiency_per_pulley='0.97', source=SRC)
row(B.RoboticCableBoxJointMount, **CABLE)
t = MM.transmission(MM.read(M, 'el'))
a = MM.at_axis(t, rated_torque_nm=3.0, max_speed_rad_s=4.0)
check('a drive unit in a CABLE BOX, by hand: pulleys of 10 mm and 30 mm give a ratio of 3 (the shaft turns 3 times per '
      'turn of the elbow); two runs of 0.5 m with E A = 100 kN resist the joint with 2 x 0.03^2 x 100000 / 0.5 = '
      '%.0f N m/rad; pretensioned to 50 N they stay taut up to 2 x 50 x 0.03 = %.0f N m; two idlers at 0.97 pass on '
      '%.4f. The unit\'s 3 N m is then %.3f N m at the elbow, MORE than the cable holds taut (said, not hidden), '
      'and its 4 rad/s is %.3f rad/s. The unit\'s mass rides on the base, not on the arm'
      % (t['stiffness_at_axis_nm_per_rad'], t['taut_torque_limit_nm'], t['efficiency'], a['torque_nm'], a['speed_rad_s']),
      abs(t['ratio'] - 3.0) < 1e-12 and abs(t['stiffness_at_axis_nm_per_rad'] - 360.0) < 1e-9
      and abs(t['taut_torque_limit_nm'] - 3.0) < 1e-12 and abs(t['efficiency'] - 0.9409) < 1e-12
      and abs(a['torque_nm'] - 3.0 * 3 * 0.9409) < 1e-12 and a['torque_within_taut_limit'] is False
      and abs(a['speed_rad_s'] - 4.0 / 3) < 1e-12 and t['mass_rides_on'] == 'base' and t['unknown'] == []
      and abs(t['coupling']['shoulder'] - (-2.0)) < 1e-12 and len(t['not_modelled']) == 3, (t, a))


def cable(**k):
    """The transmission of the elbow mount with some of its cable row changed."""
    keep = M.objectTables['RoboticCableBoxJointMount']['el-cable']
    row(B.RoboticCableBoxJointMount, **dict(CABLE, **k))
    try:
        return MM.transmission(MM.read(M, 'el'))
    finally:
        M.objectTables['RoboticCableBoxJointMount']['el-cable'] = keep


u = cable(cable_stiffness_n='not modelled', pretension_n='not stated', efficiency_per_pulley='not modelled')
ua = MM.at_axis(u, rated_torque_nm=3.0, max_speed_rad_s=4.0)
check('what is left out stays unknown and is named: with the cable\'s stiffness and the idlers\' loss said to be not '
      'modelled and no pretension stated, the stiffness, the taut limit and the efficiency are None, the torque at '
      'the axis is None (a torque without its loss would only look like a number), and the speed, which needs none '
      'of them, is still given',
      u['stiffness_at_axis_nm_per_rad'] is None and u['taut_torque_limit_nm'] is None and u['efficiency'] is None
      and ua['torque_nm'] is None and abs(ua['speed_rad_s'] - 4.0 / 3) < 1e-12 and len(u['unknown']) == 3, (u, ua))
check('nothing is assumed: a radius left out, cable runs not 1 or 2, a stiffness that is neither a number nor the '
      'words, an efficiency above 1, the idlers not counted, a crossed axis without its radius or listed as the '
      'mount\'s own axis, and no place for the box are each refused in words',
      'drive_pulley_radius_m is not stated' in bad(lambda: cable(drive_pulley_radius_m=None))
      and 'cable_runs is 1' in bad(lambda: cable(cable_runs=0))
      and "or the words 'not modelled'" in bad(lambda: cable(cable_stiffness_n=''))
      and 'at most 1' in bad(lambda: cable(efficiency_per_pulley='1.2'))
      and 'routing_pulleys is not stated' in bad(lambda: cable(routing_pulleys=None))
      and 'radius_m at crossed axis' in bad(lambda: cable(passes_json=json.dumps([dict(axis_ref='shoulder', sign=1)])))
      and 'its own axis' in bad(lambda: cable(passes_json=json.dumps([dict(axis_ref='elbow', radius_m=0.02, sign=1)])))
      and 'state box_on' in bad(lambda: cable(box_on='')))


def mount(**k):
    base = dict(name='x', arm_ref='arm-x', axis_ref='wrist', drive_unit_ref='unit-1', variant='drive-at-joint',
                direction=1, zero_offset_rad=0.0, source=SRC)
    row(B.RoboticJointMount, **dict(base, **k))
    try:
        return MM.read(M, 'x')
    finally:
        del M.objectTables['RoboticJointMount']['x']


check('a mount is refused without its drive unit, its source, a direction of +1 or -1, a known variant, or exactly '
      'one row of that variant; and a mount that is not there is said to be not there',
      'does not state its drive_unit_ref' in bad(lambda: mount(drive_unit_ref=''))
      and 'does not state its source' in bad(lambda: mount(source=''))
      and 'does not state its direction' in bad(lambda: mount(direction=0))
      and 'it is one of cable-box, drive-at-joint' in bad(lambda: mount(variant='belt'))
      and 'has 0 JointMechanicalDriveMount rows' in bad(lambda: mount())
      and "no RoboticJointMount named 'nope'" in bad(lambda: MM.read(M, 'nope')))

# ---- an arm's mounts together
am = MM.arm_map([MM.read(M, 'sh'), MM.read(M, 'el')])
q = dict(shoulder=0.5, elbow=0.4)
sh = am['to_shafts'](q)
back = am['to_axes'](sh)
held = am['delta_axes'](dict(sh=0.2, el=0.0))
check('the elbow\'s cable crosses the shoulder on a 20 mm pulley, so the two are coupled, by hand: shafts = M (q - q0) '
      'with M = [[1, 0], [-2, -3]] (the elbow mount turns the other way). At shoulder 0.5 rad and elbow 0.4 rad '
      '(zero at 0.1) the shafts stand at 0.5 and -2 x 0.5 - 3 x 0.3 = %.2f rad, and the axes come back from the '
      'shafts exactly. Turning the shoulder 0.2 rad with the elbow\'s unit HELD moves the elbow by %.4f rad: the '
      'elbow\'s unit must turn to keep the elbow still, which an at-joint elbow never needs'
      % (sh['el'], held['elbow']),
      am['matrix'] == [[1.0, 0.0], [-2.0, -3.0]] and abs(sh['sh'] - 0.5) < 1e-12 and abs(sh['el'] - (-1.9)) < 1e-12
      and all(abs(back[k] - q[k]) < 1e-12 for k in q) and abs(held['shoulder'] - 0.2) < 1e-12
      and abs(held['elbow'] - (-0.4 / 3)) < 1e-12, (am['matrix'], sh, back, held))
row(B.RoboticJointMount, name='el', arm_ref='arm-a', axis_ref='elbow', drive_unit_ref='unit-1', variant='cable-box',
    direction=-1, zero_offset_rad=None, source=SRC)
am2 = MM.arm_map([MM.read(M, 'sh'), MM.read(M, 'el')])
d2 = am2['delta_axes'](dict(sh=0.0, el=0.3))
check('an axis whose zero is not known is not placed at 0: absolute angles are refused both ways, and a CHANGE of '
      'shaft angle still maps (the elbow\'s unit turning 0.3 rad moves the elbow %.2f rad)' % d2['elbow'],
      am2['zero_known'] is False and 'zero offset is not known' in bad(lambda: am2['to_axes'](dict(sh=0.0, el=0.0)))
      and 'zero offset is not known' in bad(lambda: am2['to_shafts'](q)) and abs(d2['elbow'] - (-0.1)) < 1e-12, d2)
row(B.RoboticJointMount, name='el', arm_ref='arm-a', axis_ref='elbow', drive_unit_ref='unit-1', variant='cable-box',
    direction=-1, zero_offset_rad=0.1, source=SRC)
check('an arm\'s mounts must make sense together: two mounts on one axis, and a cable crossing an axis no mount of the '
      'arm drives, are refused',
      'driven by more than one mount' in bad(lambda: MM.arm_map([MM.read(M, 'sh'), MM.read(M, 'sh')]))
      and "crosses axis 'shoulder', which no mount" in bad(lambda: MM.arm_map([MM.read(M, 'el')])))

# ---- the doors
call = {}
for a_ in S.SEED_ROBOT_MOUNT_ANALYSES:
    mod, fn = a_['callable_ref'].split(':')
    call[a_['name']] = getattr(importlib.import_module(mod), fn)
c1 = call['robot-mounts-check'](M, mount_name='el', rated_torque_nm='3.0', max_speed_rad_s=4.0)
c2 = call['robot-mounts-arm'](M, arm_ref='arm-a', axes=json.dumps(q))
c3 = call['robot-mounts-arm'](M, arm_ref='arm-a', shafts=dict(sh=0.5, el=-1.9))
check('the two doors are AnalysisDefinition rows with a one-call solution each, both marked read-only, and no mount is '
      'seeded (a pulley radius is a fact of one built arm). robot-mounts-check answers one mount; robot-mounts-arm '
      'reads every mount of an arm, names the coupled axes, and gives the shafts for the axes or the axes for the '
      'shafts; a refusal is an answer (ok False with the words)',
      sorted(call) == ['robot-mounts-arm', 'robot-mounts-check'] and len(S.SEED_ROBOT_MOUNT_SOLUTIONS) == 2
      and all(getattr(f, 'polari_read_only', False) is True for f in call.values())
      and all(rows == [] for n, _c, rows in S.ROBOT_MOUNTS_SEED_PAIRS if n in M.objectTables)
      and c1['ok'] and abs(c1['at_axis']['torque_nm'] - 8.4681) < 1e-9 and c1['variant'] == 'cable-box'
      and c2['ok'] and c2['coupled'] == ['shoulder'] and abs(c2['shafts_rad']['el'] + 1.9) < 1e-12
      and c3['ok'] and abs(c3['axes_rad']['elbow'] - 0.4) < 1e-12
      and call['robot-mounts-arm'](M, arm_ref='no-arm') == dict(ok=False, error="no RoboticJointMount states arm_ref 'no-arm'")
      and call['robot-mounts-check'](M, mount_name='el', rated_torque_nm='much')['ok'] is False, (c1, c2, c3))


def main():
    print('%d/%d checks passed' % (sum(ok), len(ok)))
    return 0 if all(ok) else 1


if __name__ == '__main__':
    sys.exit(main())
