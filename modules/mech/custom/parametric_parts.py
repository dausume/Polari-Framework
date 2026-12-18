"""Versioned compact recipes; adapters to existing MathShapes primitives/CSG.

Pure preview: no catalog mutation, arbitrary code evaluation or material defaults.
Dimensions are mm, shape rows are cm. Geometry identity excludes material/finish;
those belong to separate simulation/render bindings on the containing part.
"""
import copy
import hashlib
import json
import math
import re

SCHEMA = 'polari.compact-part.v1'
VERSION = 'compact-primitives-1'
# Pin each family independently: extending the registry must not invalidate
# existing spacer/plate recipes or their already-generated representations.
FAMILY_GENERATORS = {
    'annular-spacer': VERSION,
    'drilled-plate': VERSION,
    'hex-nut-carrier': 'compact-hex-nut-carrier-1',
    'solid-round-rod': 'compact-round-rod-1',
    'rectangular-tube': 'compact-rectangular-tube-1',
    'voron-deck-panel': 'compact-voron-deck-1',
    'voron-mgn7-rail': 'compact-voron-rail-1',
    # pfp-1b (EMBEDDED_PLAN_SET_REVIEW_R1 §4): printed furniture families, appended; nothing above changes.
    'panel': 'compact-panel-1',
    'shelf-bracket': 'compact-shelf-bracket-1',
    # bracket corner (EMBEDDED_PLAN_SET_REVIEW_R1 §8, Dustin 2026-11-28): appended; nothing above changes.
    'corner-bracket': 'compact-corner-bracket-1',
    # flat-printable slot (Dustin 2026-11-28, custom/flat_slot): appended; nothing above changes.
    'tslot-nut-sloped': 'compact-tslot-nut-sloped-1',
    # mpm-4 (arc mpm, openmachines): equal / unequal structural angle, the stock of the LifeTrac v25 and Power Cube
    # VII BOMs; appended; nothing above changes.
    'angle-section': 'compact-angle-section-1',
}
#: angle-section parameters, in order (all strictly positive).
ANGLE_DIMS = ['leg_a_mm', 'leg_b_mm', 'thickness_mm', 'length_mm']
#: tslot-nut-sloped parameters, in order (all strictly positive); see custom/flat_slot (module doc, nut_design).
SLOPED_NUT_DIMS = ['slot_opening_mm', 'slot_lip_mm', 'slot_depth_mm', 'slot_undercut_mm', 'shoulder_deg', 'clearance_mm',
                   'stem_height_mm', 'length_mm', 'screw_d_mm', 'hole_diameter_mm', 'nut_af_mm', 'nut_height_mm',
                   'nut_top_mm', 'wall_mm']
#: its default: the 30 mm flat-printable slot (p30-s8-flat) with a captive ISO 4035 M5 thin nut (flat_slot.nut_design)
SLOPED_NUT_DEFAULT = [8.0, 2.0, 9.0, 16.5, 45.0, 0.2, 1.5, 11.5, 5.0, 5.5, 8.2, 2.8, 4.2, 0.8]
#: corner-bracket parameters that may be 0 (no alignment tab); every other dimension is strictly positive.
CORNER_BRACKET_OPTIONAL = ('tab_width_mm', 'tab_depth_mm')
#: panel parameters that may be given together for ribs under the panel (all or none; Dustin 2026-11-29 reusable
#: floor supports): rib_count ribs rib_width x rib_depth, rib_length long, running along the panel's local X
#: (rib_along 0) or Y (1), centred at rib_offset_mm from the panel centre along their length (0 = centred; a
#: support that is not symmetric under the panel), equally spaced across it (centres at
#: (k + 1) / (count + 1) of the other side), hanging BELOW the bottom face (Z -rib_depth..0). A panel without them is
#: unchanged (same recipe, same revision).
PANEL_RIB_OPTIONAL = ('rib_count', 'rib_width_mm', 'rib_depth_mm', 'rib_length_mm', 'rib_along', 'rib_offset_mm')
#: asi-2 (2026-11-29): an optional square notch n x n cut out of each of the panel's four corners (through its
#: thickness), so a panel let into slots on all four edges clears the corner parts there. Absent = the panel as before
#: (same recipe, same revision).
PANEL_NOTCH_OPTIONAL = ('corner_notch_mm',)
#: Panel edge interfaces (mount faces): id -> (outward axis, which half-size it sits at). Reserved as hole ids.
PANEL_EDGES = {'edge-xp': (1, 0), 'edge-xn': (-1, 0), 'edge-yp': (0, 1), 'edge-yn': (0, -1)}
MIN_DIMENSION_MM = 0.01
MAX_DIMENSION_MM = 10000
MAX_HOLES = 32


def _number_schema(title, positive=True):
    return dict(type='number', title=title, **({'minimum': MIN_DIMENSION_MM} if positive else {'minimum': -MAX_DIMENSION_MM}), maximum=MAX_DIMENSION_MM)


