"""
@module assembly_orchestrator.custom.ao_arm_layouts

SEVERAL KINDS OF ARM FOR ONE BENCH, all driven by our own open motors, compared on the same work (Dustin 2027-01-01: "straight down, scara, and six joint all sounds good so long as
we can feasibly make them"; "having many arms to try for different approaches is ideal"; "cannot fall back to closed source motors"). Nobody is the winner: each answer says which work an arm can do at all.

  rail_a(...)     plan A (joints 1, 2, 4, 6 of the OpenArm skeleton, the others stiff) on a rail along joint 1's axis
  six(...)        joints 1 to 6 of the same skeleton, joint 7 stiff
  scara(...)      a carriage that goes up and down a post, two links that swing flat, a hand that turns about the upright
                      -> a LAYOUT dict(name, joints [dict(name, kind 'turn' | 'slide', origin (4 x 4 from the joint before), axis, lo, hi)], tip (4 x 4), base (4 x 4))
  solve(layout, targets, ...)     targets [(at m, along unit, jaw unit or None)] -> [True | False]: many starts at once, damped least squares. False = not found, no proof that there is none
  work(...)       the kinds of work, as targets over a bench area       compare(layouts, kinds) -> {layout: {kind: share reached}}
  cord_pull(...)  the pull in a cord that turns a joint, without and with a last reduction at the joint
  scara_loads(...)   what the post, the carriage and the swinging joints of the scara must bear

NOT here: an arm striking itself, the bench or the work (ao_build_reach with a model of the arm does that); the way between two places; how stiff an arm is and how exactly it places; stretch and friction of cords and belts.
m, rad, N, N m, kg; pure (numpy).
"""
import math

import numpy as np

POS_TOL_M, DIR_TOL = 5e-4, math.radians(0.5)
DOWN = np.array([0.0, 0.0, -1.0])
#: the skeleton's tip: from the wrist's axis to the tips of our narrow fingers (arm_mounts.LINKS, hand: econ 2026-12-31)
HAND_M = 0.212


def _at(p, R=None):
    T = np.eye(4)
    T[:3, 3] = p
    if R is not None:
        T[:3, :3] = R
    return T


def turned(deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])


def _openarm(driven):
    """the OpenArm skeleton (mech_pulleys' row, from the maker's description), joints not in `driven` stiff at 0"""
    from mech_pulleys.custom import arm_samples as A
    joints, _ = A.chain(A.row(None, 'MechArmDefinition', 'mecharm-openarm-v2'))
    out, carry = [], np.eye(4)
    first = joints[0]['_p'] + joints[1]['_p']                       # the shoulder = joint 2's origin, taken as the arm's own zero
    for k, j in enumerate(joints):
        T = _at(j['_p'] - (first if k == 0 else 0.0), j['_R'])
        carry = carry @ T
        if j['name'] in driven:
            out.append(dict(name=j['name'], kind='turn', origin=carry, axis=np.asarray(j['axis'], float), lo=j['lower_rad'], hi=j['upper_rad']))
            carry = np.eye(4)
    return out, carry @ _at([0, 0, -HAND_M])


def rail_a(shoulder_m, run_m, yaw_deg):
    """run_m: how far the carriage goes, from the shoulder's place, along the rail. The rail lies along joint 1's axis, as arm_mounts.PLANE wants it"""
    joints, tip = _openarm(('joint1', 'joint2', 'joint4', 'joint6'))
    joints[0].update(lo=-math.pi, hi=math.pi)                        # our own drive on our own base plate: the maker's stop at 80 degrees is not there; everything behind joint 1 turns round its axis
    return dict(name='plan A on a rail', joints=[dict(name='rail', kind='slide', origin=np.eye(4), axis=np.array([0, 1.0, 0]), lo=-run_m / 2.0, hi=run_m / 2.0)] + joints, tip=tip, base=_at(shoulder_m, turned(yaw_deg)))


def six(shoulder_m, yaw_deg):
    joints, tip = _openarm(tuple('joint%d' % k for k in range(1, 7)))
    return dict(name='six joints', joints=joints, tip=tip, base=_at(shoulder_m, turned(yaw_deg)))


