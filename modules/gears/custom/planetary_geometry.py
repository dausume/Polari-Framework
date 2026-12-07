"""
@module gears.custom.planetary_geometry

A PLANETARY SET AS SHAPES (2026-12-07, for printed gear sets): where
each member sits, how far it is turned so every mesh is in mesh, and
the family-'gear' MathShapeDefinition rows that draw it — a sun, n
planets and the internal (ring) gear, optionally herringbone, with a
fit clearance for printing.

gears.custom.planetary holds the RATIO algebra and the two tooth
rules (the planet fills the gap; the planets can be spaced evenly).
This module is the geometry that algebra had no picture for. Nothing
is drawn here: the tooth math is mathshapes.custom.gear_geometry,
and this module only states numbers for it.

THE PLACEMENT, derived (never a tuned picture):

    centre distance      a = m (z_sun + z_planet) / 2
    planet j             at angle 2 pi j / n on that circle
    turn of a planet     so a tooth SPACE faces the sun tooth it
                         meets: rolling without slip, the sun's tooth
                         offset at the line of centres maps to the
                         planet by z_sun / z_planet
    turn of the ring     so a ring space faces the planet tooth on
                         the far side, mapped by z_planet / z_ring

    lean of the teeth    sun one hand, planets the other (an external
                         pair mirrors), ring the same hand as the
                         planets (an internal pair does not)
    profile shift        balanced: sun +x, planets and ring -x — the
                         tooth of one is still exactly the space of
                         the other, so the centre distance stays the
                         standard one

    tooth root           the sun and the planets get the GENERATED
                         root (root_fillet_coeff, default 0.38 = the
                         standard rack): the plain drawn root leaves
                         a corner a mating tooth tip runs into
                         (measured 0.05 to 0.08 mm at module 1.5)
    ring tooth height    refused when the ring's tips would work
                         below the point where the planet's involute
                         begins (its form radius) — the refusal names
                         the ring_addendum_coeff that clears it; the
                         same rule guards the sun / planet pair

planetary_fit is the PROOF that the placement is right: it measures
the smallest gap between the drawn outlines of every meshing pair.
Two members cut with fit clearance c must show about 2c and never a
negative number (a negative gap is material inside material).

Only sets on the z axis are placed (the print bed's axis).

@consumers gears.gears_selftest; the printing test run
"""

import json
import math

from gears.custom.planetary import planetary_ratio
from mathshapes.custom.gear_geometry import (
    gear_coherence, gear_profile, gear_twist,
)


def _wrap(angle, period):
    """angle folded into [-period/2, period/2)."""
    return (angle + period / 2.0) % period - period / 2.0


def planetary_layout(n_sun, n_ring, n_planets=3, module=1.0):
    """Centres and turns that put a planetary set in mesh, or the
    refusal of gears.custom.planetary's two tooth rules."""
    rule = planetary_ratio(n_sun, n_ring, 'ring-fixed', n_planets)
    if not rule.get('ok'):
        return rule
    if not rule['buildable']:
        broken = [rule['constraints'][k] for k, ok in (
            ('geometry', rule['geometryOk']),
            ('assembly', rule['assemblyOk'])) if not ok]
        return {'ok': False,
                'refusal': f'sun {rule["nSun"]} / ring '
                           f'{rule["nRing"]} / {rule["nPlanets"]} '
                           f'planets cannot be built: '
                           + '; '.join(broken)}
    z_s, z_r, n = rule['nSun'], rule['nRing'], rule['nPlanets']
    z_p = rule['planetTeeth']
    m = float(module)
    a = m * (z_s + z_p) / 2.0
    planets = []
    for j in range(n):
        theta = 2.0 * math.pi * j / n
        # the sun tooth nearest the line of centres, and how far it
        # sits from that line (the sun itself is not turned).
        eps = _wrap(-theta, 2.0 * math.pi / z_s)
        # the planet shows a SPACE to the sun at its own angle
        # theta + pi; the sun's offset rolls onto it reversed.
        phi = theta + math.pi - eps * z_s / z_p - math.pi / z_p
        planets.append({
            'index': j,
            'center': [round(a * math.cos(theta), 9),
                       round(a * math.sin(theta), 9)],
            'rotationDeg': round(math.degrees(
                _wrap(phi, 2.0 * math.pi / z_p)), 9)})
    # the ring follows planet 0: the planet tooth nearest its far
    # side (direction 0) must sit in a ring space.
    delta = math.radians(planets[0]['rotationDeg'])
    ring_turn = _wrap(delta * z_p / z_r, 2.0 * math.pi / z_r)
    return {
        'ok': True, 'nSun': z_s, 'nRing': z_r, 'nPlanets': n,
        'planetTeeth': z_p, 'module': m,
        'ratioRingFixed': rule['ratio'],
        'centerDistance': round(a, 9),
        'sun': {'center': [0.0, 0.0], 'rotationDeg': 0.0},
        'planets': planets,
        'ring': {'center': [0.0, 0.0],
                 'rotationDeg': round(math.degrees(ring_turn), 9)},
        'hands': {'sun': 1, 'planet': -1, 'ring': -1},
    }


