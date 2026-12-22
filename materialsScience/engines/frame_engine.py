"""
@module materialsScience.engines.frame_engine

cft-8 (CONTACT_AND_FASTENING_PLAN, level C1b; K-2: the frame solver lives in materialsScience and mech calls it by
name). A linear-elastic 3-D frame solver for shared reactions: the forces a redundant support set carries are fixed
by the stiffness of the parts, which rigid-body equilibrium (mech cft-4) cannot see.

WHAT IT SOLVES. Small displacements, linear elastic. Units N, mm, MPa (N/mm^2), N*mm.
  nodes      {name: [x, y, z] mm}
  beams      [{name, i, j, E, G, A, Iy, Iz, J, ref?}]  Euler-Bernoulli 3-D beam elements (no shear deformation).
             Local x runs i -> j; `ref` (default global Z, or global X when the member is along Z) lies in the local
             x-y plane: local z = x cross ref, local y = z cross x. Iz resists bending in the local x-y plane, Iy in
             the local x-z plane, J with G resists torsion.
  links      [{name, master, slave}]  a rigid offset: the slave node moves with the master as a rigid body
             (u_s = u_m + theta_m x r, theta_s = theta_m, r = x_s - x_m). It stands for material treated as rigid
             and is reported as such.
  joints     [{name, a, b, frame: [x, y, z] unit vectors, transmits: ['tx', ..., 'rz']}]  each transmitted axis is
             an exact constraint e . (u_b - u_a) = 0 (or on rotations); a = None is ground. Released axes carry
             nothing. The joint force is the Lagrange multiplier: what a applies to b, at the joint point. Either
             side may be None (ground), not both.
  loads      [{node, F: [N], M: [N*mm]}]  and  member_loads [{beam, w: [N/mm, global]}]  (uniform over the beam).

HOW (cft-8b). The stiffness is assembled sparse; every rigid link is substituted exactly (the slave's six dofs
written from its master's, u = T u_r), so links add no constraint rows; the displacements are solved on the null
space of the joint rows (exact, no penalty), and the joint forces come from the same SVD.

CONSTRAINTS ARE EXACT (Lagrange multipliers), not penalty springs, so no stiffness is invented for a joint. Two
consequences are checked before any number is returned:
  rigid redundancy  the joint rows are linearly dependent (rank C < rows): the parts and links between those
                    joints are rigid, so how the dependent joints share the load depends on joint stiffness, which
                    no row holds. Refused, naming the joints in the dependent set; with redundant='combine'
                    (cft-8b, REDUNDANT_COMBINE) solved when no ground joint is among them, the dependent joints
                    flagged not unique and grouped with their resultant.
  mechanism         the stiffness is singular on the motions the constraints allow: a free motion. Refused, naming
                    the nodes that move.

PROOFS (run in-process, `proofs()`; mech refuses frame results while any fails):
  AWC Design Aid No. 6 (2007) Figures 1, 15, 23 and 29, the same printed formulas the buildings structure engine
  reproduces (file sha1 be1c1cfda776ef63f25d3d0a6ffa07b8373101b8), and two statics facts that need no source: a
  load at the centre of a symmetric four-support frame goes W/4 to each support, and a determinate structure gives
  the same reactions whatever its stiffness.

@consumers mech.custom.reactions (cft-8)
"""
import math

import numpy as np
from scipy import sparse

PROV = 'cft-8'
ENGINE = 'polari frame_engine (numpy, Lagrange-multiplier constraints)'
AXES = ('tx', 'ty', 'tz', 'rx', 'ry', 'rz')
#: relative tolerance on singular values for the two rank tests (constraint rows; reduced stiffness).
RANK_RTOL = 1e-10
#: a proof value agrees when |engine - printed| <= PROOF_RTOL x |printed| (+ the proof's own rounding allowance).
PROOF_RTOL = 1e-8
PROOF_WHY = ('The printed formulas are exact fractions and cubic beam elements are exact at nodes for these loads, so '
             'only floating-point arithmetic separates the two: 1e-8 relative.')


class FrameRefusal(Exception):
    def __init__(self, payload):
        Exception.__init__(self, payload.get('error', ''))
        self.payload = payload


def _refuse(error, **kw):
    raise FrameRefusal(dict(ok=False, error=error, provenance=PROV, **kw))


def _skew(r):
    return np.array([[0.0, -r[2], r[1]], [r[2], 0.0, -r[0]], [-r[1], r[0], 0.0]])


def local_axes(xi, xj, ref=None):
    d = np.asarray(xj, float) - np.asarray(xi, float)
    L = float(np.linalg.norm(d))
    if L <= 1e-9:
        _refuse('a beam of zero length from %s to %s' % (list(xi), list(xj)))
    ex = d / L
    if ref is None:
        ref = np.array([0.0, 0.0, 1.0]) if abs(ex[2]) < 0.999 else np.array([1.0, 0.0, 0.0])
    ref = np.asarray(ref, float)
    ez = np.cross(ex, ref)
    if np.linalg.norm(ez) < 1e-9:
        _refuse('beam reference vector %s is parallel to the beam' % list(ref))
    ez = ez / np.linalg.norm(ez)
    ey = np.cross(ez, ex)
    return L, np.array([ex, ey, ez])


