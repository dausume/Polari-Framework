"""Source-bound carriage topology and prescribed motion; no physical contact law.

Named STEP solids are matched by native face signatures and volume, not import order.
All face indices are zero-based and meaningful only with their pinned STEP hash.
This compiler checks evidence consistency; it is not a trusted evidence resolver.
"""
import copy
import hashlib
import json
from . import source_slider as slider

VERSION = 'rail-carriage-interface-1'
require = slider.require
number = slider.number


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                     allow_nan=False).encode()).hexdigest()


def build(slider_definition, observation):
    slider.validate(slider_definition)
    d = copy.deepcopy(slider_definition)
    o = copy.deepcopy(observation)
    m = d['source_measurement']
    require(o['slider_revision'] == d['revision'], 'Stale slider observation')
    require(o['rail_pd'] == m['rail']['source_pd'], 'Wrong source pair')
    require([p['sha256'] for p in o['source_pins']] == [
        m[k]['local_native']['asset']['sha256'] for k in ['rail', 'carriage']],
        'Native observation source hashes differ')
    cs = o['components']
    require(len(cs) == 9 and [c['solid_index'] for c in cs] == list(range(9)),
            'All nine source solids required exactly once')
    require(len({c['step_entity'] for c in cs}) == 9, 'Duplicate STEP identity')
    expected_names = {'Carriage Screw', 'Carriage Screw (1)', 'Carriage Screw (2)',
                      'Carriage Screw (3)', 'Rail End', 'Rail End (1)',
                      'Bearing Return', 'Bearing Return (1)', 'Carriage Body'}
    require({c['source_name'] for c in cs} == expected_names, 'Unexpected source topology')
    components = []
    for c in cs:
        signature = c['identity_face_signature_sha256']
        require(isinstance(signature, str) and len(signature) == 64 and
                all(x in '0123456789abcdef' for x in signature) and
                signature == c['identity_original_face_signature_sha256'],
                'Named solid face signatures differ')
        require(0 <= number(c['identity_volume_delta_mm3']) < 1e-6,
                'Named solid volume differs')
        require(number(c['volume_mm3']) > 0, 'Positive solid volume required')
        require(number(c['overlap_mm3']) >= 0, 'Invalid measured overlap')
        slider.bounds(c['local_bounds_mm']); slider.bounds(c['rail_frame_bounds_mm'])
        name = c['source_name']
        role = ('end-layer' if name.startswith('Rail End') else
                'bearing-return' if name.startswith('Bearing Return') else
                'body' if name == 'Carriage Body' else 'carriage-screw')
        components.append(dict(
            id=f"{m['carriage']['instance_ref']}:step-{c['step_entity']}",
            source_name=name, source_role=role, solid_index=c['solid_index'],
            step_entity=c['step_entity'], source_sha256=o['source_pins'][1]['sha256'],
            material=None, contact_law=None,
            functional_hypothesis='possible end seal; unverified' if role == 'end-layer' else None,
            overlap_mm3=c['overlap_mm3'], near_rail_faces=c['faces_near_rail']))
    lo, hi = d['axial_containment_interval_mm']
    samples = o['samples']
    qs = [number(s['q_mm']) for s in samples]
    require(len(qs) == len(set(qs)) and {lo, 0, hi}.issubset(qs),
            'Distinct source and endpoint samples required')
    for s in samples:
        require(lo <= s['q_mm'] <= hi and s['contained'] is True, 'Sample outside containment')
        require(set(s['frame_residual']) == {'transverse_mm', 'axial_error_mm', 'rotation_max'},
                'Complete frame residual required')
        require(all(0 <= number(v) < 1e-9 for v in s['frame_residual'].values()),
                'Native pose frame mismatch')
        require([c['solid_index'] for c in s['components']] == list(range(9)),
                'Sample omitted a carriage solid')
        for c in s['components']:
            require(number(c['overlap_mm3']) >= 0 and number(c['distance_mm']) >= 0,
                    'Invalid sample contact measurement')
    baseline = next(s for s in samples if s['q_mm'] == 0)
    require(all(abs(a['overlap_mm3'] - b['overlap_mm3']) < 1e-7
                for a, b in zip(cs, baseline['components'])), 'Source-pose overlaps differ')
    # Cylindrical surfaces parallel to travel are candidate raceway geometry only.
    # No ball train, loaded contact patch, stiffness or preload is inferred.
    raceways = [f for f in o['rail_faces'] if f['surface'] == 'Cylinder'
                and abs(f['axis'][2]) > 1 - 1e-8]
    require(bool(raceways), 'Source longitudinal surface candidates missing')
    surface_math = []
    for owner, faces in [(m['rail']['instance_ref'], raceways)] + [
            (c['id'], c['near_rail_faces']) for c in components]:
        for f in faces:
            if f['surface'] != 'Cylinder':
                continue
            axis, center, radius = f['axis'], f['center'], number(f['radius'])
            require(len(axis) == len(center) == 3 and radius > 0,
                    'Cylinder parameters required')
            require(abs(sum(number(x)**2 for x in axis) - 1) < 1e-8,
                    'Unit cylinder axis required')
            for x in center: number(x)
            surface_math.append(dict(id=f"{owner}:face-{f['face_index']}",
                coordinate_frame='rail-local-at-source-pose',
                point_on_axis_mm=center, unit_axis=axis, radius_mm=radius,
                implicit_equation='dot(v,v) - dot(v,a)^2 - r^2 = 0; v = p - c',
                motion='For carriage surfaces use p - q*[0,0,1]; rail surfaces remain fixed',
                trim_domain='Pinned native STEP face; equation alone is an infinite cylinder',
                scope='nominal-surface-only; not rolling contact or a solid field'))
    payload = dict(schema='polari.rail-carriage-interface.v1', version=VERSION,
                   slider=d, native_observation=o, components=components,
                   rail_longitudinal_surface_candidates=raceways,
                   analytic_cylinder_surfaces=surface_math,
                   units=dict(length='mm', volume='mm3', angle='rad'),
                   index_convention='zero-based native face/solid; STEP entity IDs source-local',
                   motion_mode='prescribed-ideal-slider',
                   operating_limits_mm=None,
                   qualification=dict(named_source_topology=True, ideal_kinematics=True,
                       physical_fit=False, continuous_collision_free=False,
                       bearing_contact=False, material=False, retained_travel=False),
                   missing_physical_evidence=[
                       'Exact supplier/part and material of source Rail End solids',
                       'Rolling elements, raceway engagement and preload specification',
                       'Measured clearance/tolerance and contact constitutive data',
                       'Stage-specific retainer/stop geometry and fixture lifecycle',
                       'Full-assembly swept collision and installed travel constraints'])
    payload['revision'] = digest(payload)
    return payload


def validate(definition):
    require(definition == build(definition['slider'], definition['native_observation']),
            'Interface changed; rebuild against native source evidence')


def pose(definition, q_mm, *, mode='prescribed-ideal-slider'):
    validate(definition)
    require(mode == 'prescribed-ideal-slider', 'Only prescribed ideal motion is qualified')
    return slider.pose(definition['slider'], q_mm)


def study_interval(definition, lower_margin_mm, upper_margin_mm):
    """User-selected axial margins for a study, never operational/retained travel."""
    validate(definition)
    a, b = number(lower_margin_mm), number(upper_margin_mm)
    require(a >= 0 and b >= 0, 'Study margins must be nonnegative')
    lo, hi = definition['slider']['axial_containment_interval_mm']
    require(lo + a <= hi - b, 'Margins consume the containment interval')
    return dict(interval_mm=[lo + a, hi - b], scope='geometric-study-only',
                operating_limits_mm=None, retention_verified=False)
