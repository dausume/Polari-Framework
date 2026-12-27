"""
@module gears.custom.gear_strength

Tooth bending, contact stress and friction loss of a ring-fixed planetary stage (arc mdu, mdu-2), from the MEASURED
tooth profile of each member (thickness against radius) rather than a form-factor table.

- bending: W. Lewis, "Investigation of the strength of gear teeth", Proc. Engineers' Club of Philadelphia 10 (1893):
  the tooth is a cantilever loaded at its tip, weakest where the inscribed constant-strength parabola touches it.
  That is the section with the largest 6 F l / (b t^2); it is searched along the profile, so no table is needed.
  The whole load on one tooth at its tip is conservative; the fillet stress concentration is NOT included.
- contact: line contact of two cylinders, p0 = sqrt(E* F / (pi L R)) (Wikipedia "Contact mechanics", CC BY-SA 4.0),
  at the pitch point. No open pitting limit was found: the pressure is reported without a margin.
- friction loss: N. E. Anderson and S. H. Loewenthal, NASA TP-1622 (1980), public domain: tooth sliding with the
  Benedict-Kelley coefficient f = 0.0127 log10(29.66 w / (F mu0 V_S V_T^2)), capped at 0.1 as the report does. Its
  mu0 is in 1e-3 N s/m2 (cP): only that reproduces the report's worked example (0.0279). Sliding only: rolling,
  windage, churning and bearing losses are left out, so the efficiency is an UPPER bound.
- stage efficiency: Actuators 2026, 15(7):396 (CC BY 4.0) eq. 9: eta = (1 + eta0 r) / (1 + r), r = Z_ring / Z_sun,
  eta0 = eta_sun-planet x eta_planet-ring. Backdriven (carrier in, sun out): (1 + r) / (1 + r / eta0), derived here
  from the same power flow.
Equal load on every planet is assumed; the case of one planet carrying everything is reported beside it.

@consumers motors.custom.spm_radial (drive unit card)
"""
import json
import math

C1_BK = 29.66      # NASA TP-1622 table II, SI
F_SLOPE = 0.0127   # eq. 2
F_CAP = 0.1        # the report's upper limit near the pitch point


def basis_row(manager, name):
    tables = (getattr(manager, 'objectTables', {}) or {}).get('GearRatingBasis', {}) if manager is not None else {}
    for r in (tables or {}).values():
        if getattr(r, 'name', None) == name:
            return dict(name=name, standing=r.standing, source=r.source, **json.loads(r.props_json))
    from gears.gear_rating_seed import SEED_GEAR_RATING_BASES
    r = next((x for x in SEED_GEAR_RATING_BASES if x['name'] == name), None)
    return dict(name=name, standing=r['standing'], source=r['source'], **json.loads(r['props_json'])) if r else None


def lewis(profile, r_tip_mm, r_pitch_mm, force_n, face_mm, internal=False):
    """peak root bending stress (MPa) of a tooth loaded at its tip; profile = [[radius mm, arc thickness mm], ...].
    Only the root side of the pitch circle is searched: near a pointed tip the thickness goes to zero with the lever, and
    the ratio there says nothing about the root"""
    best = None
    for r, t in profile:
        lever = (r - r_tip_mm) if internal else (r_tip_mm - r)
        if lever <= 0 or t <= 0 or (r < r_pitch_mm if internal else r > r_pitch_mm):
            continue
        chord = 2.0 * r * math.sin(t / (2.0 * r))
        s = 6.0 * force_n * lever / (face_mm * chord * chord)
        if best is None or s > best['stress_mpa']:
            best = dict(stress_mpa=s, at_radius_mm=r, thickness_mm=round(chord, 4), lever_mm=round(lever, 4))
    return best


def contact_pressure(fn_n, face_mm, r1_mm, r2_mm, e1, nu1, e2, nu2, internal=False):
    """peak line-contact pressure (MPa); an internal mate's radius counts negative"""
    es = 1.0 / ((1 - nu1 ** 2) / e1 + (1 - nu2 ** 2) / e2)
    curv = 1.0 / r1_mm - 1.0 / r2_mm if internal else 1.0 / r1_mm + 1.0 / r2_mm
    return math.sqrt(es * fn_n / (math.pi * face_mm) * curv)


def friction(w_n, face_m, mu_cp, vs, vt):
    if vs <= 0 or vt <= 0 or w_n <= 0:
        return F_CAP
    x = C1_BK * w_n / (face_m * mu_cp * vs * vt * vt)
    return min(F_CAP, max(0.0, F_SLOPE * math.log10(x))) if x > 0 else F_CAP