def beam_k_local(E, G, A, Iy, Iz, J, L):
    k = np.zeros((12, 12))
    ea, gj = E * A / L, G * J / L
    k[0, 0] = k[6, 6] = ea
    k[0, 6] = k[6, 0] = -ea
    k[3, 3] = k[9, 9] = gj
    k[3, 9] = k[9, 3] = -gj
    a, b, c, d = 12 * E * Iz / L ** 3, 6 * E * Iz / L ** 2, 4 * E * Iz / L, 2 * E * Iz / L
    for (i, j, v) in ((1, 1, a), (1, 5, b), (1, 7, -a), (1, 11, b), (5, 5, c), (5, 7, -b), (5, 11, d),
                      (7, 7, a), (7, 11, -b), (11, 11, c)):
        k[i, j] = k[j, i] = v
    a, b, c, d = 12 * E * Iy / L ** 3, 6 * E * Iy / L ** 2, 4 * E * Iy / L, 2 * E * Iy / L
    for (i, j, v) in ((2, 2, a), (2, 4, -b), (2, 8, -a), (2, 10, -b), (4, 4, c), (4, 8, b), (4, 10, d),
                      (8, 8, a), (8, 10, b), (10, 10, c)):
        k[i, j] = k[j, i] = v
    return k


def _fixed_end(wl, L):
    """Equivalent nodal loads (local) for a uniform local load wl = [qx, qy, qz] N/mm."""
    qx, qy, qz = wl
    f = np.zeros(12)
    f[0] = f[6] = qx * L / 2.0
    f[1] = f[7] = qy * L / 2.0
    f[5], f[11] = qy * L * L / 12.0, -qy * L * L / 12.0
    f[2] = f[8] = qz * L / 2.0
    f[4], f[10] = -qz * L * L / 12.0, qz * L * L / 12.0
    return f


def _num(v, what):
    try:
        x = float(v)
    except (TypeError, ValueError):
        _refuse('%s is not a number: %r' % (what, v))
    if not math.isfinite(x):
        _refuse('%s is not finite: %r' % (what, v))
    return x


def solve(nodes, beams, links=(), joints=(), loads=(), member_loads=(), redundant='refuse'):
    """Solve the frame. -> {ok, displacements, joints (forces), beams (end forces), equilibrium} or a refusal dict.
    redundant 'refuse' (default) | 'combine' (cft-8b; see REDUNDANT_COMBINE)."""
    try:
        return _solve(nodes, beams, links, joints, loads, member_loads, redundant)
    except FrameRefusal as r:
        return dict(r.payload)


def _root(slave_of, n):
    """The node a link chain ends at (a node that is no link's slave)."""
    seen = set()
    while n in slave_of:
        if n in seen:
            _refuse('rigid links form a loop through node %r' % n)
        seen.add(n)
        n = slave_of[n][0]
    return n


