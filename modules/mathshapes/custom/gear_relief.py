"""
@module mathshapes.custom.gear_relief

A RELIEF on the outside of a ring gear (2026-12-07, the user: a
texture "we could take and render onto the surface of the gear and
then turn into a part of the print"). The outside of an internal
gear is a plain cylinder at rim_radius; a relief cuts a pattern INTO
it, so the rim stays the outermost surface and the pattern becomes
part of the solid (and so of the print).

Knobs, on the ring's row:

    rim_relief          the pattern:
                        'knurl'    crossed grooves leaving pyramids
                                   (the grip of a tool handle)
                        'flutes'   rounded grooves along the axis
                        'heights'  a grid of heights — the door for
                                   a height map made from a picture
    rim_relief_depth    how deep the pattern is cut, in the shape's
                        units (must leave wall beyond the tooth
                        roots)
    rim_relief_count    how many times the pattern repeats around
                        (a whole number, so it closes without a seam)
    rim_relief_lean_deg knurl only: lean of the grooves from the
                        axis (default 30)
    rim_relief_heights  'heights' only: rows from the bottom of the
                        face to the top, each a list of heights
                        0..1 around one repeat (1 = untouched rim,
                        0 = full depth). Blended between entries;
                        the row wraps around, so a tile that repeats
                        without a seam stays seamless
    rim_relief_step     spacing of the mesh on the rim (default
                        0.25). A print cannot show detail finer
                        than its nozzle, so finer is wasted

The surface: radius(u, v) = rim_radius - depth * (1 - h(u, v)), u
the turn about the axis (fixed to the gear), v from 0 at the bottom
of the face to 1 at the top.

@consumers mathshapes.custom.gear_geometry (gear_coherence,
gear_mesh, gear_volume)
"""

import math

PATTERNS = ('knurl', 'flutes', 'heights')
KNOBS = ('rim_relief', 'rim_relief_depth', 'rim_relief_count',
         'rim_relief_lean_deg', 'rim_relief_heights',
         'rim_relief_step')


def relief_spec(params, internal):
    """(the relief of the math object or None, [refusals])."""
    if not any(params.get(k) for k in KNOBS):
        return None, []
    if not internal:
        return None, ['rim_relief is for internal (ring) gears — '
                      'the outside of an external gear is its teeth']
    refusals = []
    pattern = params.get('rim_relief')
    if pattern not in PATTERNS:
        refusals.append(f'rim_relief must be one of {list(PATTERNS)} '
                        f'(got {pattern!r})')
    depth = float(params.get('rim_relief_depth', 0) or 0)
    if depth <= 0:
        refusals.append(f'rim_relief_depth must be > 0 (got {depth:g})')
    count = params.get('rim_relief_count', 0) or 0
    if not (isinstance(count, (int, float))
            and float(count).is_integer() and count >= 1):
        refusals.append(f'rim_relief_count must be a whole number '
                        f'>= 1 (got {count!r})')
    lean = float(params.get('rim_relief_lean_deg', 30.0))
    if not (0 < lean < 80):
        refusals.append(f'rim_relief_lean_deg must be in (0, 80) '
                        f'(got {lean:g})')
    step = float(params.get('rim_relief_step', 0.25) or 0)
    if step <= 0:
        refusals.append(f'rim_relief_step must be > 0 (got {step:g})')
    heights = params.get('rim_relief_heights')
    if pattern == 'heights':
        rows = heights if isinstance(heights, list) else []
        flat = [h for row in rows if isinstance(row, list)
                for h in row]
        if (not rows or not all(isinstance(r, list) and r
                                and len(r) == len(rows[0])
                                for r in rows)
                or not all(isinstance(h, (int, float))
                           and 0 <= h <= 1 for h in flat)):
            refusals.append('rim_relief_heights must be rows of '
                            'equal length holding heights 0..1 '
                            '(bottom row first)')
    elif heights:
        refusals.append('rim_relief_heights goes with rim_relief '
                        '"heights"')
    if refusals:
        return None, refusals
    return {'pattern': pattern, 'depth': depth, 'count': int(count),
            'lean': math.radians(lean), 'step': step,
            'heights': heights if pattern == 'heights' else None}, []


def relief_wall_refusal(rel, rim, r_root):
    """Why the relief cannot be cut into this rim (or None)."""
    if rel['depth'] >= rim - r_root:
        return (f'rim_relief_depth {rel["depth"]:g} cuts through to '
                f'the tooth roots (only {rim - r_root:.4g} of wall) '
                f'— lower it or raise rim_thickness')
    return None


def _tri(s):
    return 2.0 * abs(s - round(s))


