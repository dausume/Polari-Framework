"""
@module experiment_optimization.experiment_optimization_selftest

arc exo: seed rows, the example's bounds against the plant_composites rows they are read from, the campaign check
(rows, measurements from press runs + results, rejects), and recommend with BayBE (when installed) or its
engine-not-available answer. Run: PYTHONPATH=..:. python3 experiment_optimization/experiment_optimization_selftest.py
"""
import json
import sys
from types import SimpleNamespace

from experiment_optimization.custom import baybe_bridge as bb
from experiment_optimization.experiment_optimization_seed import (EXPERIMENT_OPTIMIZATION_SEED_PAIRS, FEEDSTOCKS,
                                                                  SEED_EXO_ANALYSES, SEED_EXO_SOLUTIONS,
                                                                  SEED_PARAMETERS, SEED_TARGETS, tables)

_results = []


def check(label, cond, detail=''):
    _results.append(bool(cond))
    print(('\033[92mPASS\033[0m' if cond else '\033[91mFAIL\033[0m') + ': ' + label + ('' if cond else '  ' + str(detail)[:400]))


def mgr(extra=None):
    t = {c: {r['name']: SimpleNamespace(**r) for r in rows} for c, rows in tables().items()}
    for c, rows in (extra or {}).items():
        t.setdefault(c, {}).update({r['name']: SimpleNamespace(**r) for r in rows})
    return SimpleNamespace(idList=[], objectTables=t)


print('== seed rows ==')
check('names unique per class', all(len(r) == len({x['name'] for x in r}) for _, _, r in EXPERIMENT_OPTIMIZATION_SEED_PAIRS))
check('one solution per analysis', [a['name'] for a in SEED_EXO_ANALYSES] == ['exo-campaign-check', 'exo-recommend',
      'exo-design-campaign', 'exo-characterization', 'study-run', 'study-summary', 'study-void']
      and [s['name'] for s in SEED_EXO_SOLUTIONS] == [a['name'].replace('exo-', 'exo-run-', 1).replace('study-', 'study-do-', 1) for a in SEED_EXO_ANALYSES])
import plant_composites.plant_composites_seed as pcs  # noqa: E402
bench = [b for b in pcs.SEED_BENCHMARKS if b['bond_route'] == 'binderless']
lim = [x for x in pcs.SEED_PROCESS_LIMITS if x['name'] == 'limit:platen_setpoint_max_C:straw-grass'][0]
P = {p['param']: p for p in SEED_PARAMETERS}
T = {t['target']: t for t in SEED_TARGETS}
span = lambda k: (min(b[k] for b in bench if b[k]), max(b[k] for b in bench if b[k]))  # noqa: E731
check('platen bounds = lowest benchmark temperature .. the straw-grass limit row upper (110 .. 210 C)',
      P['platen_C']['low'] == span('press_temp_C')[0] and P['platen_C']['high'] == lim['high'])
check('pressure bounds = the benchmark pressure span', (P['pressure_MPa']['low'], P['pressure_MPa']['high']) == span('pressure_MPa'))
check('MOR / IB desirability bounds = the benchmark spans', (T['mor']['low'], T['mor']['high']) == span('mor_MPa')
      and (T['ib']['low'], T['ib']['high']) == span('ib_MPa'))
excl = {f['name'] for f in pcs.SEED_FEEDSTOCKS if f.get('status') == 'excluded'}
check('feedstocks = binderless benchmark feedstocks less the excluded ones',
      sorted(FEEDSTOCKS) == sorted({b['feedstock_ref'] for b in bench} - excl), excl)

print('== campaign check ==')
c0 = bb.campaign_check(mgr(), 'exp:binderless-press')
check('the seeded campaign is consistent; no press runs yet -> 0 measurements', c0['verdict'] == 'passes'
      and c0['measurements'] == [] and len(c0['parameters']) == 3, c0.get('problems'))


def run(n, lay, temp, p):
    return dict(name='run:t:%d' % n, layup_ref=lay, platen_max_C=temp, pressure_max_MPa=p)