def family_schemas():
    """JSON Schema plus UI hints; cross-field constraints enforced by normalize."""
    result = []
    for family, title, dims, defaults in [
        ('annular-spacer', 'Annular spacer', ['inner_diameter_mm', 'outer_diameter_mm', 'thickness_mm'], [3, 7, 2]),
        ('drilled-plate', 'Plate with through-holes', ['width_mm', 'height_mm', 'thickness_mm'], [40, 20, 6]),
        ('solid-round-rod', 'Solid round rod', ['diameter_mm', 'length_mm'], [8, 100]),
        ('rectangular-tube', 'Rectangular tube', ['width_mm', 'height_mm', 'wall_mm', 'length_mm'], [20, 10, 1, 100]),
        ('hex-nut-carrier', 'Sliding backing shoe with an open hex-nut track',
         ['width_mm','length_mm','thickness_mm','floor_mm','track_width_mm','hole_mm'], [32,20,8,2,10.2,6.6]),
    ]:
        feature = dict(type='object', additionalProperties=False,
            required=['id', 'kind', 'x_mm', 'y_mm', 'diameter_mm'], properties={
                'id': dict(type='string', pattern='^[A-Za-z][A-Za-z0-9_-]{0,47}$'),
                'kind': dict(const='through-hole'),
                'x_mm': _number_schema('X position (mm)', False),
                'y_mm': _number_schema('Y position (mm)', False),
                'diameter_mm': _number_schema('Diameter (mm)')})
        constraints = {
            'annular-spacer': ['Dimensions 0.01 to 10000 mm; wall at least 0.01 mm.', 'Bore smaller than outer diameter.'],
            'hex-nut-carrier': ['Two parallel retaining faces hold opposite nut flats; the nut enters from an end.'],
            'drilled-plate': ['Holes need at least 0.01 mm edge clearance.', 'Holes need at least 0.01 mm separation.', 'Feature IDs unique and stable.'],
            'solid-round-rod': ['Diameter and length 0.01 to 10000 mm.', 'No additional features in v1.'],
            'rectangular-tube': ['Dimensions 0.01 to 10000 mm.', 'Uniform wall; inner width and height each at least 0.01 mm.', 'No additional features in v1.'],
        }
        result.append(dict(id=family, title=title, generator=FAMILY_GENERATORS[family],
            schema=dict(type='object', additionalProperties=False,
                required=['schema', 'family', 'units', 'parameters', 'features'], properties={
                    'schema': dict(const=SCHEMA), 'family': dict(const=family), 'units': dict(const='mm'),
                    'parameters': dict(type='object', additionalProperties=False, required=dims,
                        properties={d: _number_schema(d.replace('_mm','').replace('_',' ').capitalize()+' (mm)') for d in dims}),
                    'features': dict(type='array', maxItems=MAX_HOLES if family=='drilled-plate' else 0, items=feature)}),
            default=dict(schema=SCHEMA, family=family, units='mm', parameters=dict(zip(dims, defaults)), features=[]),
            constraints=constraints[family],
            frame='Centered XY; bottom face Z=0; through-holes parallel to +Z.',
            qualification='Ideal sharp geometry; no manufacturing tolerance or physical qualification.'))
    result.append(dict(id='voron-deck-panel', title='Voron 0.2 deck panel', generator=FAMILY_GENERATORS['voron-deck-panel'],
        schema=dict(type='object',additionalProperties=False,required=['schema','family','units','parameters','features'],
            properties=dict(schema=dict(const=SCHEMA),family=dict(const='voron-deck-panel'),units=dict(const='mm'),
                parameters=dict(type='object',additionalProperties=False,required=['thickness_mm'],properties=dict(thickness_mm=dict(type='number',title='Thickness (mm)',minimum=0.5,maximum=12))),
                features=dict(type='array',maxItems=0))),
        default=dict(schema=SCHEMA,family='voron-deck-panel',units='mm',parameters=dict(thickness_mm=3),features=[]),
        constraints=['Fixed source outline; thickness 0.5 to 12 mm.', 'Edited thickness is a new design, not source-qualified.'],
        frame='Source XZ outline at Y=0; thickness along +Y.',
        qualification='Exact native profile; source comparison and physical qualification are separate.'))
    from .families.voron_profiles import definitions
    rail=next(d for d in definitions() if d['family_id']=='voron-mgn7-rail')
    props=copy.deepcopy(rail['parameter_schema']['properties'])
    for key,field in props.items():
        field['title']=key.replace('_mm','').replace('_',' ').capitalize()+(' (mm)' if key.endswith('_mm') else '')
    result.append(dict(id='voron-mgn7-rail',title='Voron MGN7 rail',generator=FAMILY_GENERATORS['voron-mgn7-rail'],
        schema=dict(type='object',additionalProperties=False,required=['schema','family','units','parameters','features'],
            properties=dict(schema=dict(const=SCHEMA),family=dict(const='voron-mgn7-rail'),units=dict(const='mm'),
                parameters=dict(type='object',additionalProperties=False,required=list(props),properties=props),features=dict(type='array',maxItems=0))),
        default=dict(schema=SCHEMA,family='voron-mgn7-rail',units='mm',parameters=rail['default_recipe']['parameters'],features=[]),
        constraints=['Fixed grooved section and hole diameters; length 10 to 500 mm.',
            'Hole count is an integer from 1 to 32; entries must fit inside the rail and cannot overlap.',
            'Station i = first hole + i × pitch. Edited designs are not source-qualified.'],
        frame=rail['frame'],qualification='Full native rail; carriage mechanics, fit and physical qualification are separate.'))
    result.extend(_furniture_schemas())
    result.append(_sloped_nut_schema())
    result.append(_angle_schema())
    # families are appended in the order they arrived (tests pin it): hex-nut-carrier (voron steel) came after mpm-4
    result.sort(key=lambda r: r['id'] == 'hex-nut-carrier')
    return result


def _angle_schema():
    """mpm-4: a structural angle (L section) cut to length; sharp ideal corners (no root or toe radius)."""
    props = {d: _number_schema(d.replace('_mm', '').replace('_', ' ').capitalize() + ' (mm)') for d in ANGLE_DIMS}
    return dict(id='angle-section', title='Structural angle (L section), cut to length',
                generator=FAMILY_GENERATORS['angle-section'],
                schema=dict(type='object', additionalProperties=False,
                            required=['schema', 'family', 'units', 'parameters', 'features'], properties={
                                'schema': dict(const=SCHEMA), 'family': dict(const='angle-section'),
                                'units': dict(const='mm'),
                                'parameters': dict(type='object', additionalProperties=False, required=ANGLE_DIMS,
                                                   properties=props),
                                'features': dict(type='array', maxItems=0)}),
                default=dict(schema=SCHEMA, family='angle-section', units='mm',
                             parameters=dict(zip(ANGLE_DIMS, [50.8, 50.8, 6.35, 300])), features=[]),
                constraints=['Dimensions 0.01 to 10000 mm.', 'Thickness at least 0.01 mm below each leg.',
                             'No holes in v1 (a drilled angle is this blank plus its drawing).'],
                frame='Heel at the origin; leg A along +X, leg B along +Y; length along +Z.',
                qualification='Ideal sharp section: rolled root and toe radii are not modelled; no tolerance or '
                              'physical qualification.')


def _sloped_nut_schema():
    """flat-printable slot: the sloped-shoulder T-nut with a captive hex nut (custom/flat_slot, a NEW design)."""
    props = {d: dict(_number_schema(d.replace('_mm', '').replace('_deg', ' (deg)').replace('_', ' ').capitalize()
                                    + (' (mm)' if d.endswith('_mm') else ''))) for d in SLOPED_NUT_DIMS}
    props['shoulder_deg'].update(minimum=1, maximum=80)
    return dict(id='tslot-nut-sloped', title='Sloped-shoulder T-nut for a flat-printable slot (captive hex nut; new design)',
                generator=FAMILY_GENERATORS['tslot-nut-sloped'],
                schema=dict(type='object', additionalProperties=False,
                            required=['schema', 'family', 'units', 'parameters', 'features'], properties={
                                'schema': dict(const=SCHEMA), 'family': dict(const='tslot-nut-sloped'),
                                'units': dict(const='mm'),
                                'parameters': dict(type='object', additionalProperties=False, required=SLOPED_NUT_DIMS,
                                                   properties=props),
                                'features': dict(type='array', maxItems=0)}),
                default=dict(schema=SCHEMA, family='tslot-nut-sloped', units='mm',
                             parameters=dict(zip(SLOPED_NUT_DIMS, SLOPED_NUT_DEFAULT)), features=[]),
                constraints=['Shoulders = the slot lip underside offset by the clearance (bearing faces); the stem sits in '
                             'the opening; the body bottom is the captive nut bottom (nut_top + nut height).',
                             'Stem top below the face (stem height < lip); clearance hole leaves 0.01 mm to the stem '
                             'side; the hexagonal pocket (across flats nut_af, corners along the length) keeps wall_mm '
                             'each side over its height and fits the length with wall_mm at each corner.',
                             'No added features in v1. A new Polari design, never a source claim; slot fit is '
                             'frame_brackets.tnut_fit (flat_slot.fit).'],
                frame='x across the slot, y along it (centred, -length/2..length/2), z out of the beam: z = lip - depth, '
                      'so z = 0 is the lip-underside plane at the opening edge and the stem top is at z = stem height. '
                      'Screw axis z through x = y = 0; pocket open at the bottom face.',
                qualification='Ideal sharp geometry; no manufacturing tolerance or physical qualification.')


