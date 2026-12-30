"""
@module assembly_orchestrator.custom.ao_obsfield

ao-4d (ASSEMBLY_ORCHESTRATOR_PLAN): the OBSERVATIONAL VECTOR FIELD (Dustin 2026-12-24). The open space (the air) of a
configuration carries, at every point, one vector per camera that observes that point. Cameras modulate the field:
each applies its cone, its range, its line of sight and its resolution. Observation quality for a part or an action
is then an EQUATION evaluated on the field at reference locations, not something only a model has an opinion about;
every result names the equation used, so an agent can read which equation judged a part and reason about what could
be missed there. Some gaps are acceptable: a reference location may state the quality it needs, or that a gap there
is accepted and why.

THE VECTOR. For camera i seeing point p:
  v_i    the unit direction from p to the camera
  rho_i  the image resolution there, px per mm:  rho = pixels_across / (2 d tan(half_angle)),  d = |camera - p|
The field value at p is the set {(v_i, rho_i)}. No camera -> the empty set.

THE EQUATIONS (EQUATIONS below holds their text; results carry the id):
  obs-info      M(p) = sum_i rho_i^2 (I - v_i v_i^T)
                A camera measures a displacement only across its line of sight, never along it. M adds up what
                all cameras measure: px^2 per mm^2, per direction.
  obs-detect    delta(u) = k / sqrt(u^T M u)
                the smallest displacement along the unit direction u that moves the image by k pixels (k: what
                the detector needs, a measured property of the detector; None leaves delta unknown).
  obs-worst     delta_worst = k / sqrt(lambda_min(M)), along the eigenvector of the smallest eigenvalue.
                One camera: lambda_min = 0, delta is infinite along its line of sight (depth is not observed).
  obs-surface   q(n) = max_i rho_i max(0, n . v_i)
                for a surface patch with outward normal n: the resolution ON the surface, with foreshortening.
                0 when no camera faces it.

KNOWN OBJECTS ACT ON THE FIELD TOO (Dustin 2026-12-24). Every body the twin holds (parts, jigs, the shelf, the
arms' own links, the part being carried) blocks lines of sight, so it removes vectors from the air behind it.
`occluders` turns the twin's bodies into the spheres that do this, and `over_action` evaluates the field at every
frame of an action, because the arm and the carried part move through the field and shadow it as they go: a
reference location is judged by its WORST frame.

Positions in mm. Pure: numbers in, dicts out.
"""
import math

import numpy as np

from assembly_orchestrator.custom import ao_cameras as CAM

EQUATIONS = {
    'obs-info': 'M(p) = sum_i rho_i^2 (I - v_i v_i^T);  rho_i = pixels_across_i / (2 d_i tan(half_angle_i))',
    'obs-detect': 'delta(u) = k / sqrt(u^T M u)   [mm: the smallest displacement along u that moves an image k px]',
    'obs-worst': 'delta_worst = k / sqrt(lambda_min(M)), along that eigenvector',
    'obs-surface': 'q(n) = max_i rho_i max(0, n . v_i)   [px per mm on a surface with outward normal n]',
}
SINGULAR = 1e-12


def vectors_at(cameras, p_mm, obstacles=(), space='real', count_busy=False):
    """The field at one point: one vector per camera that sees it. -> dict(vectors, unknown).
    unknown: cameras that might see it but whose pose, range or pixel count is not known."""
    p = np.asarray(p_mm, float)
    vs, unknown = [], []
    for c in cameras:
        if c['busy'] and not count_busy:
            continue
        s = CAM.sees(c, p, obstacles, space)
        if s['ok'] is None:
            unknown.append('%s: %s' % (c['name'], s['why']))
            continue
        if not s['ok']:
            continue
        if c.get('pixels_across') is None:
            unknown.append('%s: pixel count unknown' % c['name'])
            continue
        o = np.asarray(c[space]['position_mm'], float)
        d = float(np.linalg.norm(o - p))
        rho = c['pixels_across'] / (2.0 * d * math.tan(math.radians(c['half_angle_deg'])))
        vs.append(dict(camera=c['name'], v=((o - p) / d).tolist(), rho_px_per_mm=rho, distance_mm=d))
    return dict(vectors=vs, unknown=unknown)


