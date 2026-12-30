"""Selftest of assembly_orchestrator.custom.ao_clear on REAL geometry: the OpenArm v2 model's two arms on one pedestal
(openarm_left_joint1..7, openarm_right_joint1..7), the paper answer of may_meet held against MuJoCo's own geometry.
Needs mujoco and the downloaded model, which is NOT in this repository:

    ARM_MODEL_ROOT=<dir holding openarm_mujoco>  PYTHONPATH=.:.. python3 -m assembly_orchestrator.ao_clear_mujoco_selftest

What is the model's and what is this selftest's:
  the arms, their joints and limits, every geom          the maker's model, v2/pedestal/pedestal.xml (materialsScience
                                                          .arm_models 'openarm-right-v2'; that file holds BOTH arms)
  the spheres (reach)                                     built from the model: every geom of every body moved by an arm's
                                                          joints (the bodies downstream of its joint 1, hand and fingers
                                                          included) is covered by its bounding sphere, at the geom's world
                                                          position with radius m.geom_rbound (MuJoCo's bounding-sphere
                                                          radius of the geom). Those are merged per body: one sphere per
                                                          body that holds all its geoms' bounding spheres. A finger turns
                                                          on its own hinge, which no plan pose states: its sphere is put
                                                          in the hand's frame and holds the finger's geoms over its WHOLE
                                                          range, so the cover holds open or closed
  lever_m                                                 from the model: the sum of the distances along the chain (sound
                                                          at every pose), shown above the sampled maximum
  stray_rad, clearance, counts, seeds, sweep steps        choices of this selftest, each commented as such
  the truth                                               mujoco.mj_geomDistance between the two arms' geoms (MuJoCo takes
                                                          a mesh as its convex hull, so this is at most the distance
                                                          between the meshes themselves), searched over BOTH arms' moves
                                                          at once (nothing orders them) by a branch-and-bound sweep whose
                                                          bound between sweep points is stated (see truth())
Not compared: an arm against the pedestal, the other arm's fixed base link or itself (may_meet is between devices).
"""
import math
import os
import sys
import time

ok = []


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


try:
    import mujoco
    import numpy as np
except ImportError as exc:
    print('SKIPPED mujoco (or numpy) is not here: %s' % exc)
    sys.exit(1)

from assembly_orchestrator.custom import ao_clear as CL
from materialsScience import arm_models

ROOT = os.environ.get('ARM_MODEL_ROOT', '')
KEY = 'openarm-right-v2'                                  # its file, v2/pedestal/pedestal.xml, holds both arms
XML = os.path.join(ROOT, arm_models.ARMS[KEY]['fetched'], arm_models.ARMS[KEY]['path'])
if not ROOT or not os.path.exists(XML):
    print('SKIPPED the arm model is not here: state ARM_MODEL_ROOT (the directory that holds %s)' % arm_models.ARMS[KEY]['fetched'])
    sys.exit(1)
m = mujoco.MjModel.from_xml_path(XML)
JNT, BODY, GEOM = mujoco.mjtObj.mjOBJ_JOINT, mujoco.mjtObj.mjOBJ_BODY, mujoco.mjtObj.mjOBJ_GEOM
SIDES = ('left', 'right')
JOINTS = {s: ['openarm_%s_joint%d' % (s, i) for i in range(1, 8)] for s in SIDES}
missing = [j for s in SIDES for j in JOINTS[s] if mujoco.mj_name2id(m, JNT, j) < 0]
if missing:
    print('SKIPPED %s does not hold both arms (no %s)' % (XML, ', '.join(missing)))
    sys.exit(1)