def _furniture_schemas():
    """pfp-1b: panel (plain or drilled) and shelf-bracket, in the same schema form as the primitive families."""
    hole = dict(type='object', additionalProperties=False, required=['id', 'kind', 'x_mm', 'y_mm', 'diameter_mm'],
                properties={'id': dict(type='string', pattern='^[A-Za-z][A-Za-z0-9_-]{0,47}$'),
                            'kind': dict(const='through-hole'),
                            'x_mm': _number_schema('X position (mm)', False),
                            'y_mm': _number_schema('Y position (mm)', False),
                            'diameter_mm': _number_schema('Diameter (mm)')})
    out = []
    for family, title, dims, defaults, max_features, constraints, frame in [
        ('panel', 'Panel (plain, or drilled with a hole pattern)', ['width_mm', 'height_mm', 'thickness_mm'],
         [300, 240, 4], MAX_HOLES,
         ['Dimensions 0.01 to 10000 mm.', 'No features = a plain panel; through-holes as drilled-plate (edge clearance '
          'and separation at least 0.01 mm).', 'Hole IDs unique; bottom, top, axis and the four edge IDs are reserved.',
          'panel_holes_for_bracket() gives the holes that pair with a shelf-bracket placed under the panel.'],
         'Centered XY; bottom face Z=0; through-holes parallel to +Z; edge mount faces edge-xp/xn/yp/yn.'),
        ('shelf-bracket', 'Shelf bracket (L, two holes per leg)',
         ['width_mm', 'leg_a_mm', 'leg_b_mm', 'thickness_mm', 'hole_diameter_mm', 'hole_inset_mm'],
         [20, 40, 40, 4, 3.4, 5], 0,
         ['Leg A (wall leg) and leg B (shelf leg) each longer than thickness + hole diameter + 0.02 mm.',
          'Holes: x = +/-(width/2 - inset), at the middle of each leg beyond the thickness; inset leaves 0.01 mm edge '
          'and the two holes 0.01 mm apart.', 'No added features in v1.'],
         'Leg B on Z 0..t over Y 0..leg_b (shelf seat leg-b-top at Z=t); leg A on Y 0..t over Z 0..leg_a (mount face '
         'leg-a-back at Y=0); X centred; holes through each leg.'),
        ('corner-bracket', 'Frame corner bracket (L, two in-line holes per leg, optional slot tab; new design)',
         ['width_mm', 'leg_a_mm', 'leg_b_mm', 'thickness_mm', 'hole_diameter_mm', 'hole_first_mm', 'hole_pitch_mm',
          'tab_width_mm', 'tab_depth_mm'],
         [27, 51.3, 51.3, 6, 6.6, 15.05, 30, 0, 0], 0,
         ['Holes on the width centreline (X = 0), the line of the beam slot: hole 1 at hole_first from the outer '
          'corner, hole 2 one pitch further; hole 1 leaves 0.01 mm to the other leg (first - d/2 - t), hole 2 0.01 mm '
          'to the leg end, holes 0.01 mm apart, width at least d + 0.02.',
          'tab_depth 0 = no tab; a tab (width at least d + 0.02 and below the bracket width) runs the full length of '
          'each leg on its mount face, centred, and the holes pass through it.',
          'No added features in v1. A new Polari design, never a source claim.'],
         'Outer corner at the origin, X centred. Leg A (post leg) on Y 0..t over Z 0..leg_a, mount face leg-a-mount at '
         'Y=0 (normal -Y); leg B (rail leg) on Z 0..t over Y 0..leg_b, mount face leg-b-mount at Z=0 (normal -Z). '
         'Holes hole-a1/a2, hole-b1/b2 from the mount face along its normal; tabs tab-a (Y -tab_depth..0) and tab-b '
         '(Z -tab_depth..0).'),
    ]:
        out.append(dict(id=family, title=title, generator=FAMILY_GENERATORS[family],
            schema=dict(type='object', additionalProperties=False,
                required=['schema', 'family', 'units', 'parameters', 'features'], properties={
                    'schema': dict(const=SCHEMA), 'family': dict(const=family), 'units': dict(const='mm'),
                    'parameters': dict(type='object', additionalProperties=False, required=dims,
                        properties={d: dict(_number_schema(d.replace('_mm', '').replace('_', ' ').capitalize() + ' (mm)'),
                                            **({'minimum': 0} if d in CORNER_BRACKET_OPTIONAL else {}))
                                    for d in dims}),
                    'features': dict(type='array', maxItems=max_features, items=hole)}),
            default=dict(schema=SCHEMA, family=family, units='mm', parameters=dict(zip(dims, defaults)), features=[]),
            constraints=constraints, frame=frame,
            qualification='Ideal sharp geometry; no manufacturing tolerance or physical qualification.'))
    return out


def _bracket_holes(p):
    """[(id, origin_mm, axis)] of the shelf-bracket's four through-holes (two per leg)."""
    t, xh = p['thickness_mm'], p['width_mm'] / 2 - p['hole_inset_mm']
    yb, za = (p['leg_b_mm'] + t) / 2, (p['leg_a_mm'] + t) / 2
    return [('hole-b1', [-xh, yb, 0.0], [0, 0, 1]), ('hole-b2', [xh, yb, 0.0], [0, 0, 1]),
            ('hole-a1', [-xh, 0.0, za], [0, 1, 0]), ('hole-a2', [xh, 0.0, za], [0, 1, 0])]


def corner_bracket_holes(p):
    """[(id, origin_mm on the mount face, axis = the mount face normal)] of the corner-bracket's four holes."""
    f, q = p['hole_first_mm'], p['hole_pitch_mm']
    return [('hole-a1', [0.0, 0.0, f], [0, -1, 0]), ('hole-a2', [0.0, 0.0, f + q], [0, -1, 0]),
            ('hole-b1', [0.0, f, 0.0], [0, 0, -1]), ('hole-b2', [0.0, f + q, 0.0], [0, 0, -1])]


