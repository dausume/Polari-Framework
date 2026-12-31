"""Selftest of arm_samples (the MuJoCo part needs mujoco; a host without it runs the pure parts and says so). The arm is
written here, with a load torque that can be worked out by hand, so the test depends on no downloaded model.

    python -m materialsScience.selftest_arm_samples
"""
import copy
import os
import tempfile

import numpy as np

from materialsScience import arm_samples as S

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


def bad(fn):
    try:
        fn()
    except ValueError as e:
        return str(e)
    return ''


H = S.halton(4, 2)
P = S.poses([0.0, -1.0, 2.0], [1.0, 1.0, 2.5], 6, True)
check('poses: Halton points (base 2: 1/2, 1/4, 3/4, 1/8; base 3: 1/3, 2/3, 1/9, 4/9) scaled into the limits, then every '
      'corner of the limits\' box (6 + 2^3 = 14); the counts are the caller\'s (no default)',
      np.allclose(H[:, 0], [0.5, 0.25, 0.75, 0.125]) and np.allclose(H[:, 1], [1 / 3, 2 / 3, 1 / 9, 4 / 9]) and len(P) == 14
      and np.allclose(P[0], [0.5, -1 + 2 / 3, 2.1]) and P[6] == [0.0, -1.0, 2.0] and P[-1] == [1.0, 1.0, 2.5]
      and all(0 <= p[0] <= 1 and -1 <= p[1] <= 1 and 2 <= p[2] <= 2.5 for p in P)
      and 'state n_inside' in bad(lambda: S.poses([0], [1], None, True)) and 'lower <= upper' in bad(lambda: S.poses([1], [0], 1, True)))

J = lambda n: dict(name=n, lower_rad=-1.0, upper_rad=1.0, effort_nm=5.0, velocity_rad_s=None)
rng = np.random.default_rng(1)
Q = rng.uniform(-1, 1, (40, 3))
T = np.stack([3 * np.sin(Q[:, 0]), 2 * np.cos(Q[:, 1]), 0.5 * np.sin(Q[:, 2])], axis=1)
A = dict(arm='a', joints=[J('j1'), J('j2'), J('j3')], poses=Q.tolist(), torques=T.tolist(), payload_kg=1.0, model=dict(kind='mujoco'))
Tb = T.copy()
Tb[:, 0] += 0.25                         # an offset on joint 1
Tb[:, 1] *= -1                           # joint 2's axis points the other way
Tb[:, 2] = rng.uniform(-1, 1, 40)        # joint 3 unrelated
B = dict(arm='b', joints=[J('q1'), dict(J('q2'), effort_nm=7.0), J('q3')], poses=Q.tolist(), torques=Tb.tolist(), payload_kg=1.0,
         model=dict(kind='static-urdf'))
c = S.compare(A, B, 1e-9)
j1, j2, j3 = c['joints']
check('compare, two sets at the same poses, joint k against joint k: an offset of 0.25 N m on a joint is reported as that '
      'difference (max %.3f, rms %.3f, sign %s); a joint whose axis points the other way is reported as sign %r with the '
      'difference taken after turning it (%.2g), and nothing in either set is changed; an unrelated joint is %r; a limit '
      'that differs is listed (%s)'
      % (j1['max_diff_nm'], j1['rms_diff_nm'], j1['sign'], j2['sign'], j2['max_diff_nm'], j3['sign'], c['limits_differ']),
      abs(j1['max_diff_nm'] - 0.25) < 1e-9 and abs(j1['rms_diff_nm'] - 0.25) < 1e-9 and j1['sign'] == 'same' and j2['sign'] == 'opposite'
      and j2['max_diff_nm'] < 1e-9 and j3['sign'] == 'unclear' and c['limits_differ'] == [(1, 'effort_nm', 5.0, 7.0)]
      and j1['names'] == ('j1', 'q1') and c['poses'] == 40 and B['torques'] == Tb.tolist(), c)
B2 = copy.deepcopy(B)
B2['poses'][3][0] += 0.01
B3 = dict(B, poses=B['poses'][:-1], torques=B['torques'][:-1])
B4 = dict(B, torques=[[float('nan')] * 3] * 40)
check('compare refuses sets that are not at the same poses (one pose 0.01 rad off; one pose fewer) and a set with a '
      'torque that is not a number; the tolerance is the caller\'s',
      'not the same poses' in bad(lambda: S.compare(A, B2, 1e-6)) and S.compare(A, B2, 0.02)['poses'] == 40
      and 'same poses' in bad(lambda: S.compare(A, B3, 1e-6)) and 'not a number' in bad(lambda: S.compare(A, B4, 1e-6)))
Bs = dict(B, arm=A['arm'])                # B as a set of A's arm: choose swaps among sets of ONE arm
check('choose, the swap between models: one set by the kind of model that made it; none or several of a kind is refused, '
      'and nothing is chosen by default',
      S.choose([A, Bs], 'mujoco') is A and S.choose([A, Bs], 'static-urdf') is Bs and '0 sets' in bad(lambda: S.choose([A, Bs], 'rigid'))
      and '2 sets' in bad(lambda: S.choose([A, dict(Bs, model=dict(kind='mujoco'))], 'mujoco')))
