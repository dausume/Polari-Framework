"""
@module materialsScience.solenoid_viability

mpe-17 V2 (MULTIPHYSICS_ENGINE_PLAN.md §2.15; Dustin 2026-12-06: "automate figuring out the maximum viable solenoid
size based on what materials we are using ... account for all different failure cases we can think of and find
success cases to define a space of configuration parameters that success is likely").

  material set  {core, spool polymer, coat epoxy, wire enamel, printer, supply}
  point         one configuration (size, stroke, coil, wire, drive, duty, requirement)
  evaluate      point -> a design (solenoid_geometry, FDM spool) -> EVERY failure mode as a margin
                (> 0 passes; the limit and its source carried), in two tiers:
                  cheap   geometry / printability / build volume / wire / supply / thermal (milliseconds)
                  field   force over the stroke at the HOT current by the nonlinear FEM (3 focused solves, ~15 s
                          each), only for points that pass every cheap mode
  sweep         Latin hypercube over a space -> per-mode pass rates, the success set, its parameter ranges, the
                largest viable design, and the frontier points for full-FEM confirmation

Fast models and their calibration (the §2.13 reduced-model rule: say how far the fast model is from the full one):
  thermal  the SAME two-node network as the runs (solenoid_actuator_case.thermal_network), steady state with the
           power P(T_w) = duty V^2 / R(T_w) (copper alpha 0.00393 / K, IEC 60028). It ignores the L/R rise of the
           current in each pulse, so it is conservative: measured 2026-12-06 against the full runs, winding +1.9 K /
           hot spot +2.1 K (latch rev 2), +1.1 / +1.2 K (demo).
  force    the SAME nonlinear FEM as the runs (solve_axisym_magnetostatic_nl, Maxwell-shell force on the plunger,
           the run's focused mesh): not a reduced model. Reproduces the run's table (latch, 0.42 A at rest:
           0.12419 N vs table 0.1246 N at 0.4207 A).

Geometry of a point (derived; labelled where it is a knob):
  the base design's proportions scaled by plunger radius (geometric similarity), then
  plunger length    = coil length + stroke (plunger top level with the spool's lower face at rest, as the bases)
  housing wall      flux continuity: annulus area = plunger area (r_h1^2 - r_h0^2 = r_p^2)
  end plates        flux continuity: the plate's cylindrical section at the plunger radius = plunger area
                    (2 pi r_p t = pi r_p^2 -> t = r_p / 2)
  turns             fill x the turns that fit the window (layered layout), never more
  printed spool     solenoid_spool_fdm.fdm_variant raises walls / flanges to the printer rules
"""
import math

ALPHA_CU = 0.00393                 # 1/K, IEC 60028 (as engines/solenoid_actuator)
T_AMB_K = 293.15

#: default material set: the cited rows that exist today
MATERIAL_SET_DEFAULT = {
    'core': 'electrical-steel',            # a run_case core name (M400-50A curve)
    'spool': 'pla',
    'coat': None,
    'enamel': 'polyurethane-155',          # materialsScience.magnet_wire.ENAMELS (cited class)
    'wire_grade': 1,                       # IEC 60317-0-1 grade; the maximum OD is used for fit
    'printer': {'name': 'Prusa MK4 class', 'build_mm': [250.0, 210.0, 220.0],
                'source': 'ASSUMED until bound to a ManufacturingLimit capability row (build_x/y/z)'},
    'supply': {'V': [12.0, 24.0], 'I_max_A': 3.0, 'source': 'ASSUMED bench supply'},
    # the plunger lifts its own weight (axis vertical, pulling up): required force = load + m g. A knob, labelled;
    # False = horizontal mounting (weight not on the axis)
    'lift_weight': True,
    # mpe-17 V4 laminated cores: the sheet (cited M400-50A), the epoxy each sheet is coated with (Dustin: "each of our
    # sheets needs to be coated with epoxy to have containment"), and an optional response requirement
    'sheet': 'M400-50A',
    'sheet_epoxy': 'epoxy-832c',
    # required time for the core flux to follow a step (s); None = not a requirement (eddy mode not evaluated)
    'response_s': None,
    # eddy mode passes when the slowest first-mode diffusion time constant <= this share of response_s (ASSUMED: a
    # first-order lag reaches 95 % in 3 tau)
    'eddy_tau_frac': 1.0 / 3.0,
}
G_N_KG = 9.80665                     # standard gravity (CGPM 1901)