def res(n, prop, v, k=0):
    return dict(name='result:t:%d:%s:%d' % (n, prop, k), press_run_ref='run:t:%d' % n, prop=prop, value=v)


ply = lambda lay, fs: dict(name=lay + '/ply-0', layup_ref=lay, order=0, feedstock_ref=fs)  # noqa: E731
EX = {'PlantCompositePressRun': [run(1, 'layup:a', 180.0, 20.0), run(2, 'layup:b', 200.0, 15.0),
                                 run(3, 'layup:a', 230.0, 20.0), run(4, 'layup:a', 190.0, 0.0)],
      'PlantCompositePly': [ply('layup:a', 'feedstock:hemp-shiv'), ply('layup:b', 'feedstock:wheat-straw')],
      'PlantCompositeTestResult': [res(1, 'mor', 20.0), res(1, 'mor', 22.0, 1), res(1, 'ib', 1.0), res(2, 'mor', 15.0),
                                   res(2, 'ib', 0.6), res(3, 'mor', 30.0), res(3, 'ib', 1.2), res(4, 'mor', 18.0),
                                   res(4, 'ib', 0.9)]}
c1 = bb.campaign_check(mgr(EX), 'exp:binderless-press')
m1 = {m['source']: m for m in c1['measurements']}
check('press runs -> measurements: run 1 mor = mean(20, 22) = 21, feedstock from its layup\'s first ply',
      m1.get('run:t:1', {}).get('targets', {}).get('mor') == 21.0
      and m1['run:t:1']['params'] == dict(platen_C=180.0, pressure_MPa=20.0, feedstock='feedstock:hemp-shiv'), m1)
check('a run above the 210 C bound is reported, not used; a run with no pressure logged is skipped (named)',
      [o['source'] for o in c1['measurements_not_used']] == ['run:t:3']
      and [s['run'] for s in c1['source_runs_skipped']] == ['run:t:4'] and len(c1['measurements']) == 2,
      (c1['measurements_not_used'], c1['source_runs_skipped']))
bad = dict(tables())
badp = [dict(SEED_PARAMETERS[0], low=300.0)] + SEED_PARAMETERS[1:]
mb = mgr()
mb.objectTables['ExperimentParameter'] = {r['name']: SimpleNamespace(**r) for r in badp}
mb.objectTables['ExperimentCampaign']['exp:binderless-press'].objective = 'single'
cb = bb.campaign_check(mb, 'exp:binderless-press')
check('low > high and a single objective with two targets both fail, named', cb['verdict'] == 'fails'
      and any('low < high' in x for x in cb['problems']) and any('single objective' in x for x in cb['problems']),
      cb['problems'])
check('an unknown campaign is refused', not bb.campaign_check(mgr(), 'exp:nope')['ok'])

print('== recommend ==')
_real = bb.engine_available
bb.engine_available = lambda: (False, 'ModuleNotFoundError: No module named \'baybe\'')
na = bb.recommend(mgr(), 'exp:binderless-press')
bb.engine_available = _real
check('without the engine: available False, unknown, the check still attached (the Alpine image case)',
      na['available'] is False and na['verdict'] == 'unknown' and na['check']['verdict'] == 'passes')
from experiment_optimization.custom import baybe_engine as be  # noqa: E402
check('the refusal names the ladder: the knob, the worker image and the provider module',
      na['engine_resolution']['how'] == 'refused' and all(w in na['reason'] for w in (
          be.KNOB, be.IMAGE, be.PROVIDER_MODULE)), na.get('reason'))
import os as _os  # noqa: E402
_os.environ[be.KNOB] = 'http://127.0.0.1:9'
be._CAP_CACHE.clear()
dead = bb.recommend(mgr(), 'exp:binderless-press')
check('a declared worker that is unreachable refuses, even where baybe is importable (never a silent fallback)',
      dead['available'] is False and dead['engine_resolution']['how'] == 'refused'
      and 'unreachable' in dead['engine_resolution']['why'], dead.get('reason'))
