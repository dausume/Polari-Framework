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
N_PLANS = 300                # selftest choice: random two-arm plans (the whole selftest: about 6 minutes in the capped container)
SAMPLES = 20                 # selftest choice: may_meet's samples for the main comparison
SAMPLE_SET = (5, 20, 80)     # selftest choice: the sample counts compared
N_SET = 10                   # selftest choice: how many of the plans are run at each of those counts
CAP_GRID = 16                # selftest choice: end positions tried per end when a capsule is fitted
CAP_SVD = 5000               # selftest choice: vertices (every n-th) the principal axis is computed from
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
worst, nverts, sample_q, sample_f = {}, {}, {s: [] for s in SIDES}, {s: [] for s in SIDES}
for s in SIDES:
    A = ARM[s]
    slack_bs, slack_v, nv = float('inf'), float('inf'), 0
    holder = {b: k for k, x in enumerate(A['spheres']) for b in x[3]}
    for _ in range(N_COVER):
        q, fq = rand_q(s), rand_fingers(s)
        sample_q[s].append(q)
        sample_f[s].append(fq)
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


# ---- 1b / 2b. a second cover: one CAPSULE a body (ao_clear takes (((x, y, z), (x, y, z)), r) beside spheres)
def quat_mat(qt):
    R = np.zeros(9)
    mujoco.mju_quat2Mat(R, np.asarray(qt, float))
    return R.reshape(3, 3)


def mesh_verts(g):
    mi = int(m.geom_dataid[g])
    return m.mesh_vert[m.mesh_vertadr[mi]:m.mesh_vertadr[mi] + m.mesh_vertnum[mi]]


def body_cloud(s, b):
    """Every mesh vertex of body b in the frame its shape rides on, and how much each must be grown: 0 for a body fixed
    to that frame; for a finger (its frame the hand's) the vertices at FINGER_K angles over its whole range, each grown
    by its distance from the finger's axis x half the angle step (what it moves to the nearest placed angle)."""
    A = ARM[s]
    gs = [g for g in A['geoms'] if int(m.geom_bodyid[g]) == b]
    fj = [j for j in A['fingers'] if int(m.jnt_bodyid[j]) == b]
    if not fj:
        P = np.concatenate([m.geom_pos[g] + mesh_verts(g) @ quat_mat(m.geom_quat[g]).T for g in gs])
        return b, P, np.zeros(len(P))
    j, parent, d = fj[0], int(m.body_parentid[b]), mujoco.MjData(m)
    lo, hi = m.jnt_range[j]
    step = (hi - lo) / (FINGER_K - 1)
    P, W = [], []
    for k in range(FINGER_K):
        d.qpos[:] = m.qpos0
        d.qpos[m.jnt_qposadr[j]] = lo + k * step
        mujoco.mj_kinematics(m, d)
        for g in gs:
            X = d.geom_xpos[g] + mesh_verts(g) @ d.geom_xmat[g].reshape(3, 3).T
            P.append((X - d.xpos[parent]) @ d.xmat[parent].reshape(3, 3))
            W.append(np.linalg.norm(X - d.xanchor[j], axis=1) * step / 2)
    return parent, np.concatenate(P), np.concatenate(W)