SEED = 20261230              # selftest choice
CLEAR = 0.05                 # selftest choice: the clearance asked between the two arms (m)
N_COVER = 60                 # selftest choice: random poses at which the cover is checked
N_PLANS = 300                # selftest choice: random two-arm plans (the whole selftest ran in about 130 s in the capped container)
SAMPLES = 20                 # selftest choice: may_meet's samples for the main comparison
SAMPLE_SET = (5, 20, 80)     # selftest choice: the sample counts compared
N_SET = 40                   # selftest choice: how many of the plans are run at each of those counts
FINGER_K = 9                 # selftest choice: finger angles at which a finger's geoms are placed in the hand's frame
H0 = 0.1                     # selftest choice: first sweep step along each arm's path (rad of summed joint motion)
TOL = 0.005                  # selftest choice: the sweep stops refining once it cannot improve its least distance by more (m)
DMAX = 1.0                   # selftest choice: mj_geomDistance looks no farther (m)
MAX_LEVEL, MAX_CELLS = 12, 40000   # selftest choices: how often the sweep halves its cells at most, and how many cells it holds
EXACT_PER_LEVEL = 40         # selftest choice: mj_geomDistance looks per sweep level at most
MOVE_RAD = 0.3               # selftest choice: a random move goes at most this far on each joint (rad)
POOL = 300                   # selftest choice: candidate poses per arm for the constructed cases
ASIDE_RAD = 0.1              # selftest choice: how far each joint goes in the constructed case's work on its own side (rad)
# selftest choice for stray_rad, every joint: 0.04 rad, the following-error guard of the tool scene on this arm's right
# side, modules/robot_mounts/tool_scene_mujoco_selftest.py:466-467 (LIM = GUARD_X x the worst ordinary lag of any joint,
# GUARD_X = 3; measured 0.0396 rad in a run of that selftest), rounded up
STRAY = 0.04


def jid(n):
    return mujoco.mj_name2id(m, JNT, n)


def name(kind, i):
    return mujoco.mj_id2name(m, kind, i)


def subtree(b0):
    out = []
    for b in range(m.nbody):
        a = b
        while a != 0 and a != b0:
            a = int(m.body_parentid[a])
        if a == b0:
            out.append(b)
    return out


ARM = {}
for s in SIDES:
    ids = [jid(j) for j in JOINTS[s]]
    bodies = subtree(int(m.jnt_bodyid[ids[0]]))
    fingers = [j for j in range(m.njnt) if int(m.jnt_bodyid[j]) in bodies and j not in ids]
    ARM[s] = dict(ids=ids, qadr=[int(m.jnt_qposadr[j]) for j in ids], lo=np.array([m.jnt_range[j][0] for j in ids]),
                  hi=np.array([m.jnt_range[j][1] for j in ids]), bodies=bodies, fingers=fingers,
                  geoms=[g for g in range(m.ngeom) if int(m.geom_bodyid[g]) in bodies])
SHARED = set(ARM['left']['bodies']) & set(ARM['right']['bodies'])
for s in SIDES:
    for j in ARM[s]['fingers']:
        if m.jnt_type[j] != mujoco.mjtJoint.mjJNT_HINGE or not m.jnt_limited[j]:
            print('SKIPPED %s: finger joint %s is not a limited hinge; the finger cover below is made for one' % (XML, name(JNT, j)))
            sys.exit(1)


def enclose(pts, rads):
    """One sphere holding the spheres (pts[i], rads[i]): centre the middle of their box, radius the farthest reach."""
    pts, rads = np.asarray(pts, float), np.asarray(rads, float)
    c = 0.5 * ((pts - rads[:, None]).min(0) + (pts + rads[:, None]).max(0))
    return c, float((np.linalg.norm(pts - c, axis=1) + rads).max())


def local(d, b, p):
    return d.xmat[b].reshape(3, 3).T @ (np.asarray(p) - d.xpos[b])


def build_spheres(s):
    """[(body the sphere rides on, centre in that body's frame, radius, the bodies whose geoms it holds)]."""
    A, d = ARM[s], mujoco.MjData(m)
    out = []
    finger_bodies = {int(m.jnt_bodyid[j]): j for j in A['fingers']}
    for b in A['bodies']:
        gs = [g for g in A['geoms'] if int(m.geom_bodyid[g]) == b]
        if not gs:
            continue
        if b not in finger_bodies:
            out.append((b,) + enclose([m.geom_pos[g] for g in gs], [m.geom_rbound[g] for g in gs]) + ([b],))
            continue
        j, parent = finger_bodies[b], int(m.body_parentid[b])
        lo, hi = m.jnt_range[j]
        step = (hi - lo) / (FINGER_K - 1)
        pts, rads = [], []
        for k in range(FINGER_K):
            d.qpos[:] = m.qpos0
            d.qpos[m.jnt_qposadr[j]] = lo + k * step
            mujoco.mj_kinematics(m, d)
            axis_at = d.xanchor[j]
            for g in gs:
                rho = np.linalg.norm(d.geom_xpos[g] - axis_at)             # the geom centre's distance from the finger's axis (at most)
                pts.append(local(d, parent, d.geom_xpos[g]))
                rads.append(m.geom_rbound[g] + rho * step / 2)             # grown by what it moves to the nearest placed angle
        out.append((parent,) + enclose(pts, rads) + ([b],))
    return out


