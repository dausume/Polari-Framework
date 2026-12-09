"""
@module materialsScience.solenoid_viability_dframe

mpe-17 V5: the viability evaluator for family F2 (solenoid_dframe: all-laminated D-frame, printed rectangular bobbin),
same contract as solenoid_viability.evaluate (per-mode margins; cheap tier, then the planar FEM force tier), so the
design_space Explorer maps its limit-state surfaces the same way.

Cheap modes: wire / window, geometry + printability, build volume (the bobbin), supply current, thermal (winding hot
spot vs the bobbin polymer HDT and the enamel class; the sheet epoxy's service limit vs the winding MEAN temperature as
an upper bound for the frame), eddy response (sheet diffusion time; all parts are laminated). Field: min force over the
stroke at the hot current vs load + plunger weight.
Thermal model: the winding_thermal network on an EQUIVALENT round winding (same inner perimeter, build, height), open
(no case node: frame conduction ignored -> hotter, conservative). Labelled in every result.
"""
import math

from materialsScience.solenoid_viability import ALPHA_CU, MATERIAL_SET_DEFAULT, T_AMB_K, wire_od_m

SPACE_DFRAME = {
    'w_p_mm': [3.0, 30.0],                 # plunger width (in the sheet plane)
    'depth_over_wp': [0.5, 3.0],           # stack depth / plunger width
    'stroke_mm': [1.0, 20.0],
    'coil_len_over_stroke': [1.5, 6.0],
    'window_over_wp': [0.3, 2.0],
    'wire_d_mm': [0.2, 0.25, 0.315, 0.4, 0.5, 0.63],
    'fill': [0.6, 1.0],
    'V': [12.0, 24.0],
    'duty': [0.05, 0.5],
    'period_s': 1.0,
    'force_req_N': [0.05, 5.0],
    'sheet_epoxy_um': [0.0, 10.0, 25.0, 50.0, 100.0],
}


def design(pt, ms):
    from materialsScience import electrical_steel_laminations as L
    od, why = wire_od_m(pt['wire_d_mm'] * 1e-3, ms.get('wire_grade', 1))
    if od is None:
        return None, why
    wp = pt['w_p_mm'] * 1e-3
    ep = float(pt.get('sheet_epoxy_um') or 0.0) * 1e-6
    t_sheet = L.M400_50A['thickness_m'][0]
    sf = L.M400_50A['stacking_factor_min'][0] * L.stack_factor(t_sheet, ep)
    return {'w_p_m': wp, 'depth_m': pt['depth_over_wp'] * wp, 'stroke_m': pt['stroke_mm'] * 1e-3,
            'coil_len_m': pt['stroke_mm'] * 1e-3 * pt['coil_len_over_stroke'], 'window_m': pt['window_over_wp'] * wp,
            'wire_d_m': pt['wire_d_mm'] * 1e-3, 'wire_od_m': od, 'fill': pt['fill'],
            'clearance_m': max(0.0002, 0.02 * wp), 'end_gap_m': 0.0001,
            'spool': {'material': ms['spool'], 'printer': None}, 'sf': sf, 'sheet_m': t_sheet, 'epoxy_m': ep}, None


