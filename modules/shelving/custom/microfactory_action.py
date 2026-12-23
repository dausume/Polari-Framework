"""
@module shelving.custom.microfactory_action

mfc-3 + mfc-4 (MICROFACTORY_CONFIG_PLAN): one action as a free body, its load split among the elements whose regions
cover it, forces only.

THE BODY. The part (or the sub-assembly) being moved: mass at its centre of mass, plus the action's own loads (an
insertion force, for example). Every load is multiplied by the governing static coefficient (1.25, D-mfc-1), so a
support's capacity is what it can deliver at the static-test level. Positions in mm, the origin anywhere, z up.

THE SUPPORTS. Each element taking part is a support with its own unknowns:
- hoist: pulls up along +z at its hook (0 <= F <= capacity);
- lift: pushes up along +z at its contact point (0 <= F <= capacity);
- arm: a force (3) and a moment (3) at its tool point. Its joint torques at the pose are tau = tau0 + Jp^T F +
  Jr^T M (tau0: its own weight at that pose, arm_reach.holding_torque with no payload), and each |tau_j| is
  compared with the arm's cited rating (arm_models.RATINGS).

THE SPLIT (mfc-4). A linear program finds the support forces that balance the body (six equations) with the smallest
worst utilisation (share / capacity; for an arm, the worst |tau_j| / rating_j). The objective is the smallest worst
case, not the cheapest set (longevity first).

UNIQUENESS. Lead-screw hoists, screw-fed lifts and servo arms are POSITION controlled: when several of them share a
load redundantly, the real split follows their stiffness, which no row or source holds yet. Such a split is reported
as 'indeterminate' with ok None (a feasible split exists, the real one is unknown) and the redundant degree. It
becomes unique when:
- the position-controlled supports alone are determinate (full column rank), and
- every other support is FORCE controlled (a torque-limited drive), with a stated force tolerance. The tolerance's
  worst case is carried through to every position-controlled share and added to the utilisations (robust).
An unknown tolerance leaves the robust answer unknown. mech.custom.shared_reactions (cft-8) will solve the stiffness
case once the elements exist as rows (mfc-1); it needs MechAssembly rows, which these elements do not have yet.

Pure: numbers in, dict out.
"""
import numpy as np
from scipy.optimize import linprog

from shelving.custom import microfactory_rating as MR

STATIC = MR.FACTORS[MR.GOVERNING]['static_test_powered'][0]   # 1.25, D-mfc-1
G_N = MR.G_N
RANK_RTOL = 1e-9
UP = np.array([0.0, 0.0, 1.0])


def body(mass_kg, com_mm, loads=()):
    """The moved body. loads: [{'force_n': [x,y,z], 'point_mm': [x,y,z], 'basis': str}]. Unknown mass -> stays None."""
    return dict(mass_kg=mass_kg, com_mm=list(com_mm), loads=[dict(l) for l in loads])


def lifting_support(name, kind, point_mm, capacity_n, control='position', force_tol_n=None, basis=''):
    """A hoist (pulls up) or a lift (pushes up), one force along +z. capacity_n None stays unknown."""
    if kind not in ('hoist', 'lift'):
        raise ValueError('kind must be hoist or lift')
    return dict(name=name, kind=kind, point_mm=list(point_mm), capacity_n=capacity_n, control=control,
                force_tol_n=force_tol_n, basis=basis, n=1)


def arm_support(name, point_mm, tau0_nm, jp, jr, rating_nm, rating_kind='', control='position', force_tol_n=None,
                basis=''):
    """An arm gripping the body at its tool point: unknowns F (3) and M (3). jp, jr: 3 x n_joints Jacobians at the
    pose (world frame, per joint); tau0_nm: joint torques of the arm's own weight at the pose."""
    return dict(name=name, kind='arm', point_mm=list(point_mm), tau0_nm=np.asarray(tau0_nm, float),
                jp=np.asarray(jp, float), jr=np.asarray(jr, float), rating_nm=np.asarray(rating_nm, float),
                rating_kind=rating_kind, control=control,
                force_tol_n=None if force_tol_n is None else np.broadcast_to(np.asarray(force_tol_n, float), (6,)),
                basis=basis, n=6)


