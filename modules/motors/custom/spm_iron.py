"""
@module motors.custom.spm_iron

Arc mdu (mdu-6): steel loss of the radial outer-rotor PM section and the CONTINUOUS operating point with it, so motors
that turn at different speeds (an extra gear stage) can be compared at the same OUTPUT speed.

Stator (laminated), from the B(t) of the 2-D field at fixed points over one electrical period, currents on:
- classical eddy  d^2 / (12 rho) <|dB/dt|^2>, both components, every harmonic the steps resolve;
- hysteresis  k_h f B^alpha at the peak |B| (engines.steel_losses; fit domain checked). Minor loops not added;
- LOW = those two. HIGH = hysteresis x ANNEAL_FACTOR (cut edges, not re-annealed) plus an excess term k f^1.5 B^1.5
  whose k closes the gap to the grade's own guaranteed loss, which its name states (M400-50A: 4.00 W/kg at 1.5 T, 50 Hz).
Rotor (solid shell), seen from the rotor: induced current density -sigma dA/dt with no net current, loss sigma (dA/dt)^2.
  Resistance-limited and infinitely long: an UPPER bound. Magnet eddy loss: only where the magnet row holds a
  conductivity (ferrite: none to speak of); NdFeB's is not held and is NOT counted, which favours NdFeB.

Operating point: hot spot at the limit through the drive unit's own heat path (spm_thermal). Copper heat crosses the
whole path, stator steel heat the tooth and the bond, rotor heat enters at the case. The turns are the most the bus
allows at that speed, so speed is paid for in driver current. Winding: the as-built copper share kept.

@consumers motors.spm_radial_seed (analysis motors-spm-speed-check), motors.custom.spm_search
"""
import math

import numpy as np

MM = 1e-3
PHASES = ('A', 'B', 'C')


def excess_k(curve):
    """(k_exc W/kg, basis): closes the fitted terms to the loss the grade name guarantees; None without such a name"""
    import re
    from materialsScience.engines import bh_curves as BH, steel_losses as SL
    m = re.fullmatch(r'M(\d+)-(\d+)A', curve)
    h = SL.hysteresis_spec(curve)
    if not m or h.get('status') == 'unknown':
        return None, 'no grade guarantee to close to'
    total, d, f, b = int(m.group(1)) / 100.0, int(m.group(2)) * 1e-5, 50.0, 1.5
    rho = BH.CURVES[curve]['resistivity_ohm_m']
    fitted = h['k_h'] * f * b ** h['alpha'] + (math.pi * d * f * b) ** 2 / (6 * rho * h['density_kg_m3'])
    return max(0.0, total - fitted) / (f * b) ** 1.5, 'grade name: %.2f W/kg at 1.5 T, 50 Hz' % total


def _sampler(r):
    from matplotlib.tri import LinearTriInterpolator, Triangulation
    pts, tri, a, bxy = r['mesh']
    T = Triangulation(pts[:, 0], pts[:, 1], tri)
    return T.get_trifinder(), LinearTriInterpolator(T, a), bxy


def _grid(x0, x1, y0, y1, nx, ny):
    x = x0 + (np.arange(nx) + 0.5) / nx * (x1 - x0)
    y = y0 + (np.arange(ny) + 0.5) / ny * (y1 - y0)
    X, Y = np.meshgrid(x, y, indexing='ij')
    return X.ravel(), Y.ravel(), np.full(nx * ny, (x1 - x0) * (y1 - y0) / (nx * ny))


