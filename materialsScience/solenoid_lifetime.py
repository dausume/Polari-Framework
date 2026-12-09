"""
@module materialsScience.solenoid_lifetime

Continuous-operation life of a solenoid actuator (arc swa, Dustin 2026-12-07): "we want to find what the longest time we
can get it to work without failure ... the initial goal is for it to work for at least 1 week without failure while
running continuously."

Every failure mechanism gives a time to failure under continuous operation at the given operating point. The device
life is the shortest. A mechanism without data is a named GAP and is never counted as a pass: with any GAP open the
verdict is 'not proven', whatever the computed lives are.

Mechanisms (each one function, inputs explicit, sources in the result):
  thermal-limit   steady hot spot against every hard temperature limit: over it, life 0
  creep           each printed member under a sustained stress: Findley power law from the 3 h data, time until its
                  creep displacement reaches the functional limit (CREEP_LIMIT_FRACTION of the smallest clearance
                  it can close)
  enamel          insulation thermal ageing: Arrhenius from the thermal index (life TI_HOURS at TI), halving
                  interval HIC
  adhesive        the gap fill held below its glass transition (KNOB margin)
  wear            Archard wear of the bore liner by the sliding plunger; depth until the clearance has grown by the
                  allowed amount
  stop-impact     the plunger hitting the stop each stroke: elastic impact stress against the fatigue limit
  wire-cycling    per-pulse temperature swing of the winding (thermal strain per cycle)
  return          the return element (spring or load): GAP until one is specified
"""
import math

HOURS_PER_WEEK = 168.0
GOAL_H = HOURS_PER_WEEK                  # Dustin 2026-12-07: at least 1 week continuous
CREEP_LIMIT_FRACTION = 0.1               # KNOB, ASSUMED: creep may close at most 10 % of the smallest clearance
TG_MARGIN_K = 10.0                       # KNOB, ASSUMED: gap fill hot spot at least this far below its Tg
WEAR_CLEARANCE_GROWTH = 1.0              # KNOB, ASSUMED: failure when wear has doubled the radial clearance
SIDE_LOAD_FRACTION_HIGH = 0.1            # KNOB, ASSUMED: upper side load = this fraction of the mean axial force


def _res(mech, life_h, basis, status='computed', **kw):
    return dict({'mechanism': mech, 'life_h': life_h, 'status': status, 'basis': basis}, **kw)


def thermal_limit(hot_c, limits):
    """limits: [(name, limit_C)]. Over any limit: life 0 (steady state is reached in minutes)."""
    over = [(n, l) for n, l in limits if hot_c > l]
    return _res('thermal-limit', 0.0 if over else math.inf,
                'steady hot spot %.1f C vs %s' % (hot_c, ', '.join('%s %g C' % (n, l) for n, l in limits)),
                over=over)


def creep_life(member, sigma_pa, e3h, n, r_m, clearance_m, temp_c, source):
    """Findley: eps(t) = e3h (t / 3 h)^n at this stress. Life = t at which eps r reaches
    CREEP_LIMIT_FRACTION x clearance."""
    if sigma_pa <= 0 or e3h <= 0:
        return _res('creep:%s' % member, math.inf, 'no sustained stress')
    u_lim = CREEP_LIMIT_FRACTION * clearance_m
    t = 3.0 * (u_lim / (e3h * r_m)) ** (1.0 / n)
    u_week = e3h * (GOAL_H / 3.0) ** n * r_m
    return _res('creep:%s' % member, t,
                '%.2f MPa at %g C: 3 h strain %.4f %%, Findley n %.2f (EXTRAPOLATED past 3 h), radius %.2f mm; limit '
                '%.0f %% of the %.3f mm clearance = %.4f mm; after 1 week it has crept %.5f mm (%s)' % (
                    sigma_pa / 1e6, temp_c, e3h * 100, n, r_m * 1e3, CREEP_LIMIT_FRACTION * 100, clearance_m * 1e3,
                    u_lim * 1e3, u_week * 1e3, source), u_week_m=u_week, u_limit_m=u_lim)


def enamel_life(hot_c, ti_c, ti_hours, hic_k, source):
    """Thermal endurance: life(T) = ti_hours x 2^((TI - T) / HIC) (the IEC 60216 halving-interval form)."""
    if None in (ti_c, ti_hours, hic_k):
        return _res('enamel', None, 'thermal index / halving interval not cited: GAP', status='gap')
    return _res('enamel', ti_hours * 2 ** ((ti_c - hot_c) / hic_k),
                'thermal index %g C (%g h), halving interval %g K, at %.1f C (%s)' % (
                    ti_c, ti_hours, hic_k, hot_c, source))


