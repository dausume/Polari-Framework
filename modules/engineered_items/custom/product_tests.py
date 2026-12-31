"""
@module engineered_items.custom.product_tests

Tests of a particular product, by its metrics (Dustin 2026-12-30). Two kinds of question are kept apart:

  measure     what is the value? The answer is the figures and their spread, set beside the prediction
  threshold   is the limit kept? The answer is passes or fails, piece by piece

A metric stands as `measured`, `checked`, `failed`, `predicted only` or `nothing`. A prediction never counts as a test, and a test on a sample of the material is named as
one. Pieces that had not given way when the test was stopped count only as far as they were taken.
"""
import json

from polariNoCode.analysis_calls import read_only


def _g(r, k, d=None):
    v = r.get(k, d) if isinstance(r, dict) else getattr(r, k, d)
    return d if v is None else v


def _j(v, d):
    if isinstance(v, str):
        try:
            return json.loads(v) if v.strip() else d
        except ValueError:
            return d
    return v if v is not None else d


def _rows(manager, cls):
    t = ((getattr(manager, 'objectTables', None) or {}).get(cls) or {}) if manager is not None else {}
    if t:
        return list(t.values())
    from engineered_items import product_tests_seed as S
    return list(S.TABLES.get(cls, []))


def _num(v):
    if v is None or isinstance(v, bool) or v == '':
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def limits(m):
    return _num(_g(m, 'least')), _num(_g(m, 'most'))


def piece(v, lo, hi):
    """one piece against the limits: passes | fails | open (stopped before the limit was reached)"""
    x, stopped = _num(v['value']), v['stopped']
    if x is None:
        return None, 'open'
    if hi is not None and x > hi:
        return x, 'fails'
    if lo is not None and x < lo:
        return x, 'open' if stopped else 'fails'
    return x, 'open' if stopped and hi is not None else 'passes'


def judge(test, metric, results):
    """what the results of one test say"""
    lo, hi = limits(metric)
    gone = {_g(r, 'corrects') for r in results if _g(r, 'corrects')}
    seen = [piece(dict(value=_g(r, 'value'), stopped=str(_g(r, 'stopped', '')).lower() in ('yes', 'true', '1')), lo, hi) + (_g(r, 'name'),) for r in results if _g(r, 'name') not in gone]
    vals = [x for x, _s, _n in seen if x is not None]
    want = int(_num(_g(test, 'pieces')) or 1)
    out = dict(pieces_done=len(vals), pieces_wanted=want)
    if not vals:
        return dict(out, verdict='not done')
    out.update(least=min(vals), most=max(vals), mean=sum(vals) / len(vals), values=vals)
    p = _num(_g(metric, 'predicted'))
    if p:
        out['mean_over_predicted'] = out['mean'] / p
    if _g(test, 'purpose') == 'measure':
        return dict(out, verdict='measured' if len(vals) >= want else 'measured in part')
    if lo is None and hi is None:
        return dict(out, verdict='no limit stated')
    bad = [n for _x, s, n in seen if s == 'fails']
    good = sum(1 for _x, s, _n in seen if s == 'passes')
    return dict(out, verdict='fails' if bad else 'passes' if good >= want else 'passes so far' if good else 'open', failed_in=bad, passed=good)


def standing(purposes):
    """of a metric, from its tests' verdicts [(verdict, done_on)]"""
    v = [a for a, _b in purposes]
    whole = lambda a: any(x == a and on != 'sample' for x, on in purposes)  # noqa: E731
    if 'fails' in v:
        return 'failed'
    if 'passes' in v:
        return 'checked' if whole('passes') else 'checked on a sample only'
    if 'measured' in v:
        return 'measured' if whole('measured') else 'measured on a sample only'
    return 'being tested' if any(a in ('passes so far', 'measured in part', 'open') for a in v) else ''


