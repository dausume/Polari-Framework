"""Selftest: cited wire / lamination data and the solenoid viability layer (cheap tier).

  PYTHONPATH=.:modules python3 -m materialsScience.selftest_solenoid_viability
"""
import math
import numpy as np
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
    from materialsScience import magnet_wire as mw
    from materialsScience import electrical_steel_laminations as L
    from materialsScience import solenoid_viability as v
    od, src = mw.grade_od_m(0.25e-3, 1)
    check('IEC 60317-0-1 Table 1: 0.250 mm grade 1 max OD 0.281 mm, grade 3 0.312 mm',
          abs(od - 0.281e-3) < 1e-12 and abs(mw.grade_od_m(0.25e-3, 3)[0] - 0.312e-3) < 1e-12 and 'IEC' in src)
    check('an untabled size (0.6 mm, IEC Annex A not found) is refused, not interpolated',
          mw.grade_od_m(0.6e-3)[0] is None)
    check('enamel classes: PU 155, PAI 220, polyimide 240', mw.enamel_class('polyurethane-155')['class_C'] == 155
          and mw.enamel_class('polyamideimide-220')['class_C'] == 220 and mw.enamel_class('polyimide-240')['class_C'] == 240)
    check('lamination: M400-50A 0.50 mm, SF >= 0.96, resistivity = the pyleecan value the B-H curve carries (labelled)',
          L.M400_50A['thickness_m'][0] == 0.5e-3 and L.M400_50A['stacking_factor_min'][0] == 0.96
          and L.M400_50A['resistivity_ohm_m'][0] == 4.6e-7 and 'pyleecan' in L.M400_50A['resistivity_ohm_m'][1]
          and L.eddy_time_constant_s(4000, None, 0.5e-3) is None)
    tau_s = L.eddy_time_constant_s(4000, 4.6e-7, 0.5e-3)
    tau_c = L.eddy_time_constant_s(4000, 4.6e-7, 3e-3, 'cylinder')
    check('diffusion time constants: 0.5 mm sheet %.3g ms, 3 mm-radius solid plunger %.3g ms (upper bounds, mu_ri)'
          % (tau_s * 1e3, tau_c * 1e3), abs(tau_s - 4000 * 4e-7 * math.pi / 4.6e-7 * (0.5e-3 / math.pi) ** 2) < 1e-15
          and 50 < tau_c / tau_s < 70)
    check('geometric stacking factor: 3 um mill coat 0.988; 50 um hand epoxy 0.833',
          abs(L.stack_factor(0.5e-3, 3e-6) - 0.5 / 0.506) < 1e-12 and abs(L.stack_factor(0.5e-3, 50e-6) - 0.5 / 0.6) < 1e-12)
    check('homogenised B: SF 1 -> steel; SF 0 -> air', L.homogenised_b(1.5, 1000, 1.0) == 1.5 and
          abs(L.homogenised_b(1.5, 1000, 0.0) - 4e-7 * math.pi * 1000) < 1e-15)

    pt = dict(plunger_r_mm=3.0, stroke_mm=6.0, coil_len_over_stroke=3.0, window_depth_over_r=1.5, wire_d_mm=0.25,
              fill=0.9, V=12.0, duty=0.2, force_req_N=0.2)
    d, info = v.design_from_point(pt)
    r_h0 = d['plunger_r_m'] + d['bore_clearance_m'] + d['spool_wall_m'] + d['window_depth_m'] + d['housing_gap_m']
    check('flux continuity sizing: housing annulus area = plunger area; plates t = r_p / 2',
          abs(((r_h0 + d['housing_wall_m']) ** 2 - r_h0 ** 2) - d['plunger_r_m'] ** 2) < 1e-15
          and d['top_plate_m'] == d['plunger_r_m'] / 2)
    check('turns = fill x what fits (never more)', d['turns'] == int(0.9 * info['turns_fit']) and d['turns'] <= info['turns_fit'])
    r = v.evaluate(pt, field=False)
    names = set(r['modes'])
    check('cheap tier reports every mode: geometry, build volume, supply, spool HDT, enamel class',
          {'geometry + printability', 'build volume', 'supply current'} <= names and
          any('spool pla HDT' in n for n in names) and any('enamel' in n for n in names), names)
    check('this point: PLA spool fails thermally, enamel passes, field tier not run', not r['ok'] and
          not next(m for n, m in r['modes'].items() if 'HDT' in n)['ok'] and
          next(m for n, m in r['modes'].items() if 'enamel' in n)['ok'] and r['fieldTier'] == 'not requested')
    cool = dict(pt, duty=0.02)
    rc = v.evaluate(cool, field=False)
    check('lower duty (2 %) passes every cheap mode', rc['ok'], {n: m['detail'] for n, m in rc['modes'].items() if not m['ok']})
    # V4 laminated cores
    from materialsScience.engines.bh_curves import stacked_curve, BHCurve
    solid = BHCurve('M400-50A')
    al, ac = BHCurve(stacked_curve('M400-50A', 0.8, 'along')), BHCurve(stacked_curve('M400-50A', 0.8, 'across'))
    h = 2000.0
    b_al = 0.8 * float(np.interp(h, solid.spec['H_A_m'], solid.spec['B_T'])) + 0.2 * 4e-7 * math.pi * h
    check('stacked curve along the sheets: B_eff = SF B + (1 - SF) mu0 H at the table points; J_s scales by SF',
          abs(float(np.interp(h, al.spec['H_A_m'], al.spec['B_T'])) - b_al) < 1e-12 and abs(al.J_s - 0.8 * solid.J_s) < 1e-9)
    check('across the sheets the coats act as series gaps: H at 1.2 T x%.0f of solid' % (ac.H(1.2) / solid.H(1.2)),
          ac.H(1.2) > 100 * solid.H(1.2))
    lp = dict(pt, plate_build='laminated', plunger_build='axial-strips', sheet_epoxy_um=50.0)
    lam = v.lamination(lp, {})
    check('lamination: plates + plunger + pole, all with flux ALONG the sheets; SF = 0.96 x 0.5/0.6',
          set(lam['parts']) == {'top-plate', 'bottom-plate', 'plunger', 'pole'} and
          set(lam['parts'].values()) == {'along'} and abs(lam['sf'] - 0.96 * 0.5 / 0.6) < 1e-12)
    rs = v.evaluate(dict(pt, duty=0.05), {'response_s': 0.03}, field=False)
    rl = v.evaluate(dict(lp, duty=0.05), {'response_s': 0.03}, field=False)
    check('eddy response (30 ms required): solid plunger/pole fail (tau 17 ms > 10 ms), axial strips pass',
          not rs['modes']['eddy response']['ok'] and rl['modes']['eddy response']['ok'], (
              rs['modes']['eddy response']['detail'], rl['modes']['eddy response']['detail']))
    check('epoxy-coated sheets add the core-epoxy service limit (vs the case node)',
          any('core sheet epoxy' in n for n in rl['modes']) and not any('core sheet epoxy' in n for n in rs['modes']))
    # force mode is POINTWISE: F(x) vs load(x) = open load + spring x travel (+ weight when lifting)
    from materialsScience.solenoid_viability import force_mode, G_N_KG as _g
    pts = [{'x_m': 0.0, 'force_N': 0.08}, {'x_m': 0.003, 'force_N': 0.3}, {'x_m': 0.006, 'force_N': 11.0}]
    fh = force_mode(pts, {'force_req_N': 0.05, 'spring_N_per_mm': 0.02, 'orientation': 'horizontal'}, {}, 0.0053, 0.3)
    fv = force_mode(pts, {'force_req_N': 0.05, 'spring_N_per_mm': 0.02, 'orientation': 'vertical-lift'}, {}, 0.0053, 0.3)
    fs = force_mode(pts, {'force_req_N': 0.05, 'spring_N_per_mm': 0.1, 'orientation': 'horizontal'}, {}, 0.0053, 0.3)
    check('force mode pointwise: latch-like curve passes horizontal (worst at open, +0.03 N), fails lifting its '
          'weight, and a 0.1 N/mm spring moves the worst point to mid-stroke',
          fh['ok'] and abs(fh['margin'] - 0.03) < 1e-12 and not fv['ok'] and
          abs(fv['margin'] - (0.03 - 0.0053 * _g)) < 1e-12 and abs(fs['margin'] - (0.3 - 0.35)) < 1e-12,
          (fh, fv, fs))
    print('%d/%d checks passed' % (PASSED, PASSED + FAILED))
    return FAILED == 0


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
