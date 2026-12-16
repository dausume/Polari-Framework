"""
@module mech_axis_specs.custom.drive_size

mas-drive-size and mas-scale-study (arc mas-11, D-mas-19).

mas-drive-size: one lift route for one spec, every candidate motor x motors ganged on one shaft x distributed units
x gear ratio. Policy only; formulas are equation rows:
- each unit carries the worst-unit share of the mass (eq-mech-unit-share-mass) with its own counterweight when the
  route has one (middle of the unit's mass range);
- the route's transmission gives the drive radius (pulley pitch radius, or screw lead / 2 pi) and the mechanical
  advantage (rope / belt falls, lever) and any fixed reduction (a worm); its efficiency stages come from
  route_plan.chain_efficiency;
- torque needed at the motors: the lifted weight plus the moving mass x acceleration (counterweight included), and
  for a self-locking screw the torque to drive it down; it must stay under the ganged pull-out torque / SF;
- the pull-out curve is the catalogue's (commercial motor data, D-mbl-7); above its last point the torque is taken
  as none (unknown); the fastest safe rotor speed is solved on the curve, capped by the spec's speed;
- a route that cannot hold itself uses the same motors shorted as its passive limiter (D-mas-14): ganged braking
  peak / fall torque >= SF and terminal speed x SF <= the route's limiter speed, through the same ratio; a route
  with its own always-on limiter (eddy disc) is left to mas-limiter-check;
- belts, ropes and counterweight cords: strand tension per unit (mas-2b); their capacity is known only from our own
  tests (D-mas-20), so an option on an untested member is 'unknown', never 'derived-ok';
- screws are capped at 80 % of their whirling speed (root diameter, free length, material E and density); a route's
  geometric height limits refuse, its judged mass / duty envelope (D-mas-16) is only noted per option, since
  distributing the load is how a design gets past it;
- stroke = up + down (trapezoid) against the duty; rank 1 = meets the duty with the fewest motors, then the
  smallest motor, then the fastest.
"""
import json
import math
import types

from mech_axis_specs.custom.axis_derive import G, _all, _find, _g, _num, _rng, persist, put
from mech_axis_specs.custom.axis_equations import eq
from mech_axis_specs.custom.member_check import check_members, strand_tensions
from mech_axis_specs.custom.route_plan import chain_efficiency
from mech_axis_specs.objects.axis._shared import PROV, loads, slug


def _prop(manager, ref, key):
    try:
        from composition.custom.data_refs import material_prop
        return material_prop(manager, ref, key)
    except Exception:  # noqa: BLE001
        return None, ''

RATIOS = [1, 1.5, 2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 25, 30, 40, 50, 60, 80, 100]
GANG_DERATE = 0.9
SHARE = {1: 1.0, 2: 1.1, 3: 1.2, 4: 1.25, 6: 1.3, 8: 1.35}


def _curve(mot):
    try:
        pts = sorted((float(p['speed_rps']), float(p['torque_nm'])) for p in json.loads(_g(mot, 'torque_speed_json')
                                                                                         or '[]'))
    except (TypeError, ValueError, KeyError):
        return []
    return pts


def _max_rps(pts, need):
    """highest speed on the pull-out curve where the torque is still >= need (linear between points)."""
    if not pts or pts[0][1] < need:
        return 0.0
    best = pts[0][0]
    for (a, ta), (b, tb) in zip(pts, pts[1:]):
        if tb >= need:
            best = b
            continue
        if ta >= need > tb:
            best = a + (b - a) * (ta - need) / (ta - tb)
        break
    return best


def _motor_ok(mot):
    return all((_num(_g(mot, k)) or 0) > 0 for k in ('holding_torque_nm', 'rated_current_a', 'phase_resistance_ohm',
                                                    'phase_inductance_mh', 'phases', 'step_angle_deg')) \
        and len(_curve(mot)) >= 2


