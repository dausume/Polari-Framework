"""
@module experiment_optimization.custom.studies

Studies as data (arc std): the question, the approach, every try and what came of it as rows. Not an engine: a study runs any analysis by its name; design spaces and campaigns keep their own.

  study_run(...)       analysis study-run       the next tries of a study, few a call
  study_summary(...)   analysis study-summary   tries side by side, the best, the edge between passing and failing
  study_void(...)      analysis study-void      tries found wrong: kept, with the reason, no longer counted
"""
import datetime
import hashlib
import itertools
import json
import math
import time

from polariNoCode.analysis_calls import call_analysis, read_only

VERSION = 'std-1'


def _rows(manager, cls):
    return list(((getattr(manager, 'objectTables', None) or {}).get(cls) or {}).values())


def _g(r, k):
    return r.get(k) if isinstance(r, dict) else getattr(r, k, None)


def _j(r, k, empty):
    return json.loads(_g(r, k) or 'null') or empty


def _study(manager, name):
    return next((r for r in _rows(manager, 'Study') if _g(r, 'name') == name), None)


def _tries(manager, name):
    return [r for r in _rows(manager, 'StudyTry') if _g(r, 'study_ref') == name]


def at(answer, path):
    """what stands at a path of an answer, parts joined by dots, numbers count into lists; None when nothing does"""
    for part in str(path).split('.'):
        if isinstance(answer, dict):
            answer = answer.get(part)
        elif isinstance(answer, (list, tuple)) and part.lstrip('-').isdigit() and -len(answer) <= int(part) < len(answer):
            answer = answer[int(part)]
        else:
            return None
    return answer


def key_of(analysis, params):
    return hashlib.sha256(json.dumps([analysis, params], sort_keys=True, default=str).encode()).hexdigest()[:12]


def passed(rule, answer):
    if not rule:
        return True
    v = at(answer, rule['path'])
    if 'is' in rule:
        return v in rule['is']
    if not isinstance(v, (int, float)):
        return False
    return v >= rule.get('least', -math.inf) and v <= rule.get('most', math.inf)


def ahead(study, kind, tries):
    """(the inputs still to be tried, in order; label, params), or a word why none can be named. An edge search names one at a time: the next depends on the last"""
    fixed, analysis = _j(study, 'fixed_json', {}), _g(study, 'analysis_ref')
    done = {_g(t, 'inputs_key'): _g(t, 'status') for t in tries if not _g(t, 'void')}
    if kind == 'cases':
        wanted = [(c.get('label') or str(i + 1), dict(fixed, **c['params'])) for i, c in enumerate(_j(study, 'cases_json', []))]
    elif kind == 'grid':
        axes = _j(study, 'axes_json', [])
        wanted = [(', '.join('%s %s' % (a['param'], v) for a, v in zip(axes, vs)), dict(fixed, **{a['param']: v for a, v in zip(axes, vs)})) for vs in itertools.product(*(a['values'] for a in axes))] if axes else []
    elif kind == 'edge':
        axis = (_j(study, 'axes_json', []) or [None])[0]
        if not axis:
            return 'an edge search needs one axis'
        n = round((axis['high'] - axis['low']) / axis['step'])
        point = lambda i: axis['low'] + i * axis['step']                                # noqa: E731
        make = lambda i: ('%s %s' % (axis['param'], point(i)), dict(fixed, **{axis['param']: point(i)}))   # noqa: E731
        state = lambda i: done.get(key_of(analysis, make(i)[1]))                        # noqa: E731
        good, bad = 0, n
        for i in (0, n):
            if state(i) is None:
                return [make(i)]
            if state(i) == 'error':
                return 'the try at %s ended in an error: an edge is not found through errors' % point(i)
        if state(0) != 'passes' or state(n) == 'passes':
            return []
        while bad - good > 1:
            mid = (good + bad) // 2
            if state(mid) is None:
                return [make(mid)]
            if state(mid) == 'error':
                return 'the try at %s ended in an error: an edge is not found through errors' % point(mid)
            good, bad = (mid, bad) if state(mid) == 'passes' else (good, mid)
        return []
    else:
        return 'approach %r is not run here: its tries come from another engine or are entered' % kind
    return [(label, p) for label, p in wanted if key_of(analysis, p) not in done]


