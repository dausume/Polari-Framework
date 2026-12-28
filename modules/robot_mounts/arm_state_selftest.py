"""Selftest of robot_mounts.custom.arm_state: the arm's state object (RoboticArmState): which joints each drive unit
can be switched onto, which joint it is on, which joints are locked, which are directly mounted. Host only; every
number is a selftest choice.  From modules/:  PYTHONPATH=.:.. python3 -m robot_mounts.arm_state_selftest

Builds on mount_control_selftest (two switched joints on one simulated shared unit), adding a wrist with its own
drive unit at the joint.
"""
import contextlib
import io
import json
import sys

with contextlib.redirect_stdout(io.StringIO()):
    from robot_mounts import mount_control_selftest as R
from robot_mounts import robot_mounts_basis as B
from robot_mounts.custom import arm_state as AS

ok = []
M, G, ARM, UNIT = R.M, R.G, R.ARM, R.UNIT


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


check('the mount-control selftest this builds on passes (%d checks)' % len(R.ok), all(R.ok))
R.row(B.RoboticJointMount, name='dm-wrist', arm_ref=ARM, axis_ref='wrist', drive_unit_ref='unit-2', variant='drive-at-joint',
      direction=1, zero_offset_rad=0.0, source=R.SRC)
R.row(B.JointMechanicalDriveMount, name='dm-wrist-d', mount_ref='dm-wrist', body_on='forearm', output_on='hand',
      carries_link_load='yes', coupling='flange', source=R.SRC)
J = lambda st: {j['axis']: j for j in st['joints']}
U = lambda st: {u['unit']: u for u in st['units']}

s0 = AS.arm_state(M, ARM)
j0, u0 = J(s0), U(s0)
check('from the mount rows alone: the wrist is flagged DIRECTLY MOUNTED and always connected, with nothing that can '
      'select it; shoulder and elbow are selectable by the one unit %r, which can select exactly those two; and with '
      'no live report their state is not-known, their lock neither true nor false: nothing is taken as locked '
      'because nobody said otherwise' % UNIT,
      s0['directly_mounted'] == ['wrist'] and j0['wrist']['directly_mounted'] is True and j0['wrist']['state'] == 'always-connected'
      and j0['wrist']['selectable_by'] == [] and j0['wrist']['unit'] is None
      and all(j0[a]['selectable_by'] == [UNIT] and j0[a]['directly_mounted'] is False and j0[a]['state'] == 'not-known'
              and j0[a]['locked'] is None and j0[a]['loop'] == a for a in ('shoulder', 'elbow'))
      and u0[UNIT]['shared'] is True and sorted(u0[UNIT]['can_select']) == ['elbow', 'shoulder'] and u0[UNIT]['phase'] == 'not-known'
      and u0[None]['always_on'] == ['wrist'] and u0[None]['shared'] is False and s0['live_source'] == '' and s0['hazards'] == [], s0)

r = R.Rig(71)
r.share()
live = lambda: r.gw.facts()['shared']
keep = lambda t: AS.keep(M, ARM, live(), as_of=t, live_source='selftest gateway facts')
k0 = keep('t0')
again = keep('t1')
r.gw.select(UNIT, 'shoulder')
r.spin(G.SEND * 3)
k_mid = keep('t2')
r.spin(0.3)
k1 = keep('t3')
check('with the gateway\'s live report the row says what IS: at the start both joints locked and the unit on none; '
      'during the change the shoulder is `changing`; after it the shoulder is `selected` with its lock open and the '
      'elbow `locked`, and the unit\'s entry names the joint it is on. The row is written only when something changed '
      '(an unchanged state a period later is not rewritten)',
      k0['changed'] and [J(k0['state'])[a]['state'] for a in ('shoulder', 'elbow', 'wrist')] == ['locked', 'locked', 'always-connected']
      and U(k0['state'])[UNIT]['selected'] == '' and again['changed'] is False and M.objectTables['RoboticArmState'][ARM].as_of == 't3'
      and J(k_mid['state'])['shoulder']['state'] == 'changing' and J(k_mid['state'])['elbow']['state'] == 'locked'
      and J(k1['state'])['shoulder']['state'] == 'selected' and J(k1['state'])['shoulder']['locked'] is False
      and J(k1['state'])['elbow']['state'] == 'locked' and J(k1['state'])['elbow']['locked'] is True
      and U(k1['state'])[UNIT]['selected'] == 'shoulder' and U(k1['state'])[UNIT]['engaged'] == 'shoulder'
      and U(k1['state'])[UNIT]['phase'] == 'steady', (k0, k_mid, k1))
