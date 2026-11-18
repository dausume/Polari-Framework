"""Reusable sharp annular spacer; dimensions explicit, no washer substitution.

Ideal geometry only: no edge rounding, manufacturing tolerance, material,
compressive stiffness, bearing load or standard certification is inferred.
"""
import json
import math
from ..threads.metric_basic import _number, manager_from_rows

VERSION = 'annular-spacer-1'
NOTE = 'Ideal sharp annular spacer; no manufactured edge, tolerance, material or load certification.'


def specification(*, inner_diameter_mm, outer_diameter_mm, thickness_mm, units):
    if units != 'mm':
        raise ValueError('Explicit millimetres required')
    inner = _number(inner_diameter_mm, 'inner_diameter_mm', True)
    outer = _number(outer_diameter_mm, 'outer_diameter_mm', True)
    thickness = _number(thickness_mm, 'thickness_mm', True)
    if inner >= outer:
        raise ValueError('Bore must be smaller than exterior')
    r, R = inner / 2, outer / 2
    try:
        volume = math.pi * (R*R-r*r) * thickness
        iz = math.pi * thickness * (R**4-r**4) / 2
        ix = iz / 2 + volume * thickness**2 / 12
    except OverflowError as exc:
        raise ValueError('Dimensions exceed finite property calculation range') from exc
    if not all(math.isfinite(v) and v > 0 for v in (volume, iz, ix)):
        raise ValueError('Dimensions exceed finite property calculation range')
    return dict(units=units, inner_diameter_mm=inner, outer_diameter_mm=outer,
                thickness_mm=thickness, volume_mm3=volume,
                volume_inertia_about_centroid_mm5=[ix, ix, iz],
                centroid_mm=[0, 0, thickness/2],
                inertia_basis='Integral of squared distance over ideal volume; multiply by explicit density in kg/mm3 for kg mm2',
                material=None, mass_kg=None, fit_certified=False, limits=NOTE)


def shape_rows(*, name, inner_diameter_mm, outer_diameter_mm, thickness_mm, units):
    from mathshapes.custom.shape_anchor import offset_equation_rows
    spec = specification(inner_diameter_mm=inner_diameter_mm, outer_diameter_mm=outer_diameter_mm,
                         thickness_mm=thickness_mm, units=units)
    if not isinstance(name, str) or not name.strip():
        raise ValueError('Nonempty shape name required')
    def j(v): return json.dumps(v, sort_keys=True, allow_nan=False)
    length=spec['thickness_mm']/10
    blank=dict(name=name+'-blank',family='primitive',primitive_kind='cylinder',
               parameters_json=j({'radius':spec['outer_diameter_mm']/20,'height':length,'axis':'z','center':[0,0,length/2]}),
               notes=NOTE,provenance_id=VERSION)
    anchor=dict(name=name+'-axis',shape_ref=blank['name'],ray_origin_json='[0,0,-1]',ray_dir_json='[0,0,1]',
                hit_json='[0,0,0]',normal_json='[0,0,-1]',reference='away',basis='exact',notes=NOTE)
    offset=dict(name=name+'-bore',anchor_ref=anchor['name'],mode='custom',extent_json=j({'w':[0,length]}),
                surface_eq_json=j({'expr':'sqrt(u*u+v*v)-radius','operands':{}}),
                parameters_json=j({'radius':spec['inner_diameter_mm']/20}),op='subtract',result_shape_ref='',
                approx_reason='',notes=NOTE,provenance_id=VERSION)
    rows={'MathShapeDefinition':[blank],'ShapeAnchor':[anchor],'AnchoredOffset':[offset]}
    emitted=offset_equation_rows(manager_from_rows(rows),offset['name'])
    if not emitted.get('ok'):raise ValueError('Spacer field emission refused: '+str(emitted))
    rows.update(MatrixDefinition=emitted['matrixRows'],MatrixEquationDefinition=emitted['equationRows'])
    return dict(spec=spec,rows=rows,field_ref=emitted['equationRefs']['field'],offset_ref=offset['name'],
                shape_units='cm',mm_per_shape_unit=10,fit_certified=False,
                representation='Supported cylindrical blank with bore offset; consume final composed field, not solid blank')
