"""
@module mech_axis_specs.custom.route_plan

mas-route-plan: every MechLiftRoute against one MechMotionSpec at a stated continuous shaft power; writes one
MechRouteFit per route and ranks the suited ones (arcs mas-6 / mas-10; D-mas-8, D-mas-13..16).

Policy only; every formula is an equation row:
- efficiency: a screw or worm stage from its thread and its material pair's dry kinetic friction (mech's
  eq-mech-leadscrew-efficiency; dry is conservative for lifting time and is named as a gap), sheave passes as q^n,
  and stated factors; a knob is used only where no derivation exists yet and is named in gaps;
- work up and down at the motor: a counterweight (set to the middle of the mass range) cancels the shared weight; a
  self-locking screw must be driven down (eq-mech-screw-lowering-work-ratio); a limiter-lowered route spends no
  motor work going down but descends no faster than its limiter speed (D-mas-13 / D-mas-14);
- times: the slower of the power-limited time and the spec's speed; a stroke (up and down) must fit the duty's time
  budget (60 / strokes per minute);
- hold: a route that holds by itself needs no catch; any other route names its lock, and its catch energy comes
  from the limiter speed plus the absorber stroke (D-mas-15), with the limiter damping it needs;
- suited envelope: the route's judged mass / height / strokes-per-hour limits (D-mas-16) and any geometric height
  limit;
- rank: suited routes by the least shaft power that meets the duty, then the shortest stroke.
"""
import json
import math

from mech_axis_specs.custom.axis_derive import G, _all, _find, _g, _num, _rng, persist, put
from mech_axis_specs.custom.axis_equations import eq
from mech_axis_specs.objects.axis._shared import PROV, loads, slug


def _prop(manager, ref, key):
    try:
        from composition.custom.data_refs import material_prop
        return material_prop(manager, ref, key)
    except Exception:  # noqa: BLE001
        return None, ''


def _screw(manager, st, gaps):
    """(efficiency, self-lock margin, lowering work ratio, mu') of one screw / worm stage"""
    fj, _p = _prop(manager, st.get('nut'), 'friction_json')
    pair = (fj or {}).get(st.get('screw')) if isinstance(fj, dict) else None
    mu = _num((pair or {}).get('mu_kinetic'))
    if mu is None:
        gaps.append('no friction held for %s on %s' % (st.get('nut'), st.get('screw')))
        return None, None, None, None
    alpha = math.radians(_num(st.get('flank_half_angle_deg'), 15.0))
    t = eq('eq-mech-screw-lead-tangent', manager, L=st['lead_mm'], D=st['mean_d_mm'])
    mup = mu / math.cos(alpha)
    from mech.mech_physics_equations_seed import mech_eq
    eta = mech_eq('eq-mech-leadscrew-efficiency', manager, t=t, mu=mup)
    margin = eq('eq-mech-screw-self-lock-margin', manager, mu=mu, alpha=alpha, t=t)
    ratio = eq('eq-mech-screw-lowering-work-ratio', manager, mu=mup, t=t) if mup > t else 0.0
    gaps.append('%s / %s thread: dry kinetic friction %g (lubricated is lower: faster, but self-locks less)'
                % (st.get('screw'), st.get('nut'), mu))
    return eta, margin, ratio, mup


def chain_efficiency(manager, drv, gaps):
    """(efficiency, self-lock margin or None, lowering work ratio, derivable) of a route's drive_json 'efficiency'
    stages: screws / worms from thread + dry pair friction, sheave passes q^n, stated factors (named knobs)."""
    eta, lower_ratio, margin, ok = 1.0, 0.0, None, True
    for st in drv.get('efficiency', []):
        if st.get('kind') == 'screw':
            e, mg, ratio, _mu = _screw(manager, st, gaps)
            if e is None:
                ok = False
                continue
            eta *= e
            margin = mg if margin is None else min(margin, mg)
            lower_ratio = max(lower_ratio, ratio)
        elif st.get('kind') == 'sheaves':
            eta *= eq('eq-mech-tackle-efficiency', manager, q=st['q'], n=st['passes'])
            gaps.append('%d sheave passes at %g each: %s' % (st['passes'], st['q'], st.get('basis', 'knob')))
        else:
            eta *= st['value']
            gaps.append('efficiency factor %g: %s' % (st['value'], st.get('basis', 'knob')))
    return eta, margin, lower_ratio, ok


def scissor_reach_mm(drv):
    """n L (sin t_max - sin t_min) of a scissor transmission, mm; None for any other route"""
    tx = drv.get('transmission') or {}
    if tx.get('kind') != 'scissor':
        return None
    return eq('eq-mech-scissor-height', None, n=_num(tx.get('stages'), 1.0), L=_num(tx.get('arm_mm'), 0.0),
              t=math.radians(_num(tx.get('angle_max_deg'), 50.0))) - eq(
        'eq-mech-scissor-height', None, n=_num(tx.get('stages'), 1.0), L=_num(tx.get('arm_mm'), 0.0),
        t=math.radians(_num(tx.get('angle_min_deg'), 10.0)))


