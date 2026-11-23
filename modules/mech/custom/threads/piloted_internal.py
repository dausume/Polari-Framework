"""Basic internal thread cavity union an explicit predrilled pilot cylinder.

Uses existing MathShapes custom AnchoredOffset and actual matrix emitter. This
flat basic profile is not identical to the rounded FastenersWB cutter, a true
Euclidean distance field, manufactured thread geometry, or a certified fit.
"""
import copy
import json
import math
from .metric_basic import (boundary_radius_mm as basic_radius, shape_rows,
                           manager_from_rows, _validate)

VERSION = 'piloted-internal-basic-1'
NOTE = ('Basic internal cavity union predrilled cylindrical pilot; flat basic '
        'thread profile differs from rounded FastenersWB manufacturing reference. '
        'No fit, tolerance, runout, torque, preload or true signed-distance certification.')


def _pilot(spec, pilot_diameter_mm, units):
    s = _validate(spec)
    if units != 'mm':
        raise ValueError('pilot units must explicitly be mm; rows convert to cm')
    if s['gender'] != 'internal':
        raise ValueError('Predrilled pilot adaptation is internal-only')
    d = pilot_diameter_mm
    if isinstance(d, bool) or not isinstance(d, (int, float)) or not math.isfinite(d) or d <= 0:
        raise ValueError('pilot_diameter_mm must be positive finite numeric')
    if d >= s['diameter_mm']:
        raise ValueError('pilot must be smaller than major diameter; otherwise thread vanishes')
    return s, float(d)


def boundary_radius_mm(spec, *, pilot_diameter_mm, theta_rad, z_mm, units):
    s, d = _pilot(spec, pilot_diameter_mm, units)
    return max(basic_radius(s, theta_rad, z_mm), d / 2)


def piloted_internal_rows(spec, *, name, pilot_diameter_mm, pilot_source,
                          outer_radius_mm, units):
    """Emit a cylindrical test coupon, not an extrusion exterior or placed joint.

    pilot_source is explicit provenance, not verified physical metrology. A pilot
    at/below the basic minor diameter is allowed and declared a no-op.
    """
    from mathshapes.custom.shape_anchor import offset_equation_rows
    s, d = _pilot(spec, pilot_diameter_mm, units)
    if not isinstance(pilot_source, dict) or any(
            not isinstance(pilot_source.get(k), str) or not pilot_source[k].strip()
            for k in ('basis', 'citation')):
        raise ValueError('pilot_source requires nonempty basis and citation strings')
    # Existing emitter provides real supported blank/anchor/offset schema rows.
    # Fresh bundle; caller's basic spec and independently emitted basic rows stay unchanged.
    bundle = shape_rows(s, name=name, outer_radius_mm=outer_radius_mm)
    offset = bundle['rows']['AnchoredOffset'][0]
    eq = json.loads(offset['surface_eq_json'])
    eq['expr'] = 'lmin((' + eq['expr'] + '),sqrt(u*u+v*v)-pilotR)'
    params = json.loads(offset['parameters_json']); params['pilotR'] = d / 20
    offset.update(surface_eq_json=json.dumps(eq, sort_keys=True, allow_nan=False),
                  parameters_json=json.dumps(params, sort_keys=True, allow_nan=False),
                  notes=NOTE, provenance_id=VERSION)
    emitted = offset_equation_rows(manager_from_rows(bundle['rows']), offset['name'])
    if not emitted.get('ok'):
        raise ValueError('Piloted MathShapes field emission refused: ' + str(emitted))
    bundle['rows'].update(MatrixDefinition=emitted['matrixRows'],
                          MatrixEquationDefinition=emitted['equationRows'])
    bundle.update(field_ref=emitted['equationRefs']['field'],
                  construction_version=VERSION,
                  pilot={'diameter_mm': d, 'source': copy.deepcopy(pilot_source),
                         'basic_minor_diameter_mm': s['basic_minor_diameter_mm'],
                         'is_noop': d <= s['basic_minor_diameter_mm'],
                         'operation': 'cavity union: min(basic cavity field, pilot cylinder field)'},
                  limitations=NOTE, fit_certified=False)
    return bundle
