"""
@module mech_pulleys.custom.arm_samples

Arc mpl (Dustin 2026-12-28: "arm-samplings of the arm at all angles it is meant to be capable of"). An arm row placed at
sets of joint angles, and the torque that weight puts on every joint there. STATICS ONLY: no motion, no inertia
forces, no friction, no contact. A simulation of the arm (isle's) gives the same kind of samples with those included
and can stand in for these.

  place     forward kinematics of a chain of turning joints: each joint's frame = its parent's x the fixed offset x
            a turn about its axis (Rodrigues)
  weight    torque on joint i = its axis . sum over every link further out of (mass centre - joint) x (mass x g),
            plus the carried load at the tip
  poses     a MechArmSampling row's function: a full grid between the limits, or a low-discrepancy set

@consumers mech_pulleys.mech_pulleys_seed (analysis mech-arm-samples), mech_pulleys.custom.pulley_system
"""
import importlib
import json
import math

import numpy as np


def _j(v):
    return json.loads(v) if isinstance(v, str) and v else (v or {})


def row(manager, cls, name):
    """a row as a dict: the live one, else the seed"""
    for r in ((getattr(manager, 'objectTables', {}) or {}).get(cls, {}) or {}).values() if manager is not None else ():
        if getattr(r, 'name', None) == name:
            return {k: getattr(r, k) for k in dir(r) if not k.startswith('_') and not callable(getattr(r, k))}
    from mech_pulleys import mech_pulleys_seed as S
    return next((dict(r) for r in S.SEEDS.get(cls, ()) if r['name'] == name), None)


def rows(manager, cls):
    live = [{k: getattr(r, k) for k in dir(r) if not k.startswith('_') and not callable(getattr(r, k))}
            for r in ((getattr(manager, 'objectTables', {}) or {}).get(cls, {}) or {}).values()] if manager is not None else []
    from mech_pulleys import mech_pulleys_seed as S
    return live or [dict(r) for r in S.SEEDS.get(cls, ())]


def call(ref):
    mod, fn = ref.split(':')
    return getattr(importlib.import_module(mod), fn)


def _rpy(r, p, y):
    cr, sr, cp, sp, cy, sy = math.cos(r), math.sin(r), math.cos(p), math.sin(p), math.cos(y), math.sin(y)
    return np.array([[cy * cp, cy * sp * sr - sy * cr, cy * sp * cr + sy * sr],
                     [sy * cp, sy * sp * sr + cy * cr, sy * sp * cr - cy * sr],
                     [-sp, cp * sr, cp * cr]])


def _turn(axis, q):
    a = np.asarray(axis, float)
    a = a / np.linalg.norm(a)
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + math.sin(q) * K + (1 - math.cos(q)) * K @ K


def chain(arm):
    """the arm row ready to place: joints base to tip with numpy offsets, links by name"""
    joints = _j(arm['joints_json'])
    links = {l['name']: l for l in _j(arm['links_json'])}
    for j in joints:
        j['_p'], j['_R'] = np.asarray(j['origin_m'], float), _rpy(*j.get('rpy_rad', (0.0, 0.0, 0.0)))
    return joints, links


def place(joints, q):
    """frames of every link at joint angles q: {link: (R, p)} in the base frame, and each joint's (origin, axis)"""
    frames = {joints[0]['parent']: (np.eye(3), np.zeros(3))}
    where = []
    for j, qi in zip(joints, q):
        Rp, pp = frames[j['parent']]
        p = pp + Rp @ j['_p']
        R0 = Rp @ j['_R']
        a = np.asarray(j['axis'], float)
        where.append((p, R0 @ (a / np.linalg.norm(a))))
        frames[j['child']] = (R0 @ _turn(j['axis'], qi), p)
    return frames, where