def closed_form_volume(recipe):
    """mm3 of a pfp-1b family by closed form (-1 for a family not listed here; part_source owns the others).
    panel:         (width x height - sum(pi/4 d^2)) x thickness
    angle-section: length x t x (leg_a + leg_b - t)
    shelf-bracket: t x (width x (leg_a + leg_b - t) - 4 x pi/4 d^2)   (two legs overlap in one t x t x width block)
    corner-bracket: t x w x (a + b - t) + td x tw x (a + b) - 4 x pi/4 d^2 x (t + td)
                   (legs overlap in one t x t x w block; a tab of tw x td runs each leg; each hole goes through leg
                   and tab)"""
    recipe = normalize(recipe)
    p, fam = recipe['parameters'], recipe['family']
    if fam == 'hex-nut-carrier':
        floor, height = p['floor_mm'], p['thickness_mm']
        return (p['width_mm']*p['length_mm']*height - p['track_width_mm']*p['length_mm']*(height-floor)
                - math.pi*p['hole_mm']**2/4*floor)
    if fam == 'panel':
        ribs = p.get('rib_count', 0) * p.get('rib_width_mm', 0) * p.get('rib_depth_mm', 0) * p.get('rib_length_mm', 0)
        notch = 4 * p.get('corner_notch_mm', 0.0) ** 2 * p['thickness_mm']       # ribs stop short of the corners
        return (p['width_mm'] * p['height_mm'] - sum(math.pi / 4 * f['diameter_mm'] ** 2 for f in recipe['features'])) \
            * p['thickness_mm'] + ribs - notch
    if fam == 'shelf-bracket':
        t, w, d = p['thickness_mm'], p['width_mm'], p['hole_diameter_mm']
        return t * (w * (p['leg_a_mm'] + p['leg_b_mm'] - t) - 4 * math.pi / 4 * d ** 2)
    if fam == 'tslot-nut-sloped':                    # flat_slot.nut_volume (the formula is in its doc)
        from mech.custom.flat_slot import nut_volume
        return nut_volume(p)
    if fam == 'angle-section':                       # mpm-4: two legs overlapping in one t x t heel
        return p['length_mm'] * p['thickness_mm'] * (p['leg_a_mm'] + p['leg_b_mm'] - p['thickness_mm'])
    if fam == 'corner-bracket':
        t, w, d, a, b = p['thickness_mm'], p['width_mm'], p['hole_diameter_mm'], p['leg_a_mm'], p['leg_b_mm']
        td, tw = p['tab_depth_mm'], p['tab_width_mm'] if p['tab_depth_mm'] > 0 else 0.0
        return t * w * (a + b - t) + td * tw * (a + b) - 4 * math.pi / 4 * d ** 2 * (t + td)
    return -1.0


def panel_rib_boxes(p):
    """[(lo, hi)] in the panel's local frame (mm) of each rib of a ribbed panel's parameters (PANEL_RIB_OPTIONAL)."""
    if not p.get('rib_count'):
        return []
    n, rw, rd, rl = int(p['rib_count']), p['rib_width_mm'], p['rib_depth_mm'], p['rib_length_mm']
    a = int(p['rib_along'])
    across = p['height_mm'] if a == 0 else p['width_mm']
    out = []
    for k in range(n):
        c = -across / 2 + across * (k + 1) / (n + 1)
        lo, hi = [0.0, 0.0, -rd], [0.0, 0.0, 0.0]
        lo[a], hi[a] = p.get('rib_offset_mm', 0.0) - rl / 2, p.get('rib_offset_mm', 0.0) + rl / 2
        lo[1 - a], hi[1 - a] = c - rw / 2, c + rw / 2
        out.append((lo, hi))
    return out


def panel_holes_for_bracket(bracket, x_mm, y_mm, facing=1, prefix='b'):
    """Through-hole features for a panel resting on leg B of `bracket` (a shelf-bracket recipe), with the bracket's
    origin (its inner corner line) at panel (x_mm, y_mm) and its +Y (leg B direction) along panel +Y (facing=1) or -Y
    (facing=-1). Each hole has the bracket hole's diameter at the same XY, so the panel bore and the bracket bore carry
    the same key and pair (socket / socket, one screw through both)."""
    p = normalize(bracket)['parameters']
    s = 1 if facing >= 0 else -1
    return [dict(id='%s-%s' % (prefix, hid), kind='through-hole', x_mm=round(x_mm + s * o[0], 6),
                 y_mm=round(y_mm + s * o[1], 6), diameter_mm=p['hole_diameter_mm'])
            for hid, o, _axis in _bracket_holes(p) if hid.startswith('hole-b')]


def _keys(obj, expected, label):
    if not isinstance(obj, dict) or set(obj) != set(expected):
        raise ValueError(label+' requires exactly: '+', '.join(expected))


def _num(value, label, positive=True):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(label+' must be a number')
    try:
        value = float(value)
    except OverflowError as exc:
        raise ValueError(label+' is outside supported range') from exc
    if not math.isfinite(value) or abs(value)>MAX_DIMENSION_MM or (positive and value<MIN_DIMENSION_MM):
        raise ValueError(label+' outside finite supported range')
    return 0.0 if value==0 else value


