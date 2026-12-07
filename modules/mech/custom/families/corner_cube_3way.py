"""Printed T-slot THREE-WAY corner cube: one cube, three beams (+X, +Y, +Z), a screw and a key on every mating face.

A NEW DESIGN (Polari, 2026-11-28), never a source claim. It is separate from the two-way cube in corner_cube.py
(Malawey corner20 / corner30, screws on +X and +Y only); nothing there is changed or reused as a claim.

Layout, in plain words
  The cube has three mating faces (+X, +Y, +Z), one per beam, and three open back faces (-X, -Y, -Z) that face out
  of the frame corner. For each beam a straight round pocket (the counterbore) is drilled from the back face on the
  opposite side, along the beam's axis, almost all the way through the cube; a thin wall (the seat wall) is left
  under the mating face, and a clearance hole goes through that wall. The screw drops in from the back, shank
  first, passes the middle of the cube, and its head comes to rest on the seat wall; the shank goes on through the
  clearance hole into the tapped hole in the beam end. The three pockets cross in the middle of the cube, so the
  middle is empty space, not material.
  The three screws would collide only if a head reached the middle. Each head sits next to its OWN mating face, so
  the condition is one inequality per size: the top of a seated head (seat - k from the centre) must stay at least
  `head_gap_min_mm` beyond the radius of the neighbouring screws' heads (dk / 2):
        seat - k  >=  dk / 2 + gap,   seat = P/2 - seat_wall   =>   seat_wall <= P/2 - k - dk/2 - gap
  The same inequality keeps each hex key (a smaller cylinder than a head) and each screw's straight insertion path
  clear of the other two screws, so the screws can go in in ANY order, each driven straight from its back face.
  The seat wall is then the two-way cube's wall (linear in P through its 2020 / 3030 source rows), lowered to that
  limit when needed, and never thinner than 0.375 d (the thinnest wall per screw size in the two source designs:
  3030, 3.0 mm for M8). If the limit is below that minimum, the size does not fit and is refused.

Anti-rotation keys: one on each mating face, the two-way cube's key shape (2.5 mm deep, floor 0.5, reach 4.5 with a
45 degree flank, tip radius 1.5), placed cyclically so that no two touch: +X key beside the -Y edge, +Y key beside
the -Z edge, +Z key beside the -X edge. Key width = slot opening - 0.4 (0.2 mm a side, FDM sliding fit).

Print orientation: on the (-X, -Y, -Z) corner, which is cut flat (`bed_setback`, a triangle normal to (1,1,1)), so
the build direction is (1,1,1)/sqrt(3). Every flat face then leans at 35.26 degrees (below 45); the round pockets
and the key tip rounds reach 54.74 degrees over a 60 degree arc of their ceilings; the small seat chamfer cones reach
80 degrees over 0.3-0.6 mm. Nothing inside a pocket needs a support. The three back edges are left sharp on purpose:
a chamfer there would face down at 54.74 degrees. The FreeCAD probe (custom/freecad/corner3_probe.py) measures it.

Coordinates are mm with the origin at the cube centre; MathShape rows are cm, as in every other family.
"""
import copy
import hashlib
import json
import math

from . import corner_cube as cc

VERSION = 'corner-cube-3way-1'
FAMILY = 'tslot-corner-cube-3way'
DESIGN_DATE = '2026-11-28'

FIXED = dict(
    edge_chamfer_mm=0.5,      # the 9 edges touching a mating face (the 3 back edges stay sharp: see the docstring)
    vertex_setback_mm=2.0,    # (+,+,+) vertex: x + y + z <= 3P/2 - setback (two-way value)
    key_depth_mm=cc.FIXED['key_depth_mm'],
    key_floor_mm=cc.FIXED['key_floor_mm'],
    key_reach_mm=cc.FIXED['key_reach_mm'],
    key_tip_radius_mm=cc.FIXED['key_tip_radius_mm'],
    key_clearance_mm=0.4,     # key width = slot opening - 0.4 (0.2 a side)
    head_gap_min_mm=0.5,      # seated head to the neighbouring screws' head envelope
    counterbore_over_dk_mm=1.0,   # counterbore = dk + 1.0 (the two-way derived rule)
    seat_wall_min_per_d=0.375,    # 3030 source: 3.0 mm wall for M8
    engagement_min_per_d=1.0,     # thread engagement into the beam end tap (the two-way derived rule)
    bed_setback_per_P=0.3,        # print-bed flat on the (-,-,-) vertex: legs 0.3 P along the three back edges
)
# Cyclic key placement: face axis -> (side axis the key sits toward, at its negative end; width axis).
KEY_LAYOUT = {'x': ('y', 'z'), 'y': ('z', 'x'), 'z': ('x', 'y')}
AXIS = {'x': 0, 'y': 1, 'z': 2}
#: Order the probe proves (any order works: the access test is pairwise) and where each screw is driven from.
ASSEMBLY_ORDER = (('screw-z', '-Z'), ('screw-x', '-X'), ('screw-y', '-Y'))

