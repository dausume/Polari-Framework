"""
@module assembly_orchestrator.custom.ao_regions

ao-1 (ASSEMBLY_ORCHESTRATOR_PLAN): LEVEL 0 of the feasibility ladder. Every element (arm, gantry, hoist, lift, jig,
vice, elevator) is approximated by a simple region (spherical shell, box, column) and a force bound taken from its
cited ratings. The screen answers, per action and per assembly:

  infeasible   PROVEN by a necessary condition (outside every outer bound, or the covering elements' summed force
               bounds below the factored load, or a needed tool nowhere available)
  candidate    passes every necessary condition; it must be replayed at level 1 (arm_reach IK + joint torques,
               microfactory_action's six-equation split) before it counts. Every candidate names its replay.
  None         an input it needs is unknown (an unknown is never 0)

Level 0 can only reject. It never accepts on its own: simplified models need a review step, and here the review is
the level-1 replay (`level1_plan`).

The arm's force bound. A load W at horizontal distance d from the shoulder's pitch axis needs W*d of torque at that
joint, with the base turned to face the load (yaw-first arms; the moment arm is at most d otherwise). The arm's own
weight is IGNORED, which is optimistic when its links extend toward the load (the usual pose), so a load the bound
refuses is refused for real in that pose family; an arm whose links fold back past the shoulder is outside this
screen's claim and must go to level 1. Stated in every result.

Positions in mm, z up, forces in N, masses in kg, torques in N m. Pure: numbers in, dicts out.
"""
import math

import numpy as np

from shelving.custom.microfactory_action import G_N, STATIC

EPS = 1e-9


# ---------------------------------------------------------------- regions

def shell(center_mm, r_out_mm, r_in_mm=0.0, z_min_mm=None, basis=''):
    """An arm's sphere of actuation: a spherical shell about its shoulder, optionally cut below a plane (its mount
    surface or the shelf floor). r_out None stays unknown."""
    return dict(kind='shell', center_mm=list(center_mm), r_out_mm=r_out_mm, r_in_mm=r_in_mm, z_min_mm=z_min_mm,
                basis=basis)


def box(lo_mm, hi_mm, basis=''):
    """A gantry's tool-point travel (axis-aligned)."""
    return dict(kind='box', lo_mm=list(lo_mm), hi_mm=list(hi_mm), basis=basis)


def column(xy_lo_mm, xy_hi_mm, z_lo_mm, z_hi_mm, basis=''):
    """A hoist's hook (the gantry's XY travel x the rope's z range) or a lift's stroke over its footprint."""
    return box(list(xy_lo_mm) + [z_lo_mm], list(xy_hi_mm) + [z_hi_mm], basis)


def contains(region, p_mm):
    """True / False / None (unknown bound). Boundary counts as inside."""
    p = np.asarray(p_mm, float)
    if region['kind'] == 'shell':
        if region['r_out_mm'] is None:
            return None
        if region['z_min_mm'] is not None and p[2] < region['z_min_mm'] - EPS:
            return False
        d = float(np.linalg.norm(p - np.asarray(region['center_mm'], float)))
        return (region['r_in_mm'] or 0.0) - EPS <= d <= region['r_out_mm'] + EPS
    lo, hi = np.asarray(region['lo_mm'], float), np.asarray(region['hi_mm'], float)
    return bool(np.all(p >= lo - EPS) and np.all(p <= hi + EPS))


# ---------------------------------------------------------------- elements

def _el(name, kind, region, tools=(), basis='', **kw):
    return dict(name=name, kind=kind, region=region, tools=[dict(t) for t in tools], basis=basis, **kw)


def arm(name, shoulder_mm, r_out_mm, pitch_rating_nm, r_in_mm=0.0, z_min_mm=None, rating_kind='', tools=(),
        basis=''):
    """An arm locked on its carriage. pitch_rating_nm: the cited rating of its shoulder pitch joint (the joint that
    carries the load's moment), None if unknown."""
    return _el(name, 'arm', shell(shoulder_mm, r_out_mm, r_in_mm, z_min_mm, basis), tools, basis,
               pitch_rating_nm=pitch_rating_nm, rating_kind=rating_kind)


