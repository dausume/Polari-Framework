"""
@module motors.custom.campaign_solenoid

Solenoid pilot adapter (task 2026-12-15): magnet-free pull solenoid, NOT the V6 viability sweep. Campaign
exp:solenoid-latch-pilot (motors/motor_campaign_seed).

Design choices (role design):
  geometry        two buildable pole / window geometries in ONE envelope (housing r 9.5..11 mm, 6 mm stroke):
                  'latch-r2' (plunger r 3 mm, window 5.2 mm deep, the seeded latch rev 2) and 'wide-pole' (plunger
                  r 4 mm, window 4.2 mm: more pole area, fewer turns)
  plunger_recipe  solid-low-carbon-as-drawn | insulated-iron-wire-bundle (flux axial, along the wires)
  yoke_recipe     solid (every frame part solid low-carbon) | insulated (pole: wire bundle, axial; tube: strip-wound,
                  axial; plates: washer stack, radial) - each part's lamination oriented by ITS flux direction
                  (material_recipe.region_law refuses the SRM's radial-normal sheets here)
  pulse           short (20 ms on / 1 s) | long (100 ms on / 1 s): the intended drive schedule
Conditions (role condition): external load, supply (12 V, -10 % sag), ambient; every corner simulated.
Fixed: 0.2 mm wire, smooth contact-wound spool (a 0.2 mm wire is 1.1 printed layers: no FDM groove), the rev-2
spring (20 N/m, 0.05 N preload), enamel class F, natural convection.

Fidelity: screen = saturating axisymmetric table at start / mid / end of stroke x 3 currents (FEM, ~1 min);
refine = 7 positions refined toward the seat x 4 currents (the critical end), same chain. The transient
(engines/solenoid_actuator: v = R i + d lambda(i, x) / dt, force from the co-energy) runs at the HOT steady
resistance of the corner. Checked per candidate: region-mean B of pole face, plunger, return tube and plates at
start / mid / end; loaded pull-in and seat time; current rise; energy per actuation; steady winding hot spot (two-node
network, duty-mean V^2/R, conservative); repeatability as the seat-time spread over the wire-tolerance corners
(SIMULATED sensitivity, not a measured repeatability).
NOT modelled at either fidelity: iron eddy currents (a lumped diffusion time constant per part is reported; where it
exceeds a fifth of the pulse the result is flagged eddy-limited and its seat time is optimistic).
Legacy: the 187 -> 171 C air / epoxy hot-spot pair (rows solenoid-thermal-alternatives*) is a CLOSED-HOLE screening
comparison of another geometry, quoted as such, never as this campaign's result.
"""
import copy
import math

NAME, VERSION = 'solenoid-latch', 'sol-1'
MU0 = 4e-7 * math.pi
LEGACY_THERMAL = dict(rows='solenoid-thermal-alternatives (+ --saved, --p0..p5)', air_hotspot_c=186.7,
                      epoxy_hotspot_c=170.8,
                      label='legacy CLOSED-HOLE screening comparison (saved geometry, not the open-groove spool, not '
                            'this campaign): quoted, not re-derived')
GEOMETRIES = {
    'latch-r2': dict(base='latch-12v-6mm-r2'),
    'wide-pole': dict(base='latch-12v-6mm-r2', plunger_r_m=0.004, window_depth_m=0.0042,
                      title='latch, wide pole: plunger r 4 mm, window 4.2 mm (same housing envelope)'),
}
YOKES = {
    'solid': dict(pole='solid-low-carbon-as-drawn', housing='solid-low-carbon-as-drawn',
                  plate='solid-low-carbon-as-drawn'),
    'insulated': dict(pole='insulated-iron-wire-bundle', housing='insulated-strip-wound-tube',
                      plate='insulated-washer-stack'),
}
FLUX_DIR = {'pole': 'axial', 'housing': 'axial', 'top-plate': 'radial', 'bottom-plate': 'radial'}
PULSES = {'short': dict(on_s=0.02, period_s=1.0), 'long': dict(on_s=0.10, period_s=1.0)}
WINDINGS = {'max-fit': None, 'legacy-1400': 1400}
FIXED = dict(wire_d_mm=0.2, process='smooth-contact-wound', supply_v=12.0, spring_N_m=20.0, preload_N=0.05,
             insulation_limit_c=155.0, wire_tol_mm=0.003, envelope_r_mm=11.0)
