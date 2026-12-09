"""mpe-9 frame comparison selftest: geometry checker, graded mesh, region tags, saturation check, corner band, and a
reduced open-vs-framed run.

  PYTHONPATH=.:modules python3 -m materialsScience.selftest_solenoid_frame_compare

Hand references:
  - rectangle clearances (Codex's fixture): washer 0.5 mm at rest, pole 0.5 mm at full stroke, washer at x = 20 mm
    sqrt(0.5^2 + 10^2) mm = 10.0125 mm.
  - thick finite solenoid, field at its centre (air): B0 = mu0 N I / (2 (r2 - r1)) ln[(r2 + sqrt(r2^2 + h^2)) /
    (r1 + sqrt(r1^2 + h^2))], h = half length. Coil r 12-20 mm, 60 mm long, 800 turns, 1 A: 14.773 mT.
  - adding permeable material never lowers L at a fixed current (linear magnetostatics, energy principle), so the
    framed L is above the open L at every position.
  - saturation_check: table region means at 1 A [[0.1, 0.2], [0.3, 0.4]] T over x = [0, 1] m, one row at x = 0.5 m and
    2 A -> [0.4, 0.6] T, worst 0.6 T in the second region; knee currents 1.2/0.2 = 6 A and 1.2/0.4 = 3 A.
  - corner band: L = 1 mH + 0.1 H/m x gives F = 0.05 I^2 N; 1 V across 1 / 1.2 / 0.8 ohm gives 0.05 / 0.0347 /
    0.078 N against a 0.04 N preload, so only the 1.2 ohm corner stays put.
"""
import copy
import math
import os
import shutil
import tempfile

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
    import numpy as np
    from materialsScience import field_results as fr
    from materialsScience import solenoid_actuator_case as case
    from materialsScience import solenoid_frame_compare as cmp
    from materialsScience.engines import fem_engine
    from materialsScience.engines.fem_axisym_magnetostatic import MU0, solve_axisym_magnetostatic
    from materialsScience.engines.solenoid_actuator import corner_sweep

    # --- clearances and the geometry checker -------------------------------------------------------------------
    r = lambda r0, z0, r1, z1: {'r0': r0, 'z0': z0, 'r1': r1, 'z1': z1}
    check('_gap: apart radially 0.5 mm', abs(case._gap(r(0, 0, 1, 1), r(1.5, 0, 2, 1)) - 0.5) < 1e-12)
    check('_gap: touching is 0, overlap is negative',
          case._gap(r(0, 0, 1, 1), r(1, 0, 2, 1)) == 0 and case._gap(r(0, 0, 1, 1), r(0.75, 0, 2, 1)) < 0)
    check('_gap: diagonal is Euclidean (3-4-5)', abs(case._gap(r(0, 0, 1, 1), r(4, 5, 5, 6)) - 5.0) < 1e-12)
    open_, framed = cmp.variant_specs()
    geo = case.geometry_report(framed)
    check("Codex's fixture passes the checker", geo['problems'] == [], geo['problems'])
    xs = framed['positions_m']
    gw, gp = geo['gaps']['lower-return-washer'], geo['gaps']['pole']
    check('washer gap at rest 0.5 mm, pole gap at full stroke 0.5 mm',
          abs(gw[xs.index(0.0)] - 5e-4) < 1e-12 and abs(gp[xs.index(0.04)] - 5e-4) < 1e-12)
    check('washer gap at x = 20 mm is 10.0125 mm (the plunger has left the washer)',
          abs(gw[xs.index(0.02)] - math.hypot(5e-4, 0.01)) < 1e-12, gw)
    check('region map: 0 air, 1 coil, 2 plunger, 3..6 frame parts with part refs',
          [geo['regions'][str(i)]['name'] for i in range(3)] == ['air (background)', 'coil winding', 'plunger'] and
          all(geo['regions'][str(3 + i)]['part_ref'].endswith(p['id']) for i, p in enumerate(cmp.FRAME_FIXTURE['parts'])))

    def refused(mutate, needle):
        sp = copy.deepcopy(framed)
        mutate(sp)
        probs = case.spec_problems(sp)
        return any(needle in p for p in probs), probs
    ok, pr = refused(lambda sp: sp['geometry']['frame'][2].update(z0=0.44), 'touches')
    check('a pole that the plunger reaches at full stroke is refused (zero gap is singular)', ok, pr)
    ok, pr = refused(lambda sp: sp['geometry']['frame'][2].update(z0=0.439), 'overlaps pole')
    check('a pole the plunger would enter is refused', ok, pr)
    ok, pr = refused(lambda sp: sp['geometry']['frame'][0].update(r0=0.019), 'overlap')
    check('a sleeve overlapping the coil is refused', ok, pr)
    ok, pr = refused(lambda sp: sp['geometry']['frame'][1].pop('part_ref'), 'part_ref')
    check('a frame part without a part_ref is refused', ok, pr)
    ok, pr = refused(lambda sp: sp['geometry']['frame'][1].update(material={'mu_r': 100}), 'material')
    check('a pinned frame material without a source is refused', ok, pr)
    bad = case.run_case(dict(copy.deepcopy(framed), stroke_m=[0.0, 0.05]), tempfile.gettempdir(), write_fields=False,
                        corners=False)
    check('a stroke past the sampled positions is refused (no extrapolated field)', not bad['ok'] and
          'stroke_m' in bad['error'], bad.get('error'))

    # --- graded mesh ------------------------------------------------------------------------------------------------
    rects = [dict(x0=0.012, y0=0.40, x1=0.020, y1=0.46), dict(x0=0.0, y0=0.4405, x1=0.010, y1=0.46)]
    m0 = fem_engine._mesh_aligned_to_features(0.4, 1.0, rects, 12)
    m1 = fem_engine._mesh_aligned_to_features_uniform(0.4, 1.0, rects, 12)
    check('no focus: the mesh is the original uniform mesh', np.array_equal(m0.p, m1.p) and np.array_equal(m0.t, m1.t))
    mg = fem_engine._mesh_aligned_to_features(0.4, 1.0, rects, 12,
                                              focus={'x0': 0.0, 'y0': 0.40, 'x1': 0.020, 'y1': 0.46, 'cell': 5e-4})
    ux, uy = np.unique(np.round(mg.p[0], 12)), np.unique(np.round(mg.p[1], 12))
    cuts_x, cuts_y = {0.012, 0.020, 0.010}, {0.40, 0.46, 0.4405}
    check('graded: every rectangle edge is a mesh line', all(np.any(np.abs(ux - c) < 1e-12) for c in cuts_x) and
          all(np.any(np.abs(uy - c) < 1e-12) for c in cuts_y))
    inside = uy[(uy >= 0.40 - 1e-12) & (uy <= 0.46 + 1e-12)]
    check('graded: cells inside the window are <= cell_m', np.diff(inside).max() <= 5e-4 + 1e-12)
    check('graded: the box edges are kept and the far cells grow (fewer lines than a uniform 0.5 mm grid)',
          abs(ux[-1] - 0.4) < 1e-12 and abs(uy[-1] - 1.0) < 1e-12 and len(uy) < 1.0 / 5e-4 / 4)
    coil = [{'r0': 0.012, 'z0': 0.40, 'r1': 0.020, 'z1': 0.46}]
    probe = [{'r0': 0.0, 'z0': 0.428, 'r1': 0.002, 'z1': 0.432, 'mu_r': 1.0}]
    res = solve_axisym_magnetostatic(0.4, 1.0, coil, probe, turns=800, current=1.0, refine=12,
                                     mesh_focus={'cell_m': 2.5e-4})
    r1, r2, h = 0.012, 0.020, 0.03
    b0 = MU0 * 800 / (2 * (r2 - r1)) * math.log((r2 + math.hypot(r2, h)) / (r1 + math.hypot(r1, h)))
    check('graded mesh: region-mean |B| at the coil centre = thick-solenoid formula %.4f mT (1 %%)' % (b0 * 1e3),
          abs(res['regionMeanBT'][0] - b0) < 0.01 * b0, res.get('regionMeanBT'))
    bad = solve_axisym_magnetostatic(0.4, 1.0, coil, probe, turns=800, mesh_focus={'r0': 0.0})
    check('mesh_focus without cell_m is refused (not defaulted)', not bad['ok'] and 'cell_m' in bad['error'])

    # --- saturation check (hand table) ----------------------------------------------------------------------------
    tab = {'positions_m': [0.0, 1.0], 'regionMeanB_T': [[0.1, 0.2], [0.3, 0.4]], 'current_A': 1.0}
    run = {'series': [{'q': 500.0, 'current_A': 2.0, 't_s': 0.1}]}
    regions = {'2': {'name': 'plunger'}, '3': {'name': 'frame: x'}}
    sat = case.saturation_check(tab, run, regions)
    check('saturation: worst 0.6 T in the second region at x = 0.5 m', abs(sat['maxRegionMeanBT']['B_T'] - 0.6) < 1e-12
          and sat['maxRegionMeanBT']['region'] == 'frame: x' and not sat['provisional'], sat)
    check('saturation: knee currents 6 A and 3 A', abs(sat['kneeCurrentA_perPosition'][0.0] - 6.0) < 1e-12 and
          abs(sat['kneeCurrentA_perPosition'][1.0] - 3.0) < 1e-12)
    sat2 = case.saturation_check(tab, {'series': [{'q': 500.0, 'current_A': 4.0, 't_s': 0.1}]}, regions)
    check('saturation: past the knee the run is PROVISIONAL', sat2['provisional'] and 'PROVISIONAL' in sat2['verdict'])

    # --- corner band leaves no corner out silently ------------------------------------------------------------------
    lin = {'positions_m': [0.0, 0.01, 0.02], 'inductance_H': [1e-3, 2e-3, 3e-3]}
    cs = corner_sweep(lin, {'nominal': 1.0, 'thin': 1.2, 'thick': 0.8},
                      {'mass_kg': 0.01, 'x0_m': 0.0, 'x_min_m': 0.0, 'x_max_m': 0.02, 'preload_N': 0.04},
                      {'kind': 'voltage', 'value': 1.0}, 1.0)
    check('corner band: the corner that never moves is listed, not dropped',
          cs['ok'] and cs['band']['missing'] == {'pullInTimeS': ['thin']} and cs['band']['pullInTimeS'] is not None,
          cs.get('band'))

    # --- reduced open-vs-framed run ----------------------------------------------------------------------------------
    tmp = tempfile.mkdtemp(prefix='frame-compare-')
    try:
        out = cmp.run_frame_comparison(tmp, positions=[-0.0025, 0.0, 0.02, 0.039, 0.04], field_positions=[0.04],
                                       cell_m=1e-3, check_cell_m=5e-4, corners=False)
        check('reduced comparison runs and writes frame-comparison.json', out.get('ok') and os.path.exists(out['path']),
              out.get('error'))
        cmpt = out['comparison']
        lo = [cmpt['open'][c]['L_mH'] for c in cmpt['open']]
        lf = [cmpt['framed'][c]['L_mH'] for c in cmpt['framed']]
        check('framed L above open L at rest and full stroke, both cores (adding iron never lowers L)',
              all(f[k] > o_[k] for o_, f in zip(lo, lf) for k in o_), (lo, lf))
        check('framed runs are PROVISIONAL (pole past the knee), open runs are not',
              all(v['provisional'] for v in cmpt['framed'].values()) and
              not any(v['provisional'] for v in cmpt['open'].values()))
        check('convergence and domain checks reported for both geometries',
              set(out['convergence']) == {'open', 'framed'} and
              all('max' in c['mesh'] and 'max' in c['domain'] for c in out['convergence'].values()))
        fx = [f for f in out['files'] if f['path'].endswith('.vtu') and 'framed' in f['path']]
        man = fx[0]['path'][:-4] + '.json'
        back = fr.read_field_result(man)
        check('framed field file reads back with region_id and the region map (part refs)', back.get('ok') and
              set(back['manifest']['regions']) == {str(i) for i in range(7)} and
              back['manifest']['regions']['5']['part_ref'].endswith('pole'), back.get('error'))
        ids = set(int(i) for i in back['arrays']['region_id'])
        check('region_id covers air, coil, plunger and all four frame parts', ids == set(range(7)), ids)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print('%d/%d checks passed' % (PASSED, PASSED + FAILED))
    return FAILED == 0


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