def _solve(nodes, beams, links, joints, loads, member_loads, redundant='refuse'):
    if redundant not in ('refuse', 'combine'):
        _refuse("redundant must be 'refuse' or 'combine', got %r" % redundant, knob='redundant')
    names = list(nodes)
    idx = {n: k for k, n in enumerate(names)}
    X = {n: np.asarray(nodes[n], float) for n in names}
    ndof = 6 * len(names)
    Ki, Kj, Kv = [], [], []
    f = np.zeros(ndof)
    bdata = {}
    for b in beams:
        for key in ('E', 'G', 'A', 'Iy', 'Iz', 'J'):
            if not _num(b.get(key), 'beam %s %s' % (b.get('name'), key)) > 0:
                _refuse('beam %s: %s must be positive, got %r' % (b.get('name'), key, b.get(key)),
                        beam=b.get('name'), knob=key)
        if b['i'] not in idx or b['j'] not in idx:
            _refuse('beam %s joins unknown nodes %r, %r' % (b['name'], b['i'], b['j']))
        L, lam = local_axes(X[b['i']], X[b['j']], b.get('ref'))
        T = np.zeros((12, 12))
        for q in range(4):
            T[3 * q:3 * q + 3, 3 * q:3 * q + 3] = lam
        kl = beam_k_local(float(b['E']), float(b['G']), float(b['A']), float(b['Iy']), float(b['Iz']),
                          float(b['J']), L)
        dofs = list(range(6 * idx[b['i']], 6 * idx[b['i']] + 6)) + list(range(6 * idx[b['j']], 6 * idx[b['j']] + 6))
        kg = T.T @ kl @ T
        Ki.extend(np.repeat(dofs, 12))
        Kj.extend(np.tile(dofs, 12))
        Kv.extend(kg.ravel())
        bdata[b['name']] = dict(L=L, T=T, k=kl, dofs=dofs, feq=np.zeros(12))
    for ml in member_loads:
        bd = bdata.get(ml['beam'])
        if bd is None:
            _refuse('member load on unknown beam %r' % ml['beam'])
        w = np.asarray(ml['w'], float)
        fe = _fixed_end(bd['T'][:3, :3] @ w, bd['L'])
        bd['feq'] += fe
        f[bd['dofs']] += bd['T'].T @ fe
    for ld in loads:
        if ld['node'] not in idx:
            _refuse('load on unknown node %r' % ld['node'])
        k = 6 * idx[ld['node']]
        f[k:k + 3] += np.asarray(ld.get('F', (0, 0, 0)), float)
        f[k + 3:k + 6] += np.asarray(ld.get('M', (0, 0, 0)), float)

    K = sparse.csr_matrix((Kv, (Ki, Kj)), shape=(ndof, ndof))

    # ---- rigid links: each slave node moves with its master as a rigid body, substituted exactly (u = T u_r) ------
    slave_of = {}
    for ln in links:
        m, s_ = ln['master'], ln['slave']
        if m not in idx or s_ not in idx:
            _refuse('link %s joins unknown nodes %r, %r' % (ln['name'], m, s_))
        if s_ in slave_of:
            _refuse('node %r is the slave of two links (%s, %s)' % (s_, slave_of[s_][1], ln['name']))
        slave_of[s_] = (m, ln['name'])
    free_nodes = [n for n in names if n not in slave_of]
    ridx = {n: k for k, n in enumerate(free_nodes)}
    nred = 6 * len(free_nodes)
    Ti, Tj, Tv = [], [], []
    for n in names:
        k = 6 * idx[n]
        if n not in slave_of:
            r0 = 6 * ridx[n]
            for c in range(6):
                Ti.append(k + c), Tj.append(r0 + c), Tv.append(1.0)
            continue
        m = _root(slave_of, n)
        r0 = 6 * ridx[m]
        Sk = _skew(X[n] - X[m])
        for c in range(3):
            Ti.append(k + c), Tj.append(r0 + c), Tv.append(1.0)              # u_s = u_m - [r]x theta_m
            Ti.append(k + 3 + c), Tj.append(r0 + 3 + c), Tv.append(1.0)      # theta_s = theta_m
            for d in range(3):
                if Sk[c, d] != 0.0:
                    Ti.append(k + c), Tj.append(r0 + 3 + d), Tv.append(-Sk[c, d])
    Tm = sparse.csr_matrix((Tv, (Ti, Tj)), shape=(ndof, nred))
    Kr = (Tm.T @ K @ Tm).toarray()
    fr_ = Tm.T @ f

    rows, rmeta = [], []
    for jt in joints:
        a, b = jt.get('a'), jt.get('b')
        if (a is None and b is None) or any(n is not None and n not in idx for n in (a, b)):
            _refuse('joint %s joins unknown nodes %r, %r' % (jt['name'], a, b))
        if a is not None and b is not None and np.linalg.norm(X[a] - X[b]) > 1e-6:
            _refuse('joint %s: nodes %s and %s are not at one point (%.6g mm apart); a joint acts at one point'
                    % (jt['name'], a, b, float(np.linalg.norm(X[a] - X[b]))))
        fr = {'x': np.asarray(jt['frame'][0], float), 'y': np.asarray(jt['frame'][1], float),
              'z': np.asarray(jt['frame'][2], float)}
        for ax in jt['transmits']:
            e = fr[ax[1]]
            off = 0 if ax[0] == 't' else 3
            row = np.zeros(ndof)
            if b is not None:
                row[6 * idx[b] + off:6 * idx[b] + off + 3] += e
            if a is not None:
                row[6 * idx[a] + off:6 * idx[a] + off + 3] -= e
            rows.append(row)
            rmeta.append(('joint', jt['name'], ax))
    nc = len(rows)
    C = (sparse.csr_matrix(np.array(rows)) @ Tm).toarray() if nc else np.zeros((0, nred))

    # ---- rigid redundancy: dependent constraint rows ----------------------------------------------------------
    if nc:
        cn = np.linalg.norm(C, axis=1)
        zero = [rmeta[k] for k in range(nc) if cn[k] <= 1e-12]
        if zero:
            _refuse('joint axes that constrain nothing (both sides are one rigid node): %s' % ', '.join(
                '%s %s' % (n, ax) for _k, n, ax in zero), verdict='rigid redundancy',
                dependent=[dict(kind=k, name=n) for k, n, _ax in zero], dependent_count=len(zero))
        Cn = C / cn[:, None]
        U, sv, Vt = np.linalg.svd(Cn, full_matrices=True)
        rank = int(np.sum(sv > RANK_RTOL * sv[0]))
    else:
        rank, U, sv, Vt, cn = 0, np.zeros((0, 0)), np.zeros(0), np.eye(nred), np.zeros(0)
    dep = U[:, rank:] if nc else np.zeros((0, 0))
    shared_rows = set(np.where(np.max(np.abs(dep), axis=1) > 1e-8)[0]) if dep.size else set()
    if rank < nc:
        named = []
        for k in sorted(shared_rows):
            key = (rmeta[k][0], rmeta[k][1])
            if key not in named:
                named.append(key)
        byname = {j['name']: j for j in joints}
        at_ground = [n for _k, n in named if byname[n].get('a') is None or byname[n].get('b') is None]
        if redundant == 'refuse' or at_ground:
            _refuse('rigid redundancy: %d constraint(s) depend on the others among %s. The parts and offsets between '
                    'them are rigid in this model, so how they share the load depends on the stiffness of the joints '
                    'themselves, which no row holds; no numbers%s' % (
                        nc - rank, ', '.join('%s %s' % k for k in named),
                        '' if redundant == 'refuse' else ' (the ground joints %s are among them)' % ', '.join(at_ground)),
                    verdict='rigid redundancy', dependent=[dict(kind=k, name=n) for k, n in named],
                    dependent_count=nc - rank)

    # ---- mechanism: stiffness singular on the allowed motions --------------------------------------------------
    Z = Vt[rank:].T if nc else np.eye(nred)
    Kz = Z.T @ Kr @ Z
    kmax = max(float(np.max(np.abs(K.diagonal()))) if ndof else 0.0, 1e-30)
    if Kz.size:
        ev, evec = np.linalg.eigh(Kz)
        if ev[0] <= RANK_RTOL * kmax:
            mode = Tm @ (Z @ evec[:, 0])
            moving = []
            for n in names:
                k = 6 * idx[n]
                if np.max(np.abs(mode[k:k + 6])) > 1e-6 * np.max(np.abs(mode)):
                    moving.append(n)
            free = int(np.sum(ev <= RANK_RTOL * kmax))
            _refuse('a mechanism: %d free motion(s) the beams and joints do not resist; nodes that move: %s'
                    % (free, ', '.join(moving[:20])), verdict='mechanism', moving_nodes=moving, free_motions=free)

    # ---- solve on the allowed motions; the joint forces from the same factors ----------------------------------
    ur = Z @ np.linalg.solve(Kz, Z.T @ fr_) if Kz.size else np.zeros(nred)
    u = Tm @ ur
    if nc:
        g = fr_ - Kr @ ur                      # = C^T lam (K u + C^T lam = f, reduced)
        mu = U[:, :rank] @ ((Vt[:rank] @ g) / sv[:rank])
        lam = mu / cn                          # minimum-norm where rows are dependent; unique elsewhere
    else:
        lam = np.zeros(0)
    # K u + C^T lam = f: the constraint force on the dofs is -C^T lam.
    joint_out = {}
    byname = {j['name']: j for j in joints}
    for k, (kind, name, ax) in enumerate(rmeta):
        if kind != 'joint':
            continue
        jt = byname[name]
        e = np.asarray(jt['frame']['xyz'.index(ax[1])], float)
        rec = joint_out.setdefault(name, dict(joint=name, a=jt.get('a'), b=jt.get('b'), force_n=np.zeros(3),
                                              moment_nmm=np.zeros(3), components={}, unique=True,
                                              shared_components=[]))
        val = -float(lam[k])                    # what a applies to b along e
        rec['components'][ax] = val
        if k in shared_rows:
            rec['unique'] = False
            rec['shared_components'].append(ax)
        if ax[0] == 't':
            rec['force_n'] += val * e
        else:
            rec['moment_nmm'] += val * e
    groups = _groups(dep, shared_rows, rmeta, byname, joint_out, X, slave_of, Cn) if shared_rows else []
    beam_out = {}
    for name, bd in bdata.items():
        d = bd['T'] @ u[bd['dofs']]
        fl = bd['k'] @ d - bd['feq']
        beam_out[name] = dict(end_forces_local=fl, L=bd['L'])
    # equilibrium: ground reactions + applied loads, about the origin
    F, M = np.zeros(3), np.zeros(3)
    for n in names:
        k = 6 * idx[n]
        F += f[k:k + 3]
        M += f[k + 3:k + 6] + np.cross(X[n], f[k:k + 3])
    for jt in joints:
        if jt['name'] not in joint_out or (jt.get('a') is not None and jt.get('b') is not None):
            continue
        rec = joint_out[jt['name']]
        sgn, at = (1.0, X[jt['b']]) if jt.get('a') is None else (-1.0, X[jt['a']])   # ground is a, or ground is b
        F += sgn * rec['force_n']
        M += sgn * (rec['moment_nmm'] + np.cross(at, rec['force_n']))
    load_scale = max(float(np.max(np.abs(f))) if f.size else 0.0, 1.0)
    span = max([float(np.max(np.abs(v))) for v in X.values()] + [1.0])
    return dict(ok=True, provenance=PROV, engine=ENGINE,
                displacements={n: u[6 * idx[n]:6 * idx[n] + 6] for n in names},
                joints=joint_out, beams=beam_out, redundant_groups=groups,
                rigid_redundancy=dict(dependent=int(nc - rank), mode=redundant) if groups else None,
                equilibrium=dict(force_n=F, moment_nmm=M,
                                 ok=bool(np.linalg.norm(F) <= 1e-7 * load_scale
                                         and np.linalg.norm(M) <= 1e-7 * load_scale * span)))


