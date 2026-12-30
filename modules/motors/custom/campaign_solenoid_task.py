"""
@module motors.custom.campaign_solenoid_task

Task-driven solenoid search adapter (arc srf step 1, sol-2; Dustin 2026-12-20: "search a parameter space when
optimizing a solenoid to a particular task"). The successor of sol-1 (campaign_solenoid, kept as the pilot's record):
nothing here is a named geometry or a fixed literal.

  the TASK     a SolenoidTaskDefinition row (stroke, load range, return force, pulse ceiling, period, supply + sag,
               current limit, envelope, ambient, winding limit). The campaign's fixed_json names it; resolve_fixed()
               reads the LIVE row (else the seed) into fixed['task'], so editing the row re-versions every result.
  the DESIGN   one dict of campaign parameters (ExperimentParameter rows, role design):
                 continuous   plunger_r_mm, window_depth_mm, coil_len_mm, pulse_on_ms, spring_N_m, preload_N
                 discrete     wire_d_mm
                 categorical  plunger_recipe, pole_recipe, housing_recipe, plate_recipe: a material recipe per PART
                              (motors.custom.material_recipe), the candidates being every recipe whose stack lies
                              along that part's flux (role_candidates); the orientation gate re-checks it.
               Anything not given takes the task's reference design (reference_design_json), never a literal here.
  conditions   load_N, supply_v, ambient_c corners, seeded from the task.

Gates (each with its reason): task pulse ceiling, return force (preload vs the task's least return force), winding
fit, geometry generator checks, envelope radius / length, material orientation per part, sourcing, supply current.
Screen / refine: the sol-1 physics chain (saturating axisymmetric table, co-energy transient at the hot resistance,
two-node thermal, wire-tolerance corners), with the stroke, supply, limits and spring from the task and design.
"""
import copy
import json
import math

NAME, VERSION = 'solenoid-task', 'sol-2'
MU0 = 4e-7 * math.pi
#: part id in the generated frame -> (design key of its recipe, flux direction through it)
FRAME_PARTS = {'pole': ('pole_recipe', 'axial'), 'housing': ('housing_recipe', 'axial'),
               'top-plate': ('plate_recipe', 'radial'), 'bottom-plate': ('plate_recipe', 'radial')}
PART_FLUX = {'plunger_recipe': 'axial', 'pole_recipe': 'axial', 'housing_recipe': 'axial', 'plate_recipe': 'radial'}
CONTROLS = ()
_TABLES = {}


def task_row(name, manager=None):
    """the SolenoidTaskDefinition named `name` as a dict: the live row when a manager holds it, else the seed"""
    from motors.solenoid_task_data import SEED_SOLENOID_TASKS
    fields = [k for k in SEED_SOLENOID_TASKS[0] if k not in ('is_prior', 'provenance_id', 'notes')]
    if manager is not None:
        row = next((r for r in (getattr(manager, 'objectTables', {}) or {}).get('SolenoidTaskDefinition', {}).values()
                    if getattr(r, 'name', '') == name), None)
        if row is not None:
            return {k: getattr(row, k, None) for k in fields}
    seed = next((t for t in SEED_SOLENOID_TASKS if t['name'] == name), None)
    return {k: seed[k] for k in fields} if seed else None


def resolve_fixed(manager, fixed):
    """design_space hook: put the task row's values into fixed (so they are part of every input version)"""
    out = dict(fixed or {})
    t = task_row(out.get('task', ''), manager)
    if t is None:
        raise ValueError('no SolenoidTaskDefinition %r' % out.get('task'))
    out['task_values'] = t
    return out


def role_candidates(part_key):
    """every recipe whose stack contains the flux direction of the part (and has a B-H curve to solve with)"""
    from motors.custom import material_recipe as MR
    out = []
    for name in MR.RECIPES:
        law, why = MR.region_law(MR.recipe(name), PART_FLUX[part_key])
        if law is not None:
            out.append(name)
    return out


def _gate(name, ok, why):
    return dict(gate=name, ok=ok, why=why)


