"""
@module mech.custom.animation.director

Automatic camera for assembly videos, with a checked framing guarantee. No per-assembly tuning: every number below
is a rule constant, reported in the output.

Camera model: perspective, horizontal sensor fit, SENSOR_MM / LENS_MM, world up from the script ("up"), front = -Y
(the contract has no "front"; see report). A camera is (pos, target). project() is the same projection Blender uses
for sensor_fit HORIZONTAL, so a selftest point maps to a known pixel.

Shot A (focal), one per step:
  focal region = mesh bounding boxes of the moving bodies at every frame of the step's move + their end pose, plus
  the part of each placed neighbour that lies within NEIGHBOUR_REACH of the moving bodies' end bounds (the mating
  features they act on), clipped to that reach.
  view direction: candidates on a sphere (azimuth every 30 deg, elevation 15/35/55 deg) excluding those within
  MIN_AXIS_ANGLE_DEG of the motion axis; each scored by visibility = fraction of the moving bodies' sampled surface
  points (at 5 times along the path) whose ray to the camera is not blocked by a placed body (ray-triangle tests on
  the display meshes). Best = highest visibility, then closest to the previous shot and to the default
  three-quarter front view. If no candidate reaches VIS_MIN, the placed bodies that block rays from the best one are
  cut away (hidden for that shot, named in the caption) and the score recomputed.
  distance: the smallest that puts every focal corner inside the safe area (SAFE_NDC of the half-frame).
Shot B (roll-call): the node's parts laid out by variant in a staging grid (child sub-assemblies as one piece each),
  establishing view, then the camera moves to each group in turn while the caption lists them.
Guarantee (checked per rendered frame of the action + hold, by projecting bounding-box corners): all moving-body
  corners inside the safe area; focal region spans >= MIN_SPAN of the frame in width or height; moving part at least
  MIN_PART_PX across; visibility >= VIS_MIN (after any cut-away). A shot that fails is widened once (larger safe
  margin is not possible, so the fallback is a wider shot including the whole node) and, if still failing, flagged.
Camera moves: inside a step's appear phase, smooth (smoothstep) when the change is <= CUT_ANGLE_DEG and <= CUT_ZOOM;
  otherwise a cut. The camera holds still during each action and hold.
"""
import math

import numpy as np

from mech.custom.animation import keyframes as kf

LENS_MM, SENSOR_MM = 35.0, 36.0
SAFE_NDC = 0.84            # focal corners within 84% of the half-frame (8% margin each side)
MIN_SPAN = 0.30            # focal region spans at least 30% of the frame width or height
MIN_PART_PX = 12.0         # moving part at least 12 px across
VIS_MIN = 0.70             # at least 70% of sampled moving-surface points visible
MIN_AXIS_ANGLE_DEG = 25.0  # line of sight at least 25 deg off the motion axis
NEIGHBOUR_REACH = 0.35     # neighbour region: moving end bounds grown by 35% of their size (min 3 mm)
CUT_ANGLE_DEG, CUT_ZOOM = 60.0, 3.0
CONTEXT_PART, CONTEXT_SCENE = 3.0, 0.25   # focal box diagonal >= 3 x the moving part and >= 25% of the placed scene,
CONTEXT_MAX = 8.0                         # but never more than 8 x the moving part
ENTRY_AXIS_DEG = 10.0                     # entry close-ups may look nearly along the slot
APPROACH_W = 0.6                          # preference for the approach side of an insertion (linear / screw)
DEFAULT_AZ, DEFAULT_EL = 35.0, 30.0
RULES = dict(lens_mm=LENS_MM, sensor_mm=SENSOR_MM, safe_ndc=SAFE_NDC, min_span=MIN_SPAN, min_part_px=MIN_PART_PX,
             vis_min=VIS_MIN, context_part=CONTEXT_PART, context_scene=CONTEXT_SCENE, context_max=CONTEXT_MAX, approach_weight=APPROACH_W, min_axis_angle_deg=MIN_AXIS_ANGLE_DEG, neighbour_reach=NEIGHBOUR_REACH,
             cut_angle_deg=CUT_ANGLE_DEG, cut_zoom=CUT_ZOOM, default_view_deg=[DEFAULT_AZ, DEFAULT_EL],
             candidates='azimuth 0..330 step 30 x elevation 15/35/55/-35 deg')