# an independent review (2026-12-30): compare took sets of other arms, payloads, carried masses, gravity or torque meanings
# without a word (two such sets can agree number for number by accident), and choose picked among sets of different arms
A5 = dict(A, torque_meaning=S.TORQUE_MEANING, gravity_base=[0.0, 0.0, -9.81])
B5 = dict(B, payload_kg=2.0, carried=[dict(what='head', body='l6', at_m=[0.0, 0.0, 0.1], mass_kg=1.5)],      # selftest choice
          torque_meaning='holding torque (what the drive gives)', gravity_base=[0.0, 0.0, 9.81])               # selftest choice
sd5 = S.compare(A5, B5, 1e-9).get('stated_differ')                 # None (not stated at all) must FAIL below, not crash
sd5s = S.compare(A5, dict(A5, model=dict(kind='static-urdf')), 1e-9).get('stated_differ')
ch5 = bad(lambda: S.choose([A5, B5], 'mujoco'))
check('compare says what two sets state differently and choose refuses sets of different arms: %s differences stated (%s); '
      'between two sets of one arm %s; choose among arms %r and %r: %s'
      % (len(sd5) if sd5 is not None else 'no', ', '.join('%s %r against %r' % d for d in sd5 or ()),
         len(sd5s) if sd5s is not None else 'no', A5['arm'], B5['arm'], ch5 or 'one was chosen'),
      sd5 is not None and [d[0] for d in sd5] == ['arm', 'payload_kg', 'carried', 'gravity_base', 'torque_meaning']
      and sd5s == [] and 'different arms' in ch5, (sd5, sd5s, ch5))

try:
    import mujoco  # noqa: F401
except ImportError:
    mujoco = None
if mujoco is None:
    print('(mujoco not installed: the model checks were skipped)')