#: default space (mm / ratios); every axis is stated so the sweep can be reproduced
SPACE_DEFAULT = {
    'base': 'latch-12v-6mm-r2',
    'plunger_r_mm': [2.0, 12.0],
    'stroke_mm': [2.0, 20.0],
    'coil_len_over_stroke': [1.5, 5.0],
    'window_depth_over_r': [0.6, 2.5],
    'wire_d_mm': [0.2, 0.25, 0.315, 0.4, 0.5, 0.63],       # cited sizes only (magnet_wire.TABLE)
    'fill': [0.6, 1.0],
    'V': [12.0, 24.0],
    'duty': [0.05, 0.5],
    'period_s': 1.0,
    'force_req_N': [0.05, 5.0],
    # mpe-17 V3a: concentric printed shells in series (solenoid_multispool); the total window depth is split evenly
    'n_spools': [1, 2, 3],
    'outer_wire_d_mm': [0.25, 0.315, 0.4, 0.5, 0.63],
    # potting of the winding gaps and the winding-to-housing gap (Dustin: "the same epoxy ... between the core and
    # spool"); None = air
    'gap_fill': [None, 'epoxy-832c'],
    # epoxy (832C) brushed on each shell bore, mm (0 = none): a design thickness, not a material property
    'shell_coat_mm': [0.0, 0.1, 0.2, 0.4],
    # V4: end plates as stacked epoxy-coated discs (radial flux in the sheet plane); plunger + pole as axial strips
    # (flux along the strips; discs there would put the flux ACROSS the sheets: never offered); the epoxy per side on
    # each sheet (um, on top of the mill coat). The housing stays solid (a rolled-strip sleeve is not modelled).
    'plate_build': ['solid', 'laminated'],
    'plunger_build': ['solid', 'axial-strips'],
    'sheet_epoxy_um': [0.0, 10.0, 25.0, 50.0, 100.0],
}


def wire_od_m(wire_d_m, grade=1):
    """Overall diameter for a nominal conductor diameter: the cited table (materialsScience.magnet_wire) when present,
    else refused (no guessed OD)."""
    try:
        from materialsScience.magnet_wire import grade_od_m
    except ImportError:
        return None, 'no magnet wire table loaded (materialsScience.magnet_wire)'
    return grade_od_m(wire_d_m, grade)


