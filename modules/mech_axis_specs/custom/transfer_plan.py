"""
@module mech_axis_specs.custom.transfer_plan

mas-transfer-plan (arc mas-9) and mas-sequence-check (arc mas-8).

mas-transfer-plan: every MechTransferRoute against a horizontal MechMotionSpec at a shaft power, ranked by the
power the duty needs. Rolling uses the pair's crr_max (open source only, D-mas-18; no value = unknown, pull test);
sliding uses the material pair's friction (kinetic to keep going, static to break away). Move force = resistance +
m a; time = trapezoid; power = F v / eta. Writes MechRouteFit rows.

mas-sequence-check: lift (mas-route-plan's fit), lock (mas-lock-check), limiter (mas-limiter-check, required when
the lift route cannot hold by itself, D-mas-14) and transfer, on one shaft power. D-mas-17: the transfer may only
run with the load on its lock and the lift drive unloaded, so the steps are lift -> engage lock -> settle onto the
lock -> transfer -> return -> lift off the lock -> release -> lower; the lock must be for the lift's spec and must
not fail. Status is the worst part.
"""
import json
import math

from mech_axis_specs.custom.axis_derive import G, _all, _find, _g, _num, _rng, persist, put
from mech_axis_specs.custom.axis_equations import eq
from mech_axis_specs.objects.axis._shared import PROV, loads, slug, worst


def _prop(manager, ref, key):
    try:
        from composition.custom.data_refs import material_prop
        return material_prop(manager, ref, key)
    except Exception:  # noqa: BLE001
        return None, ''


def _mu(manager, a, b, which):
    for x, y in ((a, b), (b, a)):
        fj, _p = _prop(manager, x, 'friction_json')
        pair = (fj or {}).get(y) if isinstance(fj, dict) else None
        v = _num((pair or {}).get(which))
        if v is not None:
            return v
    return None


def _mat(manager, ref):
    e, _p = _prop(manager, ref, 'youngs_modulus_gpa')
    nu, _p2 = _prop(manager, ref, 'poisson_ratio')
    y, py = _prop(manager, ref, 'yield_mpa')
    fc, _p3 = _prop(manager, ref, 'fatigue_class')
    y = _num(y)
    return _num(e), _num(nu), (y if y and y > 0 else None), py, str(fc or '').startswith('ductile')


