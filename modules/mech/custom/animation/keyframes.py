"""
@module mech.custom.animation.keyframes

Pure-Python pose maths and keyframe interpolation, with NO package imports, so the same file runs in the framework,
inside Blender 3.6's bundled Python 3.10 (loaded by path) and is mirrored line for line by the viewer's JS.

A pose is (pos[3], quat[4] = w,x,y,z). A key is [t, x, y, z, qw, qx, qy, qz]. Between two keys: position is lerped and
orientation is slerped. The timeline emits keys so that this is exact for orientation (every rotation between two keys
is about one fixed axis and under 180 deg, where slerp is exact) and within POSITION_TOL_MM for position (an arc about
an offset pivot is cut into chords whose sagitta is under the tolerance).
"""
import math

POSITION_TOL_MM = 0.05     # max chord-vs-arc deviation of the emitted keys from the exact path
MAX_KEY_ANGLE_DEG = 90.0   # never more than this between two keys (slerp exact well below 180)


def mat_to_quat(m):
    tr = m[0][0] + m[1][1] + m[2][2]
    if tr > 0:
        s = math.sqrt(tr + 1.0) * 2
        q = (0.25 * s, (m[2][1] - m[1][2]) / s, (m[0][2] - m[2][0]) / s, (m[1][0] - m[0][1]) / s)
    elif m[0][0] > m[1][1] and m[0][0] > m[2][2]:
        s = math.sqrt(1.0 + m[0][0] - m[1][1] - m[2][2]) * 2
        q = ((m[2][1] - m[1][2]) / s, 0.25 * s, (m[0][1] + m[1][0]) / s, (m[0][2] + m[2][0]) / s)
    elif m[1][1] > m[2][2]:
        s = math.sqrt(1.0 + m[1][1] - m[0][0] - m[2][2]) * 2
        q = ((m[0][2] - m[2][0]) / s, (m[0][1] + m[1][0]) / s, 0.25 * s, (m[1][2] + m[2][1]) / s)
    else:
        s = math.sqrt(1.0 + m[2][2] - m[0][0] - m[1][1]) * 2
        q = ((m[1][0] - m[0][1]) / s, (m[0][2] + m[2][0]) / s, (m[1][2] + m[2][1]) / s, 0.25 * s)
    return qnorm(q)


def quat_to_mat(q):
    w, x, y, z = q
    return [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]


def qnorm(q):
    n = math.sqrt(sum(c * c for c in q)) or 1.0
    return tuple(c / n for c in q)


def qmul(a, b):
    aw, ax, ay, az = a
    bw, bx, by, bz = b
    return (aw * bw - ax * bx - ay * by - az * bz, aw * bx + ax * bw + ay * bz - az * by,
            aw * by - ax * bz + ay * bw + az * bx, aw * bz + ax * by - ay * bx + az * bw)


def axis_angle_quat(axis, angle_rad):
    n = math.sqrt(sum(c * c for c in axis))
    s = math.sin(angle_rad / 2) / n
    return (math.cos(angle_rad / 2), axis[0] * s, axis[1] * s, axis[2] * s)


def qrotate(q, v):
    m = quat_to_mat(q)
    return [sum(m[i][j] * v[j] for j in range(3)) for i in range(3)]


def qangle(a, b):
    """Angle (rad) of the rotation taking a to b."""
    d = abs(sum(x * y for x, y in zip(a, b)))
    return 2 * math.acos(min(1.0, d))


def slerp(a, b, u):
    d = sum(x * y for x, y in zip(a, b))
    if d < 0:
        b, d = tuple(-c for c in b), -d
    if d > 0.9999995:
        return qnorm(tuple(x + (y - x) * u for x, y in zip(a, b)))
    th = math.acos(d)
    s = math.sin(th)
    wa, wb = math.sin((1 - u) * th) / s, math.sin(u * th) / s
    return qnorm(tuple(wa * x + wb * y for x, y in zip(a, b)))


def sample(keys, t):
    """Pose (pos, quat) of a key track at time t; holds the first/last key outside the track."""
    if t <= keys[0][0]:
        k = keys[0]
        return list(k[1:4]), tuple(k[4:8])
    if t >= keys[-1][0]:
        k = keys[-1]
        return list(k[1:4]), tuple(k[4:8])
    lo, hi = 0, len(keys) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if keys[mid][0] <= t:
            lo = mid
        else:
            hi = mid
    a, b = keys[lo], keys[hi]
    u = 0.0 if b[0] == a[0] else (t - a[0]) / (b[0] - a[0])
    pos = [a[i] + (b[i] - a[i]) * u for i in (1, 2, 3)]
    return pos, slerp(tuple(a[4:8]), tuple(b[4:8]), u)


def style_at(styles, t):
    """styles: [[t, style], ...] sorted; the last entry at or before t (None before the first)."""
    cur = None
    for ts, st in styles:
        if ts <= t + 1e-9:
            cur = st
        else:
            break
    return cur