def _no_magnet(mot):
    """a reluctance motor (no permanent magnet) gives no shorted-winding braking (axf-5)"""
    from motors.objects.motor_card._shared import SEED_MOTOR_KINDS
    kind = _g(mot, 'motor_kind') or ''
    return any(k['name'] == kind and k['force_principle'] == 'reluctance' for k in SEED_MOTOR_KINDS)


def _limiter(manager, mot, n, t_fall, sf, r, G_, M_, target):
    if _no_magnet(mot):
        return dict(runaway_margin=0.0, ok=False, why='%s is a reluctance motor: no magnet, so shorted windings give '
                                                      'no braking; add an eddy disc, a self-locking stage or a brake'
                    % (_g(mot, 'motor_kind')))
    k = eq('eq-mech-stepper-phase-torque-constant', manager, T=_num(_g(mot, 'holding_torque_nm')),
           I=_num(_g(mot, 'rated_current_a')))
    ph, step = _num(_g(mot, 'phases')), _num(_g(mot, 'step_angle_deg'))
    p = 360.0 / (2 * ph * step)
    L = _num(_g(mot, 'phase_inductance_mh')) / 1000.0
    peak = eq('eq-mech-ganged-torque', manager, n=n, f=GANG_DERATE,
              T=eq('eq-mech-shorted-winding-peak-torque', manager, n=ph, k=k, p=p, L=L))
    margin = peak / t_fall if t_fall > 0 else float('inf')
    if margin < sf:
        return dict(runaway_margin=round(margin, 3), ok=False, why='shorted braking peak within %g x of the fall '
                                                                    'torque' % sf)
    per = t_fall / (n * GANG_DERATE)
    wr = eq('eq-mech-shorted-winding-terminal-speed', manager, n=ph, k=k, R=_num(_g(mot, 'phase_resistance_ohm')),
            T=per, p=p, L=L) if per > 0 else 0.0
    v = eq('eq-mech-load-speed-from-rotor', manager, w=wr, r=r, G=G_, M=M_)
    ok = v * sf <= target
    return dict(runaway_margin=round(margin, 3) if math.isfinite(margin) else None,
                terminal_mm_s=round(v * 1000, 3), ok=ok, why='' if ok else 'terminal %.1f mm/s x %g > %g mm/s' % (
                    v * 1000, sf, target * 1000))


