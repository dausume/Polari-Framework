"""Flush fittings for lattice extrusions, generated from the same system table (extrusion_lattice.SYSTEMS):

  plate       flat joining plate on a PAD LATTICE of the system pitch. One pad = one pitch square; a hole sits at a
              pad centre (on the slot centreline, half a pitch from the edges). Shapes: straight, L, T, X, rectangle,
              or any pad mask; `hull` fills the region between arm ends (the gusset / corner-plate form). Holes go only
              on the pads that sit over a beam (the arms), never in the hull fill. Holes are plain (low-profile or
              button heads) or countersunk (DIN 7991, flush heads).
  end-cap     flush end plate with the profile's outline: one key into each open slot, and a countersunk screw
              (or a pin) at each core that takes an end fastener.
  slot-cover  flush infill strip for an open slot: the top fills the opening level with the face, and barbs
              under the lips retain it. Its length is a slot run of a beam.

Licence: only dimensional facts and rules are taken from the sources, and each value names its source. No source
geometry or code is copied. The rules were read from:
  * the 8020 40-series plates (sid5432/8020parts, GPL-3.0; values from 8020 catalogue drawings);
  * OpenBuilds join90deg (matthew-yates/openbuildsParts, CC-BY-SA-4.0);
  * Misumi plate catalogue PDFs;
  * the Printables 1327067 end cap (CC-BY-SA) and the 1303083/1303076 covers (CC-BY).
See FLUSH_PLATE_SOURCES.md. The fittings selftest reproduces the 8020 and OpenBuilds plates from these rules.
"""
import copy
import hashlib
import json
import math

import numpy as np

from . import extrusion_lattice as el

VERSION = 'extrusion-fittings-1'
FAMILY = 'tslot-extrusion-fittings'

# Slot screw (the T-nut thread) per system, and plate thickness per material.
SLOT_SCREW = {'p20-s6': 'M5', 'p30-s6': 'M5', 'p30-s8': 'M6', 'p40-s8': 'M8', 'p40-s10': 'M8', 'p45-s10': 'M8', 'p50-s10': 'M8'}
THICKNESS = {
    # material -> slot opening -> mm. steel: Misumi (2.3 straight / 3.2 L and T for slot 6; 3.2 for slot 8 and 10).
    # aluminium: OpenBuilds 20 (4), 8020 30 (4), 8020 40 (6). printed: 1.5 x aluminium (Polari rule, not from a source).
    'steel': {6.0: 3.2, 8.0: 3.2, 10.0: 3.2, 3.4: 2.0},
    'aluminium': {6.0: 4.0, 8.0: 4.0, 10.0: 6.0, 3.4: 3.0},
    'printed': {6.0: 6.0, 8.0: 6.0, 10.0: 9.0, 3.4: 4.5},
}
ISO273 = {  # fine / medium clearance (ISO 273); 8020 40 uses 8.3, OpenBuilds 5.3 (fine), Misumi 5.5 / 9 (medium)
    'M3': (3.2, 3.4), 'M4': (4.3, 4.5), 'M5': (5.3, 5.5), 'M6': (6.4, 6.6), 'M8': (8.4, 9.0), 'M10': (10.5, 11.0), 'M12': (13.0, 13.5)}
DIN7991_DK = {'M3': 6.0, 'M4': 8.0, 'M5': 10.0, 'M6': 12.0, 'M8': 16.0, 'M10': 20.0, 'M12': 24.0}   # countersunk head dia (max)
SHAPES = ('straight', 'l', 't', 'x', 'rect', 'mask')