def fit(manager, spec, route, power, sf=2.0):
    gaps, reasons = [], []
    drv = loads(_g(route, 'drive_json'), {}) or {}
    suited = loads(_g(route, 'suited_json'), {}) or {}
    comps = loads(_g(route, 'components_json'), {}) or {}
    m_lo, m_hi = _rng(_g(spec, 'mass_kg_json'), 'moving mass', gaps, zero_ok=False)
    h = _num(_g(spec, 'travel_mm'), 0.0) / 1000.0
    v_spec = (_num(_g(spec, 'speed_max_mm_s'), 0.0) or 0.0) / 1000.0
    spm = _num((loads(_g(spec, 'duty_json'), {}) or {}).get('strokes_per_min'))
    budget = 60.0 / spm if spm else None
    sph = spm * 60 if spm else None
    if _g(route, 'state') == 'deferred':
        return 'deferred', {}, [_g(route, 'notes') or 'deferred'], gaps

    # --- efficiency -----------------------------------------------------------------------------------------
    eta, margin, lower_ratio, ok = chain_efficiency(manager, drv, gaps)
    if not ok:
        return 'not-suited', {}, ['efficiency not derivable'], gaps

    # --- work and time ----------------------------------------------------------------------------------------
    cw = (m_lo + m_hi) / 2.0 if drv.get('counterweight') else 0.0
    e_up = eq('eq-mech-lift-energy', manager, m=max(m_hi - cw, 0.0), g=G, h=h)
    e_cw = eq('eq-mech-lift-energy', manager, m=max(cw - m_lo, 0.0), g=G, h=h)
    w_up = e_up / eta
    if drv.get('lowering') == 'powered':
        w_down = eq('eq-mech-lift-energy', manager, m=m_hi, g=G, h=h) * lower_ratio + e_cw / eta
        v_down_cap = v_spec
    else:
        w_down = e_cw / eta
        v_lim = _num(drv.get('limiter_speed_mm_s'), 50.0) / 1000.0
        # an always-on limiter (eddy disc) caps every descent; one that acts only unpowered (shorted windings)
        # leaves the normal, motor-controlled descent at the spec's speed
        v_down_cap = (min(v_spec, v_lim) if v_spec else v_lim) if drv.get('limiter_always_on') else v_spec
    t_up = max(eq('eq-mech-lift-time-power', manager, E=e_up, eta=eta, P=power) if e_up else 0.0,
               h / v_spec if v_spec else 0.0)
    t_down = max(w_down / power if w_down else 0.0, h / v_down_cap if v_down_cap else 0.0)
    stroke = t_up + t_down
    p_need = (w_up + w_down) / budget if budget else None
    nums = dict(chain_efficiency=round(eta, 4), counterweight_kg=round(cw, 2) if cw else None,
                work_up_motor_J=round(w_up, 2), work_down_motor_J=round(w_down, 2), time_up_s=round(t_up, 2),
                time_down_s=round(t_down, 2), stroke_s=round(stroke, 2),
                duty_budget_s=round(budget, 2) if budget else None,
                shaft_power_needed_W=round(p_need, 2) if p_need is not None else None, shaft_power_W=power)

    # --- hold, limiter, catch -------------------------------------------------------------------------------
    holds = drv.get('holds_unpowered')
    if holds == 'self-locking-screw':
        nums['self_lock_margin'] = round(margin, 3) if margin is not None else None
        if margin is None or margin < sf:
            reasons.append('the screw does not self-lock with margin %g (%s): it would need a lock' % (
                sf, nums['self_lock_margin']))
            ok = False
        else:
            nums['holds_unpowered'] = True
            reasons.append('holds by itself (self-lock margin %.2f); lowers only when driven' % margin)
    else:
        nums['holds_unpowered'] = False
        net = max(abs(m_hi - cw), abs(cw - m_lo)) if cw else m_hi
        v_lim = _num(drv.get('limiter_speed_mm_s'), 50.0) / 1000.0
        s_abs = _num(drv.get('absorber_stroke_mm'), 5.0) / 1000.0
        nums.update(lock=comps.get('hold'), limiter=comps.get('limiter'), net_falling_kg=round(net, 2),
                    limiter_speed_mm_s=v_lim * 1000, limiter_damping_N_s_per_m=round(eq(
                        'eq-mech-limiter-damping', manager, m=net, g=G, v=v_lim), 1),
                    catch_energy_J=round(eq('eq-mech-catch-energy-limited', manager, m=net, v=v_lim, g=G, s=s_abs), 3),
                    free_drop_energy_J_unlimited=round(eq('eq-mech-drop-energy', manager, m=net, g=G,
                                                          d=_num(drv.get('lock_pitch_mm'), 20.0) / 1000.0), 3))
        reasons.append('held by %s; lowered by %s at <= %g mm/s; catch %.3f J instead of %.3f J free-drop' % (
            comps.get('hold'), comps.get('lower'), v_lim * 1000, nums['catch_energy_J'],
            nums['free_drop_energy_J_unlimited']))

    # --- envelope and duty ----------------------------------------------------------------------------------
    hmm = h * 1000
    if _num(suited.get('mass_kg_max')) is not None and m_hi > suited['mass_kg_max']:
        reasons.append('mass %g kg is above this route\'s %g kg' % (m_hi, suited['mass_kg_max']))
        ok = False
    if _num(suited.get('height_mm_max')) is not None and hmm > suited['height_mm_max']:
        reasons.append('lift %g mm is above this route\'s %g mm' % (hmm, suited['height_mm_max']))
        ok = False
    reach = scissor_reach_mm(loads(_g(route, 'drive_json'), {}) or {})
    if reach is not None and hmm > reach:
        reasons.append('lift %g mm is above this scissor\'s geometric reach %.0f mm: more stages or longer arms'
                       % (hmm, reach))
        ok = False
    if _num(suited.get('height_mm_min')) is not None and hmm < suited['height_mm_min']:
        reasons.append('lift %g mm is below this route\'s %g mm' % (hmm, suited['height_mm_min']))
        ok = False
    if sph is not None and _num(suited.get('strokes_per_hour_max')) is not None and sph > suited['strokes_per_hour_max']:
        reasons.append('%g strokes/h is above this route\'s %g' % (sph, suited['strokes_per_hour_max']))
        ok = False
    t_min = (h / v_spec if v_spec else 0.0) + (h / v_down_cap if v_down_cap else 0.0)
    nums['stroke_at_unlimited_power_s'] = round(t_min, 2)
    if budget is not None and stroke > budget:
        if t_min > budget:
            reasons.append('even with unlimited power a stroke takes %.1f s (speed limits); the duty allows %.1f s'
                           % (t_min, budget))
        else:
            reasons.append('a stroke takes %.1f s at %g W; the duty allows %.1f s (needs at least ~%.1f W)' % (
                stroke, power, budget, p_need or 0))
        ok = False
    gaps.append('suited envelope is a judgement (D-mas-16)')
    gaps.append('acceleration power is not included (lift work only); a counterweight adds inertia to every move')
    return ('suited' if ok else 'not-suited'), nums, reasons, list(dict.fromkeys(gaps))