def size(manager, spec, route, motors, max_ganged=4, units=(1, 2, 4), sf=2.0):
    """every option for one spec object and one route object; returns (options, gaps, refusal)"""
    gaps = []
    drv = loads(_g(route, 'drive_json'), {}) or {}
    tx = drv.get('transmission') or {}
    if not tx:
        return [], gaps, 'route %s has no transmission model (e.g. a scissor\'s force varies with angle: owed)' % \
            _g(route, 'name')
    eta, margin, lower_ratio, ok = chain_efficiency(manager, drv, gaps)
    if not ok:
        return [], gaps, 'efficiency not derivable'
    holds = drv.get('holds_unpowered') == 'self-locking-screw'
    if holds and (margin is None or margin < sf):
        return [], gaps, 'the screw does not self-lock with margin %g' % sf
    m_lo, m_hi = _rng(_g(spec, 'mass_kg_json'), 'moving mass', gaps, zero_ok=False)
    h = _num(_g(spec, 'travel_mm'), 0.0) / 1000.0
    vmax_spec = (_num(_g(spec, 'speed_max_mm_s'), 0.0) or 0.0) / 1000.0
    a = _num(_g(spec, 'accel_max_m_s2'), 0.0) or 0.0
    s_in = math.sin(math.radians(_num(_g(spec, 'incline_deg'), 90.0)))
    spm = _num((loads(_g(spec, 'duty_json'), {}) or {}).get('strokes_per_min'))
    budget = 60.0 / spm if spm else None
    suited = loads(_g(route, 'suited_json'), {}) or {}
    hmm = h * 1000
    for k_, cmp_ in (('height_mm_max', lambda lim: hmm > lim), ('height_mm_min', lambda lim: hmm < lim)):
        if _num(suited.get(k_)) is not None and cmp_(suited[k_]):
            return [], gaps, 'lift %g mm is outside this route\'s geometric %s %g mm' % (hmm, k_, suited[k_])
    rps_cap, whirl = None, None
    unknowns = []          # inputs every option of this route rests on that could not be derived (review 2026-12-15)
    scr = tx.get('actuator', {}) if tx.get('kind') == 'scissor' else tx
    if scr.get('kind') == 'screw':
        dr = _num(scr.get('root_d_mm'))
        mat = scr.get('material') or 'steel_carbon'
        e_gpa, _p1 = _prop(manager, mat, 'youngs_modulus_gpa')
        rho, _p2 = _prop(manager, mat, 'density_kg_m3')
        if dr and _num(e_gpa) and _num(rho):
            bfix = {'pinned-pinned': math.pi, 'fixed-pinned': 3.927, 'fixed-fixed': 4.730}[
                scr.get('end_fixity', 'fixed-pinned')]
            lfree = (_num(scr.get('free_length_mm')) or hmm + _num(scr.get('extra_length_mm'), 100.0)) / 1000.0
            whirl = eq('eq-mech-screw-critical-speed', manager, b=bfix, D=dr / 1000.0, L=lfree,
                       E=_num(e_gpa) * 1e9, rho=_num(rho))
            rps_cap = 0.8 * whirl
            gaps.append('screw whirl: %.1f rev/s for a %g mm root, %.0f mm free, %s; run at <= 80%%' % (
                whirl, dr, lfree * 1000, scr.get('end_fixity', 'fixed-pinned')))
        else:
            gaps.append('screw whirling speed not derivable (root_d_mm or material data missing): unknown')
            unknowns.append('screw whirl speed')
    judged = [k_ for k_ in ('mass_kg_max', 'strokes_per_hour_max') if _num(suited.get(k_)) is not None]
    own_limiter = bool(drv.get('limiter_always_on'))
    if own_limiter and not holds:
        gaps.append('this route\'s always-on limiter (eddy disc) slows the fall, not the motors: size it with '
                    'mas-limiter-check for the unit mass')
    if tx.get('kind') == 'scissor':
        return _size_scissor(manager, spec, route, tx, motors, max_ganged, units, sf, eta, lower_ratio, holds,
                             m_lo, m_hi, h, vmax_spec, a, s_in, spm, budget, rps_cap, judged, suited, gaps,
                             route_unknowns=unknowns)
    r = (_num(tx.get('pitch_radius_mm')) / 1000.0) if tx.get('kind') == 'pulley' else \
        eq('eq-mech-screw-effective-radius', manager, L=_num(tx.get('lead_mm')) / 1000.0)
    M_ = _num(tx.get('mechanical_advantage'), 1.0)
    fixed = _num(tx.get('fixed_ratio'), 1.0)
    target = (_num(drv.get('limiter_speed_mm_s'), 50.0) or 50.0) / 1000.0
    gaps += ['gang derate %g and worst-unit share %s are knobs until tested (D-mas-19)' % (GANG_DERATE, SHARE),
             'pull-out curves are catalogue data at the catalogue\'s drive voltage / microstepping (D-mbl-7); '
             'above the last curve point the torque is taken as none',
             'synchronised units: tie shaft, or one step signal with position error < the lock engagement travel']
    out = []
    for u in units:
        share = SHARE.get(u, 1.35)
        mu_hi = eq('eq-mech-unit-share-mass', manager, m=m_hi, s=share, u=u)
        mu_lo = m_lo / u
        cw = (mu_lo + mu_hi) / 2.0 if drv.get('counterweight') else 0.0
        w_lift = max(mu_hi - cw, 0.0) * G * s_in
        w_fall = (max(mu_hi - cw, cw - mu_lo) if cw else mu_hi) * G * s_in
        m_move = mu_hi + cw
        f_up = eq('eq-mech-move-force', manager, R=w_lift, m=m_move, a=a)
        members = check_members(manager, strand_tensions(manager, spec, route, mu_hi, cw or None))
        mstat = 'fails' if any(x['status'] == 'fails' for x in members) else (
            'unknown' if any(x['status'] == 'unknown' for x in members) else 'proven' if members else None)
        for mot in motors:
            pts = _curve(mot)
            for n in range(1, max_ganged + 1):
                best = None
                for g_ in RATIOS:
                    G_ = g_ * fixed
                    t_up = eq('eq-mech-load-torque-at-rotor', manager, F=f_up, r=r, G=G_, M=M_) / eta
                    t_dn = eq('eq-mech-load-torque-at-rotor', manager, F=mu_hi * G * s_in * lower_ratio, r=r, G=G_,
                              M=M_) if holds else 0.0
                    need = sf * max(t_up, t_dn) / (n * GANG_DERATE)
                    rps = _max_rps(pts, need)
                    if rps <= 0:
                        continue
                    if rps_cap is not None:
                        rps = min(rps, rps_cap * G_)  # motor rps; the screw turns at rps / G_
                    v = min(rps * 2 * math.pi * r / (G_ * M_), vmax_spec or 1e9)
                    lim = None
                    if not holds and not own_limiter:
                        lim = _limiter(manager, mot, n, eq('eq-mech-load-torque-at-rotor', manager, F=w_fall, r=r,
                                                           G=G_, M=M_), sf, r, G_, M_, target)
                        if not lim['ok']:
                            continue
                    t1 = eq('eq-mech-move-time-trapezoid', manager, x=h, v=v, a=a) if (a and h >= v * v / a) else \
                        (2 * math.sqrt(h / a) if a else h / v)
                    stroke = 2 * t1
                    cand = dict(motor=_g(mot, 'name'), motor_is_model=_is_model(mot), motors_ganged=n, units=u, gear_ratio=g_,
                                total_ratio=G_, speed_mm_s=round(v * 1000, 2), stroke_s=round(stroke, 2),
                                meets_duty=bool(budget is None or stroke <= budget), unit_mass_kg=round(mu_hi, 3),
                                counterweight_kg=round(cw, 3) if cw else None,
                                motor_torque_needed_Nm=round(max(t_up, t_dn) / (n * GANG_DERATE), 5),
                                rotor_rps=round(v * G_ * M_ / (2 * math.pi * r), 2), limiter=lim,
                                holding_torque_nm=_num(_g(mot, 'holding_torque_nm')), duty_budget_s=budget,
                                members=members, members_status=mstat, unknowns=list(unknowns),
                                screw_rps=round(v * M_ / (2 * math.pi * r), 2) if tx.get('kind') == 'screw' else None,
                                above_judged_envelope=[k_ for k_ in judged if (
                                    k_ == 'mass_kg_max' and mu_hi > suited[k_]) or (
                                    k_ == 'strokes_per_hour_max' and spm and spm * 60 > suited[k_])])
                    if best is None or cand['speed_mm_s'] > best['speed_mm_s']:
                        best = cand
                if best:
                    out.append(best)
    out.sort(key=lambda o: (not o['meets_duty'], o['motors_ganged'] * o['units'], o['holding_torque_nm'],
                            -o['speed_mm_s']))
    for i, o in enumerate(out, 1):
        o['rank'] = i
    return out, list(dict.fromkeys(gaps)), None


