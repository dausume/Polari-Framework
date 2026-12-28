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


def main():
    print('%d/%d checks passed' % (sum(ok), len(ok)))
    return 0 if all(ok) else 1


if __name__ == '__main__':
    sys.exit(main())