r.link['shoulder'].command(dict(name='shoulder', command_id=1, enable=False))
r.spin(0.2)
k2 = keep('t4')
r.sel.locked['elbow'] = False                         # the elbow's lock opens by itself
r.spin(G.SEND)                                        # read before the fault's own order to close it has taken effect
k3 = keep('t5')
check('the other states are told apart: the unit on the shoulder with the shoulder\'s lock closed is `engaged-locked`, '
      'not selected; a lock reported open with no unit on that joint is `free` and listed as a hazard, with the '
      'unit\'s fault (%s)' % '; '.join(k3['state']['hazards']),
      J(k2['state'])['shoulder']['state'] == 'engaged-locked' and U(k2['state'])[UNIT]['selected'] == ''
      and U(k2['state'])[UNIT]['engaged'] == 'shoulder' and J(k3['state'])['elbow']['state'] == 'free'
      and any('axis elbow: its lock is reported open' in h for h in k3['state']['hazards'])
      and any('is in fault' in h for h in k3['state']['hazards']) and U(k3['state'])[UNIT]['phase'] == 'fault', (k2, k3))
d = AS.arm_state_now(M, ARM)
del M.objectTables['RoboticArmState'][ARM]
d0 = AS.arm_state_now(M, ARM)
row = AS.keep(M, ARM)['state']
check('the door robot-mounts-arm-state is read-only and gives the kept row (as of %r, from %r); with no row kept it '
      'gives what the mount rows say, marked not kept; an unknown arm is an answer; a live report must say where '
      'it came from; the row\'s JSON is the state' % (d['as_of'], d['live_source']),
      AS.arm_state_now.polari_read_only is True and d['ok'] and d['kept'] and d['as_of'] == 't5'
      and d['directly_mounted'] == ['wrist'] and d0['ok'] and d0['kept'] is False and J(d0)['elbow']['state'] == 'not-known'
      and AS.arm_state_now(M, 'arm-none')['ok'] is False
      and 'say where it came from' in R.bad(lambda: AS.arm_state(M, ARM, live()))
      and json.loads(M.objectTables['RoboticArmState'][ARM].joints_json) == row['joints']
      and set(j['state'] for j in row['joints']) <= set(AS.STATES), (d, d0))

# ---- where each joint is, where it is wanted, and a joint moved from outside
check('during a change of joint the step under way is among the joint\'s pending actions (%r)' % J(k_mid['state'])['shoulder']['pending'],
      any(x.startswith('change of joint: ') for x in J(k_mid['state'])['shoulder']['pending'])
      and J(k1['state'])['shoulder']['pending'] == [])
ARM_D, TOL = 'arm-d', dict(shoulder=0.005, elbow=0.005)       # rad at the loop: selftest choices
for axis, direction, zero in (('shoulder', 1, 0.0), ('elbow', -1, 0.1)):
    R.row(B.RoboticJointMount, name='d-' + axis, arm_ref=ARM_D, axis_ref=axis, drive_unit_ref='unit-1', variant='drive-at-joint',
          direction=direction, zero_offset_rad=zero, binding_ref='%s-joint' % axis, source=R.SRC)
    R.row(B.JointMechanicalDriveMount, name='d-%s-d' % axis, mount_ref='d-' + axis, body_on='base', output_on='link', source=R.SRC)
