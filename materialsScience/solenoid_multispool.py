"""
@module materialsScience.solenoid_multispool

mpe-17 V3a (MULTIPHYSICS_ENGINE_PLAN.md §2.15; Dustin 2026-12-06: "there can be multiple spool concentric layers and
wire sizes", "use the same epoxy if needed between the core and spool", concentric spool shells optionally
epoxy-coated: "may benefit from them structurally or it may introduce unnecessary obstructions ... explore it").

A multi-spool solenoid = the single-spool generator (solenoid_geometry.generate, spool 1 = its printed spool) with
concentric printed SHELLS slid over it, each wound with its own wire, all in SERIES (one circuit, one current).

Radial build, inner to outer (all derived; knobs labelled):
  spool 1 (generator)  tube | winding 1 | flanges to r_win1
  shell i >= 2         cap fit (CAP_FIT_RADIAL_M) | shell wall (printer wall rule + the groove depth of its wire,
                       solenoid_spool_fdm) | window depth_i (winding i; first layer in the shell's printed groove)
                       | flanges at the same z as spool 1's, out to r_win_i
  housing              r_win_last + housing gap (the generator's housing moved out by the shells' build)
Gaps between a winding and the next shell (unused window + cap fit) and the winding-to-housing gap are AIR or
POTTED with an epoxy (gap_fill). shell_coat: an epoxy layer of the coat's per-coat thickness on each shell's BORE
(the coat cannot go under the winding: it would fill the printed groove; checked, solenoid_spool_fdm rule).

What is modelled per design: parts + checks, per-spool layouts, series R, per-coil field rects (each coil its own
turns: engines take coils [{.., 'turns'}]), the layered radial thermal network (engines.winding_thermal: each
winding its own k_eff, shells / epoxy / air passive layers with cited k, potted case gap). NOT yet: the full
transient run_case with several coils (V3b); the shells' and gaps' heat capacity (steady state only here).
"""
import math

#: passive layers: k (W/m K) from the material rows, or air from the network's own law
def cited_k(material):
    """Thermal conductivity of a printed / potting material from the cited material rows: (k, source)."""
    from mech.custom import material_printing as mp

    def walk(x):
        if isinstance(x, dict):
            if x.get('property') == 'thermalConductivity' and x.get('kind') == 'value':
                yield x
            for v in x.values():
                yield from walk(v)
        elif isinstance(x, (list, tuple)):
            for v in x:
                yield from walk(v)
    bulk = mp._cited_bulk()
    if material in bulk:
        for v in walk(bulk[material]):
            return float(v['value']), v['source']
    for m in mp.spool_new_materials():
        if m.get('name') == material:
            for v in walk(m):
                return float(v['value']), v['source']
    return None, 'no cited thermal conductivity for %s' % material


def _air_k():
    from materialsScience.engines.winding_thermal import air
    return air(300.0)['k'], 'air at 300 K (winding_thermal Sutherland law)'


def _shell_groove(g, depth_m, lay, od):
    """A shell's printed pitch groove, with the same fields as solenoid_geometry's spool-tube groove: it follows its
    first wire layer's path (crossover winding, helix_centreline: turns one OD apart), so the groove seats the wire."""
    from materialsScience.solenoid_geometry import CROSSOVER_FRACTION
    L0 = lay['layers'][0]
    n1 = L0['n']
    return {'kind': 'pitch-groove', 'printable': g['printable'], 'depth_m': depth_m, 'radius_m': g.get('radius_m'),
            'pitch_m': od, 'path': 'crossover', 'crossoverFraction': CROSSOVER_FRACTION, 'turns': n1,
            'z_first_m': L0['z_first_m'],
            'handed': 'right', 'layersPerPitch': g.get('layersPerPitch'),
            'overhangFromVerticalDeg': g.get('overhangFromVerticalDeg'),
            'note': ('printed helical groove seating the first wire layer (%s)' % g.get('why', '') if g['printable'] else
                     'NO groove: %s' % g.get('why', 'not printable'))}