def design_from_point(pt, material_set=None, space=None):
    """A solenoid_geometry design dict from one point (see module doc). -> (design, notes) or (None, why)."""
    from materialsScience import solenoid_geometry as sg
    from materialsScience import solenoid_spool_fdm as sf
    ms = dict(MATERIAL_SET_DEFAULT, **(material_set or {}))
    sp = dict(SPACE_DEFAULT, **(space or {}))
    base = dict(sg.DESIGNS[sp['base']])
    k = pt['plunger_r_mm'] * 1e-3 / base['plunger_r_m']
    pr = pt['plunger_r_mm'] * 1e-3
    st = pt['stroke_mm'] * 1e-3
    coil = st * pt['coil_len_over_stroke']
    od, why = wire_od_m(pt['wire_d_mm'] * 1e-3, ms.get('wire_grade', 1))
    if od is None:
        return None, why
    d = dict(base)
    d.update(
        name='viab', plunger_r_m=pr, stroke_m=st, coil_len_m=coil, plunger_len_m=coil + st,
        end_gap_m=base['end_gap_m'] * k, bore_clearance_m=max(base['bore_clearance_m'] * k, 0.0002),
        spool_wall_m=base['spool_wall_m'] * k, spool_flange_m=base['spool_flange_m'] * k,
        window_depth_m=pt['window_depth_over_r'] * pr / int(pt.get('n_spools', 1) or 1),
        housing_gap_m=base['housing_gap_m'] * k, housing_wall_rule='flux-continuity',
        wire_d_m=pt['wire_d_mm'] * 1e-3, wire_od_m=od, coil_z0_m=None, box=None,
        wire_d_tol_m=__import__('materialsScience.magnet_wire', fromlist=['TABLE']).TABLE[
            round(pt['wire_d_mm'], 3)][0] * 1e-3,
        drive={'kind': 'voltage', 'value': float(pt['V']), 'on_s': pt['duty'] * sp['period_s'],
               'period_s': sp['period_s']},
        t_end_s=5 * sp['period_s'], plunger_mass_kg='derived', title='viability point', application='sweep')
    d = sf.fdm_variant(d, material=ms['spool'], coating=ms.get('coat'),
                       coat_zones=ms.get('coat_zones', ('flange-faces',)), title_suffix='')
    # flux continuity sizing (derived; AFTER the FDM rules set the spool wall)
    r_h0 = pr + d['bore_clearance_m'] + d['spool_wall_m'] + d['window_depth_m'] + d['housing_gap_m']
    d['housing_wall_m'] = math.sqrt(r_h0 ** 2 + pr ** 2) - r_h0
    d['top_plate_m'] = d['bottom_plate_m'] = pr / 2
    # turns: fill x what fits (layered), after the FDM sizing fixed the window
    tf = d['spool_flange_m']
    g_depth = d['spool']['groove']['depth_m']
    win_len = coil - 2 * tf
    per_layer = int(math.floor(win_len / od + 1e-9))
    layers = int(math.floor((d['window_depth_m'] + g_depth) / od + 1e-9))
    # graded fit margin: wire diameters that fit along the tighter window direction, minus one (> 0: a turn fits)
    fit_margin = min(win_len, d['window_depth_m'] + g_depth) / od - 1.0
    fit = per_layer * layers
    if fit < 1:
        return None, {'why': 'the window holds no turn of %.3f mm OD wire' % (od * 1e3), 'turns_fit': fit,
                      'per_layer': per_layer, 'layers': layers, 'fit_margin': fit_margin}
    d['turns'] = max(1, int(pt['fill'] * fit))
    d['preload_N'] = 0.0
    d['spring_N_m'] = 0.0
    return d, {'scale_k': k, 'turns_fit': fit, 'wire_od_m': od, 'fit_margin': fit_margin}


def lamination(pt, ms):
    """The laminated parts of a point and their stack: {'parts': {part id: 'along'}, 'sf', 'sheet_m', 'source'}.
    SF = the grade's guaranteed minimum (mill coat, flatness) x steel / (steel + 2 epoxy) (geometry)."""
    from materialsScience import electrical_steel_laminations as L
    parts = {}
    if pt.get('plate_build') == 'laminated':
        parts.update({'top-plate': 'along', 'bottom-plate': 'along'})
    if pt.get('plunger_build') == 'axial-strips':          # the axial-flux parts: plunger AND pole
        parts.update({'plunger': 'along', 'pole': 'along'})
    t_sheet = L.M400_50A['thickness_m'][0]
    ep = float(pt.get('sheet_epoxy_um') or 0.0) * 1e-6
    sf = L.M400_50A['stacking_factor_min'][0] * L.stack_factor(t_sheet, ep)
    return {'parts': parts, 'sf': sf, 'sheet_m': t_sheet, 'epoxy_m': ep,
            'source': 'SF = %.2f (AM D20 guaranteed min) x geometric %.4f (%.0f um epoxy per side)' % (
                L.M400_50A['stacking_factor_min'][0], L.stack_factor(t_sheet, ep), ep * 1e6)}


