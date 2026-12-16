"""
@module plant_composites.plant_composites_selftest

Selftest of the plant_composites module (arc bpc, bpc-1): seed rows well formed and sourced, rice excluded with its
reason, the process limits as ruled, the press-run check qualifies only a clean run, the layup check flags each rule,
press force matches the plan's table, the coupon plan matches the research arithmetic, the factorial is a 2^3 in
standard order, and a solution runs through the graph with blank inputs.
Run: PYTHONPATH=.:modules python3 -m plant_composites.plant_composites_selftest
"""
import math
import json
import sys
from types import SimpleNamespace

from plant_composites.custom.composite_checks import (benchmark_limits, coupon_plan, factorial, feedstock_rank,
                                                      layup_check, press_force, press_run_check)
from plant_composites.objects.composite._shared import (ARCHITECTURES, BYPRODUCT_VERDICTS, EVIDENCE,
                                                        FEEDSTOCK_ROLES, FEEDSTOCK_STATUSES, LIMIT_STATUSES,
                                                        SETPOINT_FAMILIES)
from plant_composites.plant_composites_seed import (PLANT_COMPOSITES_SEED_PAIRS, SEED_BPC_ANALYSES,
                                                    SEED_BPC_SOLUTIONS, SEED_TEST_EDITIONS, SEED_TEST_STANDARDS,
                                                    tables)

_results = []


def check(label, cond, detail=''):
    _results.append(bool(cond))
    print(('\033[92mPASS\033[0m' if cond else '\033[91mFAIL\033[0m') + ': ' + label
          + (('  [%s]' % (detail,)) if not cond else ''))


T = tables()
print('== seed rows ==')
check('names unique per class', all(len(r) == len({x['name'] for x in r}) for _, _, r in PLANT_COMPOSITES_SEED_PAIRS))
import inspect  # noqa: E402
check('every row constructs (class fields match)', all(
    {k for k in r if k != '_converge'} <= set(inspect.signature(c.__init__).parameters)   # _converge: the seeder's marker
    for _, c, rows in PLANT_COMPOSITES_SEED_PAIRS
    for r in rows))
fs = {r['name']: r for r in T['PlantCompositeFeedstock']}
check('feedstock vocab', all(r['status'] in FEEDSTOCK_STATUSES and r['evidence'] in EVIDENCE
                             and r['setpoint_family'] in SETPOINT_FAMILIES
                             and set(json.loads(r['roles_json'])) <= set(FEEDSTOCK_ROLES) for r in fs.values()))
check('rice straw + husk excluded with the stated reason (D-bpc-7)',
      all(fs[k]['status'] == 'excluded' and 'arsenic' in fs[k]['exclusion_reason'] and fs[k]['ruling'] == 'D-bpc-7'
          for k in ('feedstock:rice-straw', 'feedstock:rice-husk')))
check('switchgrass and bast fibres are named gaps', all(fs[k]['evidence'] == 'gap' for k in (
    'feedstock:switchgrass', 'feedstock:hemp-bast', 'feedstock:flax-bast', 'feedstock:kenaf-bast')))
bm = T['PlantCompositeBenchmark']
check('every benchmark names a seeded feedstock, a source and an evidence label',
      all(b['feedstock_ref'] in fs and b['source'] and b['evidence'] in EVIDENCE for b in bm))
check('benchmark years are the primary source year or 0 (never the review year)',
      all(b['year'] == 0 or str(b['year']) in b['source'] for b in bm))
check('via-review rows name the review', all(b['via'] for b in bm if b['evidence'] == 'via-review'))
lim = {r['name']: r for r in T['PlantCompositeProcessLimit']}
check('limits as ruled: 220 setpoint, 235 abort, 250 exception, straw 200-210',
      lim['limit:platen_setpoint_max_C']['value'] == 220 and lim['limit:hard_abort_C']['value'] == 235
      and lim['limit:hard_abort_C']['hard'] and lim['limit:review_exception_C']['value'] == 250
      and (lim['limit:platen_setpoint_max_C:straw-grass']['value'],
           lim['limit:platen_setpoint_max_C:straw-grass']['high']) == (200, 210))
check('time-at-temperature cap is open (no recipe qualified), not invented',
      lim['limit:time_above_210C_max_min']['status'] == 'open' and lim['limit:time_above_210C_max_min']['value'] == 0)
check('limit vocab', all(r['status'] in LIMIT_STATUSES and r['ruling'] for r in lim.values()))
bp = T['PlantCompositeByproduct']
check('byproduct verdicts, and each prevention names a real limit', all(
    b['verdict'] in BYPRODUCT_VERDICTS and all(p in lim for p in json.loads(b['prevented_by_json'])) for b in bp))
check('PAH / tar / dioxin / arsenic must not be produced', any(
    b['verdict'] == 'must-not-produce' and 'PAH' in b['compounds'] for b in bp))
lv = T['PlantCompositeLevel']
check('levels L0..L6, only L0 validated', [r['level'] for r in lv] == list(range(7))
      and [r['validated'] for r in lv] == [True] + [False] * 6)
check('test standards: an edition for each, every edition sourced and not claimed read in full',
      {e['standard_ref'] for e in SEED_TEST_EDITIONS} == {s['name'] for s in SEED_TEST_STANDARDS}
      and all(e['source_url'] and e['read_status'] != 'full-text' for e in SEED_TEST_EDITIONS))
from material_standards.objects.standard._shared import EDITION_STATUSES, STANDARD_KINDS  # noqa: E402
check('test standards fit the material_standards vocab', all(s['kind'] in STANDARD_KINDS for s in SEED_TEST_STANDARDS)
      and all(e['status'] in EDITION_STATUSES for e in SEED_TEST_EDITIONS))

print('== press force (plan §6.4 table) ==')
for side, tf in ((100, 5.1), (200, 20.4), (300, 45.9), (500, 127.5), (1000, 509.9)):
    got = press_force(None, side, side, 5)['panel']['force_tf']
    check('%d x %d mm at 5 MPa = %.1f tf' % (side, side, tf), got == tf, got)
