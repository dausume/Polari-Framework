"""
@module gears.custom.tooth_profile

The thickness of one tooth against radius, GENERATED from the gear math object (mathshapes.custom.gear_geometry), in the
shape gears.custom.gear_strength rates: {'tip_radius_mm', 'r_t_mm': [[radius mm, arc thickness mm], ...]}. The same
math that draws a gear rates it, so a gear that exists only as tooth count, module, shift and pressure angle can be
checked like one measured from a drawing.

External gear: the outline of one tooth, thickness = arc between its two flanks. Internal (ring) gear: the outline is
the OPENING, so a tooth is what is left of the pitch between two spaces. Root fillet: the generated one of a rounded rack
(root_fillet_coeff, 0.38 = the standard basic rack) for external gears; the ring's root is drawn plain.

@consumers mech_gearbox.custom.gearbox, gears.gears_selftest
"""
import math

ROOT_FILLET = 0.38     # ISO 53 basic rack, as mathshapes.custom.gear_root states it
STEPS = 14             # radii sampled between root and tip


def math_object(teeth, module_mm, shift=0.0, internal=False, pressure_angle_deg=20.0, rim_mm=None, addendum_coeff=None):
    """(gear math object, None) or (None, why)"""
    from mathshapes.custom.gear_geometry import gear_coherence
    p = dict(teeth=int(teeth), module=float(module_mm), pressure_angle_deg=pressure_angle_deg, profile_shift=shift,
             face_width=1.0, center=[0, 0, 0], axis='z')
    if internal:
        p.update(kind='internal', rim_thickness=rim_mm if rim_mm else 2.0 * module_mm)
        if addendum_coeff is not None:
            p['addendum_coeff'] = float(addendum_coeff)
    else:
        p.update(root_fillet_coeff=ROOT_FILLET)
    obj = gear_coherence(p)
    if not obj.get('ok', True) or obj.get('refusals'):
        return None, '; '.join(str(r) for r in obj.get('refusals') or [obj.get('refusal')])
    return obj.get('object', obj), None


def generated(teeth, module_mm, shift=0.0, internal=False, pressure_angle_deg=20.0, addendum_coeff=None):
    """(profile dict, None) or (None, why)"""
    from mathshapes.custom.gear_geometry import gear_profile
    obj, why = math_object(teeth, module_mm, shift, internal, pressure_angle_deg, addendum_coeff=addendum_coeff)
    if obj is None:
        return None, why
    z = obj['z']
    pts = [(math.hypot(x, y), math.atan2(y, x)) for x, y in gear_profile(obj, flank_samples=24)]
    pitch = 2 * math.pi / z
    lobe = sorted((r, abs(a)) for r, a in pts if abs(a) <= pitch / 2 + 1e-12)   # the lobe centred on angle 0
    lo, hi = (obj['r_a'], obj['r_f']) if internal else (obj['r_f'], obj['r_a'])
    out = []
    for k in range(STEPS):
        r = lo + (hi - lo) * (k + 0.5) / STEPS
        half = _half_angle(lobe, r)
        if half is None:
            continue
        t = r * (pitch - 2 * half) if internal else r * 2 * half
        if t > 0:
            out.append([round(r, 5), round(t, 5)])
    if len(out) < 3:
        return None, 'no tooth outline between root and tip'
    return dict(tip_radius_mm=obj['r_a'], root_radius_mm=obj['r_f'], r_t_mm=out, generated=True,
                basis='generated involute, shift %.3g, pressure angle %.3g deg%s' % (
                    shift, pressure_angle_deg, '' if internal else ', rounded-rack root %.2f m' % ROOT_FILLET)), None


def _half_angle(lobe, r):
    """half the angle the lobe spans at radius r: the widest outline point at that radius, interpolated"""
    best = None
    for (r0, a0), (r1, a1) in zip(lobe, lobe[1:]):
        if r0 <= r <= r1 and r1 > r0:
            a = a0 + (a1 - a0) * (r - r0) / (r1 - r0)
            best = a if best is None else max(best, a)
    return best