def gantry(name, lo_mm, hi_mm, z_force_n, tools=(), basis=''):
    """A gantry whose tool point carries load along z: z_force_n from its drivetrain check (mech_drivetrain)."""
    return _el(name, 'gantry', box(lo_mm, hi_mm, basis), tools, basis, capacity_n=z_force_n)


def hoist(name, xy_lo_mm, xy_hi_mm, z_lo_mm, z_hi_mm, capacity_n, basis=''):
    return _el(name, 'hoist', column(xy_lo_mm, xy_hi_mm, z_lo_mm, z_hi_mm, basis), (), basis, capacity_n=capacity_n)


def lift(name, xy_lo_mm, xy_hi_mm, z_lo_mm, z_hi_mm, capacity_n, basis=''):
    return _el(name, 'lift', column(xy_lo_mm, xy_hi_mm, z_lo_mm, z_hi_mm, basis), (), basis, capacity_n=capacity_n)


def fixture(name, kind, lo_mm, hi_mm, tools=(), basis=''):
    """A jig or a vice at a fixed place: it holds or presses, it carries no travelling load here."""
    return _el(name, kind, box(lo_mm, hi_mm, basis), tools, basis, capacity_n=0.0)


def tool(kind, basis='', **capability):
    """A tool an element carries or holds: e.g. tool('gripper', stroke_mm=40, grip_force_n=30),
    tool('driver', torque_nm=1.2), tool('press', force_n=800). A capability not given is unknown."""
    return dict(kind=kind, basis=basis, **capability)


# ---------------------------------------------------------------- force bounds

def lift_bound_n(el, p_mm):
    """Upper bound on the vertical force el can deliver at p (None if unknown)."""
    if el['kind'] == 'arm':
        if el['pitch_rating_nm'] is None:
            return None
        c = np.asarray(el['region']['center_mm'], float)
        d_m = float(np.hypot(*(np.asarray(p_mm, float)[:2] - c[:2]))) / 1000.0
        return math.inf if d_m < EPS else el['pitch_rating_nm'] / d_m
    return el.get('capacity_n')


# ---------------------------------------------------------------- tools

GRIP_NEEDS_MU = 'a friction grip needs the jaw-part friction coefficient from materialsScience interaction()'


def tool_need(kind, basis='', **need):
    """What an action needs: e.g. tool_need('gripper', width_mm=30, hold_kg=0.5, mu=None),
    tool_need('driver', torque_nm=0.8), tool_need('press', force_n=500)."""
    return dict(kind=kind, basis=basis, **need)


def _tool_ok(t, need, factor):
    """True / False / None for one tool against one need (necessary conditions only)."""
    if t['kind'] != need['kind']:
        return False, 'kind'
    why, unknown = [], False
    if need['kind'] == 'gripper':
        if need.get('width_mm') is not None:
            if t.get('stroke_mm') is None:
                unknown = True
            elif t['stroke_mm'] < need['width_mm']:
                why.append('stroke %g < width %g mm' % (t['stroke_mm'], need['width_mm']))
        if need.get('hold_kg') is not None:
            mu = need.get('mu')
            if mu is None or t.get('grip_force_n') is None:
                unknown = True
            else:
                # two opposed jaws, friction mu at each: 2 mu F >= W * factor
                req = need['hold_kg'] * G_N * factor / (2.0 * mu)
                if t['grip_force_n'] < req:
                    why.append('grip %g N < %.2f N (2 jaws, mu %g)' % (t['grip_force_n'], req, mu))
    else:
        for k, v in need.items():
            if k in ('kind', 'basis') or v is None:
                continue
            if t.get(k) is None:
                unknown = True
            elif t[k] < v * factor:
                why.append('%s %g < %g x %g' % (k, t[k], v, factor))
    if why:
        return False, '; '.join(why)
    return (None, 'capability unknown') if unknown else (True, '')


# ---------------------------------------------------------------- actions

def action(name, points_mm, mass_kg, com_mm=None, tools=(), extra_down_n=0.0, basis=''):
    """One action: the points the tool point must reach (grasp, carry waypoints, place), the moved body's mass
    (None if unknown), its centre of mass (default: the last point), the tools it needs, and an extra downward
    load such as an insertion force (N)."""
    pts = [list(p) for p in points_mm]
    return dict(name=name, points_mm=pts, mass_kg=mass_kg, com_mm=list(com_mm or pts[-1]),
                tools=[dict(t) for t in tools], extra_down_n=extra_down_n, basis=basis)