_cap = {'engines': {'baybe': {'available': True, 'version': 'w-1'}}}
_seen = {}
_rc, _rr = be.remote_capability, be.recommend_remote
be.remote_capability = lambda url, timeout=5: _cap
be.recommend_remote = lambda url, problem, timeout=0: (_seen.update(url=url, problem=problem) or dict(
    ok=True, recommendations=[{'platen_C': 150.0}], engine_version='w-1'))
viaw = bb.recommend(mgr(), 'exp:binderless-press', batch_size=1, random_seed=7)
be.remote_capability, be.recommend_remote = _rc, _rr
del _os.environ[be.KNOB]
be._CAP_CACHE.clear()
check('with the knob set the worker gets one plain JSON problem (contract 1, parameters, targets, seed) and its '
      'answer comes back as the recommendation, verdict still unknown',
      viaw['ok'] and viaw['engine_resolution']['how'] == 'remote' and viaw['engine_version'] == 'w-1'
      and viaw['recommendations'] == [{'platen_C': 150.0}] and viaw['verdict'] == 'unknown'
      and _seen['problem']['contract'] == 1 and _seen['problem']['random_seed'] == 7
      and _seen['problem']['batch_size'] == 1 and _seen['problem']['parameters'] and _seen['problem']['targets']
      and json.loads(json.dumps(_seen['problem'])) == _seen['problem'], str(_seen.get('problem'))[:300])
check('placement names the worker and the ladder', be.placement()['provider_module'] == 'experiment_optimization.engines'
      and len(be.placement()['ladder']) == 4)
ok, ver = bb.engine_available()
if ok:
    r0 = bb.recommend(mgr(), 'exp:binderless-press', batch_size=3, random_seed=7)
    recs = r0.get('recommendations', [])
    inb = all(110 <= x['platen_C'] <= 210 and 14 <= x['pressure_MPa'] <= 25.5 and x['feedstock'] in FEEDSTOCKS
              for x in recs)
    check('BayBE %s: 3 recommendations inside the search space, initial phase, verdict unknown' % ver,
          len(recs) == 3 and inb and r0['phase'].startswith('initial') and r0['verdict'] == 'unknown', r0)
    r0b = bb.recommend(mgr(), 'exp:binderless-press', batch_size=3, random_seed=7)
    check('same random seed -> same recommendations', r0b['recommendations'] == recs)
    r1 = bb.recommend(mgr(EX), 'exp:binderless-press', batch_size=2, random_seed=7)
    check('with 2 measurements from press runs: model-based recommendations inside the space',
          r1['measurements_used'] == 2 and r1['phase'].startswith('model-based') and len(r1['recommendations']) == 2
          and all(110 <= x['platen_C'] <= 210 for x in r1['recommendations']), r1.get('phase'))
    from polariNoCode import graph_builder as gb
    am = mgr()
    am.objectTables['AnalysisDefinition'] = {a['name']: SimpleNamespace(**a) for a in SEED_EXO_ANALYSES}
    sol = [s for s in SEED_EXO_SOLUTIONS if s['name'] == 'exo-run-recommend'][0]
    rs = gb.execute(json.loads(sol['definition']), manager=am,
                    params={'campaign': 'exp:binderless-press', 'batch_size': '', 'random_seed': ''}).final_return_value
    check('the solution with blank params uses the campaign batch size (3)', rs.get('batch_size') == 3
          and len(rs.get('recommendations', [])) == 3, rs.get('error'))
else:
    print('(BayBE not installed here: %s; engine checks skipped)' % ver)

# == task 2026-12-15: generated campaigns (design_space) on the same rows ==
from experiment_optimization.custom import design_space as ds  # noqa: E402