def scissor_structure(manager, tx, w, t, sf=2.0):
    """pins and arms of a scissor carrying platform load w at its lowest arm angle t (mas-12b); returns
    (status, numbers). Statics of one stage, scaled by the stage count (conservative for upper stages), shared by
    the side frames."""
    n_st = _num(tx.get('stages'), 1.0)
    sides = _num(tx.get('sides'), 2.0)
    arm = _num(tx.get('arm_mm')) / 1000.0
    sec = tx.get('arm_section') or {}
    pin_d = _num(tx.get('pin_d_mm'))
    mat = sec.get('material') or 'steel_carbon'
    y, _p = _prop(manager, mat, 'yield_mpa')
    pin_y, _p2 = _prop(manager, tx.get('pin_material') or 'steel_carbon', 'yield_mpa')
    if not (sec.get('thickness_mm') and sec.get('depth_mm') and pin_d and _num(y) and _num(pin_y)):
        return 'unknown', dict(why='arm section, pin diameter or material yield not held')
    ws = n_st * w / sides
    f_centre = eq('eq-mech-scissor-actuator-force', manager, n=1.0, W=ws, t=t)
    f_pivot = math.hypot(f_centre, ws / 2.0)
    m = eq('eq-mech-scissor-arm-moment', manager, W=ws, L=arm, t=t)
    b, hd = sec['thickness_mm'] / 1000.0, sec['depth_mm'] / 1000.0
    sig = eq('eq-mech-rect-bending-stress', manager, M=m, b=b, h=hd)
    tau = eq('eq-mech-pin-double-shear-stress', manager, F=f_pivot, D=pin_d / 1000.0)
    brg = eq('eq-mech-bearing-pressure', manager, W=f_pivot, A=pin_d / 1000.0 * b)
    margins = dict(arm_bending=_num(y) * 1e6 / sig, pin_shear=0.577 * _num(pin_y) * 1e6 / tau,
                   pin_bearing=_num(y) * 1e6 / brg)
    e_gpa, _p3 = _prop(manager, mat, 'youngs_modulus_gpa')
    axial = eq('eq-mech-scissor-arm-axial', manager, W=ws, t=t)
    if _num(e_gpa):
        pcr = eq('eq-mech-euler-buckling-rect', manager, E=_num(e_gpa) * 1e9, b=b, h=hd, L=arm)
        margins['arm_buckling'] = pcr / axial
    low = min(margins, key=margins.get)
    out = dict(per_side_load_N=round(ws, 2), centre_pin_N=round(f_centre, 2), bottom_pivot_N=round(f_pivot, 2),
               arm_axial_N=round(axial, 2), arm_moment_Nm=round(m, 3), arm_stress_MPa=round(sig / 1e6, 2), pin_shear_MPa=round(tau / 1e6, 2),
               pin_bearing_MPa=round(brg / 1e6, 2), margins={k: round(v, 3) for k, v in margins.items()},
               governing=low, status='derived-ok' if margins[low] >= sf else 'fails',
               basis='one-stage statics x %g stages / %g side frames; von Mises shear 0.577 sigma_y; Euler buckling '
                     'over the whole arm, weak axis; combined axial + bending and fatigue at the pin holes not checked' % (n_st, sides))
    return out['status'], out