@read_only
def product_tests(manager=None, item='', purpose='', status='', **_):
    """analysis eit-product-tests"""
    M = [m for m in _rows(manager, 'EngineeredItemMetric')]
    names = sorted({_g(m, 'item_ref') for m in M})
    if item and item not in names:
        return dict(ok=False, error='no metric is held for %r; for: %s' % (item, ', '.join(names)))
    if purpose not in ('', None, 'measure', 'threshold'):
        return dict(ok=False, error='a test measures a value or checks a threshold, not %r' % purpose)
    items = {_g(i, 'name'): i for i in _rows(manager, 'EngineeredItem')}
    R = _rows(manager, 'EngineeredItemTestReading')
    out = []
    for n in ([item] if item else names):
        metrics = []
        for m in [x for x in M if _g(x, 'item_ref') == n]:
            lo, hi = limits(m)
            p = _num(_g(m, 'predicted'))
            tests, stand = [], []
            for t in sorted([x for x in _rows(manager, 'EngineeredItemTest') if _g(x, 'metric_ref') == _g(m, 'name')], key=lambda x: _g(x, 'order', 0)):
                j = judge(t, m, [r for r in R if _g(r, 'test_ref') == _g(t, 'name')])
                stand.append((j['verdict'], _g(t, 'done_on')))
                if (purpose and _g(t, 'purpose') != purpose) or (status and _g(t, 'status') != status):
                    continue
                tests.append(dict(test=_g(t, 'name'), display_name=_g(t, 'display_name'), purpose=_g(t, 'purpose'), done_on=_g(t, 'done_on'), status=_g(t, 'status'), waits_for=_g(t, 'waits_for', ''), breaks_it=_g(t, 'breaks_it', ''), result=j))
            if (purpose or status) and not tests:
                continue
            asked = lo if lo is not None else hi
            room = None if p is None or not asked else p / lo if lo is not None else hi / p if p else None
            metrics.append(dict(metric=_g(m, 'name'), display_name=_g(m, 'display_name'), aspect=_g(m, 'aspect'), means=_g(m, 'means'), unit=_g(m, 'unit'), least=lo, most=hi, limit_basis=_g(m, 'limit_basis', ''), predicted=p,
                                predicted_basis=_g(m, 'predicted_basis', ''), predicted_over_limit=room, stands=standing(stand) or ('predicted only' if p is not None else 'nothing'), tests=tests))
        out.append(dict(item=n, display_name=_g(items.get(n), 'display_name', n) if items.get(n) is not None else n, metrics=metrics, tests=sum(len(q['tests']) for q in metrics),
                        proven=sum(q['stands'] in ('checked', 'measured') for q in metrics), open=[q['metric'] for q in metrics if q['stands'] not in ('checked', 'measured')]))
    return dict(ok=True, items=out, rule='a prediction is not a test; a sample of the material speaks for the product only as far as speaks_for says')


@read_only
def test_card(manager=None, test='', **_):
    """analysis eit-test-card: one test, ready to be done"""
    t = next((x for x in _rows(manager, 'EngineeredItemTest') if _g(x, 'name') == test), None)
    if t is None:
        return dict(ok=False, error='no EngineeredItemTest %r' % test)
    m = next((x for x in _rows(manager, 'EngineeredItemMetric') if _g(x, 'name') == _g(t, 'metric_ref')), None)
    if m is None:
        return dict(ok=False, error='%s names no metric that is held' % test)
    lo, hi = limits(m)
    if _g(t, 'purpose') == 'threshold' and lo is None and hi is None:
        return dict(ok=False, error='%s checks a limit, but %s states none' % (test, _g(m, 'name')))
    ask = 'What is the %s?' % _g(m, 'display_name').lower() if _g(t, 'purpose') == 'measure' else 'Is the %s %s?' % (_g(m, 'display_name').lower(), ' and '.join(
        x for x in ('at least %g %s' % (lo, _g(m, 'unit')) if lo is not None else '', 'at most %g %s' % (hi, _g(m, 'unit')) if hi is not None else '') if x))
    return dict(ok=True, test=test, product=_g(m, 'item_ref'), question=ask, metric=_g(m, 'name'), purpose=_g(t, 'purpose'), done_on=_g(t, 'done_on'), speaks_for=_g(t, 'speaks_for', ''), procedure=_g(t, 'procedure'), pieces=_g(t, 'pieces'),
                takes=_g(t, 'takes', ''), needs=_j(_g(t, 'needs_json'), []), breaks_it=_g(t, 'breaks_it', ''), danger=_g(t, 'danger', ''), expected=_num(_g(m, 'predicted')), expected_basis=_g(m, 'predicted_basis', ''),
                replaces=_g(t, 'replaces', ''), status=_g(t, 'status'), waits_for=_g(t, 'waits_for', ''), write_down='one reading for each piece, in %s; if a piece has not given way when you stop, the figure reached and stopped = yes' % _g(m, 'unit'),
                result=judge(t, m, [r for r in _rows(manager, 'EngineeredItemTestReading') if _g(r, 'test_ref') == test]))