class _Toy:
    """a beam: design width w (mm) x material; condition load (N) and tolerance case; a gate rejects w < 4 and the
    unavailable material; score = capacity / load at the corner; margin = score - 1"""
    NAME, VERSION = 'toy-beam', '1'
    CONTROLS = ({'w_mm': 6.0, 'material': 'pine'},)

    def gates(self, d, fixed):
        g = [dict(gate='geometry', ok=d['w_mm'] >= 4.0, why='w %.1f mm (min 4)' % d['w_mm']),
             dict(gate='sourcing', ok=None if d['material'] == 'unobtainium' else True,
                  why='no local source' if d['material'] == 'unobtainium' else 'stocked')]
        return g, dict(area=d['w_mm'] ** 2)

    def screen(self, d, der, fixed, corner, numeric):
        k = {'pine': 1.0, 'oak': 1.6}[d['material']] * (0.9 if corner.get('tol') == 'loose' else 1.0)
        sc = k * der['area'] / corner.get('load_N', 10.0)
        return dict(ok=True, score=sc, margins={'strength': sc - 1.0}, limits=['strength'] if sc < 1.2 else [])

    def refine(self, d, der, fixed, corner, numeric):
        r = self.screen(d, der, fixed, corner, numeric)
        return dict(r, score=r['score'] * 0.95)


ds.register_adapter('toy:beam', _Toy())
_C = 'exp:toy-beam'
_xt = {'ExperimentCampaign': [dict(name=_C, display_name='toy', domain='test', objective='single', adapter='toy:beam',
                                   max_candidates=0, fixed_json='{"span_mm": 100}')],
       'ExperimentParameter': [
           dict(name='p1', campaign_ref=_C, param='w_mm', kind='numerical-continuous', low=2.0, high=10.0,
                levels_json='[2, 5, 8]', order=0, role='design'),
           dict(name='p2', campaign_ref=_C, param='material', kind='categorical', values_json='["pine", "oak", '
                '"unobtainium"]', order=1, role='design'),
           dict(name='p3', campaign_ref=_C, param='load_N', kind='numerical-discrete', values_json='[20, 40]', order=2,
                role='condition'),
           dict(name='p4', campaign_ref=_C, param='tol', kind='categorical', values_json='["tight", "nominal", '
                '"loose"]', order=3, role='condition'),
           dict(name='p5', campaign_ref=_C, param='mesh', kind='numerical-discrete', values_json='[1, 2]', order=4,
                role='numeric')],
       'ExperimentTarget': [dict(name='t1', campaign_ref=_C, target='capacity_ratio', mode='MAX', low=0.0, high=10.0)]}
tm = mgr(_xt)
rc = ds.run_campaign(tm, _C, write=True, space_fill_n=4, seed=1)
cs = rc.get('candidates', [])
check('generated campaign: 9 product designs + 1 control, the corners are condition levels only (2 x 3 = 6)',
      rc['ok'] and len([c for c in cs if not c['space_fill']]) == 10 and len(rc['corners']) == 6
      and all(set(c) == {'load_N', 'tol'} for c in rc['corners']), rc.get('error'))
rej = [c for c in cs if c['status'] == 'rejected']
check('w 2 mm and the unavailable material are rejected before any solve, each with its gate and reason',
      len([c for c in rej if not c['space_fill']]) == 5 and all(not c['corners'] for c in rej)
      and {'geometry', 'sourcing'} <= {r['gate'] for c in rej for r in c['rejection']})
check('an unknown gate answer (None) rejects: unknown is not a pass',
      any(r['gate'] == 'sourcing' for c in rej for r in c['rejection']))
ok_ = [c for c in cs if c['status'] in ('screened', 'promoted', 'finalist')]
check('feasible candidates are scored at their WORST corner (load 40 N, loose)',
      all(abs(c['score'] - min(x['result']['score'] for x in c['corners'] if x['fidelity'] == 'screen')) < 1e-12
          for c in ok_))
fin = sorted([c for c in cs if c['status'] == 'finalist'], key=lambda c: -c['refined_score'])
check('leaders promoted and refined; finalists are refined leaders (oak 8 mm first)',
      fin and fin[0]['design'] == {'w_mm': 8.0, 'material': 'oak'} and fin[0]['fidelity'] == 'finalist')