def _j(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


# ---------------------------------------------------------------------------------------------------------------
# plates

def plate_pads(cfg):
    """(pads over a beam, all pads) as sets of (i, j) on the pad lattice."""
    s = cfg['shape']
    if s == 'straight':
        pads = {(i, 0) for i in range(cfg['a'])}
    elif s == 'rect':
        pads = {(i, j) for i in range(cfg['a']) for j in range(cfg['b'])}
    elif s == 'l':
        w = cfg.get('w', 1)
        pads = {(i, j) for i in range(cfg['a']) for j in range(w)} | {(i, j) for i in range(w) for j in range(cfg['b'])}
    elif s == 't':                                       # bar of a pads along x, stem of b pads down from the middle
        w, a, b = cfg.get('w', 1), cfg['a'], cfg['b']
        mid = (a - w) // 2
        pads = {(i, j) for i in range(a) for j in range(b - 1, b - 1 + w)} | {(i, j) for i in range(mid, mid + w) for j in range(b)}
    elif s == 'x':
        w, a = cfg.get('w', 1), cfg['a']                 # arms a pads long each side of a w x w centre
        n = 2 * a + w
        pads = {(i, j) for i in range(n) for j in range(a, a + w)} | {(i, j) for i in range(a, a + w) for j in range(n)}
    else:
        pads = {tuple(p) for p in cfg['pads']}
    return pads


def check_plate(cfg):
    problems = []

    def bad(rule, message):
        problems.append(dict(rule=rule, element='plate', message=message))
    if cfg.get('system') not in el.SYSTEMS:
        bad('system', 'Unknown system.')
        return problems
    if cfg.get('shape') not in SHAPES:
        bad('shape', 'Shape must be one of ' + ', '.join(SHAPES))
        return problems
    for k in ('a', 'b', 'w'):
        v = cfg.get(k, 1)
        if not isinstance(v, int) or isinstance(v, bool) or not 1 <= v <= 12:
            bad('size', '%s must be a whole number 1..12.' % k)
    if cfg.get('material') not in THICKNESS:
        bad('material', 'Material must be steel, aluminium or printed.')
    if cfg.get('fit') not in ('fine', 'medium'):
        bad('fit', 'Hole fit must be fine or medium (ISO 273).')
    if cfg.get('head') not in ('plain', 'countersunk'):
        bad('head', 'Head must be plain or countersunk.')
    if problems:
        return problems
    if cfg['shape'] == 'mask' and not cfg.get('pads'):
        bad('pads', 'A mask plate needs pads.')
        return problems
    t, d = plate_thickness(cfg), plate_hole(cfg)
    if cfg['head'] == 'countersunk':
        dk = DIN7991_DK[SLOT_SCREW[cfg['system']]]
        need = (dk - d) / 2 + 0.2                        # 90 degree countersink depth + 0.2 mm land
        if t < need:
            bad('countersink', 'A %s countersunk head needs %.1f mm of plate; this plate is %.1f mm.' % (SLOT_SCREW[cfg['system']], need, t))
    r = cfg.get('corner_radius_mm', 0.0)
    if not 0 <= r <= el.SYSTEMS[cfg['system']]['pitch_mm'] / 2 - d / 2 - 1:
        bad('corner-radius', 'Corner radius must leave at least 1 mm round the outer holes.')
    if len(plate_pads(cfg)) < 2:
        bad('pads', 'A joining plate needs at least two pads.')
    return problems


def plate_thickness(cfg):
    return float(cfg.get('thickness_mm') or THICKNESS[cfg['material']][el.SYSTEMS[cfg['system']]['slot_opening_mm']])


def plate_hole(cfg):
    return float(cfg.get('hole_mm') or ISO273[SLOT_SCREW[cfg['system']]][0 if cfg['fit'] == 'fine' else 1])


def _hull_planes(pts):
    """Half-planes of the convex hull of 2D points (counter-clockwise), as ('hp', ...) nodes."""
    pts = sorted(set(pts))

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    hull = lower[:-1] + upper[:-1]
    planes = []
    for k in range(len(hull)):
        (x0, y0), (x1, y1) = hull[k], hull[(k + 1) % len(hull)]
        nx, ny = (y1 - y0), -(x1 - x0)                  # outward normal for a CCW polygon
        planes.append(el._hp(nx, ny, -(nx * x0 + ny * y0)))
    return planes, hull


def _round_convex(tree, poly, r):
    """Round every convex corner of the polygon outline by r (material removed = corner minus circle)."""
    if r <= 0:
        return tree
    cuts = []
    n = len(poly)
    for k in range(n):
        p0, p, p1 = np.array(poly[k - 1], float), np.array(poly[k], float), np.array(poly[(k + 1) % n], float)
        a, b = (p0 - p) / np.linalg.norm(p0 - p), (p1 - p) / np.linalg.norm(p1 - p)
        if a[0] * b[1] - a[1] * b[0] >= 0:               # reflex for a CCW outline: leave sharp
            continue
        half = math.acos(max(-1.0, min(1.0, float(a @ b)))) / 2
        dist = r / math.tan(half)                          # tangent points along each edge
        bis = (a + b) / np.linalg.norm(a + b)
        c = p + bis * (r / math.sin(half))
        ta, tb = p + a * dist, p + b * dist
        # the corner wedge p-ta-c-tb as an intersection of half-planes, minus the circle
        wedge = []
        for (u, v) in ((p, ta), (ta, c), (c, tb), (tb, p)):
            nx, ny = (v[1] - u[1]), -(v[0] - u[0])
            wedge.append(el._hp(-nx, -ny, nx * u[0] + ny * u[1]))
        cuts.append(el._minus(el._and(*wedge), ('circle', float(c[0]), float(c[1]), r)))
    return el._minus(tree, *cuts) if cuts else tree


def _outline_polygon(pads, p):
    """Boundary polygon of a union of pad squares (CCW), for corner rounding. Works for simply-connected pad sets."""
    edges = {}
    for (i, j) in pads:
        for (a, b) in (((i, j), (i + 1, j)), ((i + 1, j), (i + 1, j + 1)), ((i + 1, j + 1), (i, j + 1)), ((i, j + 1), (i, j))):
            if (b, a) in edges:
                del edges[(b, a)]
            else:
                edges[(a, b)] = True
    nxt = {a: b for a, b in edges}
    start = min(nxt)
    poly, cur = [start], nxt[start]
    while cur != start:
        poly.append(cur)
        cur = nxt[cur]
    out = []                                             # drop collinear points
    for k in range(len(poly)):
        a, b, c = poly[k - 1], poly[k], poly[(k + 1) % len(poly)]
        if (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0]) != 0:
            out.append((b[0] * p, b[1] * p))
    return out