def _size_scissor(manager, spec, route, tx, motors, max_ganged, units, sf, eta, lower_ratio, holds, m_lo, m_hi, h,
                  vmax_spec, a, s_in, spm, budget, rps_cap, judged, suited, gaps, steps=60, route_unknowns=()):
    """a scissor's screw force n W / tan(t) and its lift rate n v / tan(t) change with the arm angle: step through the
    angles the lift needs, solve the motor speed on the curve at each, integrate the time (mas-12)"""
    n_st = _num(tx.get('stages'), 1.0)
    arm = _num(tx.get('arm_mm')) / 1000.0
    t0, tmax = math.radians(_num(tx.get('angle_min_deg'), 10.0)), math.radians(_num(tx.get('angle_max_deg'), 50.0))
    act = tx.get('actuator') or {}
    if act.get('kind') != 'screw' or not arm:
        return [], gaps, 'scissor needs arm_mm and a screw actuator'
    s1 = math.sin(t0) + h / (n_st * arm)
    if s1 > math.sin(tmax):
        return [], gaps, 'lift %g mm needs arm angle above %g deg: more stages or longer arms' % (
            h * 1000, math.degrees(tmax))
    t1 = math.asin(s1)
    r = eq('eq-mech-screw-effective-radius', manager, L=_num(act.get('lead_mm')) / 1000.0)
    angs = [t0 + (t1 - t0) * (i + 0.5) / steps for i in range(steps)]
    dh = h / steps
    gaps += ['scissor: arm mass, pivot friction beyond the efficiency factor and the acceleration phase are '
             'neglected; the screw pulls the slider (tension, no buckling)',
             'scissor side sway, combined axial + bending and fatigue at the pin holes are not checked (owed)',
             'gang derate %g and worst-unit share %s are knobs until tested (D-mas-19)' % (GANG_DERATE, SHARE)]
    out = []
    for u in units:
        mu_hi = eq('eq-mech-unit-share-mass', manager, m=m_hi, s=SHARE.get(u, 1.35), u=u)
        w = mu_hi * (G * s_in + a)
        unknowns = list(route_unknowns)
        f_max = eq('eq-mech-scissor-actuator-force', manager, n=n_st, W=w, t=t0)
        y, _py = _prop(manager, act.get('material') or 'steel_carbon', 'yield_mpa')
        if _num(y) and _num(act.get('root_d_mm')):
            cap = eq('eq-mech-screw-tension-capacity', manager, sigma=_num(y) * 1e6, D=_num(act['root_d_mm']) / 1000.0)
            if cap < sf * f_max:
                gaps.append('%d unit(s): screw tension %.0f N at %g deg x SF %g is above the root yield load %.0f N'
                            % (u, f_max, math.degrees(t0), sf, cap))
                continue
        else:
            gaps.append('screw root yield not derivable: tension unknown')
            unknowns.append('screw root tension')
        st_status, structure = scissor_structure(manager, tx, mu_hi * (G * s_in + a), t0, sf)
        if st_status == 'fails':
            gaps.append('%d unit(s): scissor %s margin %.2f < %g at %g deg' % (
                u, structure['governing'], structure['margins'][structure['governing']], sf, math.degrees(t0)))
            continue
        if st_status == 'unknown':
            gaps.append('scissor pins / arms: %s' % structure['why'])
            unknowns.append('scissor pins / arms')
        for mot in motors:
            pts = _curve(mot)
            for n in range(1, max_ganged + 1):
                best = None
                for g_ in RATIOS:
                    t_up_s, worst_need, ok, vpk = 0.0, 0.0, True, 0.0
                    for th in angs:
                        f = eq('eq-mech-scissor-actuator-force', manager, n=n_st, W=w, t=th)
                        t_up = eq('eq-mech-load-torque-at-rotor', manager, F=f, r=r, G=g_, M=1.0) / eta
                        t_dn = eq('eq-mech-load-torque-at-rotor', manager, F=f * lower_ratio, r=r, G=g_, M=1.0) \
                            if holds else 0.0
                        need = sf * max(t_up, t_dn) / (n * GANG_DERATE)
                        worst_need = max(worst_need, need)
                        rps = _max_rps(pts, need)
                        if rps <= 0:
                            ok = False
                            break
                        if rps_cap is not None:
                            rps = min(rps, rps_cap * g_)
                        vh = eq('eq-mech-scissor-lift-rate', manager, n=n_st, v=rps * 2 * math.pi * r / g_, t=th)
                        if vmax_spec:
                            vh = min(vh, vmax_spec)
                        vpk = max(vpk, vh)
                        t_up_s += dh / vh
                    if not ok:
                        continue
                    stroke = 2 * t_up_s
                    cand = dict(motor=_g(mot, 'name'), motor_is_model=_is_model(mot), motors_ganged=n, units=u, gear_ratio=g_, total_ratio=g_,
                                speed_mm_s=round(h / t_up_s * 1000, 2), peak_speed_mm_s=round(vpk * 1000, 2),
                                stroke_s=round(stroke, 2), meets_duty=bool(budget is None or stroke <= budget),
                                unit_mass_kg=round(mu_hi, 3), counterweight_kg=None,
                                screw_force_max_N=round(f_max, 2), arm_angles_deg=[round(math.degrees(t0), 2),
                                                                                    round(math.degrees(t1), 2)],
                                motor_torque_needed_Nm=round(worst_need / sf, 5), limiter=None,
                                holding_torque_nm=_num(_g(mot, 'holding_torque_nm')), duty_budget_s=budget,
                                members=[], members_status=None, unknowns=list(unknowns), screw_rps=None, structure=structure,
                                above_judged_envelope=[k_ for k_ in judged if (
                                    k_ == 'mass_kg_max' and mu_hi > suited[k_]) or (
                                    k_ == 'strokes_per_hour_max' and spm and spm * 60 > suited[k_])])
                    if best is None or cand['speed_mm_s'] > best['speed_mm_s']:
                        best = cand
                if best:
                    out.append(best)
    out.sort(key=lambda o: (not o['meets_duty'], o['motors_ganged'] * o['units'], o['holding_torque_nm'],
                            -o['speed_mm_s']))
    for i, o in enumerate(out, 1):
        o['rank'] = i
    return out, list(dict.fromkeys(gaps)), None