def _capacity(manager, route, w, gaps, sf=2.0):
    """(status, numbers) of the wheels / skids carrying weight w (mas-2a): Hertz line / point / vee contact to first
    yield, or skid bearing pressure against yield; polymers add a creep unknown for the one-week hold."""
    wh = loads(_g(route, 'wheels_json'), {}) or {}
    if not wh:
        return 'unknown', dict(why='no wheel or skid geometry held for this route')
    n = _num(wh.get('count'), 1.0)
    share = _num(wh.get('share'), 1.25 if n > 3 else 1.0)
    per = w * share / n
    kind = wh.get('contact', 'line')
    if kind == 'none':
        return 'unknown', dict(why=wh.get('why', 'capacity not derivable from open data'), load_per_contact_N=round(
            per, 3))
    if kind == 'skid':
        ey, nuy, y, py, duct = _mat(manager, wh.get('material'))
        if y is None:
            return 'unknown', dict(why='%s has no yield held' % wh.get('material'))
        p = eq('eq-mech-bearing-pressure', manager, W=per, A=wh['area_mm2'] / 1e6)
        m = y * 1e6 / p
        out = dict(contact='skid', load_per_skid_N=round(per, 3), pressure_MPa=round(p / 1e6, 4),
                   margin=round(m, 3), status='derived-ok' if m >= sf else 'fails')
        if not duct:
            gaps.append('%s skids under a held load creep: the one-week hold is unknown' % wh.get('material'))
        return out['status'], out
    e1, n1, y1, p1, d1 = _mat(manager, wh.get('wheel_material'))
    e2, n2, y2, p2, d2 = _mat(manager, wh.get('rail_material'))
    if None in (e1, n1, e2, n2) or (y1 is None and y2 is None):
        return 'unknown', dict(why='E, Poisson ratio or yield missing for %s / %s' % (wh.get('wheel_material'),
                                                                                        wh.get('rail_material')))
    ys = min(v for v in (y1, y2) if v)
    es = eq('eq-mech-contact-modulus', manager, a=n1, E=e1 * 1e9, b=n2, F=e2 * 1e9)
    r = wh['radius_mm'] / 1000.0
    if kind == 'point':
        cap = eq('eq-mech-hertz-point-capacity', manager, R=r, k=1.60, sigma=ys * 1e6, E=es)
        load = per / _num(wh.get('balls_loaded'), 1.0)
    else:
        cap = eq('eq-mech-hertz-line-capacity', manager, L=wh['width_mm'] / 1000.0, R=r, k=1.67, sigma=ys * 1e6,
                 E=es)
        load = eq('eq-mech-vee-flank-load', manager, F=per, t=math.radians(wh.get('flank_half_angle_deg', 45))) \
            if kind == 'vee' else per
    m = cap / load
    out = dict(contact=kind, load_per_contact_N=round(load, 3), first_yield_N=round(cap, 3), margin=round(m, 3),
               contact_modulus_GPa=round(es / 1e9, 3), status='derived-ok' if m >= sf else 'fails',
               basis='Hertz %s contact to first yield (k = %s); per-wheel share %g' % (kind, '1.60' if kind ==
                                                                                       'point' else '1.67', share))
    if not (d1 and d2):
        gaps.append('a polymer wheel or rail creeps under a held load and heats when rolling fast: one-week hold '
                    'unknown')
    if out['status'] == 'fails':
        out['why'] = 'first yield at %.1f N per contact, load %.1f N x %g' % (cap, load, sf)
    gaps.append('rolling-contact fatigue (millions of passes) is not derived: first yield only')
    return out['status'], out