REDUNDANT_COMBINE = ('cft-8b: redundant=\'combine\' solves a frame whose joint constraints are dependent (rigid '
                     'redundancy) when no ground joint is among them. The displacements and the member forces are '
                     'unique (they do not depend on how dependent joints split a load); a joint component in the '
                     'dependent set is not, and is flagged (unique False, shared_components): its number is the '
                     'minimum-norm split, one of many. Each set of joints that share load this way is a group; when '
                     'every joint of a group joins the same two rigid nodes, the group resultant (what one node applies '
                     'to the other, about the second node) is unique and is given.')


def _groups(dep, shared_rows, rmeta, byname, joint_out, X, slave_of, Cn=None):
    """Joints whose constraints are dependent, grouped by the rigid nodes they share (a basis vector of the null space
    may mix independent groups, so it is not used to group), with the resultant of a group that joins one pair of
    rigid nodes. cft-8c: in a group with no single resultant, the joints of the group on one node have a fixed resultant
    on that node when every other joint there is unique (resultants_on). Each group's own dependency count is its rows minus their rank; when the counts do not add up to the
    whole, the groups are not independent and they are reported as one group with no resultant."""
    parent = {}

    def find(a):
        while parent.setdefault(a, a) != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    def roots(n):
        jt = byname[n]
        return [('node', _root(slave_of, jt[s])) for s in ('a', 'b') if jt.get(s) is not None]
    for k in shared_rows:
        n = rmeta[k][1]
        for r in roots(n):
            parent[find(r)] = find(('joint', n))
    comp = {}
    for k in shared_rows:
        comp.setdefault(find(('joint', rmeta[k][1])), []).append(k)
    counts = {c: len(ks) - int(np.linalg.matrix_rank(Cn[ks], tol=None)) for c, ks in comp.items()} if Cn is not None \
        else {}
    if Cn is None or sum(counts.values()) != dep.shape[1]:
        comp = {'all': sorted(shared_rows)}
        counts = {'all': dep.shape[1]}
        mixed = True
    else:
        mixed = False
    parent = {}
    for c, ks in comp.items():
        for k in ks:
            parent[rmeta[k][1]] = c
    sets = {}
    for n, c in parent.items():
        sets.setdefault(c, []).append(n)
    out = []
    for c, members in sets.items():
        members = sorted(set(members))
        pairs = set()
        ends = {}
        for n in members:
            jt = byname[n]
            ra = _root(slave_of, jt['a']) if jt.get('a') is not None else None
            rb = _root(slave_of, jt['b']) if jt.get('b') is not None else None
            ends[n] = (ra, rb)
            pairs.add(frozenset((ra, rb)))
        g = dict(joints=members, pairs=len(pairs), dependent=counts[c])
        if len(pairs) == 1 and not mixed:
            p_, q_ = ends[members[0]]
            F, M = np.zeros(3), np.zeros(3)
            for n in members:
                rec, jt = joint_out[n], byname[n]
                sgn = 1.0 if ends[n] == (p_, q_) else -1.0     # what p_ applies to q_
                at = X[jt['b'] if jt.get('b') is not None else jt['a']]
                F += sgn * rec['force_n']
                M += sgn * (rec['moment_nmm'] + np.cross(at - X[q_], rec['force_n']))
            g.update(unique=True, from_node=p_, to_node=q_, force_n=F, moment_nmm=M, about=q_,
                     note='the resultant %s applies to %s, moments about %s: unique' % (p_, q_, q_))
        else:
            # cft-8c: the joints of the group on one rigid node (a bracket held to a post by two screws, a panel
            # held by its clamps). Their resultant ON that node is minus everything else on it, so it is fixed when no
            # other joint on the node is dependent (the node's other joints are unique; its loads are given).
            dependent_joints = {rmeta[k][1] for k in shared_rows}
            on = []
            for nd in sorted({r for e in ends.values() for r in e} - {None}, key=str):
                sub = [n for n in members if nd in ends[n]]
                others = [m for m in dependent_joints if m not in sub and nd in (
                    _root(slave_of, byname[m]['a']) if byname[m].get('a') is not None else None,
                    _root(slave_of, byname[m]['b']) if byname[m].get('b') is not None else None)]
                if others or mixed:
                    continue
                F, M = np.zeros(3), np.zeros(3)
                for n in sub:
                    rec, jt = joint_out[n], byname[n]
                    sgn = 1.0 if ends[n][1] == nd else -1.0          # what the joint applies to nd
                    at = X[jt['b'] if jt.get('b') is not None else jt['a']]
                    F += sgn * rec['force_n']
                    M += sgn * (rec['moment_nmm'] + np.cross(at - X[nd], rec['force_n']))
                on.append(dict(node=nd, joints=sub, force_n=F, moment_nmm=M, about=nd,
                               note='the resultant these joints apply to node %s, moments about it: unique (the '
                                    'node\'s other joints are unique; its member forces and loads are fixed)' % nd))
            g.update(unique=False, resultants_on=on,
                     note=('the groups are not independent' if mixed else 'the group joins %d node pairs' % len(pairs))
                     + ': no single resultant is fixed' + ('; the resultants on %d rigid node(s) are' % len(on)
                                                            if on else ''))
        out.append(g)
    return out


