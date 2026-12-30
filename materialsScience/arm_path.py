"""A path of the tool point turned into joint poses of an arm, one after another without a jump.

Why: laying a wire round a jig, round an assembly or from board to board (Dustin 2026-12-29) is a path of the TOOL
POINT, while an arm scene is commanded in joint poses. arm_reach.Arm.ik answers one point from fresh starts, so two
neighbouring points can come back on different branches (elbow up, elbow down). Here every pose is solved FROM THE
ONE BEFORE, so the arm goes along the path as one motion, or the path is refused where it cannot.

Nothing has a default that stands for a choice: the spacing along the path, the tolerances and how far a joint may
turn between two neighbouring points are the caller's.
"""
import math

import numpy as np


def polyline(points, spacing_m):
    """Corner points [[x, y, z], ...] -> points along the straight pieces between them, spacing_m apart at most and
    equally spaced within a piece, corners kept. -> (points array, length of each point along the path, m)."""
    pts = [np.asarray(p, float) for p in points]
    if len(pts) < 2 or not spacing_m > 0:
        raise ValueError('polyline: at least two points and a spacing above 0')
    out, s = [pts[0]], [0.0]
    for a, b in zip(pts, pts[1:]):
        d = float(np.linalg.norm(b - a))
        if d < 1e-12:
            continue
        n = max(1, int(math.ceil(d / spacing_m - 1e-9)))
        for k in range(1, n + 1):
            out.append(a + (b - a) * k / n)
            s.append(s[-1] + d / n)
    return np.array(out), np.array(s)


def follow(arm, q_start, points, pos_tol_m, axis_tol_rad, max_joint_step_rad, iters):
    """Joint poses that take arm's tool point through `points` (as from polyline), starting at q_start, each solved
    from the one before by damped least squares. The tool axis is kept as it is at q_start (the tool does not tip
    along the path). The first point must be where q_start already has the tool point (within pos_tol_m).
    Refused, with where and why: a point not reached within the tolerances in `iters` steps, or a pose more than
    max_joint_step_rad from the one before on some joint (the arm would have to jump: a branch change or a place it
    cannot pass smoothly).
    -> dict(poses [[q]...], pos_err_m (largest), axis_err_rad (largest), turned_rad per joint (sum of |steps|),
            net_rad per joint (end - start), length_m)."""
    for k, v in (('pos_tol_m', pos_tol_m), ('axis_tol_rad', axis_tol_rad), ('max_joint_step_rad', max_joint_step_rad), ('iters', iters)):
        if v is None or not v > 0:
            raise ValueError('follow: state %s (above 0)' % k)
    q = np.asarray(q_start, float).copy()
    p0, R0 = arm.fk(q)
    a_t = R0 @ arm.axis_local
    pts = np.asarray(points, float)
    if np.linalg.norm(pts[0] - p0) > pos_tol_m:
        raise ValueError('follow: the path starts %.4g m from where the tool point is' % float(np.linalg.norm(pts[0] - p0)))
    jp, jr = np.zeros((3, arm.m.nv)), np.zeros((3, arm.m.nv))
    poses, worst_p, worst_a = [q.copy()], 0.0, 0.0
    for i, p_t in enumerate(pts[1:], start=1):
        prev = q.copy()
        for _ in range(int(iters)):
            p, R = arm.fk(q)
            a = R @ arm.axis_local
            ep = p_t - p
            er = np.cross(a, a_t)
            ang = math.atan2(float(np.linalg.norm(er)), float(a @ a_t))
            if np.linalg.norm(ep) < pos_tol_m and ang < axis_tol_rad:
                break
            if ang > 1e-12:
                er = er / np.linalg.norm(er) * ang
            arm.mj.mj_jacSite(arm.m, arm.d, jp, jr, arm.site)
            P = np.eye(3) - np.outer(a, a)
            J = np.vstack([jp[:, arm.dadr], (P @ jr)[:, arm.dadr]])
            e = np.concatenate([ep, P @ er])
            lam = max(1e-4, min(1e-2, float(np.linalg.norm(e))))
            q = np.clip(q + J.T @ np.linalg.solve(J @ J.T + lam * lam * np.eye(6), e), arm.lo, arm.hi)
        p, R = arm.fk(q)
        pe = float(np.linalg.norm(p_t - p))
        ae = math.acos(max(-1.0, min(1.0, float((R @ arm.axis_local) @ a_t))))
        if pe >= pos_tol_m or ae >= axis_tol_rad:
            at_limit = [arm.joint_names[k] for k in range(len(q)) if q[k] <= arm.lo[k] + 1e-9 or q[k] >= arm.hi[k] - 1e-9]
            raise ValueError('follow: point %d of %d is not reached (%.4g m, %.4g rad off)%s' % (
                i, len(pts) - 1, pe, ae, '; at their limit: ' + ', '.join(at_limit) if at_limit else ''))
        jump = np.abs(q - prev)
        if jump.max() > max_joint_step_rad:
            raise ValueError('follow: between points %d and %d joint %s would turn %.4g rad (more than %g): the arm cannot pass here '
                             'as one motion' % (i - 1, i, arm.joint_names[int(jump.argmax())], float(jump.max()), max_joint_step_rad))
        worst_p, worst_a = max(worst_p, pe), max(worst_a, ae)
        poses.append(q.copy())
    arr = np.array(poses)
    steps = np.abs(np.diff(arr, axis=0))
    return dict(poses=[[float(v) for v in row] for row in arr], pos_err_m=worst_p, axis_err_rad=worst_a,
                turned_rad=[float(v) for v in steps.sum(axis=0)], net_rad=[float(v) for v in arr[-1] - arr[0]],
                length_m=float(np.linalg.norm(np.diff(pts, axis=0), axis=1).sum()))