def planetary_shape_rows(name, n_sun, n_ring, n_planets=3, *,
                         module, face_width,
                         pressure_angle_deg=20.0, sun_shift=0.0,
                         helix_angle_deg=0.0, herringbone=False,
                         fit_clearance=0.0, rim_thickness=None,
                         rim_radius=None, sun_bore_radius=0.0,
                         sun_bore=None, planet_bore_radius=0.0,
                         ring_addendum_coeff=1.0, ring_relief=None,
                         root_fillet_coeff=0.38,
                         center=(0.0, 0.0, 0.0), flank_samples=None,
                         provenance_id='', notes=''):
    """The MathShapeDefinition rows of one planetary set, every
    knob stated once here. Refuses, naming the member and its knob,
    when a member does not cohere or two planets would touch.

    sun_bore: the bore knobs of the sun as a dict, in place of
    sun_bore_radius — what gears.custom.core_fit states for the
    thing that goes into the centre (a finger, a shaft, a bit).

    ring_relief: the rim_relief knobs of the ring as a dict — the
    pattern cut into its outside (mathshapes.custom.gear_relief)."""
    layout = planetary_layout(n_sun, n_ring, n_planets, module)
    if not layout.get('ok'):
        return layout
    cx, cy, cz = (float(v) for v in center)
    shared = {'module': float(module),
              'pressure_angle_deg': float(pressure_angle_deg),
              'face_width': float(face_width), 'axis': 'z'}
    if fit_clearance:
        shared['fit_clearance'] = float(fit_clearance)
    if herringbone:
        shared['herringbone'] = True
    if flank_samples:
        shared['flank_samples'] = int(flank_samples)
    outer = ({'root_fillet_coeff': float(root_fillet_coeff)}
             if root_fillet_coeff else {})

    def member(kind, teeth, place, hand, extra):
        params = {**shared, 'teeth': teeth,
                  'center': [round(cx + place['center'][0], 6),
                             round(cy + place['center'][1], 6), cz],
                  'rotation_deg': place['rotationDeg'], **extra}
        if kind == 'internal':
            params['kind'] = 'internal'
        if helix_angle_deg:
            params['helix_angle_deg'] = hand * float(helix_angle_deg)
        return params

    x = float(sun_shift)
    ring_extra = {'profile_shift': -x,
                  'addendum_coeff': float(ring_addendum_coeff)}
    if rim_radius is not None:
        ring_extra['rim_radius'] = float(rim_radius)
    if rim_thickness is not None:
        ring_extra['rim_thickness'] = float(rim_thickness)
    if ring_relief:
        ring_extra.update(ring_relief)
    hands = layout['hands']
    members = [(f'{name}-sun', 'sun', member(
        'external', layout['nSun'], layout['sun'], hands['sun'],
        {'profile_shift': x, **outer,
         **(dict(sun_bore) if sun_bore
            else {'bore_radius': float(sun_bore_radius)})}))]
    for p in layout['planets']:
        members.append((f'{name}-planet-{p["index"] + 1}', 'planet',
                        member('external', layout['planetTeeth'], p,
                               hands['planet'],
                               {'profile_shift': -x, **outer,
                                'bore_radius':
                                    float(planet_bore_radius)})))
    members.append((f'{name}-ring', 'ring', member(
        'internal', layout['nRing'], layout['ring'], hands['ring'],
        ring_extra)))

    rows, derived = [], {}
    for row_name, role, params in members:
        coherent = gear_coherence(params)
        if not coherent['ok']:
            return {'ok': False, 'member': row_name,
                    'refusal': f'{role} ({params["teeth"]} teeth): '
                               + '; '.join(coherent['refusals'])}
        derived[row_name] = coherent['derived']
        rows.append({
            'name': row_name,
            'display_name': f'{params["teeth"]}t {role} of '
                            f'planetary set {name}',
            'family': 'gear',
            'parameters_json': json.dumps(params),
            'notes': notes, 'provenance_id': provenance_id})
    why = _tip_refusal(name, layout, derived,
                       math.radians(float(pressure_angle_deg)),
                       float(fit_clearance))
    if why:
        return {'ok': False, 'refusal': why[0],
                **({'ringAddendumLimit': why[1]} if why[1] else {})}
    # neighbouring planets share the pitch circle of the carrier:
    # their tip circles must not meet.
    tip = derived[f'{name}-planet-1']['tipRadius']
    between = (2.0 * layout['centerDistance']
               * math.sin(math.pi / layout['nPlanets']) - 2.0 * tip)
    if layout['nPlanets'] > 1 and between <= 0:
        return {'ok': False,
                'refusal': f'{layout["nPlanets"]} planets of '
                           f'{layout["planetTeeth"]} teeth do not '
                           f'fit side by side (their tips overlap '
                           f'by {-between:.3g}) — use fewer planets '
                           f'or a larger sun'}
    return {'ok': True, 'rows': rows, 'layout': layout,
            'derived': derived,
            'planetTipGap': round(between, 6)}