def direction(az_deg, el_deg):
    a, e = math.radians(az_deg), math.radians(el_deg)
    return np.array([math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)])


def basis(cam, up=(0, 0, 1)):
    pos, tgt = np.asarray(cam[0], float), np.asarray(cam[1], float)
    f = tgt - pos
    f /= np.linalg.norm(f)
    r = np.cross(f, up)
    if np.linalg.norm(r) < 1e-9:
        r = np.cross(f, [0, 1, 0])
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    return pos, f, r, u


def project(cam, pts, size, up=(0, 0, 1)):
    """World points -> (ndc [n,2], depth [n]). ndc in [-1, 1] is on screen; pixel = ((x+1)/2 W, (1-y)/2 H)."""
    pos, f, r, u = basis(cam, up)
    d = np.asarray(pts, float).reshape(-1, 3) - pos
    z = d @ f
    th = SENSOR_MM / 2 / LENS_MM
    w, h = size
    zz = np.where(z > 1e-9, z, 1e-9)
    return np.stack([(d @ r) / (zz * th), (d @ u) / (zz * th * h / w)], 1), z


def to_pixel(ndc, size):
    w, h = size
    return np.stack([(ndc[:, 0] + 1) / 2 * w, (1 - ndc[:, 1]) / 2 * h], 1)


def box_corners(pts):
    pts = np.asarray(pts, float).reshape(-1, 3)
    lo, hi = pts.min(0), pts.max(0)
    return np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])


def fit(pts, view_dir, size, up=(0, 0, 1), safe=SAFE_NDC):
    """Camera (pos, target) looking along -view_dir, at the smallest distance keeping pts in the safe area,
    re-centred on the projected bounds. Fitted on the 8 corners of the points' box: every point lies inside that box,
    and a box in front of the camera projects inside the hull of its projected corners, so the points are inside too."""
    pts = box_corners(pts)
    lo, hi = pts.min(0), pts.max(0)
    tgt = (lo + hi) / 2
    rad = max(np.linalg.norm(hi - lo) / 2, 1.0)
    vd = np.asarray(view_dir, float) / np.linalg.norm(view_dir)
    th = SENSOR_MM / 2 / LENS_MM
    thy = th * size[1] / size[0]
    _, f, r, u = basis((tgt + vd, tgt), up)
    for _ in range(4):
        # closed form: with the camera at tgt + vd * D, a point's depth is b + D and its offsets a_x, a_y do not
        # depend on D, so |a| <= safe * th * (b + D) gives the smallest D directly
        rel = pts - tgt
        ax, ay, b = rel @ r, rel @ u, rel @ f
        D = float(max((np.abs(ax) / (safe * th) - b).max(), (np.abs(ay) / (safe * thy) - b).max(), (rad * 0.01 - b).max()))
        z = b + D
        cx = ((ax / (z * th)).min() + (ax / (z * th)).max()) / 2
        cy = ((ay / (z * thy)).min() + (ay / (z * thy)).max()) / 2
        if abs(cx) < 0.005 and abs(cy) < 0.005:
            break
        tgt = tgt + r * cx * D * th + u * cy * D * thy
    rel = pts - tgt
    ax, ay, b = rel @ r, rel @ u, rel @ f
    D = float(max((np.abs(ax) / (safe * th) - b).max(), (np.abs(ay) / (safe * thy) - b).max(), (rad * 0.01 - b).max()))
    D *= 1.0000001
    return [list(map(float, tgt + vd * D)), list(map(float, tgt))]


def world_corners(cache, mesh, pos, q):
    c = cache.corners(mesh)
    R = np.array(kf.quat_to_mat(q))
    return c @ R.T + np.asarray(pos)