def study_run(manager=None, study='', most='', seconds=''):
    """analysis study-run"""
    st = _study(manager, study)
    if st is None:
        return dict(ok=False, error='no Study %r' % study)
    ap = next((r for r in _rows(manager, 'StudyApproach') if _g(r, 'name') == _g(st, 'approach_ref')), None)
    if ap is None:
        return dict(ok=False, error='the study names no StudyApproach held here')
    if not _g(st, 'analysis_ref'):
        return dict(ok=False, error='the study names no analysis: its tries come from elsewhere')
    from experiment_optimization.objects.experiment.StudyTry import StudyTry
    from polariApiServer.persist_debounce import schedule_persist
    budget, limit, t0, out = int(most or 1), float(seconds or 60), time.time(), []
    analysis, rule = _g(st, 'analysis_ref'), _j(st, 'passes_json', {})
    where = {_g(m, 'name'): _j(m, 'where_json', {}).get(analysis) for m in _rows(manager, 'StudyMeasure')}
    while len(out) < budget and (not out or time.time() - t0 < limit):
        todo = ahead(st, _g(ap, 'kind'), _tries(manager, study))
        if isinstance(todo, str):
            return dict(ok=False, error=todo, tried=out)
        if not todo:
            break
        label, params = todo[0]
        t, answer, error = time.time(), None, ''
        try:
            answer = call_analysis(manager, analysis, params)
        except Exception as e:                                                       # noqa: BLE001 - an attempt that breaks is a result of the study
            error = '%s: %s' % (type(e).__name__, e)
        if answer is not None and not error and (not isinstance(answer, dict) or answer.get('ok') is False):
            error = str((answer.get('error') or answer.get('refusal') or answer.get('why')) if isinstance(answer, dict) else answer)[:600] or 'refused'
        status = 'error' if error else 'passes' if passed(rule, answer) else 'fails'
        reasons = {'error': error} if error else {} if status == 'passes' else at(answer, _g(st, 'reason_path')) if _g(st, 'reason_path') else {}
        measures = {} if error else {m: at(answer, where[m]) for m in _j(st, 'measure_refs_json', []) if where.get(m)}
        key = key_of(analysis, params)
        again = sum(_g(x, 'inputs_key') == key for x in _tries(manager, study))
        StudyTry(manager=manager, name='try:%s:%s%s' % (study, key, '.%d' % (again + 1) if again else ''), study_ref=study, label=label, analysis_ref=analysis, params_json=json.dumps(params, sort_keys=True), inputs_key=key, status=status,
                 reasons_json=json.dumps(reasons, default=str), measures_json=json.dumps(measures, default=str), evidence='simulated', version=str(answer.get('version') or '') if isinstance(answer, dict) else '', seconds=round(time.time() - t, 2),
                 ran_at=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'), is_prior=False, provenance_id=VERSION)
        out.append(dict(label=label, status=status, measures=measures, reasons=reasons))
    left = ahead(st, _g(ap, 'kind'), _tries(manager, study))
    done = isinstance(left, list) and not left
    st.state = 'done' if done else 'running'
    schedule_persist(manager, reason='study-run')
    return dict(ok=True, version=VERSION, study=study, tried=out, done=done, known_left=None if _g(ap, 'kind') == 'edge' and not done else len(left) if isinstance(left, list) else None)


@read_only
def study_summary(manager=None, study=''):
    """analysis study-summary"""
    st = _study(manager, study)
    if st is None:
        return dict(ok=False, error='no Study %r' % study)
    T, M = _tries(manager, study), {_g(m, 'name'): m for m in _rows(manager, 'StudyMeasure')}
    live = [t for t in T if not _g(t, 'void')]
    rank = (_j(st, 'measure_refs_json', []) or [None])[0]
    better = _g(M[rank], 'better') if rank in M else ''
    good = [t for t in live if _g(t, 'status') == 'passes']
    valued = [(v, t) for v, t in ((_j(t, 'measures_json', {}).get(rank), t) for t in good) if isinstance(v, (int, float))]
    best = (max if better == 'more' else min)(valued, key=lambda x: x[0])[1] if valued and better else None
    edge = None
    axis = (_j(st, 'axes_json', []) or [{}])[0]
    if 'step' in axis:
        at_ = lambda s: [_j(t, 'params_json', {}).get(axis['param']) for t in live if _g(t, 'status') == s]   # noqa: E731
        ok, no = at_('passes'), at_('fails')
        if ok:
            edge = dict(param=axis['param'], passes_up_to=max(ok), fails_from=min(no) if no else None, open_above=not no, found=bool(no) and min(no) - max(ok) <= axis['step'] * 1.001)
    why, open_ = {}, []
    for t in live:
        if _g(t, 'status') == 'fails':
            r = _j(t, 'reasons_json', {})
            if isinstance(r, dict) and isinstance(r.get('reasons'), dict):                  # an analysis that says what decided: {reasons, proven, ...}
                if r.get('proven') is False:
                    open_.append(_g(t, 'label'))
                r = r['reasons']
            for x in (r if isinstance(r, (dict, list)) else [r]):
                n = r[x] if isinstance(r, dict) and isinstance(r[x], (int, float)) else 1
                why.setdefault(str(x), []).append(n)
    return dict(ok=True, version=VERSION, study=study, question=_g(st, 'question'), state=_g(st, 'state'), counts=dict(passes=len(good), fails=sum(_g(t, 'status') == 'fails' for t in live), errors=sum(_g(t, 'status') == 'error' for t in live), void=len(T) - len(live)),
                ranked_by=rank, best=_g(best, 'label') if best is not None else None, edge=edge, reasons={x: dict(tries=len(n), most=max(n)) for x, n in sorted(why.items(), key=lambda q: (-len(q[1]), -max(q[1])))},
                not_proven=open_, note='reasons are what the analysis gives for a failed try: what decided where it says so, else all that ruled out options on the way. not_proven: failed tries where options were left untried or a limit of the search itself was met',
                tries=[dict(label=_g(t, 'label'), status=_g(t, 'status'), measures=_j(t, 'measures_json', {}), void=_g(t, 'void_reason') if _g(t, 'void') else None) for t in T],
                findings=[_g(f, 'statement') for f in _rows(manager, 'StudyFinding') if _g(f, 'study_ref') == study and not _g(f, 'replaced_by_ref')])


def study_void(manager=None, study='', tries='', reason=''):
    """analysis study-void"""
    from polariApiServer.persist_debounce import schedule_persist
    if not str(reason or '').strip():
        return dict(ok=False, error='say why: a try is never set aside without a reason')
    want = {x.strip() for x in str(tries or '').split(',') if x.strip()}
    T = [t for t in _tries(manager, study) if not _g(t, 'void') and (not want or _g(t, 'name') in want or _g(t, 'label') in want)]
    if not T:
        return dict(ok=False, error='no such try of %r that still counts' % study)
    for t in T:
        t.void, t.void_reason = True, str(reason).strip()
    st = _study(manager, study)
    if st is not None and _g(st, 'analysis_ref'):
        st.state = 'open'
    schedule_persist(manager, reason='study-void')
    return dict(ok=True, void=[_g(t, 'name') for t in T], note='study-run tries the same inputs again')