def scan(P, F, br, mu_r, iron, nl, at_peak, steps=8, refine=6):
    """loaded solves over HALF an electrical period: B at stator points, A at rotor points (rotor frame), linkages"""
    p = int(P['pole_pairs'])
    st = dict(b=[], lam=[], ar=[], h_min=0.0, demag=[])
    for k in range(steps + 1):                       # the last step closes the rotor's time derivative
        t = math.pi / p * k / steps
        cur = {q: -at_peak * math.sin(p * t + nl['arg'][q]) for q in PHASES}
        from motors.custom import spm_fem as FE
        r, err = FE.solve(P, F, br, mu_r, iron, t, cur, refine, keep=True)
        if err:
            return None, err
        s = r['section']
        X = lambda rr: math.log(rr * MM / s['r_ref'])  # noqa: E731
        find, A, bxy = _sampler(r)
        if k == 0:
            regs = [g for g in s['regs'] if 'mu_r' not in g and g['x1'] <= X(P['stator_tip_radius_mm']) + 1e-9]
            G = [_grid(g['x0'], g['x1'], g['y0'], g['y1'], 6, max(3, int(round((g['y1'] - g['y0']) / s['H'] * 180))))
                 for g in regs]
            xs, ys, w = (np.concatenate([g[i] for g in G]) for i in range(3))
            area = w * np.exp(2 * xs) * s['r_ref'] ** 2
            rf = P['stator_tip_radius_mm'] + P['gap_mm']
            hm = 0.0 if P.get('spoke') else P['magnet_thickness_mm']
            shell = None if P.get('spoke') else _grid(X(rf + hm), X(rf + hm + P['rotor_back_iron_mm']), 0.0, s['H'],
                                                      4, 168)
        if k < steps:
            st['b'].append(bxy[find(xs, ys)])
            st['lam'].append(r['lam'])
        if shell is not None:
            a = np.asarray(A(shell[0], (shell[1] + t) % s['H']).filled(np.nan))
            st['ar'].append(a)
        st['h_min'] = min(st['h_min'], r['h_min'])
        st['demag'].append(r)
    st.update(area=area, rep=s['rep'], shell=shell, r_ref=s['r_ref'], steps=steps)
    return st, None


def losses(P, curve, st, f_hz, sheet_mm, shell_sigma):
    """W at electrical frequency f_hz from a scan"""
    from materialsScience.engines import bh_curves as BH, steel_losses as SL
    L = P['active_length_mm'] * MM
    b = np.array(st['b'])                            # (steps, points, 2), half a period
    b = np.concatenate([b, -b])                      # the other half by half-wave symmetry
    vol = st['area'] * L * st['rep']
    bh = np.fft.fft(b, axis=0) / len(b)
    n = np.fft.fftfreq(len(b), 1.0 / len(b))
    d2 = np.sum(np.abs(bh) ** 2 * (2 * math.pi * f_hz * n)[:, None, None] ** 2, axis=(0, 2))
    rho = BH.CURVES[curve]['resistivity_ohm_m']
    eddy = float(np.sum((sheet_mm * MM) ** 2 / (12 * rho) * d2 * vol))
    pk = np.sqrt((b ** 2).sum(axis=2)).max(axis=0)
    hyst = SL.hysteresis_w(curve, f_hz, zip(pk, vol))
    k_exc, how = excess_k(curve)
    dens = SL.hysteresis_spec(curve)['density_kg_m3']
    exc = float(np.sum(k_exc * (f_hz * pk) ** 1.5 * vol) * dens) if k_exc is not None else None
    rot = None
    if st['shell'] is not None:
        a = np.array(st['ar'])
        dt = 0.5 / f_hz / st['steps']
        da = np.diff(a, axis=0) / dt
        da -= np.nanmean(da, axis=1, keepdims=True)
        ar = st['shell'][2] * np.exp(2 * st['shell'][0]) * st['r_ref'] ** 2
        rot = float(np.nanmean(np.nansum(shell_sigma * da ** 2 * ar, axis=1)) * L * st['rep'])
    out = dict(f_hz=f_hz, eddy_w=eddy, hysteresis_w=hyst, excess_w=exc, rotor_shell_max_w=rot,
               tooth_b_peak_t=float(np.percentile(pk, 95)), hysteresis_domain=SL.hysteresis_domain(
                   curve, f_hz, float(np.percentile(pk, 95))), excess_basis=how)
    if hyst is not None:
        out['stator_low_w'] = eddy + hyst
        out['stator_high_w'] = eddy + SL.ANNEAL_FACTOR * hyst + (exc or 0.0)
    return out


def linkage(nl, st, p, steps):
    """phase linkage per turn of a scan against the EMF axis: (the part that makes torque, the inductive part)"""
    th = [math.pi / p * k / steps for k in range(steps)]
    z = [2.0 / steps * sum(l[q] * complex(math.cos(p * t), -math.sin(p * t)) for l, t in zip(st['lam'], th))
         * complex(math.cos(-nl['arg'][q]), math.sin(-nl['arg'][q])) for q in PHASES]
    return sum(v.real for v in z) / 3, abs(sum(v.imag for v in z) / 3)