def plate_tree(cfg):
    sysd = el.SYSTEMS[cfg['system']]
    p = sysd['pitch_mm']
    pads = plate_pads(cfg)
    d = plate_hole(cfg)
    r = float(cfg.get('corner_radius_mm', 0.0))
    if cfg.get('hull'):
        corners = [(x * p, y * p) for (i, j) in pads for (x, y) in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]
        planes, poly = _hull_planes(corners)
        body = el._and(*planes)
    else:
        body = el._or(*[('box', i * p, (i + 1) * p, j * p, (j + 1) * p) for (i, j) in sorted(pads)])
        poly = _outline_polygon(pads, p)
    body = _round_convex(body, poly, r)
    holes = [((i + 0.5) * p, (j + 0.5) * p) for (i, j) in sorted(pads)]
    tree = el._minus(body, *[('circle', x, y, d / 2) for x, y in holes])
    xs = [q[0] for q in poly]
    ys = [q[1] for q in poly]
    return tree, holes, [min(xs), max(xs), min(ys), max(ys)], poly


# ---------------------------------------------------------------------------------------------------------------
# end caps and slot covers (from a lattice profile spec)

CAP = dict(thickness_mm=3.0,          # Printables 1327067: 3 mm cap plate
           key_depth_per_pitch=0.2,   # 1327067: 8 mm keys on a 40 pitch (single source; Polari generalisation)
           key_height_mm=4.0,         # 1327067: 4 mm radial key height
           key_clearance_mm=0.1)      # per side, so a printed key slides into the opening
COVER = dict(wall_mm=1.0,             # Printables 1303083 / 1303076: 1 mm wall
             clearance_mm=0.1, barb_mm=0.6)