for s in SIDES:
    ARM[s]['spheres'] = SP_ = build_spheres(s)
    ARM[s]['sb'] = np.array([x[0] for x in SP_])
    ARM[s]['sc'] = np.array([x[1] for x in SP_])
    ARM[s]['sr'] = np.array([x[2] for x in SP_])
    ARM[s]['d'] = mujoco.MjData(m)


def set_arm(d, s, q, fingers=None):
    for a, v in zip(ARM[s]['qadr'], q):
        d.qpos[a] = v
    for j, v in (fingers or {}).items():
        d.qpos[m.jnt_qposadr[j]] = v


def centres(s, q, fingers=None):
    """The arm's sphere centres (world) at joint values q (fingers at the model's qpos0 unless stated)."""
    A = ARM[s]
    d = A['d']
    d.qpos[:] = m.qpos0
    set_arm(d, s, q, fingers)
    mujoco.mj_kinematics(m, d)
    R = d.xmat[A['sb']].reshape(-1, 3, 3)
    return d.xpos[A['sb']] + np.einsum('kij,kj->ki', R, A['sc'])


def reach_of(s):
    names = JOINTS[s]
    r = ARM[s]['sr']

    def reach(pose):
        C = centres(s, [pose[j] for j in names])
        return [(tuple(float(v) for v in C[k]), float(r[k])) for k in range(len(r))]
    return reach


REACH = {s: reach_of(s) for s in SIDES}
rng = np.random.default_rng(SEED)


def rand_q(s):
    return ARM[s]['lo'] + rng.random(7) * (ARM[s]['hi'] - ARM[s]['lo'])


def rand_fingers(s):
    return {j: m.jnt_range[j][0] + rng.random() * (m.jnt_range[j][1] - m.jnt_range[j][0]) for j in ARM[s]['fingers']}


# ---- 1. the cover
dC = mujoco.MjData(m)
worst, nverts, sample_q = {}, {}, {s: [] for s in SIDES}
for s in SIDES:
    A = ARM[s]
    slack_bs, slack_v, nv = float('inf'), float('inf'), 0
    holder = {b: k for k, x in enumerate(A['spheres']) for b in x[3]}
    for _ in range(N_COVER):
        q, fq = rand_q(s), rand_fingers(s)
        sample_q[s].append(q)
        C = centres(s, q, fq)
        dC.qpos[:] = m.qpos0
        set_arm(dC, s, q, fq)
        mujoco.mj_kinematics(m, dC)
        for g in A['geoms']:
            k = holder[int(m.geom_bodyid[g])]
            slack_bs = min(slack_bs, A['sr'][k] - (np.linalg.norm(dC.geom_xpos[g] - C[k]) + m.geom_rbound[g]))
            if m.geom_type[g] == mujoco.mjtGeom.mjGEOM_MESH:
                mi = int(m.geom_dataid[g])
                V = m.mesh_vert[m.mesh_vertadr[mi]:m.mesh_vertadr[mi] + m.mesh_vertnum[mi]]
                W = dC.geom_xpos[g] + V @ dC.geom_xmat[g].reshape(3, 3).T
                slack_v = min(slack_v, float(A['sr'][k] - np.linalg.norm(W - C[k], axis=1).max()))
                nv += len(V)
    worst[s], nverts[s] = (0.0 if abs(slack_bs) < 1e-9 else slack_bs, slack_v), nv
types = sorted({int(m.geom_type[g]) for s in SIDES for g in ARM[s]['geoms']})
big = max(((m.geom_rbound[g], name(GEOM, g)) for s in SIDES for g in ARM[s]['geoms']))
check('the cover is true: at %d random poses per arm within the joint limits, the fingers anywhere in their range (seed %d), '
      'every geom\'s bounding sphere lies inside its body\'s sphere (least room left: left %.4f m, right %.4f m; 0 where a geom sets its body\'s sphere) and so does '
      'every vertex of every mesh geom (%d / %d vertex placings; least room: left %.4f m, right %.4f m). Each arm is %d / %d '
      'spheres over %d / %d geoms of %d / %d moving bodies, the largest sphere %.3f / %.3f m in radius (the largest single '
      'geom bounding sphere: %s, %.3f m); geom types on the arms: %s'
      % (N_COVER, SEED, worst['left'][0], worst['right'][0], nverts['left'], nverts['right'], worst['left'][1], worst['right'][1],
         len(ARM['left']['sr']), len(ARM['right']['sr']), len(ARM['left']['geoms']), len(ARM['right']['geoms']),
         len(ARM['left']['bodies']), len(ARM['right']['bodies']), ARM['left']['sr'].max(), ARM['right']['sr'].max(), big[1], big[0],
         ', '.join(str(mujoco.mjtGeom(t)).split('.')[-1] for t in types)),
      all(worst[s][0] >= -1e-9 and worst[s][1] >= -1e-9 for s in SIDES) and not SHARED, (worst, SHARED))