plw = {s['sheet']: s['force_tf'] for s in press_force(None, '', '', '')['plw_sheets']}
check('plw sheets at 5 MPa: 73.6 / 112.4 / 305.9 tf', plw == {'PLY-S': 73.6, 'PLY-M': 112.4, 'PLY-L': 305.9}, plw)

print('== feedstock rank / benchmarks ==')
fr = feedstock_rank(None)
check('excluded listed apart with reasons', {e['feedstock'] for e in fr['excluded']} == {
    'feedstock:rice-straw', 'feedstock:rice-husk'} and all(e['reason'] for e in fr['excluded']))
check('ranked best-evidence first', fr['ranked'][0]['evidence'] == 'demonstrated'
      and fr['ranked'][-1]['evidence'] == 'gap', [r['evidence'] for r in fr['ranked']])
bl = {b['bench']: b for b in benchmark_limits(None)['benchmarks']}
check('bagasse at 260 C is reference only (above the limits)', bl['bench:bagasse-260C-800']['use'] == 'reference-only')
check('rice results are reference only (excluded feedstock)', bl['bench:rice-straw-110C-1101']['use'] == 'reference-only')
check('SE hemp at 220 C is outside the straw / grass setpoint, so check-conditions, not a clean control',
      bl['bench:se-hemp-shiv-1000']['use'] == 'check-conditions', bl['bench:se-hemp-shiv-1000'])
check('coconut husk at 180 C is a usable positive control', bl['bench:coconut-husk-1300']['use'] == 'positive-control')
check('unknown press temperature is check-conditions, never a control',
      bl['bench:bagasse-depithed-1350']['use'] == 'check-conditions')

print('== layup + press run ==')


def mgr_with(layups=(), plies=(), runs=()):
    tabs = {c: {r['name']: SimpleNamespace(**r) for r in rows} for c, rows in T.items()}
    tabs['PlantCompositeLayup'] = {r['name']: SimpleNamespace(**r) for r in layups}
    tabs['PlantCompositePly'] = {r['name']: SimpleNamespace(**r) for r in plies}
    tabs['PlantCompositePressRun'] = {r['name']: SimpleNamespace(**r) for r in runs}
    return SimpleNamespace(idList=[], objectTables=tabs)


def layup(name, **kw):
    d = dict(name=name, architecture='random-fibre', target_density_kg_m3=1000.0, thickness_mm=6.0, panel_x_mm=200.0,
             panel_y_mm=200.0, press_temp_C=180.0, pressure_MPa=5.0, press_time_min=12.0, degas_steps=2,
             cool_before_release=False, pretreatment='steam-explosion', pretreatment_json='{}', coating='',
             bond_route='binderless', time_above_210C_min=0.0, notes='')
    d.update(kw)
    return d


def ply(lay, n, fs_, th, **kw):
    d = dict(name='%s/ply-%d' % (lay, n), layup_ref=lay, order=n, feedstock_ref='feedstock:' + fs_, thickness_mm=th,
             orientation_deg=0.0, oriented=False, additive='')
    d.update(kw)
    return d


good = layup('layup:coir-6')
gp = [ply('layup:coir-6', 0, 'coconut-husk', 6.0)]
run_ok = dict(name='run:t:1', layup_ref='layup:coir-6', platen_max_C=182.0, mat_surface_max_C=180.0, mat_core_max_C=130.0,
              time_above_210C_min=0.0, press_time_min=12.0, unload_core_C=60.0, hot_stacked=False, fume_chain_on=True,
              fume_chain_qualified=True, smoke_alarm=False)
M = mgr_with([good], gp, [run_ok, dict(run_ok, name='run:t:2', platen_max_C=238.0),
                          dict(run_ok, name='run:t:3', hot_stacked=True), dict(run_ok, name='run:t:4',
                                                                               fume_chain_qualified=False)])
lc = layup_check(M, 'layup:coir-6')
chk = {c['check']: c['verdict'] for c in lc['checks']}
check('clean coir layup: only the open time cap keeps it from passing',
      lc['verdict'] == 'unknown' and [c for c in lc['checks'] if c['verdict'] not in ('passes',)] == [
          c for c in lc['checks'] if c['check'] == 'time_above_210C_max_min'], lc)
check('areal mass 1000 kg/m3 x 6 mm = 6 kg/m2; press force 20.4 tf',
      lc['areal_mass_kg_m2'] == 6.0 and lc['press']['force_tf'] == 20.4, lc)
r1 = press_run_check(M, 'run:t:1')
check('clean run: not qualified while the time cap is open (unknown, never passes)',
      r1['verdict'] == 'unknown' and not r1['qualified'], r1)
check('run at 238 C fails the 235 C abort', press_run_check(M, 'run:t:2')['verdict'] == 'fails')
check('hot-stacked run fails', any(c['check'] == 'no_hot_stacking' and c['verdict'] == 'fails'
                                   for c in press_run_check(M, 'run:t:3')['checks']))
check('unqualified fume chain fails (D-bpc-5)', any(c['check'] == 'fume_chain_required' and c['verdict'] == 'fails'
                                                    for c in press_run_check(M, 'run:t:4')['checks']))
LIM_SET = [dict(r, value=20.0, status='ruled') if r['key'] == 'time_above_210C_max_min' else r
           for r in T['PlantCompositeProcessLimit']]
M2 = mgr_with([good], gp, [run_ok])
M2.objectTables['PlantCompositeProcessLimit'] = {r['name']: SimpleNamespace(**r) for r in LIM_SET}
r1b = press_run_check(M2, 'run:t:1')
check('with a cap set, the clean run is qualified', r1b['verdict'] == 'passes' and r1b['qualified'], r1b)