def gravity_torques(joints, links, q, down, g, payload_kg=0.0, tip=None):
    """torque (N m) weight puts on each joint at q, about the joint's own axis, positive along the axis"""
    frames, where = place(joints, q)
    loads = []                                           # (point, mass) of everything, with the link it rides on
    order = [joints[0]['parent']] + [j['child'] for j in joints]
    for name in order:
        l = links.get(name) or {}
        if l.get('mass_kg') and l.get('com_m') is not None:
            R, p = frames[name]
            loads.append((order.index(name), p + R @ np.asarray(l['com_m'], float), l['mass_kg']))
    if payload_kg and tip:
        R, p = frames[tip['link']]
        loads.append((order.index(tip['link']), p + R @ np.asarray(tip['at_m'], float), payload_kg))
    out = []
    for i, (p, a) in enumerate(where):
        t = np.zeros(3)
        for k, c, m in loads:
            if k > i:                                    # carried by this joint: every link after it
                t += np.cross(c - p, m * g * down)
        out.append(float(a @ t))
    return out


# ---------------------------------------------------------------- ways of choosing poses (MechArmSampling rows)

def poses_grid(joints, K):
    """every combination of `levels` evenly spaced angles per joint, limits included"""
    n = int(K['levels'])
    axes = [np.linspace(j['lower_rad'], j['upper_rad'], n) for j in joints]
    grid = np.stack(np.meshgrid(*axes, indexing='ij'), -1).reshape(-1, len(joints))
    return grid.tolist()


def _halton(i, base):
    f, r = 1.0, 0.0
    while i > 0:
        f /= base
        r += f * (i % base)
        i //= base
    return r


def poses_halton(joints, K):
    """`count` poses spread evenly through the joint ranges by the Halton sequence (one prime base per joint), with
    every corner of the ranges added when asked: the limits are where loads and cord wraps are most extreme"""
    primes = K['bases'][:len(joints)]
    out = [[j['lower_rad'] + _halton(i, b) * (j['upper_rad'] - j['lower_rad']) for j, b in zip(joints, primes)]
           for i in range(1, int(K['count']) + 1)]
    if K.get('corners'):
        out += poses_grid(joints, dict(levels=2))
    return out


def sampling(manager, name=''):
    """(the MechArmSampling row with its knob defaults, None) or (None, why); blank = the default row"""
    if name:
        r = row(manager, 'MechArmSampling', name)
    else:
        r = next((x for x in rows(manager, 'MechArmSampling') if x.get('is_default')), None)
    if r is None:
        return None, 'no MechArmSampling %r' % name
    return dict(r, knobs={k: v['default'] for k, v in _j(r['parameters_json']).items()}), None


LIMIT_TOL = 2e-3      # rad: how far an outside set's joint limits may sit from the arm row's and still be the same arm


def from_set(arm, D, name=''):
    """a pose-and-torque set made elsewhere (a physics model of the arm), as the same thing samples() returns.
    D: {joints [{name, lower_rad, upper_rad}], poses [[rad]], torques [[N m]], payload_kg, model {kind, ...}}: torque
    = what the load puts on each joint about its own axis, positive along the axis. Joints are matched IN ORDER and
    held to the arm row's limits; names may differ. -> (S, None) | (None, why)"""
    joints, links = chain(arm)
    dj = D.get('joints') or []
    if len(dj) != len(joints):
        return None, 'the set has %d joints, %s has %d' % (len(dj), arm['name'], len(joints))
    off = [j['name'] for j, d in zip(joints, dj) if abs(j['lower_rad'] - d['lower_rad']) > LIMIT_TOL
           or abs(j['upper_rad'] - d['upper_rad']) > LIMIT_TOL]
    if off:
        return None, 'the set\'s limits differ from the arm row\'s at %s: another arm, or its mirror' % off
    for d, j in zip(dj, joints):
        if d.get('axis_base') is not None and float(np.dot(d['axis_base'], _unit_axis(j))) < 0.999 and joints.index(j) == 0:
            return None, 'the first joint\'s axis differs: %s against %s' % (d['axis_base'], j['axis'])
    P, T = D.get('poses') or [], D.get('torques') or []
    if not P or len(P) != len(T) or any(len(q) != len(joints) for q in P):
        return None, 'the set needs as many torque rows as poses, each with one value per joint'
    model = D.get('model') or {}
    return dict(arm=arm, sampling=dict(name=name or 'outside-set', knobs={}), knobs={}, joints=joints, links=links,
                poses=[list(map(float, q)) for q in P], torques=[list(map(float, t)) for t in T],
                payload_kg=D.get('payload_kg'), origin=model.get('kind') or 'outside', model=model,
                filter=D.get('filter')), None