def scara(post_m, upper_m, fore_m, swing_deg, bend_deg, lift_m, hang_m):
    """post_m: the swinging joint's place, its links' height with the carriage at its lowest; hang_m: from the links down to the finger tips"""
    r = math.radians
    z = np.array([0, 0, 1.0])
    return dict(name='scara', joints=[dict(name='lift', kind='slide', origin=np.eye(4), axis=z, lo=0.0, hi=lift_m), dict(name='swing', kind='turn', origin=np.eye(4), axis=z, lo=-r(swing_deg), hi=r(swing_deg)),
                                      dict(name='elbow', kind='turn', origin=_at([upper_m, 0, 0]), axis=z, lo=-r(bend_deg), hi=r(bend_deg)), dict(name='hand', kind='turn', origin=_at([fore_m, 0, 0]), axis=z, lo=-math.pi, hi=math.pi)],
                tip=_at([0, 0, -hang_m]), base=_at(post_m, turned(90.0)))


def _rot(axis, q):
    K = np.array([[0, -axis[2], axis[1]], [axis[2], 0, -axis[0]], [-axis[1], axis[0], 0]])
    s, c = np.sin(q)[:, None, None], np.cos(q)[:, None, None]
    return np.eye(3) + s * K + (1 - c) * (K @ K)


def place(layout, Q):
    """Q (n, joints) -> tip places (n, 3), tip turns (n, 3, 3), and the Jacobian (n, 6, joints)"""
    n = len(Q)
    R, p, where = np.tile(layout['base'][:3, :3], (n, 1, 1)), np.tile(layout['base'][:3, 3], (n, 1)), []
    for k, j in enumerate(layout['joints']):
        p = p + R @ j['origin'][:3, 3]
        R = R @ j['origin'][:3, :3]
        a = R @ j['axis']
        where.append((p, a, j['kind']))
        if j['kind'] == 'slide':
            p = p + a * Q[:, k:k + 1]
        else:
            R = R @ _rot(j['axis'], Q[:, k])
    p = p + R @ layout['tip'][:3, 3]
    R = R @ layout['tip'][:3, :3]
    J = np.zeros((n, 6, len(where)))
    for k, (o, a, kind) in enumerate(where):
        if kind == 'slide':
            J[:, :3, k] = a
        else:
            J[:, :3, k], J[:, 3:, k] = np.cross(a, p - o), a
    return p, R, J


def solve(layout, targets, starts, steps, seed):
    """The jaws close along the hand's own x or y, whichever way the hand is screwed on: the better of the two is kept apart as `jaw_local` by the caller through layout['jaw']"""
    rng, m = np.random.default_rng(seed), len(targets)
    lo, hi = np.array([j['lo'] for j in layout['joints']]), np.array([j['hi'] for j in layout['joints']])
    P, Z = np.array([t[0] for t in targets], float), np.array([t[1] for t in targets], float)
    has = np.array([t[2] is not None for t in targets])
    Y = np.array([t[2] if t[2] is not None else [0, 0, 0] for t in targets], float)
    done, jaw = np.zeros(m, bool), np.asarray(layout.get('jaw', [1.0, 0, 0]), float)
    for s in range(starts):
        idx = np.flatnonzero(~done)
        if not len(idx):
            break
        Q = np.tile((lo + hi) / 2.0, (len(idx), 1)) if s == 0 else rng.uniform(lo, hi, (len(idx), len(lo)))
        for _ in range(steps):
            p, R, J = place(layout, Q)
            z, y = R @ DOWN, R @ jaw
            ep, er = P[idx] - p, np.cross(z, Z[idx])
            dot = np.sum(z * Z[idx], 1)
            back = dot < 0
            er[back] /= np.maximum(1e-9, np.linalg.norm(er[back], axis=1))[:, None]
            side = np.where(np.sum(y * Y[idx], 1) >= 0, 1.0, -1.0)[:, None]
            spin = np.sum(np.cross(y, Y[idx] * side) * Z[idx], 1) * has[idx]
            er = er + Z[idx] * spin[:, None]
            good = (np.linalg.norm(ep, axis=1) < POS_TOL_M) & (np.linalg.norm(er, axis=1) < DIR_TOL) & (dot > 0)
            if good.any():
                done[idx[good]] = True
                keep = ~good
                idx, Q, J, ep, er = idx[keep], Q[keep], J[keep], ep[keep], er[keep]
                if not len(idx):
                    break
            free = ~has[idx]                                        # turning about the tool is free where no jaw is asked for
            J = J.copy()
            J[:, 3:] *= 0.2
            er = er * 0.2
            zz = Z[idx]
            J[free, 3:] -= zz[free][:, :, None] * np.einsum('ni,nij->nj', zz[free], J[free, 3:])[:, None, :]
            e = np.concatenate([np.clip(ep, -0.08, 0.08), np.clip(er, -0.08, 0.08)], 1)
            A = J @ J.transpose(0, 2, 1) + 1e-4 * np.eye(6)
            dq = np.einsum('nji,nj->ni', J, np.linalg.solve(A, e[:, :, None])[:, :, 0])
            Q = np.clip(Q + np.clip(dq, -0.3, 0.3), lo, hi)
    return done