def _task(fixed):
    t = (fixed or {}).get('task_values')
    if t is None:
        t = task_row((fixed or {}).get('task', ''))
    if t is None:
        raise ValueError('the campaign fixed values name no known task: %r' % (fixed or {}).get('task'))
    return t


def full_design(design, task):
    """the design with every unspecified key taken from the task's reference design"""
    ref = json.loads(task.get('reference_design_json') or '{}')
    d = {k: ref[k] for k in ('plunger_r_mm', 'window_depth_mm', 'coil_len_mm', 'wire_d_mm', 'pulse_on_ms',
                             'spring_N_m', 'preload_N') if k in ref}
    for part, key in (('plunger', 'plunger_recipe'), ('pole', 'pole_recipe'), ('housing', 'housing_recipe'),
                      ('plate', 'plate_recipe')):
        d[key] = (ref.get('recipes') or {}).get(part)
    d['geometry_base'] = ref.get('geometry_base')
    d['process'] = ref.get('process')
    d.update({k: v for k, v in design.items() if not k.startswith('_')})
    return d


def _geometry(d, task, turns=None, od=None):
    from materialsScience import solenoid_geometry as G
    p = copy.deepcopy(G.DESIGNS[d['geometry_base']])
    p.update(plunger_r_m=1e-3 * float(d['plunger_r_mm']), window_depth_m=1e-3 * float(d['window_depth_mm']),
             coil_len_m=1e-3 * float(d['coil_len_mm']), stroke_m=1e-3 * float(task['stroke_mm']),
             wire_d_m=1e-3 * float(d['wire_d_mm']), spring_N_m=float(d['spring_N_m']), preload_N=float(d['preload_N']))
    if turns is not None:
        p.update(turns=int(turns), wire_od_m=od)
    return p