def _seg_tri_hits(o, d, tris):
    """Möller-Trumbore for segments o + s d, s in (1e-4, 1-1e-4), against triangles; returns bool [n_seg]."""
    if not len(tris) or not len(o):
        return np.zeros(len(o), bool)
    v0, e1, e2 = tris[:, 0], tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]
    hit = np.zeros(len(o), bool)
    for i0 in range(0, len(tris), 2048):
        a0, a1, a2 = v0[i0:i0 + 2048], e1[i0:i0 + 2048], e2[i0:i0 + 2048]
        p = np.cross(d[:, None, :], a2[None])
        det = np.einsum('ntk,tk->nt', p, a1)
        ok = np.abs(det) > 1e-12
        inv = np.where(ok, 1.0 / np.where(ok, det, 1), 0)
        tv = o[:, None, :] - a0[None]
        uu = np.einsum('ntk,ntk->nt', tv, p) * inv
        qv = np.cross(tv, a1[None])
        vv = np.einsum('nk,ntk->nt', d, qv) * inv
        ss = np.einsum('tk,ntk->nt', a2, qv) * inv
        h = ok & (uu >= 0) & (vv >= 0) & (uu + vv <= 1) & (ss > 1e-4) & (ss < 1 - 1e-4)
        hit |= h.any(1)
    return hit


def occluder_boxes(occluders, cache):
    """World AABBs of occluders: (lo [n,3], hi [n,3])."""
    if not occluders:
        return np.zeros((0, 3)), np.zeros((0, 3))
    wc = [world_corners(cache, mesh, pos, q) for _, mesh, pos, q in occluders]
    return np.array([w.min(0) for w in wc]) - 1e-6, np.array([w.max(0) for w in wc]) + 1e-6


def embedded(points, boxes):
    """Points lying inside an occluder's box: inside the mating part (a screw in its hole), not occluded by it."""
    lo, hi = boxes
    pts = np.asarray(points, float).reshape(-1, 3)
    if not len(lo):
        return np.zeros(len(pts), bool)
    return ((pts[:, None, :] >= lo[None]) & (pts[:, None, :] <= hi[None])).all(2).any(1)


def visibility(cam_pos, points, occluders, cache, boxes=None, pre_embedded=False):
    """Fraction of the moving parts' sampled surface points visible from cam_pos, ignoring points embedded in a
    placed part (inside its box). occluders: [(body id, mesh, pos, quat)]. Returns (score, blockers {id: points})."""
    pts = np.asarray(points, float).reshape(-1, 3)
    boxes = boxes if boxes is not None else occluder_boxes(occluders, cache)
    if len(pts) and not pre_embedded:
        pts = pts[~embedded(pts, boxes)]
    if not len(pts):
        return 1.0, {}
    o = np.repeat(np.asarray(cam_pos, float)[None], len(pts), 0)
    d = pts - o
    blocked = np.zeros(len(pts), bool)
    blockers = {}
    lo, hi = boxes
    # only occluders whose box meets the box spanned by the camera and the points can block a ray
    slo, shi = np.minimum(pts.min(0), o[0]), np.maximum(pts.max(0), o[0])
    near_ = np.where(((lo <= shi) & (hi >= slo)).all(1))[0] if len(lo) else np.zeros(0, int)
    if len(near_):
        lo, hi = lo[near_], hi[near_]
        with np.errstate(divide='ignore', invalid='ignore'):
            inv = 1.0 / d
            t1 = (lo[None] - o[:, None]) * inv[:, None]
            t2 = (hi[None] - o[:, None]) * inv[:, None]
            tmin = np.fmax.reduce(np.minimum(t1, t2), axis=2)
            tmax = np.fmin.reduce(np.maximum(t1, t2), axis=2)
        cand = (tmax >= np.maximum(tmin, 0)) & (tmin <= 1)     # [n_pts, n_near]
        for kk in np.where(cand.any(0))[0]:
            k = near_[kk]
            bid, mesh, pos, q = occluders[k]
            c = cand[:, kk] & ~blocked
            if not c.any():
                continue
            R = np.array(kf.quat_to_mat(q))
            h = _seg_tri_hits((o[c] - np.asarray(pos)) @ R, d[c] @ R, cache.get(mesh)['tris'].astype(float))
            if h.any():
                idx = np.where(c)[0][h]
                blockers[bid] = blockers.get(bid, 0) + len(idx)
                blocked[idx] = True
    return float(1 - blocked.mean()), blockers