#: configuration -> lattice system (slot opening, slot depth and end tap come from it, so key and screw match the beam).
SEEDED = {'2020': 'p20-s6', '3030': 'p30-s8'}
#: Every square lattice system, plus the two-way 2020 source screw (M6), judged by the same rule; reported, not seeded.
CANDIDATES = {
    '2020': ('p20-s6', None), '2020-m6': ('p20-s6', 'M6'), '3030-s6': ('p30-s6', None), '3030': ('p30-s8', None),
    '4040-s8': ('p40-s8', None), '4040-s10': ('p40-s10', None), '4545': ('p45-s10', None), '5050': ('p50-s10', None),
}
ROW_KEYS = ('profile_mm', 'slot_width_mm', 'slot_depth_mm', 'screw_length_mm', 'clearance_mm', 'counterbore_mm',
            'seat_wall_mm', 'hole_chamfer_mm', 'key_width_mm', 'bed_setback_mm', 'head_dk_mm', 'head_k_mm',
            'hex_key_s_mm', 'head_da_mm', 'screw_d_mm')


def _j(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def screw_dims(size):
    """ISO 7380-1 dimensions from the catalogue family row (fasteners-wb iso7380def.csv), and its length range."""
    from mech.mech_catalog_seed import SEED_PART_FAMILIES
    fam = next(f for f in SEED_PART_FAMILIES if f['name'] == 'iso7380-1')
    table = json.loads(fam['dimension_table_json'])
    rule = json.loads(fam['length_rule_json'])
    if size not in table or size not in rule['per_size']:
        raise ValueError('ISO 7380-1 %s is not in the catalogue table' % size)
    t = table[size]
    lo, hi = rule['per_size'][size]
    return dict(d=float(size[1:]), dk=float(t['dk']), k=float(t['k']), s=float(t['s_mean']), da=float(t['da']),
                lengths=[L for L in rule['series'] if lo <= L <= hi])


def fit(system, screw=None):
    """The layout rule for one lattice system (and screw; default = the system's end tap). Every value says which
    rule made it; ok=False names each violated limit with its numbers."""
    from .extrusion_lattice import SYSTEMS
    sysd = SYSTEMS[system]
    screw = screw or sysd['end_tap']
    P, f = float(sysd['pitch_mm']), FIXED
    h = P / 2
    s = screw_dims(screw)
    clearance = cc.SCREWS[screw]['clearance_fine']
    counterbore = s['dk'] + f['counterbore_over_dk_mm']
    w_lin = round(cc._linear('seat_wall_mm', P), 4)
    w_max = round(h - s['k'] - s['dk'] / 2 - f['head_gap_min_mm'], 4)
    w_min = round(f['seat_wall_min_per_d'] * s['d'], 4)
    w = round(min(max(w_lin, w_min), w_max), 4)
    ch = round(0.1 * s['d'] - 0.2, 4)
    problems = []
    if w_max < w_min:
        problems.append('heads collide: the seat wall may be at most P/2 - k - dk/2 - gap = %g - %g - %g - %g = %g mm, '
                        'below the minimum 0.375 d = %g mm' % (h, s['k'], s['dk'] / 2, f['head_gap_min_mm'], w_max, w_min))
    need = w + f['engagement_min_per_d'] * s['d']
    lengths = [L for L in s['lengths'] if L >= need - 1e-9]
    L = float(lengths[0]) if lengths else -1.0
    if L < 0:
        problems.append('no catalogue ISO 7380-1 %s length >= %g' % (screw, need))
    kw = sysd['slot_opening_mm'] - f['key_clearance_mm']
    if kw / 2 <= f['key_tip_radius_mm']:
        problems.append('key %g mm is too narrow for its 1.5 mm tip radius' % kw)
    if f['key_reach_mm'] >= sysd['slot_depth_mm']:
        problems.append('key reach %g reaches the slot floor (depth %g)' % (f['key_reach_mm'], sysd['slot_depth_mm']))
    if h - counterbore / 2 < 2.0:
        problems.append('counterbore leaves %g mm (< 2.0) to the side faces' % (h - counterbore / 2))
    if clearance / 2 + ch < s['da'] / 2:
        problems.append('seat chamfer does not clear the underhead fillet (da %g)' % s['da'])
    row = dict(status='derived', new_design=True, source='Polari design %s; lattice system %s (%s)' % (
        DESIGN_DATE, system, sysd['source']), lattice_system=system, screw=screw, profile_mm=P,
        slot_width_mm=float(sysd['slot_opening_mm']), slot_depth_mm=float(sysd['slot_depth_mm']),
        end_tap=sysd['end_tap'], screw_length_mm=L, clearance_mm=clearance, counterbore_mm=counterbore,
        seat_wall_mm=w, hole_chamfer_mm=ch, key_width_mm=round(kw, 4),
        bed_setback_mm=round(f['bed_setback_per_P'] * P, 4), head_dk_mm=s['dk'], head_k_mm=s['k'],
        hex_key_s_mm=s['s'], head_da_mm=s['da'], screw_d_mm=s['d'],
        head_gap_mm=round(h - w - s['k'] - s['dk'] / 2, 4),
        thread_engagement_mm=round(L - w, 4) if L > 0 else -1.0,
        rules=dict(
            screw='the lattice system end tap (%s)' % sysd['end_tap'] if screw == sysd['end_tap'] else 'named',
            clearance_mm='ISO 273 fine', counterbore_mm='ISO 7380-1 dk max + 1.0 (two-way derived rule)',
            seat_wall_mm='two-way linear wall %g, clamped to [0.375 d = %g, P/2 - k - dk/2 - 0.5 = %g]' % (w_lin, w_min, w_max),
            screw_length_mm='shortest catalogue ISO 7380-1 length with engagement >= 1.0 d past the seat wall',
            hole_chamfer_mm='0.1 d - 0.2 (two-way rule)', key_width_mm='slot opening - 0.4',
            bed_setback_mm='0.3 P'))
    return dict(ok=not problems, problems=problems, row=row)


def configurations():
    """Only the seeded sizes; each is checked by `fit` and refused loudly if the rule ever stops holding."""
    rows = {}
    for key, system in SEEDED.items():
        out = fit(system)
        if not out['ok']:
            raise ValueError('3-way configuration %s no longer fits: %s' % (key, out['problems']))
        rows[key] = out['row']
    return rows


def fit_table():
    """Every candidate size judged by the same rule (the report; nothing here is seeded)."""
    out = {}
    for key, (system, screw) in CANDIDATES.items():
        r = fit(system, screw)
        out[key] = dict(ok=r['ok'], seeded=key in SEEDED and screw is None, problems=r['problems'],
                        **{k: r['row'][k] for k in ('lattice_system', 'screw', 'profile_mm', 'seat_wall_mm',
                                                    'head_gap_mm', 'screw_length_mm', 'thread_engagement_mm')})
    return out


def definitions():
    rows = configurations()
    return [dict(family_id=FAMILY, category_id='extrusion-joints',
                 title='T-slot three-way corner cube (three counterbored end screws, three slot keys)',
                 parameter_schema=dict(type='object', additionalProperties=False, required=['units', 'configuration'],
                                       properties=dict(units=dict(const='mm'), configuration=dict(enum=sorted(rows)))),
                 default_parameters=dict(units='mm', configuration='3030'), configurations=rows,
                 fixed=copy.deepcopy(FIXED), generator=dict(entrypoint=__name__ + '.build', version=VERSION),
                 native_generation_supported=True,
                 note='A new Polari design; no row is a source claim.')]


def normalize(parameters):
    if not isinstance(parameters, dict) or parameters.get('units') != 'mm':
        raise ValueError('Explicit mm units required')
    extra = set(parameters) - {'units', 'configuration'}
    if extra:
        raise ValueError('Unknown parameters: ' + ', '.join(sorted(extra)))
    rows = configurations()
    if parameters.get('configuration') not in rows:
        raise ValueError('Unknown configuration (have: %s)' % ', '.join(sorted(rows)))
    return dict(units='mm', configuration=parameters['configuration'], row=copy.deepcopy(rows[parameters['configuration']]))


def build(family_id, parameters, *, emit_equations=True):
    if family_id != FAMILY:
        raise ValueError('Unknown family ' + str(family_id))
    p = normalize(parameters)
    r, f = p['row'], FIXED
    identity = hashlib.sha256(_j(dict(family=FAMILY, row=r, fixed=f, version=VERSION)).encode()).hexdigest()
    prefix = 'corner-cube-3way-' + identity[:24]
    rows = []
    P = r['profile_mm']
    h = P / 2
    kd = f['key_depth_mm']
    lo, hi = (-h - 1) / 10, (h + kd + 1) / 10
    bounds = [[lo, hi]] * 3

    def vec(axis, value):
        v = [0.0, 0.0, 0.0]
        v[AXIS[axis]] = value
        return v

    def primitive(suffix, kind, params):
        name = prefix + '-' + suffix
        rows.append(dict(name=name, family='primitive', primitive_kind=kind, parameters_json=_j(params), provenance_id=VERSION))
        return name

    def csg(suffix, op, children):
        name = prefix + '-' + suffix
        rows.append(dict(name=name, family='csg', csg_json=_j(dict(op=op, shapes=children)), parameters_json='{}',
                         bounds_json=_j(bounds), provenance_id=VERSION))
        return name

    def plane(suffix, n, d):
        """Material where n . x_mm + d <= 0."""
        m = [0.0] * 16
        for axis in range(3):
            m[axis * 4 + 3] = m[12 + axis] = n[axis] / 2
        m[15] = d / 10
        name = prefix + '-' + suffix
        rows.append(dict(name=name, family='quadric', quadric_matrix_json=_j(m), parameters_json='{}',
                         bounds_json=_j(bounds), provenance_id=VERSION))
        return name

    def box(suffix, lo_, hi_):
        return primitive(suffix, 'box', dict(size=[(b - a) / 10 for a, b in zip(lo_, hi_)],
                                             center=[(a + b) / 20 for a, b in zip(lo_, hi_)]))

    def bore(suffix, axis, a, b, r0, r1=None):
        params = dict(height=(b - a) / 10, axis=axis, center=[v / 10 for v in vec(axis, (a + b) / 2)])
        if r1 is None:
            params['radius'] = r0 / 10
            return primitive(suffix, 'cylinder', params)
        params.update(base_radius=r0 / 10, top_radius=r1 / 10)
        return primitive(suffix, 'frustum', params)

    # ---- body: cube, 9 edge chamfers (edges touching a mating face), (+,+,+) vertex chamfer, (-,-,-) bed flat
    ec = f['edge_chamfer_mm']
    clips = []
    for a, b in (('x', 'y'), ('y', 'z'), ('z', 'x')):
        for sa, sb in ((1, 1), (1, -1), (-1, 1)):
            n = [0, 0, 0]
            n[AXIS[a]], n[AXIS[b]] = sa, sb
            clips.append(plane('edge-%s%s%s%s' % ('+' if sa > 0 else '-', a, '+' if sb > 0 else '-', b), n, -(P - ec)))
    clips.append(plane('vertex-ppp', [1, 1, 1], -(3 * h - f['vertex_setback_mm'])))
    clips.append(plane('bed-flat', [-1, -1, -1], -(3 * h - r['bed_setback_mm'])))
    body = csg('body', 'intersection', [box('cube', [-h] * 3, [h] * 3)] + clips)

    # ---- three keys, cyclic: on face +a, toward the -b edge, width along c
    kw, kr = r['key_width_mm'] / 2, f['key_tip_radius_mm']
    s0, s1 = -h + f['key_floor_mm'], -h + f['key_reach_mm']
    keys, features = [], []
    for a in 'xyz':
        b, c = KEY_LAYOUT[a]

        def span(ra, rb, rc_):
            lo_, hi_ = [0.0] * 3, [0.0] * 3
            for ax, (u, v) in ((a, ra), (b, rb), (c, rc_)):
                lo_[AXIS[ax]], hi_[AXIS[ax]] = u, v
            return lo_, hi_
        parts = [box('key-%s-root' % a, *span((h - 0.5, h + kd - kr), (s0, s1), (-kw, kw))),
                 box('key-%s-tip' % a, *span((h + kd - kr - 1e-3, h + kd), (s0, s1), (-kw + kr, kw - kr)))]
        for sgn, tag in ((1, 'p'), (-1, 'n')):
            centre = [0.0] * 3
            centre[AXIS[a]], centre[AXIS[b]], centre[AXIS[c]] = h + kd - kr, (s0 + s1) / 2, sgn * (kw - kr)
            parts.append(primitive('key-%s-round-%s' % (a, tag), 'cylinder',
                                   dict(radius=kr / 10, height=(s1 - s0) / 10, axis=b, center=[v / 10 for v in centre])))
        n = [0, 0, 0]
        n[AXIS[a]] = n[AXIS[b]] = 1
        keys.append(csg('key-%s' % a, 'intersection', [csg('key-%s-shape' % a, 'union', parts),
                                                        plane('key-%s-flank' % a, n, -f['key_reach_mm'])]))
        origin = vec(a, h + kd / 2)
        origin[AXIS[b]] = (s0 + s1) / 2
        features.append(dict(id='key-%s' % a, kind='anti-rotation-key', face='+' + a.upper(), side='-' + b.upper(),
                             width_mm=r['key_width_mm'], slot_opening_mm=r['slot_width_mm'], depth_mm=kd,
                             origin_mm=[round(v, 4) for v in origin], csg_ref=keys[-1]))

    # ---- three fastener interfaces: counterbore from the back face, clearance hole through the seat wall
    rc, rh, ch = r['counterbore_mm'] / 2, r['clearance_mm'] / 2, r['hole_chamfer_mm']
    seat = h - r['seat_wall_mm']
    cuts = []
    for a in 'xyz':
        cuts += [bore('counterbore-' + a, a, -h - 1.0, seat, rc),
                 bore('clearance-' + a, a, seat - 0.01, h + 0.5, rh),
                 bore('seat-chamfer-' + a, a, seat - 0.01, seat + ch, rh + ch + 0.01, rh),
                 bore('face-chamfer-' + a, a, h - ch, h + 0.01, rh, rh + ch + 0.01)]
        direction = vec(a, 1.0)
        access = next(d for sid, d in ASSEMBLY_ORDER if sid == 'screw-' + a)
        features.append(dict(
            id='screw-' + a, kind='counterbored-clearance-hole', axis=direction,
            seat_origin_mm=vec(a, seat), face_origin_mm=vec(a, h), clearance_mm=r['clearance_mm'],
            counterbore_mm=r['counterbore_mm'], seat_wall_mm=r['seat_wall_mm'], hole_chamfer_mm=ch,
            access_from=access, order=[sid for sid, _d in ASSEMBLY_ORDER].index('screw-' + a) + 1,
            fastener=dict(part='separate', size=r['screw'], length_mm=r['screw_length_mm'],
                          catalogue_variant='iso7380-1-%sx%g' % (r['screw'], r['screw_length_mm']),
                          placement='head on the seat plane, shank along +axis into the tapped extrusion end',
                          thread_engagement_mm=r['thread_engagement_mm'])))
    for a in 'xyz':
        features.append(dict(id='face-' + a, kind='mating-face', face='+' + a.upper(), origin_mm=vec(a, h),
                             normal=vec(a, 1.0)))

    solid = csg('solid', 'difference', [csg('outer', 'union', [body] + keys)] + cuts)
    package = dict(schema='polari.family-math-definition.v1', family_id=FAMILY, category_id='extrusion-joints',
                   generator=dict(entrypoint=__name__ + '.build', version=VERSION),
                   parameters=dict(units='mm', configuration=p['configuration']), configuration=copy.deepcopy(r),
                   fixed=copy.deepcopy(f), units='mm', identity=identity, features=features,
                   assembly=dict(order=[dict(screw=sid, access_from=d, tool='straight hex key s%g' % r['hex_key_s_mm'])
                                        for sid, d in ASSEMBLY_ORDER],
                                 any_order=True, print_orientation='(-X,-Y,-Z) bed flat down; build direction (1,1,1)/sqrt(3)'),
                   coverage=dict(kind='new-design', source_equivalence=False,
                                 qualification='A new Polari design, never a source claim; geometry checked by the '
                                               'FreeCAD probe, not load-qualified.'),
                   qualification=dict(native_geometry_equivalence=False, physical_qualification=False, fit_certified=False,
                                      not_a_signed_distance_field=True))
    bundle = dict(rows=dict(MathShapeDefinition=rows), shape_ref=solid, shape_units='cm', mm_per_shape_unit=10)
    if emit_equations:
        from ..threads.metric_basic import manager_from_rows
        from mathshapes.custom.shape_equations import shape_equation_rows
        emitted = shape_equation_rows(manager_from_rows({'MathShapeDefinition': rows}), solid)
        if not emitted.get('ok'):
            raise ValueError('Existing equation emitter refused: ' + str(emitted)[:400])
        bundle['rows'].update(MatrixDefinition=emitted['matrixRows'], MatrixEquationDefinition=emitted['equationRows'])
        bundle['field_ref'] = emitted['equationRefs']['field']
    package['math_bundle'] = bundle
    package['native_reference'] = dict(route=__name__ + '.native_shape',
                                       status='corner_cube.native_shape, the existing FreeCAD interpreter for these rows')
    return package


def native_shape(definition, shape_ref=None):
    """FreeCAD solid of the whole cube (or of one named CSG row, e.g. a key) through corner_cube.native_shape."""
    if shape_ref:
        definition = dict(definition, math_bundle=dict(definition['math_bundle'], shape_ref=shape_ref))
    return cc.native_shape(definition)
