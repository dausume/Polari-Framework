"""
@module assembly_orchestrator.custom.ao_cameras

ao-4a (ASSEMBLY_ORCHESTRATOR_PLAN): cameras as PAIRS. Every camera exists twice, once in the real space and once in
the twin, and the two must match (Dustin 2026-12-24: "where cameras are mapped to both in real and in sim, since they
have to match"). A pair holds both poses; their difference beyond the tolerance is a `camera_moved` event.

Mounts:
  fixed        on the shelf frame
  arm          on an arm that also works (its wrist): it sees the tool point closely, but it goes where the work
               goes, so it cannot be counted on to watch anything else while its arm is busy
  camera_arm   on an arm whose only job is to carry the camera: it can be sent to look
A moving mount's pose comes from its arm's joint state, in the real space and in the twin alike.

Coverage (level 0): which cameras can see which critical points, by view cone, range and line of sight past
obstacle spheres. Seeing a point is necessary for catching an event there, not sufficient (resolution, lighting and
the detector decide the rest), so coverage can only prove a point UNWATCHED. It is the measure for choosing between
arm cameras, dedicated camera arms or both: add cameras until every critical point has the views it needs.

Positions in mm, z up. Pure: numbers in, dicts out.
"""
import math

import numpy as np

EPS = 1e-9
MOUNTS = ('fixed', 'arm', 'camera_arm')


def _unit(v):
    v = np.asarray(v, float)
    n = float(np.linalg.norm(v))
    if n < EPS:
        raise ValueError('a direction of zero length')
    return v / n


def view(position_mm, axis, basis=''):
    """One camera pose: where it is and where its optical axis points."""
    return dict(position_mm=list(np.asarray(position_mm, float)), axis=_unit(axis).tolist(), basis=basis)


def camera(name, mount, real, sim, half_angle_deg, range_mm, parent='', busy=False, basis='', pixels_across=None):
    """A camera pair. real / sim: view() in the real space and in the twin (None = not registered yet).
    half_angle_deg: half the field of view (a cone; the narrower image side, to stay on the safe side).
    range_mm: (nearest, farthest) distance at which it resolves what it must (None = unknown).
    parent: the element carrying it (an arm's name) for a moving mount. busy: an `arm` mount whose arm is working
    now. pixels_across: image pixels across the full view cone (2 x half_angle), None = unknown."""
    if mount not in MOUNTS:
        raise ValueError('mount must be one of %s' % (MOUNTS,))
    if mount != 'fixed' and not parent:
        raise ValueError('a moving mount names the arm that carries it')
    return dict(name=name, mount=mount, real=real, sim=sim, half_angle_deg=half_angle_deg,
                range_mm=None if range_mm is None else tuple(range_mm), parent=parent, busy=busy, basis=basis,
                pixels_across=pixels_across)


def mismatch(cam):
    """How far the real camera is from its twin camera: position (mm) and axis angle (deg). None if either pose is
    not registered."""
    if cam['real'] is None or cam['sim'] is None:
        return None
    d = float(np.linalg.norm(np.asarray(cam['real']['position_mm']) - np.asarray(cam['sim']['position_mm'])))
    c = float(np.clip(np.dot(cam['real']['axis'], cam['sim']['axis']), -1.0, 1.0))
    return dict(position_mm=d, angle_deg=math.degrees(math.acos(c)))


def matches(cam, position_tol_mm, angle_tol_deg):
    """True / False / None. False is a `camera_moved` event. A tolerance not given leaves it unknown."""
    m = mismatch(cam)
    if m is None or position_tol_mm is None or angle_tol_deg is None:
        return None
    return m['position_mm'] <= position_tol_mm + EPS and m['angle_deg'] <= angle_tol_deg + EPS


def _blocked(a, b, spheres):
    """Does the segment a -> b pass through any sphere? (a sphere containing an endpoint does not count: the point
    looked at may lie on its own part's surface)"""
    ab = b - a
    L2 = float(ab @ ab)
    for i, s in enumerate(spheres):
        c, r = np.asarray(s['center_mm'], float), s['r_mm']
        if np.linalg.norm(c - a) <= r + EPS or np.linalg.norm(c - b) <= r + EPS:
            continue
        t = 0.0 if L2 < EPS else float(np.clip((c - a) @ ab / L2, 0.0, 1.0))
        if np.linalg.norm(a + t * ab - c) < r - EPS:
            return i
    return None