GROUND_Z = None      # bench / floor plane height when the script has one: no camera is placed below it


def candidates():
    # from below (-35 deg) too, for parts driven upward; ranked after the others unless they see more
    return [(az, el) for el in (15.0, 35.0, 55.0, -15.0, -35.0) for az in range(0, 360, 30)]


def choose_view(focal_pts, sample_pts, axis, occluders, cache, size, prev_dir=None, up=(0, 0, 1), approach=None, entry=False, no_excuse=(), max_axis=None, never_cut=()):
    """Shot A view choice. Returns dict(cam, dir, visibility, cutaway, scores).
    entry=True (a small part entering a slot or hole): points inside the receiving part are NOT excused as
    'embedded': the view must see the part in its slot through the real display mesh (e.g. through the slot opening
    or the open end), and views down to ENTRY_AXIS_DEG from the motion axis are allowed (looking into the slot)."""
    d0 = direction(DEFAULT_AZ, DEFAULT_EL)
    boxes = occluder_boxes(occluders, cache)
    fbox = box_corners(focal_pts)
    sp = np.asarray(sample_pts, float).reshape(-1, 3)
    if not entry:
        # points inside a placed part's box are excused (a screw in its hole), except inside the bodies named in
        # no_excuse (a jig saddle over the pegs: if it hides them, it is cut away rather than excused)
        keep = [k for k, o in enumerate(occluders) if o[0] not in set(no_excuse)]
        bx = (boxes[0][keep], boxes[1][keep]) if len(keep) else (np.zeros((0, 3)), np.zeros((0, 3)))
        sample_pts = sp[~embedded(sp, bx)] if len(sp) else sp
    else:
        sample_pts = sp
    min_axis = ENTRY_AXIS_DEG if entry else MIN_AXIS_ANGLE_DEG
    rows, below = [], []
    for az, el in candidates():
        dv = direction(az, el)
        if axis is not None and np.linalg.norm(axis) > 0:
            ax = np.asarray(axis, float) / np.linalg.norm(axis)
            ang = math.degrees(math.acos(min(1, abs(float(dv @ ax)))))
            if ang < min_axis:
                continue
            if max_axis is not None and ang > max_axis:
                continue          # e.g. a screw through a jig hole: look at the jig face at a moderate angle
        cam = fit(fbox, dv, size, up)
        under = GROUND_Z is not None and cam[0][2] < GROUND_Z + 1.0
        if under and el >= 0:
            continue
        vis, blk = visibility(cam[0], sample_pts, occluders, cache, boxes, True)
        if under:
            # a view from under the bench is only a fallback (the bench plane is hidden for that shot, and the card
            # says so): kept aside, used when no view from above sees the work well enough
            below.append((vis, 0.0, az, el, cam, blk))
            continue
        pref = 0.25 * float(dv @ d0) - (0.3 if el < 0 else 0.0) + (0.25 * float(dv @ prev_dir) if prev_dir is not None else 0)
        if approach is not None:
            # look from the side the part comes from, into where it goes (a screw into its hole)
            pref += APPROACH_W * max(0.0, -float(dv @ approach))
        rows.append((vis, pref, az, el, cam, blk))
    if not rows:  # every candidate is along the axis (cannot happen with 36 directions unless axis is odd)
        dv = d0
        cam = fit(focal_pts, dv, size, up)
        vis, blk = visibility(cam[0], sample_pts, occluders, cache)
        rows.append((vis, 0, DEFAULT_AZ, DEFAULT_EL, cam, blk))
    # visibility first (in 5% bands), then preference
    rows.sort(key=lambda r: (round(r[0] * 20), r[1]), reverse=True)
    under_bench = False
    if below and rows[0][0] < VIS_MIN:
        below.sort(key=lambda r: r[0], reverse=True)
        if below[0][0] >= VIS_MIN or below[0][0] > rows[0][0] + 0.1:
            rows.insert(0, below[0])
            under_bench = True
    vis, pref, az, el, cam, blk = rows[0]
    cut = []
    for _ in range(4):          # cut away every body that blocks rays, until the score clears VIS_MIN or none is left
        if vis >= VIS_MIN or not blk or entry:      # never cut away the part a nut is entering
            break
        # never cut away what the step is about: the nuts / screws and the parts it joins
        cand = [b for b in sorted(blk, key=lambda b: -blk[b]) if b not in set(never_cut)]
        if not cand:
            break
        cut += cand
        keep = [oc for oc in occluders if oc[0] not in set(cut)]
        vis, blk = visibility(cam[0], sample_pts, keep, cache)
    return dict(cam=cam, dir=[float(x) for x in direction(az, el)], az=az, el=el, visibility=round(vis, 4),
                visibility_before_cutaway=round(rows[0][0], 4), cutaway=cut + (['__bench__'] if under_bench else []), n_candidates=len(rows))