straw = layup('layup:straw', press_temp_C=215.0, target_density_kg_m3=750.0, pretreatment='none', degas_steps=0)
sp = [ply('layup:straw', 0, 'wheat-straw', 2.0), ply('layup:straw', 1, 'hemp-shiv', 4.0)]
lc2 = layup_check(mgr_with([straw], sp), 'layup:straw')
c2 = {c['check']: c for c in lc2['checks']}
check('straw recipe at 215 C: above the 210 C straw setpoint (needs-check)',
      lc2['family'] == 'straw-grass' and c2['platen_setpoint_max_C']['verdict'] == 'needs-check')
check('750 kg/m3 untreated: density-vs-steam flagged', c2['density-vs-steam']['verdict'] == 'needs-check')
check('unsymmetric plies flagged', c2['mid-plane-symmetry']['verdict'] == 'needs-check')
rice = layup('layup:rice')
lc3 = layup_check(mgr_with([rice], [ply('layup:rice', 0, 'rice-straw', 6.0)]), 'layup:rice')
check('a rice layup is refused with the D-bpc-7 reason', lc3['verdict'] == 'refused' and any(
    'arsenic' in c['why'] for c in lc3['checks']))
dense = layup('layup:dense', target_density_kg_m3=1200.0, degas_steps=0)
lc4 = layup_check(mgr_with([dense], [ply('layup:dense', 0, 'coconut-husk', 6.0)]), 'layup:dense')
check('1200 kg/m3 with no degas step: blistering flagged', any(c['check'] == 'degassing' for c in lc4['checks']))
ca = layup('layup:ca', bond_route='bio-adhesive', press_temp_C=205.0, press_time_min=10.0, notes='citric acid : sucrose')
lc5 = layup_check(mgr_with([ca], [ply('layup:ca', 0, 'wood-powder', 6.0)]), 'layup:ca')
check('citric-acid glue at 205 C fails its 200 C limit', any(
    c['check'] == 'bioglue_ca_temp_max_C' and c['verdict'] == 'fails' for c in lc5['checks']), lc5)
ctd = layup('layup:coated', coating='sol-gel-teos')
lc6 = layup_check(mgr_with([ctd], [ply('layup:coated', 0, 'coconut-husk', 6.0)]), 'layup:coated')
check('coated layup flagged as a separately qualified system (D-bpc-2)', any(c['check'] == 'coating'
                                                                             for c in lc6['checks']))
check('architecture vocab covers the plan', set(ARCHITECTURES) >= {'random-fibre', 'oriented-fibre', 'cross-laminated'})

print('== coupon plan / factorial ==')
cp3, cp6 = coupon_plan(None, 200, 200, 3), coupon_plan(None, '', '', '')
check('EN 310 strip 110 mm at 3 mm, 170 mm at 6 mm (research arithmetic)',
      cp3['en310']['strip_length_mm'] == 110 and cp6['en310']['strip_length_mm'] == 170)
check('200 x 200 board at 6 mm: 1 strip per row, 12 squares (3 rows of 4) in the rest', cp6['en310']['fit_along_x_per_row'] == 1
      and cp6['squares_50mm']['fit_after_one_strip_row'] == 12, cp6)
check('a blank board is the assumed 200 x 200 x 6 example: named, and the fit is unknown, never a pass',
      cp6['en310']['verdict'] == 'unknown' and cp6['assumed_defaults'] == ['board_x_mm', 'board_y_mm', 'thickness_mm']
      and cp3['en310']['verdict'] == 'passes' and cp3['assumed_defaults'] == [], (cp6['en310'], cp3['en310']))
check('a 12 mm board (290 mm strip) does not fit 200 x 200', coupon_plan(None, 200, 200, 12)['en310']['verdict']
      == 'fails')
fa = factorial(None, '')
check('default factorial: 2^3 = 8 runs, first factor alternates fastest', fa['n_runs'] == 8
      and [r['coded']['density_kg_m3'] for r in fa['runs'][:4]] == [-1, 1, -1, 1]
      and [r['coded']['press_temp_C'] for r in fa['runs']] == [-1] * 4 + [1] * 4, fa['runs'][:4])
check('bad factors refused', factorial(None, '{"a": [1]}')['verdict'] == 'unknown')

print('== bpc-2: test results feed back to the formulation ==')
from plant_composites.custom.composite_checks import L1_TEST_SET, layup_results  # noqa: E402
from plant_composites.plant_composites_seed import SEED_TEST_EDITIONS  # noqa: E402


def res(name, run, prop, value, unit, method, n=5, **kw):
    d = dict(name=name, press_run_ref=run, layup_ref='', method_ref=method, prop=prop, value=value, unit=unit,
             specimens=n, std_dev=0.0, conditioning='', tested_on='', tested_by='', raw_json='{}')
    d.update(kw)
    return d


RM = mgr_with([good], gp, [run_ok, dict(run_ok, name='run:t:2', platen_max_C=238.0)])
RM.objectTables['PlantCompositeProcessLimit'] = {r['name']: SimpleNamespace(**r) for r in LIM_SET}   # cap set: run 1 qualifies
RM.objectTables['MaterialUseStandardEdition'] = {r['name']: SimpleNamespace(**r) for r in SEED_TEST_EDITIONS}
RM.objectTables['PlantCompositeTestResult'] = {r['name']: SimpleNamespace(**r) for r in [
    res('result:t1:mor:a', 'run:t:1', 'mor', 40.0, 'MPa', 'en-310@1993', n=6),
    res('result:t1:mor:b', 'run:t:1', 'mor', 46.0, 'N/mm2', 'en-310@1993', n=4),
    res('result:t1:moe', 'run:t:1', 'moe', 4.5, 'GPa', 'en-310@1993'),
    res('result:t1:ib', 'run:t:1', 'ib', 0.9, 'MPa', 'en-310@1993'),            # wrong method for IB
    res('result:t1:ts', 'run:t:1', 'ts-24h', 12.0, '%', 'en-317@1993', n=0),    # specimens not stated
    res('result:t2:density', 'run:t:2', 'density', 1250.0, 'kg/m3', 'astm-d1037@12-2020'),
]}
lr = layup_results(RM, 'layup:coir-6')
check('results found through the press run (layup_ref blank)', len(lr['results']) == 6, lr['results'])
check('MOR pooled by specimens across units: (40 x 6 + 46 x 4) / 10 = 42.4 MPa',
      lr['properties']['mor']['mean'] == 42.4 and lr['properties']['mor']['specimens'] == 10, lr['properties'])