def eddy_taus(gen, pt, ms, mu_r):
    """First-mode diffusion time constants of every magnetic part (upper bounds with the initial mu_r)."""
    from materialsScience import electrical_steel_laminations as L
    rho = L.M400_50A['resistivity_ohm_m'][0]
    lam = lamination(pt, ms)
    out = {}
    for p in gen['parts']:
        if not p.get('magnetic') or not p.get('rect'):
            continue
        r = p['rect']
        if p['id'] in lam['parts']:
            out[p['id']] = (L.eddy_time_constant_s(mu_r, rho, lam['sheet_m'], 'slab'), 'sheet %.2f mm' % (
                lam['sheet_m'] * 1e3))
        elif p['id'] in ('plunger', 'pole'):
            out[p['id']] = (L.eddy_time_constant_s(mu_r, rho, r['r1'], 'cylinder'), 'solid r %.2f mm' % (r['r1'] * 1e3))
        else:
            thick = min(r['r1'] - r['r0'], r['z1'] - r['z0'])
            out[p['id']] = (L.eddy_time_constant_s(mu_r, rho, thick, 'slab'), 'solid %.2f mm' % (thick * 1e3))
    return out


def _limits(gen, ms):
    """Every thermal limit that applies to the winding hot spot: (name, limit_C, source)."""
    from materialsScience import solenoid_spool_fdm as sf
    out = []
    sp = gen['params'].get('spool') or {}
    lim = sf.spool_material_limit(sp.get('material', ms['spool']))
    if lim.get('limit_C') is not None:
        out.append(('spool %s HDT' % lim['material'], lim['limit_C'], lim.get('source')))
    if lim.get('material') in ('pla', 'pla-plus'):
        # long-term: a PLA spool carries the residual winding load; printed PLA held 3 h without rupture / tertiary
        # creep only up to 40 C (ruptured at 60 C even at 10 MPa): the sustained service limit (swa, Dogan 2022)
        from materialsScience.wire_mechanics import PLA_LOADED_MAX_C, SRC_CREEP
        out.append(('spool %s under winding load (creep)' % lim['material'], PLA_LOADED_MAX_C, SRC_CREEP))
    coat = sp.get('coatingInfo')
    if coat and coat.get('max_service_C') is not None:
        out.append(('coat %s service' % coat['material'], coat['max_service_C'], 'material row'))
    if ms.get('enamel'):
        from materialsScience.magnet_wire import enamel_class
        e = enamel_class(ms['enamel'])
        out.append(('enamel %s class' % e['enamel'], e['class_C'], e['source']))
    return out