def normalize(recipe):
    _keys(recipe, ['schema','family','units','parameters','features'], 'Recipe')
    if recipe['schema'] != SCHEMA or recipe['units'] != 'mm':
        raise ValueError('Supported recipe schema and explicit mm units required')
    schema = next((s for s in family_schemas() if s['id']==recipe['family']), None)
    if schema is None:
        raise ValueError('Unsupported family')
    dims = schema['schema']['properties']['parameters']['required']
    ribbed = recipe['family'] == 'panel' and isinstance(recipe.get('parameters'), dict) and \
        any(k in recipe['parameters'] for k in PANEL_RIB_OPTIONAL)
    if ribbed:
        dims = list(dims) + list(PANEL_RIB_OPTIONAL)
    notched = recipe['family'] == 'panel' and isinstance(recipe.get('parameters'), dict) and \
        'corner_notch_mm' in recipe['parameters']
    if notched:
        dims = list(dims) + list(PANEL_NOTCH_OPTIONAL)
    _keys(recipe['parameters'], dims, 'Parameters')
    p = {k: _num(recipe['parameters'][k], k, not (recipe['family'] == 'corner-bracket' and k in CORNER_BRACKET_OPTIONAL)
                 and k not in ('rib_along', 'rib_offset_mm'))
         for k in dims}
    if ribbed:
        n = p['rib_count']
        if n != int(n) or n < 1 or p['rib_along'] not in (0.0, 1.0):
            raise ValueError('Panel ribs: rib_count a whole number >= 1, rib_along 0 (local X) or 1 (local Y)')
        along_len = p['width_mm'] if p['rib_along'] == 0 else p['height_mm']
        across = p['height_mm'] if p['rib_along'] == 0 else p['width_mm']
        if abs(p['rib_offset_mm']) + p['rib_length_mm'] / 2 > along_len / 2 + 1e-9 or n * p['rib_width_mm'] > across + 1e-9:
            raise ValueError('Panel ribs must lie within the panel (length <= its side, count x width <= the other)')
    if notched and not 0 < p['corner_notch_mm'] < min(p['width_mm'], p['height_mm']) / 2:
        raise ValueError('Panel corner notch must be > 0 and under half the shorter side')
    fs = recipe['features']
    if not isinstance(fs, list) or len(fs)>MAX_HOLES:
        raise ValueError('Features must be a list with at most 32 entries')
    features = []
    if recipe['family']=='voron-mgn7-rail':
        from .families import voron_profiles
        if fs:raise ValueError('Rail supports only its bounded mounting pattern')
        r=voron_profiles.default_recipe('voron-mgn7-rail');r['parameters']=p
        p=voron_profiles.normalize(r)['parameters']
    elif recipe['family']=='voron-deck-panel':
        if fs or not 0.5<=p['thickness_mm']<=12:
            raise ValueError('Deck supports only thickness 0.5 to 12 mm and no added features')
    elif recipe['family']=='hex-nut-carrier':
        if (fs or p['floor_mm'] >= p['thickness_mm'] or p['track_width_mm'] >= p['width_mm']
                or p['hole_mm'] >= min(p['length_mm'],p['track_width_mm'])):
            raise ValueError('Carrier needs a floor, two retaining faces and a bore inside the track')
    elif recipe['family']=='annular-spacer':
        from .profiles.annular_spacer import specification
        specification(**p, units='mm')
        if (p['outer_diameter_mm']-p['inner_diameter_mm'])/2 < MIN_DIMENSION_MM:
            raise ValueError('Spacer wall must be at least 0.01 mm')
        if fs:
            raise ValueError('Spacer does not support additional features in v1')
    elif recipe['family'] in ('solid-round-rod', 'rectangular-tube'):
        if fs:
            raise ValueError('Rod and tube do not support additional features in v1')
        if recipe['family']=='rectangular-tube':
            if min(p['width_mm']-2*p['wall_mm'], p['height_mm']-2*p['wall_mm']) < MIN_DIMENSION_MM:
                raise ValueError('Tube inner width and height must each be at least 0.01 mm')
    elif recipe['family']=='angle-section':
        if fs:
            raise ValueError('Angle supports no added features in v1')
        if p['thickness_mm'] > min(p['leg_a_mm'], p['leg_b_mm']) - MIN_DIMENSION_MM:
            raise ValueError('Angle thickness must be at least 0.01 mm below each leg')
    elif recipe['family']=='shelf-bracket':
        if fs:
            raise ValueError('Shelf bracket holes come from its parameters; no added features in v1')
        t, d = p['thickness_mm'], p['hole_diameter_mm']
        for leg in ('leg_a_mm', 'leg_b_mm'):
            if p[leg]-t < d+2*MIN_DIMENSION_MM:
                raise ValueError('Each bracket leg must exceed thickness + hole diameter + 0.02 mm')
        if p['hole_inset_mm']-d/2 < MIN_DIMENSION_MM:
            raise ValueError('Bracket hole inset must leave 0.01 mm to the edge')
        if p['width_mm']-2*p['hole_inset_mm']-d < MIN_DIMENSION_MM:
            raise ValueError('Bracket holes on one leg cannot overlap or touch')
    elif recipe['family']=='corner-bracket':
        if fs:
            raise ValueError('Corner bracket holes come from its parameters; no added features in v1')
        t, d, w = p['thickness_mm'], p['hole_diameter_mm'], p['width_mm']
        f, q, td, tw = p['hole_first_mm'], p['hole_pitch_mm'], p['tab_depth_mm'], p['tab_width_mm']
        if td < 0 or tw < 0:
            raise ValueError('Tab width and depth must be 0 or more')
        if w-d < 2*MIN_DIMENSION_MM:
            raise ValueError('Corner bracket width must exceed the hole diameter + 0.02 mm')
        if f-d/2-t < MIN_DIMENSION_MM:
            raise ValueError('Hole 1 must leave 0.01 mm to the other leg (hole_first - d/2 - thickness)')
        if q-d < MIN_DIMENSION_MM:
            raise ValueError('The two holes on a leg cannot overlap or touch')
        for leg in ('leg_a_mm', 'leg_b_mm'):
            if p[leg]-(f+q+d/2) < MIN_DIMENSION_MM:
                raise ValueError('Hole 2 must leave 0.01 mm to the end of each leg')
        if td > 0 and not (d+2*MIN_DIMENSION_MM <= tw <= w-2*MIN_DIMENSION_MM):
            raise ValueError('A tab must be wider than the hole + 0.02 mm and narrower than the bracket - 0.02 mm')
        if td == 0:
            p['tab_width_mm'] = 0.0                  # no tab: its width means nothing, keep one identity
    elif recipe['family']=='tslot-nut-sloped':
        if fs:
            raise ValueError('Sloped T-nut has no added features in v1')
        _sloped_nut_check(p)
    else:
        reserved = {'bottom','top','axis'} | (set(PANEL_EDGES) if recipe['family']=='panel' else set())
        for f in fs:
            _keys(f, ['id','kind','x_mm','y_mm','diameter_mm'], 'Hole')
            if not isinstance(f['id'], str) or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]{0,47}', f['id']):
                raise ValueError('Invalid feature ID')
            if f['id'] in reserved or any(h['id']==f['id'] for h in features):
                raise ValueError('Duplicate or reserved feature ID')
            if f['kind']!='through-hole':
                raise ValueError('Only through-hole supported')
            h = dict(id=f['id'], kind=f['kind'], **{k:_num(f[k],k,k=='diameter_mm') for k in ['x_mm','y_mm','diameter_mm']})
            r=h['diameter_mm']/2
            if p['width_mm']/2-abs(h['x_mm'])-r<MIN_DIMENSION_MM or p['height_mm']/2-abs(h['y_mm'])-r<MIN_DIMENSION_MM:
                raise ValueError('Hole must lie strictly inside plate')
            if any(math.hypot(h['x_mm']-o['x_mm'],h['y_mm']-o['y_mm']) < r+o['diameter_mm']/2+MIN_DIMENSION_MM for o in features):
                raise ValueError('Holes cannot overlap or touch')
            features.append(h)
    return dict(schema=SCHEMA, family=recipe['family'], units='mm', parameters=p, features=sorted(features,key=lambda f:f['id']))


def _sloped_nut_check(p):
    from mech.custom import flat_slot
    w, lip, d = p['slot_opening_mm'], p['slot_lip_mm'], p['slot_depth_mm']
    if not 1 <= p['shoulder_deg'] <= 80:
        raise ValueError('Shoulder angle must be 1 to 80 deg')
    if d - lip < 2 * MIN_DIMENSION_MM:
        raise ValueError('Slot depth must exceed the lip')
    if p['stem_height_mm'] > lip - MIN_DIMENSION_MM:
        raise ValueError('Stem must stay below the face (stem height < lip)')
    if w / 2 - p['clearance_mm'] - p['hole_diameter_mm'] / 2 < MIN_DIMENSION_MM:
        raise ValueError('Clearance hole must leave 0.01 mm to the stem side')
    if p['nut_af_mm'] - p['hole_diameter_mm'] < 2 * MIN_DIMENSION_MM:
        raise ValueError('Pocket must be wider than the clearance hole')
    if p['nut_top_mm'] - (lip - p['stem_height_mm']) < MIN_DIMENSION_MM or p['nut_top_mm'] < lip:
        raise ValueError('Pocket top must lie below the stem top and the lip')
    if p['nut_top_mm'] + p['nut_height_mm'] > d - p['clearance_mm'] + 1e-9:
        raise ValueError('Body bottom (pocket bottom) must keep the clearance to the slot floor')
    for n in (p['nut_top_mm'], p['nut_top_mm'] + p['nut_height_mm']):
        if flat_slot.half_width(p, n) - p['nut_af_mm'] / 2 < p['wall_mm'] - 1e-9:
            raise ValueError('Pocket must keep wall_mm each side over its height (depth %g)' % n)
    if 2 * p['nut_af_mm'] / math.sqrt(3) + 2 * p['wall_mm'] > p['length_mm'] + 1e-9:
        raise ValueError('Pocket corners must keep wall_mm to the nut ends (length >= 2 s / sqrt 3 + 2 wall)')