# ---- 2. lever_m
def chain_bound(s):
    """For every joint k and sphere: the sum of the distances from joint k's anchor to the next joint's anchor ... to the
    last joint above the sphere's body, plus that joint's anchor to the centre. Each distance is fixed by the model (two
    points of one rigid body, or a point on the turning joint's own axis), so the sum holds at every pose; a distance
    from an axis is no more than the distance from a point on it."""
    A, d = ARM[s], mujoco.MjData(m)
    d.qpos[:] = m.qpos0                     # any pose gives the same distances; the model's qpos0
    mujoco.mj_kinematics(m, d)
    a = [d.xanchor[j].copy() for j in A['ids']]
    C = d.xpos[A['sb']] + np.einsum('kij,kj->ki', d.xmat[A['sb']].reshape(-1, 3, 3), A['sc'])
    hops = [float(np.linalg.norm(a[i + 1] - a[i])) for i in range(6)]
    jb = [int(m.jnt_bodyid[j]) for j in A['ids']]
    per = np.zeros((7, len(A['sb'])))
    for n, b in enumerate(A['sb']):
        up, x = set(), int(b)
        while x != 0:
            up.add(x)
            x = int(m.body_parentid[x])
        last = max(i for i in range(7) if jb[i] in up)
        for k in range(last + 1):
            per[k, n] = sum(hops[k:last]) + float(np.linalg.norm(C[n] - a[last]))
    return per


def sampled_lever(s, qs):
    A, d = ARM[s], mujoco.MjData(m)
    jb = [int(m.jnt_bodyid[j]) for j in A['ids']]
    down = [set(subtree(b)) for b in jb]
    best = 0.0
    for q in qs:
        d.qpos[:] = m.qpos0
        set_arm(d, s, q)
        mujoco.mj_kinematics(m, d)
        C = d.xpos[A['sb']] + np.einsum('kij,kj->ki', d.xmat[A['sb']].reshape(-1, 3, 3), A['sc'])
        for k, j in enumerate(A['ids']):
            u, p = d.xaxis[j], d.xanchor[j]
            for n, b in enumerate(A['sb']):
                if int(b) in down[k]:
                    v = C[n] - p
                    best = max(best, float(np.linalg.norm(v - (v @ u) * u)))
    return best


PER = {s: chain_bound(s) for s in SIDES}
LEVER = {s: float(PER[s].max()) for s in SIDES}
LEVER_J = {s: {jn: float(PER[s][k].max()) for k, jn in enumerate(JOINTS[s])} for s in SIDES}       # per joint: what ao_clear takes
# what any point of a sphere's geoms (not only its centre) moves per radian of summed joint motion: the centre's bound plus
# the sphere's radius, the most over the joints above it; the truth sweep below uses it for what can happen between its
# own sweep points (per sphere, and so per geom by the sphere that holds it)
LAM_S = {s: (PER[s] + ARM[s]['sr'][None, :] * (PER[s] > 0)).max(axis=0) for s in SIDES}
LAMBDA = {s: float(LAM_S[s].max()) for s in SIDES}
SAMPLED = {s: sampled_lever(s, sample_q[s]) for s in SIDES}
check('lever_m from the model: the sum of the distances along each arm\'s chain, from a joint\'s anchor through the next '
      'joints\' anchors to a sphere centre, is a bound that holds at every pose: left %.3f m, right %.3f m per rad; the '
      'largest distance of any sphere centre from the axis of any joint above it at the %d sampled poses is below it: '
      'left %.3f m, right %.3f m. lever_m is the sum bound; for any geom point the sweep below adds the sphere radius '
      '(left %.3f m, right %.3f m per rad)'
      % (LEVER['left'], LEVER['right'], N_COVER, SAMPLED['left'], SAMPLED['right'], LAMBDA['left'], LAMBDA['right']),
      all(0 < SAMPLED[s] <= LEVER[s] for s in SIDES), (SAMPLED, LEVER))

# ---- the truth: least geom distance over both arms anywhere along their own paths at once
dT = mujoco.MjData(m)
GA, GB = np.array(ARM['left']['geoms']), np.array(ARM['right']['geoms'])
RA, RB = m.geom_rbound[GA], m.geom_rbound[GB]


