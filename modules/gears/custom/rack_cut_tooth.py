"""
@module gears.custom.rack_cut_tooth

An external involute tooth AS A RACK CUTS IT, undercut included. The gear math object (mathshapes.custom.gear_geometry)
refuses a gear whose flank would be undercut and names the shift that clears it; published hardware is often cut that
way all the same (the YHorizon-JM2 gears are 14, 15 and 16 teeth at zero shift), and such a gear runs: the rack that cut
it removed everything any external mate of the same addendum can reach. This module draws what is left.

The cutter is the basic rack: straight flank at the pressure angle, tip rounded with radius rho, tip at the dedendum.
Rolled on the gear's pitch circle, each part of it leaves one curve, and a point at radius r belongs to the tooth when it
lies inside all of them:

  flank at depth d below the rolling line     r^2 = (rp - d)^2 + (d cot a)^2
                                              space angle = t / rp + atan2(d cot a, rp - d),  t = h(d) - d cot a,
                                              h(d) = pi m / 4 - x m tan a - d tan a   (half width of the cutter there)
      d < rp sin^2 a   the involute
      d > rp sin^2 a   its second branch past the base circle: this is the UNDERCUT, the flank cutting back in
  tip round, centre (e, -b), contact along the line from the pitch point through the centre, s in [0, b cot a]
                                              point = (s + rho s / L, -(b + rho b / L)) from the pitch point, L = hyp(s, b)
      b = (dedendum - x) m - rho,  e = pi m / 4 - dedendum m tan a - rho (1 - sin a) / cos a
  tip line                                    the root circle

The tooth's half angle at r is pi / z minus the largest space angle of any curve there. The form radius is where the
clean involute starts; under it the mate finds no involute to work on (contact is lost there, it does not jam).

Cross-checked in mech_gearbox_selftest against pygears (the sharp-tipped rack, rho = 0) and against the measured YHorizon-JM2
drawings. Not modelled: a pinion-shaped cutter (cuts less undercut than a rack), protuberance, backlash allowance.

@consumers mech_gearbox.custom.gear_generator, mech_gearbox.custom.gearbox, mech_gearbox.mech_gearbox_selftest
"""
import math

N_CURVE = 240      # points sampled along each cut curve
N_FLANK = 40       # radii the finished flank is given at


def tooth(teeth, module_mm, shift=0.0, pressure_angle_deg=20.0, addendum_coeff=1.0, dedendum_coeff=1.25,
          tip_round_coeff=0.38, fit_clearance_mm=0.0):
    """(dict, None) or (None, why). dict: radii, flank [[r, half angle of the tooth at r]] from root to tip, form
    radius, and what the undercut removed"""
    z, m, x, a = int(teeth), float(module_mm), float(shift), math.radians(float(pressure_angle_deg))
    if z < 3 or m <= 0 or not 0 < a < math.pi / 4:
        return None, 'needs 3 or more teeth, a positive module and a pressure angle between 0 and 45 degrees'
    rp, c = z * m / 2.0, float(fit_clearance_mm or 0.0)
    rb = rp * math.cos(a)
    ra, rf = rp + (addendum_coeff + x) * m - c, rp - (dedendum_coeff - x) * m - c
    if rf <= 0:
        return None, 'the root circle vanishes: more teeth or more shift'
    rho_max = (math.pi / 4 - dedendum_coeff * math.tan(a)) * m * math.cos(a) / (1 - math.sin(a))
    if rho_max < 0:
        return None, 'the cutter comes to a point before its tip at this dedendum and pressure angle'
    rho = min(float(tip_round_coeff) * m, rho_max)
    b = (dedendum_coeff - x) * m - rho                      # depth of the round's centre under the rolling line
    if b <= 0:
        return None, 'profile shift %g lifts the cutter tip above the pitch circle' % x
    e = math.pi * m / 4 - dedendum_coeff * m * math.tan(a) - rho * (1 - math.sin(a)) / math.cos(a)
    grow = c / math.cos(a)                                  # a flank stepped back by c widens the space by this
    cot = 1.0 / math.tan(a)

    def flank(d):
        t = math.pi * m / 4 - x * m * math.tan(a) - d * math.tan(a) + grow - d * cot
        return math.hypot(rp - d, d * cot), t / rp + math.atan2(d * cot, rp - d)

    def fillet(s):
        ell = math.hypot(s, b)
        return (math.hypot(rp - b - rho * b / ell, s + rho * s / ell),
                (e + grow - s) / rp + math.atan2(s + rho * s / ell, rp - b - rho * b / ell))

    d_tip = rp * math.sin(a) ** 2 - math.sin(a) * math.sqrt(max(ra ** 2 - rb ** 2, 0.0))   # where the flank cuts r_a
    d_end = b + rho * math.sin(a)                                                          # where the round begins
    d_base = rp * math.sin(a) ** 2
    clean = [flank(d_tip + (min(d_end, d_base) - d_tip) * k / N_CURVE) for k in range(N_CURVE + 1)]
    back = [flank(d_base + (d_end - d_base) * k / N_CURVE) for k in range(N_CURVE + 1)] if d_end > d_base else []
    rnd = [fillet(b * cot * k / N_CURVE) for k in range(N_CURVE + 1)]
    r_lo = rf
    pitch = math.pi / z

    def space(curve, r):
        best = None
        for (r0, t0), (r1, t1) in zip(curve, curve[1:]):
            lo, hi = (r0, r1) if r0 <= r1 else (r1, r0)
            if lo <= r <= hi and hi > lo:
                t = t0 + (t1 - t0) * (r - r0) / (r1 - r0)
                best = t if best is None else max(best, t)
        return best

    def half(r):
        cuts = [v for v in (space(clean, r), space(back, r), space(rnd, r)) if v is not None]
        return pitch - max(cuts) if cuts else None

    # the form radius: the lowest radius at which the clean involute is still the boundary
    r_form = clean[-1][0]
    if back:
        lo, hi = clean[-1][0], ra
        if (space(clean, hi) or 0) >= max(space(back, hi) or -9, space(rnd, hi) or -9):
            for _ in range(60):
                mid = (lo + hi) / 2
                other = max(v for v in (space(back, mid), space(rnd, mid), -9.0) if v is not None)
                if (space(clean, mid) or -9.0) >= other - 1e-12:
                    hi = mid
                else:
                    lo = mid
            r_form = hi
        else:
            return None, 'the undercut reaches the tip: no involute is left on %d teeth at shift %g' % (z, x)
    out = []
    for k in range(N_FLANK + 1):
        u = k / N_FLANK
        r = r_lo + (ra - r_lo) * (1 - math.cos(u * math.pi / 2)) if k < N_FLANK else ra    # closer together at the root
        h = half(min(max(r, r_lo + 1e-9), ra - 1e-12))
        if h is not None:
            out.append([r, h])
    if len(out) < 4:
        return None, 'no tooth outline between root and tip'
    if min(h for _r, h in out) <= 0:
        return None, ('the tooth tip sharpens to nothing: less shift or a shorter addendum' if out[-1][1] <= 0 else
                      'the undercut cuts the tooth through: more teeth or more shift')
    low = [p for p in out if p[0] <= r_form] or out[:1]      # the neck: the thinnest section under the involute
    neck = min(low, key=lambda p: p[0] * p[1])
    at_form = half(r_form) or 0.0
    undercut = bool(back) and r_form > rb + 1e-9
    return dict(z=z, m=m, alpha=a, shift=x, r_p=rp, r_b=rb, r_a=ra, r_f=rf, rho=rho, flank=out, form_radius=r_form,
                undercut=undercut, undercut_free_from_teeth=2.0 * (dedendum_coeff - x - (rho / m) * (1 - math.sin(a)))
                / math.sin(a) ** 2,
                neck_radius=neck[0], neck_thickness=2 * neck[0] * neck[1], thickness_at_form=2 * r_form * at_form,
                thickness_at_pitch=2 * rp * (half(rp) or 0.0), tip_land=2 * ra * out[-1][1],
                involute_lost_mm=max(r_form - max(rb, rf), 0.0) if undercut else 0.0), None


