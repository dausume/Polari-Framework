"""Pose-and-torque sample sets of an arm, in one shape whatever model made them, and their comparison.

Why: more than one model of the same arm is kept on purpose (Dustin, 2026-12-29: several models, cross-compared,
swapped "as needed for accuracy or simplicity"). A simple static sampler over the URDF skeleton lives in the econ side's
mech_pulleys; this file makes the same shape from a MuJoCo model (arm_reach.Arm), and compares any two sets.

THE SHAPE (mech_pulleys.custom.arm_samples' own, plus the keys marked +):
    {"arm": str,
     "joints": [{"name", "lower_rad", "upper_rad", "effort_nm", "velocity_rad_s",
                 + "axis_base": [x, y, z], + "anchor_base_m": [x, y, z]}, ... in chain order],
     "poses":   [[q rad per joint], ...],
     "torques": [[N m per joint], ...],
     "payload_kg": float,
     + "torque_meaning": str, + "model": {...}, + "gravity_base": [x, y, z] m/s^2, + "filter": {...}}

`torques` is the torque THE LOAD puts on each joint about the joint's own axis, positive along the axis: the arm's own
weight and a point payload at the tool point, at rest. It is minus what the joint's drive must give to hold the pose.
Nothing here has a default that stands for a measured or chosen value: the payload, the pose counts and the tolerance
of a comparison are the caller's.
"""
import itertools

import numpy as np

TORQUE_MEANING = ('torque the load (the arm\'s own weight and the point payload at the tool point) puts on each joint '
                  'about the joint\'s own axis, positive along the axis, at rest; minus the holding torque')
_PRIMES = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37)


def halton(n, dim):
    """n points of the Halton sequence in [0, 1)^dim (index 1..n; one prime base per dimension)."""
    if dim > len(_PRIMES):
        raise ValueError('halton: at most %d dimensions' % len(_PRIMES))
    out = np.zeros((n, dim))
    for k in range(dim):
        b = _PRIMES[k]
        for i in range(n):
            f, r, j = 1.0, 0.0, i + 1
            while j:
                f /= b
                r += f * (j % b)
                j //= b
            out[i, k] = r
    return out


def poses(lo, hi, n_inside, corners):
    """-> list of poses: n_inside Halton points inside the limits, then (corners) every corner of the limits' box."""
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    if lo.shape != hi.shape or lo.ndim != 1 or np.any(hi < lo):
        raise ValueError('poses: lower and upper limits, one per joint, lower <= upper')
    if not isinstance(n_inside, int) or n_inside < 0 or not isinstance(corners, bool):
        raise ValueError('poses: state n_inside (a count) and corners (True or False)')
    out = [list(lo + h * (hi - lo)) for h in halton(n_inside, len(lo))]
    if corners:
        out += [[(hi if b else lo)[k] for k, b in enumerate(bits)] for bits in itertools.product((0, 1), repeat=len(lo))]
    return out


# ---------------------------------------------------------------- from a MuJoCo model
def _own_pairs(arm, q):
    """Pairs of bodies in contact at pose q (penetrating or touching within the model's margin), as sorted name pairs.
    Every body of the model counts: the arm against itself, the other arm, the body it is mounted on."""
    m, d, mj = arm.m, arm.d, arm.mj
    d.qpos[:] = m.qpos0
    d.qpos[arm.qadr] = q
    d.qvel[:] = 0
    mj.mj_forward(m, d)
    out = set()
    for i in range(d.ncon):
        c = d.contact[i]
        if c.dist > 0:
            continue
        a = mj.mj_id2name(m, mj.mjtObj.mjOBJ_BODY, m.geom_bodyid[c.geom1]) or 'world'
        b = mj.mj_id2name(m, mj.mjtObj.mjOBJ_BODY, m.geom_bodyid[c.geom2]) or 'world'
        out.add(tuple(sorted((a, b))))
    return out


def base_frame(arm):
    """The frame the set's vectors are given in: the parent body of the arm's first joint, at the model's reference
    pose -> (R world<-base 3x3, origin world, body name)."""
    m, d, mj = arm.m, arm.d, arm.mj
    d.qpos[:] = m.qpos0
    mj.mj_forward(m, d)
    b = m.body_parentid[m.jnt_bodyid[arm.jids[0]]]
    return d.xmat[b].reshape(3, 3).copy(), d.xpos[b].copy(), mj.mj_id2name(m, mj.mjtObj.mjOBJ_BODY, b) or 'world'


