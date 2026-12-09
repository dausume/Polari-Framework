"""
@module mech.custom.families.revolved_parts

Generated axisymmetric parts (a solid or an annulus of revolution, optionally with radial through-slots) as
MathShapeDefinition primitive / CSG rows: the same row form parametric_parts.compile_recipe emits, so the existing
interpreters build them (corner_cube.native_shape for FreeCAD, shape_analysis.sample_surface for previews) and
part_source makes catalogue variants of them. First user: the solenoid generator (materialsScience.solenoid_geometry),
whose parts are rectangles in the (r, z) half-plane. Nothing here knows about solenoids.

Part frame: axis +Z, bottom face Z = 0, top face Z = height. Dimensions in mm; shape rows in cm (as compact parts).
A slot is a radial notch through the full height, of width w, centred on the angle `angle_deg` (0 = +X), running
from the bore (r0) out through the rim.

Volume is closed form and exact for the modelled solid: pi (r1^2 - r0^2) h minus, per slot, h (F(r1) - F(r0)) with
F(r) = (w/2) sqrt(r^2 - w^2/4) + r^2 asin(w / 2r): the area of the disc of radius r inside the strip |y| < w/2 on
the slot's side (x > 0). Valid while w/2 < r0 (the slot does not reach the axis) or r0 = 0 with no slot.
"""
import json
import math

GENERATOR = 'revolved-part-1'


def _cj(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'))


def _strip_area(r, w):
    if r <= 0:
        return 0.0
    h = w / 2
    return h * math.sqrt(max(r * r - h * h, 0.0)) + r * r * math.asin(min(h / r, 1.0))


def normalise(r0_mm, r1_mm, height_mm, slots=()):
    r0, r1, h = float(r0_mm), float(r1_mm), float(height_mm)
    if not (r0 >= 0 and r1 > r0 and h > 0):
        raise ValueError('revolved part needs 0 <= r0 < r1 and height > 0 (got %g, %g, %g)' % (r0, r1, h))
    out = []
    for s in slots:
        w, ang = float(s['width_mm']), float(s.get('angle_deg', 0.0))
        if not (0 < w / 2 < r0):
            raise ValueError('a slot needs 0 < width/2 < r0 (slot %r, r0 %g mm)' % (s.get('id'), r0))
        out.append(dict(id=str(s.get('id', 'slot')), width_mm=w, angle_deg=ang))
    return dict(r0_mm=r0, r1_mm=r1, height_mm=h, slots=out)


def volume_mm3(part):
    r0, r1, h = part['r0_mm'], part['r1_mm'], part['height_mm']
    v = math.pi * (r1 * r1 - r0 * r0) * h
    for s in part['slots']:
        v -= h * (_strip_area(r1, s['width_mm']) - _strip_area(r0, s['width_mm']))
    return v


def rows(name, part):
    """-> {'rows': {'MathShapeDefinition': [...]}, 'shape_ref', 'bounds_cm', 'interfaces'} (cm rows, mm interfaces)."""
    r0, r1, h = part['r0_mm'], part['r1_mm'], part['height_mm']
    out = []

    def prim(suffix, kind, params):
        n = '%s-%s' % (name, suffix)
        out.append(dict(name=n, family='primitive', primitive_kind=kind, parameters_json=_cj(params),
                        provenance_id=GENERATOR))
        return n

    base = prim('blank', 'cylinder', dict(radius=r1 / 10, height=h / 10, axis='z', center=[0, 0, h / 20]))
    tools = []
    if r0 > 0:
        tools.append(prim('bore', 'cylinder', dict(radius=r0 / 10, height=h / 10, axis='z', center=[0, 0, h / 20])))
    for s in part['slots']:
        if abs(s['angle_deg']) > 1e-12:
            raise ValueError('slots at angle 0 only in %s (MathShape boxes are axis-aligned)' % GENERATOR)
        length = r1 + 1.0                           # from the axis (inside the bore) to 1 mm past the rim
        tools.append(prim('slot-' + s['id'], 'box', dict(size=[length / 10, s['width_mm'] / 10, (h + 2) / 10],
                                                          center=[length / 20, 0, h / 20])))
    bounds = [[-r1 / 10, r1 / 10], [-r1 / 10, r1 / 10], [0, h / 10]]
    out.append(dict(name=name, family='csg',
                    csg_json=_cj(dict(op='difference' if tools else 'union', shapes=[base] + tools)),
                    parameters_json='{}', bounds_json=_cj(bounds), provenance_id=GENERATOR))
    interfaces = [dict(id='bottom', kind='plane', origin_mm=[0, 0, 0], axis=[0, 0, -1]),
                  dict(id='top', kind='plane', origin_mm=[0, 0, h], axis=[0, 0, 1])]
    if r0 > 0:
        interfaces.append(dict(id='axis', kind='bore', origin_mm=[0, 0, 0], axis=[0, 0, 1], diameter_mm=2 * r0,
                               depth_mm=h))
    else:
        interfaces.append(dict(id='axis', kind='axial', origin_mm=[0, 0, 0], axis=[0, 0, 1], diameter_mm=2 * r1,
                               length_mm=h))
    if r0 > 0:
        interfaces.append(dict(id='outer', kind='axial', origin_mm=[0, 0, 0], axis=[0, 0, 1], diameter_mm=2 * r1,
                               length_mm=h))
    return dict(rows={'MathShapeDefinition': out}, shape_ref=name, bounds_cm=bounds, interfaces=interfaces,
                shape_units='cm', mm_per_shape_unit=10, generator=GENERATOR)