check('the seeded design runs as a control in its own campaign', any(c['control'] for c in cs))
sf = [c for c in cs if c['space_fill']]
check('space filling stays inside the feasible continuous block (5..8 mm) and is gated',
      sf and all(5.0 <= c['design']['w_mm'] <= 8.0 and c['design']['material'] in ('pine', 'oak') for c in sf))
rows = tm.objectTables['ExperimentCandidate']
check('ExperimentCandidate rows written with status, reasons, input version, evidence simulated',
      len(rows) == len(cs) and all(r.evidence == 'simulated' and len(r.input_version) == 16 for r in rows.values())
      and any(json.loads(r.rejection_json) for r in rows.values()))
iv = {r.input_version for r in rows.values()}
check('input versions are distinct per design and stable on a rerun',
      len(iv) == len(rows) and {r['input_version'] for r in ds.candidate_rows(_C, ds.ADAPTERS['toy:beam'],
                                                                                ds.run_campaign(mgr(_xt), _C, write=False,
                                                                                                space_fill_n=4,
                                                                                                seed=1)['candidates'],
                                                                                {'span_mm': 100})} == iv)
big = mgr(dict(_xt, ExperimentCampaign=[dict(_xt['ExperimentCampaign'][0], max_candidates=4)]))
rb = ds.run_campaign(big, _C, write=False)
check('a product over the cap is refused (split into blocks), not truncated', not rb['ok'] and 'cap' in rb['error'])
check('the binderless campaign is not a generated one (no adapter): design_campaign refuses it, check unchanged',
      not ds.run_campaign(mgr(), 'exp:binderless-press')['ok'] and bb.campaign_check(mgr(), 'exp:binderless-press')['ok'])
cc = bb.campaign_check(tm, _C)
check('campaign check knows roles; a measurement need not state condition / numeric params', cc['ok']
      and [p['role'] for p in cc['parameters']] == ['design', 'design', 'condition', 'condition', 'numeric'])
_ms = [dict(name='m-sim', campaign_ref=_C, params_json='{"w_mm": 5, "material": "oak"}',
            targets_json='{"capacity_ratio": 1.1}', evidence='simulated'),
       dict(name='m-bad', campaign_ref=_C, params_json='{"w_mm": 5, "material": "oak"}',
            targets_json='{"capacity_ratio": 1.1}', evidence='guessed')]
cbad = bb.campaign_check(mgr(dict(_xt, ExperimentMeasurement=_ms)), _C)
check('an unknown evidence kind fails the check, named', not cbad['ok'] and any('guessed' in p for p in cbad['problems']))
nofeas = mgr(_xt)
rn = bb.recommend(nofeas, _C)
check('a generated campaign with no feasible candidates yet refuses to recommend (no unconstrained product)',
      not rn['ok'] and 'FEASIBLE' in rn.get('error', ''), rn)
if ok:
    rr = bb.recommend(tm, _C, batch_size=3, random_seed=3)
    feas = [c['design'] for c in cs if c['status'] not in ('rejected', 'failed-solve')]
    check('BayBE recommends only feasible candidates (design params only, no condition / numeric)',
          rr['ok'] and len(rr['recommendations']) == 3
          and all(set(x) == {'w_mm', 'material'} and any(abs(x['w_mm'] - d['w_mm']) < 1e-9 and x['material'] ==
                                                          d['material'] for d in feas) for x in rr['recommendations']),
          rr.get('error') or rr.get('recommendations'))
    tm.objectTables['ExperimentMeasurement'] = {'m-sim': SimpleNamespace(**dict(_ms[0], source_ref='', measured_on='',
                                                                                 is_prior=False))}
    rr2 = bb.recommend(tm, _C, batch_size=1, random_seed=3)
    check('simulated measurements are not fitted as measured (listed under other evidence)',
          rr2['ok'] and rr2['measurements_used'] == 0 and rr2['check']['measurements_other_evidence'] == ['m-sim'])