# ---- proofs ---------------------------------------------------------------------------------------------------

DA6 = dict(source='AWC Design Aid No. 6, Beam Design Formulas with Shear and Moment Diagrams (2007)',
           url='https://awc.org/wp-content/uploads/2021/12/AWC-DA6-BeamFormulas-0710.pdf',
           file_sha1='be1c1cfda776ef63f25d3d0a6ffa07b8373101b8')
#: (key, figure, supports at the span ends 'pin'|'fixed', spans, [(quantity, at x/l, coefficient, printed quote)]).
#: The 0.4215 l deflections print a rounded divisor (185); their allowance is half a unit of it, 0.5/185.
DA6_FIGURES = (
    ('fig-1', 'Figure 1 Simple Beam - Uniformly Distributed Load', ['pin', 'pin'], [1],
     [('reaction', 0.0, 1 / 2, 'R = V = wl/2'), ('moment', 0.5, 1 / 8, 'Mmax (at center) = wl^2/8'),
      ('deflection', 0.5, 5 / 384, 'Dmax (at center) = 5wl^4/384EI')]),
    ('fig-15', 'Figure 15 Beam Fixed at One End, Supported at Other - Uniformly Distributed Load', ['pin', 'fixed'],
     [1], [('reaction', 0.0, 3 / 8, 'R1 = V1 = 3wl/8'), ('reaction', 1.0, 5 / 8, 'R2 = V2 = 5wl/8'),
           ('moment', 1.0, 1 / 8, 'Mmax = wl^2/8'), ('moment', 0.375, 9 / 128, 'M1 (at x = 3/8 l) = 9/128 wl^2'),
           ('deflection', 0.25, 9 / 2048, 'Dx = wx/48EI (l^3 - 3lx^2 + 2x^3), taken at x = l/4'),
           ('deflection', 0.4215, 1 / 185, 'Dmax (at x = .4215 l) = wl^4/185EI')]),
    ('fig-23', 'Figure 23 Beam Fixed at Both Ends - Uniformly Distributed Load', ['fixed', 'fixed'], [1],
     [('reaction', 0.0, 1 / 2, 'R = V = wl/2'), ('moment', 0.0, 1 / 12, 'Mmax (at ends) = wl^2/12'),
      ('moment', 0.5, 1 / 24, 'M1 (at center) = wl^2/24'),
      ('deflection', 0.5, 1 / 384, 'Dmax (at center) = wl^4/384EI')]),
    ('fig-29', 'Figure 29 Continuous Beam - Two Equal Spans - Uniformly Distributed Load', ['pin', 'pin', 'pin'],
     [1, 1], [('reaction', 0.0, 3 / 8, 'R1 = V1 = R3 = V3 = 3wl/8'), ('reaction', 1.0, 10 / 8, 'R2 = 10wl/8'),
              ('moment', 1.0, 1 / 8, 'M1 = wl^2/8'), ('moment', 0.375, 9 / 128, 'M2 (at 3l/8) = 9wl^2/128'),
              ('deflection', 0.4215, 1 / 185, 'Dmax (at 0.4215 l) = wl^4/185EI')]),
)
ROUNDED_185 = 0.5 / 185
#: arbitrary proof inputs (the same as the buildings engine's): span 4000 mm, 2 N/mm, E 10000 MPa, I 2e7 mm^4.
P_L, P_W, P_E, P_I = 4000.0, 2.0, 10000.0, 2.0e7
P_G, P_A, P_J = 4000.0, 1.0e4, 4.0e7