def cap_parts(spec):
    """2D trees: the cap plate (profile outline), keys (one per open slot) and core screw holes with countersinks."""
    sysd = el.SYSTEMS[spec['system']]
    p = sysd['pitch_mm']
    tree, feats, b = el.profile_tree(spec)
    occ = [tuple(map(int, k.split(','))) for k in el.cell_keys(spec) if spec['cells'][k] != 'open']
    x0, y0 = -spec['nx'] * p / 2, -spec['ny'] * p / 2
    outline = el._or(*[('box', x0 + i * p, x0 + (i + 1) * p, y0 + j * p, y0 + (j + 1) * p) for i, j in occ])
    ro = sysd['corner_radius_mm']
    rounds = []
    for i, j in occ:
        cx, cy = x0 + (i + 0.5) * p, y0 + (j + 0.5) * p
        for a, c in (('E', 'N'), ('N', 'W'), ('W', 'S'), ('S', 'E')):
            if '%d,%d,%s' % (i, j, a) in spec['sides'] and '%d,%d,%s' % (i, j, c) in spec['sides']:
                sx, sy = el.OUT[a][0] + el.OUT[c][0], el.OUT[a][1] + el.OUT[c][1]
                kx, ky = cx + sx * p / 2, cy + sy * p / 2
                rounds.append(el._minus(('box', min(kx, kx - sx * ro), max(kx, kx - sx * ro), min(ky, ky - sy * ro),
                                         max(ky, ky - sy * ro)), ('circle', kx - sx * ro, ky - sy * ro, ro)))
    outline = el._minus(outline, *rounds) if rounds else outline
    keys = []
    w = sysd['slot_opening_mm'] - 2 * CAP['key_clearance_mm']
    kh = min(CAP['key_height_mm'], sysd['slot_depth_mm'] - 1.0)
    for s in feats['slots']:
        (fx, fy), (ox, oy) = s['face_centre_mm'], s['outward']
        tx, ty = -oy, ox
        xa = [fx - ox * kh + tx * w / 2, fx - ox * kh - tx * w / 2, fx + tx * w / 2, fx - tx * w / 2]
        ya = [fy - oy * kh + ty * w / 2, fy - oy * kh - ty * w / 2, fy + ty * w / 2, fy - ty * w / 2]
        keys.append(('box', min(xa), max(xa), min(ya), max(ya)))
    screws = [b2 for b2 in feats['bores'] if 'thread-forming' not in b2['end_tap']]
    return outline, keys, screws, b


def cover_section(sysd):
    """2D cover section in slot-local coordinates: s across the opening, n = depth below the face (+ inward)."""
    w, lip = sysd['slot_opening_mm'], sysd['slot_lip_mm']
    c, t, barb = COVER['clearance_mm'], COVER['wall_mm'], COVER['barb_mm']
    top = ('box', -(w / 2 - c), w / 2 - c, 0.0, lip)                       # flush cap filling the opening
    stem = ('box', -t / 2 - t, t / 2 + t, lip, lip + 1.5 * t)             # web under the cap
    barbs = ('box', -(w / 2 + barb), w / 2 + barb, lip + 0.2, lip + 0.2 + t)   # hooks behind the lips
    return el._or(top, stem, barbs)


# ---------------------------------------------------------------------------------------------------------------

def _area(tree, bounds, step=None):
    return el.section_properties(tree, bounds, step_mm=step)['area_mm2']


def _countersink_volume(d, dk):
    h = (dk - d) / 2
    return math.pi * h / 3 * ((dk / 2) ** 2 + (dk / 2) * (d / 2) + (d / 2) ** 2) - math.pi * (d / 2) ** 2 * h