def route_plan(manager, spec='', shaft_power_W='', **_):
    sp = _find(manager, 'MechMotionSpec', spec)
    if sp is None:
        return dict(ok=False, status=404, knob='spec', error='no MechMotionSpec %r' % spec)
    p = _num(shaft_power_W)
    if p is None or p <= 0:
        return dict(ok=False, status=400, knob='shaft_power_W',
                    error='give the continuous shaft power the drive can deliver, W (D-mas-8: from its rating)')
    m_lo, m_hi = _rng(_g(sp, 'mass_kg_json'), 'moving mass', [], zero_ok=False)
    if m_hi is None:
        return dict(ok=False, status=422, knob='spec', error='the spec has no moving mass range')
    rows, written = [], []
    for r in sorted(_all(manager, 'MechLiftRoute'), key=lambda x: _g(x, 'name')):
        verdict, nums, reasons, gaps = fit(manager, sp, r, p)
        rows.append(dict(route=_g(r, 'name'), verdict=verdict, numbers=nums, reasons=reasons, gaps=gaps))
    suited = sorted([x for x in rows if x['verdict'] == 'suited'],
                    key=lambda x: (x['numbers'].get('shaft_power_needed_W') or 0, x['numbers'].get('stroke_s') or 0))
    for i, x in enumerate(suited, 1):
        x['rank'] = i
    for x in rows:
        put(manager, 'MechRouteFit', dict(
            name='mas-fit-%s-%s' % (slug(spec), slug(x['route'])), spec_ref=spec, route_ref=x['route'],
            shaft_power_W=p, verdict=x['verdict'], rank=x.get('rank', 0),
            numbers_json=json.dumps(x['numbers'], sort_keys=True), reasons_json=json.dumps(x['reasons']),
            gaps_json=json.dumps(x['gaps']), provenance_id=PROV, notes=''), written)
    persist(manager, 'mas-route-plan %s' % spec)
    return dict(ok=True, spec=spec, shaft_power_W=p, ranking=[x['route'] for x in suited],
                routes={x['route']: x for x in rows}, written=len(written))