def _columns(s, com_m):
    r = np.asarray(s['point_mm'], float) / 1000.0 - com_m
    if s['kind'] == 'arm':
        cols = [np.concatenate([e, np.cross(r, e)]) for e in np.eye(3)]
        cols += [np.concatenate([np.zeros(3), e]) for e in np.eye(3)]
        return np.array(cols).T
    return np.concatenate([UP, np.cross(r, UP)]).reshape(6, 1)


def _rank(a):
    if a.size == 0:
        return 0
    sv = np.linalg.svd(a, compute_uv=False)
    return int((sv > RANK_RTOL * max(sv[0], 1e-300)).sum())


def solve(b, supports, factor=STATIC):
    """Split the body's factored loads among the supports. -> dict(ok, verdict, worst, shares, ...)."""
    if b['mass_kg'] is None:
        return dict(ok=None, why='body mass unknown')
    com = np.asarray(b['com_mm'], float) / 1000.0
    w = np.zeros(6)
    w[:3] += np.array([0.0, 0.0, -b['mass_kg'] * G_N * factor])
    for l in b['loads']:
        f = np.asarray(l['force_n'], float) * factor
        r = np.asarray(l['point_mm'], float) / 1000.0 - com
        w += np.concatenate([f, np.cross(r, f)])
    cols, idx = [], []
    for i, s in enumerate(supports):
        c = _columns(s, com)
        idx.append(list(range(sum(x.shape[1] for x in cols), sum(x.shape[1] for x in cols) + c.shape[1])))
        cols.append(c)
    A = np.hstack(cols) if cols else np.zeros((6, 0))
    n = A.shape[1]
    unknown_cap = [s['name'] for s in supports if s['kind'] != 'arm' and s['capacity_n'] is None]

    # uniqueness: position-controlled columns P, force-controlled columns F
    P = [k for s, ix in zip(supports, idx) if s['control'] == 'position' for k in ix]
    F = [k for s, ix in zip(supports, idx) if s['control'] == 'force' for k in ix]
    AP, AF = A[:, P], A[:, F]
    rank_p = _rank(AP)
    tol = []
    for s in supports:
        if s['control'] == 'force':
            t = s['force_tol_n']
            tol += list(np.atleast_1d(t)) if t is not None else [None] * s['n']
    unique = rank_p == len(P)
    S, robust_known, why_robust = None, True, ''
    if unique and F:
        if any(t is None for t in tol):
            robust_known, why_robust = False, 'a force-controlled support has no stated force tolerance'
        else:
            pinv = np.linalg.pinv(AP)
            resid = AF - AP @ (pinv @ AF)
            if np.abs(resid).max() > 1e-9 * max(1.0, np.abs(AF).max()):
                unique, why_robust = False, ('a force error of a force-controlled support is not reacted by the '
                                             'position-controlled ones (the body would move)')
            else:
                S = -pinv @ AF
    tol_v = np.array([t if t is not None else 0.0 for t in tol])
    dev = np.zeros(n)           # worst |deviation| of each unknown from the force tolerances
    if S is not None:
        dev[P] = np.abs(S) @ tol_v
        dev[F] = tol_v

    # LP: variables x (n) and t; minimise t
    A_ub, b_ub, bounds = [], [], []
    for s, ix in zip(supports, idx):
        if s['kind'] != 'arm':
            k = ix[0]
            bounds.append((0.0, None))
            if s['capacity_n'] is not None:
                row = np.zeros(n + 1)
                row[k], row[-1] = 1.0 / s['capacity_n'], -1.0
                A_ub.append(row)
                b_ub.append(-dev[k] / s['capacity_n'])
        else:
            bounds += [(None, None)] * 6
            G = np.hstack([s['jp'].T, s['jr'].T])        # n_joints x 6
            Gd = np.abs(G) @ dev[ix]                      # worst torque deviation per joint
            for j in range(G.shape[0]):
                for sign in (1.0, -1.0):
                    row = np.zeros(n + 1)
                    row[ix] = sign * G[j] / s['rating_nm'][j]
                    row[-1] = -1.0
                    A_ub.append(row)
                    b_ub.append(-(sign * s['tau0_nm'][j] + Gd[j]) / s['rating_nm'][j])
    bounds.append((0.0, None))
    c = np.zeros(n + 1)
    c[-1] = 1.0
    res = linprog(c, A_ub=np.array(A_ub) if A_ub else None, b_ub=np.array(b_ub) if b_ub else None,
                  A_eq=np.hstack([A, np.zeros((6, 1))]), b_eq=-w, bounds=bounds, method='highs')
    ra = _rank(A)
    base = dict(factor=factor, load_wrench=w.tolist(), rank_all=ra, unknowns=n,
                unconstrained=6 - ra, unconstrained_note='' if ra == 6 else (
                    '%d direction(s) of motion are held by no support: balanced for these exact loads only (a '
                    'disturbance moves the body, as a part balanced on one lift tips)' % (6 - ra)),
                rank_position=rank_p, position_unknowns=len(P), redundant_degree=len(P) - rank_p,
                unknown_capacity=unknown_cap)
    if res.status != 0:
        x_ls = np.linalg.lstsq(A, -w, rcond=None)[0] if n else np.zeros(0)
        balanced = n and np.abs(A @ x_ls + w).max() <= 1e-9 * max(1.0, np.abs(w).max())
        why = ('the supports can balance the load only by pushing where they pull (or pulling where they push)'
               if balanced else 'mechanism: the supports cannot balance the load (a direction or moment unsupported)')
        return dict(base, ok=False, verdict='infeasible', why=why)
    x, t = res.x[:-1], res.x[-1]
    shares, util = [], {}
    for s, ix in zip(supports, idx):
        if s['kind'] != 'arm':
            k = ix[0]
            u = None if s['capacity_n'] is None else (x[k] + dev[k]) / s['capacity_n']
            shares.append(dict(name=s['name'], kind=s['kind'], control=s['control'], force_n=float(x[k]),
                               worst_deviation_n=float(dev[k]), capacity_n=s['capacity_n'], utilisation=u))
        else:
            G = np.hstack([s['jp'].T, s['jr'].T])
            tau = s['tau0_nm'] + G @ x[ix]
            ut = (np.abs(tau) + np.abs(G) @ dev[ix]) / s['rating_nm']
            u = float(ut.max())
            shares.append(dict(name=s['name'], kind='arm', control=s['control'], force_n=x[ix][:3].tolist(),
                               moment_nm=x[ix][3:].tolist(), tau_nm=tau.tolist(), joint_utilisation=ut.tolist(),
                               rating_kind=s['rating_kind'], utilisation=u))
        util[s['name']] = u
    known = [(v, k) for k, v in util.items() if v is not None]
    worst = max(known) if known else (None, None)
    if not unique:
        verdict, ok, why = 'indeterminate', None, why_robust or (
            'the position-controlled supports share the load redundantly (degree %d): the real split follows their '
            'stiffness, which is unknown; make one force-controlled with a stated tolerance, or solve with '
            'shared_reactions once the elements are rows' % (len(P) - rank_p))
    elif F and not robust_known:
        verdict, ok, why = 'force-controlled split', None, why_robust
    else:
        verdict = 'force-controlled split' if F else 'unique'
        ok = None if unknown_cap else bool(worst[0] is not None and worst[0] <= 1.0 + 1e-12)
        why = ('capacity unknown: %s' % ', '.join(unknown_cap)) if unknown_cap else (
            '' if ok else 'worst utilisation %.3f (%s) is over 1' % worst)
    return dict(base, ok=ok, verdict=verdict, why=why, worst_utilisation=worst[0], worst_element=worst[1],
                shares=shares, lp_min_worst=float(t))
