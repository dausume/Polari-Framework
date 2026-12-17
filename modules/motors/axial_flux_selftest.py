"""Selftest: motors.custom.axial_flux (arc axf, axf-2). Expected values derived in the comments."""
import os
import re
import json
import math
from types import SimpleNamespace as NS

from motors.axial_flux_seed import SEED_AXF_DESIGNS
from motors.custom import axial_flux as AX
from motors.custom.axf_equations import SEED_AXF_EQUATIONS, eq

R = []


def check(name, ok):
    R.append(bool(ok))
    print('%s %s' % ('PASS' if ok else 'FAIL', name))


def _mgr(designs=SEED_AXF_DESIGNS):
    from magnetics import magnet_seed as MS
    m = NS(objectTables={}, idList=[])
    m.objectTables['MotorDesignDefinition'] = {r['name']: NS(**r) for r in designs}
    opts = [r for k in dir(MS) if k.startswith('SEED') and isinstance(getattr(MS, k), list)
            for r in getattr(MS, k) if isinstance(r, dict) and str(r.get('name', '')).startswith('opt-')]
    m.objectTables['MagneticMaterialOption'] = {r['name']: NS(**r) for r in opts}
    return m


def _variant(base, **changes):
    d = dict(next(r for r in SEED_AXF_DESIGNS if r['name'] == base))
    p = json.loads(d['params_json'])
    p.update(changes)
    d.update(name='axf-test-variant', params_json=json.dumps(p))
    return d