def _beam_model(supports, spans, stations):
    """A straight beam along x, load -z, split at every station (x/l of one span) in every span."""
    l = P_L
    xs = sorted({round(s * l + k * l, 9) for k in range(len(spans)) for s in stations + [0.0, 1.0]})
    nodes = {'n%d' % i: [x, 0.0, 0.0] for i, x in enumerate(xs)}
    beams, mls = [], []
    for i in range(len(xs) - 1):
        nm = 'b%d' % i
        beams.append(dict(name=nm, i='n%d' % i, j='n%d' % (i + 1), E=P_E, G=P_G, A=P_A, Iy=P_I, Iz=P_I, J=P_J))
        mls.append(dict(beam=nm, w=[0.0, 0.0, -P_W]))
    frame = [[1, 0, 0], [0, 1, 0], [0, 0, 1]]
    joints = []
    for k, kind in enumerate(supports):
        x = k * l
        n = 'n%d' % xs.index(round(x, 9))
        t = ['ty', 'tz', 'rx'] + (['tx'] if k == 0 or kind == 'fixed' else [])
        if kind == 'fixed':
            t += ['ry', 'rz']
        joints.append(dict(name='s%d' % k, a=None, b=n, frame=frame, transmits=t))
    return nodes, beams, joints, mls, xs