def gates(design, fixed):
    from materialsScience import solenoid_geometry as G
    from motors.custom import material_recipe as MR, winding_process as W
    task = _task(fixed)
    d = full_design(design, task)
    out, der = [], {'design_full': d}
    missing = [k for k in PART_FLUX if not d.get(k)]
    if d.get('geometry_base') not in G.DESIGNS or missing:
        return [_gate('design', False, 'reference geometry %r unknown or recipes missing %s'
                      % (d.get('geometry_base'), missing))], der
    on_ms, pmax = float(d['pulse_on_ms']), float(task['pulse_max_ms'])
    out.append(_gate('task pulse ceiling', pmax < 0 or on_ms <= pmax + 1e-9,
                     'pulse %.1f ms vs the task ceiling %s' % (on_ms, '%.1f ms' % pmax if pmax >= 0 else 'not stated')))
    period = float(task['actuation_period_s'])
    out.append(_gate('pulse inside the period', period > 0 and on_ms * 1e-3 < period,
                     'pulse %.1f ms in a %.3g s period' % (on_ms, period)))
    rmin = float(task['return_force_min_n'])
    out.append(_gate('return force', rmin < 0 or float(d['preload_N']) >= rmin - 1e-12,
                     'spring preload %.3f N vs the least return force %s' % (
                         float(d['preload_N']), '%.3f N' % rmin if rmin >= 0 else 'not stated (no gate)')))
    base = _geometry(d, task)
    r_former = base['plunger_r_m'] + base['bore_clearance_m'] + base['spool_wall_m']
    usable = dict(build_m=base['window_depth_m'], traverse_m=base['coil_len_m'] - 2 * base['spool_flange_m'],
                  former_radius_m=r_former, lead_length_m=0.15)
    t_lim = float(task['insulation_limit_c'])
    wf = W.fit(usable, d['process'], {'wire_d_mm': float(d['wire_d_mm'])}, t_hot_c=t_lim if t_lim > 0 else None)
    der['winding'] = wf
    out.append(_gate('winding fit', bool(wf.get('buildable')), wf.get('refusal') or '%d turns, %d layers, R20 %.1f ohm'
                     % (wf['turns'], wf['layers'], wf['r_20c_ohm'])))
    if not all(g['ok'] for g in out):
        return out, der
    p = _geometry(d, task, wf['turns'], wf['wire']['od_m'])
    key = '_srf_%d' % id(p)
    G.DESIGNS[key] = p
    try:
        gen = G.generate(key, mass='derived')
    finally:
        G.DESIGNS.pop(key, None)
    bad = [c for c in gen.get('checks') or () if not c.get('ok')]
    out.append(_gate('geometry', bool(gen.get('ok')) and not bad,
                     gen.get('error') or '; '.join('%s (%s)' % (c['check'], c.get('detail', '')) for c in bad)
                     or 'generator checks pass'))
    if not gen.get('ok'):
        return out, der
    geo = gen['spec']['geometry']
    frame = geo['frame']
    r_out = max(f['r1'] for f in frame) * 1e3
    env_r, env_l = float(task['envelope_r_mm']), float(task['envelope_len_mm'])
    out.append(_gate('envelope radius', env_r < 0 or r_out <= env_r + 1e-9,
                     'housing outer r %.2f mm vs %s' % (r_out, '%.2f mm' % env_r if env_r >= 0 else 'not stated')))
    length = (max(f['z1'] for f in frame) - min(f['z0'] for f in frame)) * 1e3
    out.append(_gate('envelope length', env_l < 0 or length <= env_l + 1e-9,
                     'frame length %.2f mm vs %s' % (length, '%.2f mm' % env_l if env_l >= 0 else 'not stated')))
    laws, quals, probs = {}, {}, []
    parts = [('plunger', 'plunger_recipe', 'axial')] + [(f['id'],) + FRAME_PARTS[f['id']] for f in frame]
    for pid, key_, flux in parts:
        rec = MR.recipe(d[key_])
        if rec is None:
            probs.append('%s: unknown recipe %r' % (pid, d[key_]))
            continue
        law, why = MR.region_law(rec, flux)
        laws[pid], quals[pid] = law, MR.qualify(rec)
        if why:
            probs.append('%s: %s' % (pid, why))
    out.append(_gate('material orientation', not probs, '; '.join(probs) or 'every part\'s stack lies along its flux'))
    if probs:
        return out, der
    nl = [k for k, q in quals.items() if q['status'] == 'not-local']
    out.append(_gate('sourcing', not nl, 'not locally reproducible: %s' % nl if nl else
                     'every part\'s recipe is local-stock / local-make / commercial-order'))
    i_cold = float(task['supply_v']) / wf['r_20c_ohm']
    if task.get('driver_ref'):                        # arc cjg: the cited cell through the no-microcontroller drive
        from motors.custom import clock_power as CP
        cl, drv = CP.cell(task['cell_ref']), CP.driver(task['driver_ref'])
        v_hi = float(cl['ocv_v'] if cl['ocv_v'] > 0 else cl['ccv_high_v'])
        pz = CP.pulse(drv, cl, v_hi, wf['r_20c_ohm'], 20.0, float(d['pulse_on_ms']))
        i_cold = pz['i_coil_a']
        for g in pz['gates']:
            out.append(_gate(g['gate'], g['ok'], g['why'] + ' (at the open-circuit voltage)'))
        der.update(cell=cl, driver=drv)
    imax = float(task['supply_i_max_a'])
    out.append(_gate('controller / supply', imax < 0 or i_cold <= imax,
                     'cold current %.3f A vs %s' % (i_cold, '%.2f A' % imax if imax >= 0 else 'not stated')))
    der.update(gen_spec=gen['spec'], laws=laws, qualification={k: q['status'] for k, q in quals.items()},
               qualification_why={k: q['why'] for k, q in quals.items()},
               plunger_mass_kg=gen['spec']['plunger']['mass_kg'], i_cold_a=i_cold,
               eddy_tau_s=eddy_taus(d, gen['spec']))
    return out, der