def holder_of(s):
    holds = {b: k for k, x in enumerate(ARM[s]['spheres']) for b in x[3]}
    return np.array([holds[int(m.geom_bodyid[g])] for g in ARM[s]['geoms']])


LAM_G = {s: LAM_S[s][holder_of(s)] for s in SIDES}


def exact(qa, qb, cap, hA=0.0, hB=0.0):
    """At (qa, qb): -> (the least mj_geomDistance found between the two arms' geoms, looked for below cap; a lower bound
    on the least distance over the cell of half widths hA/2, hB/2 around it; the closest geom pair). Each geom pair's
    distance at the middle, less what its two geoms can move within the cell; pairs whose bounding spheres show they
    cannot matter are not asked."""
    dT.qpos[:] = m.qpos0
    set_arm(dT, 'left', qa)
    set_arm(dT, 'right', qb)
    mujoco.mj_kinematics(m, dT)
    PA, PB = dT.geom_xpos[GA], dT.geom_xpos[GB]
    sl = LAM_G['left'][:, None] * hA / 2 + LAM_G['right'][None, :] * hB / 2
    key = np.linalg.norm(PA[:, None, :] - PB[None, :, :], axis=2) - RA[:, None] - RB[None, :] - sl
    best, low, pair = cap, cap - float(sl.max()), None
    for flat in np.argsort(key, axis=None):
        i, j = divmod(int(flat), len(GB))
        if key[i, j] >= low:
            break
        dist = mujoco.mj_geomDistance(m, dT, int(GA[i]), int(GB[j]), min(DMAX, low + sl[i, j]), None)
        low = min(low, dist - sl[i, j])
        if dist < best:
            best, pair = dist, (int(GA[i]), int(GB[j]))
    return best, low, pair


class Path:
    """An arm's plan as one line in joint space, its parameter u the summed joint motion (rad) from the start."""

    def __init__(self, poses):
        self.Q = np.array(poses, float)
        self.seg = np.abs(np.diff(self.Q, axis=0)).sum(1)
        self.cum = np.concatenate([[0.0], np.cumsum(self.seg)])
        self.U = float(self.cum[-1])

    def q(self, u):
        k = max(min(int(np.searchsorted(self.cum, u, side='right')) - 1, len(self.seg) - 1), 0)
        f = 0.0 if self.seg[k] == 0 else (u - self.cum[k]) / self.seg[k]
        return self.Q[k] + (self.Q[k + 1] - self.Q[k]) * min(max(f, 0.0), 1.0)


