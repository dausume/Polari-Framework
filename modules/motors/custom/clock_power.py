"""
@module motors.custom.clock_power

Arc cjg: how long a clock runs DIRECTLY from one cell through a discrete-logic drive (no microcontroller, no
regulator). Reads the ClockCellDefinition and ClockDriverCircuitDefinition rows (live rows when a manager holds them,
else the seed rows of motors.clock_power_data), and composes:

  coil current   i = (V_cell - drop(i)) / R(T), solved together, drop(i) interpolated in the driver's cited
                 VCE(sat) table (both ends at forced gain 10); below the lowest point the drop is held at that
                 point (conservative for the coil current), above the highest the end slope is extended; both are
                 flagged
  supply current during a pulse = i + the base drive of the conducting transistors (and their pre-drivers)
  mean current   pulse charge x rate + the standing current the datasheets bound (timebase ICC max + CPD V f);
                 the oscillator's linear bias and the uncited chips' ICC are NAMED, not added, so every life here
                 is an UPPER bound until a bench measurement
  life           C (1 - s y) = I_mean x 8766 h x y  ->  y = C / (I_mean x 8766 + C s), at the maker's capacity range
                 (s the stated self-discharge bound per year)
  gates          the base drive a logic output can give (cited at 3.0 V), the cell's pulse rating (pulses up to the
                 stated pulse length) or continuous rating, the
                 parts' minimum supply against the cell's lowest closed-circuit voltage

The coil is treated as settled within the pulse (tau = L/R is microseconds to a millisecond against a 7.8 to 62.5 ms
pulse); an inductance-limited coil is the campaign adapter's job (it reports pulse/tau).

@consumers motors.custom.campaign_lavet, motors.custom.campaign_solenoid_task (supply corners), the
motors-clock-battery-life analysis, motors.clock_power_selftest
"""
import json

ALPHA_CU = 0.00393
HOURS_PER_YEAR = 8766.0


def _rows(manager, cls):
    tables = getattr(manager, 'objectTables', None) or {}
    t = tables.get(cls) or {}
    return list(t.values()) if isinstance(t, dict) else list(t)


def _row(manager, cls, name, seed):
    for r in _rows(manager, cls):
        if getattr(r, 'name', '') == name:
            return {k: getattr(r, k) for k in seed[0] if hasattr(r, k)}
    for r in seed:
        if r['name'] == name:
            return dict(r)
    return None


def cell(name, manager=None):
    from motors.clock_power_data import SEED_CLOCK_CELLS
    return _row(manager, 'ClockCellDefinition', name, SEED_CLOCK_CELLS)


def driver(name, manager=None):
    from motors.clock_power_data import SEED_CLOCK_DRIVERS
    return _row(manager, 'ClockDriverCircuitDefinition', name, SEED_CLOCK_DRIVERS)


def _j(v, default):
    if isinstance(v, (list, dict)):
        return v
    try:
        return json.loads(v or '')
    except (TypeError, ValueError):
        return default


def drop_v(drv, i_a):
    """switch drop at coil current i (A), linear in the cited table; (drop, inside_table)"""
    pts = sorted((p['i_ma'] * 1e-3, p['drop_v']) for p in _j(drv['drop_table_json'], []))
    if not pts:
        return 0.0, False
    if len(pts) == 1:
        return pts[0][1], False
    (i0, d0), (i1, d1) = pts[0], pts[-1]
    slope = (d1 - d0) / (i1 - i0)
    if i_a < i0:
        # below the lowest cited point the drop is held at that point's value: a larger drop than the real one, so
        # the coil current (and the stepping) is conservative; flagged as outside the table
        return d0, False
    if i_a > i1:
        return d1 + slope * (i_a - i1), False
    for (a, da), (b, db) in zip(pts, pts[1:]):
        if a <= i_a <= b:
            return da + (db - da) * (i_a - a) / (b - a), True
    return d1, False