def _tip_refusal(name, layout, derived, alpha, c):
    """TIP INTERFERENCE (derived): a tooth tip may only work on the
    part of its mate's flank that IS an involute — from the mate's
    form radius outward. Measured along the line of action from the
    mate's base-circle tangent point; past that the tip digs into
    the mate's root. None when every tip stays clear, else (the
    refusal, the ring addendum that clears it or None)."""
    sun, planet, ring = (derived[f'{name}-{k}']
                         for k in ('sun', 'planet-1', 'ring'))
    m = layout['module']
    along = layout['centerDistance'] * math.sin(alpha)

    def reach(d, tip):       # along the line of action, from base
        return math.sqrt(max(tip ** 2 - d['baseRadius'] ** 2, 0.0))

    def start(d):            # where the mate's involute begins
        return reach(d, d.get('formRadius', d['baseRadius']))

    ring_tip_min = math.hypot(ring['baseRadius'],
                              along + start(planet))
    over = ring_tip_min - (ring['tipRadius'] - c)
    if over > 1e-9:
        # tip = r_p - m (ha - x): shortening by `over` clears it.
        z_r = layout['nRing']
        ha_now = (ring['pitchRadius'] - ring['tipRadius'] + c) / m
        limit = math.floor((ha_now - over / m) * 100) / 100
        return (f'ring ({z_r} teeth): its tooth tips reach past '
                f'the start of the {layout["planetTeeth"]}-tooth '
                f'planet\'s involute and would dig into the '
                f'planet\'s root — set ring_addendum_coeff <= '
                f'{limit:.2f} '
                f'(shortened ring teeth, the usual answer), or use '
                f'more teeth', limit)
    for role, own, mate in (('sun', sun, planet),
                            ('planet', planet, sun)):
        if along - reach(own, own['tipRadius'] + c) < start(mate) - 1e-9:
            return (f'{role}: its tooth tips reach past the start '
                    f'of its mate\'s involute — use more teeth on '
                    f'the smaller of sun and planet, or move '
                    f'sun_shift toward it', None)
    return None


def _point_in(poly, p):
    inside = False
    x, y = p
    for i in range(len(poly)):
        x0, y0 = poly[i - 1]
        x1, y1 = poly[i]
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (
                x1 - x0) / (y1 - y0):
            inside = not inside
    return inside


def _dist(poly, p):
    best = float('inf')
    for i in range(len(poly)):
        x0, y0 = poly[i - 1]
        x1, y1 = poly[i]
        dx, dy = x1 - x0, y1 - y0
        ll = dx * dx + dy * dy
        t = 0.0 if ll == 0 else max(0.0, min(1.0, (
            (p[0] - x0) * dx + (p[1] - y0) * dy) / ll))
        best = min(best, math.hypot(p[0] - x0 - t * dx,
                                    p[1] - y0 - t * dy))
    return best