def truth(pa, pb, floor):
    """The least distance between the two arms' geoms with each arm anywhere along its own path at the same time:
    branch and bound over cells of the (uA, uB) rectangle. Within a cell a geom's points are at most LAM_G x (its arm's
    half cell) from where they are at the cell's middle, so a pair's least distance over the cell is at least its
    distance at the middle (body spheres, then geom bounding spheres, then mj_geomDistance itself) minus what its two
    geoms can move. A cell is dropped when it
    cannot come below the best distance found by more than TOL, or below `floor` (a caller that only asks "below the
    clearance or not?" states the clearance; one that wants the least distance itself states None); the rest are halved
    both ways. Below the clearance found: it stops there.
    -> dict(least: reached at `at` (the true least is no more), low: the true least is no less, at (uA, uB), pair,
            resolved: low and least on the same side of the clearance)"""
    A, B = Path(pa), Path(pb)
    cache = ({}, {})

    def look(k, side, path, u):
        c = cache[k].get(u)
        if c is None:
            C = centres(side, path.q(u))
            c = cache[k][u] = (C, ARM[side]['d'].geom_xpos[ARM[side]['geoms']].copy())
        return c

    nA, nB = max(1, int(math.ceil(A.U / H0))), max(1, int(math.ceil(B.U / H0)))
    hA, hB = A.U / nA, B.U / nB
    ua, ub = np.meshgrid((np.arange(nA) + 0.5) * hA, (np.arange(nB) + 0.5) * hB, indexing='ij')
    ua, ub = ua.ravel(), ub.ravel()
    best, at, pair, dropped = DMAX, None, None, float('inf')
    rA, rB = ARM['left']['sr'], ARM['right']['sr']
    thr = lambda: min(best - TOL, float('inf') if floor is None else floor)
    for level in range(MAX_LEVEL):
        slS = LAM_S['left'][:, None] * hA / 2 + LAM_S['right'][None, :] * hB / 2
        slG = LAM_G['left'][:, None] * hA / 2 + LAM_G['right'][None, :] * hB / 2
        LA = [look(0, 'left', A, float(u)) for u in ua]
        LB_ = [look(1, 'right', B, float(u)) for u in ub]
        CA, CB = np.array([x[0] for x in LA]), np.array([x[0] for x in LB_])
        G = np.linalg.norm(CA[:, :, None, :] - CB[:, None, :, :], axis=3) - rA[None, :, None] - rB[None, None, :]
        lb = (G - slS[None]).min(axis=(1, 2))
        G = G.min(axis=(1, 2))
        if at is None:
            for i in np.argsort(G)[:3]:                               # a few exact looks, to have something to beat
                e, _, p_ = exact(A.q(ua[i]), B.q(ub[i]), best)
                if e < best:
                    best, at, pair = e, (float(ua[i]), float(ub[i])), p_
        idx = np.nonzero(lb < thr())[0]
        for c0 in range(0, len(idx), 64):                              # the geoms' own bounding spheres
            ii = idx[c0:c0 + 64]
            PA = np.array([LA[i][1] for i in ii])
            PB = np.array([LB_[i][1] for i in ii])
            g = (np.linalg.norm(PA[:, :, None, :] - PB[:, None, :, :], axis=3) - RA[None, :, None] - RB[None, None, :] - slG[None]).min(axis=(1, 2))
            lb[ii] = np.maximum(lb[ii], g)
        idx = np.nonzero(lb < thr())[0]
        for i in idx[np.argsort(lb[idx])][:EXACT_PER_LEVEL]:          # MuJoCo's own distance at the most promising cells
            e, low_i, p_ = exact(A.q(ua[i]), B.q(ub[i]), DMAX, hA, hB)
            if e < best:
                best, at, pair = e, (float(ua[i]), float(ub[i])), p_
            lb[i] = max(lb[i], low_i)
            if best < CLEAR:
                break
        keep = lb < thr()
        if (~keep).any():
            dropped = min(dropped, float(lb[~keep].min()))
        low = min(dropped, best, float(lb[keep].min()) if keep.any() else float('inf'))
        if not keep.any() or best < CLEAR or keep.sum() * 4 > MAX_CELLS:
            break
        ua, ub = ua[keep], ub[keep]
        hA, hB = hA / 2, hB / 2
        ua = np.concatenate([ua - hA / 2, ua + hA / 2, ua - hA / 2, ua + hA / 2])
        ub = np.concatenate([ub - hB / 2, ub - hB / 2, ub + hB / 2, ub + hB / 2])
    return dict(least=best, low=low, at=at, pair=pair, resolved=best < CLEAR or low >= CLEAR)


# ---- plans
def pose(s, q):
    return {j: float(v) for j, v in zip(JOINTS[s], q)}


def mv(dev, nm, q, after=()):
    return dict(name='%s: %s' % (dev, nm), device=dev, kind='move_to', goal=dict(pose=pose(dev, q), seconds=2.0, profile='smooth'),
                after=['%s: %s' % (dev, a) for a in after])


def near_q(s, q, within):
    """A random pose within the limits and within `within` (rad) of q on every joint."""
    A = ARM[s]
    lo, hi = np.maximum(A['lo'], q - within), np.minimum(A['hi'], q + within)
    return lo + rng.random(7) * (hi - lo)


def random_plan():
    P = {}
    for s in SIDES:
        n = 1 + int(rng.random() < 0.5)                    # selftest choice: one or two moves, even odds
        P[s] = [rand_q(s)]
        for _ in range(n):
            P[s].append(near_q(s, P[s][-1], MOVE_RAD))
    return P


def steps_of(P):
    out = []
    for s in SIDES:
        for k in range(1, len(P[s])):
            out.append(mv(s, 'move %d' % k, P[s][k], ['move %d' % (k - 1)] if k > 1 else []))
    return out


STRAY0 = {s: dict.fromkeys(JOINTS[s], 0.0) for s in SIDES}
STRAYS = {s: dict.fromkeys(JOINTS[s], STRAY) for s in SIDES}


def ask(P, samples, stray):
    start = {s: pose(s, P[s][0]) for s in SIDES}
    return CL.may_meet(steps_of(P), REACH, start, CLEAR, samples, LEVER_J, stray)


