"""
@module mech_axis_specs.custom.limiter_check

mas-limiter-check: one MechSpeedLimiter against the fall it must slow (arc mas-10, D-mas-14 / D-mas-15).

Policy only; every formula is an equation row in axis_equations:
- falling weight: the spec's heaviest mass on its incline, less a counterweight when the named route has one
  (set to the middle of the mass range, as mas-route-plan does);
- shorted-winding: per-phase torque constant from the MotorCatalogEntry's holding torque and rated current (two
  phases on; the catalogue's holding condition is reported), braking torque from resistance and inductance; a load
  torque above the peak / SF is a runaway risk (fails), else the terminal speed is the stable root;
- eddy-disc: gap flux from the magnet row's remanence (an upper bound: leakage lowers it), damping from the disc
  row's conductivity and a return-path factor (a knob until the mpe FEM confirms it), valid only while the pole
  speed stays under half the critical speed; terminal speed = weight / reflected damping;
- pass: terminal speed x SF <= target; the catch energy at the terminal speed (D-mas-15) is reported for the lock.
"""
import json
import math

from mech_axis_specs.custom.axis_derive import G, _find, _g, _num, _rng, persist
from mech_axis_specs.custom.axis_equations import eq
from mech_axis_specs.objects.axis._shared import loads, worst

MU0 = 4e-7 * math.pi


def _prop(manager, ref, key):
    try:
        from composition.custom.data_refs import material_prop
        return material_prop(manager, ref, key)
    except Exception:  # noqa: BLE001
        return None, ''


def _weight(manager, lim, gaps):
    spec = _find(manager, 'MechMotionSpec', _g(lim, 'spec_ref'))
    if spec is None:
        return None, 'no MechMotionSpec %r' % _g(lim, 'spec_ref')
    m_lo, m_hi = _rng(_g(spec, 'mass_kg_json'), 'moving mass', gaps, zero_ok=False)
    if m_hi is None:
        return None, 'the spec has no moving mass range'
    s = math.sin(math.radians(_num(_g(spec, 'incline_deg'), 0.0)))
    route = _find(manager, 'MechLiftRoute', _g(lim, 'route_ref')) if _g(lim, 'route_ref') else None
    net = m_hi
    if route is not None and (loads(_g(route, 'drive_json'), {}) or {}).get('counterweight'):
        cw = (m_lo + m_hi) / 2.0
        net = max(m_hi - cw, cw - m_lo)
        gaps.append('counterweight %.2f kg (middle of the mass range) leaves %.2f kg net to fall either way' % (cw, net))
    return net * G * s, None