# the screen table must resolve the steep force rise at the seat: with only (0, 3, 6) mm the interpolated co-energy
# force went NEGATIVE between 3 and 6 mm and the plunger bounced off a phantom barrier (pilot 2026-12-15, every
# corner falsely 'does not pull in'); 5.4 mm added, and force_guard() refuses any table whose interpolated force
# changes sign inside the stroke
SCREEN = dict(positions=(0.0, 0.003, 0.0054, 0.006), fractions=(0.25, 0.6, 1.0))
REFINE = dict(positions=(0.0, 0.0015, 0.003, 0.0045, 0.0054, 0.0058, 0.006), fractions=(0.2, 0.45, 0.75, 1.0))
CONTROLS = ({'geometry': 'latch-r2', 'plunger_recipe': 'solid-low-carbon-as-drawn', 'yoke_recipe': 'solid',
             'pulse': 'long'},)
_TABLES = {}


def _gate(name, ok, why):
    return dict(gate=name, ok=ok, why=why)


def _design_params(design, turns, od):
    from materialsScience import solenoid_geometry as G
    g = GEOMETRIES[design['geometry']]
    p = copy.deepcopy(G.DESIGNS[g['base']])
    p.update({k: v for k, v in g.items() if k != 'base'})
    p.update(turns=int(turns), wire_od_m=od, wire_d_m=1e-3 * FIXED['wire_d_mm'])
    return p


def gates(design, fixed):
    from materialsScience import solenoid_geometry as G
    from motors.custom import material_recipe as MR, winding_process as W
    fx = dict(FIXED, **(fixed or {}))
    out, der = [], {}
    if design.get('geometry') not in GEOMETRIES or design.get('yoke_recipe') not in YOKES \
            or design.get('pulse') not in PULSES:
        return [_gate('design', False, 'unknown choice %s' % design)], der
    base = dict(G.DESIGNS[GEOMETRIES[design['geometry']]['base']])
    base.update({k: v for k, v in GEOMETRIES[design['geometry']].items() if k != 'base'})
    r_former = base['plunger_r_m'] + base['bore_clearance_m'] + base['spool_wall_m']
    usable = dict(build_m=base['window_depth_m'], traverse_m=base['coil_len_m'] - 2 * base['spool_flange_m'],
                  former_radius_m=r_former, lead_length_m=0.15)
    # winding choice: the most turns the window holds, or the legacy r2 count (1400) REQUESTED and fit-checked -
    # fewer turns, shorter wire, more ampere-turns at a fixed voltage (pilot finding 2026-12-15: the max-fit
    # winding stalls against the r2 return spring mid-stroke)
    req = WINDINGS.get(design.get('winding', 'max-fit'), 'bad')
    if req == 'bad':
        return [_gate('design', False, 'unknown winding %s' % design.get('winding'))], der
    wf = W.fit(usable, fx['process'], {'wire_d_mm': fx['wire_d_mm']}, enamel_od_mm=fx.get('enamel_od_mm'),
               t_hot_c=fx['insulation_limit_c'], requested_turns=req)
    der['winding'] = wf
    out.append(_gate('winding fit', bool(wf.get('buildable')), wf.get('refusal') or '%d turns, %d layers, R20 %.1f ohm'
                     % (wf['turns'], wf['layers'], wf['r_20c_ohm'])))
    if not wf.get('buildable'):
        return out, der
    p = _design_params(design, wf['turns'], wf['wire']['od_m'])
    G.DESIGNS['_campaign'] = p
    gen = G.generate('_campaign', mass='derived')
    G.DESIGNS.pop('_campaign', None)
    bad = [c for c in gen.get('checks') or () if not c.get('ok')]
    out.append(_gate('geometry', bool(gen.get('ok')) and not bad,
                     gen.get('error') or '; '.join('%s (%s)' % (c['check'], c.get('detail', '')) for c in bad)
                     or 'generator checks pass'))
    if not gen.get('ok'):
        return out, der
    frame = gen['spec']['geometry']['frame']
    r_out = max(f['r1'] for f in frame) * 1e3
    out.append(_gate('envelope / mount', r_out <= fx['envelope_r_mm'] + 1e-9,
                     'housing outer r %.2f mm vs envelope %.2f mm' % (r_out, fx['envelope_r_mm'])))
    # recipes: each part's lamination must contain its flux direction; availability
    laws, quals = {}, {}
    pl = MR.recipe(design['plunger_recipe'])
    if pl is None:
        return out + [_gate('material recipe', False, 'unknown plunger recipe %r' % design['plunger_recipe'])], der
    law, why = MR.region_law(pl, 'axial')
    laws['plunger'], quals['plunger'] = law, MR.qualify(pl)
    probs = [why] if why else []
    for f in frame:
        role = 'plate' if 'plate' in f['id'] else f['id']
        rec = MR.recipe(YOKES[design['yoke_recipe']][role])
        law, why = MR.region_law(rec, FLUX_DIR[f['id']])
        laws[f['id']], quals[f['id']] = law, MR.qualify(rec)
        if why:
            probs.append('%s: %s' % (f['id'], why))
    out.append(_gate('material orientation', not probs, '; '.join(probs) or 'every part\'s stack lies along its flux'))
    nl = [k for k, q in quals.items() if q['status'] == 'not-local']
    out.append(_gate('sourcing', not nl, 'not locally reproducible: %s' % nl if nl else
                     'all recipes local-stock / local-make'))
    # controller requirement: a peak-and-hold or plain low-side switch; the fixed supply must carry the cold current
    i_cold = fx['supply_v'] / wf['r_20c_ohm']
    out.append(_gate('controller / supply', i_cold <= fx.get('supply_i_max_a', 2.0),
                     'cold current %.3f A vs %.2f A supply / switch' % (i_cold, fx.get('supply_i_max_a', 2.0))))
    der.update(gen_spec=gen['spec'], laws=laws, qualification={k: q['status'] for k, q in quals.items()},
               qualification_why={k: q['why'] for k, q in quals.items()},
               plunger_mass_kg=gen['spec']['plunger']['mass_kg'], i_cold_a=i_cold,
               eddy_tau_s=_eddy_taus(design, gen['spec']))
    return out, der


