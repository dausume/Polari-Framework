"""
Studies as data. Run: PYTHONPATH=.:modules:polariApiServer python3 -m experiment_optimization.studies_selftest
"""
import inspect
import json
import sys
import types

from experiment_optimization import experiment_optimization_basis as basis, studies_seed as seed
from experiment_optimization.custom import studies as S
from experiment_optimization.objects.experiment import StudyTry as try_module
from polariApiServer import persist_debounce

_ok = []


def check(what, good, seen=None):
    _ok.append(bool(good))
    print('%s: %s%s' % ('PASS' if good else 'FAIL', what, '' if good else '  %s' % str(seen)[:600]))


persist_debounce.schedule_persist = lambda *a, **k: None
M = types.SimpleNamespace(objectTables={})


class Row(types.SimpleNamespace):
    """a row as the tree holds it: it registers itself with its manager"""
    def __init__(self, manager=None, **k):
        super().__init__(**k)
        manager.objectTables.setdefault(self.kind_, {})[self.name] = self


class Try(Row):
    kind_ = 'StudyTry'

    def __init__(self, **k):
        super().__init__(**dict(dict(void=False, void_reason=''), **k))


try_module.StudyTry = Try


def put(cls, **k):
    return type(cls, (Row,), dict(kind_=cls))(manager=M, **{a: json.dumps(b) if a.endswith('_json') else b for a, b in k.items()})


calls = []


def shelf(manager=None, load=0, wide=1, trap=''):
    """a stand-in analysis: holds up to 13"""
    calls.append(load)
    if trap == 'break' or load == 99:
        raise ValueError('broke')
    if load < 0:
        return dict(ok=False, error='no such load')
    return dict(ok=True, version='shelf-1', verdict='found' if load * wide <= 13 else 'none', best=dict(sizes=[load * 10, 5]), refused={'too heavy': 3})


REF = 'experiment_optimization.studies_selftest:shelf' if __name__ != '__main__' else '__main__:shelf'
for a in seed.APPROACHES:
    type('StudyApproach', (Row,), dict(kind_='StudyApproach'))(manager=M, **a)