def eddy_taus(d, spec):
    """lumped flux-diffusion time constants per part (first principles, as sol-1): a cylinder of radius a with axial
    flux tau = mu sigma a^2 / 2.405^2; a slab of thickness t tau = mu sigma (t/2)^2 / (pi^2 / 4). A laminated recipe
    uses its own gauge (a wire bundle: wire radius; sheets / strip / washers: sheet thickness); mu_r 1000 assumed,
    sigma from the frohlich-iron resistivity 1.19e-7 ohm m. A screening estimate, not the eddy network."""
    from motors.custom import material_recipe as MR
    sigma, mu = 1.0 / 1.19e-7, 1000.0 * MU0

    def tau(recipe, solid_cyl_r=None, solid_slab_t=None):
        lam = (MR.recipe(recipe) or {}).get('lamination')
        if lam:
            g = 1e-3 * float(lam['gauge_mm'])
            if lam['planes_contain'] == ['axial']:
                return mu * sigma * (g / 2) ** 2 / 2.405 ** 2
            return mu * sigma * (g / 2) ** 2 / (math.pi ** 2 / 4)
        if solid_cyl_r is not None:
            return mu * sigma * solid_cyl_r ** 2 / 2.405 ** 2
        return mu * sigma * (solid_slab_t / 2) ** 2 / (math.pi ** 2 / 4)
    g = spec['geometry']
    out = {'plunger': tau(d['plunger_recipe'], solid_cyl_r=g['plunger']['radius_m'])}
    for f in g['frame']:
        out[f['id']] = tau(d[FRAME_PARTS[f['id']][0]], solid_slab_t=min(f['r1'] - f['r0'], f['z1'] - f['z0']))
    return {k: round(v, 6) for k, v in out.items()}


def _regions(der):
    g = der['gen_spec']['geometry']
    pl = g['plunger']
    regs = [dict(der['laws']['plunger'], r0=0.0, z0=pl['top_at_rest_m'] - pl['length_m'], r1=pl['radius_m'],
                 z1=pl['top_at_rest_m'], moves=True)]
    names = ['plunger']
    for f in g['frame']:
        regs.append(dict(der['laws'][f['id']], r0=f['r0'], z0=f['z0'], r1=f['r1'], z1=f['z1']))
        names.append(f['id'])
    return regs, names


def fidelity_grid(stroke_m, fidelity):
    """table positions over the stroke and current fractions. The seat end must be resolved (sol-1 pilot: with only
    0 / half / full stroke the interpolated force went negative near the seat); the same fractions of the stroke
    as sol-1's 6 mm grids, scaled to the task's stroke"""
    if fidelity == 'screen':
        fr = (0.0, 0.5, 0.9, 1.0)
        return [stroke_m * f for f in fr], (0.25, 0.6, 1.0)
    fr = (0.0, 0.25, 0.5, 0.75, 0.9, 29.0 / 30.0, 1.0)
    return [stroke_m * f for f in fr], (0.2, 0.45, 0.75, 1.0)


def table(d, der, task, fidelity):
    from materialsScience.engines.lookup_tables import saturating_flux_table
    from materialsScience.solenoid_actuator_case import coil_rects
    key = (json.dumps({k: d[k] for k in sorted(d)}, sort_keys=True, default=str), der['winding']['turns'],
           float(task['stroke_mm']), float(task['supply_v']), fidelity)
    if key in _TABLES:
        return _TABLES[key]
    sp = der['gen_spec']
    pos, fracs = fidelity_grid(1e-3 * float(task['stroke_mm']), fidelity)
    # the top current: the thin-wire cold corner at the nominal supply, plus 25 % headroom (as sol-1)
    i_top = 1.25 * float(task['supply_v']) / (der['winding']['r_20c_ohm'] * 0.9)
    regs, names = _regions(der)
    tab = saturating_flux_table(sp['geometry']['box']['r_max_m'], sp['geometry']['box']['z_max_m'], coil_rects(sp),
                                regs, pos, [f * i_top for f in fracs], turns=sp['winding']['turns'], refine=8,
                                cell_m=sp['mesh']['cell_m'])
    tab['region_names'] = names
    _TABLES[key] = tab
    return tab