def evaluate_cheap(pt, material_set=None, space=None):
    """Cheap tier: every non-field failure mode as a margin. -> {'ok', 'modes': {name: {margin, ok, detail}}, ...}"""
    from materialsScience import solenoid_geometry as sg
    from materialsScience.solenoid_actuator_case import thermal_network
    ms = dict(MATERIAL_SET_DEFAULT, **(material_set or {}))
    modes = {}

    def mode(name, margin, detail, unit=''):
        modes[name] = {'margin': margin, 'ok': margin is not None and margin > 0, 'detail': detail, 'unit': unit}
    d, info = design_from_point(pt, ms, space)
    if d is None:
        if isinstance(info, dict):          # graded: how far from one turn fitting (per layer x layers)
            mode('wire / window', info['fit_margin'], info['why'], 'wire diameters')
        else:
            mode('wire data', -1.0, info)
        return {'ok': False, 'modes': modes, 'design': None}
    mode('wire / window', info['fit_margin'], '%d turns of %.3f mm OD fit the window' % (
        info['turns_fit'], info['wire_od_m'] * 1e3), 'wire diameters')
    from materialsScience import solenoid_multispool as msp
    n_sp = int(pt.get('n_spools', 1) or 1)
    total_depth = pt['window_depth_over_r'] * d['plunger_r_m']
    outer = []
    for _ in range(n_sp - 1):
        od2, why2 = wire_od_m(pt['outer_wire_d_mm'] * 1e-3, ms.get('wire_grade', 1))
        if od2 is None:
            mode('wire data', -1.0, why2)
            return {'ok': False, 'modes': modes, 'design': d}
        outer.append({'wire_d_m': pt['outer_wire_d_mm'] * 1e-3, 'wire_od_m': od2, 'window_depth_m': total_depth / n_sp,
                      'fill': pt['fill']})
    coat_mm = float(pt.get('shell_coat_mm') or 0.0)
    comp = msp.compose(d, outer, gap_fill=pt.get('gap_fill'), shell_coat='epoxy-832c' if coat_mm > 0 and outer
                       else None, shell_coat_thickness_m=coat_mm * 1e-3 if coat_mm > 0 else None)
    gen = comp.get('gen') or {}
    if 'checks' not in gen or comp.get('R_ohm_20C') is None:
        mode('geometry + printability', -1.0, 'refused: %s' % (comp.get('error') or gen.get('error')))
        return {'ok': False, 'modes': modes, 'design': d, 'gen': gen}
    bad = [c for c in comp['checks'] if not c['ok']]
    mode('geometry + printability', 1.0 if not bad else -1.0,
         '; '.join('%s (%s)' % (c['check'], c.get('detail', '')) for c in bad) or 'all pass')
    if bad:
        return {'ok': False, 'modes': modes, 'design': d, 'gen': gen}
    # build volume: the largest printed body (outermost shell or spool 1) upright
    bx = ms['printer']['build_mm']
    dia = 2 * max(p['rect']['r1'] for p in comp['parts'] if p['role'] == 'spool' and p['rect']) * 1e3
    hgt = d['coil_len_m'] * 1e3
    mode('build volume', min(bx[0] - dia, bx[1] - dia, bx[2] - hgt), 'largest printed body %.1f x %.1f x %.1f mm vs '
         '%s %s' % (dia, dia, hgt, ms['printer']['name'], bx), 'mm')
    R20 = comp['R_ohm_20C']
    V, duty = d['drive']['value'], d['drive']['on_s'] / d['drive']['period_s']
    i_cold = V / R20
    mode('supply current', ms['supply']['I_max_A'] - i_cold, 'cold current %.3f A vs %.2f A' % (
        i_cold, ms['supply']['I_max_A']), 'A')
    spec = sg.case_spec(gen)
    net = msp.thermal_network(comp, spec['thermal'], gap_fill=pt.get('gap_fill'))
    st = net.steady(lambda tw: duty * V * V / (R20 * (1 + ALPHA_CU * (tw - T_AMB_K))), T_AMB_K)
    if st is None:
        mode('thermal runaway', -1.0, 'no steady balance below 2000 K')
        return {'ok': False, 'modes': modes, 'design': d, 'gen': gen}
    hot_c = st['T_hot'] - 273.15
    lims = _limits(gen, ms)
    if coat_mm > 0 and outer:
        from materialsScience import solenoid_spool_fdm as sf2
        ci = sf2.coating_info('epoxy-832c')
        if ci.get('max_service_C') is not None:
            lims.append(('coat epoxy-832c service', ci['max_service_C'], 'material row'))
    if pt.get('gap_fill'):
        from materialsScience import solenoid_spool_fdm as sf3
        ci = sf3.coating_info(pt['gap_fill'])
        if ci.get('max_service_C') is not None:
            lims.append(('potting %s service' % pt['gap_fill'], ci['max_service_C'], 'material row'))
    lam = lamination(pt, ms)
    if lam['parts'] and lam['epoxy_m'] > 0:
        from materialsScience import solenoid_spool_fdm as sf4
        ci = sf4.coating_info(ms['sheet_epoxy'])
        if ci.get('max_service_C') is not None:
            t_case_c = st['T_c'] - 273.15
            mode('thermal: core sheet epoxy %s service' % ms['sheet_epoxy'], ci['max_service_C'] - t_case_c,
                 'core (case node) %.1f C vs %.1f C' % (t_case_c, ci['max_service_C']), 'K')
    if ms.get('response_s'):
        core = next((c for c in spec['cores'] if c['name'] == ms['core']), None)
        mu_r = float(core['mu_r']) if core else 4000.0
        taus = eddy_taus(gen, pt, ms, mu_r)
        worst = max(taus.items(), key=lambda kv: kv[1][0])
        allow = ms['eddy_tau_frac'] * ms['response_s']
        mode('eddy response', allow - worst[1][0], 'slowest part %s tau %.3g ms (%s, mu_r %.0f upper bound) vs %.3g ms '
             '(%.2f x response %.3g ms, ASSUMED share)' % (worst[0], worst[1][0] * 1e3, worst[1][1], mu_r, allow * 1e3,
                                                           ms['eddy_tau_frac'], ms['response_s'] * 1e3), 's')
    for name, lim_c, src in lims:
        mode('thermal: ' + name, lim_c - hot_c, 'hot spot %.1f C vs %.1f C (%s)' % (hot_c, lim_c, src or '-'), 'K')
    ok = all(m['ok'] for m in modes.values())
    r_hot = R20 * (1 + ALPHA_CU * (st['T_w'] - T_AMB_K))
    return {'ok': ok, 'modes': modes, 'design': d, 'gen': gen, 'spec': spec, 'steady': st, 'comp': comp,
            'i_hot_A': V / r_hot, 'R20': R20,
            'size': {'outer_d_mm': 2 * comp['derived']['housingOuterRadiusM'] * 1e3,
                     'length_mm': comp['derived']['overallLengthM'] * 1e3}}