def path(P, T, phi, cond):
    """heat path and copper heat per (ampere-turn peak)^2 of a section at copper share phi"""
    from motors.custom import spm_thermal as TH
    F = P['fem_section']
    h = F['shoe_radius_mm'] - F['yoke_radius_mm']
    pitch = math.pi * (F['shoe_radius_mm'] + F['yoke_radius_mm']) / P['slots']
    tooth = F['tooth_width_frac'] * pitch
    w = (pitch - tooth) / 2 - T['liner_mm']
    if w <= 0:
        return None
    L = P['active_length_mm'] * MM
    mlt = 2 * L + 2 * 2 * math.pi * P['stator_tip_radius_mm'] / P['slots'] * MM
    W = dict(height_mm=h, tooth_mm=tooth, coil_mm=w, phi=phi, wall_m2=2 * P['slots'] * h * L * MM)
    R, _ = TH._resistances(P, W, T)
    rho = (1 + cond['tcr_per_k'] * (T['limit_c'] - 20.0)) / cond['sigma_20c_s_m']
    r1 = rho * mlt / (phi * w * h * 1e-6)            # one coil as one turn, ohm
    return dict(R=R, r_turn=r1, heat_per_at2=P['slots'] * r1 / 2, mlt_m=mlt)


def allowed_at(H, T, cool, q_fe, q_rot):
    """ampere-turns peak per coil at the hot-spot limit; None when the steel alone uses the budget"""
    from motors.custom import spm_thermal as TH
    r_all, r_fe = sum(H['R'].values()), H['R']['tooth'] + H['R']['bond']
    hot, amb = T['limit_c'], T['ambient_c']

    def q_cu(tc):
        return (hot - tc - q_fe * r_fe) / r_all
    tc = TH._bisect(lambda t: q_cu(t) + q_fe + q_rot - TH.case_loss(T, cool, t, amb), amb, hot)
    q = q_cu(tc)
    return (math.sqrt(q / H['heat_per_at2']), q, tc) if q > 0 else (None, q, tc)


def operating_point(P, mag, T, cool, w_motor, phi, cond, volts, i_max, bound='high', steps=8, refine=6, at0=None):
    """continuous torque of one motor at w_motor (rad/s): field -> steel loss -> allowed copper heat, twice"""
    from motors.custom import spm_fem as FE
    F = P['fem_section']
    iron, p = dict(bh=F['bh']), int(P['pole_pairs'])
    H = path(P, T, phi, cond)
    if H is None:
        return dict(status='refused', why='no room for a coil')
    mu = mag['mu_r'][0]
    nl, err = FE.no_load(P, F, mag['b_r_t'], mu, iron, 3, refine)
    if err:
        return dict(status='error', why=err)
    f = p * w_motor / (2 * math.pi)
    at = at0 or allowed_at(H, T, cool, 0.0, 0.0)[0]
    for _ in range(2):
        st, err = scan(P, F, mag['b_r_t'], mu, iron, nl, at, steps, refine)
        if err:
            return dict(status='error', why=err)
        ls = losses(P, F['bh'], st, f, T['sheet_mm'], T['shell_sigma_s_m'])
        q_fe = ls['stator_%s_w' % bound]
        q_rot = (ls['rotor_shell_max_w'] or 0.0) if bound == 'high' else 0.0
        new, q_cu, tc = allowed_at(H, T, cool, q_fe, q_rot)
        if new is None:
            return dict(status='refused', why='steel heat alone reaches the limit', losses=ls)
        done, at_f = abs(new / at - 1) < 0.05, at
        at = new
        if done:
            break
    lam_d, lam_q = linkage(nl, st, p, steps)
    lam_q *= at / at_f
    tq = 1.5 * p * lam_d * at
    r_ph = P['slots'] / 3 * H['r_turn']
    v1 = math.hypot(p * w_motor * lam_d + r_ph * at, p * w_motor * lam_q)
    turns = volts / v1
    drag = (q_fe + q_rot) / w_motor
    demag = max(FE.demag_share(r, mag['h_c_a_m']) for r in st['demag'])
    pw = (tq - drag) * w_motor
    return dict(status='bound' if demag > 0 else 'ok', at_peak=at, em_torque_nm=tq, shaft_torque_nm=tq - drag,
                copper_w=q_cu, steel_w=q_fe, rotor_w=q_rot, case_c=tc, f_hz=f, turns_max=turns, current_a_peak=at / turns,
                driver_ok=at / turns <= i_max, efficiency=pw / (pw + q_cu + q_fe + q_rot), demag_area_share=demag,
                lam_d=lam_d, lam_q=lam_q, losses=ls)


