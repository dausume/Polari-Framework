"""Catalogue-backed, open-layout two-pulley timing-belt screening.

Pitch-circle geometry: r = pitch * teeth / (2*pi). With unequal radii,
a = asin((r2-r1)/C), L = 2*sqrt(C*C-(r2-r1)**2)
+ pi*(r1+r2) + 2*(r2-r1)*a. This is an ideal pitch-line path, not
manufacturing clearance or an installed/tensioned belt-length prediction.
All calculated lengths are metres, torque N.m, angles radians.
"""
import json
import math
import hashlib

from mech.custom.analyses import _row, _g

MODEL_REVISION = 'gt2-open-pitch-line-v2'


def _pitch_length(c, r1, r2):
    delta = r2 - r1
    return 2 * math.sqrt(c*c-delta*delta) + math.pi*(r1+r2) + 2*delta*math.asin(delta/c)


def _number(value, name, minimum=0, strict=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f'{name} must be a finite number')
    if not math.isfinite(value) or value < minimum or (strict and value == minimum):
        raise ValueError(f'{name} must be finite and {">" if strict else ">="} {minimum}')
    return float(value)


def timing_belt(manager, driver='', driven='', belt='', center_distance_m=None,
                input_speed_rad_s=None, input_torque_nm=None, efficiency=None,
                output_backlash_rad=None, measurement_radius_m=None):
    """Read-only analysis; no assumed losses, measured play or load ratings."""
    try:
        parts = []
        for name, family in ((driver, 'pulley-gt2'), (driven, 'pulley-gt2'), (belt, 'belt-gt2')):
            row = _row(manager, 'MechPartVariant', name)
            if row is None or _g(row, 'family_ref') != family:
                raise ValueError(f'{name!r}: expected a MechPartVariant in {family}')
            dims = json.loads(_g(row, 'dims_json', '{}'))
            axes = json.loads(_g(row, 'axis_values_json', '{}'))
            if not isinstance(dims, dict) or not isinstance(axes, dict):
                raise ValueError(f'{name}: dimensions and axes must be objects')
            parts.append((row, dims, axes))
        profiles = [a.get('tooth_profile') for _, _, a in parts]
        if profiles != ['GT2'] * 3:
            raise ValueError('All three parts must explicitly specify tooth_profile GT2')
        bd = parts[2][1]
        pitch = _number(bd.get('pitch'), 'belt pitch mm', strict=True) / 1000
        if not math.isclose(pitch, .002, rel_tol=0, abs_tol=1e-12):
            raise ValueError('GT2 requires a 2 mm pitch')
        width = _number(bd.get('width'), 'belt width mm', strict=True)
        teeth = []
        for _, dims, axes in parts[:2]:
            n = _number(dims.get('teeth'), 'pulley teeth', strict=True)
            if not n.is_integer():
                raise ValueError('Pulley teeth must be whole numbers')
            if _number(axes.get('belt_width'), 'pulley belt width mm', strict=True) != width:
                raise ValueError('Belt width must match each pulley rated belt width')
            teeth.append(n)
        c = _number(center_distance_m, 'center_distance_m', strict=True)
        r1, r2 = [pitch * n / (2 * math.pi) for n in teeth]
        # Physical outer/flange envelopes, where catalogued, must also clear.
        radii = [max(_number(d.get(k, 0), k) for k in ('od', 'flange_dia', 'hub_dia')) / 2000
                 for _, d, _ in parts[:2]]
        if c <= max(r1 + r2, sum(radii)):
            raise ValueError('Center distance must clear both pulley envelopes and pitch circles')
        ratio = teeth[1] / teeth[0]
        alpha = math.asin((r2-r1) / c)
        length = _pitch_length(c, r1, r2)
        if not math.isfinite(length):
            raise ValueError('Pitch geometry exceeds finite numeric range')
        speed = None
        if input_speed_rad_s is not None:
            # Negative rotation is valid; signed speed is preserved.
            speed = _number(abs(input_speed_rad_s) if not isinstance(input_speed_rad_s, bool)
                            and isinstance(input_speed_rad_s, (int, float)) else input_speed_rad_s,
                            'input_speed_rad_s')
            speed = math.copysign(speed, input_speed_rad_s)
        torque = None if input_torque_nm is None else _number(input_torque_nm, 'input_torque_nm')
        eta = None if efficiency is None else _number(efficiency, 'efficiency', strict=True)
        if eta is not None and eta > 1:
            raise ValueError('efficiency must be <= 1')
        play = None if output_backlash_rad is None else _number(output_backlash_rad, 'output_backlash_rad')
        radius = None if measurement_radius_m is None else _number(measurement_radius_m, 'measurement_radius_m', strict=True)
        out_torque = None if torque is None or eta is None else torque * ratio * eta
        power = None if torque is None or speed is None else torque * abs(speed)
        result = {
            'ok': True, 'parts': [dict(name=_g(r, 'name'), provenance_id=_g(r, 'provenance_id'),
                                     is_prior=_g(r, 'is_prior', True)) for r, _, _ in parts],
            'ratio': ratio, 'direction': 'same', 'center_distance_m': c,
            'driver_pitch_radius_m': r1, 'driven_pitch_radius_m': r2,
            'required_pitch_length_m': length,
            'required_belt_teeth_continuous': length / pitch,
            'wrap_driver_rad': math.pi - 2*alpha, 'wrap_driven_rad': math.pi + 2*alpha,
            'input_speed_rad_s': speed, 'output_speed_rad_s': None if speed is None else speed / ratio,
            'input_torque_nm': torque, 'output_torque_nm': out_torque,
            'efficiency': eta, 'efficiency_basis': 'unknown' if eta is None else 'caller supplied; not verified',
            'input_power_w': power, 'output_power_w': None if power is None or eta is None else power * eta,
            'output_backlash_rad': play, 'backlash_basis': 'unknown' if play is None else 'caller supplied at output shaft; not verified',
            'measurement_radius_m': radius,
            'equivalent_arc_travel_m': None if play is None or radius is None else play * radius,
            'display': {'required_pitch_length_mm': length * 1000,
                        'output_torque_nmm': None if out_torque is None else out_torque * 1000,
                        'output_backlash_mrad': None if play is None else play * 1000,
                        'equivalent_arc_travel_mm': None if play is None or radius is None else play * radius * 1000},
            'physical_completion_verified': False,
            'limitations': ['Open two-pulley layout only; no idlers or crossed belts.',
                'Catalogue belt is a cut-length reference, not a verified endless belt.',
                'Required length is a continuous ideal pitch-line path; select an integer-tooth endless belt and solve its installed centers separately.',
                'No tension, tooth load rating, bearing reaction, slip, compliance, wear or dynamic validation.',
                'Backlash is supplied, not predicted; arc travel is not automatically a dial-indicator reading.'],
        }
        return result
    except (ValueError, TypeError, OverflowError) as exc:
        return {'ok': False, 'error': str(exc), 'suggestion': 'Supply compatible catalogue parts and explicit finite SI inputs.'}