def outline(t, center=(0.0, 0.0), rotation_deg=0.0, root_arc=3, tip_arc=2):
    """the closed outline of the whole gear, a tooth centred on rotation_deg, counter-clockwise"""
    z, rot, pts = t['z'], math.radians(rotation_deg), []
    fl = t['flank']
    for i in range(z):
        mid = rot + 2 * math.pi * i / z
        gap = math.pi / z - fl[0][1]                 # half the root land's angle
        for k in range(root_arc):                    # root land before the tooth
            ang = mid - math.pi / z + gap * k / max(root_arc, 1)
            pts.append((t['r_f'], ang))
        pts += [(r, mid - h) for r, h in fl]
        for k in range(1, tip_arc):
            pts.append((t['r_a'], mid - fl[-1][1] + 2 * fl[-1][1] * k / tip_arc))
        pts += [(r, mid + h) for r, h in reversed(fl)]
        for k in range(1, root_arc):
            pts.append((t['r_f'], mid + fl[0][1] + gap * k / max(root_arc, 1)))
    return [[center[0] + r * math.cos(ang), center[1] + r * math.sin(ang)] for r, ang in pts]


def generated(teeth, module_mm, shift=0.0, pressure_angle_deg=20.0, steps=14, **kw):
    """(the tooth as gears.custom.gear_strength rates it, None) or (None, why)"""
    t, why = tooth(teeth, module_mm, shift, pressure_angle_deg, **kw)
    if t is None:
        return None, why
    fl, out = t['flank'], []
    for k in range(steps):
        r = t['r_f'] + (t['r_a'] - t['r_f']) * (k + 0.5) / steps
        for (r0, h0), (r1, h1) in zip(fl, fl[1:]):
            if r0 <= r <= r1 and r1 > r0:
                out.append([round(r, 5), round(2 * r * (h0 + (h1 - h0) * (r - r0) / (r1 - r0)), 5)])
                break
    return dict(tip_radius_mm=t['r_a'], root_radius_mm=t['r_f'], r_t_mm=out, generated=True,
                undercut=t['undercut'], form_radius_mm=round(t['form_radius'], 5),
                basis='rack-cut involute%s, shift %.3g, pressure angle %.3g deg, cutter tip round %.2f m' % (
                    ' with its undercut' if t['undercut'] else '', t['shift'], pressure_angle_deg, t['rho'] / t['m'])), None