check('MOE in GPa converts to MPa (4500)', lr['properties']['moe']['mean'] == 4500.0)
rb = {r['result']: r for r in lr['results']}
check('IB by EN 310 does not count (EN 310 does not measure IB)', not rb['result:t1:ib']['counts']
      and 'does not measure' in rb['result:t1:ib']['issues'][0])
check('a result with no specimen count does not count', not rb['result:t1:ts']['counts'])
check('density from a run that broke the 235 C abort counts as a measurement, flagged not a qualified product',
      rb['result:t2:density']['counts'] and not rb['result:t2:density']['run_qualified']
      and any('not qualified' in n_ for n_ in rb['result:t2:density']['notes'])
      and lr['properties']['density']['from_qualified_runs_only'] is False)
check('summary-only method editions are noted (specimen rules not checked)',
      any('summary-only' in n_ for n_ in rb['result:t1:mor:a']['notes']))
check('the L1 test set names what is unmeasured (mc, ib, ts-24h, wa-24h)',
      lr['l1_test_set_missing'] == ['mc', 'ib', 'ts-24h', 'wa-24h'] and lr['coverage'] == 'partial', lr['l1_test_set_missing'])
coir = [x for x in lr['published_reference'] if x['bench'] == 'bench:coconut-husk-1300'][0]
check('the coir benchmark is a reference: MOR 42.4 / 50 = 0.848, MOE 4500 / 5000 = 0.9',
      coir['compared']['mor']['ratio'] == 0.848 and coir['compared']['moe']['ratio'] == 0.9, coir)
check('no grade is judged (EN 312 thresholds unread): verdict unknown', lr['verdict'] == 'unknown'
      and 'unread' in lr['grade'])
check('unknown layup refused', layup_results(RM, 'layup:nope')['verdict'] == 'unknown')
check('the L1 test set matches the level:L1 gate text', all(
    w_ in [r for r in T['PlantCompositeLevel'] if r['name'] == 'level:L1'][0]['gate'] for w_ in ('density', 'MC', 'IB')))

print('== bpc-2: press + pretreatment as refinement rows (mfr-4) ==')
from plant_composites.plant_composites_seed import (BPC_PRESS, BPC_PRESS_STRAW, BPC_STEAM, SEED_BPC_IMPLEMENTATIONS,  # noqa: E402
                                                    SEED_BPC_PHYSICS, SEED_BPC_PROCESSES)
from materialsScience import refinement_processes as rp  # noqa: E402
from materialsScience.refinement_processes_seed import refinement_seed_rows  # noqa: E402
NSd = lambda rows: {r['name']: SimpleNamespace(**r) for r in rows}  # noqa: E731
rm = SimpleNamespace(objectTables={'RefinementPhysics': NSd(SEED_BPC_PHYSICS), 'RefinementProcess': NSd(SEED_BPC_PROCESSES),
                                   'RefinementImplementation': NSd(SEED_BPC_IMPLEMENTATIONS),
                                   'MaterialsScienceMaterial': {}, 'MaterialFeedstock': {}})
pc = {p['name']: rp.check_process(rm, SimpleNamespace(**p)) for p in SEED_BPC_PROCESSES}
check('the three processes pass the mfr-4 process check', not any(r['findings'] for r in pc.values()), pc)
check('the implementations pass the mfr-4 implementation check', not any(
    rp.check_implementation(rm, SimpleNamespace(**i))['findings'] for i in SEED_BPC_IMPLEMENTATIONS))
check('names do not clash with the core refinement rows', not ({r['name'] for r in SEED_BPC_PHYSICS + SEED_BPC_PROCESSES}
      & {r['name'] for rows in refinement_seed_rows()[:2] for r in rows}))
proc = {p['name']: p for p in SEED_BPC_PROCESSES}
check('press temperatures are the limit rows, not new numbers',
      proc[BPC_PRESS]['temperature_c'] == lim['limit:platen_setpoint_max_C']['value']
      and proc[BPC_PRESS_STRAW]['temperature_c'] == lim['limit:platen_setpoint_max_C:straw-grass']['value'])
check('steam explosion carries the Tupciauskas benchmark condition (220 C, 2 min, log R0 3.83), pressure unknown',
      proc[BPC_STEAM]['temperature_c'] == 220.0 and json.loads(proc[BPC_STEAM]['model_params_json']) ==
      {'hold_min': 2.0, 'log_R0': 3.83} and proc[BPC_STEAM]['pressure_pa'] == 0.0 and 'Tupciauskas' in proc[BPC_STEAM]['source'])
check('no energy figure entered (none cited)', all(p['energy_kwh_per_kg'] == 0 for p in SEED_BPC_PROCESSES))
check('wood press closes (VOCs captured, break down); straw stays undeclared until chloromethane is measured',
      pc[BPC_PRESS]['closure'] == 'closed' and pc[BPC_PRESS_STRAW]['closure'] == 'undeclared')
check('PAH / tar is not an accepted output of any process (prevented by the limits instead)',
      not any('PAH' in o['ref'] for p in SEED_BPC_PROCESSES for o in json.loads(p['outputs_json'])))
check('maturity lab: published boards, none made here', all(p['maturity'] == 'lab' for p in SEED_BPC_PROCESSES))
check('seed pairs carry the refinement rows', {'RefinementPhysics', 'RefinementProcess', 'RefinementImplementation'}
      <= {c for c, _cls, _rows in PLANT_COMPOSITES_SEED_PAIRS})