def force_over_stroke(spec, core_name, current, fractions=(0.0, 0.5, 1.0), coils=None, laminated=None):
    """Plunger force at fractions of the stroke at one current, by the run's nonlinear FEM on its focused mesh."""
    from materialsScience.solenoid_actuator_case import magnetic_regions, coil_rects
    from materialsScience.engines.fem_axisym_magnetostatic_nl import solve_axisym_magnetostatic_nl
    core = next(c for c in spec['cores'] if c['name'] == core_name)
    regs, _ = magnetic_regions(spec, core)
    if laminated:
        from materialsScience.engines.bh_curves import stacked_curve
        ids = ['plunger'] + [f['id'] for f in spec['geometry'].get('frame') or ()]
        for i, pid in enumerate(ids):
            if pid in laminated['parts']:
                if not regs[i].get('bh'):
                    return {'ok': False, 'error': 'laminated %s needs a B-H curve region (saturating magnetics)' % pid}
                regs[i] = dict(regs[i], bh=stacked_curve(regs[i]['bh'], laminated['sf'], laminated['parts'][pid],
                                                         laminated['source']))
    coils = list(coils) if coils else coil_rects(spec)
    turns_global = 1.0 if all('turns' in c for c in coils) else spec['winding']['turns']
    box = spec['geometry']['box']
    xs = spec['positions_m']
    allr = [dict(r, z0=r['z0'] + x, z1=r['z1'] + x) if r.get('moves') else r for x in xs for r in regs] + list(coils)
    focus = {'cell_m': spec['mesh']['cell_m'], 'r0': min(r['r0'] for r in allr), 'r1': max(r['r1'] for r in allr),
             'z0': min(r['z0'] for r in allr), 'z1': max(r['z1'] for r in allr)}
    out = []
    for f in fractions:
        x = f * spec['stroke_m'][1]
        rr = [{k: v for k, v in (dict(r, z0=r['z0'] + x, z1=r['z1'] + x) if r.get('moves') else r).items()
               if k != 'moves'} for r in regs]
        res = solve_axisym_magnetostatic_nl(box['r_max_m'], box['z_max_m'], coils=coils, regions=rr,
                                            turns=turns_global, current=current,
                                            refine=int(spec.get('refine', 12)), mesh_focus=focus,
                                            force_bodies={'moving': [0]})
        if not res.get('ok'):
            return {'ok': False, 'error': 'x = %g m: %s' % (x, res.get('error'))}
        out.append({'x_m': x, 'force_N': res['bodyForceZN']['moving'], 'peakB_T': res['peakBT']})
    return {'ok': True, 'points': out}