def _unit_axis(j):
    a = np.asarray(j['axis'], float)
    return a / np.linalg.norm(a)


def compare(S_a, S_b):
    """two sets at THE SAME poses, joint by joint: largest and rms difference of the load torque, whether they agree
    in sign where both are well away from zero"""
    A_, B_ = np.asarray(S_a['torques']), np.asarray(S_b['torques'])
    out = []
    for i, j in enumerate(S_a['joints']):
        a, b = A_[:, i], B_[:, i]
        big = (np.abs(a) > 0.1 * max(np.abs(a).max(), 1e-9)) & (np.abs(b) > 0.1 * max(np.abs(b).max(), 1e-9))
        agree = float(np.mean(np.sign(a[big]) == np.sign(b[big]))) if big.any() else None
        out.append(dict(joint=j['name'], a_worst_nm=float(np.abs(a).max()), b_worst_nm=float(np.abs(b).max()),
                        max_difference_nm=float(np.abs(a - b).max()), rms_difference_nm=float(np.sqrt(np.mean((a - b) ** 2))),
                        sign='same' if agree is not None and agree > 0.98 else 'opposite' if agree is not None
                        and agree < 0.02 else 'unclear'))
    return out


def static_at(S, payload_kg=None):
    """the arm row's own weight torques at the poses of another set: the static model beside an outside one"""
    arm = S['arm']
    grav = _j(arm['gravity_json'])
    down = np.asarray(grav['direction'], float)
    down = down / np.linalg.norm(down)
    pay = S.get('payload_kg') if payload_kg is None else payload_kg
    tq = [gravity_torques(S['joints'], S['links'], q, down, grav['g_m_s2'], pay or 0.0, _j(arm['tip_json']))
          for q in S['poses']]
    return dict(S, torques=tq, origin='static', payload_kg=pay)


def set_row(manager, name):
    r = row(manager, 'MechArmSampleSet', name)
    if r is None:
        return None, 'no MechArmSampleSet %r' % name
    D = _j(r['poses_json'])
    if not isinstance(D, dict) or not D.get('poses'):
        return None, '%s holds no poses of its own: it is regenerated from its sampling row' % name
    arm = row(manager, 'MechArmDefinition', r['arm_ref'])
    return from_set(arm, D, name)


def sample_set_load(manager=None, arm='', name='', set_json='', **_):
    """analysis mech-arm-sample-set-load: keep a set made elsewhere as a MechArmSampleSet row, and say how far it sits
    from the static model at the same poses"""
    arm = arm or 'mecharm-openarm-v2'
    a = row(manager, 'MechArmDefinition', arm)
    if a is None or not set_json or not name:
        return dict(ok=False, refusal='give the arm row, a name for the set and the set itself (set_json)')
    D = _j(set_json) if isinstance(set_json, str) else set_json
    S, why = from_set(a, D, name)
    if why:
        return dict(ok=False, refusal=why)
    js, cmp_ = summary(S), compare(S, static_at(S))
    out = dict(ok=True, name=name, arm=arm, origin=S['origin'], n_poses=len(S['poses']), payload_kg=S['payload_kg'],
               joints=js, against_static=cmp_, model=S['model'],
               basis='made outside this module (%s); compared with the arm row\'s own statics at the same poses: a = '
                     'the set, b = static' % S['origin'])
    if manager is not None:
        from mech_pulleys.objects.arm.MechArmSampleSet import MechArmSampleSet
        vals = dict(arm_ref=arm, sampling_ref='', origin=S['origin'], payload_kg=S['payload_kg'], n_poses=len(S['poses']),
                    joints_json=json.dumps(js), basis=json.dumps(dict(model=S['model'], filter=S.get('filter'),
                                                                      against_static=cmp_)),
                    poses_json=json.dumps(dict(joints=D['joints'], poses=S['poses'], torques=S['torques'],
                                               payload_kg=S['payload_kg'], model=S['model'])),
                    is_prior=False, provenance_id='mpl-2')
        r = next((x for x in manager.objectTables.get('MechArmSampleSet', {}).values() if x.name == name), None)
        if r is None:
            MechArmSampleSet(name=name, manager=manager, **vals)
            out['written'] = 'created'
        else:
            for k, v in vals.items():
                setattr(r, k, v)
            out['written'] = 'updated'
    return out


