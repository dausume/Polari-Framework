"""Selftest: concentric printed spools in series (solenoid_multispool), the layered radial thermal model and per-coil
turns in the field engine.

  PYTHONPATH=.:modules python3 -m materialsScience.selftest_solenoid_multispool
"""
import math
PASSED = FAILED = 0


def check(label, cond, detail=''):
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print('PASS', label)
    else:
        FAILED += 1
        print('FAIL', label, detail)


def main():
    from materialsScience.engines.winding_thermal import layered_radial_resistances as LR, radial_winding_resistances as RR
    a = RR(0.005, 0.012, 0.03, 0.4)
    b = LR([{'r0': 0.005, 'r1': 0.012, 'k': 0.4, 'p_frac': 1}], 0.03)
    check('layered thermal, one heated layer = the closed form (%.1e)' % (abs(a[0] - b[0]) / a[0]),
          abs(a[0] - b[0]) / a[0] < 1e-9 and abs(a[1] - b[1]) / a[1] < 1e-12)
    d = LR([{'r0': 0.005, 'r1': 0.012, 'k': 0.4, 'p_frac': 1}, {'r0': 0.012, 'r1': 0.013, 'k': 0.182, 'p_frac': 0}], 0.03)
    add = math.log(0.013 / 0.012) / (2 * math.pi * 0.182 * 0.03)
    check('a passive shell outside adds ln(r2/r1)/(2 pi k h) to mean and hot spot',
          abs(d[0] - a[0] - add) < 1e-9 and abs(d[1] - a[1] - add) < 1e-12)

    from materialsScience.engines.fem_axisym_magnetostatic_nl import solve_axisym_magnetostatic_nl as S
    regs = [{'r0': 0, 'z0': 0.04, 'r1': 0.004, 'z1': 0.06, 'mu_r': 1000.0}]
    one = S(0.08, 0.1, coils=[{'r0': 0.005, 'z0': 0.045, 'r1': 0.009, 'z1': 0.055}], regions=regs, turns=400,
            current=0.5, refine=6)
    two = S(0.08, 0.1, coils=[{'r0': 0.005, 'z0': 0.045, 'r1': 0.007, 'z1': 0.055, 'turns': 200},
                              {'r0': 0.007, 'z0': 0.045, 'r1': 0.009, 'z1': 0.055, 'turns': 200}],
            regions=regs, turns=1, current=0.5, refine=6)
    check('per-coil turns: a coil split in two (200 + 200 turns) = one 400-turn coil on the same mesh (flux linkage)',
          one['elements'] == two['elements'] and
          abs(one['fluxLinkageWb'] - two['fluxLinkageWb']) / one['fluxLinkageWb'] < 1e-12)

    from materialsScience import solenoid_viability as v, solenoid_multispool as M, solenoid_geometry as sg
    from materialsScience.solenoid_actuator_case import thermal_network
    from materialsScience import magnet_wire as mw
    check('cited k from the material rows: PLA 0.182 (Tychanicz), 832C 0.3; XTC-3D has none (refused)',
          M.cited_k('pla')[0] == 0.182 and M.cited_k('epoxy-832c')[0] == 0.3 and M.cited_k('epoxy-xtc3d')[0] is None)
    pt = dict(plunger_r_mm=3.0, stroke_mm=6.0, coil_len_over_stroke=3.0, window_depth_over_r=1.5, wire_d_mm=0.25,
              fill=0.9, V=12.0, duty=0.2, force_req_N=0.2)
    dd, _ = v.design_from_point(pt)
    c0 = M.compose(dd, [])
    spec = sg.case_spec(c0['gen'])
    n1, n2 = thermal_network(spec), M.thermal_network(c0, spec['thermal'])
    check('one spool through the composer = the single-spool network exactly (R_mean, R_hot)',
          c0['ok'] and abs(n1.r_w_mean - n2.r_w_mean) < 1e-12 * n1.r_w_mean and abs(n1.r_w_hot - n2.r_w_hot) < 1e-12 * n1.r_w_hot)
    od = mw.grade_od_m(0.4e-3)[0]
    outer = [{'wire_d_m': 0.4e-3, 'wire_od_m': od, 'window_depth_m': 3e-3, 'fill': 0.9}]
    c2a = M.compose(dd, outer)
    c2e = M.compose(dd, outer, gap_fill='epoxy-832c')
    roles = [L['role'] for L in c2a['thermalLayers']]
    check('two spools: layers winding-1 | gap air | shell 2 wall | winding-2, contiguous', roles ==
          ['winding-1', 'gap air', 'shell 2 wall', 'winding-2'] and all(abs(x['r1'] - y['r0']) < 1e-12 for x, y in
                                                                       zip(c2a['thermalLayers'], c2a['thermalLayers'][1:])))
    check('series R = sum of the spools\' layout R; turns per spool reported', abs(c2a['R_ohm_20C'] - sum(
        L['R_ohm_20C'] for L in c2a['layouts'])) < 1e-12 and len(c2a['coils']) == 2 and all('turns' in c for c in c2a['coils']))
    check('housing moved out by the shell build and clears the outer window', c2a['ok'] and
          c2a['derived']['housingOuterRadiusM'] > c0['derived']['housingOuterRadiusM'])
    th = spec['thermal']
    R = c2a['R_ohm_20C']

    def hot(c, gf):
        net = M.thermal_network(c, th, gap_fill=gf)
        return net.steady(lambda tw: 0.2 * 144 / (R * (1 + 0.00393 * (tw - 293.15))), 293.15)['T_hot']
    ha, he = hot(c2a, None), hot(c2e, 'epoxy-832c')
    check('potting the gaps with 832C lowers the hot spot (%.1f -> %.1f K)' % (ha, he), he < ha - 5)
    cc = M.compose(dd, outer, shell_coat='epoxy-832c', shell_coat_thickness_m=0.2e-3)

    def hr0(c):                      # housing INNER radius (its wall is resized by flux continuity)
        return next(p for p in c['parts'] if p['id'] == 'housing')['rect']['r0']
    check('a 0.2 mm 832C shell-bore coat adds a coat layer and 0.2 mm to the radial build', cc['ok'] and
          any(L['role'].startswith('coat') and abs(L['r1'] - L['r0'] - 0.2e-3) < 1e-12 for L in cc['thermalLayers'])
          and abs(hr0(cc) - hr0(c2a) - 0.2e-3) < 1e-12)
    cx = M.compose(dd, outer, shell_coat='epoxy-xtc3d')
    check('an XTC-3D shell coat is refused for the thermal model (no cited k)', not cx['ok'] and 'conductivity' in cx['error'])
    dg, _ = v.design_from_point(dict(pt, wire_d_mm=0.5, plunger_r_mm=6.0))
    cg = M.compose(dg, [{'wire_d_m': 0.5e-3, 'wire_od_m': mw.grade_od_m(0.5e-3)[0], 'window_depth_m': 4e-3, 'fill': 0.9}])
    gdep = dg['spool']['groove']['depth_m']
    check('windings seated in their printed grooves (0.5 mm wire, groove %.3f mm, tube AND shell) are not clashes'
          % (gdep * 1e3), gdep > 0 and cg['ok'] and cg['builds'][0]['groove']['depth_m'] > 0, cg.get('error'))
    r = v.evaluate(dict(pt, n_spools=2, outer_wire_d_mm=0.4, gap_fill='epoxy-832c', shell_coat_mm=0.0), field=False)
    check('viability on a 2-spool potted point reports the potting epoxy service limit', any(
        'potting epoxy-832c' in n for n in r['modes']), list(r['modes']))
    print('%d/%d checks passed' % (PASSED, PASSED + FAILED))
    return FAILED == 0


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