def endless_belt(manager, driver='', driven='', belt='', center_min_m=None,
                 center_max_m=None, installation_relief_m=None,
                 driver_shaft_diameter_m=None, driven_shaft_diameter_m=None):
    """Invert the ideal pitch path for ONE explicitly endless catalogue variant.

    axes: construction='endless'; dims: integer teeth, pitch/width in mm.
    provenance_id and source_ref identify evidence; their presence is not proof
    of a rating. Relief is caller-specified inward adjustment, not a prediction
    of how much is needed to fit a belt. No tension/stretch is inferred.
    """
    try:
        lo = _number(center_min_m, 'center_min_m', strict=True)
        hi = _number(center_max_m, 'center_max_m', strict=True)
        relief = _number(installation_relief_m, 'installation_relief_m')
        if hi < lo:
            raise ValueError('center_max_m must be >= center_min_m')
        row = _row(manager, 'MechPartVariant', belt)
        if row is None:
            raise ValueError('Endless belt variant not found')
        axes = json.loads(_g(row, 'axis_values_json', '{}'))
        dims = json.loads(_g(row, 'dims_json', '{}'))
        if not isinstance(axes, dict) or axes.get('construction') != 'endless':
            raise ValueError('Belt must explicitly declare construction=endless; cut lengths are not endless belts')
        if not isinstance(dims, dict):
            raise ValueError('Belt dimensions must be an object')
        if not _g(row, 'source_ref') or not _g(row, 'provenance_id'):
            raise ValueError('Endless belt requires source_ref and provenance_id')
        n = _number(dims.get('teeth'), 'belt teeth', strict=True)
        if not n.is_integer():
            raise ValueError('Belt teeth must be a whole number')
        pitch = _number(dims.get('pitch'), 'belt pitch mm', strict=True) / 1000
        length = n * pitch
        if not math.isfinite(length):
            raise ValueError('Belt pitch length must be finite')
        # Require physical clearance throughout the requested adjustment range.
        low = timing_belt(manager, driver, driven, belt, lo)
        high = timing_belt(manager, driver, driven, belt, hi)
        for report in (low, high):
            if not report['ok']:
                raise ValueError(report['error'])
        for part, shaft in ((driver, driver_shaft_diameter_m), (driven, driven_shaft_diameter_m)):
            shaft = _number(shaft, 'shaft diameter m', strict=True)
            pd = json.loads(_g(_row(manager, 'MechPartVariant', part), 'dims_json', '{}'))
            bore = _number(pd.get('bore'), 'pulley bore mm', strict=True) / 1000
            if not math.isclose(bore, shaft, rel_tol=0, abs_tol=1e-12):
                raise ValueError(f'{part}: nominal bore does not match shaft diameter')
        if not low['required_pitch_length_m'] <= length <= high['required_pitch_length_m']:
            raise ValueError('Integer-tooth belt has no center distance within the adjustment range')
        left, right = lo, hi
        r1, r2 = low['driver_pitch_radius_m'], low['driven_pitch_radius_m']
        # Monotone on C > r1+r2; fixed iteration count is reproducible.
        for _ in range(80):
            mid = (left + right) / 2
            if _pitch_length(mid, r1, r2) < length:
                left = mid
            else:
                right = mid
        center = (left + right) / 2
        if center - lo + 1e-12 < relief:
            raise ValueError('Insufficient inward adjustment for the specified installation relief')
        result = timing_belt(manager, driver, driven, belt, center)
        result.update(belt_teeth=int(n), belt_pitch_length_m=length,
                      center_min_m=lo, center_max_m=hi,
                      installation_relief_m=relief,
                      inward_adjustment_m=center-lo, outward_adjustment_m=hi-center,
                      length_residual_m=result['required_pitch_length_m']-length,
                      model_revision=MODEL_REVISION, eligibility='provisional')
        result['limitations'] = [
            'Ideal open two-pulley pitch geometry; no installed tension/stretch prediction.',
            'Nominal bore matches only; shaft fits, retention, mounts and surrounding clearance remain unassessed.',
            'Installation relief is caller supplied, not validated against assembly instructions.',
            'No component ratings, tension, bearing reactions, fatigue, motor or coupled dynamic validation.',
        ]
        # Freeze the actual catalogue content, not only mutable names/revision labels.
        snapshots = []
        for name in (driver, driven, belt):
            part = _row(manager, 'MechPartVariant', name)
            snapshots.append({k: _g(part, k) for k in (
                'name', 'family_ref', 'dims_json', 'axis_values_json', 'source_ref',
                'provenance_id', 'is_prior', 'notes')})
        inputs = dict(parts=snapshots, center_min_m=lo, center_max_m=hi,
                      installation_relief_m=relief, driver_shaft_diameter_m=driver_shaft_diameter_m,
                      driven_shaft_diameter_m=driven_shaft_diameter_m, model_revision=MODEL_REVISION)
        frozen = json.dumps(inputs, sort_keys=True, separators=(',', ':'), allow_nan=False)
        result.update(inputs_snapshot=inputs, input_revision=hashlib.sha256(frozen.encode()).hexdigest())
        return result
    except (ValueError, TypeError, OverflowError) as exc:
        return {'ok': False, 'error': str(exc), 'physical_completion_verified': False}


def belt_definition_geometry(manager, definition=''):
    """Analyse a saved definition through generic AnalysisDefinition dispatch."""
    row = _row(manager, 'MechBeltDriveDefinition', definition)
    if row is None:
        return {'ok': False, 'error': 'Belt drive definition not found'}
    result = endless_belt(manager, **{k: _g(row, k) for k in (
        'driver', 'driven', 'belt', 'center_min_m', 'center_max_m', 'installation_relief_m',
        'driver_shaft_diameter_m', 'driven_shaft_diameter_m')})
    result['definition'] = definition
    result['definition_revision'] = _g(row, 'revision')
    return result