def _run(design, der, fixed, corner, fidelity):
    import numpy as np
    from materialsScience.engines.solenoid_actuator import simulate_actuator
    from materialsScience.solenoid_actuator_case import thermal_network
    from materialsScience import solenoid_geometry as G
    from motors.custom.campaign_solenoid import _b_check, force_guard
    task = _task(fixed)
    d = der['design_full']
    tab = table(d, der, task, fidelity)
    if not tab.get('ok'):
        return dict(ok=False, error='field table refused: %s' % tab.get('error'))
    ok_f, bad_f = force_guard(tab)
    if not ok_f:
        return dict(ok=False, error='field table too coarse: interpolated force < 0 at (x mm, I A, F N) %s' % bad_f)
    v = float(corner.get('supply_v', task['supply_v']))
    v_cell, drop, drv, cl = v, 0.0, der.get('driver'), der.get('cell')
    t_amb = float(corner.get('ambient_c', task['ambient_low_c']))
    load = float(corner.get('load_N', task['load_low_n']))
    on_s, period = 1e-3 * float(d['pulse_on_ms']), float(task['actuation_period_s'])
    stroke = 1e-3 * float(task['stroke_mm'])
    wire_tol = der['gen_spec'].get('params', {}).get('wire_d_tol_m') or G.DESIGNS[d['geometry_base']]['wire_d_tol_m']
    tol_frac = 2 * wire_tol / (1e-3 * float(d['wire_d_mm']))
    r20 = der['winding']['r_20c_ohm']
    alpha = 0.00393                                   # copper resistance temperature coefficient (as sol-1)
    sp = G.case_spec(dict(spec=der['gen_spec'], params=dict(wire_od_m=der['winding']['wire']['od_m'], sources={})),
                     thermal=True, field_positions=False)
    sp['thermal']['T_amb_K'] = t_amb + 273.15
    net = thermal_network(sp)
    duty = on_s / period
    if drv:                                           # the coil sees the cell less the switch drop (solved with i)
        from motors.custom import clock_power as CP
        _i, drop, _inside = CP.coil_current(v_cell, r20 * (1 + alpha * (t_amb - 20.0)), drv)
        v = v_cell - drop
    st = net.steady(lambda tw: duty * v * v / (r20 * (1 + alpha * (tw - 293.15))), t_amb + 273.15)
    if st is None:
        return dict(ok=False, error='thermal runaway: no steady balance')
    t_hot = st['T_hot'] - 273.15
    res = {}
    for corner_w, scale in (('thin', 1 + tol_frac), ('nominal', 1.0), ('thick', 1 - tol_frac)):
        r_hot = r20 * scale * (1 + alpha * (st['T_w'] - 293.15))
        plunger = dict(mass_kg=der['plunger_mass_kg'], x0_m=0.0, x_min_m=0.0, x_max_m=stroke,
                       spring_N_m=float(d['spring_N_m']), preload_N=float(d['preload_N']), external_N=load)
        r = simulate_actuator(tab, dict(R_ohm=r_hot, alpha=0.0), plunger,
                              dict(kind='voltage', value=v, on_s=on_s, period_s=period),
                              t_end=on_s * 1.5, record_dt=on_s / 200)
        if not r.get('ok'):
            return dict(ok=False, error='transient refused (%s wire): %s' % (corner_w, r.get('error')))
        res[corner_w] = r
    s = res['thin']['summary']
    seats = [res[k]['summary']['pullInTimeS'] for k in res]
    seated = all(x is not None for x in seats)
    i_ss = v / (r20 * (1 + alpha * (st['T_w'] - 293.15)))
    i_on = [rw for rw in res['nominal']['series'] if rw['t_s'] <= on_s]
    i_peak = max(rw['current_A'] for rw in i_on)
    t63 = next((rw['t_s'] for rw in i_on if rw['current_A'] >= 0.632 * i_peak), None)
    e_act = res['nominal']['summary']['energyInJ']
    t_lim = float(task['insulation_limit_c'])
    m_pull = ((on_s - s['pullInTimeS']) / on_s) if seated else -1.0
    m_th = (t_lim - t_hot) / max(t_lim - t_amb, 1e-9) if t_lim > 0 else None
    taus = der['eddy_tau_s']
    eddy_lim = [k for k, tv in taus.items() if tv > on_s / 5]
    limits = []
    if not seated:
        limits.append('does not pull in at the hot thin-wire corner within the pulse')
    if m_th is not None and m_th < 0:
        limits.append('winding hot spot %.0f C above the %.0f C limit' % (t_hot, t_lim))
    if eddy_lim:
        limits.append('eddy-limited (tau > pulse / 5): %s - seat time optimistic' % eddy_lim)
    bc = _b_check(tab, i_ss)
    cur = [float(i) for i in tab['currents_A']]
    f0 = [float(f) for f in tab['force_N'][0]]
    if len(f0) == len(cur) - 1:
        f0 = [0.0] + f0
    f_rest = float(np.interp(i_ss / (1 + tol_frac), cur if len(cur) == len(f0) else [0.0] + cur, f0))
    need = float(d['preload_N']) + load
    m_static = f_rest / need - 1.0 if need > 0 else None
    sat = sorted({nm for lab in bc.values() for nm, b in lab['region_mean_B_T'].items() if b > 1.6})
    if sat:
        limits.append('region-mean B > 1.6 T (saturating): %s' % sat)
    ok_perf = seated and (m_th is None or m_th >= 0)
    life = float(task['life_actuations'])
    cell_out = {}
    if drv:
        bd = CP.base_drive(drv, i_ss)
        q_cell = (e_act / v) * (1 + bd['extra_supply_a'] / i_ss) if v > 0 and i_ss > 0 else 0.0
        e_cell = v_cell * q_cell
        sb, unstated = CP.standing_ua(drv, v_cell)
        i_mean = q_cell / period + sb * 1e-6
        cell_out = dict(cell_v=v_cell, coil_v=v, switch_drop_v=drop, energy_per_actuation_from_cell_j=e_cell,
                        mean_current_ua=i_mean * 1e6, standing_bound_ua=sb, life_years=CP.life(cl, i_mean),
                        pulse_share=(q_cell / period) / i_mean if i_mean > 0 else None)
        limits.append('battery life is an upper bound: the standing current omits %d unstated item(s) (oscillator '
                      'bias, uncited chips)' % len(unstated))
        e_score = e_cell
    else:
        e_score = e_act
    return dict(ok=True, score=(1.0 / e_score if (ok_perf and e_score) else 0.0), **cell_out,
                margins=dict({k: round(v_, 4) for k, v_ in (('static_pull_in', m_static), ('pull_in_time', m_pull),
                                                            ('thermal', m_th)) if v_ is not None}),
                limits=limits, static_force_at_rest_n=round(f_rest, 5), force_required_at_rest_n=need,
                pulled_in_all_wire_corners=seated, seat_time_s=dict(zip(res, seats)),
                seat_time_spread_s=(max(seats) - min(seats)) if seated else None,
                repeatability_basis='SIMULATED seat-time spread over the wire-diameter corners; not measured',
                energy_per_actuation_j=e_act, current_rise_t63_s=t63, peak_current_a=i_peak,
                steady_current_hot_a=round(i_ss, 4), hot_spot_c=round(t_hot, 1),
                winding_mean_c=round(st['T_w'] - 273.15, 1), duty=duty, b_check=bc, eddy_tau_s=taus,
                energy_per_year_j=(e_act * 3.15576e7 / period) if period > 0 else None,
                life_target_actuations=life if life > 0 else None,
                life_basis='not evaluated in sol-2 (life at the task rate is step 5, sic-4)',
                table_fidelity=fidelity, table_positions_mm=[round(x * 1e3, 3) for x in tab['positions_m']],
                table_currents_a=[round(i, 4) for i in tab['currents_A']],
                energy_consistency_rel=tab.get('energyConsistencyRel'),
                balance_error_rel=res['nominal']['summary'].get('balanceErrorRel'),
                evidence='simulated', qualification=der['qualification'], task=task['name'],
                score_basis='actuations per joule (from the cell when the task names one) at the nominal corner, 0 when it fails to pull in at the worst '
                            'corner or overheats')


def screen(design, der, fixed, corner, numeric):
    return _run(design, der, fixed, corner, 'screen')


def refine(design, der, fixed, corner, numeric):
    return _run(design, der, fixed, corner, 'refine')


import sys as _sys  # noqa: E402
ADAPTER = _sys.modules[__name__]
