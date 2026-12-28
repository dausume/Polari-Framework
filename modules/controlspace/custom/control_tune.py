"""
@module controlspace.custom.control_tune

cs-8 (CONTROL_SPACE_PLAN): TUNING. Numbers of a design (a PID's gains, a gain block's k, a limit) are searched against
a control-plant by the step metrics, and EVERY candidate is kept with what it did: one that misses its limits, or diverges,
is a result like any other. The table of candidates is the map of which settings work (Dustin: a failed design is a
successful run; analysis systems and the AI build intuition from the simulations).

Nothing is assumed:
  search      which numbers, and the values to try for each, are STATED: {"<node>.<param>": axis}. A node inside a
              component is named by its path (`vel/vpi.kp`). An axis is {"values": [...]} or {"lo", "hi", "steps"}
              with "scale": "linear" or "log" (stated, no default).
  objective   which measured value is made small among the candidates that meet the limits: one of OBJECTIVES.
  limits      the requirements (the step trial's own: overshoot_max, settling_s_max, rise_s_max,
              steady_state_error_max) and `drive_max` (the largest size of the actuator output seen).

The same grid searches the WEIGHTS of an LQR design (weight_axes, control_analyses.lqr_tune): r and the entries of a
diagonal q, each candidate a gain row solved for and tried on the control-plant's linear model.

The search is the full grid, every combination, up to CANDIDATES_MAX: nothing is skipped by a heuristic, so the map
has no holes. The design's rows are NOT changed by a search; `apply` (control_analyses.tune_apply) does that, from a
kept run, and raises the design's revision.

Pure: design specs in, a table out.
"""
import itertools
import math

from controlspace.custom import control_sim as CS

CANDIDATES_MAX = 2000
OBJECTIVES = ('rise_s', 'settling_s', 'overshoot', 'steady_state_error', 'iae', 'peak_drive')
LIMITS = ('overshoot_max', 'settling_s_max', 'rise_s_max', 'steady_state_error_max', 'drive_max')
SCALES = ('linear', 'log')


def _num(what, v):
    if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v):
        raise ValueError('%s: %r is not a finite number' % (what, v))
    return float(v)


def axis(key, spec):
    """One axis of the search -> its values, in the order tried."""
    if not isinstance(spec, dict):
        raise ValueError('search %s: state {"values": [...]} or {"lo", "hi", "steps", "scale"}' % key)
    if 'values' in spec:
        extra = sorted(set(spec) - {'values'})
        if extra or not isinstance(spec['values'], list) or not spec['values']:
            raise ValueError('search %s: "values" is a list of numbers and stands alone' % key)
        vals = [_num('search %s' % key, v) for v in spec['values']]
        if len(set(vals)) != len(vals):
            raise ValueError('search %s: a value is listed twice' % key)
        return vals
    missing = [k for k in ('lo', 'hi', 'steps', 'scale') if spec.get(k) is None]
    extra = sorted(set(spec) - {'lo', 'hi', 'steps', 'scale'})
    if missing or extra:
        raise ValueError('search %s: a range states lo, hi, steps and scale (%s)%s%s'
                         % (key, ' or '.join(SCALES), '; missing ' + ', '.join(missing) if missing else '',
                            '; not used: ' + ', '.join(extra) if extra else ''))
    lo, hi, n = _num('search %s lo' % key, spec['lo']), _num('search %s hi' % key, spec['hi']), spec['steps']
    if isinstance(n, bool) or not isinstance(n, int) or n < 2:
        raise ValueError('search %s: steps is a whole number, 2 or more (both ends are tried)' % key)
    if not lo < hi:
        raise ValueError('search %s: lo must be below hi' % key)
    if spec['scale'] not in SCALES:
        raise ValueError('search %s: scale is %s' % (key, ' or '.join(SCALES)))
    if spec['scale'] == 'log':
        if lo <= 0:
            raise ValueError('search %s: a log scale needs lo above 0' % key)
        return [lo * (hi / lo) ** (i / (n - 1.0)) for i in range(n)]
    return [lo + (hi - lo) * i / (n - 1.0) for i in range(n)]