def _sloped_nut_rows(p, name, primitive, rows):
    """MathShape rows (cm) of the sloped T-nut in its recipe frame (family schema `frame`): quadric half-spaces like
    extrusion_lattice, boxes and cylinders. Returns (shape_ref of the body before the final difference row, bounds)."""
    from mech.custom import flat_slot
    w, lip, d, W = p['slot_opening_mm'], p['slot_lip_mm'], p['slot_depth_mm'], p['slot_undercut_mm']
    th, c, L = p['shoulder_deg'], p['clearance_mm'], p['length_mm']
    t, co = math.tan(math.radians(th)), math.cos(math.radians(th))
    poly = flat_slot.body_polygon(p)
    n_top, n_bot, xs = poly['top'], poly['bottom'], poly['stem_side']
    xmax = max(x for x, _n in poly['half'])
    bounds = [[-xmax / 10, xmax / 10], [-L / 20, L / 20], [(lip - n_bot) / 10, (lip - n_top) / 10]]
    count = [0]

    def plane(nx, ny, nz, dd):                       # material where nx x + ny y + nz z + dd <= 0 (mm); row in cm
        k = math.sqrt(nx * nx + ny * ny + nz * nz)
        nx, ny, nz, dd = nx / k, ny / k, nz / k, dd / k
        m = [0.0] * 16
        m[3] = m[12] = nx / 2
        m[7] = m[13] = ny / 2
        m[11] = m[14] = nz / 2
        m[15] = dd / 10
        count[0] += 1
        nm = '%s-hp-%02d' % (name, count[0])
        rows.append(dict(name=nm, family='quadric', quadric_matrix_json=canonical_json(m), parameters_json='{}',
                         bounds_json=canonical_json(bounds), provenance_id=FAMILY_GENERATORS['tslot-nut-sloped']))
        return nm

    def csg(suffix, op, kids):
        nm = name + '-' + suffix
        rows.append(dict(name=nm, family='csg', csg_json=canonical_json(dict(op=op, shapes=kids)), parameters_json='{}',
                         bounds_json=canonical_json(bounds), provenance_id=FAMILY_GENERATORS['tslot-nut-sloped']))
        return nm
    stem = primitive('stem', 'box', dict(size=[2 * xs / 10, L / 10, (n_bot - n_top) / 10],
                                         center=[0, 0, (lip - (n_top + n_bot) / 2) / 10]))
    r2 = math.sqrt(2)
    lower = csg('lower', 'intersection', [
        plane(t, 0, 1, c / co - w / 2 * t), plane(-t, 0, 1, c / co - w / 2 * t),          # shoulders (the lips + c)
        plane(1, 0, -1, lip - d - w / 2 + c * r2), plane(-1, 0, -1, lip - d - w / 2 + c * r2),   # floor flanks + c
        plane(1, 0, 0, -(W / 2 - c)), plane(-1, 0, 0, -(W / 2 - c)),                   # undercut sides + c
        plane(0, 0, 1, 0.0), plane(0, 0, -1, lip - n_bot)])                             # lip plane, body bottom
    slab = primitive('length', 'box', dict(size=[2 * xmax / 10 + 0.2, L / 10, (n_bot - n_top) / 10 + 0.2],
                                           center=[0, 0, (lip - (n_top + n_bot) / 2) / 10]))
    body = csg('body', 'intersection', [csg('section', 'union', [stem, lower]), slab])
    hole = primitive('feature-hole', 'cylinder', dict(radius=p['hole_diameter_mm'] / 20, height=(n_bot - n_top) / 10 + 0.2,
                                                      axis='z', center=[0, 0, (lip - (n_top + n_bot) / 2) / 10]))
    s2, s3 = p['nut_af_mm'] / 2, math.sqrt(3) / 2
    zt, zb = lip - p['nut_top_mm'], lip - n_bot - 0.1      # pocket from its top down through the open bottom face
    pz = primitive('pocket-z', 'box', dict(size=[2 * s2 / 10 + 0.2, 4 * s2 / 10 + 0.2, (zt - zb) / 10],
                                           center=[0, 0, (zt + zb) / 20]))
    pocket = csg('feature-pocket', 'intersection', [
        plane(1, 0, 0, -s2), plane(-1, 0, 0, -s2), plane(0.5, s3, 0, -s2), plane(-0.5, -s3, 0, -s2),
        plane(-0.5, s3, 0, -s2), plane(0.5, -s3, 0, -s2), pz])
    return body, [hole, pocket], bounds