def _da6_value(res, xs, quantity, at):
    l = P_L
    x = at * l
    k = xs.index(min(xs, key=lambda v: abs(v - x)))
    if quantity == 'reaction':
        rec = next(r for r in res['joints'].values() if r['b'] == 'n%d' % k)   # ground is a: force on the beam
        return rec['force_n'][2] / (P_W * l)
    if quantity == 'deflection':
        return -res['displacements']['n%d' % k][2] / (P_W * l ** 4 / (P_E * P_I))
    # moment: the bending moment about the beam's local z at node k, from the beam on either side
    if k < len(xs) - 1:
        fl = res['beams']['b%d' % k]['end_forces_local']
        m = fl[5]
    else:
        fl = res['beams']['b%d' % (k - 1)]['end_forces_local']
        m = fl[11]
    return abs(m) / (P_W * l * l)


def proofs():
    """Every published value against the engine. -> {ok, proofs: [...], failed}."""
    out = []
    for key, fig, supports, spans, values in DA6_FIGURES:
        stations = sorted({v[1] for v in values if 0.0 < v[1] < 1.0})
        nodes, beams, joints, mls, xs = _beam_model(supports, spans, stations)
        res = solve(nodes, beams, joints=joints, member_loads=mls)
        for q, at, coef, quote in values:
            if not res.get('ok'):
                out.append(dict(proof='awc-da6:%s' % key, figure=fig, quantity=q, at=at, quote=quote, ok=False,
                                error=res.get('error')))
                continue
            got = _da6_value(res, xs, q, at)
            tol = PROOF_RTOL + (ROUNDED_185 if coef == 1 / 185 else 0.0)
            if coef == 1 / 185:
                # the divisor is printed whole: the engine's divisor must lie within 184.5..185.5
                ok = 184.5 <= 1.0 / got <= 185.5
            else:
                ok = abs(got - coef) <= tol * abs(coef)
            out.append(dict(proof='awc-da6:%s' % key, figure=fig, quantity=q, at=at, quote=quote, printed=coef,
                            engine=got, ok=bool(ok), tolerance=tol,
                            tolerance_why=PROOF_WHY if coef != 1 / 185 else
                            'divisor printed as the whole number 185: any divisor 184.5..185.5 agrees'))
    out.extend(_statics_proofs())
    return dict(ok=all(p['ok'] for p in out), proofs=out, failed=[p for p in out if not p['ok']], source=DA6,
                engine=ENGINE)


def grillage(load_at=(0.5, 0.5), W=1000.0, a=600.0, b=300.0, rigid_supports=True):
    """A flat a x b frame: four edge beams and two centre beams, a point load W (N, -z) at (load_at) x (a, b),
    ball supports (tx, ty, tz) at the four corners. Used by the proofs and the selftest."""
    pts = {}
    for i, x in enumerate((0.0, a / 2, a)):
        for j, y in enumerate((0.0, b / 2, b)):
            pts['g%d%d' % (i, j)] = [x, y, 0.0]
    lx, ly = load_at[0] * a, load_at[1] * b
    pts['load'] = [lx, ly, 0.0]
    sec = dict(E=3500.0, G=1300.0, A=200.0, Iy=4.0e4, Iz=4.0e4, J=6.0e4)
    lines = []
    for j in range(3):
        lines.append(['g0%d' % j, 'g1%d' % j, 'g2%d' % j])
    for i in range(3):
        lines.append(['g%d0' % i, 'g%d1' % i, 'g%d2' % i])
    beams, used = [], set()
    for line in lines:
        seq = list(line)
        p0, p1 = np.array(pts[seq[0]]), np.array(pts[seq[-1]])
        d = p1 - p0
        t = float(np.dot(np.array([lx, ly, 0.0]) - p0, d) / np.dot(d, d))
        if 0 < t < 1 and np.linalg.norm(p0 + t * d - np.array([lx, ly, 0.0])) < 1e-9 \
                and all(np.linalg.norm(np.array(pts[n]) - np.array([lx, ly, 0.0])) > 1e-9 for n in seq):
            seq.append('load')
            seq.sort(key=lambda n: float(np.dot(np.array(pts[n]) - p0, d)))
        for k in range(len(seq) - 1):
            nm = '%s-%s' % (seq[k], seq[k + 1])
            if nm not in used:
                used.add(nm)
                beams.append(dict(name=nm, i=seq[k], j=seq[k + 1], **sec))
    load_node = next((n for n, p in pts.items() if n != 'load' and abs(p[0] - lx) < 1e-9 and abs(p[1] - ly) < 1e-9),
                     'load')
    if load_node != 'load' or not any('load' in (bm['i'], bm['j']) for bm in beams):
        pts.pop('load', None)
    frame = [[1, 0, 0], [0, 1, 0], [0, 0, 1]]
    joints = [dict(name='post-%s' % c, a=None, b=c, frame=frame, transmits=['tx', 'ty', 'tz'])
              for c in ('g00', 'g20', 'g02', 'g22')]
    loads = [dict(node=load_node, F=[0.0, 0.0, -W])]
    return pts, beams, joints, loads


