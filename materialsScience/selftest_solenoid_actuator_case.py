"""mpe-9 selftest: the actuator case chain (solenoid_actuator_case) — files, rows, refusals, the material swap.

  PYTHONPATH=.:modules python3 -m materialsScience.selftest_solenoid_actuator_case

Physics is tested in selftest_solenoid_actuator / selftest_lookup_tables / selftest_axisym_magnetostatic; this checks
the chain: every output exists, hashes match, each field manifest reads back through the viewer contract, rows are
added, missing data is refused rather than zeroed, and the core swap changes only the material binding.
"""
import copy
import json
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
    from materialsScience import field_results as fr
    from materialsScience import solenoid_actuator_case as case
    from materialsScience.selftest_field_results import _Mgr
    spec = copy.deepcopy(case.DEMO_SPEC)
    spec['t_end_s'] = 4.0                     # two drive periods (the settling estimate needs one)
    # a coarse eddy network (1 mm mesh, three positions, three frequencies) keeps the selftest short; the demo's
    # fine one is checked in the comparison run
    spec['eddy'] = {'frequencies_hz': [2.0, 10.0, 50.0], 'cell_m': 0.001, 'positions_m': [0.0, 0.02, 0.04]}
    tmp = tempfile.mkdtemp(prefix='actuator-case-')
    try:
        mgr = _Mgr({})
        out = case.run_case(spec, tmp, manager=mgr)
        check('demo case runs', out.get('ok'), out.get('error'))
        root = os.path.join(tmp, spec['name'])
        check('summary.json written and loadable', json.load(open(os.path.join(root, 'summary.json')))['ok'])
        cores = out['cores']
        check('both cores ran', set(cores) == {'electrical-steel', 'low-carbon-steel'})
        n_pos = len(spec['field_positions_m'])                  # fields are written at these; the table uses all
        frs = [f for c in cores.values() for f in c['fieldResults']]
        check('one field result per position per core (%d)' % (2 * n_pos), len(frs) == 2 * n_pos and
              all(f['ok'] for f in frs))
        check('every listed file hash matches the file', all(case._sha(f['path']) == f['sha256'] for f in out['files']))
        back = [fr.read_field_result(f['manifest']) for f in frs]
        check('every field manifest reads back through the contract', all(b.get('ok') for b in back),
              [b.get('error') for b in back if not b.get('ok')][:2])
        check('field labels keep the plunger offset, the core source and the revolved label',
              all(any('plunger offset' in lb for lb in b['manifest']['labels']) and
                  any('core ' in lb for lb in b['manifest']['labels']) and
                  fr.REVOLVED_LABEL in b['manifest']['render_labels'] for b in back))
        check('positions are a static sweep (sweep_ref + "independent static solves"), not a timeline',
              all(b['manifest']['sample']['kind'] == 'static-sweep' and b['manifest']['sample']['sweep_ref'] and
                  fr.SWEEP_LABEL in b['manifest']['labels'] for b in back))
        check('FieldResultSet rows added, one per field', len(mgr.objectTables.get('FieldResultSet', {})) == 2 * n_pos)
        ser = json.load(open(cores['electrical-steel']['series']))
        check('timeline file: units for every field, rows, honesty labels', set(ser['fields']) <= set(ser['units']) and
              len(ser['rows']) > 100 and 'linear magnetics (no saturation)' in ser['honesty_labels'])
        es, ms = cores['electrical-steel'], cores['low-carbon-steel']
        check('pull-in within the run for both cores', es['summary']['pullInTimeS'] and ms['summary']['pullInTimeS'])
        check('energy closes for both cores (rel < 1e-8)', es['summary']['balanceErrorRel'] < 1e-8 and
              ms['summary']['balanceErrorRel'] < 1e-8)
        check('higher mu_r core: L at full stroke at least as high (only the material changed)',
              es['table']['inductance_H'][-1] >= ms['table']['inductance_H'][-1])
        # the swap barely moves L (the air path dominates); pull-in moves more (~7 %) because the open core breaks
        # away with ~2 % force margin over the preload, so a small force change stretches the start (frame comparison)
        check('swap moves L by under 2 % at every position (air gap dominates the magnetic path)',
              all(abs(a - b) < 0.02 * a for a, b in zip(es['table']['inductance_H'], ms['table']['inductance_H'])),
              out['comparison'])
        check('eddy line refused (no lamination block / no cited resistivity), never zero',
              'refused' in es['eddyLoss'] and 'W_m3' not in es['eddyLoss'])
        tl = es['thermalSettling']
        check('thermal: two-node long run from the geometry (steady hot spot above the mean above ambient; time to '
              'within 1 K; power law checked by an isothermal period within 2 %)',
              tl['ok'] and tl['steady']['T_hot'] > tl['steady']['T_w'] > 293.15 and tl['within1K_s'] and
              tl['powerLawCheck']['rel'] < 0.02 and os.path.exists(tl['curve']), tl)
        check('timeline rows carry the hot spot (two-node), above the winding mean while heating',
              all(r['hot_spot_T_K'] is not None for r in ser['rows']) and
              max(r['hot_spot_T_K'] - r['coil_T_K'] for r in ser['rows']) > 0)
        check('corner band brackets the nominal pull-in', es['cornerBand']['pullInTimeS'][0] <=
              es['summary']['pullInTimeS'] <= es['cornerBand']['pullInTimeS'][1], es['cornerBand'])
        check('demo 10 % duty: steady hot spot within insulation class F (428 K)',
              es['thermalSettling']['withinInsulationLimit'] and not any('insulation' in w for w in es['warnings']),
              es['thermalSettling'])
        hot = dict(spec, drive=dict(spec['drive'], on_s=1.0, period_s=2.0), cores=spec['cores'][:1])
        hot_out = case.run_case(hot, os.path.join(tmp, 'hot'), write_fields=False, corners=False)
        hs = hot_out['cores']['electrical-steel']
        check('50 % duty: the steady hot spot passes class F and the case says the coil would fail',
              not hs['thermalSettling']['withinInsulationLimit'] and
              any('would fail' in w for w in hs['warnings']), hs['thermalSettling'])
        short = case._thermal_settling({'series': [{'t_s': 0.0, 'power_W': 1.0}, {'t_s': 1.0, 'power_W': 1.0}]},
                                       {'R_th_K_W': 1.0, 'C_th_J_K': 1.0, 'T_amb_K': 300.0}, {'period_s': 2.0})
        check('a run shorter than one period refuses the settling estimate', short['steadyMeanTempEstimateK'] is None
              and 'refused' in short)
        en = es['eddyNetwork']
        check('eddy network fitted for the core (passive: every g_k >= 0) with its resistivity source',
              en and all(g_ >= 0 for row in en['nominal']['network']['g_S'] for g_ in row) and en['resistivitySource'],
              en and en.get('resistivitySource'))
        check('eddy effect bracketed: runs without eddy, nominal, low mu_r all reported; eddy energy > 0 nominal',
              set(en['effect']) >= {'withoutEddy', 'nominal', 'lowMuEddy'} and en['effect']['nominal']['eddyLossJ'] > 0,
              en['effect'])
        check('eddy currents delay pull-in (nominal vs without)', en['effect']['nominal']['pullInTimeS'] >=
              en['effect']['withoutEddy']['pullInTimeS'], en['effect'])
        check('timeline rows carry magnetizing and eddy currents; coil current = their sum',
              all(abs(r_['current_A'] - r_['magnetizing_current_A'] - r_['eddy_current_A']) < 1e-9 for r_ in ser['rows']))
        hp = es['thermalSettling'].get('hotPullIn') or {}
        crit = hp.get('hottestPullingWindingK')
        check('hot pull-in: isothermal periods per temperature; at ambient it pulls in; the hottest pulling winding '
              'bisected to 1 K and every period hotter than it fails (monotone in R)',
              hp.get('pullInTimeS') and hp['pullInTimeS'][0] is not None and
              (crit is None or all((pt is None) == (tk > crit + 1e-9) for tk, pt in zip(hp['T_K'], hp['pullInTimeS']))),
              hp)
        check('a coil that fails to pull in at its steady temperature is warned (or it pulls in there)',
              hp.get('atSteadyPullInS') is not None or any('fails hot' in w for w in es['warnings']), hp)
        check('hand-offs W4 W5 W7 W9 listed', {h['id'] for h in out['handoffs']} >= {'W4', 'W5', 'W7', 'W9'})
        lam = dict(spec, cores=[dict(spec['cores'][0], resistivity_ohm_m=4.8e-7, source='test value')],
                   lamination={'thickness_m': 0.0005, 'b_peak_T': 1.5, 'frequency_hz': 50.0})
        line = case._eddy_line(lam['cores'][0], lam['lamination'])
        check('with a resistivity and lamination block the eddy line is computed (4819 W/m^3)',
              abs(line['W_m3'] - 4819) < 1)
        bad = case.run_case(dict(spec, cores=[{'name': 'x', 'mu_r': 100}]), tmp)
        check('a core without a source is refused', not bad['ok'] and 'source' in bad['error'], bad.get('error'))
        bad = case.run_case(dict(spec, geometry=dict(spec['geometry'], plunger=dict(
            spec['geometry']['plunger'], radius_m=0.015))), tmp)
        check('a plunger wider than the bore is refused', not bad['ok'], bad.get('error'))
        from materialsScience.physics_interface_seed import SEED_COVERAGE_ANALYSES
        row = next(a for a in SEED_COVERAGE_ANALYSES if a['name'] == 'msci-solenoid-actuator')
        mod, fn = row['callable_ref'].split(':')
        import importlib
        rep = getattr(importlib.import_module(mod), fn)(None, spec_json=json.dumps(spec),
                                                        out_dir=os.path.join(tmp, 'via-analysis'), write_fields='0')
        check('the AnalysisDefinition entry point runs the same chain', rep.get('ok') and
              abs(rep['cores']['electrical-steel']['summary']['pullInTimeS'] - es['summary']['pullInTimeS']) < 1e-9)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print('%d/%d checks passed' % (PASSED, PASSED + FAILED))
    return FAILED == 0


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