def limiter_check(manager, limiter='', **_):
    lim = _find(manager, 'MechSpeedLimiter', limiter)
    if lim is None:
        return dict(ok=False, status=404, knob='limiter', error='no MechSpeedLimiter %r' % limiter)
    gaps, checks = [], []
    w, refusal = _weight(manager, lim, gaps)
    if refusal:
        return dict(ok=False, status=422, knob='limiter', error=refusal)
    drv = loads(_g(lim, 'drive_json'), {}) or {}
    geo = loads(_g(lim, 'geometry_json'), {}) or {}
    r = _num(drv.get('pulley_radius_mm'))
    gr, ma = _num(drv.get('rotor_turns_per_pulley_turn'), 1.0), _num(drv.get('mechanical_advantage'), 1.0)
    if not r:
        return dict(ok=False, status=422, knob='drive_json', error='needs pulley_radius_mm')
    r /= 1000.0
    sf = _num(_g(lim, 'safety_factor'), 2.0) or 2.0
    target = (_num(_g(lim, 'target_speed_mm_s'), 50.0) or 50.0) / 1000.0
    m_fall = w / G
    t_load = eq('eq-mech-load-torque-at-rotor', manager, F=w, r=r, G=gr, M=ma)
    kind = _g(lim, 'kind')
    v = None
    out = dict(limiter=limiter, kind=kind, falling_weight_N=round(w, 3), load_torque_at_rotor_Nm=round(t_load, 5))

    if kind == 'shorted-winding':
        mot = _find(manager, 'MotorCatalogEntry', _g(lim, 'motor_ref'))
        if mot is None:
            return dict(ok=False, status=422, knob='motor_ref', error='no MotorCatalogEntry %r' % _g(lim, 'motor_ref'))
        th, ia = _num(_g(mot, 'holding_torque_nm')), _num(_g(mot, 'rated_current_a'))
        rr, lh = _num(_g(mot, 'phase_resistance_ohm')), _num(_g(mot, 'phase_inductance_mh'))
        n, step = _num(_g(mot, 'phases')), _num(_g(mot, 'step_angle_deg'))
        if any(x is None or x <= 0 for x in (th, ia, rr, lh, n, step)):
            return dict(ok=False, status=422, knob='motor_ref',
                        error='the motor row lacks holding torque / current / R / L / phases / step angle')
        lh /= 1000.0
        p = 360.0 / (2 * n * step)  # electrical cycles per revolution: 50 for a 1.8 degree two-phase stepper
        k = eq('eq-mech-stepper-phase-torque-constant', manager, T=th, I=ia)
        gaps.append('holding condition as catalogued: %r; k assumes both phases on at rated current'
                    % (_g(mot, 'holding_condition') or 'not stated'))
        gaps.append('commercial motor data (D-mbl-7); detent torque and friction only add braking (ignored)')
        peak = eq('eq-mech-shorted-winding-peak-torque', manager, n=n, k=k, p=p, L=lh)
        mg = peak / t_load
        out.update(motor=_g(mot, 'name'), torque_constant_Nm_per_A=round(k, 5), electrical_cycles_per_rev=p,
                   peak_braking_torque_Nm=round(peak, 5), peak_at_rotor_rad_s=round(rr / (p * lh), 3))
        checks.append(dict(check='no runaway: peak braking torque / load torque >= %g' % sf, margin=round(mg, 3),
                           status='derived-ok' if mg >= sf else 'fails',
                           basis='eq-mech-shorted-winding-peak-torque: above the peak the braking falls with '
                                 'speed and the load accelerates'))
        if mg > 1:
            wr = eq('eq-mech-shorted-winding-terminal-speed', manager, n=n, k=k, R=rr, T=t_load, p=p, L=lh)
            v = eq('eq-mech-load-speed-from-rotor', manager, w=wr, r=r, G=gr, M=ma)
            out['terminal_rotor_rad_s'] = round(wr, 4)
        else:
            checks.append(dict(check='terminal speed', status='fails', why='the load torque is above the peak '
                                                                          'braking torque: it runs away'))
    elif kind == 'eddy-disc':
        br, pb = _prop(manager, geo.get('magnet_material'), 'b_r_t')
        sig, ps = _prop(manager, geo.get('disc_material'), 'sigma_s_m')
        br, sig = _num(br), _num(sig)
        if br is None or sig is None:
            return dict(ok=False, status=422, knob='geometry_json',
                        error='needs magnet_material with b_r_t and disc_material with sigma_s_m')
        for ref, pv in ((geo.get('magnet_material'), pb), (geo.get('disc_material'), ps)):
            if pv in ('textbook-prior', 'literature-est', 'plan-knob'):
                gaps.append('%s value is %s: measure it on the parts used' % (ref, pv))
        t = geo['disc_thickness_mm'] / 1000.0
        bg = eq('eq-mech-pm-gap-flux-pair', manager, B=br, h=geo['magnet_thickness_mm'],
                s=geo['disc_thickness_mm'] + 2 * geo.get('air_gap_mm', 0.5))
        area = geo['poles'] * geo['pole_area_mm2'] / 1e6
        rp = geo['pole_radius_mm'] / 1000.0
        f = _num(geo.get('return_path_factor'), 0.5)
        gaps.append('return-path factor %g is a knob (0.3-0.6 for poles well inside the disc): confirm with the '
                    'mpe eddy FEM or a spin-down test' % f)
        gaps.append('gap flux %.3f T is an upper bound (no leakage or fringing)' % bg)
        c_rot = eq('eq-mech-eddy-disc-damping', manager, f=f, g=sig, t=t, B=bg, A=area, R=rp)
        c_lin = eq('eq-mech-reflected-linear-damping', manager, c=c_rot, G=gr, M=ma, r=r)
        v = w / c_lin
        vc = eq('eq-mech-eddy-critical-speed', manager, u=MU0, g=sig, t=t)
        pole_speed = v / r * gr * ma * rp
        out.update(gap_flux_T=round(bg, 4), rotational_damping_Nms=round(c_rot, 6),
                   load_damping_N_s_per_m=round(c_lin, 2), critical_pole_speed_m_s=round(vc, 3),
                   pole_speed_at_terminal_m_s=round(pole_speed, 4))
        checks.append(dict(check='low-speed regime: pole speed <= half the critical speed',
                           ratio=round(pole_speed / vc, 4),
                           status='derived-ok' if pole_speed <= vc / 2 else 'unknown',
                           why='above it the eddy field pushes the magnet field out and the linear law '
                               'over-predicts the braking'))
        checks.append(dict(check='always on: a one-way clutch keeps it from dragging on the lift', status='unknown',
                           why='the clutch is a part to choose; its holding torque must exceed the braking '
                               'torque at the target speed'))
    else:
        return dict(ok=False, status=422, knob='kind', error='kind must be shorted-winding or eddy-disc')

    if v is not None:
        mg = target / v if v > 0 else float('inf')
        checks.append(dict(check='terminal speed x %g <= target %g mm/s' % (sf, target * 1000),
                           terminal_speed_mm_s=round(v * 1000, 3), margin=round(mg, 3),
                           status='derived-ok' if mg >= sf else 'fails'))
        out.update(terminal_speed_mm_s=round(v * 1000, 3), catch_energy_at_terminal_J=round(
            eq('eq-mech-catch-energy-limited', manager, m=m_fall, v=v, g=G, s=0.0), 5),
            limiter_damping_needed_N_s_per_m=round(eq('eq-mech-limiter-damping', manager, m=m_fall, g=G,
                                                      v=target), 2))
    status = worst([c['status'] for c in checks])
    proof = dict(what='release the max net load with the power off and time the descent over a measured '
                      'distance', pass_=['steady speed <= target / %g' % sf, 'no acceleration through the run'],
                 repeats=5)
    out.update(checks=checks, gaps=list(dict.fromkeys(gaps)), proof_test=proof, status=status, safety_factor=sf)
    if isinstance(lim, dict):
        lim.update(status=status, result_json=json.dumps(out, sort_keys=True))
    else:
        lim.status = status
        lim.result_json = json.dumps(out, sort_keys=True)
    persist(manager, 'mas-limiter-check %s' % limiter)
    return dict(ok=True, **out)