def build(family_id, cfg, *, emit_equations=True):
    """cfg = {kind: plate|end-cap|slot-cover, ...}. plate: {system, shape, a, b, w, hull, material, fit, head,
    corner_radius_mm, [thickness_mm, hole_mm, pads]}; end-cap: {profile: <lattice spec>}; slot-cover: {system, length_mm}."""
    if family_id != FAMILY:
        raise ValueError('Unknown family ' + str(family_id))
    kind = cfg.get('kind')
    rows, density = [], 2.70
    if kind == 'plate':
        cfg = dict(dict(material='aluminium', fit='fine', head='plain', corner_radius_mm=0.0, hull=False, a=1, b=1, w=1), **cfg)
        problems = check_plate(cfg)
        if problems:
            raise ValueError('Plate refused: ' + '; '.join(x['message'] for x in problems))
        tree, holes, b, poly = plate_tree(cfg)
        t, d = plate_thickness(cfg), plate_hole(cfg)
        identity = hashlib.sha256(_j(dict(cfg=cfg, version=VERSION)).encode()).hexdigest()
        bounds_cm = [[b[0] / 10 - 0.1, b[1] / 10 + 0.1], [b[2] / 10 - 0.1, b[3] / 10 + 0.1], [-0.1, t / 10 + 0.1]]
        rows, ref = el._emit(tree, t, 'plate-' + identity[:16], bounds_cm)
        area = _area(tree, b)
        volume = area * t
        screw = SLOT_SCREW[cfg['system']]
        if cfg['head'] == 'countersunk':
            dk = DIN7991_DK[screw]
            h = (dk - d) / 2
            cs = []
            for n, (x, y) in enumerate(holes):
                name = 'plate-%s-cs%02d' % (identity[:16], n)
                rows.append(dict(name=name, family='primitive', primitive_kind='frustum', provenance_id=VERSION,
                                 parameters_json=_j(dict(base_radius=d / 20, top_radius=dk / 20 + 0.001, height=h / 10 + 0.001,
                                                         axis='z', center=[x / 10, y / 10, (t - h / 2) / 10]))))
                cs.append(name)
            top = 'plate-%s-countersunk' % identity[:16]
            rows.append(dict(name=top, family='csg', csg_json=_j(dict(op='difference', shapes=[ref] + cs)), parameters_json='{}',
                             bounds_json=_j(bounds_cm), provenance_id=VERSION))
            ref = top
            volume -= len(holes) * _countersink_volume(d, dk)
        material_density = {'steel': 7.85, 'aluminium': 2.70, 'printed': 1.24}[cfg['material']]
        info = dict(kind='plate', thickness_mm=t, hole_mm=d, screw=screw, head=cfg['head'], holes_mm=[list(h) for h in holes],
                    outline_mm=[list(q) for q in poly], area_mm2=area, volume_mm3=round(volume, 1),
                    mass_g=round(volume * material_density / 1000, 2), material=cfg['material'],
                    rules=dict(pitch='hole pitch = system pitch; first hole half a pitch from the edge (8020, OpenBuilds, Misumi)',
                               hole='ISO 273 %s for the slot screw %s' % (cfg['fit'], screw),
                               thickness='%s table (Misumi / OpenBuilds / 8020 by slot size)' % cfg['material']))
    elif kind == 'end-cap':
        spec = el.normalize(cfg['profile'])
        sysd = el.SYSTEMS[spec['system']]
        outline, keys, screws, b = cap_parts(spec)
        t = CAP['thickness_mm']
        kd = CAP['key_depth_per_pitch'] * sysd['pitch_mm']
        identity = hashlib.sha256(_j(dict(spec=spec, cap=CAP, version=VERSION)).encode()).hexdigest()
        tap = sysd['end_tap']
        d = ISO273.get(tap, (sysd['bore_mm'] + 1, 0))[0]
        dk = DIN7991_DK.get(tap, d * 2)
        holes = [s['centre_mm'] for s in screws]
        plate = el._minus(outline, *[('circle', x, y, d / 2) for x, y in holes])
        bounds_cm = [[b[0] / 10 - 0.1, b[1] / 10 + 0.1], [b[2] / 10 - 0.1, b[3] / 10 + 0.1], [-kd / 10 - 0.1, t / 10 + 0.1]]
        rows, ref = el._emit(plate, t, 'cap-' + identity[:16], bounds_cm)
        parts = [ref]
        if keys:
            r2, kref = el._emit(el._or(*keys), kd, 'cap-keys-' + identity[:16], bounds_cm, z0=-kd)
            rows += r2
            parts.append(kref)
        top = 'cap-%s-solid' % identity[:16]
        rows.append(dict(name=top, family='csg', csg_json=_j(dict(op='union', shapes=parts)), parameters_json='{}',
                         bounds_json=_j(bounds_cm), provenance_id=VERSION))
        ref = top
        h = min((dk - d) / 2, t - 0.6)
        cs = []
        for n, (x, y) in enumerate(holes):
            name = 'cap-%s-cs%02d' % (identity[:16], n)
            rows.append(dict(name=name, family='primitive', primitive_kind='frustum', provenance_id=VERSION,
                             parameters_json=_j(dict(base_radius=d / 20, top_radius=(d / 2 + h) / 10 + 0.001, height=h / 10 + 0.001,
                                                     axis='z', center=[x / 10, y / 10, (t - h / 2) / 10]))))
            cs.append(name)
        if cs:
            top2 = 'cap-%s-countersunk' % identity[:16]
            rows.append(dict(name=top2, family='csg', csg_json=_j(dict(op='difference', shapes=[ref] + cs)), parameters_json='{}',
                             bounds_json=_j(bounds_cm), provenance_id=VERSION))
            ref = top2
        a_plate, a_keys = _area(plate, b), sum((k[2] - k[1]) * (k[4] - k[3]) for k in keys)
        volume = a_plate * t + a_keys * kd - len(holes) * _countersink_volume(d, d + 2 * h)
        info = dict(kind='end-cap', thickness_mm=t, key_depth_mm=kd, keys=len(keys), screws=len(holes), screw=tap + ' DIN 7991',
                    volume_mm3=round(volume, 1), mass_g=round(volume * 1.24 / 1000, 2), material='printed',
                    rules=dict(outline='the profile outline with its corner radius', keys='one per open slot: opening - 0.2, '
                               '%.1f mm deep into the lip, %.1f mm long (0.2 x pitch; 1327067)' % (min(CAP['key_height_mm'], sysd['slot_depth_mm'] - 1), kd),
                               screws='countersunk M-end-tap screw into each tapped core (screw ports take pins instead)'))
        cfg = dict(cfg, profile=spec)
    elif kind == 'slot-cover':
        sysd = el.SYSTEMS[cfg['system']]
        L = float(cfg.get('length_mm', 100.0))
        if not 1 <= L <= 12000:
            raise ValueError('Cover length must be 1..12000 mm.')
        sec = cover_section(sysd)
        w, lip = sysd['slot_opening_mm'], sysd['slot_lip_mm']
        b = [-(w / 2 + 1), w / 2 + 1, -0.5, lip + 4]
        identity = hashlib.sha256(_j(dict(cfg=cfg, cover=COVER, version=VERSION)).encode()).hexdigest()
        bounds_cm = [[b[0] / 10 - 0.1, b[1] / 10 + 0.1], [b[2] / 10 - 0.1, b[3] / 10 + 0.1], [-0.1, L / 10 + 0.1]]
        rows, ref = el._emit(sec, L, 'cover-' + identity[:16], bounds_cm)
        area = _area(sec, b, step=0.01)
        info = dict(kind='slot-cover', length_mm=L, section_mm2=area, volume_mm3=round(area * L, 1),
                    mass_g=round(area * L * 1.24 / 1000, 2), material='printed', flush=True,
                    rules=dict(top='fills the opening (opening - 0.2) level with the face, lip-thick', retention='barbs %.1f mm '
                               'behind each lip; 1 mm walls (1303083 / 1303076)' % COVER['barb_mm']))
    else:
        raise ValueError('kind must be plate, end-cap or slot-cover')
    bundle = dict(rows=dict(MathShapeDefinition=rows), shape_ref=ref, shape_units='cm', mm_per_shape_unit=10)
    if emit_equations:
        from ..threads.metric_basic import manager_from_rows
        from mathshapes.custom.shape_equations import shape_equation_rows
        emitted = shape_equation_rows(manager_from_rows({'MathShapeDefinition': rows}), ref)
        if not emitted.get('ok'):
            raise ValueError('Existing equation emitter refused: ' + str(emitted)[:400])
        bundle['rows'].update(MatrixDefinition=emitted['matrixRows'], MatrixEquationDefinition=emitted['equationRows'])
        bundle['field_ref'] = emitted['equationRefs']['field']
    return dict(schema='polari.family-math-definition.v1', family_id=FAMILY, generator=dict(entrypoint=__name__ + '.build', version=VERSION),
                parameters=copy.deepcopy(cfg), identity=identity, units='mm', fitting=info, math_bundle=bundle,
                qualification=dict(native_geometry_equivalence=False, physical_qualification=False, fit_certified=False,
                                   not_a_signed_distance_field=True))