def compose(d, outer, gap_fill=None, shell_coat=None, shell_material=None, shell_coat_thickness_m=None):
    """d: a single-spool FDM design (spool 1 = the inner spool, its own wire / turns / window_depth_m).
    outer: [{'wire_d_m', 'wire_od_m', 'window_depth_m', 'fill' (share of the turns that fit) | 'turns'}] for
    shells 2..n. gap_fill: None (air) or a potting material name with a cited k (e.g. 'epoxy-832c').
    shell_coat: None or a coating name (solenoid_spool_fdm.coating_info) on each shell bore;
    shell_coat_thickness_m: the brushed thickness (a DESIGN choice, labelled) when the coating states no per-coat
    thickness (832C); else the coating's per-coat maximum.
    -> {'ok', 'gen' (the spool-1 generation, housing moved out), 'parts' (all), 'coils' [{r0,z0,r1,z1,turns}],
        'layouts', 'R_ohm_20C', 'thermalLayers', 'checks', 'derived', 'error'}"""
    from materialsScience import solenoid_geometry as sg
    from materialsScience import solenoid_spool_fdm as sf
    if (d.get('spool') or {}).get('kind') != 'fdm':
        return {'ok': False, 'error': 'compose() needs a printed (fdm) spool-1 design'}
    printer = d['spool']['printer']
    rules = sf.rules(printer)
    shell_mat = shell_material or d['spool']['material']
    tf = d['spool_flange_m']
    coat_t = 0.0
    checks = []
    if shell_coat:
        ci = sf.coating_info(shell_coat)
        coat_t = shell_coat_thickness_m if shell_coat_thickness_m else ci.get('per_coat_max_m')
        if coat_t is None:
            return {'ok': False, 'error': 'shell coat %s has no per-coat thickness: give one (never assumed)'
                                          % shell_coat}
    # radial build of the shells beyond spool 1's window
    builds, extra = [], 0.0
    for i, o in enumerate(outer, start=2):
        g = sf.groove(o['wire_od_m'])
        wall = math.ceil((rules['wall_min_m'] + g['depth_m']) / 1e-4 - 1e-9) * 1e-4   # next 0.1 mm, as fdm_variant
        b = {'i': i, 'cap_fit_m': sf.CAP_FIT_RADIAL_M, 'coat_m': coat_t, 'wall_m': wall, 'groove': g,
             'depth_m': o['window_depth_m'], **o}
        extra += sf.CAP_FIT_RADIAL_M + coat_t + wall + o['window_depth_m']
        builds.append(b)
    d1 = dict(d, housing_gap_m=d['housing_gap_m'] + extra)
    # flux continuity: housing annulus area = plunger area at the NEW housing radius (as solenoid_viability)
    r_h0 = (d['plunger_r_m'] + d['bore_clearance_m'] + d['spool_wall_m'] + d['window_depth_m'] + d1['housing_gap_m'])
    if d.get('housing_wall_rule') == 'flux-continuity':
        d1['housing_wall_m'] = math.sqrt(r_h0 ** 2 + d['plunger_r_m'] ** 2) - r_h0
    gen = sg.generate(d1)
    if 'checks' not in gen:
        return {'ok': False, 'error': 'spool 1: %s' % gen.get('error'), 'gen': gen}
    P = [dict(p) for p in gen['parts']]
    tube = next(p for p in P if p['id'] == 'spool-tube')
    flo = next(p for p in P if p['id'] == 'spool-flange-lower')
    z_s0, z_s1 = tube['rect']['z0'], tube['rect']['z1']
    lay1 = gen['winding']
    layouts = [dict(lay1, spool=1, wire_d_m=d['wire_d_m'], wire_od_m=d['wire_od_m'], turns=d['turns'])]
    coils = [dict(lay1['pack'], turns=d['turns'])]
    r_prev = flo['rect']['r1']                       # spool 1 flange outer = its window outer
    shell_mat_row = {'name': shell_mat, 'magnetic': False, 'printed': True}
    for b in builds:
        r_b = r_prev + b['cap_fit_m']
        r_w0 = r_b + b['coat_m'] + b['wall_m']
        r_w1 = r_w0 + b['depth_m']
        g_d = b['groove']['depth_m']
        od = b['wire_od_m']
        win_len = (z_s1 - tf) - (z_s0 + tf)
        fit = int(math.floor(win_len / od + 1e-9)) * int(math.floor((b['depth_m'] + g_d) / od + 1e-9))
        turns = int(b['turns']) if b.get('turns') else int(b.get('fill', 1.0) * fit)
        if turns < 1:
            checks.append({'check': 'shell %d winding fits (at least one turn)' % b['i'], 'ok': False,
                           'detail': 'fit %d turns' % fit})
            return {'ok': False, 'error': 'shell %d holds no turn' % b['i'], 'checks': checks, 'gen': gen}
        lay = sg.winding_layout(r_w0 - g_d, z_s0 + tf, z_s1 - tf, b['depth_m'] + g_d, b['wire_d_m'], od, turns,
                                'layered')
        if not lay['ok']:
            return {'ok': False, 'error': 'shell %d winding: %s' % (b['i'], lay['error']), 'gen': gen}
        sid = 'spool-%d' % b['i']
        P.append({'id': sid + '-shell', 'partRef': '%s/%s-shell' % (gen['ref'], sid), 'parent': 'spool',
                  'role': 'spool', 'displayName': 'spool shell %d (printed %s, slid over spool %d)' % (
                      b['i'], shell_mat, b['i'] - 1), 'kind': 'revolved', 'rect': sg._rect(r_b, r_w0, z_s0, z_s1),
                  'magnetic': False, 'moving': False, 'material': shell_mat_row,
                  'features': [_shell_groove(b['groove'], g_d, lay, od)] +
                              ([{'kind': 'bore-coat', 'coating': shell_coat, 'thickness_m': b['coat_m']}]
                               if shell_coat else []), 'note': ''})
        for end, z0, z1 in (('lower', z_s0, z_s0 + tf), ('upper', z_s1 - tf, z_s1)):
            P.append({'id': '%s-flange-%s' % (sid, end), 'partRef': '%s/%s-flange-%s' % (gen['ref'], sid, end),
                      'parent': 'spool', 'role': 'spool', 'displayName': 'spool shell %d flange, %s' % (b['i'], end),
                      'kind': 'revolved', 'rect': sg._rect(r_w0, r_w1, z0, z1), 'magnetic': False, 'moving': False,
                      'material': shell_mat_row, 'features': [], 'note': ''})
        P.append({'id': 'winding-%d' % b['i'], 'partRef': '%s/winding-%d' % (gen['ref'], b['i']),
                  'parent': 'assembly', 'role': 'coil', 'kind': 'winding', 'rect': lay['pack'],
                  'displayName': 'winding %d: %g mm wire, %d turns (series)' % (b['i'], b['wire_d_m'] * 1e3, turns),
                  'magnetic': False, 'moving': False, 'material': {'name': 'enamelled copper magnet wire'},
                  'features': [], 'note': ''})
        layouts.append(dict(lay, spool=b['i'], wire_d_m=b['wire_d_m'], wire_od_m=od, turns=turns))
        coils.append(dict(lay['pack'], turns=turns))
        b.update(r_bore_m=r_b, r_wall1_m=r_w0, r_window1_m=r_w1, turns=turns, fit=fit)
        r_prev = r_w1
    housing = next(p for p in P if p['id'] == 'housing')
    # ---- checks over ALL parts: fixed solids disjoint, each pack inside its window, housing clears the last window
    solids = [p for p in P if p['rect'] and p['kind'] != 'winding' and not p['moving']]

    def overlap(a, b, tol=1e-12):
        return (min(a['r1'], b['r1']) - max(a['r0'], b['r0']) > tol and
                min(a['z1'], b['z1']) - max(a['z0'], b['z0']) > tol)
    clash = [(a['id'], b['id']) for i, a in enumerate(solids) for b in solids[i + 1:]
             if overlap(a['rect'], b['rect'])]
    checks.append({'check': 'fixed solids (incl. shells) do not overlap', 'ok': not clash, 'detail': clash})
    packs = [p for p in P if p['kind'] == 'winding']
    # the first layer of each winding sits in the printed groove of the part it is wound on, to that groove's depth
    groove_of = {'spool-tube': d['spool']['groove']['depth_m']}
    groove_of.update({'spool-%d-shell' % b['i']: b['groove']['depth_m'] for b in builds})
    wclash = [(w['id'], s['id']) for w in packs for s in solids if overlap(w['rect'], s['rect'])
              and not (s['id'] in groove_of and s['rect']['r1'] - w['rect']['r0'] <= groove_of[s['id']] + 1e-12
                       and w['rect']['r0'] >= s['rect']['r0'])]
    checks.append({'check': 'windings clear every solid (the first layer may sit in its printed groove)',
                   'ok': not wclash, 'detail': wclash})
    checks.append({'check': 'housing clears the outermost window', 'ok': housing['rect']['r0'] >= r_prev - 1e-12,
                   'detail': 'housing r0 %.3f mm, last window %.3f mm' % (housing['rect']['r0'] * 1e3, r_prev * 1e3)})
    if shell_coat:
        for b in builds:
            checks.append({'check': 'shell %d bore coat (%.2f mm) is counted in its radial build' % (
                b['i'], b['coat_m'] * 1e3), 'ok': True})
    checks += [c for c in gen['checks'] if c['check'] not in ('fixed solids do not overlap',)]
    # ---- series resistance
    R20 = sum(L['R_ohm_20C'] for L in layouts)
    # ---- thermal layers (inner to outer, contiguous): winding, gap (fill), [coat], shell wall, winding, ...
    k_gap, src_gap = cited_k(gap_fill) if gap_fill else _air_k()
    if k_gap is None:
        return {'ok': False, 'error': src_gap}
    k_shell, src_shell = cited_k(shell_mat)
    if k_shell is None:
        return {'ok': False, 'error': src_shell}
    k_coat, src_coat = (cited_k(shell_coat) if shell_coat else (None, ''))
    if shell_coat and k_coat is None:
        return {'ok': False, 'error': 'shell coat %s: %s (no thermal conductivity read: refused)' % (shell_coat,
                                                                                                     src_coat)}
    th = []
    for j, L in enumerate(layouts):
        pk = L['pack']
        if th and pk['r0'] < th[-1]['r1'] - 1e-12:   # groove: the first layer sits into the shell wall
            th[-1]['r1'] = pk['r0']
        th.append({'r0': pk['r0'], 'r1': pk['r1'], 'turns': L['turns'], 'wire_d_m': L['wire_d_m'],
                   'wire_od_m': L['wire_od_m'], 'p_frac': L['R_ohm_20C'] / R20, 'role': 'winding-%d' % L['spool']})
        if j + 1 < len(layouts):
            b = builds[j]
            th.append({'r0': pk['r1'], 'r1': b['r_bore_m'], 'k_W_mK': k_gap, 'role': 'gap %s' % (gap_fill or 'air')})
            r = b['r_bore_m']
            if b['coat_m']:
                th.append({'r0': r, 'r1': r + b['coat_m'], 'k_W_mK': k_coat, 'role': 'coat %s' % shell_coat})
                r += b['coat_m']
            th.append({'r0': r, 'r1': b['r_wall1_m'], 'k_W_mK': k_shell, 'role': 'shell %d wall' % b['i']})
    th = [L for L in th if L['r1'] - L['r0'] > 1e-12]
    ok = all(c['ok'] for c in checks)
    return {'ok': ok, 'gen': gen, 'design': d1, 'parts': P, 'coils': coils, 'layouts': layouts, 'builds': builds,
            'R_ohm_20C': R20, 'thermalLayers': th, 'checks': checks,
            'sources': {'gap_k': src_gap, 'shell_k': src_shell, 'coat_k': src_coat},
            'derived': {'housingOuterRadiusM': housing['rect']['r1'], 'overallLengthM': gen['derived']['overallLengthM'],
                        'turnsTotal': sum(L['turns'] for L in layouts), 'spools': len(layouts)},
            'error': '' if ok else 'checks failed: ' + '; '.join(c['check'] for c in checks if not c['ok'])}