print('== bpc-3: classical laminate theory estimate ==')
from mech.custom.material_core_selftest import M as CORE  # noqa: E402
from plant_composites.custom.clt import abd, effective, layup_clt, q_matrix  # noqa: E402
EL, ET, GLT, NU = 15290.0, 0.050 * 15290.0, 0.068 * 15290.0, 0.451     # Wood Handbook yellow birch (12 % MC), MPa


def clt_mgr(plies, results=()):
    tabs = dict(CORE.objectTables)
    tabs.update({k: v for k, v in RM.objectTables.items() if k.startswith('PlantComposite') or k == 'MaterialUseStandardEdition'})
    lay = dict(good, name='layup:birch-3', architecture='cross-laminated', thickness_mm=3.0)
    tabs['PlantCompositeLayup'] = {lay['name']: SimpleNamespace(**lay)}
    tabs['PlantCompositePly'] = {p_['name']: SimpleNamespace(**p_) for p_ in plies}
    tabs['PlantCompositeTestResult'] = {r_['name']: SimpleNamespace(**r_) for r_ in results}
    return SimpleNamespace(idList=[], objectTables=tabs)


def vply(n, ang, mat='birch-yellow', t=1.0):
    return dict(name='layup:birch-3/ply-%d' % n, layup_ref='layup:birch-3', order=n, feedstock_ref='', role='face-veneer',
                thickness_mm=t, orientation_deg=ang, oriented=True, fibre_length_mm=0.0, particle_max_mm=0.0, additive='',
                additive_wt_pct=0.0, material_ref=mat, is_prior=False, provenance_id='', notes='')


one = layup_clt(clt_mgr([vply(0, 0, t=3.0)]), 'layup:birch-3')
check('one birch veneer ply: Ex = E_L (15290), Ey = E_T (764.5), Ef_x = E_L; constants from the wood rows (L-T)',
      abs(one['effective']['Ex_MPa'] - EL) < 0.01 and abs(one['effective']['Ey_MPa'] - ET) < 0.01
      and abs(one['effective']['Ef_x_MPa'] - EL) < 0.01 and one['plies'][0]['model'] == 'orthotropic (wood L-T)', one)
three = layup_clt(clt_mgr([vply(0, 0), vply(1, 90), vply(2, 0)],
                          [res('result:b:moe', 'run:t:1', 'moe', 12.0, 'GPa', 'en-310@1993', layup_ref='layup:birch-3')]),
                  'layup:birch-3')
# independent: z = -1.5 / -0.5 / 0.5 / 1.5; D11 = Q11 (2 x (1.5^3 - 0.5^3) / 3) + Q22 (2 x 0.5^3 / 3), D12 = Q12 h^3 / 12,
# D22 = Q22 (...) + Q11 (...); Ef_x = 12 / h^3 x (D11 - D12^2 / D22) (B = 0, D16 = D26 = 0)
Q_ = q_matrix(EL, ET, GLT, NU)
o_, i_ = 2 * (1.5 ** 3 - 0.5 ** 3) / 3, 2 * 0.5 ** 3 / 3
D11, D22, D12 = Q_[0][0] * o_ + Q_[1][1] * i_, Q_[1][1] * o_ + Q_[0][0] * i_, Q_[0][1] * 27 / 12
Efx_ = 12 / 27 * (D11 - D12 ** 2 / D22)
check('[0/90/0] birch, 1 mm plies: Ef_x = 12/h^3 (D11 - D12^2/D22) = %.0f MPa (hand)' % Efx_,
      abs(three['effective']['Ef_x_MPa'] - Efx_) < 0.5 and three['symmetric'], three['effective'])
Ex_ = (2 * Q_[0][0] + Q_[1][1]) / 3 - ((2 * Q_[0][1] + Q_[0][1]) / 3) ** 2 / ((2 * Q_[1][1] + Q_[0][0]) / 3)
check('[0/90/0] in-plane Ex = A11/h - A12^2 / (h A22) = %.0f MPa (hand)' % Ex_, abs(three['effective']['Ex_MPa'] - Ex_) < 0.5)
check('measured MOE 12 GPa compared as a ratio to Ef_x and Ef_y, never a pass mark',
      three['measured']['measured_moe_MPa'] == 12000.0 and three['measured']['ratio_to_Ef_x'] == round(12000.0 / three['effective']['Ef_x_MPa'], 3)
      and three['verdict'] == 'unknown', three['measured'])
cx_ = three['composipy_cross_check']
check('composipy (laminate_mechanics engine) agrees with this CLT on A, B, D', cx_.get('available') is False
      or cx_['agrees'], cx_)
lr_ = three['laminate_rows']
check('laminate_mechanics rows previewed: one birch ply material, a [0, 90, 0] property from this layup',
      len(lr_['LaminateOrthotropicMaterial']) == 1 and json.loads(lr_['LaminateProperty'][0]['stacking_json']) == [0.0, 90.0, 0.0]
      and lr_['LaminateProperty'][0]['source_layup_ref'] == 'layup:birch-3'
      and lr_['LaminateOrthotropicMaterial'][0]['source_plane'] == 'L-T', lr_)
two = layup_clt(clt_mgr([vply(0, 0, t=1.5), vply(1, 90, t=1.5)]), 'layup:birch-3')
check('[0/90] is unsymmetric: B != 0, warping warned', not two['symmetric'] and two['warnings'])
iso = layup_clt(clt_mgr([dict(vply(0, 0, 'steel-s235', 3.0), role='bulk-core', oriented=False)]), 'layup:birch-3')
check('an isotropic (not oriented) ply reads its undirected E and nu: Ex = Ey = E',
      iso['status'] == 'estimated' and abs(iso['effective']['Ex_MPa'] - iso['effective']['Ey_MPa']) < 1e-6
      and iso['plies'][0]['model'] == 'isotropic', iso.get('missing'))