def fittings_for_beam(beam_analysis, end_specs):
    """Suggested fittings for an analysed beam: an end cap per end face, and a cover per slot run."""
    out = []
    for where, spec in zip(('start', 'end'), end_specs):
        out.append(dict(kind='end-cap', at=where, profile=spec))
    sysd_key = end_specs[0]['system']
    for r in beam_analysis['slot_runs']:
        out.append(dict(kind='slot-cover', system=sysd_key, length_mm=r['end_mm'] - r['start_mm'], at='%s %g..%g mm' % (
            r['side'], r['start_mm'], r['end_mm'])))
    return out


def presets():
    """Plates that reproduce published plates from the rules (proofs), plus caps and covers on our presets."""
    return {
        'openbuilds-20-90deg': dict(label='90 degree plate, 20 pitch (OpenBuilds join90deg layout)', cfg=dict(
            kind='plate', system='p20-s6', shape='l', a=3, b=3, w=1, hull=True, material='aluminium', fit='fine', head='plain',
            corner_radius_mm=0.0), reference='openbuildsParts connectors.scad join90deg: 60x60x4, 5 x d5.3 at 10/30/50, x+y<=80'),
        '8020-40-4351': dict(label='120x120 corner plate, 40 pitch (8020 40-4351 layout)', cfg=dict(
            kind='plate', system='p40-s10', shape='l', a=3, b=3, w=1, hull=True, material='aluminium', fit='fine', head='plain',
            corner_radius_mm=2.0, hole_mm=8.3), reference='8020parts 40-4351.scad: polygon (0,0)(120,0)(120,40)(40,120)(0,120), '
                                                        'T6, 5 x d8.3, r2'),
        '8020-40-4350': dict(label='120x80 corner plate, 40 pitch (8020 40-4350 layout)', cfg=dict(
            kind='plate', system='p40-s10', shape='l', a=2, b=3, w=1, hull=True, material='aluminium', fit='fine', head='plain',
            corner_radius_mm=2.0, hole_mm=8.3), reference='8020parts 40-4350.scad: polygon (0,0)(80,0)(80,40)(40,120)(0,120), '
                                                        'T6, 4 x d8.3, r2'),
        '8020-40-4328': dict(label='160x160 corner plate, two-pad arms (8020 40-4328 layout)', cfg=dict(
            kind='plate', system='p40-s10', shape='l', a=4, b=4, w=2, hull=True, material='aluminium', fit='fine', head='plain',
            corner_radius_mm=2.0, hole_mm=8.3), reference='8020parts 40-4328.scad: polygon (0,0)(160,0)(160,80)(80,160)(0,160), '
                                                        'T6, 12 x d8.3, r2'),
        'misumi-style-t-30': dict(label='T plate, 30 pitch, steel, countersunk', cfg=dict(
            kind='plate', system='p30-s8', shape='t', a=3, b=3, w=1, hull=False, material='aluminium', fit='medium',
            head='countersunk', corner_radius_mm=1.0), reference='rules only'),
        'x-plate-40': dict(label='Cross plate, 40 pitch', cfg=dict(
            kind='plate', system='p40-s10', shape='x', a=1, w=1, hull=False, material='steel', fit='medium', head='plain',
            corner_radius_mm=2.0), reference='rules only'),
        'cap-30-4': dict(label='End cap for 30x30 four-slot', cfg=dict(kind='end-cap', profile=el.default_spec('p30-s8')),
                         reference='rules from Printables 1327067 (40x40), generalised'),
        'cap-40-4-s10': dict(label='End cap for 40x40 slot 10', cfg=dict(kind='end-cap', profile=el.default_spec('p40-s10')),
                             reference='same layout as Printables 1327067 (keys, 3 mm plate)'),
        'cap-60x60-8': dict(label='End cap for 60x60 eight-slot', cfg=dict(kind='end-cap', profile=el.default_spec('p30-s8', 2, 2)),
                            reference='rules only'),
        'cover-s8-1m': dict(label='Flush slot cover, slot 8, 1 m', cfg=dict(kind='slot-cover', system='p30-s8', length_mm=1000.0),
                            reference='rules from Printables 1303076 (1 mm walls)'),
    }