def from_mujoco(arm, name, pose_list, payload_kg, model, drop_collisions, velocity_rad_s=None, carried=None):
    """A sample set from arm_reach.Arm at the given poses.
    payload_kg: the point payload at the tool point (None is refused: a set states its payload, 0.0 for none).
    model: dict saying where the model came from (repo, path, commit, licence, ...), stored as given.
    drop_collisions: True = poses where bodies of the model touch are left out (pairs that already touch at the
        model's reference pose are the model's own and do not count); False = every pose is kept, and counted.
    velocity_rad_s: per-joint speed limits if the caller holds them (MJCF carries none); None -> each joint's
        velocity_rad_s is None, which is 'not stated', never 0.
    carried: point masses fixed to bodies of the model besides the payload (a tool head and its coupling):
        [{'what', 'body', 'at_m', 'mass_kg'}], kept in the set under 'carried'. Their weight is in the torques; they
        have no shape here, so they touch nothing in the collision filter."""
    if payload_kg is None or payload_kg < 0:
        raise ValueError('from_mujoco: state payload_kg (0.0 for none)')
    if not isinstance(drop_collisions, bool):
        raise ValueError('from_mujoco: state drop_collisions (True or False)')
    m = arm.m
    n = len(arm.jids)
    if velocity_rad_s is not None and len(velocity_rad_s) != n:
        raise ValueError('from_mujoco: one velocity limit per joint')
    R, o, base = base_frame(arm)
    arm.d.qpos[:] = m.qpos0
    arm.mj.mj_forward(m, arm.d)
    joints = []
    for k, j in enumerate(arm.jids):
        fr = m.jnt_actfrcrange[j]
        act = [a for a in range(m.nu) if m.actuator_trnid[a][0] == j and m.actuator_forcelimited[a]]
        eff = float(fr[1]) if m.jnt_actfrclimited[j] and fr[1] > 0 else (float(m.actuator_forcerange[act[0]][1]) if act else None)
        joints.append(dict(name=arm.joint_names[k], lower_rad=float(arm.lo[k]), upper_rad=float(arm.hi[k]), effort_nm=eff,
                           velocity_rad_s=None if velocity_rad_s is None else float(velocity_rad_s[k]),
                           axis_base=[round(float(v), 6) for v in R.T @ arm.d.xaxis[j]],
                           anchor_base_m=[round(float(v), 6) for v in R.T @ (arm.d.xanchor[j] - o)]))
    at_rest = _own_pairs(arm, m.qpos0[arm.qadr])
    kept_q, kept_t, hit, pairs = [], [], 0, {}
    for q in pose_list:
        q = np.asarray(q, float)
        if q.shape != (n,) or np.any(q < arm.lo - 1e-9) or np.any(q > arm.hi + 1e-9):
            raise ValueError('from_mujoco: a pose outside the model\'s limits, or not one angle per joint: %s' % (q,))
        new = _own_pairs(arm, q) - at_rest
        if new:
            hit += 1
            for p in new:
                pairs[p] = pairs.get(p, 0) + 1
            if drop_collisions:
                continue
        kept_q.append([float(v) for v in q])
        kept_t.append([round(float(-v), 6) for v in arm.holding_torque(q, payload_kg, carried)])
    extra = {} if not carried else dict(carried=[dict(what=c.get('what'), body=c['body'], at_m=[float(v) for v in c['at_m']],
                                                     mass_kg=float(c['mass_kg'])) for c in carried])
    return dict(extra, arm=name, joints=joints, poses=kept_q, torques=kept_t, payload_kg=float(payload_kg), torque_meaning=TORQUE_MEANING,
                model=dict(model, kind='mujoco', statics='qfrc_bias at zero velocity + J^T of the payload\'s weight at the tool point',
                           tool_point=arm.tcp_basis, base_body=base),
                gravity_base=[round(float(v), 6) for v in R.T @ np.asarray(m.opt.gravity)],
                filter=dict(asked=len(pose_list), kept=len(kept_q), touching=hit, dropped=hit if drop_collisions else 0,
                            touching_at_reference=sorted('%s / %s' % p for p in at_rest),
                            pairs=sorted(('%s / %s' % p, c) for p, c in pairs.items())))


# ---------------------------------------------------------------- any two sets
def check(s):
    """A set of the shape above, checked -> (poses array, torques array). Raises ValueError on a malformed set."""
    for k in ('arm', 'joints', 'poses', 'torques', 'payload_kg'):
        if k not in s:
            raise ValueError('sample set: no %r' % k)
    n = len(s['joints'])
    q, t = np.asarray(s['poses'], float), np.asarray(s['torques'], float)
    if n == 0 or q.ndim != 2 or q.shape != t.shape or q.shape[1] != n:
        raise ValueError('sample set %r: poses and torques must both be (poses x %d joints)' % (s['arm'], n))
    if not np.all(np.isfinite(q)) or not np.all(np.isfinite(t)):
        raise ValueError('sample set %r: a pose or torque is not a number' % s['arm'])
    return q, t