def _outline(params, at, flank_samples):
    """(outline in the set's plane, is-internal) of one member at
    the fraction `at` of its face."""
    coherent = gear_coherence(params)
    obj = coherent['object']
    cx, cy = obj['center'][0], obj['center'][1]
    prof = gear_profile(obj, flank_samples=flank_samples,
                        twist=gear_twist(obj, at))
    return ([[cx + p[0], cy + p[1]] for p in prof],
            obj['kind'] == 'internal', obj)


def _pair_gap(a, b, reach):
    """Smallest signed distance between the MATERIAL of two
    outlines, looking only at points within `reach` of each other's
    working zone. Negative = material inside material."""
    (pa, a_int, _), (pb, b_int, _) = a, b
    best = float('inf')
    for mine, mine_int, other, other_int in ((pa, a_int, pb, b_int),
                                             (pb, b_int, pa, a_int)):
        near = [q for q in other if any(
            abs(q[0] - p[0]) < reach and abs(q[1] - p[1]) < reach
            for p in mine[::max(1, len(mine) // 720)])]
        if len(near) < 2:
            continue
        for p in mine:
            if not any(abs(q[0] - p[0]) < reach
                       and abs(q[1] - p[1]) < reach for q in near):
                continue
            d = _dist(other, p)
            # material of an external gear is inside its outline,
            # of an internal gear outside its opening.
            if _point_in(other, p) != other_int:
                d = -d
            best = min(best, d)
    return best


def planetary_fit(rows, at=0.5, roll_deg=0.0, flank_samples=12):
    """MEASURE a set of planetary_shape_rows: the smallest gap
    between the drawn outlines of every meshing pair (sun-planet
    and planet-ring) at the fraction `at` of the face, with the
    carrier turned `roll_deg` inside the held ring (the sun and the
    planets turned as rolling without slip turns them) — so the
    teeth are checked THROUGH the mesh, not only where they were
    placed."""
    parsed = {'sun': [], 'planet': [], 'ring': []}
    for row in rows:
        params = json.loads(row['parameters_json'])
        role = ('ring' if params.get('kind') == 'internal'
                else 'planet' if '-planet-' in row['name']
                else 'sun')
        parsed[role].append((row['name'], params))
    if not (parsed['sun'] and parsed['ring'] and parsed['planet']):
        return {'ok': False,
                'refusal': 'needs the sun, the planets and the ring '
                           'of one planetary_shape_rows set'}
    z_s = parsed['sun'][0][1]['teeth']
    z_p = parsed['planet'][0][1]['teeth']
    z_r = parsed['ring'][0][1]['teeth']
    ox, oy = parsed['sun'][0][1]['center'][:2]
    turn = math.radians(roll_deg)
    by_role = {'sun': [], 'planet': [], 'ring': []}
    for role, members in parsed.items():
        for name, params in members:
            if roll_deg and role == 'sun':
                params = {**params, 'rotation_deg':
                          params['rotation_deg']
                          + roll_deg * (1.0 + z_r / z_s)}
            elif roll_deg and role == 'planet':
                px, py, pz = params['center']
                dx, dy = px - ox, py - oy
                params = {
                    **params,
                    'center': [ox + dx * math.cos(turn)
                               - dy * math.sin(turn),
                               oy + dx * math.sin(turn)
                               + dy * math.cos(turn), pz],
                    'rotation_deg': params['rotation_deg']
                    + roll_deg * (1.0 - z_r / z_p)}
            by_role[role].append(
                (name, _outline(params, at, flank_samples)))
    reach = 1.5 * by_role['sun'][0][1][2]['m']
    pairs = []
    for p_name, planet in by_role['planet']:
        for other_role in ('sun', 'ring'):
            o_name, other = by_role[other_role][0]
            pairs.append({'pair': [o_name, p_name],
                          'gap': round(_pair_gap(other, planet,
                                                 reach), 5)})
    worst = min(p['gap'] for p in pairs)
    return {'ok': True, 'at': at, 'rollDeg': roll_deg, 'pairs': pairs,
            'minGap': worst, 'overlap': worst < 0,
            'method': 'smallest distance between the drawn tooth '
                      'outlines of each meshing pair (negative = '
                      'material inside material)'}