def main():
    import numpy as np
    from polariNoCode.equation_executor import _parse_latex_to_sympy
    bad = []
    for e in SEED_AXF_EQUATIONS:
        got = sorted(str(s) for s in _parse_latex_to_sympy(e['latex']).free_symbols if str(s) != 'pi')
        if got != sorted(e['symbols']):
            bad.append((e['name'], got))
    check('all %d axf equation rows parse to exactly their declared symbols %s' % (len(SEED_AXF_EQUATIONS), bad),
          not bad)

    # 1. the engine against closed forms
    g = dict(nm=2, p=1, R=0.007, h=0.003, rp=0.0, G=0.008, Br=1.0, iron=False)
    xc = AX.field_crosscheck(None, g)
    check('engine = closed form on the axis of an isolated magnet pair, no iron (%s)' % xc, xc['rel_err'] < 1e-6)
    xc = AX.field_crosscheck(None, dict(g, iron=True))
    check('engine = closed form with the iron images summed (%s)' % xc, xc['rel_err'] < 1e-6)
    # a magnet 100 mm across over an 8 mm gap is nearly a slab: with enough images (1000 a side) the closed-form
    # column sum reaches the 1-D circuit 2 B h / (2 h + G) = 2 x 0.003 / 0.014 = 0.42857 T
    S = 0.014
    slab = sum(eq('eq-axf-cylinder-axis-bz', B=1.0, R=0.05, a=k * S - 0.003, b=k * S + 0.003, z=S / 2)
               for k in range(-999, 1001))
    lim = eq('eq-axf-gap-flux-density-1d', B=1.0, h=0.003, G=0.008)
    check('wide-magnet limit: closed-form images %.5f T vs 1-D circuit %.5f T within 0.1 %%' % (slab, lim),
          abs(slab - lim) < 1e-3 * lim)
    # the engine's image truncation for a v1909-size magnet (R 7.14 mm, h 3.175 mm, G 8.4 mm) vs 1000 images
    gv = dict(nm=2, p=1, R=0.0071438, h=0.003175, rp=0.0, G=0.0084, Br=1.0, iron=True)
    Sv = 2 * gv['h'] + gv['G']
    ref = sum(eq('eq-axf-cylinder-axis-bz', B=1.0, R=gv['R'], a=k * Sv - gv['h'], b=k * Sv + gv['h'], z=Sv / 2)
              for k in range(-999, 1001))
    got = AX.field_crosscheck(None, gv)['engine_t']
    check('engine image truncation for a v1909 magnet: %.5f vs %.5f T (< 0.05 %%)' % (got, ref),
          abs(got - ref) < 5e-4 * ref)
    # a finite magnet without iron: on-axis closed form at 0.5 mm above a 1 T, 7 mm radius, 3 mm magnet
    # = 0.5 (0.0035 / sqrt(0.007^2 + 0.0035^2) - 0.0005 / sqrt(0.007^2 + 0.0005^2)) = 0.5 (0.44721 - 0.07125) = 0.18798
    check('on-axis closed form by hand (0.18798 T)',
          abs(eq('eq-axf-cylinder-axis-bz', B=1.0, R=0.007, a=0.0, b=0.003, z=0.0035) - 0.18798) < 1e-4)

    # 2. the three seeded designs
    m = _mgr()
    v = AX.pm_card(m, 'axf-v1909-n50-2ph')
    check('v1909: 2 phases, 5 pole pairs, 20 coils, step 18 deg (drive sizing recovers p = 360 / (2 x 2 x 18) = 5)',
          (v['phases'], v['pole_pairs'], v['coils'], v['step_angle_deg']) == (2, 5, 20, 18.0))
    check('v1909: plates 18 deg apart are 90 electrical deg apart (%s)' % v['checks']['phase_separation_deg'],
          sorted(v['checks']['phase_separation_deg']) == [90.0, 270.0])
    # window (15.3 - 4.3) / 2 x 3 = 16.5 mm^2; wound d 0.225 mm; N = 0.5 x 16.5 / (pi 0.225^2 / 4) = 207.5 -> 207
    check('v1909: 207 turns at fill 0.5 (%d)' % v['turns_per_coil'], v['turns_per_coil'] == 207)
    # mean turn pi (2.15 + 7.65) mm = 30.79 mm; 207 turns = 6.37 m: Dirk's '6 sections of 6 m' of 0.2 mm wire
    check('v1909: wire per coil %.2f m, within 10 %% of Dirk\'s 6 m' % v['wire_per_coil_m'],
          abs(v['wire_per_coil_m'] - 6.0) < 0.6)
    bi = v['checks']['back_iron']
    check('v1909: Michel\'s 1 mm steel discs saturate (%.2f T vs %.1f T)' % (bi['b_t'], bi['b_sat_t']),
          bi['status'] == 'saturates')
    up = v['checks']['upper_bound_ideal_iron']['linkage_fundamental_per_turn_wb']
    check('v1909: card on the no-iron lower bound, below the ideal-iron upper bound',
          v['checks']['field_basis'].startswith('lower bound') and v['psi1_wb'] < up * 207 * 10)
    f = AX.pm_card(m, 'axf-v1909-iron3-2ph')
    check('3.2 mm discs: back iron ok (%.2f T)' % f['checks']['back_iron']['b_t'],
          f['checks']['back_iron']['status'] == 'ok' and f['checks']['field_basis'] == 'ideal iron')
    check('3.2 mm discs: k %.4f = the v1909 ideal-iron upper bound %.4f within 0.1 %%' % (
        f['torque_constant_nm_a'], 5 * up * 207 * 10), abs(f['torque_constant_nm_a'] - 5 * up * 2070) < 1e-3 *
          f['torque_constant_nm_a'])
    check('3.2 mm discs: more torque than v1909 (%.4f > %.4f N m)' % (f['holding_torque_nm'], v['holding_torque_nm']),
          f['holding_torque_nm'] > v['holding_torque_nm'])
    r = AX.pm_card(m, 'axf-r4to3-n32-3ph')
    check('4:3 design: 12 magnets / 9 coils make three balanced phases 120 deg apart, step 10 deg',
          r['phases'] == 3 and r['coils_per_phase'] == 3 and r['checks']['phase_separation_deg'] == [120.0] * 3
          and r['step_angle_deg'] == 10.0)
    # 7.92 m / (pi (3.5 + 10) mm) = 186.7 -> 186 turns
    check('4:3 design: turns from Randazzo\'s 26 ft per coil (%d)' % r['turns_per_coil'], r['turns_per_coil'] == 186)
    for c in (v, f, r):
        t = [q['torque_nm'] for q in c['curve']]
        check('%s: curve falls monotonically to 0 at no-load %.2f rps' % (c['design'], c['no_load_rps']),
              all(a >= b - 1e-12 for a, b in zip(t, t[1:])) and t[-1] == 0 and t[0] > 0)
        check('%s: rated current dissipates the allowed loss (m I^2 R_hot = %.3f W)' % (c['design'],
                                                                                    c['allowed_copper_loss_w']),
              abs(c['phases'] * c['rated_current_a'] ** 2 * c['phase_resistance_ohm_hot'] - c['allowed_copper_loss_w'])
              < 0.01 * c['allowed_copper_loss_w'])
        check('%s: every gap list says model, not measured' % c['design'], 'not measured' in c['gaps'][0])

    # 2b. axf-3: saturating 2-D FEM correction (D-axf-7 amended)
    from motors.custom.axial_flux_fem import saturation_ratio
    vf = AX.pm_card(m, 'axf-v1909-n50-2ph', fem=True)
    fr = vf['checks']['fem2d']
    check('v1909 1 mm discs: the saturating 2-D FEM keeps %.3f of the ideal-iron gap fundamental (0.84-0.86; '
          'no-iron floor %.3f)' % (fr['ratio'], fr['no_iron_ratio']), 0.84 <= fr['ratio'] <= 0.86
          and 0.55 <= fr['no_iron_ratio'] <= 0.65)
    check('v1909 FEM-corrected k %.4f lies between the no-iron bound %.4f and ideal iron %.4f' % (
        vf['torque_constant_nm_a'], v['torque_constant_nm_a'], f['torque_constant_nm_a']),
          v['torque_constant_nm_a'] < vf['torque_constant_nm_a'] < f['torque_constant_nm_a']
          and abs(vf['torque_constant_nm_a'] - fr['ratio'] * f['torque_constant_nm_a']) < 1e-3)
    P3 = json.loads(next(r for r in SEED_AXF_DESIGNS if r['name'] == 'axf-v1909-iron3-2ph')['params_json'])
    f3, _why = saturation_ratio(P3, 1.3)
    check('3.2 mm discs: the 2-D FEM confirms no saturation loss (ratio %.3f)' % f3['ratio'],
          abs(f3['ratio'] - 1.0) < 0.01)
    m4, _why = saturation_ratio(P3, 1.3, bh='M400-50A')
    check('the other B-H curve (M400-50A, pyleecan Apache-2.0) agrees for 3.2 mm (%.3f)' % m4['ratio'],
          abs(m4['ratio'] - 1.0) < 0.01)

    # 2c. axf-4 ferrite on the same envelope
    fs, fb = AX.pm_card(m, 'axf-ferrite-sintered-2ph'), AX.pm_card(m, 'axf-ferrite-bonded-2ph')
    check('sintered ferrite (B_r 0.39 T, 6 mm) gives %.0f %% of the NdFeB torque on the same envelope' % (
        100 * fs['holding_torque_nm'] / f['holding_torque_nm']), 0.25 < fs['holding_torque_nm'] / f['holding_torque_nm'] < 0.45)
    check('our bonded ferrite (B_r 0.12 T) gives less again (%.4f < %.4f N m)' % (
        fb['holding_torque_nm'], fs['holding_torque_nm']), fb['holding_torque_nm'] < fs['holding_torque_nm'])

    # 2d. axf-5: magnet-free axial-flux SRM
    import math
    from motors.custom import axf_srm as SR
    sr = SR.axf_srm_card(m, design='axf-srm-6s4r-steel')
    ck = sr['checks']
    g = SR.geometry(json.loads(next(r for r in SEED_AXF_DESIGNS if r['name'] == 'axf-srm-6s4r-steel')['params_json']))
    turns = sr['turns_per_coil'] * sr['coils_per_phase']
    rel = 4 * g['gap'] / (4e-7 * math.pi * g['bs'] * g['rm'] * g['depth'])
    check('SRM aligned inductance %.2f mH matches the hand magnetic circuit %.2f mH (4 gaps, tooth overlap) to 5 %%' % (
        sr['aligned_inductance_mh'], turns ** 2 / rel * 1e3), abs(sr['aligned_inductance_mh'] - turns ** 2 / rel * 1e3)
          < 0.05 * sr['aligned_inductance_mh'])
    lin = 0.5 * sr['rated_current_a'] ** 2 * (ck['aligned_inductance_mh'] - ck['unaligned_inductance_mh']) / 1e3 / (
        math.pi / 6)
    check('unsaturated, the co-energy torque %.4f N m equals I^2 (La - Lu) / (2 e) = %.4f to 3 %%' % (
        sr['holding_torque_nm'], lin), abs(sr['holding_torque_nm'] - lin) < 0.03 * lin)
    ed = {e_['regime'].split(' (')[0]: e_ for e_ in ck['validity_edges']}
    check('SRM solid steel: the 14.5 mm teeth are fully penetrated only to %.3f rev/s (hand 0.14)' % (
        ed['eddy penetration']['edge_rps']), abs(ed['eddy penetration']['edge_rps'] - 0.14) < 0.01)
    curve = sr['curve']
    check('the SRM curve ENDS at the validity edge %.3f rev/s, far below the voltage base speed %.1f (no zero point)'
          % (sr['valid_speed_max_rps'], sr['base_speed_rps']),
          abs(curve[-1]['speed_rps'] - sr['valid_speed_max_rps']) < 1e-3 and curve[-1]['torque_nm'] > 0
          and sr['valid_speed_max_rps'] < 0.2 < sr['base_speed_rps'])
    lamd = SR.srm_card(_mgr(SEED_AXF_DESIGNS + [_variant('axf-srm-6s4r-steel', steel_lamination_mm=0.5, steel_stacking_factor=1.0)]),
                       'axf-test-variant')
    check('0.5 mm laminations move the edge to the current-rise limit (%.2f rev/s)' % lamd['valid_speed_max_rps'],
          lamd['valid_speed_max_rps'] > 3 and 'flat-topped' in min(lamd['checks']['validity_edges'],
                                                                     key=lambda x: x['edge_rps'])['regime'])
    check('SRM arc rules hold (tooth 32, segment 36, stroke 30, pitch 90 deg)', all(r_['holds'] for r_ in ck['arc_rules']))
    check('SRM card: no magnet, so no unpowered holding, no detent and no shorted braking',
          not ck['holds_unpowered'] and not ck['shorted_winding_braking'] and sr['detent_torque_nm'] == 0
          and sr['torque_constant_nm_a'] == 0 and sr['motor_kind'] == 'axial-flux-reluctance')
    row = next(r for r in m.objectTables['MotorModelEntry'].values() if r.name == 'axf-model-srm-6s4r-steel')
    check('the SRM model row is kind axial-flux-reluctance, topology axial-dual-stator',
          row.motor_kind == 'axial-flux-reluctance' and row.topology == 'axial-dual-stator')
    m2 = _mgr(SEED_AXF_DESIGNS + [_variant('axf-srm-6s4r-steel', tooth_arc_deg=28.0)])
    bad = SR.srm_card(m2, 'axf-test-variant')
    check('a 28 deg tooth (below the 30 deg stroke) is refused: no starting torque', 'arc rules fail' in
          bad.get('error', ''))
    # review 2026-12-15 item 2: ONE winding layout for resistance and the field section; fit checked
    P64 = json.loads(next(r for r in SEED_AXF_DESIGNS if r['name'] == 'axf-srm-6s4r-steel')['params_json'])
    g64 = SR.geometry(P64)
    sec64 = SR._section(g64, True, dict(bh='frohlich-iron'))['coils']
    L_, ws_, c0_, cw_ = g64['L'], g64['bs'] * g64['rm'], g64['clear'], g64['cw']
    old64 = []
    for c in sec64[:1] + sec64[4:5]:
        ylo, yhi, xc_ = c['y0'], c['y1'], L_ / 2
        old64 += [(xc_ - ws_ / 2 - c0_ - cw_, ylo, 1.0), (xc_ + ws_ / 2 + c0_, ylo, -1.0),
                  (ws_ / 2 + c0_, ylo, 1.0), (L_ - ws_ / 2 - c0_ - cw_, ylo, -1.0)]
    check('6/4 field section unchanged: the same 8 coil sides (4 coils, both stators) as before the shared layout',
          sorted((round(c['x0'], 12), round(c['y0'], 12), c['sign']) for c in sec64)
          == sorted((round(a, 12), round(b, 12), c_) for a, b, c_ in old64))
    check('6/4: resistance and field section both count %d coils per phase' % sr['coils_per_phase'],
          sr['coils_per_phase'] == 4 == sum(1 for c in sec64 if c['sign'] > 0))
    m128 = _mgr(SEED_AXF_DESIGNS + [_variant('axf-srm-6s4r-steel', stator_teeth=12, rotor_segments=8,
                                             tooth_arc_deg=16.0, segment_arc_deg=18.0)])
    r128 = SR.srm_card(m128, 'axf-test-variant', rating_only=True)
    g128 = SR.geometry(json.loads(m128.objectTables['MotorDesignDefinition']['axf-test-variant'].params_json))
    sec128 = SR._section(g128, True, dict(bh='frohlich-iron'))['coils']
    check('12/8: resistance and field section both count 8 coils per phase (were 8 vs 4) %s' % r128.get('error', ''),
          'error' not in r128 and r128['winding']['coils_per_phase'] == 8
          and sum(1 for c in sec128 if c['sign'] > 0) == 8 and abs(sum(c['sign'] for c in sec128)) < 1e-12)
    check('12/8: the tooth half a turn away is A+ (layout + - + -), not the 6/4 end tooth\'s A-',
          SR.phase_layout(12, 3) == [(0, 1), (3, -1), (6, 1), (9, -1)]
          and next(c for c in sec128 if c['x0'] < g128['bs'] * g128['rm'])['sign'] == -1.0)
    m65 = _mgr(SEED_AXF_DESIGNS + [_variant('axf-srm-6s4r-steel', rotor_segments=5)])
    r65 = SR.srm_card(m65, 'axf-test-variant')
    check('an unsupported tooth / pole count (6/5) is refused before any field solve: %s' % r65.get('error', '')[:60],
          'do not align together' in r65.get('error', ''))
    mbig = _mgr(SEED_AXF_DESIGNS + [_variant('axf-srm-6s4r-steel', coil_turns=100000)])
    rbig = SR.srm_card(mbig, 'axf-test-variant', rating_only=True)
    check('100,000 stated turns are refused: they do not fit the coil window (%s)' % rbig.get('error', '')[:70],
          'does not fit' in rbig.get('error', '') and rbig['winding_fit']['fit'] == 'IMPOSSIBLE')
    check('the seeded 6/4 winding fits its window at the enamel OD (%s, fill %.2f)' % (
        sr['checks'].get('winding_fit'), sr['checks']['fill']), sr['checks'].get('winding_fit') in (
        'hand-windable', 'tight-hand-wind'))
    from motors.custom import axf_tests as AT0
    res = AT0.axf_test_plan(m, design='axf-srm-6s4r-steel')
    slugs = [n for n, _a in res['planned']]
    check('the SRM test plan swaps back-EMF for aligned / unaligned inductance (%s)' % slugs,
          any('inductance-aligned' in n for n in slugs) and not any('back-emf' in n for n in slugs))

    # 2e. arc mrg: the cards against the physics-model registry
    from motors.custom.axf_regimes import axf_regime_check
    rv = {x['model']: x for x in axf_regime_check(m, design='axf-v1909-n50-2ph')['results']}
    check('v1909 at %s: 0.2 mm wire is skin- and proximity-negligible (%.4f, %.4f)' % (
        '67 Hz', rv['conductor.skin_effect.round_wire']['pi'], rv['conductor.proximity.round_wire']['pi']),
          rv['conductor.skin_effect.round_wire']['decision'] == 'baseline sufficient'
          and rv['conductor.proximity.round_wire']['decision'] == 'baseline sufficient')
    check('v1909: back-iron saturation is flagged and the saturating FEM (axf-3) is already applied',
          rv['magnetic.nonlinear_bh']['decision'] == 'successor applied')
    check('v1909: the rotor back iron sees no alternating flux in its frame (D-mrg-14)',
          rv['magnetic.core_eddy_diffusion']['decision'] == 'baseline sufficient')
    check('winding position stays not evaluated until the manufacturing level supplies its limit (mrg-2)',
          rv['manufacturing.winding_position']['decision'] == 'not evaluated')
    rs = {x['model']: x for x in axf_regime_check(m, design='axf-srm-6s4r-steel')['results']}
    check('SRM: eddy diffusion sits exactly at its edge (Pi %.3f) where the card curve ends' % (
        rs['magnetic.core_eddy_diffusion']['pi']), abs(rs['magnetic.core_eddy_diffusion']['pi'] - 1) < 0.01
          and rs['magnetic.core_eddy_diffusion']['decision'] == 'successor applied')
    check('SRM: the core is a real share of the reluctance (Pi %.3f, gap weight %.0f %%)' % (
        rs['magnetic.finite_core_permeability']['pi'], 100 / (1 + rs['magnetic.finite_core_permeability']['pi'])),
          0.05 < rs['magnetic.finite_core_permeability']['pi'] < 0.3)

    # 2f. arc mrg (mrg-1b): sensitivities, checked against closed forms at the thermal limit
    from motors.custom.axf_sensitivity import axf_sensitivity
    sv = axf_sensitivity(m, design='axf-v1909-iron3-2ph', params='fill,h_w_m2k,t_winding_max_c')
    S_ = {x['param']: x['S'] for x in sv['ranking']}
    check('heat-limited torque goes as sqrt(h): S_h = %.3f (0.5)' % S_['h_w_m2k'], abs(S_['h_w_m2k'] - 0.5) < 0.02)
    check('more fill = more turns at fixed wire: T ~ N I, I ~ 1/sqrt(R ~ N) -> S_fill = %.3f (0.5)' % S_['fill'],
          abs(S_['fill'] - 0.5) < 0.05)
    tl = 50.0
    s_t = 0.5 * (tl / (tl - 25.0) - 0.00393 * tl / (1 + 0.00393 * (tl - 20)))
    check('winding limit: S_T = %.3f vs 0.5 (T/dT - a T/(1 + a (T - 20))) = %.3f' % (S_['t_winding_max_c'], s_t),
          abs(S_['t_winding_max_c'] - s_t) < 0.02)
    check('the ranking names each parameter\'s manufacturing lever', all(x['lever'] for x in sv['ranking']))

    # 2g. arc mrg (mrg-2): a card per manufacturing level
    from motors.custom.axf_levels import level_tolerance, level_bands
    t_f, _ = level_tolerance(m, 'process:fdm-print')
    t_r, _ = level_tolerance(m, 'process:resin-print')
    t_b, lim_b = level_tolerance(m, 'process:fdm-print-bladed')
    check('level tolerances: FDM %s (range high end 0.20), resin %s (0.05), bladed %s (unknown, %s)' % (
        t_f, t_r, t_b, (lim_b or {}).get('basis')), t_f == 0.2 and t_r == 0.05 and t_b is None)
    lb = level_bands(m, 'axf-v1909-iron3-2ph', ['P1-resin', 'P2-bladed-fdm'])
    rs, bl = lb['levels']
    ht = rs['band']['holding_torque_nm']
    # first order: spread = |S_gap| x 2t/g = 0.24 x 0.1 = 2.4 %
    check('resin band brackets the nominal and its width matches S_gap x 2t/g: %s %% (~2.4)' % ht['spread_pct'],
          ht['min'] < ht['nominal'] < ht['max'] and 1.8 < ht['spread_pct'] < 3.2)
    gt = {r['model']: r for r in rs['regimes']}['manufacturing.gap_tolerance']
    check('gap tolerance regime t/g = %s' % gt['pi'], abs(gt['pi'] - 0.05) < 1e-9)
    check('an undetermined level gives no band and unknown regimes',
          bl['band'] is None and all(r['decision'] == 'not evaluated' for r in bl['regimes']))

    # 2h. arc mrg (mrg-3): laminated steel
    from materialsScience.engines.bh_curves import BHCurve, MU0 as _MU0
    import numpy as _np
    a_, b_ = BHCurve('frohlich-iron', mu_ri=1000), BHCurve('frohlich-iron', mu_ri=1000, stack=0.9)
    t_, u_ = BHCurve('M400-50A'), BHCurve('M400-50A', stack=0.95)
    ok_ = True
    for H in (100.0, 1e3, 1e4, 1e5):
        Bs = _MU0 * H + a_.J_s * H / (a_.H_k + H)
        ok_ &= abs(float(b_.H(0.9 * Bs + 0.1 * _MU0 * H)) - H) < 1e-6 * H
    for H in (200.0, 3600.0, 57000.0):
        Bt = float(_np.interp(H, t_.spec['H_A_m'], t_.spec['B_T']))
        ok_ &= abs(float(u_.H(0.95 * Bt + 0.05 * _MU0 * H)) - H) < 1e-6 * H
    check('a stack of sheets (flux along them) is k B_steel + (1 - k) mu0 H, Frohlich and table curves', ok_)
    pe = eq('eq-axf-lamination-eddy-loss', None, B=1.0, f=50.0, t=0.5e-3, r=4.6e-7)
    check('classical eddy loss 1 T, 50 Hz, 0.5 mm, 4.6e-7 ohm m = %.0f W/m3 (pi^2 2500 2.5e-7 / 2.76e-6)' % pe,
          abs(pe - math.pi ** 2 * 2500 * 0.25e-6 / (6 * 4.6e-7)) < 1e-6 * pe)
    ml = _mgr()
    lam_c = SR.srm_card(ml, 'axf-srm-6s4r-lam05-mild')
    ed_ = {e_['regime'].split(' (')[0]: e_ for e_ in lam_c['checks']['validity_edges']}
    check('0.5 mm laminations move the eddy edge from 0.14 to %.0f rev/s; the card now ends at the flat-top edge '
          '%.2f rev/s' % (ed_['eddy penetration']['edge_rps'], lam_c['valid_speed_max_rps']),
          ed_['eddy penetration']['edge_rps'] > 100 and
          lam_c['valid_speed_max_rps'] == ed_['flat-topped current']['edge_rps'])
    check('the stacking factor costs a little torque: %.4f vs 0.0269 N*m solid' % lam_c['holding_torque_nm'],
          0.024 < lam_c['holding_torque_nm'] < 0.0269)
    bad = SR.srm_card(_mgr(SEED_AXF_DESIGNS + [_variant('axf-srm-6s4r-steel', steel_lamination_mm=0.5)]),
                      'axf-test-variant')
    check('laminations without a stacking factor are refused', 'stacking_factor' in bad.get('error', ''))

    # 2i. arc mrg (mrg-3t, D-mrg-16): conduction network to finned sinks + fan
    from motors.custom import axf_thermal as TH
    check('winding conductivity (Rayleigh, copper >> matrix): phi 0.5 in k 1 -> 3.0', abs(TH.k_winding(1.0, 0.5) - 3) < 1e-12)
    h_, re_ = TH.h_forced(3.0, 0.1)
    h_hand = 0.664 * math.sqrt(3.0 * 0.1 / 1.552e-5) * 0.709 ** (1 / 3) * 0.0261 / 0.1
    check('laminar flat plate h at 3 m/s over 100 mm = %.1f W/m2K (hand %.1f), Re %.0f' % (h_, h_hand, re_),
          abs(h_ - h_hand) < 1e-9 and re_ < 5e5)
    R_, si_ = TH.sink_resistance(0.01, 0.1, lambda hf, pitch: 2 * hf / pitch, dict(material='al-6061', fin_h_mm=15,
                                 fin_t_mm=1.5, fin_pitch_mm=5), 40.0)
    mL = math.sqrt(2 * 40 / (154 * 1.5e-3)) * (15.75e-3)
    check('fin efficiency tanh(mL)/mL = %.3f (hand %.3f)' % (si_['eta'], math.tanh(mL) / mL),
          abs(si_['eta'] - math.tanh(mL) / mL) < 1e-3)
    try:
        TH.k_of('unobtainium')
        unk = False
    except TH.Unknown:
        unk = True
    check('a material outside the cited table is unknown, never a default', unk)
    vp = json.loads(next(r for r in SEED_AXF_DESIGNS if r['name'] == 'axf-v1909-iron3-2ph')['params_json'])
    sink_ = {'material': 'al-6061', 'fin_h_mm': 15, 'fin_t_mm': 1.5, 'fin_pitch_mm': 5, 'ring_w_mm': 20}
    cards_ = {}
    for nm_, pth in (('air', dict(potting='air', former='pla', bond='epoxy', sink=sink_, air_speed_m_s=3)),
                     ('aln', dict(potting='aln-epoxy-52', former='aln', bond='aln-epoxy-52', sink=sink_,
                                  air_speed_m_s=3))):
        d_ = dict(next(r for r in SEED_AXF_DESIGNS if r['name'] == 'axf-v1909-iron3-2ph'), name='axf-test-variant',
                  params_json=json.dumps(dict(vp, thermal_path=pth)))
        cards_[nm_] = AX.pm_card(_mgr(SEED_AXF_DESIGNS + [d_]), 'axf-test-variant')
    ta, tn = cards_['air']['holding_torque_nm'], cards_['aln']['holding_torque_nm']
    check('PM: AlN plate + AlN-epoxy potting + fins + fan holds %.4f N*m vs %.4f unpotted PLA (>3x) at the same 50 C'
          % (tn, ta), tn > 3 * ta)
    thn = cards_['aln']['checks']['thermal']
    check('the fan-failed rating is carried for the derate guard: %.3f A < %.3f A' % (
        thn['fan_failed_current_a'], cards_['aln']['rated_current_a']),
          0 < thn['fan_failed_current_a'] < cards_['aln']['rated_current_a'])

    # 2j. arc mrg (mrg-3b): the SRM current-waveform simulation
    from motors.custom.axf_srm_waveform import FluxModel, simulate
    ckl = lam_c['checks']
    fm_ = FluxModel(ckl['currents_a'], ckl['psi_aligned_wb'], ckl['psi_unaligned_wb'], math.radians(32),
                    math.radians(36), 4)
    rs_ = -(fm_.geo['flat_half'] + fm_.geo['ramp'])
    sm_ = simulate(fm_, lam_c['phase_resistance_ohm_hot'], 24.0, 2 * math.pi * 0.05, lam_c['rated_current_a'], rs_,
                   -fm_.geo['flat_half'])
    check('slow full-ramp conduction reproduces the co-energy torque: %.4f vs %.4f N*m' % (
        3 * sm_['T_mean'], lam_c['holding_torque_nm']), abs(3 * sm_['T_mean'] / lam_c['holding_torque_nm'] - 1) < 0.03)
    bal = (sm_['e_in'] - sm_['e_cu'] - sm_['w_mech']) / sm_['e_in']
    check('energy balance over a cycle: in = copper + work within %.2f %%' % (100 * abs(bal)), abs(bal) < 0.01)
    wv = SR.srm_card(ml, 'axf-srm-6s4r-lam05-mild', curve_model='waveform')
    wcv = wv['curve']
    check('the waveform curve runs past the flat-top edge (%.1f -> %.1f rev/s) and falls with speed' % (
        lam_c['valid_speed_max_rps'], wcv[-1]['speed_rps']),
          wcv[-1]['speed_rps'] > 10 * lam_c['valid_speed_max_rps'] and wcv[-1]['torque_nm'] < wcv[0]['torque_nm'])
    check('every waveform point balances energy within 1 %',
          all(abs(q['energy_balance']) < 0.01 for q in wv['checks']['waveform']['points']))
    check('the eddy estimate stays below its peak-B upper bound at every point',
          all(q['eddy_loss_w_est'] <= q['eddy_loss_w_upper'] + 1e-9 for q in wcv))
    check('copper + eddy never exceed the thermal allowance on the waveform curve',
          all(q['copper_loss_w'] + q['eddy_loss_w_est'] <= wv['allowed_copper_loss_w'] * 1.01 for q in wcv))

    # 2k. arc mrg (mrg-3v): variant axes - every combination kept
    from motors.custom.axf_variants import variant_sweep, _merge
    check('a None patch removes a param (solid steel drops the lamination keys)',
          _merge({'a': 1, 'b': {'c': 2}}, {'a': None, 'b': {'d': 3}}) == {'b': {'c': 2, 'd': 3}})
    mv = _mgr()
    vs = variant_sweep(mv, 'axf-v1909-iron3-2ph', options={'potting': ['air', 'aln-epoxy-52'], 'former': ['pla'],
                                                           'cooling': ['still', 'fins-fan']})
    byc = {v['variant_code']: v for v in vs['variants']}
    check('PM sweep: 2 x 1 x 2 = %d combinations, all kept as rows with model cards' % vs['combinations'],
          vs['combinations'] == 4 and len(mv.objectTables['MotorVariantRun']) == 4 and all(
              v['status'] == 'ok' for v in vs['variants']))
    hi_ = byc['pot=aln-epoxy-52.frm=pla.cool=fins-fan']['holding_torque_nm']
    lo_ = byc['pot=air.frm=pla.cool=still']['holding_torque_nm']
    check('potting + fins + fan beats bare: %.4f vs %.4f N*m' % (hi_, lo_), hi_ > lo_)
    us = variant_sweep(_mgr(), 'axf-srm-6s4r-lam05-mild', options={'potting': ['air'], 'former': ['pla'],
                                                                   'cooling': ['still'], 'steel': ['salvaged'],
                                                                   'sheet': ['0.5'], 'anneal': ['annealed']})
    check('salvaged laminations of unknown grade stay as an UNKNOWN row, not dropped: %s' % (
        us['variants'][0]['reason'][:60]), us['combinations'] == 1 and us['variants'][0]['status'] == 'unknown')

    # 2l. arc mfv (mfv-1/2): field results for the motor field views
    from motors.custom.axf_srm import srm_field_study
    from materialsScience import field_results as FRS
    import numpy as _np
    fs = srm_field_study(_mgr(), 'axf-srm-6s4r-lam05-mild', write=False)
    al = {x['position']: x for x in fs.get('results', [])}
    check('field study: aligned + unaligned sections solved with named regions', fs.get('ok') and set(al) == {
        'aligned', 'unaligned'})
    if fs.get('ok'):
        x = al['aligned']
        probs = FRS.validate_manifest(dict(x['manifest'], format=FRS.FORMAT)) + FRS.validate_mesh(
            x['manifest'], x['points'], x['cells_array'], x['arrays'])
        check('the field result validates (manifest + mesh): %s' % (probs[:2] or 'clean'), not probs)
        A = x['arrays']
        names = {int(k): v['name'] for k, v in x['manifest']['regions'].items()}
        steel = _np.array([names[int(i)].startswith(('stator', 'rotor')) for i in A['region_id']])
        coil = _np.array([names[int(i)] == 'phase-A-coil' for i in A['region_id']])
        check('J_z is nonzero only in the coil cells', _np.all(A['J_z_A_m2'][~coil] == 0) and _np.any(
            A['J_z_A_m2'][coil] != 0))
        check('H = B / (mu0 mu_r) in every cell (to 1e-9)', _np.allclose(
            A['H_mag_A_m'], A['B_mag_T'] / (4e-7 * math.pi * A['mu_r']), rtol=1e-9))
        check('mu_r is 1 outside the steel and > 1 inside it (min %.0f)' % A['mu_r'][steel].min(),
              _np.allclose(A['mu_r'][~steel], 1.0) and A['mu_r'][steel].min() > 1)
        check('the wrapped-ring label travels with the field: %s' % FRS.WRAP_LABEL[:40],
              FRS.WRAP_LABEL in x['manifest']['labels'] and x['manifest']['frame']['ring']['r_mean_m'] > 0)
        check('aligned peak |B| %.2f T > unaligned %.2f T' % (x['peak_b_t'], al['unaligned']['peak_b_t']),
              x['peak_b_t'] > al['unaligned']['peak_b_t'])

    # review 2026-12-15 item 3: same display name, different inputs -> separate results; the first stays intact
    import tempfile as _tf
    from motors.custom.axf_srm import srm_field_result_name
    try:
        import meshio  # noqa: F401  (the VTU writer's optional engine)
        _have_meshio = True
    except ImportError:
        _have_meshio = False
    if not _have_meshio:
        print('(meshio not installed here: the field-result identity checks are skipped, not failed)')
    else:
        with _tf.TemporaryDirectory() as _td:
            _mi = _mgr()
            fa = srm_field_study(_mi, 'axf-srm-6s4r-lam05-mild', out_dir=_td)
            a1 = next(x for x in fa['results'] if x['position'] == 'aligned')
            sha1, man1 = FRS._sha256(a1['vtu']), open(a1['manifest']).read()
            fb = srm_field_study(_mi, 'axf-srm-6s4r-lam05-mild', out_dir=_td,
                                 current_a=0.5 * fa['current_a'])
            a2 = next(x for x in fb['results'] if x['position'] == 'aligned')
            check('same display name, half the current: a second result with its own identity (%s vs %s)' % (
                a1['run_id'], a2['run_id']), fa['ok'] and fb['ok'] and a1['display_name'] == a2['display_name']
                  and a1['name'] != a2['name'] and a1['vtu'] != a2['vtu'])
            rd1 = FRS.read_field_result(a1['manifest'])
            check('the first VTU / JSON pair is still readable and unchanged after the second run',
                  rd1['ok'] and FRS._sha256(a1['vtu']) == sha1 and open(a1['manifest']).read() == man1)
            inp = rd1['manifest'].get('inputs') or {}
            check('the manifest records design revision, current, rotor angle, material dataset revision, solver, mesh',
                  all(k in inp for k in ('design_revision', 'current_a', 'rotor_angle_deg', 'materials', 'solver', 'mesh'))
                  and 'bh_dataset_revision' in inp['materials'] and inp['current_a'] == round(fa['current_a'], 9))
            rows = [r for r in _mi.objectTables['FieldResultSet'].values()]
            check('both runs are FieldResultSet rows sharing a display name (%d rows)' % len(rows),
                  len({_r['name'] for _r in rows}) == 4 and len({_r['display_name'] for _r in rows}) == 2)
            check('consumers resolve the default study by identity, not display name',
                  srm_field_result_name(_mi, 'axf-srm-6s4r-lam05-mild', 'aligned') == a1['name'])
            again = srm_field_study(_mi, 'axf-srm-6s4r-lam05-mild', out_dir=_td)
            check('re-running identical inputs reuses the same pair (no new files, no overwrite)',
                  again['ok'] and next(x for x in again['results'] if x['position'] == 'aligned')['vtu'] == a1['vtu']
                  and FRS._sha256(a1['vtu']) == sha1)


    # review 2026-12-15 item 4: properties keyed by grade + processing; missing stays missing; ranking honest
    from motors.custom import axf_thermal as THK
    k3, k3r = THK.steel_k({'steel_bh': 'frohlich-fesi-3', 'steel_stacking_factor': 0.9})
    km, kmr = THK.steel_k({'steel_bh': 'M400-50A', 'steel_stacking_factor': 0.9})
    check('3 %% Si steel takes the electrical-steel value %.1f W/m K (proxy), not the low-carbon 46.8 fallback' % k3,
          abs(k3 - 18.9) < 1e-9 and k3r['status'] == 'proxy' and abs(km - 18.9) < 1e-9)
    miss = []
    for g_ in ('frohlich-fesi-1', 'frohlich-fe-pure', 'frohlich-fesi-6.5'):
        try:
            THK.steel_k({'steel_bh': g_})
        except THK.Unknown:
            miss.append(g_)
    check('grades with no open conductivity are MISSING, not filled with another steel\'s: %s' % miss, len(miss) == 3)
    from materialsScience.engines.steel_losses import hysteresis_domain
    check('M400-50A hysteresis: in its fit domain at 100 Hz / 1 T, EXTRAPOLATED at 500 Hz or 1.6 T',
          hysteresis_domain('M400-50A', 100, 1.0) == 'in-fit-domain'
          and hysteresis_domain('M400-50A', 500, 1.0) == 'extrapolated'
          and hysteresis_domain('M400-50A', 100, 1.6) == 'extrapolated'
          and hysteresis_domain('frohlich-iron', 10, 0.5) == 'missing'
          and hysteresis_domain('frohlich-fesi-3', 10, 0.5) == 'domain-not-stated')
    rec_ = sr['checks']['steel']['record']
    check('the SRM card carries the steel record: grade, processing, each property with its status',
          rec_['grade'] == 'frohlich-iron' and rec_['processing']['form'] == 'solid'
          and rec_['properties']['hysteresis']['status'] == 'missing'
          and rec_['properties']['bh_curve']['status'] == 'model'
          and rec_['properties']['excess_loss']['status'] == 'missing')
    check('with hysteresis missing, every efficiency on the curve is labelled an UPPER bound',
          all(p_['efficiency_basis'].startswith('upper bound') for p_ in sr['curve']))
    from motors.custom.axf_variants import mark_non_dominated
    _base = dict(peak_power_w=1.0, availability='open-buy', mass_kg=1.0)
    _c = dict(_base, holding_torque_nm=0.020, loss_basis='complete')
    _b = dict(_base, holding_torque_nm=0.025, loss_basis='lower-bound (hysteresis missing)')
    mark_non_dominated([_c, _b])
    check('ranking: a lower-bound variant (missing loss) cannot dominate a complete one; both stay non-dominated',
          _c['non_dominated'] and _b['non_dominated'])
    _c2 = dict(_base, holding_torque_nm=0.030, loss_basis='complete')
    mark_non_dominated([_c2, _b])
    check('a complete variant that beats a lower-bound one on its UPPER bound still dominates it',
          _c2['non_dominated'] and not _b['non_dominated'])
    from motors.custom.axf_steel_compare import compare as _steel_cmp
    cmp_ = _steel_cmp(_mgr())
    check('first steel comparison: M400-50A vs mild steel at one matched current %.3f A and matched speeds' % (
        cmp_.get('matched', {}).get('current_a', 0)), cmp_.get('ok') and
          [p_['speed_rps'] for p_ in cmp_['commercial']['points']] == [p_['speed_rps'] for p_ in
                                                                     cmp_['local']['points']])
    check('mild steel losses are a LOWER bound (hysteresis missing); M400 is complete; sourcing kept apart (%s vs %s)'
          % (cmp_['commercial']['sourcing']['availability'], cmp_['local']['sourcing']['availability']),
          cmp_['local']['points'][-1]['loss_total_basis'].startswith('LOWER BOUND')
          and cmp_['commercial']['points'][-1]['loss_total_basis'].startswith('complete')
          and cmp_['commercial']['sourcing']['availability'] == 'commercial'
          and cmp_['local']['sourcing']['availability'] == 'open-buy')

    # 2m. arc mrg (mrg-3h / 3s): hysteresis per grade, silicon-steel grades, anneal; unknown terms make BOUNDS
    from materialsScience.engines.steel_losses import hysteresis_w, ANNEAL_FACTOR
    h1 = hysteresis_w('M400-50A', 100.0, [(1.0, 1e-5)])
    check('hysteresis M400-50A at 1 T, 100 Hz: %.3f W per 1e-5 m3 (k_h f B^a rho V)' % h1,
          abs(h1 - 2.01e-2 * 100 * 7650 * 1e-5) < 1e-9)
    check('as-rolled sheet doubles hysteresis (cited cold-work factor %g)' % ANNEAL_FACTOR,
          abs(hysteresis_w('M400-50A', 100.0, [(1.0, 1e-5)], annealed=False) / h1 - ANNEAL_FACTOR) < 1e-12)
    check('a grade with no open coefficients returns None, never zero', hysteresis_w('frohlich-iron', 100.0,
                                                                                      [(1.0, 1e-5)]) is None)
    gv = variant_sweep(_mgr(), 'axf-srm-6s4r-lam05-mild-aln', options={'steel': ['mild', 'fesi-3', 'grain-oriented'],
                                                                         'potting': ['aln-epoxy-52'],
                                                                         'former': ['aln'], 'cooling': ['fins-fan'],
                                                                         'sheet': ['0.5'], 'anneal': ['annealed']})
    st_ = {v['variant_code'].split('stl=')[1].split('.')[0]: v for v in gv['variants']}
    check('grades kept: mild = BOUND (hysteresis unknown), 3 %% Si = ok, grain-oriented = UNKNOWN: %s' % {
        k: v['status'] for k, v in st_.items()}, st_['mild']['status'] == 'bound' and st_['fesi-3']['status'] == 'ok'
          and st_['grain-oriented']['status'] == 'unknown')
    check('3 %% Si (rho 46 uOhm cm) runs faster than mild steel (12): curve ends %.0f vs %.0f rev/s' % (
        st_['fesi-3']['valid_speed_max_rps'], st_['mild']['valid_speed_max_rps']),
          st_['fesi-3']['valid_speed_max_rps'] > st_['mild']['valid_speed_max_rps'])

    # 2n. arc mfv (mfv-8): rendered field views via Blender, glb assets under the browser contract
    import shutil as _sh
    import struct as _st
    import subprocess as _sp
    import tempfile as _tf
    from resources.custom.tool_lookup import program_for
    hit = program_for('blender')
    ver = ''
    if hit:
        try:
            ver = _sp.run([hit['path'], '-b', '--factory-startup', '--version'], capture_output=True, text=True,
                          timeout=60).stdout
        except Exception:
            ver = ''
    vm = re.search(r'Blender (\d+)\.(\d+)', ver or '')
    if not vm or (int(vm.group(1)), int(vm.group(2))) < (3, 2):
        print('SKIP mfv-8 render: no Blender 3.2+ found (%s); set POLARI_BLENDER' % (
            (vm.group(0) if vm else 'none')))
    else:
        from motors.custom.axf_field_render import axf_field_render
        from motors.custom import axf_field_render as _FLR
        tmp = _tf.mkdtemp()
        old_dir = os.environ.get('POLARI_FIELD_RESULTS_DIR')
        os.environ['POLARI_FIELD_RESULTS_DIR'] = tmp
        try:
            mr = _mgr()
            rr = axf_field_render(mr, design='axf-srm-6s4r-lam05-mild', stills='no')
            check('field render: %s rows from Blender %s' % (len(rr.get('rows') or []), rr.get('blender')),
                  rr.get('ok') and len(rr['rows']) == len(_FLR.LAYERS) + 5)
            if rr.get('ok'):
                import io as _io
                from PIL import Image as _Im
                b = open(os.path.join(rr['asset_dir'], 'field_views.glb'), 'rb').read()
                n_ = _st.unpack('<I', b[12:16])[0]
                j = json.loads(b[20:20 + n_])
                bad = ['external uri'] if any('uri' in x for x in j['buffers'] + j.get('images', [])) else []
                fields = [nd for nd in j['nodes'] if nd['name'].startswith('field-')]
                for nd in fields:
                    p_ = j['meshes'][nd['mesh']]['primitives'][0]
                    mat = j['materials'][p_['material']]
                    tx = (mat.get('pbrMetallicRoughness') or {}).get('baseColorTexture')
                    if 'TEXCOORD_0' not in p_['attributes'] or tx is None:
                        bad.append(nd['name'] + ': no UV or no texture')
                        continue
                    im = j['images'][j['textures'][tx['index']]['source']]
                    bv = j['bufferViews'][im['bufferView']]
                    off = 20 + n_ + 8 + bv.get('byteOffset', 0)
                    w_, h_ = _Im.open(_io.BytesIO(b[off:off + bv['byteLength']])).size
                    ex = nd.get('extras') or {}
                    if [w_, h_] != list(ex.get('texture_px') or []) or 'wrap_label' not in ex or not isinstance(
                            ex.get('range'), list):
                        bad.append(nd['name'] + ': texture size / extras mismatch')
                check('ONE glb, textures embedded: %d field nodes each UV-mapped with a decodable texture of the '
                      'stated size, extras with range + wrap label: %s' % (len(fields), bad[:2] or 'clean'),
                      len(fields) == len(_FLR.LAYERS) and not bad)
                vv = rr.get('views') or {}
                check('every composed view (cutaway parts + one layer + flux lines or arrows) stays under 80k '
                      'triangles (max %d)' % max(x['triangles'] for x in vv.values()),
                      vv and all(x['triangles'] <= 80000 for x in vv.values()))
        finally:
            if old_dir is None:
                os.environ.pop('POLARI_FIELD_RESULTS_DIR', None)
            else:
                os.environ['POLARI_FIELD_RESULTS_DIR'] = old_dir
            _sh.rmtree(tmp, ignore_errors=True)

    # 2o. arc mfv (mfv-9): recorded videos as batched jobs - planning and viability need no Blender
    if not _have_meshio:
        print('(meshio not installed here: the mfv-9/10 field-video checks are skipped, not failed)')
    else:
        from motors.custom import axf_field_video as FVV
        tmp = _tf.mkdtemp()
        old_dir = os.environ.get('POLARI_FIELD_RESULTS_DIR')
        os.environ['POLARI_FIELD_RESULTS_DIR'] = tmp
        try:
            sp = FVV.spec_of('axf-srm-6s4r-lam05-mild', preset='preview', layers=['B_mag', 'arrows_B'],
                             seconds_per_layer=2.0, segment_frames=20)
            pl = FVV.plan_video(m, sp, os.path.join(tmp, 'store'))
            pl2 = FVV.plan_video(m, sp, os.path.join(tmp, 'store'))
            check('orbit plan: 2 layers x 48 frames in 3-frame-range jobs x 2 = 6 jobs, deterministic (%d)' % len(
                pl['jobs']), pl['output_frames'] == 96 and len(pl['jobs']) == 6 and pl['jobs'] == pl2['jobs'])
            g = FVV.plan_video(m, FVV.spec_of('axf-srm-6s4r-lam05-mild', preset='preview', layers=['B_mag'],
                                              mode='view-grid', az_step_deg=10, elevations_deg=(15, 45),
                                              segment_frames=12), os.path.join(tmp, 'store'))
            jg = [json.loads(open(os.path.join(tmp, 'store', 'jobs', h, 'job.json')).read()) for h in g['jobs']]
            check('view-grid plan: 2 rings x 36 views, short GOP (4), the cut turns with the camera (mode view-grid)',
                  g['output_frames'] == 72 and len(g['shots']) == 2 and all(j['encode']['gop'] == 4 and
                                                                            j['shot']['mode'] == 'view-grid'
                                                                            for j in jg))
            try:
                FVV.spec_of('x', mode='view-grid', az_step_deg=7)
                bad = False
            except ValueError:
                bad = True
            check('an azimuth step that does not divide 360 is refused', bad)
            bench = dict(name='b', frame_count=30, render_seconds_per_frame=2.0, peak_ram_mib=500.0, bytes_per_image=4e4,
                         encode_s_per_frame=0.05, job_overhead_s=2.0, threads=4,
                         capabilities=dict(cpus=4, free_mib=2400.0))
            a = FVV.assess_video(m, pl, bench)
            exp = (96 * 2.05 + 6 * 2.0) / 3600
            check('assessment: measured 30 frames, RAM for 3 workers -> feasible, serial estimate %.4f h' % exp,
                  a['status'] == 'feasible-on-measured-device' and a['workers'] == 3 and
                  abs(a['serial_hours'] - exp) < 1e-3)
            a = FVV.assess_video(m, pl, bench, max_hours=0.01)
            check('over the time allowance -> not-recommended (%s)' % a['reason'][:40], a['status'] == 'not-recommended')
            a = FVV.assess_video(m, pl, dict(bench, frame_count=10))
            check('a 10-frame benchmark is not evidence -> unassessed', a['status'] == 'unassessed')
            a = FVV.assess_video(m, pl, dict(bench, peak_ram_mib=5000.0))
            check('one job needs more RAM than is free -> not-recommended', a['status'] == 'not-recommended')
            try:
                FVV.render_video(m, pl, dict(status='unassessed'), os.path.join(tmp, 'x.mp4'))
                ref = False
            except ValueError:
                ref = True
            check('render refuses without a feasible assessment of this configuration', ref)
            # mfv-10: the machine, electric fields, the camera rig
            from motors.custom.axf_srm import srm_field_study
            st = srm_field_study(m, 'axf-srm-6s4r-lam05-mild', write=False)
            x_ = st['results'][0]
            mc, el, ar = x_['manifest']['machine'], x_['manifest']['electric'], x_['arrays']
            check('machine: 6 teeth per stator, phases A B C A B C with opposite polarity pairs, only A energised',
                  [t_['phase'] for t_ in mc['teeth']] == list('ABCABC') and
                  [t_['polarity'] for t_ in mc['teeth']] == [1, 1, 1, -1, -1, -1] and
                  [t_['energised'] for t_ in mc['teeth']] == [True, False, False, True, False, False])
            inw = ar['in_winding'] > 0
            check('electric: the winding cells are exactly the current-carrying cells (%d)' % inw.sum(),
                  (inw == (ar['J_z_A_m2'] != 0)).all())
            vw = ar['V_wind_V'][inw]
            check('winding potential spans the bus (%.2f .. %.2f V of %g V) at %.4f V per turn' % (
                vw.min(), vw.max(), el['bus_v'], el['volts_per_turn']),
                  0 < vw.min() < el['volts_per_turn'] and el['bus_v'] - el['volts_per_turn'] < vw.max() < el['bus_v'])
            import numpy as _np
            check('E along the wire = rho(T) I / A_wire, signed like J',
                  _np.allclose(_np.abs(ar['E_wire_z_V_m'][inw]), el['e_wire_v_m']) and
                  (_np.sign(ar['E_wire_z_V_m']) == _np.sign(ar['J_z_A_m2'])).all())
            pth = FVV.director_path([(0.0, -10.0, 20.0), (1.0, 10.0, 20.0)], 41)
            check('director path: eased, snapped to the rig, ends on the keys',
                  pth[0] == FVV.rig_node(-10, 20) and pth[-1] == FVV.rig_node(10, 20) and
                  all(b_[0] >= a_[0] for a_, b_ in zip(pth, pth[1:])))
            check('a view-grid camera is the same rig node as the orbit camera at that angle',
                  jg[0]['shot']['path'][1] == FVV.rig_node(10, 15))
            lp = FVV.plan_video(m, FVV.spec_of('axf-srm-6s4r-lam05-mild', preset='preview',
                                               layers=['materials', 'labelled', 'V_wind'], seconds_per_layer=0.5),
                                os.path.join(tmp, 'store'))
            jl = [json.loads(open(os.path.join(tmp, 'store', 'jobs', h, 'job.json')).read()) for h in lp['jobs']]
            check('materials / labelled / electric-on-coils shots plan (wire texture shipped, labelled exploded)',
                  'tex_wire.png' in jl[0]['assets'] and any(j['shot']['explode_m'] > 0 for j in jl
                                                             if j['shot']['layer'] == 'labelled') and
                  any(j['shot']['electric_3d'] for j in jl if j['shot']['layer'] == 'V_wind'))
        finally:
            if old_dir is None:
                os.environ.pop('POLARI_FIELD_RESULTS_DIR', None)
            else:
                os.environ['POLARI_FIELD_RESULTS_DIR'] = old_dir
            _sh.rmtree(tmp, ignore_errors=True)

    # 2p. arc mfv (mfv-12): SRM spin-up in time + the video schedule (synthetic linear-inductance card: no FEM)
    import math as _m
    import numpy as _np2
    from motors.custom import axf_srm_transient as TR
    from motors.custom import axf_spinup_video as SPV
    cur_ = [0.0, 0.5, 1.0, 1.5]
    card_ = dict(rotor_segments=4, stator_teeth=6, phases=3, phase_resistance_ohm_hot=2.0, bus_v=24.0,
                 rotor_inertia_g_cm2=500.0, valid_speed_max_rps=80.0, rated_current_a=1.5,
                 curve=[dict(speed_rps=0.0, eddy_loss_w_est=0.0, hysteresis_loss_w=0.0),
                        dict(speed_rps=80.0, eddy_loss_w_est=1.0, hysteresis_loss_w=0.5)],
                 checks=dict(currents_a=cur_, psi_aligned_wb=[0.015 * x for x in cur_],
                             psi_unaligned_wb=[0.003 * x for x in cur_],
                             waveform=dict(points=[dict(speed_rps=0.0, on_deg=-34.0, off_deg=-4.0, i_ref_a=1.5),
                                                   dict(speed_rps=70.0, on_deg=-34.0, off_deg=-10.0, i_ref_a=1.0)])))
    S_ = TR.setup(card_, _m.radians(32), _m.radians(36))
    sm_, ser_ = TR.run(S_, t_end_s=0.4, gear_ratio=4, gear_eff=0.9, load_torque_out_nm=0.01)
    check('spin-up: phases fire A, C, B (rotor against the 6/4 stator order): %s' % sm_['firing_order'],
          sm_['firing_order'][:6] in ('ACBACB', 'CBACBA', 'BACBAC'))
    check('spin-up conserves energy (balance %.5f) and accelerates (%.1f rev/s at %.2f s)' % (
        sm_['energy_balance'], sm_['final_speed_rps'], sm_['t_end_s']),
          abs(sm_['energy_balance']) < 2e-3 and sm_['final_speed_rps'] > 1.0)
    check('phase current never exceeds the continuous-safe cap (peak %.3f A)' % sm_['peak_current_a'],
          sm_['peak_current_a'] <= 1.5 + 1e-6)
    check('the gearbox load reaches the rotor reflected: %.5f N m = 0.01 / (4 x 0.9)' % ser_['torque_load_nm'][-1],
          abs(ser_['torque_load_nm'][-1] - 0.01 / 3.6) < 1e-9)
    try:
        TR.run(S_, speed_cmd_rps=95.0, t_end_s=0.01)
        bad_ = False
    except ValueError:
        bad_ = True
    check('a speed command past the card\'s valid edge is refused', bad_)
    fr_, shown_, nst_ = SPV.frame_schedule(ser_, 3, 4, frames_per_stroke=8, max_frames=160, full_start=6,
                                           full_end=3)
    check('video schedule: %d of %d strokes shown, 8 frames each, the start in full, skips marked' % (
        len(shown_), nst_), len(fr_) == 8 * len(shown_) <= 160 and shown_[:6] == list(range(6)) and
          (nst_ <= 20 or any(f['skipped'] > 0 for f in fr_)))
    # 3. refusals
    bad_m = _mgr([_variant('axf-v1909-n50-2ph', magnets_per_rotor=9)])
    check('odd magnet count refused', 'error' in AX.pm_card(bad_m, 'axf-test-variant'))
    bad_c = _mgr([_variant('axf-r4to3-n32-3ph', coils=10)])
    e = AX.pm_card(bad_c, 'axf-test-variant')
    check('10 coils on 12 magnets refused as unbalanced or mis-phased (%s)' % e.get('error', '')[:60], 'error' in e)
    over = _mgr([_variant('axf-v1909-n50-2ph', coil_turns=2000)])
    check('2000 turns in a 16.5 mm^2 window refused', 'error' in AX.pm_card(over, 'axf-test-variant'))

    # 4. the row and drive sizing
    name, act = AX.write_model_entry(m, v)
    row = next(r for r in m.objectTables['MotorModelEntry'].values() if r.name == name)
    check('MotorModelEntry %s %s with status model-not-measured' % (name, act), row.status == 'model-not-measured')
    check('the row carries the stepper-convention fields drive sizing needs',
          all(getattr(row, k_) > 0 for k_ in ('holding_torque_nm', 'rated_current_a', 'phase_resistance_ohm',
                                              'phase_inductance_mh', 'phases', 'step_angle_deg'))
          and len(json.loads(row.torque_speed_json)) >= 2)
    check('360 / (2 phases step) recovers 5 pole pairs', round(360 / (2 * row.phases * row.step_angle_deg)) == 5)
    # 5. the low-tech test plan and measured comparison
    from motors.custom import axf_tests as AT
    res = AT.axf_test_plan(m, design='axf-v1909-iron3-2ph')
    runs = {getattr(r, 'name'): r for r in m.objectTables['MotorVerificationRun'].values()}
    check('four planned tests written (%s)' % [n for n, _a in res['planned']],
          len(res['planned']) == 4 and all(runs[n].kind == 'planned' for n, _a in res['planned']))
    pred = json.loads(runs['axf-test-v1909-iron3-2ph-back-emf'].inputs_json)['predicted']
    check('the back-EMF test carries the card prediction k = %.4f' % pred, abs(pred - f['torque_constant_nm_a']) < 1e-4)
    from motors.objects.motor.MotorVerificationRun import MotorVerificationRun
    MotorVerificationRun(manager=m, name='axf-meas-1', design_ref='axf-v1909-iron3-2ph', kind='measured',
                         result_json=json.dumps({'torque_constant_nm_a': pred * 1.1}))
    st = AT.axf_test_plan(m, design='axf-v1909-iron3-2ph')['status']
    check('one measured quantity within 15 %% -> partly checked (%s)' % st, st == 'model-partly-checked')
    MotorVerificationRun(manager=m, name='axf-meas-2', design_ref='axf-v1909-iron3-2ph', kind='measured',
                         result_json=json.dumps({'phase_resistance_ohm': f['phase_resistance_ohm_20c'] * 1.4}))
    st = AT.axf_test_plan(m, design='axf-v1909-iron3-2ph')['status']
    check('a resistance 40 %% off -> contradicted by test (%s)' % st, st == 'model-contradicted-by-test')
    row = next(r for r in m.objectTables['MotorModelEntry'].values() if r.name == 'axf-model-v1909-iron3-2ph')
    check('the model row carries that status', row.status == 'model-contradicted-by-test')
    print('%d/%d checks passed' % (sum(R), len(R)))


if __name__ == '__main__':
    main()
