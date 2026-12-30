"""
@module engineered_items.product_tests_selftest

Tests of a product: a measure and a threshold are judged differently, a prediction never counts as a test, a sample is named as one, and readings are corrected, not edited.

Run: PYTHONPATH=.:modules:polariApiServer python3 modules/engineered_items/product_tests_selftest.py
"""
import inspect
import sys
from types import SimpleNamespace

from engineered_items import engineered_items_basis as basis, product_tests_seed as S
from engineered_items.custom import product_tests as P

_results = []


def check(label, cond, detail=''):
    _results.append(bool(cond))
    print(('PASS' if cond else 'FAIL') + ': ' + label + ('' if cond else '  [%s]' % (detail,)))


def manager(readings=(), metrics=None, tests=None):
    t = dict(S.TABLES, EngineeredItemMetric=metrics or S.SEED_METRICS, EngineeredItemTest=tests or S.SEED_TESTS, EngineeredItemTestReading=[dict(name='r%d' % i, **r) if 'name' not in r else r for i, r in enumerate(readings)])
    return SimpleNamespace(objectTables={k: {r['name']: r for r in v} for k, v in t.items()})


rd = lambda t, *v, **k: [dict(test_ref=t, value=x, **k) for x in v]  # noqa: E731
card = lambda t, r=(), **k: P.test_card(manager(r, **k), test=t)  # noqa: E731
stand = lambda m, r=(): next(q for i in P.product_tests(manager(r))['items'] for q in i['metrics'] if q['metric'] == m)['stands']  # noqa: E731

check('every row fits its class; every test names a metric that is held; names unique', all(set(r) <= set(inspect.signature(getattr(basis, k).__init__).parameters) for k, v in S.TABLES.items() for r in v) and {
    t['metric_ref'] for t in S.SEED_TESTS} <= {m['name'] for m in S.SEED_METRICS} and all(len(v) == len({r['name'] for r in v}) for v in S.TABLES.values()))
check('every threshold test has a limit with its source, every measure and threshold is one or the other, every metric has a test', all(t['purpose'] in ('measure', 'threshold') for t in S.SEED_TESTS) and all(
    (m['least'] is not None or m['most'] is not None) and m['limit_basis'] for m in S.SEED_METRICS for t in S.SEED_TESTS if t['metric_ref'] == m['name'] and t['purpose'] == 'threshold') and {m['name'] for m in S.SEED_METRICS} == {
        t['metric_ref'] for t in S.SEED_TESTS})
check('nothing that breaks or loads a shelf is ready before one has been built', all(t['status'] in ('waiting', 'idea') and t['waits_for'] for t in S.SEED_TESTS if t['status'] != 'ready') and {t['name'] for t in S.SEED_TESTS if t[
    'status'] == 'ready'} == {'eit-panel-gap-trial', 'eit-panel-nut-trial'})
b = P.product_tests(manager())
check('with no readings nothing is proven: predicted only, or nothing', all(i['proven'] == 0 for i in b['items']) and {q['stands'] for i in b['items'] for q in i['metrics']} == {'predicted only', 'nothing'} and len(b['items']) == 3, b)
one = P.product_tests(manager(), item=S.PANEL, purpose='measure')['items'][0]
check('one product, only its measuring tests', all(t['purpose'] == 'measure' for q in one['metrics'] for t in q['tests']) and one['item'] == S.PANEL and one['tests'] > 3)
c = card('eit-panel-torque')
check('a threshold test asks its question with the limit, a measuring one asks for the value', c['question'] == 'Is the torque that breaks a screw at least 0.3 N m?' and card('eit-panel-hanging-bars')['question'].startswith('What is'), c['question'])
T5 = 'eit-panel-torque'
check('five of five above the limit passes, two of five passes so far, one below fails', card(T5, rd(T5, .41, .38, .44, .4, .39))['result']['verdict'] == 'passes' and card(T5, rd(T5, .41, .38))['result']['verdict'] == 'passes so far' and card(
    T5, rd(T5, .41, .38, .44, .4, .25))['result']['verdict'] == 'fails')
HB = 'eit-panel-hanging-bars'
h = card(HB, rd(HB, 5.0, 7.0, 9.0))['result']
check('a measure gives mean, spread and how it sits to the prediction, never pass or fail', h['verdict'] == 'measured' and (h['mean'], h['least'], h['most']) == (7.0, 5.0, 9.0) and abs(h['mean_over_predicted'] - 7 / 6) < 1e-9, h)
J = 'eit-panel-joint-hang'
check('a joint still holding when stopped passes if it was taken past the limit, stays open if not', card(J, rd(J, 20, 20, 20, stopped='yes'))['result']['verdict'] == 'passes' and card(J, rd(J, 3, 3, 3, stopped='yes'))['result']['verdict'] == 'open')
N = 'eit-panel-nut-trial'
check('a most-limit works the other way: 12 N to push a nut passes, 25 fails', card(N, rd(N, 12, 9, 14))['result']['verdict'] == 'passes' and card(N, rd(N, 12, 25, 14))['result']['verdict'] == 'fails')
check('a sample of the material is named as one and does not prove the product', stand('eim-panel-filament-life', rd(HB, 5, 7, 9)) == 'measured on a sample only' and stand('eim-panel-screw-torque', rd(T5, .4, .4, .4, .4, .4)) == 'checked')
fix = [dict(name='a', test_ref=T5, value=4.1), dict(name='b', test_ref=T5, value=.41, corrects='a')]
check('a wrong reading is corrected by another, not edited', card(T5, fix)['result']['values'] == [.41])
check('the bar\'s stiffness formula: F L^3 / (48 I d) for 0.5 kg over 82 mm on 10 x 4', abs(0.5 * 9.81 * 82 ** 3 / (48 * 10 * 4 ** 3 / 12) - 1056) < 1, 0.5 * 9.81 * 82 ** 3 / (48 * 10 * 4 ** 3 / 12))
check('refused: an unknown product, test or purpose; a threshold test on a metric without a limit', not any(r['ok'] for r in (P.product_tests(manager(), item='x'), P.product_tests(manager(), purpose='x'), card('x'), card(
    'eit-panel-drive-trial', tests=[dict(next(t for t in S.SEED_TESTS if t['name'] == 'eit-panel-drive-trial'), purpose='threshold')]))))
print('\n%d/%d checks passed' % (sum(_results), len(_results)))
sys.exit(0 if all(_results) else 1)