def samples(manager, arm_name, sampling_name='', payload_kg=None, knobs=None, sample_set=''):
    """(dict(arm, joints, poses [[rad]], torques [[N m]], payload_kg, ...), None) or (None, why). Regenerated, not
    read: the same rows give the same poses. With sample_set, the poses and torques of that kept outside set."""
    if sample_set:
        return set_row(manager, sample_set)
    arm = row(manager, 'MechArmDefinition', arm_name)
    if arm is None:
        return None, 'no MechArmDefinition %r' % arm_name
    S, why = sampling(manager, sampling_name)
    if why:
        return None, why
    joints, links = chain(arm)
    grav = _j(arm['gravity_json'])
    if not grav.get('direction'):
        return None, '%s states no direction of gravity' % arm_name
    pay = payload_kg if payload_kg is not None else _j(arm['payload_json']).get('kg')
    K = dict(S['knobs'], **(knobs or {}))
    poses = call(S['poses_ref'])(joints, K)
    down = np.asarray(grav['direction'], float)
    down = down / np.linalg.norm(down)
    tq = [gravity_torques(joints, links, q, down, grav['g_m_s2'], pay or 0.0, _j(arm['tip_json'])) for q in poses]
    return dict(arm=arm, sampling=S, knobs=K, joints=joints, links=links, poses=poses, torques=tq,
                payload_kg=pay, origin='static'), None


def summary(S):
    """per joint: the range of weight torque over the poses, the worst pose, against the joint's stated effort"""
    T = np.asarray(S['torques'])
    out = []
    for i, j in enumerate(S['joints']):
        k = int(np.argmax(np.abs(T[:, i])))
        worst = float(abs(T[k, i]))
        out.append(dict(joint=j['name'], torque_min_nm=float(T[:, i].min()), torque_max_nm=float(T[:, i].max()),
                        worst_abs_nm=worst, worst_pose={jj['name']: round(float(a), 4)
                                                        for jj, a in zip(S['joints'], S['poses'][k])},
                        effort_nm=j.get('effort_nm'),
                        share_of_effort=worst / j['effort_nm'] if j.get('effort_nm') else None))
    return out


def arm_samples(manager=None, arm='', sampling='', payload_kg='', write='', **_):
    """analysis mech-arm-samples"""
    arm = arm or 'mecharm-openarm-v2'
    pay = float(payload_kg) if payload_kg not in ('', None) else None
    S, why = samples(manager, arm, sampling or '', pay)
    if why:
        return dict(ok=False, refusal=why)
    js = summary(S)
    name = '%s/%s/%s' % (arm, S['sampling']['name'], 'no-load' if not S['payload_kg'] else '%gkg' % S['payload_kg'])
    out = dict(ok=True, name=name, arm=arm, sampling=S['sampling']['name'], knobs=S['knobs'], n_poses=len(S['poses']),
               payload_kg=S['payload_kg'], joints=js,
               payload_note=None if S['payload_kg'] else 'no load at the tip: the arm row states none and none was asked',
               basis='STATICS: weight only, from the arm row\'s link masses and mass centres; no motion, inertia '
                     'forces, friction or contact. Gravity %s' % _j(S['arm']['gravity_json']).get('basis'))
    if (write or 'yes') == 'yes' and manager is not None:
        from mech_pulleys.objects.arm.MechArmSampleSet import MechArmSampleSet
        vals = dict(arm_ref=arm, sampling_ref=S['sampling']['name'], origin='static', payload_kg=S['payload_kg'],
                    n_poses=len(S['poses']), joints_json=json.dumps(js), poses_json='[]', basis=out['basis'],
                    is_prior=False, provenance_id='mpl-1')
        r = next((x for x in manager.objectTables.get('MechArmSampleSet', {}).values() if x.name == name), None)
        if r is None:
            MechArmSampleSet(name=name, manager=manager, **vals)
            out['written'] = 'created'
        else:
            for k, v in vals.items():
                setattr(r, k, v)
            out['written'] = 'updated'
    return out