def _in_hull_xy(p, pts):
    """Is p inside the convex hull of pts (2D)? Small sets: a point inside every half-plane of the hull."""
    P = np.asarray(pts, float)[:, :2]
    q = np.asarray(p, float)[:2]
    if len(P) == 1:
        return bool(np.linalg.norm(P[0] - q) < 1e-6)
    hull = _hull(P)
    if len(hull) < 3:   # collinear: on the segment
        a, b = hull[0], hull[-1]
        ab, aq = b - a, q - a
        cr = ab[0] * aq[1] - ab[1] * aq[0]
        t = float(np.dot(aq, ab) / max(np.dot(ab, ab), EPS))
        return abs(cr) < 1e-6 and -EPS <= t <= 1 + EPS
    for i in range(len(hull)):
        a, b = hull[i], hull[(i + 1) % len(hull)]
        if (b[0] - a[0]) * (q[1] - a[1]) - (b[1] - a[1]) * (q[0] - a[0]) < -1e-6:
            return False
    return True


def _hull(P):
    pts = sorted(set(map(tuple, P)))
    if len(pts) <= 2:
        return [np.array(p) for p in pts]
    cross = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, up = [], []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(up) >= 2 and cross(up[-2], up[-1], p) <= 0:
            up.pop()
        up.append(p)
    return [np.array(p) for p in lo[:-1] + up[:-1]]


def screen_action(act, elements, factor=STATIC):
    """Level 0 for one action. -> dict(verdict, why, covering, carriers, tool_holders, load_n, bound_n, replay)."""
    out = dict(action=act['name'], factor=factor, arm_bound_note=(
        'arm bounds ignore the arm\'s own weight: valid for links extending toward the load; a folded-back arm '
        'goes to level 1'))
    if act['mass_kg'] is None:
        return dict(out, verdict=None, why='mass unknown')
    load = act['mass_kg'] * G_N * factor + act['extra_down_n'] * factor
    out['load_n'] = load
    unknown = []
    # elements that cover EVERY point of the action (one element doing the whole move)
    cover = {}
    for el in elements:
        c = [contains(el['region'], p) for p in act['points_mm']]
        cover[el['name']] = False if False in c else (None if None in c else True)
        if cover[el['name']] is None:
            unknown.append('%s region unknown' % el['name'])
    out['covering'] = sorted(n for n, v in cover.items() if v)
    # tools: each needed tool must be available on an element that covers the point where the tool acts
    # (the last point: the place / press / drive point)
    holders = {}
    for need in act['tools']:
        h, tool_unknown, fails = [], False, []
        for el in elements:
            if contains(el['region'], act['points_mm'][-1]) is False:
                continue
            for t in el['tools']:
                ok, why = _tool_ok(t, need, factor)
                if ok:
                    h.append(el['name'])
                elif ok is None:
                    tool_unknown = True
                elif why != 'kind':
                    fails.append('%s: %s' % (el['name'], why))
        holders[need['kind']] = sorted(set(h))
        if not h:
            if tool_unknown:
                unknown.append('tool %s: capability unknown (%s)' % (
                    need['kind'], GRIP_NEEDS_MU if need['kind'] == 'gripper' and need.get('mu') is None else
                    'a stated capability is missing'))
            else:
                return dict(out, verdict='infeasible', tool_holders=holders,
                            why='no element at the place point has a %s that meets the need%s' % (
                                need['kind'], (' (' + '; '.join(fails) + ')') if fails else ''))
    out['tool_holders'] = holders
    # carriers: elements that can push or pull vertically at the centre-of-mass point
    com = act['com_mm']
    carriers, bound, bound_unknown = [], 0.0, False
    for el in elements:
        if el['kind'] in ('jig', 'vice', 'elevator'):
            continue
        inside = contains(el['region'], com)
        if inside is False:
            continue
        b = lift_bound_n(el, com)
        carriers.append(dict(name=el['name'], kind=el['kind'], bound_n=b))
        if b is None or inside is None:
            bound_unknown = True
        else:
            bound += b
    out['carriers'] = carriers
    out['bound_n'] = None if bound_unknown else bound
    if not carriers:
        return dict(out, verdict='infeasible', why='no element can carry the body at its centre of mass')
    if not bound_unknown and bound < load - EPS:
        return dict(out, verdict='infeasible',
                    why='the carriers\' summed force bound %.2f N is below the factored load %.2f N' % (bound, load))
    if bound_unknown:
        unknown.append('a carrier\'s force bound is unknown')
    lifting_only = [c for c in carriers if c['kind'] in ('hoist', 'lift')]
    notes = []
    if lifting_only and len(lifting_only) == len(carriers):
        notes.append('carried by vertical supports only: lateral and tipping directions must be held by a jig\'s '
                     'locating faces (not modelled) or an arm')
    out['notes'] = notes
    if unknown:
        return dict(out, verdict=None, why='; '.join(unknown), replay='level 1 once the unknowns are filled')
    return dict(out, verdict='candidate', why='', replay='level 1: arm_reach IK at every point and '
                'microfactory_action.solve over the carriers (arms with their Jacobians at the reached pose)')