else:
    from materialsScience.arm_reach import Arm
    # two links in a vertical plane: joint axes +y, links along +x at q = 0, point masses at the links' ends; a post
    # stands where the second link swings into it
    M1, M2, L1, L2, G = 2.0, 0.5, 0.3, 0.2, 9.81
    XML = """<mujoco><compiler angle="radian"/><option gravity="0 0 -9.81"/><worldbody>
    <body name="post" pos="0.3 0 -0.2"><geom name="post" type="box" size="0.03 0.03 0.03"/></body>
    <body name="base" pos="0 0 0"><geom type="sphere" size="0.01" contype="0" conaffinity="0" mass="1"/>
     <body name="l1"><joint name="j1" axis="0 1 0" range="-1.5 1.5" actuatorfrcrange="-12 12"/>
      <geom type="sphere" size="0.01" pos="%g 0 0" mass="%g" contype="0" conaffinity="0"/>
      <body name="l2" pos="%g 0 0"><joint name="j2" axis="0 1 0" range="-1.5 1.5" actuatorfrcrange="-4 4"/>
       <geom type="sphere" size="0.02" pos="%g 0 0" mass="%g"/><site name="tcp" pos="%g 0 0"/></body></body></body>
    </worldbody></mujoco>""" % (L1, M1, L1, L2, M2, L2)
    path = os.path.join(tempfile.mkdtemp(), 'arm.xml')
    open(path, 'w').write(XML)
    arm = Arm(path, joints=['j1', 'j2'])
    PAY = 0.4
    s0 = S.from_mujoco(arm, 'two-link', [[0.0, 0.0]], PAY, dict(repo='written in the selftest'), False)
    # at q = 0 everything lies along +x and weighs along -z: r x F = x * (-z) = +y, so the load turns each joint about +y
    w2 = (M2 + PAY) * G * L2
    w1 = M1 * G * L1 + (M2 + PAY) * G * (L1 + L2)
    t0 = s0['torques'][0]
    check('from a MuJoCo model, the meaning and sign of a torque: for two links lying along +x with joint axes +y, the load '
          '(weights along -z, and a %.1f kg payload at the tool point) turns each joint about +y, and the set gives '
          '+%.4f and +%.4f N m, the values worked out by hand (%.4f, %.4f); minus the holding torque. The joints carry '
          'the model\'s limits and its stated force limit (12 and 4 N m), a speed limit the model does not state is '
          'None (never 0), and gravity is given in the base body\'s frame'
          % (PAY, t0[0], t0[1], w1, w2),
          abs(t0[0] - w1) < 1e-5 and abs(t0[1] - w2) < 1e-5 and np.allclose(-np.array(t0), arm.holding_torque(np.zeros(2), PAY), atol=1e-6)
          and [j['effort_nm'] for j in s0['joints']] == [12.0, 4.0] and s0['joints'][0]['velocity_rad_s'] is None
          and s0['joints'][1]['axis_base'] == [0.0, 1.0, 0.0] and s0['joints'][1]['anchor_base_m'] == [L1, 0.0, 0.0]
          and s0['gravity_base'] == [0.0, 0.0, -9.81] and s0['model']['kind'] == 'mujoco' and s0['model']['base_body'] == 'base'
          and s0['torque_meaning'] == S.TORQUE_MEANING, (t0, w1, w2, s0['joints']))
    # a head carried on the second link: 0.3 kg at 0.05 m beyond the tool point, 0.1 kg at the tool point
    CAR = [dict(what='head', body='l2', at_m=[L2 + 0.05, 0.0, 0.0], mass_kg=0.3), dict(what='coupling', body='l2', at_m=[L2, 0.0, 0.0], mass_kg=0.1)]
    s1 = S.from_mujoco(arm, 'two-link', [[0.0, 0.0]], PAY, {}, False, carried=CAR)
    e2 = 0.3 * G * (L2 + 0.05) + 0.1 * G * L2
    e1 = 0.3 * G * (L1 + L2 + 0.05) + 0.1 * G * (L1 + L2)
    check('masses carried on a link besides the payload (a tool head and its coupling): each adds its weight at its own '
          'place, +%.4f and +%.4f N m by hand, and the set keeps the list; a carried mass that is not stated is refused, '
          'not taken as 0; a set made without any has no such key' % (e1, e2),
          abs(s1['torques'][0][0] - w1 - e1) < 1e-5 and abs(s1['torques'][0][1] - w2 - e2) < 1e-5 and len(s1['carried']) == 2
          and s1['carried'][0]['mass_kg'] == 0.3 and 'carried' not in s0
          and 'not taken as 0' in bad(lambda: S.from_mujoco(arm, 'two-link', [[0.0, 0.0]], PAY, {}, False,
                                                             carried=[dict(body='l2', at_m=[0, 0, 0], mass_kg=None)]))
          and 'no body' in bad(lambda: arm.holding_torque(np.zeros(2), PAY, [dict(body='nope', at_m=[0, 0, 0], mass_kg=1.0)])),
          (s1['torques'], e1, e2))
    # the second link reaches the post when the first is level and the second points down
    PP = [[0.0, 0.0], [0.0, 1.5], [0.5, -0.5], [-1.0, 0.3]]
    keep = S.from_mujoco(arm, 'two-link', PP, 0.0, {}, False)
    drop = S.from_mujoco(arm, 'two-link', PP, 0.0, {}, True)
    check('poses where bodies of the model touch: counted when every pose is kept (%d of %d, pair %s), left out when asked '
          '(%d kept, %d dropped), and the two sets agree on the poses both hold; a payload must be stated, a pose outside '
          'the limits is refused'
          % (keep['filter']['touching'], len(PP), keep['filter']['pairs'], drop['filter']['kept'], drop['filter']['dropped']),
          keep['filter'] == dict(asked=4, kept=4, touching=1, dropped=0, touching_at_reference=[], pairs=[('l2 / post', 1)])
          and drop['filter']['kept'] == 3 and drop['filter']['dropped'] == 1 and drop['poses'] == [PP[0], PP[2], PP[3]]
          and drop['torques'] == [keep['torques'][0], keep['torques'][2], keep['torques'][3]]
          and 'state payload_kg' in bad(lambda: S.from_mujoco(arm, 'x', PP, None, {}, False))
          and 'state drop_collisions' in bad(lambda: S.from_mujoco(arm, 'x', PP, 0.0, {}, None))
          and 'outside the model' in bad(lambda: S.from_mujoco(arm, 'x', [[2.0, 0.0]], 0.0, {}, False)), (keep['filter'], drop['filter']))
    # the same arm from a second, simpler model: the hand statics above, at every pose
    QQ = S.poses(arm.lo, arm.hi, 30, True)
    mj = S.from_mujoco(arm, 'two-link', QQ, PAY, {}, False)
    hand = dict(arm='two-link', joints=[dict(j, name='hand-' + j['name']) for j in mj['joints']], poses=QQ, payload_kg=PAY,
                model=dict(kind='static-urdf'),
                torques=[[M1 * G * L1 * np.cos(q[0]) + (M2 + PAY) * G * (L1 * np.cos(q[0]) + L2 * np.cos(q[0] + q[1])),
                          (M2 + PAY) * G * L2 * np.cos(q[0] + q[1])] for q in QQ])
    cc = S.compare(mj, hand, 1e-12)
    check('two models of one arm, cross-compared: the MuJoCo set and statics worked out by hand agree at all %d poses '
          '(largest difference %.2g N m, both signs "same"), and either can be chosen by its kind'
          % (cc['poses'], max(j['max_diff_nm'] for j in cc['joints'])),
          cc['poses'] == 34 and all(j['max_diff_nm'] < 1e-5 and j['sign'] == 'same' for j in cc['joints'])
          and S.choose([mj, hand], 'static-urdf') is hand and S.choose([mj, hand], 'mujoco') is mj, cc)

print('%d/%d checks passed' % (sum(ok), len(ok)))
raise SystemExit(0 if all(ok) else 1)
