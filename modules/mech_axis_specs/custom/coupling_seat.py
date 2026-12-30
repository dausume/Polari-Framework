"""A three-ball, three-groove seat (Maxwell kinematic coupling) held shut by a preload, under what it carries.

The tool side holds three balls on a circle; the arm side holds three V-grooves running radially. Each ball touches
its groove on two flanks: six contacts, six equations, one answer. Frictionless (the low side for holding, and what
the repeatability of the seat rests on). Given the preload and the loads, the six contact forces follow; a contact
whose force would be negative lifts off and the seat no longer locates. The preload that just keeps every contact
shut is the least lock force the coupling needs; the contact pressure at the heaviest contact is checked against
first yield of the softer body through the shared Hertz functions (mech.custom.contact_forces).

Frame: z along the coupling's axis, from the arm side towards the tool; the preload presses the tool onto the arm
(-z on the tool); x through ball 1. Loads are forces on the tool, each at a point, in this frame.

Not modelled: friction at the contacts (hysteresis in where the seat settles), the stiffness of the plates and the
lock, the balls' fit in their seats, wear, shock beyond the acceleration factor given.
"""
import json
import math

G0 = 9.80665


def _j(v):
    return json.loads(v) if isinstance(v, str) and v.strip() else v


def _f(v):
    return None if v in (None, '') else float(v)


def _prop(manager, ref, key, condition=''):
    try:
        from composition.custom.data_refs import material_prop
        return material_prop(manager, ref, key, condition or '')
    except Exception:  # noqa: BLE001
        return None, ''


def contacts(ball_circle_m, half_angle_rad, balls=3):
    """the six contacts: (point, unit normal pushing on the tool) with the balls evenly round the circle and the
    grooves radial. A flank's normal lies in the plane of the axis and the tangent, at the half-angle from the tangent"""
    out = []
    for i in range(balls):
        phi = 2.0 * math.pi * i / balls
        er, et = (math.cos(phi), math.sin(phi), 0.0), (-math.sin(phi), math.cos(phi), 0.0)
        p = tuple(0.5 * ball_circle_m * c for c in er)
        for sgn in (1.0, -1.0):
            n = tuple(sgn * math.cos(half_angle_rad) * et[k] + (math.sin(half_angle_rad) if k == 2 else 0.0)
                      for k in range(3))
            out.append((p, n))
    return out


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _solve(A, b):
    """Gauss elimination with pivoting; None when the six contacts do not locate the tool"""
    n = len(b)
    M = [list(A[i]) + [b[i]] for i in range(n)]
    for c in range(n):
        piv = max(range(c, n), key=lambda r: abs(M[r][c]))
        if abs(M[piv][c]) < 1e-12:
            return None
        M[c], M[piv] = M[piv], M[c]
        for r in range(n):
            if r != c:
                f = M[r][c] / M[c][c]
                M[r] = [x - f * y for x, y in zip(M[r], M[c])]
    return [M[i][n] / M[i][i] for i in range(n)]


def contact_forces(cs, force, moment):
    """the six normal forces that balance a force and a moment (about the origin) on the tool; None if singular"""
    A = [[n[k] for _p, n in cs] for k in range(3)] + [[_cross(p, n)[k] for p, n in cs] for k in range(3)]
    return _solve(A, [-force[0], -force[1], -force[2], -moment[0], -moment[1], -moment[2]])


def _wrench(loads):
    F, M = [0.0, 0.0, 0.0], [0.0, 0.0, 0.0]
    for ld in loads:
        f, at = ld['force_n'], ld.get('at_m') or (0.0, 0.0, 0.0)
        m = _cross(at, f)
        for k in range(3):
            F[k] += f[k]
            M[k] += m[k] + (ld.get('moment_nm') or (0.0, 0.0, 0.0))[k]
    return F, M


def _directions(steps):
    """directions over the whole sphere, the six axes among them"""
    out = [(1.0, 0, 0), (-1.0, 0, 0), (0, 1.0, 0), (0, -1.0, 0), (0, 0, 1.0), (0, 0, -1.0)]
    for i in range(1, steps):
        th = math.pi * i / steps
        for j in range(2 * steps):
            ph = math.pi * j / steps
            out.append((math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), math.cos(th)))
    return out