def _statics_proofs():
    out = []
    W = 1000.0
    nodes, beams, joints, loads = grillage((0.5, 0.5), W)
    res = solve(nodes, beams, joints=joints, loads=loads)
    vals = [res['joints'][j['name']]['force_n'][2] for j in joints] if res.get('ok') else []
    out.append(dict(proof='statics:symmetric-four-support', quantity='vertical reaction / W at each corner',
                    quote='CONTACT_AND_FASTENING_PLAN cft-8 acceptance: "the symmetric four-bracket shelf gives W/4 '
                          'each" (by symmetry and sum Fz = 0)',
                    printed=0.25, engine=[v / W for v in vals],
                    ok=bool(res.get('ok') and all(abs(v / W - 0.25) <= PROOF_RTOL for v in vals)),
                    tolerance=PROOF_RTOL, tolerance_why=PROOF_WHY, error=res.get('error')))
    # a determinate structure: a cantilever on one fixed support, reactions independent of stiffness
    got = []
    for E in (1000.0, 200000.0):
        nodes = {'a': [0, 0, 0], 'b': [500, 0, 0], 'c': [500, 200, 0]}
        bms = [dict(name='ab', i='a', j='b', E=E, G=E / 2.6, A=100.0, Iy=1e4, Iz=2e4, J=3e4),
               dict(name='bc', i='b', j='c', E=E, G=E / 2.6, A=100.0, Iy=1e4, Iz=2e4, J=3e4)]
        jts = [dict(name='fix', a=None, b='a', frame=[[1, 0, 0], [0, 1, 0], [0, 0, 1]], transmits=list(AXES))]
        r = solve(nodes, bms, joints=jts, loads=[dict(node='c', F=[0, 0, -100.0])])
        got.append(r)
    ok = all(g.get('ok') for g in got)
    if ok:
        f0, m0 = got[0]['joints']['fix']['force_n'], got[0]['joints']['fix']['moment_nmm']
        f1, m1 = got[1]['joints']['fix']['force_n'], got[1]['joints']['fix']['moment_nmm']
        # statics: Fz = 100 N up; moment of the -100 N load at (500, 200, 0) is r x F = (-20000, 50000, 0) N*mm,
        # so the support moment is (20000, -50000, 0)
        want_f, want_m = np.array([0, 0, 100.0]), np.array([20000.0, -50000.0, 0.0])
        ok = all(np.allclose(v, w, rtol=PROOF_RTOL, atol=1e-6) for v, w in ((f0, want_f), (f1, want_f),
                                                                            (m0, want_m), (m1, want_m)))
    out.append(dict(proof='statics:determinate-independent-of-stiffness',
                    quantity='fixed-support force and moment of an L cantilever at E = 1000 and 200000 MPa',
                    quote='statics: Fz = 100 N, M = -(r x F) = (20000, -50000, 0) N*mm, whatever the stiffness',
                    printed=[0, 0, 100.0, 20000.0, -50000.0, 0.0],
                    engine=[list(map(float, g['joints']['fix']['force_n'])) + list(map(float, g['joints']['fix']['moment_nmm']))
                            for g in got if g.get('ok')],
                    ok=bool(ok), tolerance=PROOF_RTOL, tolerance_why=PROOF_WHY))
    # a rigid offset: a 100 N load hung 150 mm off a fixed node through a rigid link
    r = solve({'a': [0, 0, 0], 'b': [0, 150.0, 0], 'c': [300.0, 0, 0]},
              [dict(name='ac', i='a', j='c', E=1000.0, G=400.0, A=100.0, Iy=1e4, Iz=1e4, J=2e4)],
              links=[dict(name='off', master='a', slave='b')],
              joints=[dict(name='fix', a=None, b='a', frame=[[1, 0, 0], [0, 1, 0], [0, 0, 1]], transmits=list(AXES))],
              loads=[dict(node='b', F=[0, 0, -100.0])])
    ok = bool(r.get('ok') and np.allclose(r['joints']['fix']['moment_nmm'], [15000.0, 0, 0], rtol=PROOF_RTOL))
    out.append(dict(proof='statics:rigid-offset', quantity='support moment of a load hung on a rigid offset',
                    quote='statics: the load\'s moment is r x F = (0, 150, 0) x (0, 0, -100) = (-15000, 0, 0) N*mm, '
                          'so ground applies (15000, 0, 0) N*mm',
                    printed=[15000.0, 0.0, 0.0],
                    engine=list(map(float, r['joints']['fix']['moment_nmm'])) if r.get('ok') else None,
                    ok=ok, tolerance=PROOF_RTOL, tolerance_why=PROOF_WHY, error=r.get('error')))
    return out


_GATE = {}


def gate():
    """Cached proofs; frame results are refused while any fails."""
    if 'r' not in _GATE:
        _GATE['r'] = proofs()
    return _GATE['r']