def mesh_efficiency(z1, z2, m_mm, tip1_mm, tip2_mm, fn_n, face_mm, w1, mu_cp, internal=False, alpha_deg=20.0, n=400):
    """sliding efficiency of one mesh driven by gear 1 at w1 (rad/s, relative to the carrier)"""
    a = math.radians(alpha_deg)
    r1, r2 = m_mm * z1 / 2.0, m_mm * z2 / 2.0
    b1, b2 = r1 * math.cos(a), r2 * math.cos(a)
    pb = math.pi * m_mm * math.cos(a)
    recess = math.sqrt(tip1_mm ** 2 - b1 ** 2) - r1 * math.sin(a)
    q = math.sqrt(max(tip2_mm ** 2 - b2 ** 2, 0.0))
    approach = (r2 * math.sin(a) - q) if internal else (q - r2 * math.sin(a))
    approach = min(approach, r1 * math.sin(a))       # no contact below gear 1's base circle
    L = approach + recess
    eps = L / pb
    if approach <= 0 or recess <= 0 or eps < 1.0:
        return dict(ok=False, why='contact ratio %.2f: the teeth do not hand over' % eps, contact_ratio=round(eps, 3))
    w2 = w1 * z1 / z2
    loss = cap = 0.0
    dx = L / n
    for i in range(n):
        x = -approach + (i + 0.5) * dx
        s = x + approach
        pairs = 1 + sum(1 for k in (-2, -1, 1, 2) if 0 <= s + k * pb <= L)
        w = fn_n / pairs
        vs = abs(x) * 1e-3 * (w1 - w2 if internal else w1 + w2)
        rho1 = r1 * math.sin(a) + x
        rho2 = r2 * math.sin(a) + x if internal else r2 * math.sin(a) - x
        vt = (abs(rho1) * w1 + abs(rho2) * w2) * 1e-3
        loss += friction(w, face_mm * 1e-3, mu_cp, vs, vt) * w * vs * dx
        cap += F_CAP * w * vs * dx
    vb = b1 * 1e-3 * w1                              # speed along the line of action
    p_in = fn_n * vb * pb                            # work per base pitch, same units as the integrals
    return dict(ok=True, contact_ratio=round(eps, 3), eta=1.0 - loss / p_in, eta_at_cap=1.0 - cap / p_in)


def stage_check(stage, torque_sun_nm, w_sun, material, lube):
    """one ring-fixed planetary stage at a sun torque and speed -> stresses, margins, efficiency; missing tooth data
    is reported as unknown"""
    prof, face = stage.get('tooth_profiles') or {}, stage.get('face_width_mm')
    if not face or not all(prof.get(k) for k in ('sun', 'planet', 'ring')):
        return dict(status='unknown', why='face width or tooth profiles not held')
    zs, zp, zr, n, m = (stage['sun_teeth'], stage['planet_teeth'], stage['ring_teeth'], stage['planets'],
                        float(stage['module_mm']))
    a = math.radians(20.0)
    tip = {k: prof[k]['tip_radius_mm'] for k in prof}
    ft = torque_sun_nm * 1e3 / (m * zs / 2.0) / n
    fn = ft / math.cos(a)
    members = {}
    for k, z in (('sun', zs), ('planet', zp), ('ring', zr)):
        b = lewis(prof[k]['r_t_mm'], tip[k], m * z / 2.0, ft, face, internal=(k == 'ring'))
        lim = material.get('bending_fatigue_limit_mpa')
        members[k] = dict(bending_mpa=round(b['stress_mpa'], 1), at_radius_mm=b['at_radius_mm'],
                          thickness_mm=b['thickness_mm'],
                          margin=round(lim / b['stress_mpa'], 2) if lim else None,
                          margin_one_planet=round(lim / b['stress_mpa'] / n, 2) if lim else None)
    e, nu = material['e_mpa'], material['nu']
    rs, rp, rr = (m * z / 2.0 * math.sin(a) for z in (zs, zp, zr))
    contact = dict(sun_planet_mpa=round(contact_pressure(fn, face, rs, rp, e, nu, e, nu)),
                   planet_ring_mpa=round(contact_pressure(fn, face, rp, rr, e, nu, e, nu, internal=True)),
                   limit=None, basis='pitch point; no open pitting limit held')
    r = zr / zs
    w_rel = w_sun * r / (1.0 + r)                    # sun relative to the carrier
    sp = mesh_efficiency(zs, zp, m, tip['sun'], tip['planet'], fn, face, w_rel, lube['viscosity_cp'])
    pr = mesh_efficiency(zp, zr, m, tip['planet'], tip['ring'], fn, face, w_rel * zs / zp, lube['viscosity_cp'],
                         internal=True)
    out = dict(status='ok', sun_torque_nm=round(torque_sun_nm, 4), tangential_force_per_planet_n=round(ft, 2),
               face_width_mm=face, members=members, contact=contact, mesh=dict(sun_planet=sp, planet_ring=pr),
               weakest=min(members, key=lambda k: members[k]['margin'] or 1e9))
    if sp['ok'] and pr['ok']:
        def eta(e0):
            return (1.0 + e0 * r) / (1.0 + r)
        e0, ec = sp['eta'] * pr['eta'], sp['eta_at_cap'] * pr['eta_at_cap']
        out.update(efficiency=round(eta(e0), 4), efficiency_at_friction_cap=round(eta(ec), 4),
                   efficiency_backdriven=round((1.0 + r) / (1.0 + r / e0), 4))
    else:
        out.update(status='refused', why=sp.get('why') or pr.get('why'))
    return out