def _eddy_taus(design, spec):
    """lumped flux-diffusion time constants (first principles): solid cylinder radius a, axial flux:
    tau = mu sigma a^2 / 2.405^2; a wire bundle: the wire radius. mu_r 1000 (assumed incremental), sigma from the
    frohlich-iron resistivity 1.19e-7 ohm m. A screening estimate, not the eddy network."""
    sigma = 1.0 / 1.19e-7
    mu = 1000.0 * MU0
    pl = spec['geometry']['plunger']['radius_m']
    a_pl = 0.5e-3 if design['plunger_recipe'] == 'insulated-iron-wire-bundle' else pl
    out = {'plunger': mu * sigma * a_pl ** 2 / 2.405 ** 2}
    for f in spec['geometry']['frame']:
        t = min(f['r1'] - f['r0'], f['z1'] - f['z0'])
        if design['yoke_recipe'] == 'insulated':
            t = 1.0e-3 if f['id'] != 'housing' else 0.5e-3
        out[f['id']] = mu * sigma * (t / 2) ** 2 / (math.pi ** 2 / 4)
    return {k: round(v, 6) for k, v in out.items()}


def _regions(der):
    sp = der['gen_spec']
    g = sp['geometry']
    pl = g['plunger']
    law = {k: v for k, v in der['laws']['plunger'].items()}
    regs = [dict(law, r0=0.0, z0=pl['top_at_rest_m'] - pl['length_m'], r1=pl['radius_m'], z1=pl['top_at_rest_m'],
                 moves=True)]
    names = ['plunger']
    for f in g['frame']:
        regs.append(dict(der['laws'][f['id']], r0=f['r0'], z0=f['z0'], r1=f['r1'], z1=f['z1']))
        names.append(f['id'])
    return regs, names


def table(design, der, fidelity):
    from materialsScience.engines.lookup_tables import saturating_flux_table
    from materialsScience.solenoid_actuator_case import coil_rects
    key = (design['geometry'], design['plunger_recipe'], design['yoke_recipe'], der['winding']['turns'], fidelity)
    if key in _TABLES:
        return _TABLES[key]
    sp = der['gen_spec']
    fid = SCREEN if fidelity == 'screen' else REFINE
    i_top = 1.25 * FIXED['supply_v'] / (der['winding']['r_20c_ohm'] * 0.9)     # thin-wire cold corner + headroom
    regs, names = _regions(der)
    tab = saturating_flux_table(sp['geometry']['box']['r_max_m'], sp['geometry']['box']['z_max_m'], coil_rects(sp),
                                regs, list(fid['positions']), [f * i_top for f in fid['fractions']],
                                turns=sp['winding']['turns'], refine=8, cell_m=sp['mesh']['cell_m'])
    tab['region_names'] = names
    _TABLES[key] = tab
    return tab