def screen_assembly(actions, elements, factor=STATIC):
    """Level 0 for a whole sequence. infeasible if any action is; candidate only if all are; None otherwise.
    Every action's result is kept, failures included."""
    res = [screen_action(a, elements, factor) for a in actions]
    vs = [r['verdict'] for r in res]
    v = 'infeasible' if 'infeasible' in vs else (None if None in vs else 'candidate')
    return dict(verdict=v, actions=res, infeasible=[r['action'] for r in res if r['verdict'] == 'infeasible'],
                unknown=[r['action'] for r in res if r['verdict'] is None])


def level1_plan(act, screen, elements, factor=STATIC):
    """The level-1 replay of a candidate. Carriers that are hoists or lifts need no kinematics, so when no arm
    carries, the six-equation split is solved here (each support at the centre of mass's xy, at its own region's
    top for a hoist and bottom for a lift, unless the caller gives attachment points later). With an arm among the
    carriers the replay needs its Jacobians at the reached pose (arm_reach in the MuJoCo container): returned as
    work to do, never guessed."""
    from shelving.custom import microfactory_action as MA
    if screen.get('verdict') != 'candidate':
        return dict(ran=False, why='only a candidate is replayed (verdict %r)' % (screen.get('verdict'),))
    by = {e['name']: e for e in elements}
    arms = [c['name'] for c in screen['carriers'] if c['kind'] in ('arm', 'gantry')]
    if arms:
        return dict(ran=False, needs=['arm_reach IK and Jacobians for %s at %s' % (n, act['points_mm'])
                                      for n in arms if by[n]['kind'] == 'arm']
                    + ['mech drivetrain_check for %s' % n for n in arms if by[n]['kind'] == 'gantry'],
                    why='a carrier needs its kinematics or drivetrain row')
    sup = []
    for c in screen['carriers']:
        el = by[c['name']]
        z = el['region']['hi_mm'][2] if el['kind'] == 'hoist' else el['region']['lo_mm'][2]
        sup.append(MA.lifting_support(el['name'], el['kind'], [act['com_mm'][0], act['com_mm'][1], z],
                                      el['capacity_n'], basis=el['basis']))
    loads = [dict(force_n=[0, 0, -act['extra_down_n']], point_mm=act['com_mm'], basis='extra down')] \
        if act['extra_down_n'] else []
    return dict(ran=True, result=MA.solve(MA.body(act['mass_kg'], act['com_mm'], loads), sup, factor))


# ---------------------------------------------------------------- design: where an arm's carriage must lock

def track_intervals(p0_mm, p1_mm, shoulder_up_mm, target_mm, r_out_mm, r_in_mm=0.0):
    """The parameter intervals u in [0, 1] along a straight carriage track p0 -> p1 at which the arm's shoulder
    (shoulder_up_mm above the carriage point) has target within its shell. Exact: the shoulder moves on a line, so
    |s(u) - t|^2 is a quadratic in u."""
    p0, p1, t = (np.asarray(v, float) for v in (p0_mm, p1_mm, target_mm))
    a0 = p0 + np.array([0.0, 0.0, shoulder_up_mm]) - t
    d = p1 - p0
    A, B, C = float(d @ d), float(2 * a0 @ d), float(a0 @ a0)

    def below(r):   # u where |s(u)-t| <= r, as an interval clipped to [0,1] (or None)
        if A < EPS:
            return (0.0, 1.0) if C <= r * r + EPS else None
        disc = B * B - 4 * A * (C - r * r)
        if disc < 0:
            return None
        s = math.sqrt(disc)
        lo, hi = max(0.0, (-B - s) / (2 * A)), min(1.0, (-B + s) / (2 * A))
        return (lo, hi) if lo <= hi + EPS else None

    outer = below(r_out_mm)
    if outer is None:
        return []
    if not r_in_mm:
        return [outer]
    inner = below(r_in_mm)
    if inner is None or inner[1] <= outer[0] or inner[0] >= outer[1]:
        return [outer]
    parts = [(outer[0], inner[0]), (inner[1], outer[1])]
    return [(a, b) for a, b in parts if b > a + EPS]