def canonical_json(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def revision(recipe):
    recipe=normalize(recipe)
    identity=dict(generator=FAMILY_GENERATORS[recipe['family']],recipe=recipe)
    if recipe['family']=='voron-deck-panel':identity['analytic_profile']=deck_profile(recipe)
    if recipe['family']=='voron-mgn7-rail':identity['rail_definition']=rail_definition(recipe)
    return hashlib.sha256(canonical_json(identity).encode()).hexdigest()


def deck_profile(recipe):
    from .families import voron_profiles
    r=voron_profiles.default_recipe('voron-deck-panel');r['parameters']=recipe['parameters']
    return voron_profiles.compile_recipe(r)['analytic_profile']


def rail_definition(recipe):
    from .families import voron_profiles
    r=voron_profiles.default_recipe('voron-mgn7-rail');r['parameters']=recipe['parameters']
    return voron_profiles.compile_recipe(r)


def compile_recipe(recipe):
    """Emit primitive MathShape rows or a pinned analytic profile plus local datums."""
    recipe=normalize(recipe); p=recipe['parameters']; rev=revision(recipe)
    generator=FAMILY_GENERATORS[recipe['family']]
    if recipe['family']=='voron-mgn7-rail':
        definition=rail_definition(recipe)
        return dict(recipe=recipe,revision=rev,generator=generator,shape_ref='compact-'+rev,
            rail_definition=definition,shape_units='cm',mm_per_shape_unit=10,
            interfaces=definition['features'],verification=dict(status='not-checked',scope='Full nominal rail; source equivalence, carriage interfaces and physical qualification not checked.'))
    if recipe['family']=='voron-deck-panel':
        t=p['thickness_mm']
        return dict(recipe=recipe,revision=rev,generator=generator,shape_ref='compact-'+rev,
            analytic_profile=deck_profile(recipe),shape_units='cm',mm_per_shape_unit=10,
            interfaces=[dict(id='bottom',kind='plane',origin_mm=[0,0,0],axis=[0,-1,0]),
                        dict(id='top',kind='plane',origin_mm=[0,t,0],axis=[0,1,0])],
            verification=dict(status='not-checked',scope='Nominal source profile; source equivalence and physical qualification not checked.'))
    name='compact-'+rev; rows=[]; t=p.get('thickness_mm',p.get('length_mm')); interfaces=[
        dict(id='bottom',kind='plane',origin_mm=[0,0,0],axis=[0,0,-1]),
        dict(id='top',kind='plane',origin_mm=[0,0,t],axis=[0,0,1])]
    def primitive(suffix, kind, params):
        n=name+'-'+suffix
        rows.append(dict(name=n,family='primitive',primitive_kind=kind,parameters_json=canonical_json(params),provenance_id=generator))
        return n
    if recipe['family']=='annular-spacer':
        outer=p['outer_diameter_mm']; inner=p['inner_diameter_mm']
        base=primitive('base-blank','cylinder',dict(radius=outer/20,height=t/10,axis='z',center=[0,0,t/20]))
        holes=[primitive('base-bore','cylinder',dict(radius=inner/20,height=t/10,axis='z',center=[0,0,t/20]))]
        bounds=[[-outer/20,outer/20],[-outer/20,outer/20],[0,t/10]]
        interfaces.append(dict(id='axis',kind='bore',origin_mm=[0,0,0],axis=[0,0,1],diameter_mm=inner,depth_mm=t))
    elif recipe['family']=='solid-round-rod':
        diameter=p['diameter_mm']
        base=primitive('base-blank','cylinder',dict(radius=diameter/20,height=t/10,axis='z',center=[0,0,t/20]))
        holes=[]
        bounds=[[-diameter/20,diameter/20],[-diameter/20,diameter/20],[0,t/10]]
        interfaces.append(dict(id='axis',kind='axial',origin_mm=[0,0,0],axis=[0,0,1],diameter_mm=diameter,length_mm=t))
    elif recipe['family']=='rectangular-tube':
        w,h,wall=p['width_mm'],p['height_mm'],p['wall_mm']
        iw,ih=w-2*wall,h-2*wall
        base=primitive('base-blank','box',dict(size=[w/10,h/10,t/10],center=[0,0,t/20]))
        holes=[primitive('base-interior','box',dict(size=[iw/10,ih/10,t/10],center=[0,0,t/20]))]
        bounds=[[-w/20,w/20],[-h/20,h/20],[0,t/10]]
        # Inner-wall normals point out of material into the tube cavity.
        for suffix,origin,axis in [
                ('x-positive',[iw/2,0,0],[-1,0,0]), ('x-negative',[-iw/2,0,0],[1,0,0]),
                ('y-positive',[0,ih/2,0],[0,-1,0]), ('y-negative',[0,-ih/2,0],[0,1,0])]:
            interfaces.append(dict(id='inner-'+suffix,kind='plane',origin_mm=origin,axis=axis))
    elif recipe['family']=='hex-nut-carrier':
        w, length, floor = p['width_mm'], p['length_mm'], p['floor_mm']
        bounds = [[-w/20,w/20],[-length/20,length/20],[0,t/10]]
        base = primitive('blank','box',dict(size=[w/10,length/10,t/10],center=[0,0,t/20]))
        holes = [primitive('track','box',dict(size=[p['track_width_mm']/10,length/10,(t-floor)/10],
                                              center=[0,0,(t+floor)/20])),
                 primitive('bore','cylinder',dict(radius=p['hole_mm']/20,height=floor/10,
                                                   axis='z',center=[0,0,floor/20]))]
        interfaces = [dict(id='bearing',kind='plane',origin_mm=[0,0,0],axis=[0,0,-1]),
                      dict(id='nut-seat',kind='plane',origin_mm=[0,0,floor],axis=[0,0,1]),
                      dict(id='clearance',kind='bore',diameter_mm=p['hole_mm'],depth_mm=floor,
                           origin_mm=[0,0,0],axis=[0,0,1])]
    elif recipe['family']=='shelf-bracket':
        w,a,b,d=p['width_mm'],p['leg_a_mm'],p['leg_b_mm'],p['hole_diameter_mm']
        leg_b=primitive('leg-b','box',dict(size=[w/10,b/10,t/10],center=[0,b/20,t/20]))
        leg_a=primitive('leg-a','box',dict(size=[w/10,t/10,a/10],center=[0,t/20,a/20]))
        bounds=[[-w/20,w/20],[0,b/10],[0,a/10]]
        rows.append(dict(name=name+'-body',family='csg',csg_json=canonical_json(dict(op='union',shapes=[leg_b,leg_a])),
                         parameters_json='{}',bounds_json=canonical_json(bounds),provenance_id=generator))
        base=name+'-body'; holes=[]
        interfaces=[dict(id='leg-a-back',kind='plane',origin_mm=[0,0,(a+t)/2],axis=[0,-1,0]),
                    dict(id='leg-b-top',kind='plane',origin_mm=[0,(b+t)/2,t],axis=[0,0,1])]
        for hid,origin,axis in _bracket_holes(p):
            ax='z' if axis[2] else 'y'
            centre=[origin[0]/10,origin[1]/10+(t/20 if ax=='y' else 0),t/20 if ax=='z' else origin[2]/10]
            holes.append(primitive('feature-'+hid,'cylinder',dict(radius=d/20,height=t/10,axis=ax,center=centre)))
            interfaces.append(dict(id=hid,kind='bore',origin_mm=origin,axis=axis,diameter_mm=d,depth_mm=t))
    elif recipe['family']=='corner-bracket':
        w,a,b,d=p['width_mm'],p['leg_a_mm'],p['leg_b_mm'],p['hole_diameter_mm']
        td,tw=p['tab_depth_mm'],p['tab_width_mm']
        parts=[primitive('leg-a','box',dict(size=[w/10,t/10,a/10],center=[0,t/20,a/20])),
               primitive('leg-b','box',dict(size=[w/10,b/10,t/10],center=[0,b/20,t/20]))]
        if td>0:
            parts.append(primitive('tab-a','box',dict(size=[tw/10,td/10,a/10],center=[0,-td/20,a/20])))
            parts.append(primitive('tab-b','box',dict(size=[tw/10,b/10,td/10],center=[0,b/20,-td/20])))
        bounds=[[-w/20,w/20],[-td/10,b/10],[-td/10,a/10]]
        rows.append(dict(name=name+'-body',family='csg',csg_json=canonical_json(dict(op='union',shapes=parts)),
                         parameters_json='{}',bounds_json=canonical_json(bounds),provenance_id=generator))
        base=name+'-body'; holes=[]
        interfaces=[dict(id='leg-a-mount',kind='plane',origin_mm=[0,0,a/2],axis=[0,-1,0]),
                    dict(id='leg-b-mount',kind='plane',origin_mm=[0,b/2,0],axis=[0,0,-1])]
        for hid,origin,axis in corner_bracket_holes(p):
            ax='y' if axis[1] else 'z'
            mid=(t-td)/20                            # the hole runs from the tab face (-td) to the inner face (t)
            centre=[0,mid,origin[2]/10] if ax=='y' else [0,origin[1]/10,mid]
            holes.append(primitive('feature-'+hid,'cylinder',dict(radius=d/20,height=(t+td)/10,axis=ax,center=centre)))
            interfaces.append(dict(id=hid,kind='bore',origin_mm=origin,axis=axis,diameter_mm=d,depth_mm=t+td,
                                   leg_thickness_mm=t))
        if td>0:
            interfaces.append(dict(id='tab-a',kind='slot-key',origin_mm=[0,-td/2,a/2],axis=[0,-1,0],width_mm=tw,
                                   depth_mm=td,length_mm=a))
            interfaces.append(dict(id='tab-b',kind='slot-key',origin_mm=[0,b/2,-td/2],axis=[0,0,-1],width_mm=tw,
                                   depth_mm=td,length_mm=b))
    elif recipe['family']=='angle-section':
        a,b,th,L=p['leg_a_mm'],p['leg_b_mm'],p['thickness_mm'],p['length_mm']
        parts=[primitive('leg-a','box',dict(size=[a/10,th/10,L/10],center=[a/20,th/20,L/20])),
               primitive('leg-b','box',dict(size=[th/10,b/10,L/10],center=[th/20,b/20,L/20]))]
        bounds=[[0,a/10],[0,b/10],[0,L/10]]
        rows.append(dict(name=name+'-body',family='csg',csg_json=canonical_json(dict(op='union',shapes=parts)),
                         parameters_json='{}',bounds_json=canonical_json(bounds),provenance_id=generator))
        base=name+'-body'; holes=[]
        interfaces=[dict(id='bottom',kind='plane',origin_mm=[0,0,0],axis=[0,0,-1]),
                    dict(id='top',kind='plane',origin_mm=[0,0,L],axis=[0,0,1]),
                    dict(id='heel-a',kind='plane',origin_mm=[a/2,0,L/2],axis=[0,-1,0]),
                    dict(id='heel-b',kind='plane',origin_mm=[0,b/2,L/2],axis=[-1,0,0])]
    elif recipe['family']=='tslot-nut-sloped':
        from mech.custom import flat_slot
        base,holes,bounds=_sloped_nut_rows(p,name,primitive,rows)
        poly=flat_slot.body_polygon(p); lip=p['slot_lip_mm']
        xb,nb=poly['shoulder_end']; xs,ys=poly['stem_side'],poly['shoulder_start']
        k=math.hypot(math.tan(math.radians(p['shoulder_deg'])),1.0)
        nrm=[math.tan(math.radians(p['shoulder_deg']))/k,0.0,1.0/k]
        interfaces=[dict(id='stem-top',kind='plane',origin_mm=[0,0,lip-poly['top']],axis=[0,0,1]),
                    dict(id='shoulder-a',kind='plane',origin_mm=[(xs+xb)/2,0,lip-(ys+nb)/2],axis=nrm,
                         bearing_area_mm2=round(flat_slot.bearing_area(p)/2,6)),
                    dict(id='shoulder-b',kind='plane',origin_mm=[-(xs+xb)/2,0,lip-(ys+nb)/2],axis=[-nrm[0],0,nrm[2]],
                         bearing_area_mm2=round(flat_slot.bearing_area(p)/2,6)),
                    dict(id='thread',kind='bore',origin_mm=[0,0,lip-p['nut_top_mm']],axis=[0,0,1],
                         diameter_mm=p['screw_d_mm'],depth_mm=p['nut_height_mm'],captive_nut_af_mm=p['nut_af_mm'])]
    else:
        w,h=p['width_mm'],p['height_mm']
        base=primitive('base-blank','box',dict(size=[w/10,h/10,t/10],center=[0,0,t/20])); holes=[]
        bounds=[[-w/20,w/20],[-h/20,h/20],[0,t/10]]
        if recipe['family']=='panel' and p.get('rib_count'):    # ribs under the bottom face, in one body with it
            ribs=[primitive('rib-%d'%k,'box',dict(size=[(hi[i]-lo[i])/10 for i in range(3)],
                                                  center=[(hi[i]+lo[i])/20 for i in range(3)]))
                  for k,(lo,hi) in enumerate(panel_rib_boxes(p))]
            rows.append(dict(name=name+'-body',family='csg',csg_json=canonical_json(dict(op='union',shapes=[base]+ribs)),
                             parameters_json='{}',bounds_json=canonical_json([[-w/20,w/20],[-h/20,h/20],
                                                                               [-p['rib_depth_mm']/10,t/10]]),
                             provenance_id=generator))
            base=name+'-body'; bounds=[[-w/20,w/20],[-h/20,h/20],[-p['rib_depth_mm']/10,t/10]]
        for f in recipe['features']:
            holes.append(primitive('feature-'+f['id'],'cylinder',dict(radius=f['diameter_mm']/20,height=t/10,axis='z',center=[f['x_mm']/10,f['y_mm']/10,t/20])))
            interfaces.append(dict(id=f['id'],kind='bore',origin_mm=[f['x_mm'],f['y_mm'],0],axis=[0,0,1],diameter_mm=f['diameter_mm'],depth_mm=t))
        if recipe['family']=='panel' and p.get('corner_notch_mm'):    # asi-2: corner notches, through
            n=p['corner_notch_mm']; zlo=-p.get('rib_depth_mm',0.0) if p.get('rib_count') else 0.0
            for k,(sx,sy) in enumerate(((1,1),(1,-1),(-1,1),(-1,-1))):
                holes.append(primitive('notch-%d'%k,'box',dict(size=[(n+1)/10,(n+1)/10,(t-zlo+2)/10],
                                                               center=[sx*(w/2-n/2+0.5)/10,sy*(h/2-n/2+0.5)/10,
                                                                       (t+zlo)/20])))
        if recipe['family']=='panel':                    # pfp-1b: the four edge mount faces
            for eid,(ex,ey) in sorted(PANEL_EDGES.items()):
                interfaces.append(dict(id=eid,kind='plane',origin_mm=[ex*w/2,ey*h/2,t/2],axis=[ex,ey,0]))
    rows.append(dict(name=name,family='csg',csg_json=canonical_json(dict(op='difference' if holes else 'union',shapes=[base]+holes)),parameters_json='{}',bounds_json=canonical_json(bounds),provenance_id=generator))
    return dict(recipe=copy.deepcopy(recipe),revision=rev,generator=generator,shape_ref=name,
                rows={'MathShapeDefinition':rows},shape_units='cm',mm_per_shape_unit=10,interfaces=interfaces,
                verification=dict(status='not-checked',scope='Ideal nominal geometry only; material and finish are separate bindings.'))


def preview(recipe, resolution=24):
    from .threads.metric_basic import manager_from_rows
    from mathshapes.custom.shape_analysis import sample_surface
    if isinstance(resolution,bool) or not isinstance(resolution,int) or not 8<=resolution<=48:
        raise ValueError('Resolution must be an integer from 8 to 48')
    out=compile_recipe(recipe)
    if 'analytic_profile' in out or 'rail_definition' in out:
        from .cad_generation import native_preview
        return native_preview(recipe)
    mesh=sample_surface(manager_from_rows(out['rows']),out['shape_ref'],n=resolution)
    if not mesh.get('ok'):
        raise ValueError('Existing shape sampler refused: '+str(mesh))
    return dict(ok=True,**out,mesh=mesh,preview_only=True,
                preview_warnings=['Sampled display mesh: small holes or thin walls may be unresolved. Use native CAD equivalence checks for geometry verification.'])