def transfer_fit(manager, spec, route, power):
    gaps, reasons = [], []
    if _g(route, 'state') == 'deferred':
        return 'deferred', {}, [_g(route, 'notes') or 'deferred'], gaps
    m_lo, m_hi = _rng(_g(spec, 'mass_kg_json'), 'moving mass', gaps, zero_ok=False)
    w = m_hi * G
    x = _num(_g(spec, 'travel_mm'), 0.0) / 1000.0
    v = (_num(_g(spec, 'speed_max_mm_s'), 0.0) or 0.0) / 1000.0
    a = _num(_g(spec, 'accel_max_m_s2'), 0.0) or 0.0
    drv = loads(_g(route, 'drive_json'), {}) or {}
    suited = loads(_g(route, 'suited_json'), {}) or {}
    eta = _num(drv.get('efficiency'), 0.9)
    gaps.append('drive efficiency %g: %s' % (eta, drv.get('efficiency_basis', 'plan-knob, not derived yet')))
    nums = dict(weight_N=round(w, 2))
    cap_status, cap = _capacity(manager, route, w, gaps)
    nums['capacity'] = cap
    if _g(route, 'support') == 'rolling':
        pair = _find(manager, 'MechRollingPair', _g(route, 'rolling_pair_ref'))
        c = _num(_g(pair, 'crr_max')) if pair is not None else None
        if c is None or c <= 0:
            return 'unknown', nums, ['no open rolling-resistance value for %s: measure it with a pull test (spring '
                                     'scale at steady speed, loaded)' % _g(route, 'rolling_pair_ref')], gaps
        res = eq('eq-mech-rolling-resistance-force', manager, c=c, W=w)
        nums.update(crr_used=c, resistance_N=round(res, 3), breakaway_N=round(res, 3))
        gaps.append('C_rr %g is the top of the open range (%s); wheel bearings, floor joints and debris add to it'
                    % (c, _g(pair, 'source')))
    else:
        mk = _mu(manager, _g(route, 'slide_material'), _g(route, 'slide_counter'), 'mu_kinetic')
        ms = _mu(manager, _g(route, 'slide_material'), _g(route, 'slide_counter'), 'mu_static')
        if mk is None:
            return 'unknown', nums, ['no friction held for %s on %s' % (_g(route, 'slide_material'),
                                                                        _g(route, 'slide_counter'))], gaps
        res = eq('eq-mech-sliding-friction-force', manager, mu=mk, W=w)
        brk = eq('eq-mech-sliding-friction-force', manager, mu=ms if ms is not None else mk, W=w)
        nums.update(mu_kinetic=mk, mu_static=ms, resistance_N=round(res, 3), breakaway_N=round(brk, 3))
    f = eq('eq-mech-move-force', manager, R=res, m=m_hi, a=a)
    f_peak = max(f, nums['breakaway_N'])
    p_cruise = eq('eq-mech-drive-power', manager, F=res, v=v, eta=eta)
    p_peak = eq('eq-mech-drive-power', manager, F=f_peak, v=v, eta=eta)
    t = eq('eq-mech-move-time-trapezoid', manager, x=x, v=v, a=a) if (v and a and x >= v * v / a) else \
        (2 * math.sqrt(x / a) if a else None)
    spm = _num((loads(_g(spec, 'duty_json'), {}) or {}).get('strokes_per_min'))
    budget = 60.0 / spm if spm else None
    nums.update(move_force_N=round(f, 3), peak_force_N=round(f_peak, 3), cruise_power_W=round(p_cruise, 3),
                peak_power_W=round(p_peak, 3), move_time_s=round(t, 3) if t else None,
                duty_budget_s=round(budget, 2) if budget else None, shaft_power_W=power,
                shaft_power_needed_W=round(p_peak, 3))
    ok = True
    if p_peak > power:
        reasons.append('peak power %.2f W (breakaway / acceleration at %g mm/s) is above %g W' % (p_peak, v * 1000,
                                                                                               power))
        ok = False
    if budget is not None and t is not None and 2 * t > budget:
        reasons.append('out and back takes %.1f s; the duty allows %.1f s' % (2 * t, budget))
        ok = False
    if _num(suited.get('mass_kg_max')) is not None and m_hi > suited['mass_kg_max']:
        reasons.append('mass %g kg is above this route\'s %g kg' % (m_hi, suited['mass_kg_max']))
        ok = False
    if _num(suited.get('travel_mm_max')) is not None and x * 1000 > suited['travel_mm_max']:
        reasons.append('travel %g mm is above this route\'s %g mm' % (x * 1000, suited['travel_mm_max']))
        ok = False
    if cap_status == 'fails':
        reasons.append('contact capacity: %s' % cap.get('why'))
        ok = False
    gaps.append('suited envelope is a judgement (D-mas-16)')
    if ok:
        reasons.append('moves %g kg with %.1f N (%.2f W peak)' % (m_hi, f_peak, p_peak))
        if cap_status == 'unknown':
            reasons.append('load capacity unknown: %s' % cap.get('why'))
            return 'unknown', nums, reasons, list(dict.fromkeys(gaps))
    return ('suited' if ok else 'not-suited'), nums, reasons, list(dict.fromkeys(gaps))