def evaluate(pt, material_set=None, field=True):
    from materialsScience import solenoid_dframe as F
    from materialsScience import solenoid_spool_fdm as sf
    from materialsScience.engines import winding_thermal as wt
    from materialsScience.solenoid_actuator_case import DEMO_SPEC
    ms = dict(MATERIAL_SET_DEFAULT, **(material_set or {}))
    modes = {}

    def mode(name, margin, detail, unit=''):
        modes[name] = {'margin': margin, 'ok': margin is not None and margin > 0, 'detail': detail, 'unit': unit}

    def done(**kw):
        out = {'point': dict(pt), 'ok': all(m['ok'] for m in modes.values()), 'modes': modes, 'family': 'F2 D-frame'}
        out.update(kw)
        return out
    p, why = design(pt, ms)
    if p is None:
        mode('wire data', -1.0, why)
        return done()
    g = F.generate(p)
    mode('wire / window', g.get('fitMargin', -1.0), '%s turns fit' % g.get('turnsFit', 0), 'wire diameters')
    if 'regions' not in g:
        return done()
    bad = [c for c in g['checks'] if not c['ok']]
    mode('geometry + printability', 1.0 if not bad else -1.0,
         '; '.join('%s (%s)' % (c['check'], c.get('detail', '')) for c in bad) or 'all pass')
    if bad:
        return done()
    bx = ms['printer']['build_mm']
    b = g['bobbin']
    dims = sorted([b['w_mm'], b['d_mm'], b['h_mm']])
    mode('build volume', min(sorted(bx)[i] - dims[i] for i in range(3)), 'bobbin %.1f x %.1f x %.1f mm vs %s %s' % (
        b['w_mm'], b['d_mm'], b['h_mm'], ms['printer']['name'], bx), 'mm')
    R20 = g['R_ohm_20C']
    V, duty = pt['V'], pt['duty']
    mode('supply current', ms['supply']['I_max_A'] - V / R20, 'cold current %.3f A vs %.2f A' % (
        V / R20, ms['supply']['I_max_A']), 'A')
    th = DEMO_SPEC['thermal']
    src = th.get('sources') or {}
    te = g['thermalEquivalent']
    net = wt.winding_network({'winding': {
        'r_inner_m': te['r_inner_m'], 'r_outer_m': te['r_outer_m'], 'height_m': te['height_m'], 'z0_m': te['z0_m'],
        'turns': g['turns'], 'wire_d_m': p['wire_d_m'], 'wire_od_m': p['wire_od_m'],
        'k_enamel_W_mK': th['k_enamel_W_mK'], 'emissivity': th['winding_emissivity'], 'matrix': th.get('matrix', 'air'),
        'sources': {'k_enamel': src.get('k_enamel', ''), 'emissivity': src.get('winding_emissivity', '')}},
        'case': None, 'orientation': th.get('orientation', 'vertical')})
    st = net.steady(lambda tw: duty * V * V / (R20 * (1 + ALPHA_CU * (tw - T_AMB_K))), T_AMB_K)
    if st is None:
        mode('thermal runaway', -1.0, 'no steady balance below 2000 K')
        return done()
    hot_c, mean_c = st['T_hot'] - 273.15, st['T_w'] - 273.15
    lim = sf.spool_material_limit(ms['spool'])
    if lim.get('limit_C') is not None:
        mode('thermal: bobbin %s HDT' % lim['material'], lim['limit_C'] - hot_c, 'hot spot %.1f C vs %.1f C (%s; '
             'equivalent round winding, open)' % (hot_c, lim['limit_C'], lim.get('source', '')), 'K')
    if ms.get('enamel'):
        from materialsScience.magnet_wire import enamel_class
        e = enamel_class(ms['enamel'])
        mode('thermal: enamel %s class' % e['enamel'], e['class_C'] - hot_c, 'hot spot %.1f C vs %.1f C (%s)' % (
            hot_c, e['class_C'], e['source']), 'K')
    if p['epoxy_m'] > 0:
        ci = sf.coating_info(ms['sheet_epoxy'])
        if ci.get('max_service_C') is not None:
            mode('thermal: core sheet epoxy %s service' % ms['sheet_epoxy'], ci['max_service_C'] - mean_c,
                 'winding MEAN %.1f C (upper bound for the frame) vs %.1f C' % (mean_c, ci['max_service_C']), 'K')
    if ms.get('response_s'):
        from materialsScience import electrical_steel_laminations as L
        tau = L.eddy_time_constant_s(4000.0, L.M400_50A['resistivity_ohm_m'][0], p['sheet_m'], 'slab')
        allow = ms['eddy_tau_frac'] * ms['response_s']
        mode('eddy response', allow - tau, 'every part laminated: sheet tau %.3g ms vs %.3g ms' % (tau * 1e3, allow * 1e3),
             's')
    r_hot = R20 * (1 + ALPHA_CU * (st['T_w'] - T_AMB_K))
    i_hot = V / r_hot
    size = {'outer_d_mm': max(g['size']['width_mm'], g['size']['depth_mm']), 'length_mm': g['size']['height_mm'],
            'volume_mm3': g['size']['width_mm'] * g['size']['height_mm'] * g['size']['depth_mm']}
    if not (field and all(m['ok'] for m in modes.values())):
        return done(size=size, i_hot_A=i_hot, R20=R20, turns=g['turns'],
                    fieldTier='not requested' if not field else 'not run (a cheap mode failed)')
    from materialsScience.engines.bh_curves import stacked_curve
    curve = stacked_curve(ms.get('sheet', 'M400-50A'), p['sf'], 'along', 'D-frame stack')
    fo = F.force_over_stroke(g, i_hot, curve)
    if not fo['ok']:
        mode('force over stroke', None, fo['error'], 'N')
        return done(size=size, fieldTier='failed')
    from materialsScience.solenoid_viability import force_mode
    modes['force over stroke'] = force_mode(fo['points'], pt, ms, g['plungerMassKg'], i_hot)
    modes['force over stroke']['detail'] += ' (planar, no end turns)'
    return done(size=size, i_hot_A=i_hot, R20=R20, turns=g['turns'], force=fo['points'],
                fieldTier='run (3 planar nonlinear solves)')


def explore(material_set=None, space=None, field=False, seed_n=60, explore_n=30, grow=(('w_p_mm', +1),),
            seed=0, tol=0.02):
    from simulations.design_space import Explorer
    from materialsScience.solenoid_viability import axes_from_space
    ms = dict(MATERIAL_SET_DEFAULT, **(material_set or {}))
    sp = dict(SPACE_DFRAME, **(space or {}))
    axes = axes_from_space(sp)
    fixed = {k: v for k, v in sp.items() if not isinstance(v, list)}
    E = Explorer(axes, lambda pt: evaluate(pt, ms, field=field), fixed=fixed,
                 size_key=lambda q: q['size']['volume_mm3'], seed=seed, tol=tol)
    E.seed(seed_n)
    E.explore(explore_n)
    grown = [E.expand(a, d) for a, d in grow]
    rep = E.report([{'axis': g['axis'], 'direction': g['direction'], 'boundary': g['reached'],
                     'reason': g['limitedBy'], 'trades': g.get('trades')} for g in grown])
    rep['materialSet'] = ms
    rep['expansions'] = grown
    return E, rep