def check_frame(cam, moving_corners, focal_pts, size, up=(0, 0, 1)):
    """Guarantee test of one frame. Returns dict(ok, inside, span, part_px)."""
    out = dict(ok=True, inside=True, span=0.0, part_px=None)
    if len(moving_corners):
        ndc, z = project(cam, moving_corners, size, up)
        out['inside'] = bool((z > 0).all() and (np.abs(ndc) <= SAFE_NDC + 1e-6).all())
    ndc, _ = project(cam, focal_pts, size, up)
    out['span'] = float(max((ndc[:, 0].max() - ndc[:, 0].min()) / 2, (ndc[:, 1].max() - ndc[:, 1].min()) / 2))
    out['ok'] = out['inside'] and out['span'] >= MIN_SPAN
    return out


def part_px(cam, corners, size, up=(0, 0, 1)):
    px = to_pixel(project(cam, corners, size, up)[0], size)
    return float(max(px[:, 0].max() - px[:, 0].min(), px[:, 1].max() - px[:, 1].min()))


def blend_cam(a, b, u):
    """Smooth move between cameras: direction slerped about the target path, distance geometric, target lerped."""
    s = u * u * (3 - 2 * u)
    pa, ta, pb, tb = (np.asarray(x, float) for x in (a[0], a[1], b[0], b[1]))
    da, db = pa - ta, pb - tb
    la, lb = np.linalg.norm(da), np.linalg.norm(db)
    ua, ub = da / la, db / lb
    ang = math.acos(max(-1, min(1, float(ua @ ub))))
    if ang < 1e-6:
        dirv = ua
    else:
        dirv = (math.sin((1 - s) * ang) * ua + math.sin(s * ang) * ub) / math.sin(ang)
    t = ta + (tb - ta) * s
    dist = la * (lb / la) ** s
    return [list(map(float, t + dirv * dist)), list(map(float, t))]


def is_cut(a, b):
    pa, ta, pb, tb = (np.asarray(x, float) for x in (a[0], a[1], b[0], b[1]))
    da, db = pa - ta, pb - tb
    ang = math.degrees(math.acos(max(-1, min(1, float(da @ db / np.linalg.norm(da) / np.linalg.norm(db))))))
    zoom = max(np.linalg.norm(da), np.linalg.norm(db)) / max(1e-9, min(np.linalg.norm(da), np.linalg.norm(db)))
    shift = np.linalg.norm(tb - ta) / max(1e-9, min(np.linalg.norm(da), np.linalg.norm(db)))
    return ang > CUT_ANGLE_DEG or zoom > CUT_ZOOM or shift > 1.5