# == 2026-12-17: a design that fails is a completed run (arc join, D-join-2) ==
by = {json.dumps(c['design'], sort_keys=True): c for c in cs}
_at = lambda w, m, src=by: src[json.dumps({'w_mm': w, 'material': m}, sort_keys=True)]
check('a design a gate fails is a COMPLETED run that fails; one no gate can judge is refused, unknown',
      (_at(2.0, 'oak')['run_status'], _at(2.0, 'oak')['design_verdict']) == ('completed', 'fails')
      and (_at(8.0, 'unobtainium')['run_status'], _at(8.0, 'unobtainium')['design_verdict']) == ('refused', 'unknown')
      and _at(2.0, 'unobtainium')['design_verdict'] == 'fails')
check('screened margins are kept signed at the worst corner: pine 5 mm, 40 N, loose = 0.9 x 25 / 40 - 1 = -0.4375',
      abs(_at(5.0, 'pine')['margins']['strength'] + 0.4375) < 1e-12 and _at(5.0, 'pine')['design_verdict'] == 'fails'
      and _at(5.0, 'pine')['run_status'] == 'completed' and _at(8.0, 'oak')['design_verdict'] == 'meets')
cp = ds.characterization_points(tm, _C)
check('characterization gives every completed run, failures included, and only counts the refused',
      cp['ok'] and cp['counts']['fails'] > 0 and cp['counts']['meets'] > 0
      and len(cp['points']) + len(cp['refused']) == len(cs) and _at(8.0, 'unobtainium')['key'] in cp['refused'])
check('a design with no numbers has score None, never 0, and is named',
      _at(2.0, 'oak')['key'] in cp['no_numbers'] and all(p['score'] is None for p in cp['points']
                                                         if p['key'] in cp['no_numbers']))


class _Open(_Toy):
    VERSION = '2'

    def gates(self, d, fixed):
        g, der = super().gates(d, fixed)
        g[0]['margin'] = d['w_mm'] / 4.0 - 1.0
        return g, der

    def solvable(self, d, der, failed):
        return failed == ['geometry']


ds.register_adapter('toy:open', _Open())
tm2 = mgr(dict(_xt, ExperimentCampaign=[dict(_xt['ExperimentCampaign'][0], adapter='toy:open')]))
c2 = ds.run_campaign(tm2, _C, write=True)['candidates']
b2 = {json.dumps(c['design'], sort_keys=True): c for c in c2}
x2 = _at(2.0, 'oak', b2)
check('an adapter that can solve past a failed gate gives both margins: gate -0.5, strength 1.44 x 4 / 40 - 1 = -0.856',
      abs(x2['margins']['gate:geometry'] + 0.5) < 1e-12 and abs(x2['margins']['strength'] + 0.856) < 1e-12, x2['margins'])
check('it stays rejected, is never promoted, and is not offered to BayBE', x2['status'] == 'rejected'
      and x2['score'] is None and x2['design'] not in ds.feasible_designs(tm2, _C)
      and [c['design'] for c in c2 if c['status'] == 'finalist'] == [c['design'] for c in
           ds.run_campaign(mgr(_xt), _C, write=False)['candidates'] if c['status'] == 'finalist'])
check('an unknown gate is not solved past', not _at(2.0, 'unobtainium', b2)['corners'])
_p2 = ds.characterization_points(tm2, _C)['points']
_l = sorted((p['design']['w_mm'] ** 2, p['margins']['strength']) for p in _p2
            if p['design']['material'] == 'oak' and not p['refined'])
_s = (_l[-1][1] - _l[0][1]) / (_l[-1][0] - _l[0][0]) if len(_l) > 1 else 0
check('failures place the boundary: a line through screened oak points crosses 0 at w^2 = 40 / 1.44 = 27.78',
      len(_l) > 1 and _l[0][1] < 0 and abs(_l[0][0] - _l[0][1] / _s - 40 / 1.44) < 1e-9, _l)
check('characterization of an unknown campaign is refused', not ds.characterization_points(tm, 'exp:none')['ok'])