nomat = layup_clt(clt_mgr([vply(0, 0), dict(vply(1, 90), material_ref=''), vply(2, 0)]), 'layup:birch-3')
check('a ply with no material: incomplete, unknown, the ply named', nomat['status'] == 'incomplete'
      and any('ply-1' in m_ for m_ in nomat['missing']))
st = layup_clt(clt_mgr([vply(0, 0, 'steel-s235')]), 'layup:birch-3')
check('an oriented ply of an isotropic-only material is NOT silently isotropic: its directions are missing',
      st['status'] == 'incomplete' and any('youngsModulus:1' in m_ for m_ in st['missing']), st.get('missing'))
check('unknown layup refused', layup_clt(clt_mgr([]), 'layup:nope')['verdict'] == 'unknown')

print('== bpc-4: layup moisture (hygral CLT) ==')
from plant_composites.custom.clt import layup_moisture  # noqa: E402
BR, BT, BL = 0.00256, 0.00338, (0.1 / 100 / 30, 0.2 / 100 / 30)      # Table 13-5 birch R / T; ch. 4 L range
m1 = layup_moisture(clt_mgr([vply(0, 0, t=3.0)]), 'layup:birch-3', delta_mc_pct=4)
check('one free ply: strain = beta x dMC exactly (x: beta_L bounds, y: beta_T = 0.00338 x 4), no curvature',
      m1['status'] == 'estimated' and abs(m1['strain']['low']['strain_x'] - BL[0] * 4) < 1e-8
      and abs(m1['strain']['high']['strain_x'] - BL[1] * 4) < 1e-8 and abs(m1['strain']['low']['strain_y'] - BT * 4) < 1e-9
      and abs(m1['strain']['low']['curvature_x_per_mm']) < 1e-12, m1.get('strain') or m1)
m3 = layup_moisture(clt_mgr([vply(0, 0), vply(1, 90), vply(2, 0)]), 'layup:birch-3', delta_mc_pct=4, span_mm=950)
_s = m3['strain']['high']
check('[0/90/0] symmetric: no curvature; both strains between beta_L and beta_T x dMC (restraint by the cross ply)',
      abs(_s['curvature_x_per_mm']) < 1e-12 and BL[1] * 4 < _s['strain_x'] < BT * 4 and BL[1] * 4 < _s['strain_y'] < BT * 4,
      _s)
# independent: the 2x2 in-plane solve written out for the cross-ply (no shear coupling)
import numpy as _np  # noqa: E402
_Q = q_matrix(EL, ET, GLT, NU)
_Q90 = [[_Q[1][1], _Q[0][1]], [_Q[0][1], _Q[0][0]]]
_A = _np.array([[2 * _Q[0][0] + _Q90[0][0], 2 * _Q[0][1] + _Q90[0][1]], [2 * _Q[0][1] + _Q90[1][0], 2 * _Q[1][1] + _Q90[1][1]]])
_N0 = _np.array([_Q[0][0] * BL[1] + _Q[0][1] * BT, _Q[0][1] * BL[1] + _Q[1][1] * BT]) * 4 * 2
_N90 = _np.array([_Q90[0][0] * BT + _Q90[0][1] * BL[1], _Q90[1][0] * BT + _Q90[1][1] * BL[1]]) * 4
_e = _np.linalg.solve(_A, _N0 + _N90)
check('[0/90/0] strain_x, strain_y = the hand 2x2 solve (%.6f, %.6f)' % tuple(_e),
      abs(_s['strain_x'] - _e[0]) < 1e-8 and abs(_s['strain_y'] - _e[1]) < 1e-8, (_s, list(_e)))
check('movement over 950 mm = max strain x 950 = %.3f mm; no limit -> unknown' % (max(abs(_e)) * 950),
      abs(m3['movement_mm'] - max(abs(_e)) * 950) < 1e-3 and m3['verdict'] == 'unknown')
m2 = layup_moisture(clt_mgr([vply(0, 0, t=1.5), vply(1, 90, t=1.5)]), 'layup:birch-3', delta_mc_pct=4, span_mm=300,
                    allowed_mm=1.0)
check('[0/90] unsymmetric: it cups (curvatures of opposite sign), and the cup decides against a 1 mm limit',
      m2['strain']['high']['curvature_x_per_mm'] * m2['strain']['high']['curvature_y_per_mm'] < 0
      and m2['cup_sagitta_mm'] > m2['movement_mm'] and m2['verdict'] == ('fails' if m2['cup_sagitta_mm'] > 1 else 'passes'),
      (m2['cup_sagitta_mm'], m2['movement_mm']))
check('a ply without hygral rows (steel), or no dMC -> unknown, named',
      layup_moisture(clt_mgr([vply(0, 0, 'steel-s235')]), 'layup:birch-3', delta_mc_pct=4)['verdict'] == 'unknown'
      and layup_moisture(clt_mgr([vply(0, 0)]), 'layup:birch-3')['verdict'] == 'unknown')

print('== bpc-5: bond line as a cohesive zone (NASA/TM-2002-211737) ==')
from plant_composites.custom.bondline import bondline_bending, bondline_law, law, traction  # noqa: E402
K_, N_, S_, GI_, GII_, ETA_ = 1.0e4, 6.0, 10.0, 0.3, 0.9, 1.5      # fixture values (stated), not material data
m0 = law(K_, N_, S_, GI_, GII_, ETA_, 0.0)
check('mode I: onset N/K = 6e-4 mm, final 2 G_Ic / N = 0.1 mm; eq. (40) at beta = 0 gives the same final',
      abs(m0['d3_onset_mm'] - 6e-4) < 1e-12 and abs(m0['d3_final_mm'] - 0.1) < 1e-12
      and abs(m0['mixed_final_mm'] - 0.1) < 1e-12 and abs(m0['mixed_onset_mm'] - 6e-4) < 1e-12, m0)