def seat(ball_circle_m, ball_d_m, half_angle_rad, preload_n, loads, balls=3):
    """the six contact forces under a preload and the loads -> dict(forces_n, least_n, lifts_off, preload_needed_n)"""
    cs = contacts(ball_circle_m, half_angle_rad, balls)
    unit = contact_forces(cs, (0.0, 0.0, -1.0), (0.0, 0.0, 0.0))
    F, M = _wrench(loads)
    load = contact_forces(cs, F, M)
    if unit is None or load is None:
        return None
    need = max([0.0] + [-l_ / u for l_, u in zip(load, unit) if u > 1e-12])
    tot = [l_ + (preload_n or 0.0) * u for l_, u in zip(load, unit)]
    return dict(forces_n=tot, least_n=min(tot), most_n=max(tot), lifts_off=min(tot) < -1e-9, preload_needed_n=need,
                per_unit_preload=unit[0])


def coupling_seat(manager=None, ball_circle_mm='', ball_d_mm='', groove_half_angle_deg='', preload_n='',
                  carried_json='', extra_loads_json='', acceleration_g='', directions='', ball_material='',
                  groove_material='', yield_onset_factor='', groove_pin_d_mm='', ball_condition='', groove_condition='',
                  **_):
    """analysis mas-coupling-seat: a three-ball seat under everything it carries, in every direction the arm may
    hold it. carried_json: [{what, mass_kg, com_m [x, y, z]}] in the coupling's frame. extra_loads_json:
    [{what, force_n [x, y, z], at_m, moment_nm}] (a driver's reaction torque, a wire's pull). acceleration_g: how
    many g the carried masses are taken at (1 = standing still; more for a move). preload_n blank: only the
    preload needed is answered. groove_pin_d_mm: each groove is two round pins of this diameter (the contact is then
    a ball on a pin, not on a flat flank; groove_material is the pins')."""
    need = dict(ball_circle_mm=_f(ball_circle_mm), ball_d_mm=_f(ball_d_mm), groove_half_angle_deg=_f(groove_half_angle_deg))
    missing = sorted(k for k, v in need.items() if not v)
    if missing:
        return dict(ok=False, status=422, error='the seat needs %s' % missing)
    carried, extra = _j(carried_json) or [], _j(extra_loads_json) or []
    if not carried and not extra:
        return dict(ok=False, status=422, error='nothing carried and no load: nothing to check')
    bad = [c.get('what') for c in carried if c.get('mass_kg') is None or c.get('com_m') is None]
    if bad:
        return dict(ok=False, status=422, error='carried without a mass or a mass centre: %s' % bad)
    acc = _f(acceleration_g)
    if acc is None:
        return dict(ok=False, status=422, error='acceleration_g not stated: 1 for standing still, more for a move')
    steps = int(_f(directions) or 0)
    if steps < 2:
        return dict(ok=False, status=422, error='directions not stated: steps over the half circle the load '
                                                 'direction is swept in (at least 2)')
    P = _f(preload_n)
    rc, rb, h = need['ball_circle_mm'] / 1000.0, need['ball_d_mm'] / 2000.0, math.radians(need['groove_half_angle_deg'])
    worst, heavy = None, None
    for d in _directions(steps):
        loads = [dict(force_n=tuple(c['mass_kg'] * G0 * acc * x for x in d), at_m=c['com_m']) for c in carried] + extra
        s = seat(rc, 2 * rb, h, P, loads)
        if s is None:
            return dict(ok=False, status=422, error='the six contacts do not locate the tool (half angle 0 or 90?)')
        if worst is None or s['preload_needed_n'] > worst[1]['preload_needed_n']:
            worst = (d, s)
        if heavy is None or s['most_n'] > heavy[1]['most_n']:
            heavy = (d, s)
    out = dict(ok=True, preload_needed_n=worst[1]['preload_needed_n'],
               worst_direction=[round(x, 4) for x in worst[0]], acceleration_g=acc,
               contact_force_per_unit_preload=worst[1]['per_unit_preload'],
               carried_kg=sum(c['mass_kg'] for c in carried), preload_n=P,
               basis='six frictionless contacts of three balls in three radial V-grooves; the carried masses taken '
                     'at %g g in %d directions over the whole sphere; preload_needed_n is the least that keeps '
                     'every contact shut in the worst of them' % (acc, len(_directions(steps))),
               not_modelled=['friction at the contacts', 'stiffness of the plates and the lock',
                             'wear and fretting', 'shock beyond the acceleration factor'])
    if P is None:
        out.update(status='preload-not-stated', holds=None)
        return out
    out.update(holds=not worst[1]['lifts_off'], preload_margin=(P / worst[1]['preload_needed_n']
                                                               if worst[1]['preload_needed_n'] > 0 else None),
               heaviest_contact_n=heavy[1]['most_n'])
    c = contact_at(manager, heavy[1]['most_n'], rb, _f(groove_pin_d_mm), (ball_material, ball_condition),
                   (groove_material, groove_condition), _f(yield_onset_factor))
    if c.get('why'):
        out.update(status='holds' if out['holds'] else 'lifts-off', contact='unknown', contact_why=c['why'])
        return out
    out.update(contact=c, status='lifts-off' if not out['holds'] else 'holds' if c['margin'] >= 1.0 else 'contact-yields')
    return out