def thermal_network(ms, spec_thermal, gap_fill=None):
    """The winding / case network for a composed multi-spool solenoid: layered windings (each its own k_eff) and
    passive layers, the housing / plates as the case, the winding-to-case gap potted when gap_fill is given."""
    from materialsScience.engines import winding_thermal as wt
    th = spec_thermal
    src = th.get('sources') or {}
    lay = ms['thermalLayers']
    z0 = min(c['z0'] for c in ms['coils'])
    h = max(c['z1'] for c in ms['coils']) - z0
    wind = {'r_inner_m': lay[0]['r0'], 'r_outer_m': lay[-1]['r1'], 'height_m': h, 'z0_m': z0,
            'turns': ms['derived']['turnsTotal'], 'wire_d_m': ms['layouts'][0]['wire_d_m'],
            'wire_od_m': ms['layouts'][0]['wire_od_m'], 'k_enamel_W_mK': th['k_enamel_W_mK'],
            'emissivity': th['winding_emissivity'], 'matrix': th.get('matrix', 'air'),
            'layers': lay, 'sources': {'k_enamel': src.get('k_enamel', ''),
                                       'emissivity': src.get('winding_emissivity', '')}}
    frame = [p for p in ms['parts'] if p['magnetic'] and not p['moving']]
    case = {'rects': [dict(p['rect']) for p in frame], 'material': th['case_material'],
            'emissivity': th['case_emissivity'], 'sources': {'emissivity': src.get('case_emissivity', '')}}
    if gap_fill:
        k, s = cited_k(gap_fill)
        case['gap_fill'] = {'name': gap_fill, 'k_W_mK': k, 'source': s}
    return wt.winding_network({'winding': wind, 'case': case, 'orientation': th.get('orientation', 'vertical')})