ms = law(K_, N_, S_, GI_, GII_, ETA_, None)
check('pure shear: onset S/K = 1e-3, final 2 G_IIc / S = 0.18 mm', abs(ms['mixed_onset_mm'] - 1e-3) < 1e-12
      and abs(ms['mixed_final_mm'] - 0.18) < 1e-12, ms)
m1 = law(K_, N_, S_, GI_, GII_, ETA_, 1.0)
_d = m1['mixed_onset_mm'] / math.sqrt(2)                       # beta = 1: d3 = d_shear = dmo / sqrt 2
check('beta = 1: the onset displacement (33) satisfies the quadratic criterion (27): (K d3 / N)^2 + (K ds / S)^2 = 1',
      abs((K_ * _d / N_) ** 2 + (K_ * _d / S_) ** 2 - 1.0) < 1e-9, m1)
_Gc = GI_ + (GII_ - GI_) * 0.5 ** ETA_                          # B-K (35) at G_shear / G_T = beta^2 / (1 + beta^2)
check('beta = 1: area under the law K dmo dmf / 2 = B-K G_c = %.4f N/mm (eqs. 35 vs 40)' % _Gc,
      abs(K_ * m1['mixed_onset_mm'] * m1['mixed_final_mm'] / 2 - _Gc) < 1e-9)
_mid = (m1['mixed_onset_mm'] + m1['mixed_final_mm']) / 2
_t, _dm = traction(K_, m1['mixed_onset_mm'], m1['mixed_final_mm'], 0.0, _mid)
check('softening (24)/(25): halfway down, traction = half the peak and d in (0, 1)',
      abs(_t - K_ * m1['mixed_onset_mm'] / 2) < 1e-9 and 0 < _dm < 1)
check('no K or strength -> those values missing, nothing assumed', law(0, N_, S_, GI_, GII_, ETA_, 0.0)['missing']
      == ['penalty_K'] and 'g_ic' in law(K_, N_, S_, 0, GII_, ETA_, 0.0)['missing'])


def iface(o, **kw):
    d = dict(name='iface:birch-3:%d' % o, layup_ref='layup:birch-3', below_order=o, strength_source='row',
             normal_strength_MPa=0.0, shear_strength_MPa=0.0, g_ic_N_per_mm=0.0, g_iic_N_per_mm=0.0, bk_eta=0.0,
             penalty_K_N_per_mm3=0.0, basis_json='{}', is_prior=False, provenance_id='', notes='')
    d.update(kw)
    return d


def bmgr(plies, ifaces, results=()):
    m = clt_mgr(plies, results)
    m.objectTables['PlantCompositeInterface'] = {r['name']: SimpleNamespace(**r) for r in ifaces}
    return m


bm = bmgr([vply(0, 0), vply(1, 0), vply(2, 0)], [iface(0, shear_strength_MPa=2.0), iface(1, shear_strength_MPa=3.0)])
bb = bondline_bending(bm, 'layup:birch-3', load_N=200, width_mm=20)
_tau = 1.5 * 100 / (20 * 3) * (1 - (2 * 0.5 / 3) ** 2)      # homogeneous beam: 1.5 V/(bh) (1 - (2z/h)^2) at z = h/6
check('three equal plies: tau at both bond lines = 1.5 V/(bh)(1 - (2z/h)^2) = %.4f MPa (homogeneous beam)' % _tau,
      all(abs(r['tau_MPa'] - _tau) < 1e-3 for r in bb['interfaces']), bb['interfaces'])
check('onset (tau/S)^2: 2.222 vs S 2.0 fails, vs S 3.0 passes; layup fails', [r['verdict'] for r in bb['interfaces']]
      == ['fails', 'passes'] and bb['verdict'] == 'fails')
b3 = bondline_bending(bmgr([vply(0, 0), vply(1, 90), vply(2, 0)], [iface(0, shear_strength_MPa=5.0)]),
                      'layup:birch-3', load_N=200, width_mm=20)
_t3 = 100 * EL * 1.0 / (20 * (EL * 2 * (1.5 ** 3 - 0.5 ** 3) / 3 + ET * 2 * 0.5 ** 3 / 3))   # Q* = E_L (1.5^2-0.5^2)/2
check('[0/90/0]: soft core, so the bond lines take more than the homogeneous shear: tau = V E_L Q / (b EI*) = %.4f '
      'MPa (hand); an interface with no row is unknown' % _t3, abs(b3['interfaces'][0]['tau_MPa'] - _t3) < 1e-3
      and _t3 > _tau and b3['interfaces'][1]['verdict'] == 'unknown'
      and b3['verdict'] == 'unknown', b3['interfaces'])
rr = bondline_law(bmgr([vply(0, 0), vply(1, 0)], [iface(0, strength_source='results', penalty_K_N_per_mm3=1e4)],
                       [res('result:b:ib', 'run:t:1', 'ib', 0.8, 'MPa', 'en-319@1993', layup_ref='layup:birch-3'),
                        res('result:b:fb', 'run:t:1', 'face-bond', 1.6, 'MPa', 'en-314-2@1993',
                            layup_ref='layup:birch-3')]), 'iface:birch-3:0', beta=1.0)
check('strengths from the layup\'s results: N = IB 0.8 (EN 319), S = face-bond 1.6 (EN 314-2); no toughness -> '
      'incomplete, onset still given', rr['normal_strength_MPa'] == 0.8 and rr['shear_strength_MPa'] == 1.6
      and rr['status'] == 'incomplete' and 'g_ic' in rr['missing'] and rr['cases']['mode-I']['d3_onset_mm'] == 8e-05,
      rr)
check('E, nu and Q: plane-stress Q11 = E1 / (1 - nu12 nu21)', abs(Q_[0][0] - EL / (1 - NU * NU * ET / EL)) < 1e-9)
A_, B_, D_, h_ = abd([(1.0, 0, (EL, ET, GLT, NU))])
check('abd of one 1 mm ply: A = Q, D = Q / 12', abs(A_[0][0] - Q_[0][0]) < 1e-9 and abs(D_[0][0] - Q_[0][0] / 12) < 1e-9)