def targets(design, search):
    """The stated search, checked against the design -> [(key, node, param, [values])]."""
    if not isinstance(search, dict) or not search:
        raise ValueError('state the search: {"<node>.<param>": {"values": [...]} or {"lo", "hi", "steps", "scale"}}; '
                         'a node inside a component is named <component>/<node>')
    out, total = [], 1
    for key in sorted(search):
        node, dot, param = str(key).rpartition('.')
        if not dot or node not in design['specs']:
            raise ValueError("search '%s': name a node of this design and one of its numbers, <node>.<param> "
                             '(its nodes: %s)' % (key, ', '.join(sorted(design['specs']))))
        params = design['specs'][node]['params']
        if param not in params or isinstance(params[param], bool) or not isinstance(params[param], (int, float)):
            raise ValueError("search '%s': node '%s' (%s) has no number '%s'; its numbers are %s"
                             % (key, node, design['specs'][node]['kind'], param,
                                ', '.join(sorted(k for k, v in params.items()
                                                 if isinstance(v, (int, float)) and not isinstance(v, bool))) or 'none'))
        vals = axis(key, search[key])
        total *= len(vals)
        out.append((key, node, param, vals))
    if total > CANDIDATES_MAX:
        raise ValueError('the search is %d candidates; at most %d are tried in one search (every combination is run, '
                         'none skipped): narrow an axis or search in two passes' % (total, CANDIDATES_MAX))
    return out


def with_params(design, assignment):
    """The design with some node numbers replaced: {(node, param): value}. The original is not touched."""
    specs = dict(design['specs'])
    for (node, param), value in assignment.items():
        specs[node] = dict(specs[node], params=dict(specs[node]['params'], **{param: value}))
    for node in {n for n, _p in assignment}:               # a candidate is a design: the same checks as any other
        CS.check_params(node, specs[node]['kind'], specs[node]['params'], len(specs[node]['inputs']))
    return dict(design, specs=specs)


def measure(design, control_plant, sp, y, act, more, setpoint, t_end):
    """One candidate against a fresh control-plant -> (metrics or None, why it has none)."""
    try:
        trace = CS.closed_loop(CS.Controller(design), control_plant, setpoint, t_end, sp, y, act, measurements=more)
    except (ValueError, OverflowError, ZeroDivisionError) as exc:
        return None, str(exc)
    ys = [p['y'] for p in trace]
    us = [p['u'] for p in trace[:-1]]
    if not all(math.isfinite(v) for v in ys + us):
        return None, 'the response is not finite'
    m = CS.step_metrics(trace)
    dt = trace[1]['t'] - trace[0]['t']
    m['iae'] = sum(abs(p['r'] - p['y']) for p in trace[:-1]) * dt
    m['peak_drive'] = max(abs(u) for u in us)
    m['steady_state_error'] = abs(m['steady_state_error'])
    return m, ''


def margins_of(metrics, limits):
    """limit minus measured, for each stated limit; a value that never happened (None) misses its limit."""
    measured = dict(overshoot_max=metrics['overshoot'], settling_s_max=metrics['settling_s'], rise_s_max=metrics['rise_s'],
                    steady_state_error_max=metrics['steady_state_error'], drive_max=metrics['peak_drive'])
    return {k: (None if measured[k] is None else bound - measured[k]) for k, bound in limits.items()}


def search(design, make_plant, sp, y, act, more, setpoint, t_end, search_spec, objective, limits):
    """Every combination of a design's stated numbers, run against a control-plant. -> judge()'s table."""
    axes = targets(design, search_spec)

    def one(params):
        try:
            cand = with_params(design, {(a[1], a[2]): params[a[0]] for a in axes})
        except ValueError as exc:
            return None, 'not a valid design: %s' % exc, 'refused'
        return measure(cand, make_plant(), sp, y, act, more, setpoint, t_end)
    return judge(axes, one, objective, limits)


def weight_axes(q, r, search_spec):
    """The search over LQR weights, checked: keys `r` and `q[i]` (the i-th entry of a diagonal q, counted from 0).
    -> [(key, 'q' | 'r', index or None, [values])]"""
    if not isinstance(q, list) or not q or any(isinstance(v, list) for v in q):
        raise ValueError('to search weights state q as its diagonal, a list with one number per state')
    if not isinstance(search_spec, dict) or not search_spec:
        raise ValueError('state the search: {"r": axis, "q[0]": axis, ...}; an axis is {"values": [...]} or '
                         '{"lo", "hi", "steps", "scale"}')
    out, total = [], 1
    for key in sorted(search_spec):
        if key == 'r':
            which, ix = 'r', None
        elif key.startswith('q[') and key.endswith(']') and key[2:-1].isdigit() and int(key[2:-1]) < len(q):
            which, ix = 'q', int(key[2:-1])
        else:
            raise ValueError("search '%s': the weights are r and q[0]..q[%d]" % (key, len(q) - 1))
        vals = axis(key, search_spec[key])
        total *= len(vals)
        out.append((key, which, ix, vals))
    if total > CANDIDATES_MAX:
        raise ValueError('the search is %d candidates; at most %d are tried in one search' % (total, CANDIDATES_MAX))
    return out