def fit_capsule(P, W, frame_axes):
    """The segment and radius covering every point (P[i] grown by W[i]). Candidate axes: the principal axis of the
    cloud (every CAP_SVD-th vertex) and the frame's own three axes. For each, the line through the middle of the
    cloud's box across that axis; the two ends tried at CAP_GRID quantiles each of the cloud along it (the lower end in
    the lower half, the upper in the upper half, so a sphere is among them). -> (end a, end b, radius, which axis)."""
    sub = P[::max(1, len(P) // CAP_SVD)]
    u0 = np.linalg.svd(sub - sub.mean(0), full_matrices=False)[2][0]
    best = None
    for nm, u in [('principal', u0)] + list(zip(('x', 'y', 'z'), frame_axes)):
        u = u / np.linalg.norm(u)
        e1 = np.cross(u, [1.0, 0, 0] if abs(u[0]) < 0.9 else [0, 1.0, 0])
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(u, e1)
        X, Y, t = P @ e1, P @ e2, P @ u
        cx, cy = 0.5 * (X.min() + X.max()), 0.5 * (Y.min() + Y.max())
        rho2 = (X - cx) ** 2 + (Y - cy) ** 2
        qs = np.quantile(t, np.linspace(0, 0.5, CAP_GRID)), np.quantile(t, np.linspace(0.5, 1, CAP_GRID))
        for t1 in qs[0]:
            out1 = np.maximum(t1 - t, 0.0)
            for t2 in qs[1]:
                r = float((np.sqrt(rho2 + np.maximum(out1, t - t2) ** 2) + W).max())
                if best is None or r < best[2]:
                    base = cx * e1 + cy * e2
                    best = (base + t1 * u, base + t2 * u, r, nm)
    return best


def seg_dist_pts(X, a, b):
    ab = b - a
    L = float(ab @ ab)
    f = np.clip(((X - a) @ ab) / L, 0.0, 1.0) if L > 0 else np.zeros(len(X))
    return np.linalg.norm(X - (a + f[:, None] * ab), axis=1)


for s in SIDES:
    A, caps_ = ARM[s], []
    for b in [x[3][0] for x in A['spheres']]:              # the bodies in the spheres' order: one shape each
        on, P, W = body_cloud(s, b)
        caps_.append((on,) + fit_capsule(P, W, np.eye(3)) + (b,))
    A['cb'] = np.array([c[0] for c in caps_])
    A['ca'] = np.array([c[1] for c in caps_])
    A['cz'] = np.array([c[2] for c in caps_])
    A['cr'] = np.array([c[3] for c in caps_])
    A['caxis'] = [c[4] for c in caps_]
    A['cbody'] = [c[5] for c in caps_]


def cap_ends(s, q, fingers=None):
    """The arm's capsule ends (world) at joint values q: (n, 3), (n, 3)."""
    A = ARM[s]
    d = A['d']
    d.qpos[:] = m.qpos0
    set_arm(d, s, q, fingers)
    mujoco.mj_kinematics(m, d)
    R = d.xmat[A['cb']].reshape(-1, 3, 3)
    return d.xpos[A['cb']] + np.einsum('kij,kj->ki', R, A['ca']), d.xpos[A['cb']] + np.einsum('kij,kj->ki', R, A['cz'])


def reach_caps_of(s):
    names, r = JOINTS[s], ARM[s]['cr']

    def reach(pose):
        Ea, Eb = cap_ends(s, [pose[j] for j in names])
        return [((tuple(float(v) for v in Ea[k]), tuple(float(v) for v in Eb[k])), float(r[k])) for k in range(len(r))]
    return reach


REACH_C = {s: reach_caps_of(s) for s in SIDES}
room_c, nv_c = {}, {}
for s in SIDES:
    A = ARM[s]
    shape_of = {b: k for k, b in enumerate(A['cbody'])}
    room, nv = float('inf'), 0
    for q, fq in zip(sample_q[s], sample_f[s]):                       # the same poses and finger angles as check 1
        Ea, Eb = cap_ends(s, q, fq)
        d = A['d']
        for g in A['geoms']:
            k = shape_of[int(m.geom_bodyid[g])]
            X = d.geom_xpos[g] + mesh_verts(g) @ d.geom_xmat[g].reshape(3, 3).T
            room = min(room, float(A['cr'][k] - seg_dist_pts(X, Ea[k], Eb[k]).max()))
            nv += len(X)
    room_c[s], nv_c[s] = room, nv
clen = {s: np.linalg.norm(ARM[s]['cz'] - ARM[s]['ca'], axis=1) for s in SIDES}
check('the capsule cover is true: one capsule a moving body, fitted to the body\'s mesh VERTICES in the frame it rides on '
      '(a finger\'s in the hand\'s, over its whole range); its axis the best of the cloud\'s principal axis and the frame\'s '
      'three (chosen: %s), its ends where the radius that covers every vertex is least of %d x %d tried. At the same %d poses and '
      'finger angles as above every mesh vertex lies within its body\'s capsule (%d / %d vertex placings; least room: left '
      '%.4f m, right %.4f m). A capsule is convex, so one that holds every vertex of a mesh holds its convex hull, which is '
      'what mj_geomDistance measures. Radii left %s m (sphere radii %s m), lengths %s m; %d of the %d are of no length (a sphere)'
      % (', '.join(sorted(set(ARM['left']['caxis'] + ARM['right']['caxis']))), CAP_GRID, CAP_GRID, N_COVER, nv_c['left'], nv_c['right'],
         room_c['left'], room_c['right'], ' / '.join('%.3f' % v for v in ARM['left']['cr']), ' / '.join('%.3f' % v for v in ARM['left']['sr']),
         ' / '.join('%.3f' % v for v in clen['left']), sum(int((clen[s] < 1e-9).sum()) for s in SIDES), 2 * len(clen['left'])),
      all(room_c[s] >= -1e-9 for s in SIDES) and all(int(m.geom_type[g]) == mujoco.mjtGeom.mjGEOM_MESH for s in SIDES for g in ARM[s]['geoms']),
      room_c)


def chain_bound_ends(s):
    """As chain_bound, for each capsule END: the sum of the anchor-to-anchor distances plus the farther end's distance
    from the last joint's anchor above it (each fixed by the model). A point of the segment is a fixed mix of its two
    ends, so it moves no more than the end that moves more."""
    A, d = ARM[s], mujoco.MjData(m)
    d.qpos[:] = m.qpos0
    mujoco.mj_kinematics(m, d)
    a = [d.xanchor[j].copy() for j in A['ids']]
    R = d.xmat[A['cb']].reshape(-1, 3, 3)
    Ea = d.xpos[A['cb']] + np.einsum('kij,kj->ki', R, A['ca'])
    Eb = d.xpos[A['cb']] + np.einsum('kij,kj->ki', R, A['cz'])
    hops = [float(np.linalg.norm(a[i + 1] - a[i])) for i in range(6)]
    jb = [int(m.jnt_bodyid[j]) for j in A['ids']]
    per = np.zeros((7, len(A['cb'])))
    for n, b in enumerate(A['cb']):
        up, x = set(), int(b)
        while x != 0:
            up.add(x)
            x = int(m.body_parentid[x])
        last = max(i for i in range(7) if jb[i] in up)
        for k in range(last + 1):
            per[k, n] = sum(hops[k:last]) + max(float(np.linalg.norm(Ea[n] - a[last])), float(np.linalg.norm(Eb[n] - a[last])))
    return per


def sampled_lever_ends(s, qs):
    """Per joint: the largest distance of any capsule end below it from its axis, at the poses qs."""
    A, d = ARM[s], mujoco.MjData(m)
    jb = [int(m.jnt_bodyid[j]) for j in A['ids']]
    down = [set(subtree(b)) for b in jb]
    best = np.zeros(7)
    for q in qs:
        Ea, Eb = cap_ends(s, q)
        d = A['d']
        for k, j in enumerate(A['ids']):
            u, p = d.xaxis[j], d.xanchor[j]
            for n, b in enumerate(A['cb']):
                if int(b) in down[k]:
                    for E in (Ea[n], Eb[n]):
                        v = E - p
                        best[k] = max(best[k], float(np.linalg.norm(v - (v @ u) * u)))
    return best


PER_C = {s: chain_bound_ends(s) for s in SIDES}
LEVER_JC = {s: {jn: float(PER_C[s][k].max()) for k, jn in enumerate(JOINTS[s])} for s in SIDES}
SAMPLED_C = {s: sampled_lever_ends(s, sample_q[s]) for s in SIDES}
check('lever_m for the capsules, per joint, bounding the capsules\' END points by the same chain sum (holds at every pose): '
      'left %s m per rad, right %s; the largest distance of any end from the axis of each joint above it at the %d sampled '
      'poses is below it on every joint: left %s, right %s (per joint for the spheres: left %s)'
      % (' / '.join('%.3f' % PER_C['left'][k].max() for k in range(7)), ' / '.join('%.3f' % PER_C['right'][k].max() for k in range(7)), N_COVER,
         ' / '.join('%.3f' % v for v in SAMPLED_C['left']), ' / '.join('%.3f' % v for v in SAMPLED_C['right']),
         ' / '.join('%.3f' % PER['left'][k].max() for k in range(7))),
      all(np.all(SAMPLED_C[s] <= PER_C[s].max(axis=1)) and np.all(SAMPLED_C[s] > 0) for s in SIDES), (SAMPLED_C, PER_C))


# ---- 2c. a lever PER SHAPE and per joint (ao_clear takes lever_m[device][joint] as a list, one figure a shape): the
# same chain bounds as above, column by column; 0 where the joint is not between the shape and the base (chain_bound
# and chain_bound_ends leave those 0)
LEVER_S = {s: {jn: [float(v) for v in PER[s][k]] for k, jn in enumerate(JOINTS[s])} for s in SIDES}
LEVER_SC = {s: {jn: [float(v) for v in PER_C[s][k]] for k, jn in enumerate(JOINTS[s])} for s in SIDES}
NUDGE = 0.1                  # selftest choice: how far (rad) a joint is turned to show that a shape it is not above stays put


def per_shape_proof(s, qs, caps):
    """-> (the largest sampled distance from a joint's axis over the stated figure, for every shape below the joint
    (at most 1 when the figure holds); the farthest any shape point moves when a joint stated 0 for it is turned by
    NUDGE; how many (joint, shape) figures are 0)."""
    A = ARM[s]
    bodies = A['cb'] if caps else A['sb']
    per = PER_C[s] if caps else PER[s]
    jb = [int(m.jnt_bodyid[j]) for j in A['ids']]
    down = [set(subtree(b)) for b in jb]
    pts = (lambda q: np.concatenate(cap_ends(s, q))) if caps else (lambda q: centres(s, q))
    n = len(bodies)
    ratio, moved = 0.0, 0.0
    for q in qs:
        P0 = pts(q).copy()
        d = A['d']
        axes = [(d.xaxis[j].copy(), d.xanchor[j].copy()) for j in A['ids']]
        for k in range(7):
            u, p = axes[k]
            for i in range(n):
                rows_ = [P0[i], P0[i + n]] if caps else [P0[i]]
                if int(bodies[i]) in down[k]:
                    for X in rows_:
                        v = X - p
                        ratio = max(ratio, float(np.linalg.norm(v - (v @ u) * u)) / per[k, i])
                elif per[k, i] != 0.0:
                    ratio = float('inf')                                  # a figure where the joint is not above: wrong
            q2 = np.array(q, float)
            q2[k] += NUDGE if q2[k] + NUDGE <= A['hi'][k] else -NUDGE
            P1 = pts(q2)
            for i in range(n):
                if per[k, i] == 0.0:
                    moved = max(moved, float(np.linalg.norm(P1[i] - P0[i])), float(np.linalg.norm(P1[i + n] - P0[i + n])) if caps else 0.0)
    return ratio, moved, int((per == 0).sum())


PROOF = {(s, c): per_shape_proof(s, sample_q[s], c) for s in SIDES for c in (False, True)}
fl = lambda s, c, k, i: (PER_C if c else PER)[s][k, i]
check('lever_m per shape and per joint, both covers (the chain bound for each shape\'s centre, or for each capsule\'s farther '
      'end, column by column): at the %d sampled poses the most any centre or end is from the axis of a joint above it is '
      'at most %.6f / %.6f of the stated figure (spheres left / right) and %.6f / %.6f (capsules; 1 where the bound is met '
      'exactly); the figures are 0 exactly where '
      'the joint is not between the shape and the base (%d / %d of %d spheres\' figures, %d / %d of the capsules\'), and turning '
      'such a joint by %.2f rad moves those shapes by %.1e m at most. Link 1, for instance: joint 1 %.3f m per rad (sphere) '
      'and %.3f (capsule), every other joint 0; the device-wide figure charged it %.3f / %.3f'
      % (N_COVER, PROOF[('left', False)][0], PROOF[('right', False)][0], PROOF[('left', True)][0], PROOF[('right', True)][0],
         PROOF[('left', False)][2], PROOF[('right', False)][2], 7 * len(ARM['left']['sb']), PROOF[('left', True)][2], PROOF[('right', True)][2],
         NUDGE, max(PROOF[k][1] for k in PROOF), fl('left', False, 0, 0), fl('left', True, 0, 0),
         sum(LEVER_J['left'].values()), sum(LEVER_JC['left'].values())),
      all(0 < PROOF[k][0] <= 1.0 + 1e-9 and PROOF[k][1] < 1e-12 for k in PROOF)      # 1e-9: rounding where the bound is met exactly
      and all(fl(s, c, k, 0) == 0.0 for s in SIDES for c in (False, True) for k in range(1, 7)), PROOF)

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


def ask(P, samples, stray, caps=False, per=False):
    """may_meet on plan P: the sphere or the capsule cover, the device-wide or the per-shape levers."""
    start = {s: pose(s, P[s][0]) for s in SIDES}
    lever = (LEVER_SC if per else LEVER_JC) if caps else (LEVER_S if per else LEVER_J)
    return CL.may_meet(steps_of(P), REACH_C if caps else REACH, start, CLEAR, samples, lever, stray)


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
# a stray only grows every shape, so a plan flagged at stray 0 is flagged with it too: only the oks are asked again
FLAG = dict(ok=False, may_meet=['(flagged at stray 0)'], not_checked=[])
r_s = [ask(x['P'], SAMPLES, STRAYS) if x['ok'] else FLAG for x in rows]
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


# ---- 3b. the same plans, the capsule cover
# The capsules with the DEVICE-WIDE levers are not run again here (that costs some 100 s of the run's time budget): the
# figures are those of the two previous runs of this selftest (2026-12-30, the same seed, plans, cover and levers; both
# runs gave the same), as (ok, false ok, flagged, truly close, false alarms, unsettled, ok of the truly clear)
PREV_CAPS_DEVICE = dict(caps0=(0, 0, 300, 18, 271, 11, 0), capsS=(0, 0, 300, 18, 271, 11, 0), t_c=0.340)
t_c = PREV_CAPS_DEVICE['t_c']


def tally(rs):
    """(ok, false ok, flagged, truly close, false alarms, unsettled, ok of the truly clear) over the plans."""
    okk = [x for r, x in zip(rs, rows) if r['ok']]
    fl = [x for r, x in zip(rs, rows) if not r['ok']]
    return (len(okk), sum(1 for x in okk if x['T']['least'] < CLEAR), len(fl), sum(1 for x in fl if x['T']['least'] < CLEAR),
            sum(1 for x in fl if x['T']['low'] >= CLEAR), sum(1 for x in rows if x['T']['least'] >= CLEAR > x['T']['low']),
            sum(1 for x in okk if x['T']['low'] >= CLEAR))


TAB = dict(spheres0=tally([x['r'] for x in rows]), spheresS=tally(r_s), caps0=PREV_CAPS_DEVICE['caps0'], capsS=PREV_CAPS_DEVICE['capsS'])
clear_n = sum(1 for x in rows if x['T']['low'] >= CLEAR)
# the two first links at the model's home keyframe: the paper's gap (spheres, capsules) against MuJoCo's own
HQ = {s: np.array([m.key_qpos[0][a] for a in ARM[s]['qadr']]) for s in SIDES}
l1 = {s: int(m.jnt_bodyid[ARM[s]['ids'][0]]) for s in SIDES}
ks = {s: [x[3][0] for x in ARM[s]['spheres']].index(l1[s]) for s in SIDES}
g_sph = CL._gap([REACH['left'](pose('left', HQ['left']))[ks['left']]], [REACH['right'](pose('right', HQ['right']))[ks['right']]])
g_cap = CL._gap([REACH_C['left'](pose('left', HQ['left']))[ks['left']]], [REACH_C['right'](pose('right', HQ['right']))[ks['right']]])
dT.qpos[:] = m.qpos0
set_arm(dT, 'left', HQ['left'])
set_arm(dT, 'right', HQ['right'])
mujoco.mj_kinematics(m, dT)
g_true = min(mujoco.mj_geomDistance(m, dT, int(a), int(b), DMAX, None) for a in GA if int(m.geom_bodyid[a]) == l1['left']
             for b in GB if int(m.geom_bodyid[b]) == l1['right'])
# the binding body pair at home with the stated stray: each capsule grown by the sum over joints of lever x stray
growS = {s: sum(LEVER_JC[s][j] * STRAY for j in JOINTS[s]) for s in SIDES}
CH = {s: REACH_C[s](pose(s, HQ[s])) for s in SIDES}
bind = min((CL._gap([CH['left'][a]], [CH['right'][b]]) - growS['left'] - growS['right'], a, b)
           for a in range(len(CH['left'])) for b in range(len(CH['right'])))
bn = lambda s, k: name(BODY, ARM[s]['cbody'][k])
# at stray 0: what may_meet grows every shape of a move by between two samples (half the sum over the joints of lever x the
# joint's step), the larger move of each arm, median over the plans; link 1 turns with joint 1 only, yet is grown by it all
between = sorted(sum(max(0.5 * sum(LEVER_JC[s][j] * abs(b_ - a_) for j, a_, b_ in zip(JOINTS[s], x['P'][s][k], x['P'][s][k + 1])) / SAMPLES
                         for k in range(len(x['P'][s]) - 1)) for s in SIDES) for x in rows)
by_j1 = sorted(sum(max(0.5 * LEVER_JC[s][JOINTS[s][0]] * abs(x['P'][s][k + 1][0] - x['P'][s][k][0]) / SAMPLES
                       for k in range(len(x['P'][s]) - 1)) for s in SIDES) for x in rows)
fmt = lambda t: 'ok %d, false ok %d, flagged %d (truly close %d, false alarms %d), unsettled %d' % t[:6]
check('the same %d plans with the CAPSULE cover and the device-wide levers, %d samples (the capsule figures from the '
      'previous run, not recomputed): stray 0: %s (spheres: %s); stray %.2f rad on every joint: %s '
      '(spheres: %s): of the %d plans the sweep proves truly clear it now passes %d (spheres %d). The two first links at the '
      'model\'s home keyframe: paper gap %.3f m with capsules, %.3f m with spheres, against %.3f m between their geoms '
      '(mj_geomDistance). With the stated stray each capsule grows by %.3f / %.3f m (left / right: the sum over the joints of '
      'lever x stray); the binding pair at home is %s against %s, %.3f m apart on paper after that growth. At stray 0 the '
      'same pair binds: its paper gap is %.3f m whatever joint 1 does (both turn about one line), and the two arms\' shapes '
      'are grown between samples by %.3f m together (median over the plans; %.3f m of it from joint 1, the only joint that '
      'moves link 1), which leaves less than the clearance. Time: may_meet %.3f s per plan with capsules (previous run; spheres %.3f s)'
      % (N_PLANS, SAMPLES, fmt(TAB['caps0']), fmt(TAB['spheres0']), STRAY, fmt(TAB['capsS']), fmt(TAB['spheresS']), clear_n,
         TAB['capsS'][6], TAB['spheresS'][6], g_cap, g_sph, g_true, growS['left'], growS['right'], bn('left', bind[1]), bn('right', bind[2]),
         bind[0], g_cap, med(between), med(by_j1), t_c, t_may / N_PLANS),
      TAB['spheresS'][1] == 0 and g_cap < g_true and g_sph < g_true, TAB)

# ---- 3c. the same plans with the levers PER SHAPE
TIME = {}
RP = {}
for c in (False, True):
    t0 = time.time()
    r0 = [ask(x['P'], SAMPLES, STRAY0, c, True) for x in rows]
    TIME[c] = (time.time() - t0) / N_PLANS
    RP[(c, 0)] = r0
    RP[(c, 1)] = [ask(x['P'], SAMPLES, STRAYS, c, True) if r['ok'] else FLAG for r, x in zip(r0, rows)]
TAB2 = {(c, k): tally(RP[(c, k)]) for c in (False, True) for k in (0, 1)}


def binding(caps):
    """Over the plans flagged with the stated stray (per-shape levers): at each plan's start poses (an occupancy may_meet
    compares), the pair of shapes closest after the stray's growth -> (the most frequent such pair: body left, body
    right; in how many plans; how many of those have it below the clearance after growth; its paper gap, the growth of
    the two together, the gap after growth (medians over those plans))."""
    R, P_ = (REACH_C, PER_C) if caps else (REACH, PER)
    g = {s: [float(sum(P_[s][k, i] for k in range(7)) * STRAY) for i in range(len(ARM[s]['cbody']))] for s in SIDES}
    seen = {}
    for r, x in zip(RP[(caps, 1)], rows):
        if r['ok']:
            continue
        H = {s: R[s](pose(s, x['P'][s][0])) for s in SIDES}
        best = min(((CL._gap([H['left'][a]], [H['right'][b]]) - g['left'][a] - g['right'][b], a, b)
                    for a in range(len(H['left'])) for b in range(len(H['right']))))
        seen.setdefault((best[1], best[2]), []).append(best[0])
    if not seen:
        return None
    (a, b), v = max(seen.items(), key=lambda kv: len(kv[1]))
    grow_ = g['left'][a] + g['right'][b]
    return (name(BODY, ARM['left']['cbody'][a]), name(BODY, ARM['right']['cbody'][b]), len(v), sum(1 for e in v if e < CLEAR),
            med(sorted(e + grow_ for e in v)), grow_, med(sorted(v)))


BIND = {c: binding(c) for c in (False, True)}
# the two first links: their paper gap is the same at every pose (both turn about one line); grown by joint 1 alone
L1 = {c: (g_cap if c else g_sph, sum((PER_C if c else PER)[s][0, ks[s]] * STRAY for s in SIDES)) for c in (False, True)}
row_ = lambda t: 'ok %d, false ok %d, flagged %d, false alarms %d, truly clear passed %d' % (t[0], t[1], t[2], t[4], t[6])
bind_txt = lambda b: ('none flagged' if b is None else '%s against %s in %d plans (%d of them below the clearance after the growth): '
                      'paper gap %.3f m median, grown %.4f m together by the stray, %.4f m after it' % b)
l1_txt = lambda c: ('paper gap %.4f m against %.3f m true, so %.3f m is the cover\'s looseness; grown %.4f m together by the stray '
                    '(joint 1 alone), %.4f m after it, against the clearance %.3f m' % (L1[c][0], g_true, g_true - L1[c][0], L1[c][1],
                                                                                       L1[c][0] - L1[c][1], CLEAR))
bad_p = [x for k in RP for r, x in zip(RP[k], rows) if r['ok'] and x['T']['least'] < CLEAR]
small_p = min(bad_p, key=lambda x: (len(x['P']['left']) + len(x['P']['right']), x['T']['least'])) if bad_p else None
check('the same %d plans with the levers PER SHAPE (%d samples; of the %d plans the sweep proves truly clear): spheres, stray 0: '
      '%s; stray %.2f rad on every joint: %s. Capsules, stray 0: %s; stray %.2f: %s (device-wide levers, from 3b: spheres %d '
      'and %d, capsules %d and %d truly clear passed; the capsules\' from the previous run). With the stated stray the pair '
      'binding most often at the flagged plans\' start poses is, for spheres, %s; for capsules, %s. The two first links: '
      'spheres %s; capsules %s. Time: may_meet %.3f s per plan with spheres, %.3f s with capsules'
      % (N_PLANS, SAMPLES, clear_n, row_(TAB2[(False, 0)]), STRAY, row_(TAB2[(False, 1)]), row_(TAB2[(True, 0)]), STRAY, row_(TAB2[(True, 1)]),
         TAB['spheres0'][6], TAB['spheresS'][6], TAB['caps0'][6], TAB['capsS'][6], bind_txt(BIND[False]), bind_txt(BIND[True]),
         l1_txt(False), l1_txt(True), TIME[False], TIME[True]),
      all(TAB2[k][1] == 0 for k in TAB2), repro(small_p) if small_p else TAB2)

# ---- 3d. a halted joint runs on: the guard's stray plus the run-on of plan B7, per-shape levers, the sphere cover
# Run-on per joint 1..7 (rad): the least a joint runs on after a halt at the driver/dock task's fastest setpoint speed with
# the seven-joint drive plan B7 (econ, 2026-12-30, branch econ/arm-hold): assembly_orchestrator/custom/ao_envelope.py
# run_on (speed^2 x the drive's inertia / (2 x peak)) on the row "THE ROW TO SIZE DRIVES FOR" and plan B7's rows in
# robot_mounts/arm_drive_plan_mujoco_selftest.py (PLANS['B7']); a lower bound (links' inertia left out). The MuJoCo run of
# a move halted half-way showed 0.065 / 0.024 / 0.179 / 0.005 / 0.070 / 0.004 / 0.008 rad.
RUN_ON_B7 = (0.057, 0.025, 0.162, 0.004, 0.051, 0.002, 0.004)
# selftest choice of how to combine them: the guard's stray (STRAY) and the run-on ADDED, the cautious way; both arms alike
STRAY_RUN = {s: {jn: STRAY + RUN_ON_B7[k] for k, jn in enumerate(JOINTS[s])} for s in SIDES}
t0 = time.time()
# every joint's stray is at least the guard's, so a plan flagged with the guard's stray alone is flagged here too
RP[(False, 2)] = [ask(x['P'], SAMPLES, STRAY_RUN, False, True) if r['ok'] else FLAG for r, x in zip(RP[(False, 1)], rows)]
t_run = time.time() - t0


def binding_with(stray, flagged):
    """As binding(), for spheres with the per-shape levers and any stated stray {side: {joint: rad}}."""
    g = {s: [float(sum(PER[s][k, i] * stray[s][JOINTS[s][k]] for k in range(7))) for i in range(len(ARM[s]['cbody']))] for s in SIDES}
    seen = {}
    for r, x in zip(flagged, rows):
        if r['ok']:
            continue
        H = {s: REACH[s](pose(s, x['P'][s][0])) for s in SIDES}
        best = min(((CL._gap([H['left'][a]], [H['right'][b]]) - g['left'][a] - g['right'][b], a, b)
                    for a in range(len(H['left'])) for b in range(len(H['right']))))
        seen.setdefault((best[1], best[2]), []).append(best[0])
    if not seen:
        return None
    (a, b), v = max(seen.items(), key=lambda kv: len(kv[1]))
    grow_ = g['left'][a] + g['right'][b]
    return (name(BODY, ARM['left']['cbody'][a]), name(BODY, ARM['right']['cbody'][b]), len(v), sum(1 for e in v if e < CLEAR),
            med(sorted(e + grow_ for e in v)), grow_, med(sorted(v)))


TAB3 = tally(RP[(False, 2)])
BIND_RUN = binding_with(STRAY_RUN, RP[(False, 2)])
bad_r = [x for r, x in zip(RP[(False, 2)], rows) if r['ok'] and x['T']['least'] < CLEAR]
small_r = min(bad_r, key=lambda x: (len(x['P']['left']) + len(x['P']['right']), x['T']['least'])) if bad_r else None
check('a halted joint runs on: stray per joint = the guard\'s %.2f rad + plan B7\'s run-on after a halt (joints 1..7: %s rad, '
      'added: this selftest\'s cautious choice), both arms, spheres with the per-shape levers, the same %d plans, %d samples: %s '
      '(with the guard\'s stray alone: %s; of the %d truly clear). The pair binding most often at the flagged plans\' start '
      'poses: %s. Time: %.3f s per plan asked again (only the plans ok with the guard\'s stray)'
      % (STRAY, ' / '.join('%.3f' % (STRAY + v) for v in RUN_ON_B7), N_PLANS, SAMPLES, row_(TAB3), row_(TAB2[(False, 1)]), clear_n,
         bind_txt(BIND_RUN), t_run / max(1, sum(1 for r in RP[(False, 1)] if r['ok']))),
      TAB3[1] == 0, repro(small_r) if small_r else TAB3)

# ---- 4. samples: caution against work
SET = rows[:N_SET]
per = []
for n in SAMPLE_SET:
    t0 = time.time()
    rs = [x['r'] for x in SET] if n == SAMPLES else [ask(x['P'], n, STRAY0) for x in SET]
    dt = t_may / N_PLANS if n == SAMPLES else (time.time() - t0) / len(SET)
    per.append((n, sum(1 for r in rs if not r['ok']), sum(1 for r, x in zip(rs, SET) if r['ok'] and x['T']['least'] < CLEAR),
                sum(1 for r, x in zip(rs, SET) if not r['ok'] and x['T']['low'] >= CLEAR), dt))
true_close = sum(1 for x in SET if x['T']['least'] < CLEAR)
check('how samples trades caution for work, the first %d plans (%d of them truly closer than the clearance): %s. False oks '
      'are 0 at every count'
      % (N_SET, true_close, '; '.join('samples %d: %d flagged, %d false ok, %d false alarms, %.3f s per plan' % row for row in per)),
      all(row[2] == 0 for row in per), per)

per_c = []
for n in [n_ for n_ in SAMPLE_SET if n_ <= SAMPLES]:          # the 80-sample row is left out for capsules (run time)
    t0 = time.time()
    rs = RP[(True, 0)][:N_SET] if n == SAMPLES else [ask(x['P'], n, STRAY0, True, True) for x in SET]
    dt = TIME[True] if n == SAMPLES else (time.time() - t0) / len(SET)
    per_c.append((n, sum(1 for r in rs if not r['ok']), sum(1 for r, x in zip(rs, SET) if r['ok'] and x['T']['least'] < CLEAR),
                  sum(1 for r, x in zip(rs, SET) if not r['ok'] and x['T']['low'] >= CLEAR), dt))
check('the same with capsules and the per-shape levers, stray 0, the first %d plans (the %d-sample row left out for run time): %s. '
      'False oks are 0 at every count'
      % (N_SET, max(SAMPLE_SET), '; '.join('samples %d: %d flagged, %d false ok, %d false alarms, %.3f s per plan' % row for row in per_c)),
      all(row[2] == 0 for row in per_c), per_c)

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