print('== through the solution graph ==')
print('== starter wood species: pine, maple (Wood Handbook ch. 5, 12 % MC) ==')
from plant_composites.custom.clt import ply_constants  # noqa: E402
lp_ = ply_constants(CORE, dict(material_ref='pine-loblolly', oriented=True))
check('loblolly pine: E_L = 1.10 x 12300 = 13530, E_T = 0.078 E_L, G_LT = 0.081 E_L, mu_LT 0.292',
      lp_['ok'] and abs(lp_['E1'] - 13530) < 1e-6 and abs(lp_['E2'] - 0.078 * 13530) < 1e-6
      and abs(lp_['G12'] - 0.081 * 13530) < 1e-6 and lp_['nu12'] == 0.292, lp_)
from materialsScience import material_view as _mvw  # noqa: E402
_rl = _mvw.value(CORE, 'pine-loblolly', 'poissonsRatio', direction='RL')
check('loblolly mu_RL is a dash in Table 5-2: not held (no value, or only an undirected fallback)',
      _rl is None or _rl.get('direction') != 'RL', _rl)
ms_ = ply_constants(CORE, dict(material_ref='maple-sugar', oriented=True))
check('sugar maple: E_L = 1.10 x 12600 = 13860, E_T = 0.065 E_L, G_LT = 0.063 E_L, mu_LT 0.476',
      ms_['ok'] and abs(ms_['E1'] - 13860) < 1e-6 and abs(ms_['E2'] - 0.065 * 13860) < 1e-6
      and abs(ms_['G12'] - 0.063 * 13860) < 1e-6 and ms_['nu12'] == 0.476, ms_)
_grt = _mvw.value(CORE, 'maple-sugar', 'shearModulus', direction='RT')
check('sugar maple G_RT is a dash in Table 5-1: not held', _grt is None or _grt.get('direction') != 'RT', _grt)

print('== starter plant set: rubberwood, bamboo, cork, bast / leaf / husk fibres (CC BY sources) ==')
_val = lambda ref, key, d='', c='': _mvw.value(CORE, ref, key, direction=d, condition=c)  # noqa: E731


def _exact(v, d='', c=''):
    return v is not None and v.get('direction', '') == d and v.get('condition', '') == c


_rw = _val('rubberwood', 'flexuralModulus', 'L')
check('rubberwood bending modulus 10043 MPa along L (Lima 2020 Table 2), cited, not converted to E_L',
      _exact(_rw, 'L') and abs(_rw['value'] - 10043e6) < 1 and 'scifor' in _rw.get('source', ''), _rw)
check('rubberwood: no orthotropic constants held (none in a CC BY source)',
      not _exact(_val('rubberwood', 'youngsModulus', 'R'), 'R')
      and not _exact(_val('rubberwood', 'shearModulus', 'LR'), 'LR'))
check('rubberwood ply constants refuse (no E_L / E_T) rather than borrow another species',
      not ply_constants(CORE, dict(material_ref='rubberwood', oriented=True)).get('ok'))
_sc = _val('bamboo-scrimber', 'compressiveStrength', '2')
_lb = _val('bamboo-laminated', 'flexuralModulus', '1')
check('bamboo: scrimber fc_perp 37 MPa, laminated Eb 11-13 GPa range (Sharma 2015 Table 2)',
      _exact(_sc, '2') and abs(_sc['value'] - 37e6) < 1 and _exact(_lb, '1')
      and (_lb.get('low'), _lb.get('high')) == (11e9, 13e9), (_sc, _lb))
_ck = _val('cork', 'poissonsRatio', 'RL', 'compression')
_ce = _val('cork', 'youngsModulus', 'R', 'compression')
check('cork: Fortes R/NR Poisson 0.097, Gibson radial compressive modulus 20 MPa, under condition compression',
      _exact(_ck, 'RL', 'compression') and _ck['value'] == 0.097 and _exact(_ce, 'R', 'compression')
      and abs(_ce['value'] - 20e6) < 1, (_ck, _ce))
_fx = _val('flax-bast-fibre', 'tensileStrength', '1')
_lg = _val('coir-fibre', 'ligninContent')
check('fibres: flax tensile 340-1500 MPa (McKay Table 1), coir lignin 31-45 wt % (Kumar Table 1)',
      _exact(_fx, '1') and (_fx.get('low'), _fx.get('high')) == (340e6, 1500e6)
      and _lg is not None and (_lg.get('low'), _lg.get('high')) == (31, 45), (_fx, _lg))
check('bagasse moisture: no CC BY source, not held', _val('bagasse-fibre', 'moistureContent') is None)

from polariNoCode import graph_builder as gb  # noqa: E402
check('one solution per analysis, all callables read-only', len(SEED_BPC_SOLUTIONS) == len(SEED_BPC_ANALYSES) == 12)
import importlib  # noqa: E402
from polariNoCode.analysis_calls import is_read_only  # noqa: E402
check('every analysis callable resolves and is @read_only', all(
    is_read_only(getattr(importlib.import_module(a['callable_ref'].split(':')[0]), a['callable_ref'].split(':')[1]))
    for a in SEED_BPC_ANALYSES))
gm = SimpleNamespace(idList=[], objectTables={'AnalysisDefinition': {a['name']: SimpleNamespace(**a)
                                                                     for a in SEED_BPC_ANALYSES}})
sol = next(s for s in SEED_BPC_SOLUTIONS if s['name'] == 'bpc-run-press-force')
ret = gb.execute(json.loads(sol['definition']), manager=gm,
                 params=dict(panel_x_mm='', panel_y_mm='', pressure_MPa='')).final_return_value
check('blank inputs: 200 x 200 at 5 MPa = 20.4 tf', ret['panel']['force_tf'] == 20.4, ret)

n = len(_results)
print('\n%d/%d checks passed' % (sum(_results), n))
sys.exit(0 if all(_results) else 1)