def _motors(manager, names, include_models=False):
    """catalogue (datasheet) motors; model cards (MotorModelEntry, arc axf D-axf-6) only when named or asked for"""
    rows = [m for m in _all(manager, 'MotorCatalogEntry') if _motor_ok(m)]
    models = [m for m in _all(manager, 'MotorModelEntry') if _motor_ok(m)]
    if names:
        rows = [m for m in rows + models if _g(m, 'name') in names]
    elif include_models:
        rows = rows + models
    return sorted(rows, key=lambda m: (_num(_g(m, 'holding_torque_nm')), _g(m, 'name')))


def _ints(text, default):
    try:
        v = [int(x) for x in (json.loads(text) if isinstance(text, str) and text.strip().startswith('[')
                              else str(text).replace(',', ' ').split())]
        return v or default
    except (TypeError, ValueError):
        return default


def option_status(o):
    """one stored status per option: fails, or unknown when anything it rests on is unknown (an untested member, a
    model motor card, a whirl speed or a scissor structure that could not be derived), else derived-ok"""
    if not o['meets_duty'] or o.get('members_status') == 'fails':
        return 'fails'
    if o.get('members_status') == 'unknown' or o.get('motor_is_model') or o.get('unknowns'):
        return 'unknown'
    return 'derived-ok'