def force_guard(tab, n=121):
    """refuse a table whose INTERPOLATED force (the one the transient integrates) is negative anywhere in the
    stroke at a current where every solved node force is >= 0 - a coarse-table artefact, not physics"""
    from materialsScience.engines.solenoid_actuator import magnetics_of
    m = magnetics_of(tab)
    xs, cs = tab['positions_m'], tab['currents_A']
    nodes_ok = all(f >= -1e-9 for row in tab['force_N'] for f in row)
    bad = []
    for i in cs[1:]:
        for k in range(n):
            x = xs[0] + (xs[-1] - xs[0]) * k / (n - 1)
            f = m.force(i, x)
            if f < 0:
                bad.append((round(x * 1e3, 2), round(i, 3), round(f, 4)))
                break
    return (not bad or not nodes_ok), bad


def _b_check(tab, i_ss):
    """region-mean |B| at the steady current, start / mid / end of stroke (interpolated in current)"""
    import numpy as np
    cur = [float(i) for i in tab['currents_A']]
    xs = tab['positions_m']
    picks = {'start': 0, 'mid': len(xs) // 2, 'end': len(xs) - 1}
    out = {}
    for lab, j in picks.items():
        rows = tab['regionMeanB_T'][j]                    # [I][region] for I in currents_A
        per = {}
        for k, nm in enumerate(tab['region_names']):
            col = [float(r[k]) for r in rows]
            if len(col) == len(cur) - 1:
                col = [0.0] + col
            cc = cur if len(col) == len(cur) else [0.0] + cur
            per[nm] = round(float(np.interp(min(i_ss, cc[-1]), cc, col)), 3)
        out[lab] = dict(x_mm=round(xs[j] * 1e3, 2), region_mean_B_T=per)
    return out


def _run(design, der, corner, fidelity):
    from materialsScience.engines.solenoid_actuator import simulate_actuator
    from materialsScience.solenoid_actuator_case import thermal_network
    from materialsScience import solenoid_geometry as G
    tab = table(design, der, fidelity)
    if not tab.get('ok'):
        return dict(ok=False, error='field table refused: %s' % tab.get('error'))
    ok_f, bad_f = force_guard(tab)
    if not ok_f:
        return dict(ok=False, error='field table too coarse: interpolated force < 0 at (x mm, I A, F N) %s' % bad_f)
    v = float(corner.get('supply_v', FIXED['supply_v']))
    t_amb = float(corner.get('ambient_c', 25.0))
    load = float(corner.get('load_N', 0.0))
    pu = PULSES[design['pulse']]
    r20 = der['winding']['r_20c_ohm']
    alpha = 0.00393
    # steady hot winding: duty-mean V^2 / R(T) through the two-node network (conservative: no L/R rise)
    sp = G.case_spec(dict(spec=der['gen_spec'], params=dict(wire_od_m=der['winding']['wire']['od_m'],
                                                             sources={})), thermal=True, field_positions=False)
    sp['thermal']['T_amb_K'] = t_amb + 273.15
    net = thermal_network(sp)
    duty = pu['on_s'] / pu['period_s']
    st = net.steady(lambda tw: duty * v * v / (r20 * (1 + alpha * (tw - 293.15))), t_amb + 273.15)
    if st is None:
        return dict(ok=False, error='thermal runaway: no steady balance')
    t_hot = st['T_hot'] - 273.15
    res = {}
    for corner_w, scale in (('thin', 1 + 2 * FIXED['wire_tol_mm'] / FIXED['wire_d_mm']), ('nominal', 1.0),
                            ('thick', 1 - 2 * FIXED['wire_tol_mm'] / FIXED['wire_d_mm'])):
        r_hot = r20 * scale * (1 + alpha * (st['T_w'] - 293.15))
        plunger = dict(mass_kg=der['plunger_mass_kg'], x0_m=0.0, x_min_m=0.0, x_max_m=0.006,
                       spring_N_m=FIXED['spring_N_m'], preload_N=FIXED['preload_N'], external_N=load)
        r = simulate_actuator(tab, dict(R_ohm=r_hot, alpha=0.0), plunger,
                              dict(kind='voltage', value=v, on_s=pu['on_s'], period_s=pu['period_s']),
                              t_end=pu['on_s'] * 1.5, record_dt=pu['on_s'] / 200)
        if not r.get('ok'):
            return dict(ok=False, error='transient refused (%s wire): %s' % (corner_w, r.get('error')))
        res[corner_w] = r
    s = res['thin']['summary']                        # high-R corner = the worst pull-in
    seats = [res[k]['summary']['pullInTimeS'] for k in res]
    seated = all(x is not None for x in seats)
    i_ss = v / (r20 * (1 + alpha * (st['T_w'] - 293.15)))
    rows = res['nominal']['series']
    i_on = [rw for rw in rows if rw['t_s'] <= pu['on_s']]
    i_peak = max(rw['current_A'] for rw in i_on)
    t63 = next((rw['t_s'] for rw in i_on if rw['current_A'] >= 0.632 * i_peak), None)
    e_act = res['nominal']['summary']['energyInJ']
    t_lim = FIXED['insulation_limit_c']
    m_pull = ((pu['on_s'] - s['pullInTimeS']) / pu['on_s']) if seated else -1.0
    m_th = (t_lim - t_hot) / max(t_lim - t_amb, 1e-9)
    taus = der['eddy_tau_s']
    eddy_lim = [k for k, tval in taus.items() if tval > pu['on_s'] / 5]
    limits = []
    if not seated:
        limits.append('does not pull in at the hot thin-wire corner within the pulse')
    if m_th < 0:
        limits.append('winding hot spot %.0f C above the %.0f C class limit' % (t_hot, t_lim))
    if eddy_lim:
        limits.append('eddy-limited (tau > pulse / 5): %s - seat time optimistic' % eddy_lim)
    bc = _b_check(tab, i_ss)
    # static pull-in margin at rest: solved force at the hot thin-wire steady current vs preload + load
    import numpy as np
    cur = [float(i) for i in tab['currents_A']]
    f0 = [float(f) for f in tab['force_N'][0]]
    if len(f0) == len(cur) - 1:
        f0 = [0.0] + f0
    i_thin = i_ss / (1 + 2 * FIXED['wire_tol_mm'] / FIXED['wire_d_mm'])
    f_rest = float(np.interp(i_thin, cur if len(cur) == len(f0) else [0.0] + cur, f0))
    m_static = f_rest / (FIXED['preload_N'] + load) - 1.0
    sat = sorted({nm for lab in bc.values() for nm, b in lab['region_mean_B_T'].items() if b > 1.6})
    if sat:
        limits.append('region-mean B > 1.6 T (saturating): %s' % sat)
    ok_perf = seated and m_th >= 0
    return dict(ok=True, score=(1.0 / e_act if (ok_perf and e_act) else 0.0),
                margins=dict(static_pull_in=round(m_static, 4), pull_in_time=round(m_pull, 4), thermal=round(m_th, 4)),
                limits=limits, static_force_at_rest_n=round(f_rest, 5), force_required_at_rest_n=FIXED['preload_N'] + load,
                pulled_in_all_wire_corners=seated, seat_time_s=dict(zip(res, seats)),
                seat_time_spread_s=(max(seats) - min(seats)) if seated else None,
                repeatability_basis='SIMULATED seat-time spread over the wire-diameter corners; not measured',
                energy_per_actuation_j=e_act, current_rise_t63_s=t63, peak_current_a=i_peak,
                steady_current_hot_a=round(i_ss, 4), hot_spot_c=round(t_hot, 1),
                winding_mean_c=round(st['T_w'] - 273.15, 1), duty=duty, b_check=bc, eddy_tau_s=taus,
                table_fidelity=fidelity, table_positions_mm=[round(x * 1e3, 3) for x in tab['positions_m']],
                table_currents_a=[round(i, 4) for i in tab['currents_A']],
                energy_consistency_rel=tab.get('energyConsistencyRel'),
                balance_error_rel=res['nominal']['summary'].get('balanceErrorRel'),
                evidence='simulated', qualification=der['qualification'],
                score_basis='actuations per joule at the worst corner, 0 when it fails to pull in or overheats')


def screen(design, der, fixed, corner, numeric):
    return _run(design, der, corner, 'screen')


def refine(design, der, fixed, corner, numeric):
    return _run(design, der, corner, 'refine')


import sys as _sys  # noqa: E402
ADAPTER = _sys.modules[__name__]