def evaluate(pt, material_set=None, space=None, field=True):
    """Both tiers. The field tier runs only when every cheap mode passes (stated in the result)."""
    ms = dict(MATERIAL_SET_DEFAULT, **(material_set or {}))
    r = evaluate_cheap(pt, ms, space)
    out = {'point': dict(pt), 'ok': r['ok'], 'modes': r['modes'], 'size': r.get('size'),
           'i_hot_A': r.get('i_hot_A'), 'steady': r.get('steady'), 'R20': r.get('R20'),
           'turns': (r.get('design') or {}).get('turns'), 'fieldTier': 'not run (a cheap mode failed)'}
    if not (field and r['ok']):
        if not field:
            out['fieldTier'] = 'not requested'
        return out
    lam = lamination(pt, ms)
    fo = force_over_stroke(r['spec'], ms['core'], r['i_hot_A'], coils=r['comp']['coils'],
                           laminated=lam if lam['parts'] else None)
    if not fo['ok']:
        out['modes']['force over stroke'] = {'margin': None, 'ok': False, 'detail': fo['error'], 'unit': 'N'}
        out['ok'] = False
        out['fieldTier'] = 'failed'
        return out
    m_pl = r['comp']['gen']['derived']['plungerMassGeomKg']
    out['modes']['force over stroke'] = force_mode(fo['points'], pt, ms, m_pl, r['i_hot_A'])
    out['force'] = fo['points']
    out['ok'] = all(m['ok'] for m in out['modes'].values())
    out['fieldTier'] = 'run (3 focused nonlinear solves)'
    return out


def lifts_weight(pt, ms):
    """Orientation: the point's 'orientation' axis when present ('vertical-lift' | 'horizontal'), else the material
    set's lift_weight flag."""
    o = pt.get('orientation')
    return (o == 'vertical-lift') if o else bool(ms.get('lift_weight'))


def force_mode(points, pt, ms, plunger_mass_kg, i_hot):
    """Force mode, POINTWISE over the stroke: load(x) = force_req_N (at the open position) + spring_N_per_mm x travel
    (mm from open; 0 when the axis is absent) + plunger weight if it lifts. margin = min_x (F(x) - load(x)) at the hot
    current. x = 0 is the open position in both families' force_over_stroke (force rises as the gap closes)."""
    k = float(pt.get('spring_N_per_mm') or 0.0)
    w = plunger_mass_kg * G_N_KG if lifts_weight(pt, ms) else 0.0
    worst = None
    for q in points:
        load = pt['force_req_N'] + k * q['x_m'] * 1e3 + w
        m = q['force_N'] - load
        if worst is None or m < worst[0]:
            worst = (m, q, load)
    m, q, load = worst
    return {'margin': m, 'ok': m > 0, 'unit': 'N',
            'detail': 'worst at %.2f mm travel: force %.3f N vs load %.3f N (open %.3f + spring %.3f N/mm%s) at the HOT '
                      'current %.3f A' % (q['x_m'] * 1e3, q['force_N'], load, pt['force_req_N'], k,
                                          ' + plunger weight %.3f N' % w if w else ', horizontal', i_hot)}


def latin_hypercube(space, n, seed=0):
    import random
    rng = random.Random(seed)
    axes = {k: v for k, v in space.items() if isinstance(v, list)}
    cols = {}
    for k, v in axes.items():
        if len(v) == 2 and all(isinstance(x, float) for x in v):        # continuous [lo, hi]
            cuts = [(i + rng.random()) / n for i in range(n)]
            rng.shuffle(cuts)
            cols[k] = [v[0] + c * (v[1] - v[0]) for c in cuts]
        else:                                                           # discrete choices, balanced
            seq = [v[i % len(v)] for i in range(n)]
            rng.shuffle(seq)
            cols[k] = seq
    return [{k: cols[k][i] for k in cols} for i in range(n)]