def _is_model(mot):
    return str(_g(mot, 'status') or '').startswith('model')


def drive_size(manager, spec='', route='', motors='', max_ganged='', units='', top='', include_models='', **_):
    sp = _find(manager, 'MechMotionSpec', spec)
    rt = _find(manager, 'MechLiftRoute', route)
    if sp is None or rt is None:
        return dict(ok=False, status=404, knob='spec' if sp is None else 'route',
                    error='no MechMotionSpec %r / MechLiftRoute %r' % (spec, route))
    names = [x.strip() for x in str(motors or '').split(',') if x.strip()]
    mots = _motors(manager, names, str(include_models or '').lower() in ('yes', 'true', '1'))
    if not mots:
        return dict(ok=False, status=422, knob='motors', error='no catalogue motor with R, L, current, holding '
                                                               'torque and a pull-out curve matches')
    mg = int(_num(max_ganged, 4) or 4)
    us = _ints(units, [1, 2, 4])
    opts, gaps, refusal = size(manager, sp, rt, mots, mg, us)
    if refusal:
        return dict(ok=False, status=422, knob='route', error=refusal)
    k = int(_num(top, 10) or 10)
    written = []
    for o in opts[:k]:
        put(manager, 'MechDriveOption', dict(
            name='mas-drive-%s-%s-%d' % (slug(spec), slug(route), o['rank']), spec_ref=spec, route_ref=route,
            motor_ref=o['motor'], motors_ganged=o['motors_ganged'], units=o['units'], gear_ratio=o['gear_ratio'],
            speed_mm_s=o['speed_mm_s'], stroke_s=o['stroke_s'], meets_duty=o['meets_duty'],
            status=option_status(o),
            rank=o['rank'],
            numbers_json=json.dumps(o, sort_keys=True), gaps_json=json.dumps(gaps), provenance_id=PROV,
            notes='mas-11'), written)
    persist(manager, 'mas-drive-size %s %s' % (spec, route))
    return dict(ok=True, spec=spec, route=route, options=len(opts), meeting_duty=sum(o['meets_duty'] for o in opts),
                best=opts[:k], gaps=gaps, written=len(written))