def base(manager, unit):
    """(unit row, thermal dict, params, conductor, copper share, output speed, ratio) of a drive unit"""
    from motors.custom import spm_radial as S, spm_thermal as TH
    from motors.custom.motor_winding import conductor_props
    U = S.named(manager, 'MechanicalDriveUnitDefinition', unit)
    if U is None:
        raise ValueError('no MechanicalDriveUnitDefinition %r' % unit)
    T = S._j(U['thermal_json'])
    P, why = S._design_params(manager, U['motor_design_ref'])
    if P is None:
        raise ValueError(why)
    P = dict(P, fem_section=dict(P['fem_section'], tooth_width_frac=T['tooth_width_frac']))
    cond, why = conductor_props(manager, P['conductor'])
    c = S.card(manager, P)
    cal = c['calibration']
    W = TH._winding(P, S.geometry(P), cal['n_ph'] / (P['slots'] / 3), cal['r_ph_ref'], cond, cal['sigma_ref'], T)
    stages, _enc, why = S.unit_parts(manager, U)
    if why:
        raise ValueError(why)
    ratio = 1.0
    for s in stages:
        ratio *= 1.0 + s['ring_teeth'] / s['sun_teeth']
    return U, T, P, cond, W['phi'], ratio


def speed_check(manager=None, unit='', routes='swap,slim-teeth,geared', speeds_x='1', cooling='', bound='high', **_):
    """analysis motors-spm-speed-check: continuous OUTPUT torque of the as-built motor and of ferrite routes at the
    same output speed, steel loss included"""
    from motors.custom import spm_radial as S
    from motors.custom.spm_fem import ROUTE_AXIS
    try:
        U, T, P0, cond, phi, ratio = base(manager, unit or 'mdu-yh-jm1')
    except ValueError as e:
        return dict(ok=False, refusal=str(e))
    if 'sheet_mm' not in T:
        return dict(ok=False, refusal='%r states no sheet thickness (thermal_json.sheet_mm)' % U['name'])
    cool = next((c for c in T['cooling'] if c['name'] == cooling), None) if cooling else T['cooling'][1]
    if cool is None:
        return dict(ok=False, refusal='no cooling case %r; have %s' % (cooling, [c['name'] for c in T['cooling']]))
    E = P0['electrical']
    volts = E['v_limit_ratio'] * E['bus_v']
    want = [r.strip() for r in routes.split(',') if r.strip()]
    opts = {o['value']: o for o in S._j(S.named(manager, 'MotorVariantAxis', ROUTE_AXIS)['options_json'])}
    bad = [r for r in want if r not in opts]
    if bad:
        return dict(ok=False, refusal='unknown routes %s' % bad)
    rows = []
    for x in (float(v) for v in str(speeds_x).split(',')):
        ref = None
        for name in ['as-built'] + want:
            q = opts[name]['patch'] if name != 'as-built' else {'magnet': P0['magnet']}
            mag, why = S.magnet_props(manager, q['magnet'])
            if mag is None:
                rows.append(dict(route=name, status='unknown', why=why))
                continue
            P = dict(P0, active_length_mm=P0['active_length_mm'] * q.get('stack_x', 1.0),
                     magnet_thickness_mm=P0['magnet_thickness_mm'] * q.get('magnet_thickness_x', 1.0),
                     fem_section=dict(P0['fem_section'], tooth_width_frac=q.get('tooth_width_frac',
                                                                              P0['fem_section']['tooth_width_frac'])))
            if q.get('spoke'):
                P['spoke'] = q['spoke']
            st = q.get('extra_stage')
            k = 1.0 + st['ring_teeth'] / st['sun_teeth'] if st else 1.0
            r = operating_point(P, mag, T, cool, E['rated_rad_s'] * x * k, phi, cond, volts, E['i_max_a_peak'], bound)
            if 'shaft_torque_nm' in r:
                out = r['shaft_torque_nm'] * k * ratio
                ref = ref or out
                r.update(output_torque_nm=out, vs_as_built=out / ref)
            rows.append(dict(route=name, speed_x=x, output_rad_s=E['rated_rad_s'] * x / ratio, extra_ratio=k, **r))
    return dict(ok=True, unit=U['name'], cooling=cool['name'], loss_bound=bound, rows=rows,
                basis='MODEL, 2-D. Gears ideal. Sheet %s mm and shell conductivity assumed; NdFeB magnet eddy loss not '
                      'counted (favours the as-built motor); wires at DC resistance' % T['sheet_mm'])