def relief_height(rel, rim, face, u, v):
    """Height 0..1 of the pattern at turn u (0..1 around) and v
    (0 bottom .. 1 top)."""
    s = rel['count'] * u
    if rel['pattern'] == 'flutes':
        return 0.5 * (1.0 + math.cos(2.0 * math.pi * s))
    if rel['pattern'] == 'knurl':
        # the same pitch along the axis as around, leaned.
        k = (v * face * math.tan(rel['lean'])
             * rel['count'] / (2.0 * math.pi * rim))
        return 1.0 - max(_tri(s + k), _tri(s - k))
    rows = rel['heights']
    cols = len(rows[0])
    x = (s % 1.0) * cols
    y = min(max(v, 0.0), 1.0) * (len(rows) - 1)
    i0, j0 = int(x) % cols, min(int(y), len(rows) - 1)
    i1, j1 = (i0 + 1) % cols, min(j0 + 1, len(rows) - 1)
    fx, fy = x - int(x), y - j0
    low = rows[j0][i0] * (1 - fx) + rows[j0][i1] * fx
    high = rows[j1][i0] * (1 - fx) + rows[j1][i1] * fx
    return low * (1 - fy) + high * fy


def relief_radius(obj, angle, v):
    """Radius of the rim along the ray at `angle` (from the gear's
    own zero) at height v."""
    rel = obj['relief']
    h = relief_height(rel, obj['rim'], obj['face'],
                      (angle / (2.0 * math.pi)) % 1.0, v)
    return obj['rim'] - rel['depth'] * (1.0 - h)


def relief_levels(obj):
    """How many steps the rim wall takes along the face."""
    return max(2, math.ceil(obj['face'] / obj['relief']['step']))


def densify_counts(ring, max_angle):
    """Extra points per segment of an outline so no segment spans
    more than max_angle about the centre (the rim wall is meshed on
    the same rays as the outline)."""
    out = []
    for i, p in enumerate(ring):
        q = ring[(i + 1) % len(ring)]
        span = abs(math.atan2(p[0] * q[1] - p[1] * q[0],
                              p[0] * q[0] + p[1] * q[1]))
        out.append(max(0, math.ceil(span / max_angle) - 1))
    return out


def densify(ring, counts):
    """The same outline with the extra points put on its straight
    segments (its shape is unchanged)."""
    out = []
    for i, p in enumerate(ring):
        q = ring[(i + 1) % len(ring)]
        out.append(p)
        for k in range(1, counts[i] + 1):
            f = k / (counts[i] + 1.0)
            out.append([p[0] + (q[0] - p[0]) * f,
                        p[1] + (q[1] - p[1]) * f])
    return out


def relief_derived(rel, rim, r_root):
    """What the relief adds to the derived values of the ring."""
    return {'reliefPattern': rel['pattern'],
            'reliefDepth': round(rel['depth'], 6),
            'reliefCount': rel['count'],
            'reliefPitch': round(2.0 * math.pi * rim / rel['count'],
                                 6),
            'reliefWallLeft': round(rim - rel['depth'] - r_root, 6)}


def relief_mean_r2(obj):
    """Mean of radius^2 over the rim wall (pi x this x face is the
    volume inside the wall). One repeat is enough: the pattern
    closes after a whole number of them."""
    rel = obj['relief']
    rows = rel['heights'] or []
    nu = max(96, 4 * len(rows[0])) if rows else 96
    nv = max(96, 4 * len(rows)) if rows else 96
    total = 0.0
    for i in range(nu):
        u = (i + 0.5) / nu / rel['count']
        for j in range(nv):
            h = relief_height(rel, obj['rim'], obj['face'], u,
                              (j + 0.5) / nv)
            total += (obj['rim'] - rel['depth'] * (1.0 - h)) ** 2
    return total / (nu * nv)


def rim_wall(obj, bottom, turn):
    """(the rings of the rim wall from the bottom of the face to
    the top, the height 0..1 of each). Every ring keeps the rays of
    the bottom outline, turned with the teeth by `turn` over the
    face, so the end faces close on the outline point for point;
    the PATTERN stays put on the gear."""
    levels = relief_levels(obj)
    rot = obj.get('rot', 0.0)
    angles = [math.atan2(p[1], p[0]) for p in bottom]
    rings, heights = [], []
    for k in range(levels + 1):
        v = k / levels
        ring = []
        for a in angles:
            a2 = a + turn * v
            r = relief_radius(obj, a2 - rot, v)
            ring.append([r * math.cos(a2), r * math.sin(a2)])
        rings.append(ring)
        heights.append(v)
    return rings, heights