def scale_study(manager, study='', **_):
    st = _find(manager, 'MechScaleStudy', study)
    if st is None:
        return dict(ok=False, status=404, knob='study', error='no MechScaleStudy %r' % study)
    base = _find(manager, 'MechMotionSpec', _g(st, 'base_spec_ref'))
    if base is None:
        return dict(ok=False, status=422, knob='base_spec_ref', error='no base spec')
    masses = [float(x) for x in (loads(_g(st, 'masses_kg_json'), []) or [])]
    rnames = loads(_g(st, 'routes_json'), []) or []
    routes = [r for r in _all(manager, 'MechLiftRoute') if (not rnames or _g(r, 'name') in rnames)
              and (loads(_g(r, 'drive_json'), {}) or {}).get('transmission')]
    mots = _motors(manager, loads(_g(st, 'motors_json'), []) or [])
    mg = int(_num(_g(st, 'max_ganged'), 4) or 4)
    us = _ints(_g(st, 'units_json'), [1, 2, 4])
    if not masses or not routes or not mots:
        return dict(ok=False, status=422, knob='study', error='needs masses, routes with a transmission and motors')
    fields = {k: _g(base, k) for k in ('travel_mm', 'speed_max_mm_s', 'accel_max_m_s2', 'incline_deg', 'duty_json')}
    table, gaps = {}, []
    for M in masses:
        spec = types.SimpleNamespace(name='%s@%gkg' % (_g(base, 'name'), M),
                                     mass_kg_json=json.dumps({'min': 1, 'max': M}), **fields)
        row = table['%g' % M] = {}
        for r in sorted(routes, key=lambda x: _g(x, 'name')):
            opts, g_, refusal = size(manager, spec, r, mots, mg, us)
            gaps += g_
            if refusal:
                row[_g(r, 'name')] = dict(refused=refusal)
                continue
            ok = [o for o in opts if o['meets_duty']]
            pick = lambda o: o and dict((k, o[k]) for k in ('motor', 'motors_ganged', 'units', 'gear_ratio',  # noqa
                                                            'speed_mm_s', 'stroke_s', 'unit_mass_kg',
                                                            'holding_torque_nm', 'above_judged_envelope',
                                                            'members_status', 'unknowns')) | dict(status=option_status(o),
                strand_tension_N=max([x['tension_N'] for x in o['members'] if x['role'] == 'lift'] or [None],
                                     key=lambda t: t or 0))
            small = sorted(ok, key=lambda o: (o['holding_torque_nm'], o['motors_ganged'] * o['units'],
                                              -o['speed_mm_s']))
            row[_g(r, 'name')] = dict(_ok=ok, meets_duty=len(ok), fewest_motors=pick(ok[0]) if ok else None,
                                      smallest_motor=pick(small[0]) if small else None,
                                      fastest=pick(max(opts, key=lambda o: o['speed_mm_s'])) if opts else None)
    res = dict(study=study, base_spec=_g(base, 'name'), masses=masses, motors=len(mots), max_ganged=mg, units=us,
               table=table, gaps=list(dict.fromkeys(gaps)))
    # a mass is derived-ok only when an option meeting the duty is itself derived-ok; one that meets it only on
    # unknowns (untested members, model motors, underived whirl / structure) leaves the mass unknown (review 2026-12-15)
    def _mass(row):
        best = {option_status(o) for v in row.values() for o in v.get('_ok', [])}
        return 'derived-ok' if 'derived-ok' in best else ('unknown' if 'unknown' in best else 'fails')
    per_mass = [_mass(row) for row in table.values()]
    for row in table.values():
        for v in row.values():
            v.pop('_ok', None)
    status = ('fails' if 'fails' in per_mass else 'unknown' if 'unknown' in per_mass else 'derived-ok')
    if isinstance(st, dict):
        st.update(status=status, result_json=json.dumps(res, sort_keys=True))
    else:
        st.status, st.result_json = status, json.dumps(res, sort_keys=True)
    persist(manager, 'mas-scale-study %s' % study)
    return dict(ok=True, status=status, **res)