def judge(axes, run_one, objective, limits):
    """The grid over `axes` (each (key, ..., ..., values)), every combination run by run_one({key: value}) ->
    (metrics or None, why). -> dict(axes, candidates, best, nearest_miss, counts, map).
    candidates: [dict(n, params {key: value}, verdict 'met' | 'missed' | 'diverged' | 'refused' (not a valid design)
    | '' (no limit stated), metrics,
    margins, why)]. best: the candidate with the smallest objective among those that meet the limits (all that ran,
    when no limit is stated) AND have a measured objective; None when none does (`no_best` says why).
    nearest_miss: when none met the limits, the candidate whose worst miss is smallest as a fraction of its limit
    (a limit of 0 has no fraction: its miss counts as it is)."""
    if objective not in OBJECTIVES:
        raise ValueError('state the objective, the measured value to make small: one of %s' % ', '.join(OBJECTIVES))
    limits = dict(limits or {})
    unknown = sorted(set(limits) - set(LIMITS))
    if unknown:
        raise ValueError('unknown limit(s) %s; the limits are %s' % (', '.join(unknown), ', '.join(LIMITS)))
    limits = {k: _num(k, v) for k, v in limits.items()}
    cands = []
    for n, combo in enumerate(itertools.product(*[a[3] for a in axes]), 1):
        params = {a[0]: v for a, v in zip(axes, combo)}
        got = run_one(params)
        m, why = got[0], got[1]
        c = dict(n=n, params=params, metrics=m, margins={}, why=why)
        if m is None:
            c['verdict'] = got[2] if len(got) > 2 else 'diverged'
        else:
            c['margins'] = margins_of(m, limits)
            c['verdict'] = '' if not limits else 'met' if all(v is not None and v >= 0 for v in c['margins'].values()) else 'missed'
        cands.append(c)
    ok = [c for c in cands if c['verdict'] in ('met', '') and c['metrics'] is not None and c['metrics'][objective] is not None]
    best = min(ok, key=lambda c: (c['metrics'][objective], c['n'])) if ok else None

    def worst(c):
        return max((float('inf') if v is None else max(0.0, -v) / abs(limits[k]) if limits[k] else max(0.0, -v))
                   for k, v in c['margins'].items())
    missed = [c for c in cands if c['verdict'] == 'missed']
    nearest = min(missed, key=lambda c: (worst(c), c['n'])) if best is None and missed else None
    grid = {}
    for key, _node, _param, vals in axes:
        grid[key] = []
        for v in vals:
            here = [c for c in cands if c['params'][key] == v]
            good = [c['metrics'][objective] for c in here if c in ok]
            grid[key].append(dict(value=v, tried=len(here), met=sum(1 for c in here if c['verdict'] in ('met', '')),
                                  diverged=sum(1 for c in here if c['verdict'] == 'diverged'),
                                  best_objective=min(good) if good else None))
    counts = {v: sum(1 for c in cands if c['verdict'] == v) for v in ('met', 'missed', 'diverged', 'refused', '')}
    unranked = sum(1 for c in cands if c['verdict'] in ('met', '') and c['metrics'] is not None and c['metrics'][objective] is None)
    no_best = ''
    if best is None:
        no_best = ('%d candidate(s) met the limits but none has a measured %s (it never happened within t_end), so none '
                   'can be called best' % (unranked, objective)) if unranked else \
            'no candidate met the limits' if limits else 'no candidate ran'
    return dict(axes=[dict(key=a[0], node=a[1], param=a[2], values=a[3]) for a in axes], candidates=cands,
                best=best, nearest_miss=nearest, counts=dict(tried=len(cands), met=counts['met'], missed=counts['missed'],
                                                             diverged=counts['diverged'], refused=counts['refused'],
                                                             not_judged=counts[''], unranked=unranked), no_best=no_best,
                map=grid, objective=objective, limits=limits)
