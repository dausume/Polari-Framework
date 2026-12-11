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
check('one solution per analysis', len(SEED_EXO_ANALYSES) == len(SEED_EXO_SOLUTIONS) == 2)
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

n = len(_results)
print('\n%d/%d checks passed' % (sum(_results), n))
sys.exit(0 if all(_results) else 1)