def body_limit(manager, ref, condition, k):
    """the peak contact pressure one body takes, MPa, and by which rule: the highest pressure at which no dent was
    measured, when the material states one; else first yield, k x its yield strength -> dict | dict(why)"""
    free, src = _prop(manager, ref, 'dent_free_mpa', condition)
    y, ysrc = _prop(manager, ref, 'yield_mpa', condition)
    dent, _s = _prop(manager, ref, 'dent_limit_mpa', condition)
    what = '%s%s' % (ref, ' (%s)' % condition if condition else '')
    y = y if y and y > 0 else None
    out = dict(body=what, dent_limit_mpa=dent, first_yield_mpa=None if None in (y, k) else k * y)
    if free is not None:
        return dict(out, limit_mpa=free, rule='no dent measured up to this', source=src)
    if out['first_yield_mpa'] is not None:
        return dict(out, limit_mpa=out['first_yield_mpa'], rule='first yield, %g x its yield strength' % k, source=ysrc)
    return dict(out, why='nothing states how hard %s may be pressed' % (what or 'a body with no material named'))


def contact_at(manager, force_n, ball_r_m, pin_d_mm, ball, groove, k):
    """one ball pressed on a flat flank or on a pin across it, each body judged by its own limit"""
    from mech.custom.contact_forces import hertz_point, combined_modulus
    P = {(n, key): _prop(manager, ref, key, cond)[0] for n, (ref, cond) in (('ball', ball), ('groove', groove))
         for key in ('youngs_modulus_gpa', 'poisson_ratio')}
    gaps = ['%s %s' % (n, key.replace('_', ' ')) for (n, key), v in P.items() if v is None]
    L = [body_limit(manager, ref, cond, k) for ref, cond in (ball, groove)]
    gaps += [b['why'] for b in L if b.get('why')]
    if any(v is None for v in P.values()):
        return dict(why='not stated: %s' % '; '.join(gaps))
    E1, n1 = P['ball', 'youngs_modulus_gpa'] * 1e9, P['ball', 'poisson_ratio']
    E2, n2 = P['groove', 'youngs_modulus_gpa'] * 1e9, P['groove', 'poisson_ratio']
    if pin_d_mm:
        hp = hertz_ball_on_pin(force_n, ball_r_m, pin_d_mm / 2000.0, combined_modulus(E1, n1, E2, n2)['E_star_pa'])
        hz = dict(status='evaluated', peak_pressure_pa=hp['peak_pressure_pa'], approach_m=hp['approach_m'],
                  contact_radius_m=(hp['half_axes_m'][0] * hp['half_axes_m'][1]) ** 0.5)
    else:
        hz = hertz_point(force_n, ball_r_m, E1, n1, E2, n2)
    if hz.get('status') != 'evaluated':
        return dict(why=str(hz.get('why')))
    peak = hz['peak_pressure_pa'] / 1e6
    if any(b.get('why') for b in L):
        return dict(why='not stated: %s' % '; '.join(gaps), peak_pressure_mpa=peak, bodies=L)
    low = min(L, key=lambda b: b['limit_mpa'])
    dents = [b['dent_limit_mpa'] for b in L]
    deep = 0.48 * hz['contact_radius_m'] * 1000.0
    case = [d for d in (_prop(manager, ref, 'case_depth_mm', cond)[0] for ref, cond in (ball, groove)) if d is not None]
    return dict(peak_pressure_mpa=peak, limit_mpa=low['limit_mpa'], margin=low['limit_mpa'] / peak,
                judged_by='%s: %s' % (low['body'], low['rule']), bodies=L,
                margin_to_bearing_dent=None if None in dents else min(dents) / peak,
                contact_radius_mm=hz['contact_radius_m'] * 1000.0, approach_um=hz['approach_m'] * 1e6,
                worst_shear_depth_mm=deep, hard_skin_over_that_depth=min(case) / deep if case else None,
                basis='Hertz ball on %s at the heaviest contact; each body by its own limit, the lower one counts '
                      '(a point contact\'s factors; an ellipse\'s are within a few percent of them); the shear under a '
                      'round contact is greatest 0.48 contact radii down' % (
                          'a %g mm pin' % pin_d_mm if pin_d_mm else 'a flat flank'))