d = R.Rig(72)                                            # two directly mounted joints, nothing shared
unit = {u.node: u for u in d.seg.drive_units}
reports = lambda: {l: ln.report() for l, ln in d.link.items()}
kd = lambda t, **k: AS.keep(M, ARM_D, as_of=t, live_source='selftest loop reports', loops=reports(), moved_tolerance=TOL, **k)
d.gw.receive(G.DEV.command_frame(d.gw.spec, 1, G.ST.command('shoulder', 1, setpoint=0.4, enable=True), device_id=3))
d.spin(1.0)
a0 = kd('t0', actions=dict(shoulder=['plan step raise: shoulder to 0.4']))
a1 = kd('t1', actions=dict(shoulder=['plan step raise: shoulder to 0.4']))
js, je = J(a0['state'])['shoulder'], J(a0['state'])['elbow']
check('each joint holds where it IS and where it is WANTED, from its loop\'s report: the shoulder, loop on, known %.4f and '
      'desired %.4f rad with the planned action pending; the elbow, loop off, known %.4f rad, no desired place, and '
      'where it stands is kept as its rest. At the axis the mount\'s direction and zero are applied (elbow: direction '
      '-1, zero 0.1, so %.4f rad). Nothing having moved, a period later the row is not rewritten'
      % (js['known'], js['desired'], je['known'], je['known_at_axis']),
      js['enabled'] is True and abs(js['known'] - 0.4) <= 2e-4 and js['desired'] == 0.4 and js['off_target'] is False
      and js['pending'] == ['plan step raise: shoulder to 0.4'] and js['directly_mounted'] and js['known_at_axis'] == js['known']
      and je['enabled'] is False and je['desired'] is None and je['error'] is None and je['rest_at'] == je['known']
      and je['moved_unasked'] is False and abs(je['known_at_axis'] - (0.1 - je['known'])) < 1e-12
      and a0['changed'] and a1['changed'] is False and a0['state']['hazards'] == [], (js, je))
unit[6].outside_torque_nm = 0.5                         # a hand on the forearm: N m at the elbow's shaft, its loop off
d.spin(0.2)
unit[6].outside_torque_nm = 0.0
d.spin(0.3)
a2 = kd('t2')
je2 = J(a2['state'])['elbow']
check('a joint moved from OUTSIDE is seen: with its loop off the elbow is pushed with 0.5 N m for 0.2 s; its sensor is still '
      'read, the state says it now stands at %.4f rad, %.4f from where it was left (rest kept at %.4f), flags it '
      '`moved_unasked` and lists it (%s). The shoulder is untouched'
      % (je2['known'], je2['known'] - je2['rest_at'], je2['rest_at'], '; '.join(a2['state']['hazards'])),
      a2['changed'] and je2['moved_unasked'] is True and je2['rest_at'] == je['rest_at'] and je2['known'] - je2['rest_at'] > 0.05
      and any('axis elbow has moved' in h for h in a2['state']['hazards']) and J(a2['state'])['shoulder']['off_target'] is False, je2)
unit[5].outside_torque_nm = 5.0                         # and a push against a joint whose loop is ON
d.spin(0.03)
a3 = kd('t3')
unit[5].outside_torque_nm = 0.0
d.spin(0.5)
a4 = kd('t4')
js3, js4 = J(a3['state'])['shoulder'], J(a4['state'])['shoulder']
check('a push against a joint whose loop is ON shows as known against desired: 5 N m at the shoulder puts it %.4f rad off '
      'its desired 0.4 (`off_target`) while the loop pushes back; released, it is back within tolerance (%.4f rad) and '
      'the flag clears. A tolerance not stated is not judged: the flag is then neither true nor false'
      % (-js3['error'], js4['known']),
      js3['off_target'] is True and abs(js3['error']) > 0.005 and js3['desired'] == 0.4 and js4['off_target'] is False
      and abs(js4['known'] - 0.4) <= 0.005
      and J(AS.arm_state(M, ARM_D, live_source='x', loops=reports()))['shoulder']['off_target'] is None
      and 'say where it came from' in R.bad(lambda: AS.arm_state(M, ARM_D, loops=reports())), (js3, js4))


def main():
    print('%d/%d checks passed' % (sum(ok), len(ok)))
    return 0 if all(ok) else 1


if __name__ == '__main__':
    sys.exit(main())