def information(vectors):
    """obs-info: the 3 x 3 matrix M."""
    M = np.zeros((3, 3))
    for x in vectors:
        v = np.asarray(x['v'], float)
        M += x['rho_px_per_mm'] ** 2 * (np.eye(3) - np.outer(v, v))
    return M


def detectable_mm(vectors, k_px, direction=None):
    """obs-detect (a direction given) or obs-worst (none given). -> dict(equation, delta_mm, direction, ...).
    delta_mm is math.inf where nothing observes that direction; None when k is unknown."""
    M = information(vectors)
    if direction is not None:
        u = np.asarray(direction, float)
        u = u / np.linalg.norm(u)
        q = float(u @ M @ u)
        d = None if k_px is None else (math.inf if q <= SINGULAR else k_px / math.sqrt(q))
        return dict(equation='obs-detect', delta_mm=d, direction=u.tolist(), utMu=q)
    w, V = np.linalg.eigh(M)
    lam = float(max(w[0], 0.0))
    d = None if k_px is None else (math.inf if lam <= SINGULAR * max(1.0, float(w[-1])) else k_px / math.sqrt(lam))
    return dict(equation='obs-worst', delta_mm=d, direction=V[:, 0].tolist(), lambda_min=lam,
                eigenvalues=[float(x) for x in w])


def surface_quality(vectors, normal):
    """obs-surface: the best resolution on a surface patch, and which camera gives it."""
    n = np.asarray(normal, float)
    n = n / np.linalg.norm(n)
    best, who = 0.0, None
    for x in vectors:
        q = x['rho_px_per_mm'] * max(0.0, float(n @ np.asarray(x['v'], float)))
        if q > best:
            best, who = q, x['camera']
    return dict(equation='obs-surface', px_per_mm=best, camera=who)


def reference(point_mm, need_mm=None, direction=None, normal=None, need_px_per_mm=None, accept_gap=''):
    """A reference location on a part or along an action.
    need_mm          the displacement that must be detectable there (along `direction`, or in the worst direction
                     if none is given); None = nothing is required, the value is only reported
    normal           the surface's outward normal, if surface detail matters there
    need_px_per_mm   the surface resolution needed (with `normal`)
    accept_gap       a reason: a shortfall here is accepted (some coverage and resolution gaps are acceptable)"""
    return dict(point_mm=list(point_mm), need_mm=need_mm, direction=None if direction is None else list(direction),
                normal=None if normal is None else list(normal), need_px_per_mm=need_px_per_mm,
                accept_gap=accept_gap)


def evaluate(cameras, references, k_px, obstacles=(), space='real'):
    """Evaluate the field at each reference location. -> {name: dict(verdict, equations, values, ...)}, and a
    summary. verdict: 'ok', 'gap', 'accepted gap' (a gap whose reference says why it is acceptable), or None
    (unknown: k not measured, or a camera's data missing so the true value may be better).
    Each result lists the equations used, with their text, so the reader (a person or an agent) can check it."""
    out = {}
    for name, r in references.items():
        f = vectors_at(cameras, r['point_mm'], obstacles, space)
        vs = f['vectors']
        det = detectable_mm(vs, k_px, r['direction'])
        used = ['obs-info', det['equation']]
        res = dict(cameras=[x['camera'] for x in vs], n_vectors=len(vs), delta_mm=det['delta_mm'],
                   delta_direction=det['direction'], unknown_cameras=f['unknown'])
        short, k_missing = [], False
        if r['need_mm'] is not None:
            if det['delta_mm'] is None:
                k_missing = True
            elif det['delta_mm'] > r['need_mm']:
                short.append('detectable %s mm, needed %g mm' % (
                    'nothing (inf)' if math.isinf(det['delta_mm']) else '%.3f' % det['delta_mm'], r['need_mm']))
        if r['normal'] is not None:
            sq = surface_quality(vs, r['normal'])
            used.append('obs-surface')
            res['surface_px_per_mm'] = sq['px_per_mm']
            res['surface_camera'] = sq['camera']
            if r['need_px_per_mm'] is not None and sq['px_per_mm'] < r['need_px_per_mm']:
                short.append('surface %.3f px/mm, needed %g' % (sq['px_per_mm'], r['need_px_per_mm']))
        if short and f['unknown']:
            verdict = None          # a camera whose data is missing might close the shortfall
        elif short:
            verdict = 'accepted gap' if r['accept_gap'] else 'gap'
        else:
            verdict = None if k_missing else 'ok'
        out[name] = dict(res, verdict=verdict, shortfall=short, accept_gap=r['accept_gap'],
                         equations={e: EQUATIONS[e] for e in used}, k_px=k_px)
    vals = [v['verdict'] for v in out.values()]
    return dict(references=out, gaps=[n for n, v in out.items() if v['verdict'] == 'gap'],
                accepted=[n for n, v in out.items() if v['verdict'] == 'accepted gap'],
                unknown=[n for n, v in out.items() if v['verdict'] is None],
                ok=False if 'gap' in vals else (None if None in vals else True))