def summarise(results, space):
    """Pass rates per mode, the success set's parameter ranges, the largest viable design."""
    n = len(results)
    modes = {}
    for r in results:
        for name, m in r['modes'].items():
            s = modes.setdefault(name, {'evaluated': 0, 'passed': 0})
            s['evaluated'] += 1
            s['passed'] += 1 if m['ok'] else 0
    first_fail = {}
    for r in results:
        if not r['ok']:
            f = next((name for name, m in r['modes'].items() if not m['ok']), 'unknown')
            first_fail[f] = first_fail.get(f, 0) + 1
    ok = [r for r in results if r['ok']]
    ranges = {}
    for k in (k for k, v in space.items() if isinstance(v, list)):
        vals = [r['point'][k] for r in ok]
        if vals:
            ranges[k] = [min(vals), max(vals)] if isinstance(vals[0], float) else sorted(set(vals))
    largest = max(ok, key=lambda r: (r['size']['outer_d_mm'] ** 2) * r['size']['length_mm'], default=None)
    return {'points': n, 'viable': len(ok), 'modes': modes, 'firstFailure': first_fail, 'viableRanges': ranges,
            'largestViable': largest}


#: declared monotone directions (assumptions; design_space drops any the data contradict)
HINTS_THERMAL = {'V': +1, 'duty': +1, 'fill': -1}
HINTS_SUPPLY = {'V': +1, 'fill': -1}


def axes_from_space(space):
    out = []
    for k, v in space.items():
        if not isinstance(v, list):
            continue
        if len(v) == 2 and all(isinstance(x, float) for x in v):
            out.append({'name': k, 'kind': 'continuous', 'range': list(v)})
        else:
            out.append({'name': k, 'kind': 'discrete', 'values': list(v)})
    return out


def hints_for(ms, sp):
    """Declared monotonic hints for one material set (thermal modes: V, duty up = worse, fill down = worse; supply:
    V up, fill down), over the thermal modes a probe point reports."""
    axes = axes_from_space(sp)
    probe = evaluate_cheap({a['name']: (a['range'][0] if a['kind'] == 'continuous' else a['values'][0])
                            for a in axes}, ms, sp)
    hints = {'supply current': dict(HINTS_SUPPLY)}
    for m in probe['modes']:
        if m.startswith('thermal'):
            hints[m] = dict(HINTS_THERMAL)
    if probe.get('gen') is not None:
        for name in [n for n, _, _ in _limits(probe['gen'], ms)]:
            hints.setdefault('thermal: ' + name, dict(HINTS_THERMAL))
    return hints


def explore(material_set=None, space=None, field=False, seed_n=60, explore_n=30, grow=(('plunger_r_mm', +1),
            ('stroke_mm', +1)), seed=0, tol=0.02, sink=None):
    """The elimination / exploration / creep loop (simulations.design_space) over one material set.
    -> (explorer, report). size = housing outer diameter^2 x overall length (mm^3 scale)."""
    from simulations.design_space import Explorer
    ms = dict(MATERIAL_SET_DEFAULT, **(material_set or {}))
    sp = dict(SPACE_DEFAULT, **(space or {}))
    axes = axes_from_space(sp)
    hints = hints_for(ms, sp)

    def ev(pt):
        return evaluate(pt, ms, sp, field=field)
    E = Explorer(axes, ev, hints=hints, size_key=lambda p: (p['size']['outer_d_mm'] ** 2) * p['size']['length_mm'],
                 seed=seed, tol=tol, sink=sink)
    E.seed(seed_n)
    E.explore(explore_n)
    grown = [E.expand(a, d) for a, d in grow]
    rep = E.report([{'axis': g['axis'], 'direction': g['direction'], 'boundary': g['reached'],
                     'reason': g['limitedBy'], 'trades': g.get('trades')} for g in grown])
    rep['materialSet'] = {k: v for k, v in ms.items()}
    rep['expansions'] = grown
    return E, rep