def work(area_m, levels_m, grid, tilts_deg):
    """kinds of work over an area [x, y] whose front left corner is 0, 0. Every kind is asked at every place of the grid and every level:
    screw down; part, one way round; part, any way round (8 ways, each counted); screw tilted so many degrees toward 8 sides, each counted"""
    pts = [np.array([(i + 0.5) * area_m[0] / grid[0], (k + 0.5) * area_m[1] / grid[1], z]) for z in levels_m for i in range(grid[0]) for k in range(grid[1])]
    flat = lambda a: np.array([math.cos(math.radians(a)), math.sin(math.radians(a)), 0.0])
    out = {'screw, straight down': [(p, DOWN, None) for p in pts], 'part, always the same way round': [(p, DOWN, flat(0)) for p in pts],
           'part, any way round': [(p, DOWN, flat(a)) for p in pts for a in np.arange(8) * 22.5]}
    for t in tilts_deg:
        s, c = math.sin(math.radians(t)), math.cos(math.radians(t))
        out['screw, tilted %g degrees' % t] = [(p, s * flat(a) + c * DOWN, None) for p in pts for a in np.arange(8) * 45.0]
    return out


def compare(layouts, kinds, starts, steps, seed):
    """{layout: {kind: share}}. A layout's hand may be screwed on two ways (jaws along its x or its y): the way that serves the one-way parts better is taken for it, and told"""
    out = {}
    for L in layouts:
        one = kinds['part, always the same way round']
        jaws = {n: float(solve(dict(L, jaw=v), one, starts, steps, seed).mean()) for n, v in (('x', [1.0, 0, 0]), ('y', [0, 1.0, 0]))}
        best = max(jaws, key=jaws.get)
        M = dict(L, jaw=dict(x=[1.0, 0, 0], y=[0, 1.0, 0])[best])
        out[L['name']] = dict({k: float(solve(M, t, starts, steps, seed).mean()) for k, t in kinds.items()}, jaws=best)
    return out


def cord_pull(torque_nm, pulley_mm, reduction, efficiency):
    """N in the pulling cord. reduction: what a gear at the joint makes of it (1 = the pulley sits on the joint itself); the cord then runs so many times as far"""
    if min(torque_nm, pulley_mm, reduction, efficiency) <= 0 or reduction < 1 or efficiency > 1:
        raise ValueError('cord_pull: torque, radius above 0, reduction 1 or more, efficiency above 0 and at most 1')
    return torque_nm / (pulley_mm / 1000.0) / reduction / efficiency