def adhesive_life(hot_c, tg_c, name, source):
    ok = hot_c <= tg_c - TG_MARGIN_K
    return _res('adhesive', math.inf if ok else 0.0,
                '%s hot spot %.1f C vs Tg %g C - %g K margin (KNOB) (%s)' % (name, hot_c, tg_c, TG_MARGIN_K, source))


def wear_life(k_mm3_Nm, side_load_N, stroke_m, strokes_per_s, contact_len_m, contact_w_m, clearance_m, source,
              label=''):
    """Archard: V = k F s. The worn volume spreads over the liner's contact band (contact_len x contact_w); depth =
    V / area. Life = time until depth = WEAR_CLEARANCE_GROWTH x clearance."""
    if k_mm3_Nm is None:
        return _res('wear%s' % label, None, 'specific wear rate not cited: GAP', status='gap')
    k = k_mm3_Nm * 1e-9                                  # m^3 / N m
    s_per_h = 2 * stroke_m * strokes_per_s * 3600.0       # out and back
    depth_per_h = k * side_load_N * s_per_h / (contact_len_m * contact_w_m)
    lim = WEAR_CLEARANCE_GROWTH * clearance_m
    return _res('wear%s' % label, lim / depth_per_h if depth_per_h > 0 else math.inf,
                'k %.3g mm^3/Nm, side load %.3g N, %.1f m sliding per hour, contact band %.1f x %.2f mm: depth %.3g um '
                'per week vs limit %.0f um (%s)' % (k_mm3_Nm, side_load_N, s_per_h, contact_len_m * 1e3,
                                                   contact_w_m * 1e3, depth_per_h * GOAL_H * 1e6, lim * 1e6, source))


def stop_impact_life(v_ms, E_pa, rho, fatigue_limit_pa, basquin=None, strokes_per_s=1.0, source=''):
    """1-D elastic impact of flat faces: sigma = v sqrt(E rho) (an upper bound: real faces are not perfectly flat
    and the stop is compliant). Below the fatigue limit: no fatigue failure; above it, Basquin (sigma_f', b) if
    given, else GAP."""
    if v_ms is None or fatigue_limit_pa is None:
        return _res('stop-impact', None, 'impact speed or fatigue limit missing: GAP', status='gap')
    sig = v_ms * math.sqrt(E_pa * rho)
    if sig <= fatigue_limit_pa:
        return _res('stop-impact', math.inf, 'impact %.2f m/s: stress %.0f MPa <= fatigue limit %.0f MPa (%s)' % (
            v_ms, sig / 1e6, fatigue_limit_pa / 1e6, source), sigma_pa=sig)
    if not basquin:
        return _res('stop-impact', None, 'impact stress %.0f MPa > fatigue limit %.0f MPa and no S-N curve: GAP' % (
            sig / 1e6, fatigue_limit_pa / 1e6), status='gap', sigma_pa=sig)
    sf, b = basquin
    n2 = (sig / sf) ** (1.0 / b)
    return _res('stop-impact', n2 / 2 / strokes_per_s / 3600.0, 'impact stress %.0f MPa, Basquin (%s)' % (
        sig / 1e6, source), sigma_pa=sig)


def wire_cycling(pulse_J, heat_cap_J_K, alpha_cu=16.5e-6):
    """Per-pulse temperature swing of the winding (adiabatic over the pulse: an upper bound) and its thermal strain.
    No life is claimed: reported as a magnitude only."""
    dT = pulse_J / heat_cap_J_K
    return _res('wire-cycling', math.inf, 'per pulse %.3f J into %.2f J/K: swing <= %.3f K, thermal strain %.2g '
                                          '(reported, no fatigue curve applied)' % (pulse_J, heat_cap_J_K, dT,
                                                                                   alpha_cu * dT),
                swing_K=dT)


def device_life(mechs):
    comp = [m for m in mechs if m['status'] == 'computed' and m['life_h'] is not None]
    gaps = [m for m in mechs if m['status'] == 'gap']
    lim = min(comp, key=lambda m: m['life_h']) if comp else None
    life = lim['life_h'] if lim else None
    if life is not None and life < GOAL_H:
        verdict = 'fails the 1-week goal'
    elif gaps:
        verdict = 'not proven (%d mechanism(s) without data)' % len(gaps)
    else:
        verdict = 'meets the 1-week goal'
    return {'life_h': life, 'limiting': lim['mechanism'] if lim else None, 'goal_h': GOAL_H, 'verdict': verdict,
            'gaps': [m['mechanism'] for m in gaps], 'mechanisms': mechs}