def coil_current(v_cell, r_ohm, drv):
    """-> (i_a, drop_v, inside_table): i = (V - drop(i)) / R, by fixed point"""
    i = v_cell / r_ohm
    inside = True
    d = 0.0
    for _ in range(200):
        d, inside = drop_v(drv, i)
        i_new = max(v_cell - d, 0.0) / r_ohm
        if abs(i_new - i) < 1e-12:
            break
        i = 0.5 * (i + i_new)
    return i, d, inside


def standing_ua(drv, v):
    """the standing current the datasheets bound (uA), and what they leave unstated"""
    q = _j(drv['quiescent_json'], {})
    parts = _j(drv['parts_json'], [])
    tb = next((p for p in parts if 'icc_quiescent_ua' in (p.get('ratings') or {})), None)
    icc = cpd = None
    if tb:
        r = tb.get('ratings', {})
        icc = (r.get('icc_quiescent_ua') or {}).get('value')
        cpd = (r.get('cpd_pf') or {}).get('value')
    bound = (icc or 0.0) + ((cpd or 0.0) * 1e-12 * v * float(drv['crystal_hz']) * 1e6)
    return bound, list(q.get('not_stated', []))


def base_drive(drv, i_a):
    """base current per conducting switch (IC / gain, the forced gain the VCE(sat) maxima are stated at), what a
    logic output must give (divided by the gain once per pre-driver stage), and the extra supply current"""
    b = _j(drv['base_drive_json'], {})
    gain = float(b.get('forced_gain', 10))
    n_on = int(b.get('transistors_on', 1))
    stages = int(b.get('pre_driver_stages', 0))
    ib = i_a / gain
    logic = ib / gain ** stages
    extra = n_on * sum(ib / gain ** k for k in range(stages + 1))
    lim = b.get('logic_out_limit_ma')
    return dict(ib_ma=ib * 1e3, logic_ma=logic * 1e3, n_on=n_on, gain=gain, pre_driver_stages=stages,
                extra_supply_a=extra, limit_ma=lim,
                ok=(lim is None or logic * 1e3 <= float(lim) + 1e-9), basis=b.get('logic_out_basis', ''))


def pulse(drv, cl, v_cell, r20_ohm, t_c=20.0, pulse_ms=None):
    """one pulse at cell voltage v_cell: coil current, supply current, energy from the cell, and the gates"""
    r = r20_ohm * (1 + ALPHA_CU * (t_c - 20.0))
    i, d, inside = coil_current(v_cell, r, drv)
    bd = base_drive(drv, i)
    i_supply = i + bd['extra_supply_a']
    on_s = float(pulse_ms if pulse_ms is not None else drv['pulse_ms']) * 1e-3
    pulse_rated = cl['max_pulse_ma'] > 0 and cl['max_pulse_s'] > 0 and on_s <= cl['max_pulse_s']
    i_lim = cl['max_pulse_ma'] if pulse_rated else cl['max_continuous_ma']
    gates = [dict(gate='base drive from a logic output', ok=bd['ok'],
                  why='%.2f mA from the logic output (IC / %g, %d pre-driver stage(s)) vs %s mA (%s)' % (
                      bd['logic_ma'], bd['gain'], bd['pre_driver_stages'], bd['limit_ma'], bd['basis'])),
             dict(gate='cell current', ok=(i_lim < 0 or i_supply * 1e3 <= i_lim + 1e-9),
                  why='%.1f mA in a %.1f ms pulse vs the %s rating %s mA (%s)%s' % (
                      i_supply * 1e3, on_s * 1e3, 'pulse' if pulse_rated else 'continuous', i_lim, cl['name'],
                      '; the datasheet states the pulse rating per 1 s pulse, not its repetition rate'
                      if pulse_rated else ''))]
    return dict(v_cell=v_cell, r_ohm=r, i_coil_a=i, drop_v=d, drop_in_table=inside, v_coil=v_cell - d,
                i_supply_a=i_supply, on_s=on_s, charge_c=i_supply * on_s, energy_j=v_cell * i_supply * on_s,
                coil_energy_j=(v_cell - d) * i * on_s, gates=gates)