def compare(a, b, pose_tol_rad):
    """Two sets AT THE SAME POSES, joint k of one against joint k of the other (chain order; the names may differ and
    are reported). pose_tol_rad: how far two poses may differ and still be the same pose (the caller's).
    -> dict(poses, payload_kg (both), stated_differ [(key, a's, b's)] for arm / payload / carried / gravity / torque meaning,
            limits_differ [...], joints [{names, max_abs_a, max_abs_b, max_diff_nm, rms_diff_nm,
            worst_pose, correlation, sign}]), where sign is 'same', 'opposite' (the axes point opposite ways: the sets
            agree once one joint's sign is turned) or 'unclear'. Nothing is turned or corrected here."""
    qa, ta = check(a)
    qb, tb = check(b)
    if qa.shape != qb.shape:
        raise ValueError('compare: %d poses of %d joints against %d of %d: evaluate both models at the same poses'
                         % (qa.shape + qb.shape))
    far = float(np.max(np.abs(qa - qb)))
    if far > pose_tol_rad:
        raise ValueError('compare: the poses differ by up to %g rad (allowed %g): not the same poses' % (far, pose_tol_rad))
    out, lim = [], []
    for k in range(qa.shape[1]):
        ja, jb = a['joints'][k], b['joints'][k]
        for f in ('lower_rad', 'upper_rad', 'effort_nm'):
            if ja.get(f) is not None and jb.get(f) is not None and abs(ja[f] - jb[f]) > 1e-4:
                lim.append((k, f, ja[f], jb[f]))
        x, y = ta[:, k], tb[:, k]
        sx, sy = float(np.std(x)), float(np.std(y))
        corr = float(np.mean((x - x.mean()) * (y - y.mean())) / (sx * sy)) if sx > 1e-9 and sy > 1e-9 else None
        sign = 'unclear' if corr is None or abs(corr) < 0.9 else 'same' if corr > 0 else 'opposite'
        diff = x - y if sign != 'opposite' else x + y
        out.append(dict(names=(ja['name'], jb['name']), max_abs_a=float(np.max(np.abs(x))), max_abs_b=float(np.max(np.abs(y))),
                        max_diff_nm=float(np.max(np.abs(diff))), rms_diff_nm=float(np.sqrt(np.mean(diff ** 2))),
                        worst_pose=int(np.argmax(np.abs(diff))), correlation=corr, sign=sign))
    # what the two sets STATE about themselves and do not share: two sets of other arms, payloads, carried masses, gravity
    # or torque meanings can agree number for number (or "disagree only in sign") by accident, and that must be seen
    stated = [(k, a.get(k), b.get(k)) for k in ('arm', 'payload_kg', 'carried', 'gravity_base', 'torque_meaning') if a.get(k) != b.get(k)]
    return dict(poses=int(qa.shape[0]), payload_kg=(a['payload_kg'], b['payload_kg']), limits_differ=lim, joints=out, stated_differ=stated)


def choose(sets, want):
    """The swap: one set out of several of the same arm, by the kind of model that made it ('mujoco', 'static-urdf', ...:
    each set's model['kind']). Exactly one must match; nothing is chosen by default."""
    arms = sorted({str(s.get('arm')) for s in sets})
    if len(arms) > 1:
        raise ValueError('choose: the sets are of different arms (%s): one arm at a time' % ', '.join(arms))
    hit = [s for s in sets if (s.get('model') or {}).get('kind') == want]
    if len(hit) != 1:
        raise ValueError('choose: %d sets of kind %r among %s' % (len(hit), want, [(s.get('model') or {}).get('kind') for s in sets]))
    return hit[0]


def build(key, root, n_inside, corners, payload_kg, drop_collisions):
    """The set of a registered arm (arm_models.ARMS[key], its model under <root>): n_inside Halton poses inside its
    limits, the limits' corners if asked, one payload. Every argument is the caller's; none has a default."""
    from materialsScience import arm_models as AM
    a = AM.ARMS[key]
    arm = AM.load(key, root)
    return from_mujoco(arm, key, poses(arm.lo, arm.hi, n_inside, corners), payload_kg,
                       dict(repo=a['repo'], path=a['path'], commit=a['commit'], licence=a['licence']), drop_collisions)


if __name__ == '__main__':
    import json
    import sys
    if len(sys.argv) != 7 or sys.argv[4] not in ('corners', 'no-corners') or sys.argv[6] not in ('drop', 'keep'):
        raise SystemExit('usage: python -m materialsScience.arm_samples <arm key> <models root> <poses inside> '
                         'corners|no-corners <payload kg> drop|keep   (the set is written to standard output)')
    json.dump(build(sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4] == 'corners', float(sys.argv[5]), sys.argv[6] == 'drop'),
              sys.stdout, separators=(',', ':'))