def transfer_plan(manager, spec='', shaft_power_W='', **_):
    sp = _find(manager, 'MechMotionSpec', spec)
    if sp is None:
        return dict(ok=False, status=404, knob='spec', error='no MechMotionSpec %r' % spec)
    if abs(_num(_g(sp, 'incline_deg'), 0.0)) > 5:
        return dict(ok=False, status=422, knob='spec', error='a transfer spec must be horizontal (incline <= 5 '
                                                             'degrees); use mas-route-plan for lifts')
    p = _num(shaft_power_W)
    if p is None or p <= 0:
        return dict(ok=False, status=400, knob='shaft_power_W', error='give the continuous shaft power, W')
    rows, written = [], []
    for r in sorted(_all(manager, 'MechTransferRoute'), key=lambda x: _g(x, 'name')):
        verdict, nums, reasons, gaps = transfer_fit(manager, sp, r, p)
        rows.append(dict(route=_g(r, 'name'), verdict=verdict, numbers=nums, reasons=reasons, gaps=gaps))
    suited = sorted([x for x in rows if x['verdict'] == 'suited'],
                    key=lambda x: (x['numbers'].get('shaft_power_needed_W') or 0, x['numbers'].get('move_time_s') or 0))
    for i, x in enumerate(suited, 1):
        x['rank'] = i
    for x in rows:
        put(manager, 'MechRouteFit', dict(
            name='mas-fit-%s-%s' % (slug(spec), slug(x['route'])), spec_ref=spec, route_ref=x['route'],
            shaft_power_W=p, verdict=x['verdict'], rank=x.get('rank', 0),
            numbers_json=json.dumps(x['numbers'], sort_keys=True), reasons_json=json.dumps(x['reasons']),
            gaps_json=json.dumps(x['gaps']), provenance_id=PROV, notes='mas-9 transfer'), written)
    persist(manager, 'mas-transfer-plan %s' % spec)
    return dict(ok=True, spec=spec, shaft_power_W=p, ranking=[x['route'] for x in suited],
                routes={x['route']: x for x in rows}, written=len(written))


_VERDICT_STATUS = {'suited': 'derived-ok', 'not-suited': 'fails', 'unknown': 'unknown', 'deferred': 'unknown'}