t_all = time.time()
PLANS = [random_plan() for _ in range(N_PLANS)]
rows, t_may, t_truth = [], 0.0, 0.0
for P in PLANS:
    t0 = time.time()
    r = ask(P, SAMPLES, STRAY0)
    t1 = time.time()
    T = truth(P['left'], P['right'], CLEAR)        # asked: below the clearance or not (and the least found on the way)
    t2 = time.time()
    t_may, t_truth = t_may + t1 - t0, t_truth + t2 - t1
    rows.append(dict(P=P, ok=r['ok'], paper=min((x['gap_m'] for x in r['may_meet']), default=None), T=T, r=r))
n_ok = sum(1 for x in rows if x['ok'])
false_ok = [x for x in rows if x['ok'] and x['T']['least'] < CLEAR]
open_ok = [x for x in rows if x['ok'] and x['T']['least'] >= CLEAR > x['T']['low']]
flagged = [x for x in rows if not x['ok']]
close = [x for x in flagged if x['T']['least'] < CLEAR]
alarm = [x for x in flagged if x['T']['low'] >= CLEAR]
open_alarm = [x for x in flagged if x['T']['least'] >= CLEAR > x['T']['low']]
# how much more cautious the paper is (both at stray 0): MuJoCo's least found less the paper's least gap (the true least is
# no more than that least found) and the sweep's proven lower bound less the paper's
over = sorted(x['T']['least'] - x['paper'] for x in alarm)
over_lo = sorted(x['T']['low'] - x['paper'] for x in alarm)
med = lambda v: v[len(v) // 2] if v else float('nan')
r_s = [ask(x['P'], SAMPLES, STRAYS) for x in rows]
n_flag_s = sum(1 for r in r_s if not r['ok'])
false_ok_s = sum(1 for r, x in zip(r_s, rows) if r['ok'] and x['T']['least'] < CLEAR)
moved = sorted(Path(x['P'][s]).U for x in rows for s in SIDES)


def repro(x):
    P, T = x['P'], x['T']
    A, B = Path(P['left']), Path(P['right'])
    return dict(left=[list(np.round(q, 4)) for q in P['left']], right=[list(np.round(q, 4)) for q in P['right']],
                at_u=T['at'], at_q=(list(np.round(A.q(T['at'][0]), 4)), list(np.round(B.q(T['at'][1]), 4))),
                geoms=tuple(name(GEOM, g) for g in T['pair']), true_m=T['least'], may_meet=x['r'])


small = min(false_ok, key=lambda x: (len(x['P']['left']) + len(x['P']['right']), x['T']['least'])) if false_ok else None
check('soundness against MuJoCo, %d random two-arm plans (seed %d; each arm starts at a random pose within its limits and '
      'makes one or two move_to steps, each to a random pose within %.2f rad of the last on every joint (selftest choice), '
      'summed joint motion per arm %.2f rad median, %.2f rad at most; nothing orders one arm against the other), clearance '
      '%.3f m, %d samples, stray_rad 0 for every joint (the sweep follows the joint-space lines exactly). may_meet calls %d '
      'ok: %d of them have a true least distance below the clearance (FALSE OK), %d could not be settled by the sweep. It '
      'flags %d: %d truly come closer than the clearance, %d are false alarms (true least distance above it), %d not '
      'settled. On the false alarms the paper\'s least gap is below the true least distance by at most %.3f m median (%.3f to %.3f '
      'm; MuJoCo\'s least found less the paper\'s) and at least %.3f m median (the sweep\'s lower bound less the paper\'s; the '
      'sweep is asked only whether the clearance is kept). Truth: mj_geomDistance over all %d x %d geoms of the two arms, searched over both moves at once (refining while it could still gain %.3f m). With '
      'stray_rad %.2f rad on every joint (selftest choice, the tool scene\'s guard) it flags %d of the %d (%d more), false '
      'ok %d. Time: may_meet %.3f s per plan, the sweep %.3f s'
      % (N_PLANS, SEED, MOVE_RAD, med(moved), moved[-1], CLEAR, SAMPLES, n_ok, len(false_ok), len(open_ok), len(flagged), len(close),
         len(alarm), len(open_alarm), med(over), over[0] if over else float('nan'), over[-1] if over else float('nan'), med(over_lo),
         len(GA), len(GB), TOL, STRAY, n_flag_s, N_PLANS, n_flag_s - len(flagged), false_ok_s, t_may / N_PLANS, t_truth / N_PLANS),
      not false_ok and not false_ok_s and n_ok > 0 and flagged, repro(small) if small else (n_ok, len(flagged)))

# ---- 4. samples: caution against work
SET = rows[:N_SET]
per = []
for n in SAMPLE_SET:
    t0 = time.time()
    rs = [ask(x['P'], n, STRAY0) for x in SET]
    dt = (time.time() - t0) / len(SET)
    per.append((n, sum(1 for r in rs if not r['ok']), sum(1 for r, x in zip(rs, SET) if r['ok'] and x['T']['least'] < CLEAR),
                sum(1 for r, x in zip(rs, SET) if not r['ok'] and x['T']['low'] >= CLEAR), dt))
true_close = sum(1 for x in SET if x['T']['least'] < CLEAR)
check('how samples trades caution for work, the first %d plans (%d of them truly closer than the clearance): %s. False oks '
      'are 0 at every count'
      % (N_SET, true_close, '; '.join('samples %d: %d flagged, %d false ok, %d false alarms, %.3f s per plan' % row for row in per)),
      all(row[2] == 0 for row in per), per)

# ---- 5. constructed cases: hands into each other; each arm on its own side
cand = {s: [rand_q(s) for _ in range(POOL)] for s in SIDES}
b0 = {s: centres(s, cand[s][0])[0] for s in SIDES}                    # the first sphere rides on link 1, by the base
axis = (b0['left'] - b0['right']) / np.linalg.norm(b0['left'] - b0['right'])
side = {}
for s, sign in (('left', 1.0), ('right', -1.0)):
    score = [float((sign * (centres(s, q) @ axis) - ARM[s]['sr']).min()) for q in cand[s]]
    side[s] = cand[s][int(np.argmax(score))]                           # the pose whose spheres all stand farthest to its side
hand = {s: int(m.jnt_bodyid[ARM[s]['ids'][-1]]) for s in SIDES}
hp = {}
for s in SIDES:
    hp[s] = []
    for q in cand[s]:
        centres(s, q)
        hp[s].append(ARM[s]['d'].xpos[hand[s]].copy())
D = np.linalg.norm(np.array(hp['left'])[:, None, :] - np.array(hp['right'])[None, :, :], axis=2)
i, j = np.unravel_index(int(np.argmin(D)), D.shape)
toward = dict(left=[side['left'], cand['left'][i]], right=[side['right'], cand['right'][j]])
aside = {s: [side[s], near_q(s, side[s], ASIDE_RAD)] for s in SIDES}
touch = exact(toward['left'][1], toward['right'][1], DMAX)
touch = (touch[0], touch[2])
RT, RS = ask(toward, SAMPLES, STRAY0), ask(aside, SAMPLES, STRAY0)
TS = truth(aside['left'], aside['right'], CLEAR)
pairs = sorted({(x['a'][1] + ' ' + x['a'][2], x['b'][1] + ' ' + x['b'][2]) for x in RT['may_meet']})
check('constructed (of %d random poses per arm, seed %d): each arm starts at the pose that stands farthest to its own '
      'side and moves to the pose that brings the two hands\' bodies closest (%.3f m apart): there the geoms %s and %s are '
      '%.3f m apart (into each other), and may_meet flags it, the pair of steps named: %s (and %d pairs in all; the two '
      'starts are not among them). Each arm instead working on its own side (from that pose a move within %.2f rad on '
      'every joint, selftest choice): the true least distance is %.3f m and may_meet calls it ok (its least sphere gap above the clearance)'
      % (POOL, SEED, float(D[i, j]), name(GEOM, touch[1][0]) if touch[1] else '?', name(GEOM, touch[1][1]) if touch[1] else '?',
         touch[0], '; '.join('%s against %s' % p for p in pairs if 'start' not in p[0] + p[1]), len(pairs), ASIDE_RAD, TS['least']),
      not RT['ok'] and touch[0] < 0 and ('left: move 1 standing', 'right: move 1 standing') in pairs
      and ('(at the start) standing', '(at the start) standing') not in pairs and RS['ok'] and TS['low'] >= CLEAR,
      (pairs, RS['may_meet'][:2], TS))

base = {s: tuple(round(float(v), 3) for v in m.body_pos[int(m.body_parentid[int(m.jnt_bodyid[ARM[s]['ids'][0]])])]) for s in SIDES}
print('(model %s: the arms\' fixed base links at %s (left) and %s (right) m, no body shared by both arms; run %.0f s)'
      % (os.path.relpath(XML, ROOT), base['left'], base['right'], time.time() - t_all))
print('%d/%d checks passed' % (sum(ok), len(ok)))
if __name__ == '__main__':
    sys.exit(0 if all(ok) else 1)
