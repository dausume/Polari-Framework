"""Nominal mount screening against existing catalogue; never a load/fit certification.
All public geometry is mm here, as mech catalogue rows use mm. Source solenoid is SI.
"""
import hashlib
import json
import math


def screen(plan, families):
    tables = {f['name']: json.loads(f['dimension_table_json']) for f in families}
    parts = {p['id']: p for p in plan['build']['compose']['parts']}
    h = parts['housing']['rect']; d = 2000*h['r1']
    design = plan['build']['compose']['design']
    rows = []
    for name, frame in tables['motor-frame-nema'].items():
        plate = tables['motor-plate-nema'].get(name)
        if not plate:
            continue
        # Bolt shank envelope only; heads, tools, collar, tolerance are separate.
        web = frame['bolt_pitch']/math.sqrt(2) - d/2 - plate['motor_hole']/2
        rows.append(dict(frame=name, frame_ref=plate['frame_ref'], plate_ref='motor-plate-nema-'+name[4:],
                         face_side_mm=frame['side'], bolt_pitch_mm=frame['bolt_pitch'],
                         pilot_diameter_mm=frame['pilot_dia'], plate_bore_mm=plate['pilot_bore'],
                         plate_bolt_hole_diameter_mm=plate['motor_hole'],
                         nominal_face_margin_mm=(frame['side']-d)/2,
                         body_to_bolt_hole_web_mm=web,
                         body_passes_plate_bore_nominal=d<=plate['pilot_bore'],
                         centered_face_envelope_fits_nominal=d<=frame['side'],
                         direct_mount='unavailable: actuator has no mating face, pilot or fastener features',
                         adapter_status='candidate' if d<=frame['side'] and web>0 else 'larger/offset adapter required',
                         load_status='unknown', tolerance_status='unknown',
                         catalogue_gaps=plate.get('gaps', []), model_deviations=frame.get('frame_note',''),
                         source=frame['source']))
    return dict(schema='polari.actuator-mount-screen.v1', source_plan_name=plan['name'],
                source_sha256=hashlib.sha256(json.dumps(plan,sort_keys=True).encode()).hexdigest(),
                scope='Nominal coaxial circular housing screening only; excludes leads, terminals, fastener heads and tools',
                envelope=dict(housing_diameter_mm=d,housing_length_mm=1000*(h['z1']-h['z0']),
                              housing_wall_mm=1000*(h['r1']-h['r0']),
                              plunger_diameter_mm=2000*design['plunger_r_m'],stroke_mm=1000*design['stroke_m']),
                output_joint=dict(kind='prismatic',axis=[0,0,1],stroke_mm=1000*design['stroke_m']),
                certified=False, candidates=rows)


def upper_limit_check(demand_max, allowable_min, evidence_applicable=False):
    """Corner bounds are caller supplied; never substitute uncertainty for tolerance.
    Values must be in the same canonical unit. Typical/assumed data cannot prove a pass.
    """
    if demand_max is None or allowable_min is None:
        return dict(status='unknown',margin=None,reason='missing demand or allowable')
    if not all(math.isfinite(x) for x in (demand_max, allowable_min)):
        raise ValueError('finite limits required')
    margin=allowable_min-demand_max
    if not evidence_applicable:
        return dict(status='unknown',margin=margin,reason='condition or evidence applicability not established')
    return dict(status='pass' if margin>=0 else 'fail',margin=margin,reason='applicable bounded comparison only')