def seat_materials(manager=None, pairs='', ball_d_mm='', groove_pin_d_mm='', least_margin='', **seat):
    """analysis mas-coupling-seat-materials: the same seat in several materials and sizes. pairs: [[ball, condition,
    pin, condition], ...]; none = every body tagged hard-contact-candidate (mech_fasteners) with itself. ball_d_mm and
    groove_pin_d_mm: lists. The other inputs are those of mas-coupling-seat."""
    def many(v):
        v = _j(v)
        return [] if v in (None, '') else [float(x) for x in (v if isinstance(v, list) else [v])]
    P = _j(pairs)
    if not P:
        try:
            from mech_fasteners.custom.hard_materials import SEAT_CANDIDATES
        except ImportError:
            return dict(ok=False, refusal='no pairs given, and the module that lists hard bodies (mech_fasteners) is absent')
        P = [[a, c, a, c] for a, c in SEAT_CANDIDATES]
    balls, pins = many(ball_d_mm), many(groove_pin_d_mm)
    if not balls or not pins:
        return dict(ok=False, refusal='ball_d_mm and groove_pin_d_mm not stated (one number or a list)')
    want = _f(least_margin) or 1.0
    out, first = [], None
    for pr in P:
        if len(pr) != 4:
            return dict(ok=False, refusal='a pair is [ball, its condition, pin, its condition], not %r' % (pr,))
        for b in balls:
            for q in pins:
                r = coupling_seat(manager, ball_d_mm=b, groove_pin_d_mm=q, ball_material=pr[0], ball_condition=pr[1],
                                  groove_material=pr[2], groove_condition=pr[3], **seat)
                if not r.get('ok'):
                    return r
                first = first or r
                c = r.get('contact') if isinstance(r.get('contact'), dict) else {}
                out.append(dict(ball=pr[0], ball_condition=pr[1], pin=pr[2], pin_condition=pr[3], ball_d_mm=b, pin_d_mm=q,
                                status=r['status'] if c else 'unknown', peak_pressure_mpa=c.get('peak_pressure_mpa'),
                                margin=c.get('margin'), margin_to_bearing_dent=c.get('margin_to_bearing_dent'),
                                judged_by=c.get('judged_by') or r.get('contact_why'),
                                enough=None if c.get('margin') is None else bool(r['holds']) and c['margin'] >= want))
    best = [r for r in out if r['enough']]
    return dict(ok=True, least_margin=want, preload_n=first.get('preload_n'), heaviest_contact_n=first.get('heaviest_contact_n'),
                rows=out, enough=len(best), unknown=sum(r['enough'] is None for r in out),
                basis='MODEL: mas-coupling-seat for each pair and size; a body with no stated limit is unknown, not passed')


def _elliptic(m):
    """complete elliptic integrals K(m), E(m), m = e squared, by the arithmetic-geometric mean"""
    a, b, c, s, n = 1.0, math.sqrt(1.0 - m), math.sqrt(m), 0.5 * m, 0.5
    while abs(c) > 1e-15:
        a, b, c = 0.5 * (a + b), math.sqrt(a * b), 0.5 * (a - b)
        n *= 2.0
        s += n * c * c
    K = math.pi / (2.0 * a)
    return K, K * (1.0 - s)