put('StudyMeasure', name='size', better='less', where_json={REF: 'best.sizes.0'})
common = dict(analysis_ref=REF, measure_refs_json=['size'], passes_json=dict(path='verdict', **{'is': ['found']}), reason_path='refused', question='q', state='open', fixed_json={}, cases_json=[], axes_json=[])
put('Study', name='edge', **dict(common, approach_ref='edge', axes_json=[dict(param='load', low=1, high=33, step=1)]))
r = S.study_run(M, 'edge', most='50')
t = S.study_summary(M, 'edge')
check('an edge is found by halving: passes up to 13, fails from 14, in 2 ends and 5 halvings, not in 33 runs', r['done'] and t['edge'] == dict(param='load', passes_up_to=13, fails_from=14, open_above=False, found=True) and len(calls) == 7, (t['edge'], calls))
check('failed tries are kept with their reasons and measures', t['counts']['fails'] == len([c for c in calls if c > 13]) and t['reasons'] == {'too heavy': dict(tries=t['counts']['fails'], most=3)} and all(x['measures']['size'] for x in t['tries']), t)
n = len(calls)
check('a study that is done runs nothing again', S.study_run(M, 'edge')['tried'] == [] and len(calls) == n and M.objectTables['Study']['edge'].state == 'done')
check('a try is not set aside without a reason, nor one that is not there', not S.study_void(M, 'edge', 'load 13')['ok'] and not S.study_void(M, 'edge', 'nothing', 'x')['ok'])
v = S.study_void(M, 'edge', 'load 13', 'weighed wrongly')
s2 = S.study_summary(M, 'edge')
check('a void try stays, says why and no longer counts: the edge is open again until it is tried anew', v['ok'] and s2['counts']['void'] == 1 and not s2['edge']['found'] and any(x['void'] == 'weighed wrongly' for x in s2['tries']), s2['edge'])
r = S.study_run(M, 'edge', most='5')
check('the same inputs are run again under a name of their own', [x['label'] for x in r['tried']] == ['load 13'] and r['done'] and sum(x.label == 'load 13' for x in M.objectTables['StudyTry'].values()) == 2, r)
put('Study', name='grid', **dict(common, approach_ref='grid', axes_json=[dict(param='load', values=[4, 8]), dict(param='wide', values=[1, 2])]))
one = S.study_run(M, 'grid')
check('one try a call unless more are asked for, and it says how many are left', len(one['tried']) == 1 and one['known_left'] == 3 and not one['done'] and M.objectTables['Study']['grid'].state == 'running', one)
S.study_run(M, 'grid', most='9')
g = S.study_summary(M, 'grid')
check('a grid: four tries, one fails, the best is the least of those that pass', g['counts'] == dict(passes=3, fails=1, errors=0, void=0) and g['best'] == 'load 4, wide 1', g)
put('Study', name='cases', **dict(common, approach_ref='cases', cases_json=[dict(label='breaks', params=dict(load=99)), dict(label='refused', params=dict(load=-1)), dict(label='good', params=dict(load=2))]))
c = S.study_run(M, 'cases', most='9')
check('an analysis that breaks or refuses is an error on record, and the study goes on', [x['status'] for x in c['tried']] == ['error', 'error', 'passes'] and c['tried'][0]['reasons']['error'] == 'ValueError: broke' and c['tried'][1]['reasons']['error'] == 'no such load' and c['done'], c)
put('Study', name='edge-broken', **dict(common, approach_ref='edge', fixed_json=dict(trap='break'), axes_json=[dict(param='load', low=1, high=5, step=1)]))
check('an edge is not found through errors', not S.study_run(M, 'edge-broken', most='9')['ok'])
put('Study', name='other', **dict(common, approach_ref='baybe'))
check('an approach another engine carries out is said to be so; no study, no approach: refused', 'another engine' in S.study_run(M, 'other')['error'] and not S.study_run(M, 'nothing')['ok'] and not S.study_summary(M, 'nothing')['ok'])
D = dict(reasons={'too tall': 4}, proven=False, nearest=dict(too_tall_mm=62))
put('Study', name='decided', **dict(common, approach_ref='cases'))
put('StudyTry', name='try:decided:1', study_ref='decided', label='seven', status='fails', void=False, reasons_json=D, measures_json={}, params_json={}, inputs_key='x')
d_ = S.study_summary(M, 'decided')
check('where the analysis says what decided, that is the reason, and a failure met at a limit of the search itself is not called proven', d_['reasons'] == {'too tall': dict(tries=1, most=4)} and d_['not_proven'] == ['seven'], d_)
check('paths of an answer', [S.at(dict(a=[dict(b=3)]), p) for p in ('a.0.b', 'a.1.b', 'a.b', 'x')] == [3, None, None, None])

R = seed.ROWS
names = {c: {r['name'] for r in rows} for c, rows in R.items()}
check('every seed row fits its class and names are single', all(set(r) <= set(inspect.signature(getattr(basis, c).__init__).parameters) for c, rows in R.items() for r in rows) and all(len(names[c]) == len(R[c]) for c in R))
check('studies, tries and findings point to rows that are there', all(s['approach_ref'] in names['StudyApproach'] and set(json.loads(s['measure_refs_json'])) <= names['StudyMeasure'] and s.get('follows_ref', '') in names['Study'] | {''} for s in R['Study'])
      and all(t['study_ref'] in names['Study'] and set(json.loads(t['measures_json'])) <= names['StudyMeasure'] for t in R['StudyTry']) and all(f['study_ref'] in names['Study'] and set(json.loads(f['try_refs_json'])) <= names['StudyTry'] for f in R['StudyFinding']))
check('a void try says why, one that counts has no such word', all(bool(t['void']) == bool(t['void_reason']) for t in R['StudyTry']))
for c, rows in R.items():
    for x in rows:
        type(c, (Row,), dict(kind_=c))(manager=M, **dict(x))
a = S.study_summary(M, 'arm-drives-true-weights')
check('the night\'s arm study: six tries void, two count, the best is six motors; three findings', a['counts'] == dict(passes=2, fails=0, errors=0, void=6) and a['best'].startswith('whole units weighed') and len(a['findings']) == 3, a)
w = S.study_summary(M, 'wrist-motor-size')
check('the wrist\'s motor: the lightest that still holds is 0.8 of the size; three too small, with reasons', w['best'].startswith('0.8') and w['counts']['fails'] == 3 and len(w['reasons']) == 3, w)
print('%d/%d checks passed' % (sum(_ok), len(_ok)))
sys.exit(0 if all(_ok) else 1)