def scara_loads(held_kg, hand_kg, wrist_kg, fore_kg, upper_kg, carriage_kg, upper_m, fore_m, swing_rad_s2, guides_m, screw_lead_mm, screw_mm, friction, g=9.80665):
    """everything that swings as points and even bars. held: part and tool; wrist: what sits at the hand's joint; carriage: all that only goes up and down.
    guides_m: between the upper and lower guide of the carriage. friction: of the lift's screw in its nut; a trapezoidal thread of 30 degrees"""
    end, L = held_kg + hand_kg + wrist_kg, upper_m + fore_m
    tilt = g * (end * L + fore_kg * (upper_m + fore_m / 2.0) + upper_kg * upper_m / 2.0)
    inertia = end * L ** 2 + fore_kg * (fore_m ** 2 / 12.0 + (upper_m + fore_m / 2.0) ** 2) + upper_kg * upper_m ** 2 / 3.0
    elbow = end * fore_m ** 2 + fore_kg * fore_m ** 2 / 3.0
    lifted = end + fore_kg + upper_kg + carriage_kg
    pitch_r = (screw_mm - screw_lead_mm / 2.0) / 2000.0                 # one start: pitch = lead, the middle of the flanks half a pitch in
    lead = math.atan(screw_lead_mm / 1000.0 / (2 * math.pi * pitch_r))
    rub = math.atan(friction / math.cos(math.radians(15.0)))
    return dict(tilt_nm=tilt, guide_n=tilt / guides_m, swing_nm=inertia * swing_rad_s2, elbow_nm=elbow * swing_rad_s2, lifted_kg=lifted, screw_nm=lifted * g * pitch_r * math.tan(lead + rub), stays_up=lead < rub)


# ---- the screwdriver, and where its motor sits

#: tightening torque of steel screws, class 8.8, friction 0.12, at 80 % of the elastic limit, zinc plated (Atlas Copco's table of tightening torques, read through a search 2027-01-01, not at the page itself);
#: brass, plastic and heat-set inserts take far less: their makers say how much
TIGHTEN_NM = {'M3': 1.2, 'M4': 3.0, 'M5': 6.0, 'M6': 10.0, 'M8': 25.0}
PITCH_MM = {'M3': 0.5, 'M4': 0.7, 'M5': 0.8, 'M6': 1.0, 'M8': 1.25}                         # ISO 261, coarse


def driver(screw, long_mm, motor_w, way_efficiency, down_rpm, turn_share, loop_mm, bit_gear, hold_back_n):
    """a screwdriver whose motor gives motor_w at the far end of a loop (an endless cord or belt, for a cord wound on a drum runs out after a few turns) or of a shaft.
      down_rpm     how fast the bit turns while the screw runs in                turn_share   of the tightening torque that running in asks for (ASSUMED by the caller: it depends on thread and hole)
      loop_mm      radius of the loop's pulley at the head, bit_gear: reduction between that pulley and the bit; hold_back_n: the loop's slack side
    -> dict(turns, down_s, down_w (power at the motor while running in), down_ok, tight_nm, tight_rpm (the fastest it may turn at full torque with this motor), pull_n (the loop's tight side at full torque), loop_m_s, side_n (what both sides press on the
    head's pulley with), torque_back_nm: what the arm or the dock must hold against)"""
    if screw not in TIGHTEN_NM:
        raise ValueError('driver: no torque held for %r (known: %s)' % (screw, sorted(TIGHTEN_NM)))
    if min(long_mm, motor_w, down_rpm, loop_mm, hold_back_n) <= 0 or not 0 < way_efficiency <= 1 or not 0 < turn_share <= 1 or bit_gear < 1:
        raise ValueError('driver: lengths, power, speed and pull above 0; shares above 0 and at most 1; bit_gear 1 or more')
    nm, turns, w = TIGHTEN_NM[screw], long_mm / PITCH_MM[screw], down_rpm * 2 * math.pi / 60.0
    down_w = nm * turn_share * w / way_efficiency
    pull = nm / bit_gear / (loop_mm / 1000.0)
    return dict(turns=turns, down_s=turns / down_rpm * 60.0, down_w=down_w, down_ok=down_w <= motor_w, tight_nm=nm, tight_rpm=motor_w * way_efficiency / nm * 60.0 / (2 * math.pi), pull_n=pull + hold_back_n, side_n=pull + 2 * hold_back_n,
                loop_m_s=w * bit_gear * loop_mm / 1000.0, torque_back_nm=nm)


def lock_error(teeth, ratio, arm_m):
    """a joint let go by its motor is held by a toothed lock (robot_mounts' sleeve): how far from where it was wanted the tool may come to stand, half a tooth. teeth on the sleeve, ratio from the sleeve's shaft to the joint, arm_m from joint to tool"""
    if min(teeth, ratio, arm_m) <= 0:
        raise ValueError('lock_error: all above 0')
    return math.pi / teeth / ratio * arm_m