def occluders(bodies, skip=()):
    """The twin's known bodies as occluding spheres. bodies: {id: body}; a body is either a token-like record
    (position_m and r_m, one bounding sphere) or dict(spheres=[{center_mm, r_mm}, ...]) for a tighter sphere set
    (ao_regions.sphere_set). Each sphere keeps its owner. skip: body ids left out (a body does not hide a
    reference location on its own surface from this list; the line-of-sight rule already ignores a sphere that
    contains the point looked at)."""
    out = []
    for i, b in bodies.items():
        if i in skip:
            continue
        if 'spheres' in b:
            out += [dict(center_mm=list(s_['center_mm']), r_mm=s_['r_mm'], owner=i) for s_ in b['spheres']]
        else:
            out.append(dict(center_mm=(np.asarray(b['position_m'], float) * 1000).tolist(),
                            r_mm=b.get('r_m', 0.0) * 1000, owner=i))
    return out


def over_action(cameras, references, frames, k_px, space='real'):
    """The field while things move. frames: [{'name': ..., 'bodies': {id: body}, 'cameras': optional replacement
    list}] - the twin's bodies (and, for cameras on arms, their poses) at each waypoint of an action. Each
    reference is evaluated in every frame against the bodies of that frame as occluders, and judged by its worst
    frame (gap before unknown before accepted gap before ok; then the largest delta).
    -> dict(references={name: dict(worst_frame, verdict, delta_mm, per_frame)}, gaps, accepted, unknown, ok)."""
    rank = {'gap': 0, None: 1, 'accepted gap': 2, 'ok': 3}
    per = {n: [] for n in references}
    for fr in frames:
        ev = evaluate(fr.get('cameras', cameras), references, k_px, occluders(fr['bodies']), space)
        for n, r in ev['references'].items():
            per[n].append(dict(frame=fr['name'], verdict=r['verdict'], delta_mm=r['delta_mm'],
                               cameras=r['cameras'], shortfall=r['shortfall']))
    out = {}
    for n, rows in per.items():
        w = min(rows, key=lambda r: (rank[r['verdict']], -(r['delta_mm'] if r['delta_mm'] is not None else 0.0)))
        out[n] = dict(worst_frame=w['frame'], verdict=w['verdict'], delta_mm=w['delta_mm'], per_frame=rows)
    vals = [v['verdict'] for v in out.values()]
    return dict(references=out, gaps=[n for n, v in out.items() if v['verdict'] == 'gap'],
                accepted=[n for n, v in out.items() if v['verdict'] == 'accepted gap'],
                unknown=[n for n, v in out.items() if v['verdict'] is None],
                ok=False if 'gap' in vals else (None if None in vals else True))


def sample(cameras, lo_mm, hi_mm, step_mm, k_px, obstacles=(), space='real'):
    """The field's worst-direction detectability on a grid over a box of air (for a map of where observation is
    strong, weak or absent). -> dict(points, delta_mm, n_vectors) as lists."""
    ax = [np.arange(lo, hi + 1e-9, step_mm) for lo, hi in zip(lo_mm, hi_mm)]
    pts, dl, nv = [], [], []
    for x in ax[0]:
        for y in ax[1]:
            for z in ax[2]:
                vs = vectors_at(cameras, [x, y, z], obstacles, space)['vectors']
                pts.append([float(x), float(y), float(z)])
                nv.append(len(vs))
                dl.append(detectable_mm(vs, k_px)['delta_mm'] if vs else math.inf)
    return dict(points=pts, delta_mm=dl, n_vectors=nv)