def sequence_check(manager, sequence='', **_):
    from mech_axis_specs.custom.limiter_check import limiter_check
    from mech_axis_specs.custom.lock_check import lock_check
    from mech_axis_specs.custom.route_plan import fit
    sq = _find(manager, 'MechLiftSequence', sequence)
    if sq is None:
        return dict(ok=False, status=404, knob='sequence', error='no MechLiftSequence %r' % sequence)
    p = _num(_g(sq, 'shaft_power_W'))
    need = dict(lift_spec_ref='MechMotionSpec', lift_route_ref='MechLiftRoute', lock_ref='MechLockDesign',
                transfer_spec_ref='MechMotionSpec', transfer_route_ref='MechTransferRoute')
    got = {k: _find(manager, c, _g(sq, k)) for k, c in need.items()}
    missing = [k for k, v in got.items() if v is None]
    if missing or not p:
        return dict(ok=False, status=422, knob='sequence', error='needs %s' % (missing or ['shaft_power_W']))
    parts, gaps = [], []
    lift_v, lift_n, lift_r, lift_g = fit(manager, got['lift_spec_ref'], got['lift_route_ref'], p)
    parts.append(dict(part='lift', ref=_g(sq, 'lift_route_ref'), status=_VERDICT_STATUS[lift_v], reasons=lift_r))
    from mech_axis_specs.custom.member_check import route_members
    mres, _mu = route_members(manager, got['lift_spec_ref'], got['lift_route_ref'])
    if mres:
        parts.append(dict(part='tension members', status='fails' if any(m['status'] == 'fails' for m in mres) else (
            'unknown' if any(m['status'] == 'unknown' for m in mres) else 'proven'),
            reasons=['%s %s: %.1f N working, %s' % (m['kind'], m['ref'], m['tension_N'], m['why']) for m in mres]))
    lk = lock_check(manager, lock=_g(sq, 'lock_ref'))
    parts.append(dict(part='lock', ref=_g(sq, 'lock_ref'), status=lk.get('status', 'unknown') if lk.get('ok')
                      else 'fails', reasons=[lk.get('error')] if not lk.get('ok') else []))
    if _g(got['lock_ref'], 'spec_ref') != _g(sq, 'lift_spec_ref'):
        parts.append(dict(part='lock matches the lift', status='fails',
                          reasons=['the lock is checked for %r, the lift is %r' % (_g(got['lock_ref'], 'spec_ref'),
                                                                                  _g(sq, 'lift_spec_ref'))]))
    holds = (loads(_g(got['lift_route_ref'], 'drive_json'), {}) or {}).get('holds_unpowered') == 'self-locking-screw'
    if _g(sq, 'limiter_ref'):
        lm = limiter_check(manager, limiter=_g(sq, 'limiter_ref'))
        parts.append(dict(part='speed limiter', ref=_g(sq, 'limiter_ref'),
                          status=lm.get('status', 'unknown') if lm.get('ok') else 'fails',
                          reasons=[lm.get('error')] if not lm.get('ok') else []))
    elif not holds:
        parts.append(dict(part='speed limiter', status='fails',
                          reasons=['the lift route cannot hold by itself and names no passive speed limiter '
                                   '(D-mas-14)']))
    tr_v, tr_n, tr_r, tr_g = transfer_fit(manager, got['transfer_spec_ref'], got['transfer_route_ref'], p)
    parts.append(dict(part='transfer', ref=_g(sq, 'transfer_route_ref'), status=_VERDICT_STATUS[tr_v], reasons=tr_r))
    gaps += lift_g + tr_g
    # steps (D-mas-17)
    lock_geo = loads(_g(got['lock_ref'], 'geometry_json'), {}) or {}
    settle_mm = _num(lock_geo.get('engagement_travel_mm')) or _num(lock_geo.get('hole_pitch_mm')) or \
        _num(lock_geo.get('tooth_pitch_mm')) or 0.0
    v_lift = (_num(_g(got['lift_spec_ref'], 'speed_max_mm_s'), 0.0) or 0.0)
    t_settle = settle_mm / v_lift if v_lift else None
    tm = lambda x: round(x, 2) if x is not None else None  # noqa: E731
    steps = [
        dict(step=1, what='lift to height (powered)', time_s=tm(lift_n.get('time_up_s')),
             energy_J=tm(lift_n.get('work_up_motor_J'))),
        dict(step=2, what='lock engages (spring)', guard='lock spring-engaged or the route self-locks'),
        dict(step=3, what='settle onto the lock: lower by at most one engagement travel (%g mm)' % settle_mm,
             time_s=tm(t_settle), guard='lift drive unloaded before any sideways move (D-mas-17)'),
        dict(step=4, what='transfer sideways', time_s=tm(tr_n.get('move_time_s')),
             force_N=tr_n.get('peak_force_N'), guard='only with the load on its lock'),
        dict(step=5, what='transfer back', time_s=tm(tr_n.get('move_time_s'))),
        dict(step=6, what='lift off the lock, release it (powered)', guard='drive takes the load before release'),
        dict(step=7, what='lower (powered or speed-limited, D-mas-13)', time_s=tm(lift_n.get('time_down_s')),
             energy_J=tm(lift_n.get('work_down_motor_J'))),
    ]
    total_t = sum(s_['time_s'] for s_ in steps if s_.get('time_s'))
    spm = _num((loads(_g(got['transfer_spec_ref'], 'duty_json'), {}) or {}).get('strokes_per_min'))
    if spm:
        budget = 60.0 / spm
        parts.append(dict(part='whole cycle within the transfer duty', budget_s=round(budget, 2),
                          status='derived-ok' if total_t <= budget else 'fails',
                          reasons=['cycle %.1f s against %.1f s' % (total_t, budget)]))
    status = worst([x['status'] for x in parts])
    res = dict(sequence=sequence, shaft_power_W=p, parts=parts, steps=steps, cycle_time_s=round(total_t, 2),
               interlocks=['transfer only with the load on its lock and the lift drive unloaded (D-mas-17)',
                           'release the lock only after the lift drive has taken the load',
                           'lowering is powered or speed-limited, never a drop (D-mas-13)'],
               gaps=list(dict.fromkeys(gaps)), status=status)
    if isinstance(sq, dict):
        sq.update(status=status, steps_json=json.dumps(steps), result_json=json.dumps(res, sort_keys=True))
    else:
        sq.status, sq.steps_json, sq.result_json = status, json.dumps(steps), json.dumps(res, sort_keys=True)
    persist(manager, 'mas-sequence-check %s' % sequence)
    return dict(ok=True, **res)