def hertz_ball_on_pin(force_n, ball_r_m, pin_r_m, e_star_pa):
    """a ball pressed on a round pin lying across it: an elliptical Hertz contact (Johnson, Contact Mechanics,
    1985, section 4.2(d)). Relative curvatures A = 1 / (2 R) along the pin and B = 1 / (2 R) + 1 / (2 r) across it;
    the ellipse's eccentricity e from B / A = ((a/b)^2 E(e) - K(e)) / (K(e) - E(e)); the long half axis
    a = (3 F (K - E) / (2 pi A E* e^2))^(1/3); peak pressure 3 F / (2 pi a b); approach (p0 / E*) b K.
    -> dict(peak_pressure_pa, half_axes_m (a, b), approach_m)"""
    A, B = 0.5 / ball_r_m, 0.5 / ball_r_m + 0.5 / pin_r_m
    lo, hi = 1e-9, 1.0 - 1e-12

    def ratio(m):
        K, E = _elliptic(m)
        return (E / (1.0 - m) - K) / (K - E)
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if ratio(mid) < B / A:
            lo = mid
        else:
            hi = mid
    m = 0.5 * (lo + hi)
    K, E = _elliptic(m)
    a = (3.0 * force_n * (K - E) / (2.0 * math.pi * A * e_star_pa * m)) ** (1.0 / 3.0)
    b = a * math.sqrt(1.0 - m)
    p0 = 3.0 * force_n / (2.0 * math.pi * a * b)
    return dict(peak_pressure_pa=p0, half_axes_m=(a, b), approach_m=p0 / e_star_pa * b * K)


def ramp_lock(torque_nm, ramp_radius_m, ramp_angle_rad, mu):
    """a twist lock: a pin or roller driven up a helical ramp (wedge plate) by a torque. Force balance on a wedge
    with friction: axial force = torque / (radius x tan(ramp angle + friction angle)); it stays shut with the
    torque taken away when the ramp angle is under the friction angle (tan(angle) < mu); the torque to open it
    then is axial force x radius x tan(friction angle - ramp angle)."""
    phi = math.atan(mu)
    axial = torque_nm / (ramp_radius_m * math.tan(ramp_angle_rad + phi))
    holds = math.tan(ramp_angle_rad) < mu
    return dict(axial_n=axial, holds_without_torque=holds,
                self_lock_margin=mu / math.tan(ramp_angle_rad) if ramp_angle_rad > 0 else None,
                release_torque_nm=axial * ramp_radius_m * math.tan(phi - ramp_angle_rad) if holds else 0.0,
                share_lost_to_friction=1.0 - math.tan(ramp_angle_rad) / math.tan(ramp_angle_rad + phi))


def coupling_ramp_lock(manager=None, lock_torque_nm='', ramp_radius_mm='', ramp_angle_deg='', friction='',
                       preload_needed_n='', **_):
    """analysis mas-coupling-ramp-lock: what a twist lock presses a seat shut with, whether it stays shut without
    power, and (given the preload a seat needs, from mas-coupling-seat) its margin. friction: the coefficient of
    the ramp pair, STATED by the caller from a material row or a test; a lubricated and a dry value give the two
    ends (low friction: more force, less self-locking)."""
    need = dict(lock_torque_nm=_f(lock_torque_nm), ramp_radius_mm=_f(ramp_radius_mm),
                ramp_angle_deg=_f(ramp_angle_deg), friction=_f(friction))
    missing = sorted(k for k, v in need.items() if v is None)
    if missing:
        return dict(ok=False, status=422, error='not stated: %s' % missing)
    if not 0 < need['ramp_angle_deg'] < 90 or need['friction'] < 0:
        return dict(ok=False, status=422, error='ramp angle must lie between 0 and 90 degrees, friction at or above 0')
    r = ramp_lock(need['lock_torque_nm'], need['ramp_radius_mm'] / 1000.0, math.radians(need['ramp_angle_deg']),
                  need['friction'])
    want = _f(preload_needed_n)
    return dict(ok=True, **r, preload_needed_n=want, preload_margin=None if not want else r['axial_n'] / want,
                status='not-compared' if not want else 'holds' if r['axial_n'] >= want else 'too-weak',
                basis='force balance on a wedge with friction (as eq-mech-wedge-self-lock-margin); the lock\'s own '
                      'spring, the stiffness of the plates and wear of the ramp are not modelled')