def life(cl, i_mean_a):
    """years at the cell's stated capacity range, self-discharge included"""
    sd = max(float(cl['self_discharge_frac_per_year']), 0.0)
    out = {}
    for k in ('capacity_low_mah', 'capacity_mah', 'capacity_high_mah'):
        c = float(cl.get(k, -1))
        if c <= 0:
            continue
        c_ah = c / 1000.0
        out[k] = round(c_ah / (i_mean_a * HOURS_PER_YEAR + c_ah * sd), 3)
    return out


def battery_life(manager=None, cell_name='cell:er14505-bobbin', driver_name='drv:lavet-hc-hbridge',
                 coil_r20_ohm=None, temp_c=20.0, steps_per_pulse=1, label='', pulse_ms=None):
    """the clock's life on one cell, at the cell's lowest and highest closed-circuit voltage"""
    cl, drv = cell(cell_name, manager), driver(driver_name, manager)
    if cl is None or drv is None:
        return dict(ok=False, refusal='no cell "%s" or driver "%s"' % (cell_name, driver_name))
    if coil_r20_ohm is None or float(coil_r20_ohm) <= 0:
        return dict(ok=False, refusal='coil_r20_ohm is required (the design\'s winding resistance at 20 C)')
    r20 = float(coil_r20_ohm)
    rate = float(drv['rate_hz'])
    corners, gates = {}, []
    for tag, v in (('ccv_low', cl['ccv_low_v']), ('ccv_high', cl['ccv_high_v'])):
        p = pulse(drv, cl, float(v), r20, temp_c, pulse_ms)
        sb, unstated = standing_ua(drv, float(v))
        i_mean = p['charge_c'] * rate + sb * 1e-6
        p.update(standing_bound_ua=round(sb, 3), mean_current_ua=round(i_mean * 1e6, 3),
                 pulse_share=round(p['charge_c'] * rate / i_mean, 4), life_years=life(cl, i_mean),
                 life_per_extra_10ua={k: round(v2 - life(cl, i_mean + 10e-6)[k], 3)
                                      for k, v2 in life(cl, i_mean).items()})
        corners[tag] = p
        gates += [dict(g, corner=tag) for g in p['gates']]
    gates.append(dict(gate='parts run at the lowest cell voltage', ok=float(drv['min_supply_v']) <= cl['ccv_low_v'],
                      why='parts rated from %.2f V; cell CCV low %.2f V' % (drv['min_supply_v'], cl['ccv_low_v'])))
    sb, unstated = standing_ua(drv, float(cl['ccv_high_v']))
    worst = min(min(c['life_years'].values()) for c in corners.values())
    return dict(ok=True, label=label, cell=cell_name, driver=driver_name, uses_microcontroller=drv[
        'uses_microcontroller'], coil_r20_ohm=r20, temp_c=temp_c, rate_hz=rate, pulse_ms=(pulse_ms if pulse_ms is not None else drv['pulse_ms']),
        corners=corners, gates=gates, all_gates_pass=all(g['ok'] for g in gates),
        worst_life_years=worst, unstated_standing=unstated,
        bound='UPPER bound on life: the standing current omits %d unstated item(s) (listed)' % len(unstated),
        evidence='derived from cited datasheet values; nothing measured',
        method='i = (V - drop(i)) / R(T); supply = i + base drive (pre-drivers included); mean = charge x rate + standing; '
               'years = C / (I x 8766 + C s)')


def clock_battery_life(manager=None, cell='cell:er14505-bobbin', driver='drv:lavet-hc-hbridge', coil_r20_ohm='',
                       temp_c='', label='', pulse_ms=''):
    """the motors-clock-battery-life analysis (blank parameters restored here, feedback-solution-blank-params)"""
    t = float(temp_c) if str(temp_c).strip() else 20.0
    r = float(coil_r20_ohm) if str(coil_r20_ohm).strip() else None
    pm = float(pulse_ms) if str(pulse_ms).strip() else None
    return battery_life(manager, cell or 'cell:er14505-bobbin', driver or 'drv:lavet-hc-hbridge', r, t,
                        label=label, pulse_ms=pm)