def sees(cam, point_mm, obstacles=(), space='real'):
    """Can the camera see the point, in the real space or in the twin? -> dict(ok, why). ok None when the pose or
    the range is unknown."""
    v = cam[space]
    if v is None:
        return dict(ok=None, why='no %s pose' % space)
    p, o = np.asarray(point_mm, float), np.asarray(v['position_mm'], float)
    d = float(np.linalg.norm(p - o))
    if d < EPS:
        return dict(ok=False, why='at the lens')
    ang = math.degrees(math.acos(float(np.clip((p - o) @ np.asarray(v['axis']) / d, -1.0, 1.0))))
    if ang > cam['half_angle_deg'] + 1e-9:
        return dict(ok=False, why='outside the view cone (%.1f deg > %.1f)' % (ang, cam['half_angle_deg']))
    if cam['range_mm'] is None:
        return dict(ok=None, why='range unknown')
    if not cam['range_mm'][0] - EPS <= d <= cam['range_mm'][1] + EPS:
        return dict(ok=False, why='out of range (%.0f mm)' % d)
    b = _blocked(o, p, obstacles)
    if b is not None:
        return dict(ok=False, why='blocked by obstacle %d' % b)
    return dict(ok=True, why='')


def coverage(cameras, points, obstacles=(), views_needed=1, space='real', count_busy=False):
    """Per critical point, the cameras that see it. points: {name: [x, y, z]} or {name: (xyz, views_needed)}.
    A busy arm camera is left out unless count_busy (it is looking at its own work).
    -> dict(points, unwatched, unknown, ok). ok False: a point has fewer views than it needs (proven unwatched);
    ok None: enough only if an unknown camera counts."""
    out, unwatched, unknown = {}, [], []
    for name, spec in points.items():
        xyz, need = (spec if isinstance(spec, tuple) else (spec, views_needed))
        seen, maybe = [], []
        for c in cameras:
            if c['busy'] and not count_busy:
                continue
            s = sees(c, xyz, obstacles, space)
            (seen if s['ok'] else maybe if s['ok'] is None else []).append(c['name'])
        out[name] = dict(seen_by=seen, unknown=maybe, needed=need)
        if len(seen) < need:
            (unknown if len(seen) + len(maybe) >= need else unwatched).append(name)
    return dict(points=out, unwatched=unwatched, unknown=unknown,
                ok=False if unwatched else (None if unknown else True))


def aim(position_mm, at_mm, basis=''):
    """A view from a position, looking at a point."""
    return view(position_mm, np.asarray(at_mm, float) - np.asarray(position_mm, float), basis)


def camera_arm_views(name, parent, shoulder_mm, r_out_mm, target_mm, half_angle_deg, range_mm, obstacles=(), n=64,
                     z_min_mm=None):
    """Where a dedicated camera arm could hold its camera to see a target: sample points on spheres about the
    target (at the near and far range) that lie inside the arm's reach shell, aim each at the target, keep those
    with a clear line of sight. Level 0: the arm's joints are not solved, so each view is a candidate for the IK
    check. -> a list of camera() pairs (real = sim = the candidate pose), nearest the shoulder first."""
    t, s = np.asarray(target_mm, float), np.asarray(shoulder_mm, float)
    out = []
    for r in sorted(set(range_mm)):
        for k in range(n):   # a Fibonacci sphere: even directions without a random seed
            z = 1 - 2 * (k + 0.5) / n
            phi = k * math.pi * (3 - math.sqrt(5))
            p = t + r * np.array([math.sqrt(1 - z * z) * math.cos(phi), math.sqrt(1 - z * z) * math.sin(phi), z])
            if np.linalg.norm(p - s) > r_out_mm + EPS or (z_min_mm is not None and p[2] < z_min_mm):
                continue
            v = aim(p, t, 'candidate view, level 0')
            c = camera('%s@%d' % (name, len(out)), 'camera_arm', v, v, half_angle_deg, range_mm, parent=parent)
            if sees(c, t, obstacles)['ok']:
                out.append(c)
    return sorted(out, key=lambda c: float(np.linalg.norm(np.asarray(c['real']['position_mm']) - s)))


def cover_with(cameras, candidates, points, obstacles=(), views_needed=1):
    """Add candidate cameras (for example camera-arm views) until every point has its views: greedy, the candidate
    covering the most still-short points first. An upper bound on the number needed (greedy), and a camera arm can
    hold only ONE of its candidate views at a time, so candidates of one parent count once per parent at a time.
    -> dict(added, coverage)."""
    chosen, used_parents = [], set()
    pool = list(candidates)
    while True:
        cov = coverage(list(cameras) + chosen, points, obstacles, views_needed)
        short = cov['unwatched'] + cov['unknown']
        if not short:
            break
        best, gain = None, 0
        for c in pool:
            if c['parent'] and c['parent'] in used_parents:
                continue
            g = sum(1 for n in short if sees(c, points[n][0] if isinstance(points[n], tuple) else points[n],
                                             obstacles)['ok'])
            if g > gain:
                best, gain = c, g
        if best is None:
            break
        chosen.append(best)
        pool.remove(best)
        if best['parent']:
            used_parents.add(best['parent'])
    return dict(added=[c['name'] for c in chosen], cameras=chosen,
                coverage=coverage(list(cameras) + chosen, points, obstacles, views_needed))