def lock_stops(p0_mm, p1_mm, shoulder_up_mm, targets_mm, r_out_mm, r_in_mm=0.0):
    """The fewest carriage lock positions along the track from which every target is reachable (level 0: shells
    only). Greedy by interval end is optimal when each target has ONE interval; with the inner-radius split a target
    may have two, and the result is then an upper bound (stated). -> dict(stops_u, stops_mm, unreachable, exact)."""
    p0, p1 = np.asarray(p0_mm, float), np.asarray(p1_mm, float)
    ivs = [track_intervals(p0, p1, shoulder_up_mm, t, r_out_mm, r_in_mm) for t in targets_mm]
    unreachable = [i for i, iv in enumerate(ivs) if not iv]
    exact = all(len(iv) <= 1 for iv in ivs)
    todo = sorted((i for i, iv in enumerate(ivs) if iv), key=lambda i: min(b for _, b in ivs[i]))
    stops, covered = [], set()
    for i in todo:
        if i in covered:
            continue
        u = min(b for _, b in ivs[i])
        stops.append(u)
        for j, iv in enumerate(ivs):
            if any(a - EPS <= u <= b + EPS for a, b in iv):
                covered.add(j)
    stops = sorted(stops)
    return dict(stops_u=stops, stops_mm=[(p0 + u * (p1 - p0)).tolist() for u in stops], unreachable=unreachable,
                exact=exact, note='' if exact else 'an inner radius split some targets\' intervals: an upper bound')


# ---------------------------------------------------------------- sphere approximations for clearance

def bounding_sphere(points_mm):
    """One sphere containing every point (centre of the bounding box, radius to the farthest point): conservative."""
    P = np.asarray(points_mm, float)
    c = (P.min(0) + P.max(0)) / 2.0
    return dict(center_mm=c.tolist(), r_mm=float(np.linalg.norm(P - c, axis=1).max()))


def sphere_set(points_mm, cells=2):
    """A tighter cover: split the bounding box into cells^3 cells and bound the points of each non-empty cell.
    Every point stays inside some sphere, so a clearance found against the set is still conservative."""
    P = np.asarray(points_mm, float)
    lo, hi = P.min(0), P.max(0)
    size = np.where(hi - lo > EPS, hi - lo, 1.0)
    idx = np.minimum(((P - lo) / size * cells).astype(int), cells - 1)
    out = []
    for key in sorted(set(map(tuple, idx))):
        out.append(bounding_sphere(P[np.all(idx == key, axis=1)]))
    return out


def _seg_point_dist(a, b, p):
    ab = b - a
    t = 0.0 if ab @ ab < EPS else float(np.clip((p - a) @ ab / (ab @ ab), 0.0, 1.0))
    return float(np.linalg.norm(a + t * ab - p))


def swept_clearance(moving, start_mm, end_mm, obstacles):
    """A body (sphere set, positioned relative to its reference point) moved in a straight line from start to end,
    against obstacle spheres. -> the smallest gap in mm (negative: they overlap) and the pair. Exact for spheres
    on a straight path (the closest approach of a point to a sphere centre along a segment)."""
    s, e = np.asarray(start_mm, float), np.asarray(end_mm, float)
    best = (math.inf, None, None)
    for i, m in enumerate(moving):
        off = np.asarray(m['center_mm'], float)
        for j, o in enumerate(obstacles):
            g = _seg_point_dist(s + off, e + off, np.asarray(o['center_mm'], float)) - m['r_mm'] - o['r_mm']
            if g < best[0]:
                best = (g, i, j)
    return dict(gap_mm=best[0], moving=best[1], obstacle=best[2])