from experiment_optimization.motor_campaign_seed import SEED_MOTOR_CAMPAIGNS  # noqa: E402
_chk = {c['name']: bb.campaign_check(mgr(), c['name']) for c in SEED_MOTOR_CAMPAIGNS}
check('every seeded motor campaign passes the row check (roles, kinds, bounds)', all(v['ok'] for v in _chk.values()),
      {k: v['problems'] for k, v in _chk.items() if not v['ok']})
check('motor campaigns name an adapter except the measured cold-fit one; every generated one has a cap',
      all((c['adapter'] == '') == (c['name'] == 'exp:cold-fit-grooved-vs-smooth') for c in SEED_MOTOR_CAMPAIGNS)
      and all(c['max_candidates'] > 0 for c in SEED_MOTOR_CAMPAIGNS if c['adapter']))

# == 2026-12-21: run control (batch, checkpoint resume, per-design time cap, stop) ==
print('== run control ==')
_full = ds.run_campaign(mgr(_xt), _C, write=False, refine=False)
_saved = []
_c1 = ds.RunControl(on_done=_saved.append, batch=3)
_r1 = ds.run_campaign(mgr(_xt), _C, write=False, refine=False, control=_c1)
check('a batch of 3 solves 3 designs, reports the rest as not run and says why',
      _r1['ok'] and _c1.solved_new == 3 and len(_saved) == 3 and _r1['run_control']['stopped']
      and _r1['run_control']['not_run'] == len(_full['candidates']) - 3 and 'batch' in _r1['run_control']['reason'],
      _r1.get('run_control'))
_c2 = ds.RunControl(checkpoint={c['input_version']: c for c in _saved}, on_done=_saved.append)
_r2 = ds.run_campaign(mgr(_xt), _C, write=False, refine=False, control=_c2)
check('the next pass reuses the checkpoint (3) and solves only the rest; the union equals the one-pass run',
      _c2.reused == 3 and _c2.solved_new == len(_full['candidates']) - 3 and not _r2['run_control']['stopped']
      and sorted((c['key'], c['score']) for c in _r2['candidates'])
      == sorted((c['key'], c['score']) for c in _full['candidates']), _r2.get('run_control'))
import time as _time  # noqa: E402


class _Slow(_Toy):
    def screen(self, d, der, fixed, corner, numeric):
        if d['material'] == 'oak' and d['w_mm'] >= 8.0:
            _time.sleep(5)
        return _Toy.screen(self, d, der, fixed, corner, numeric)


ds.register_adapter('toy:slow', _Slow())
_xs = dict(_xt, ExperimentCampaign=[dict(_xt['ExperimentCampaign'][0], adapter='toy:slow')])
_c3 = ds.RunControl(design_s=0.5)
_t3 = _time.time()
_r3 = ds.run_campaign(mgr(_xs), _C, write=False, refine=False, control=_c3)
_to = [c for c in _r3['candidates'] if c['status'] == 'timed-out']
check('a design over its time cap is kept as timed-out (refused, unknown) with its reason; the run goes on',
      _r3['ok'] and len(_to) >= 1 and all(c['run_status'] == 'refused' and c['design_verdict'] == 'unknown'
                                          and 'time cap' in c['rejection'][0]['why'] for c in _to)
      and _time.time() - _t3 < 4.5 and any(c['status'] == 'screened' for c in _r3['candidates']),
      [(c['key'], c['status']) for c in _r3['candidates']])
_c4 = ds.RunControl(deadline=_time.time() - 1)
_r4 = ds.run_campaign(mgr(_xt), _C, write=False, refine=False, control=_c4)
check('a run past its time limit starts nothing and returns every design as not run',
      _r4['ok'] and _c4.solved_new == 0 and _r4['run_control']['reason'] == 'run time limit reached'
      and len(_r4['not_run']) == len(_full['candidates']))

n = len(_results)
print('\n%d/%d checks passed' % (sum(_results), n))
sys.exit(0 if all(_results) else 1)
