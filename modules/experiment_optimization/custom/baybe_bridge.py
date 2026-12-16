"""
@module experiment_optimization.custom.baybe_bridge

arc exo: an experiment campaign as rows, BayBE (Apache-2.0) as an OPTIONAL engine.

campaign_check (pure python, runs everywhere):
  the campaign's parameters, targets and measurements are valid - kinds and modes known, continuous low < high,
  categorical / discrete values given, a desirability objective has bounds on every target, every measurement names
  only known parameters / targets and lies inside the bounds (a measurement outside the search space is reported, not
  dropped silently) - and the measurements a measurement source yields:
    plant_composites.press-runs: one measurement per PlantCompositePressRun that has every mapped field: parameters
    from 'run:<field>' (the run row) or 'layup:feedstock' (the first ply's feedstock), targets from 'result:<prop>' (the
    mean of that run's PlantCompositeTestResult rows of that prop). A run missing a mapped field is listed, not used.
recommend (BayBE): the campaign built from the rows (SearchSpace from the parameters, SingleTargetObjective or
  DesirabilityObjective from the targets: MAX / MIN as normalized ramps over their bounds, MATCH as a triangular match
  over them), the valid measurements added, and the next batch recommended. Without BayBE (the Alpine image has no
  torch wheel) the result says the engine is not available: unknown, with the check still attached.
A recommendation is a suggestion of what to try, never a result: the verdict stays unknown.

Generated campaigns (task 2026-12-15, campaign.adapter set; custom/design_space): only role 'design' parameters reach
BayBE, and the search space is the campaign's FEASIBLE candidates (SearchSpace.from_dataframe over the gated
designs), never the unconstrained product of the parameter ranges; with no feasible candidate the recommend refuses
(run exo-design-campaign first). Condition / numeric parameters are corners and solver settings, not choices.
Measurements carry evidence (measured / simulated / derived): one model is fitted on ONE evidence class (default
measured) and the others are listed, never mixed in.
"""
from polariNoCode.analysis_calls import read_only

from experiment_optimization.objects.experiment._shared import (ENGINE, EVIDENCE, OBJECTIVES, PARAMETER_KINDS,
                                                                PARAMETER_ROLES, TARGET_MODES, loads)


def _g(r, k, d=''):
    return r.get(k, d) if isinstance(r, dict) else getattr(r, k, d)


def _f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _rows(manager, cls):
    t = (getattr(manager, 'objectTables', None) or {}).get(cls) or {}
    return list(t.values()) if isinstance(t, dict) else list(t)


def _of(manager, cls, campaign):
    return [r for r in _rows(manager, cls) if _g(r, 'campaign_ref') == campaign]


def engine_available():
    try:
        import baybe  # noqa: F401
        return True, getattr(baybe, '__version__', '')
    except Exception as e:                                   # ImportError, or torch failing to load
        return False, '%s: %s' % (type(e).__name__, e)


def _press_run_measurements(manager, params, targets, scope):
    """measurements from plant_composites press runs + test results (see the module doc)."""
    runs = _rows(manager, 'PlantCompositePressRun')
    results = _rows(manager, 'PlantCompositeTestResult')
    plies = _rows(manager, 'PlantCompositePly')
    out, skipped = [], []
    for run in runs:
        rn = _g(run, 'name')
        if scope and _g(run, 'layup_ref') != scope:
            continue
        pv, miss = {}, []
        for p in params:
            sf = _g(p, 'source_field')
            if sf.startswith('run:'):
                v = _f(_g(run, sf[4:], None))
                if v is None or v == 0.0:                    # 0 = not logged on these rows
                    miss.append(sf)
                else:
                    pv[_g(p, 'param')] = v
            elif sf == 'layup:feedstock':
                ps = sorted((x for x in plies if _g(x, 'layup_ref') == _g(run, 'layup_ref')), key=lambda x: _g(x, 'order', 0))
                fs = _g(ps[0], 'feedstock_ref') if ps else ''
                if fs:
                    pv[_g(p, 'param')] = fs
                else:
                    miss.append(sf)
            else:
                miss.append(sf or '(no source_field on %s)' % _g(p, 'param'))
        tv = {}
        for t in targets:
            sf = _g(t, 'source_field')
            vals = [_f(_g(r, 'value')) for r in results if sf.startswith('result:')
                    and _g(r, 'press_run_ref') == rn and _g(r, 'prop') == sf[7:]]
            vals = [v for v in vals if v is not None]
            if vals:
                tv[_g(t, 'target')] = sum(vals) / len(vals)
            else:
                miss.append(sf or '(no source_field on %s)' % _g(t, 'target'))
        if miss:
            skipped.append(dict(run=rn, missing=miss))
        else:
            out.append(dict(source=rn, params=pv, targets=tv))
    return out, skipped


def _gather(manager, campaign):
    C = next((r for r in _rows(manager, 'ExperimentCampaign') if _g(r, 'name') == campaign), None)
    if C is None:
        return None, 'no ExperimentCampaign %r' % campaign
    params = sorted(_of(manager, 'ExperimentParameter', campaign), key=lambda r: _g(r, 'order', 0))
    targets = _of(manager, 'ExperimentTarget', campaign)
    return dict(C=C, params=params, targets=targets), ''


@read_only
def campaign_check(manager=None, campaign=''):
    """The campaign's rows checked and its measurements gathered (no engine needed)."""
    g, why = _gather(manager, campaign)
    if g is None:
        return dict(ok=False, verdict='unknown', error=why)
    C, params, targets = g['C'], g['params'], g['targets']
    problems = []
    obj = _g(C, 'objective') or 'single'
    if obj not in OBJECTIVES:
        problems.append('objective %r not in %s' % (obj, OBJECTIVES))
    if not params:
        problems.append('no parameters')
    if not targets:
        problems.append('no targets')
    if obj == 'single' and len(targets) > 1:
        problems.append('a single objective takes one target (%d given): use desirability' % len(targets))
    space = {}
    for p in params:
        k, n = _g(p, 'kind'), _g(p, 'param')
        role = _g(p, 'role', 'design') or 'design'
        if role not in PARAMETER_ROLES:
            problems.append('%s: role %r not in %s' % (n, role, PARAMETER_ROLES))
        if k not in PARAMETER_KINDS:
            problems.append('%s: kind %r not in %s' % (n, k, PARAMETER_KINDS))
        elif k == 'numerical-continuous':
            lo, hi = _f(_g(p, 'low')), _f(_g(p, 'high'))
            if lo is None or hi is None or not lo < hi:
                problems.append('%s: continuous bounds need low < high (%s, %s)' % (n, lo, hi))
            space[n] = ('range', lo, hi)
        else:
            vals = loads(_g(p, 'values_json'), [])
            if len(vals) < 2:
                problems.append('%s: a %s parameter needs at least two values' % (n, k))
            space[n] = ('set', vals)
    for t in targets:
        m, n = _g(t, 'mode'), _g(t, 'target')
        lo, hi = _f(_g(t, 'low')), _f(_g(t, 'high'))
        if m not in TARGET_MODES:
            problems.append('%s: mode %r not in %s' % (n, m, TARGET_MODES))
        if (obj == 'desirability' or m == 'MATCH') and not (lo is not None and hi is not None and lo < hi):
            problems.append('%s: %s needs bounds low < high' % (n, 'MATCH' if m == 'MATCH' else 'desirability'))
    meas, skipped = [], []
    for r in _of(manager, 'ExperimentMeasurement', campaign):
        ev = _g(r, 'evidence', 'measured') or 'measured'
        if ev not in EVIDENCE:
            problems.append('%s: evidence %r not in %s' % (_g(r, 'name'), ev, EVIDENCE))
        meas.append(dict(source=_g(r, 'name'), params=loads(_g(r, 'params_json'), {}),
                         targets=loads(_g(r, 'targets_json'), {}), evidence=ev))
    src = _g(C, 'measurement_source')
    if src == 'plant_composites.press-runs':
        m2, skipped = _press_run_measurements(manager, params, targets, _g(C, 'scope_ref'))
        meas += [dict(m, evidence='measured') for m in m2]
    elif src:
        problems.append('unknown measurement_source %r' % src)
    pnames, tnames = set(space), {_g(t, 'target') for t in targets}
    # a measurement must state every DESIGN parameter; condition / numeric ones it may state (the corner it ran at)
    need = {_g(p, 'param') for p in params if (_g(p, 'role', 'design') or 'design') == 'design'}
    valid, outside = [], []
    for m in meas:
        bad = [k for k in m['params'] if k not in pnames] + [k for k in m['targets'] if k not in tnames]
        gone = [k for k in need if k not in m['params']] + [k for k in tnames if k not in m['targets']]
        out = []
        for k, v in m['params'].items():
            s = space.get(k)
            if s and s[0] == 'range' and _f(v) is None:
                out.append('%s = %r is not a number' % (k, v))      # a text value is reported, not a TypeError
            elif s and s[0] == 'range' and None not in s[1:] and not s[1] <= _f(v) <= s[2]:
                out.append('%s = %s outside [%s, %s]' % (k, v, s[1], s[2]))
            if s and s[0] == 'set' and v not in s[1]:
                out.append('%s = %r not one of the values' % (k, v))
        if bad or gone or out:
            outside.append(dict(source=m['source'], unknown=bad, missing=gone, outside=out))
        else:
            valid.append(m)
    return dict(ok=not problems, campaign=campaign, objective=obj, problems=problems,
                adapter=_g(C, 'adapter', ''),
                parameters=[dict(param=_g(p, 'param'), kind=_g(p, 'kind'), role=_g(p, 'role', 'design') or 'design', low=_f(_g(p, 'low')), high=_f(_g(p, 'high')),
                                 values=loads(_g(p, 'values_json'), []), unit=_g(p, 'unit'),
                                 bounds_basis=_g(p, 'bounds_basis')) for p in params],
                targets=[dict(target=_g(t, 'target'), mode=_g(t, 'mode'), low=_f(_g(t, 'low')), high=_f(_g(t, 'high')),
                              weight=_f(_g(t, 'weight')), unit=_g(t, 'unit')) for t in targets],
                measurements=valid, measurements_not_used=outside, source_runs_skipped=skipped,
                verdict='fails' if problems else 'passes',
                note='passes = the campaign rows are consistent; it says nothing about the experiments themselves')


def _target(t, obj):
    from baybe.targets import NumericalTarget
    n, m = _g(t, 'target'), _g(t, 'mode')
    lo, hi = _f(_g(t, 'low')), _f(_g(t, 'high'))
    if m == 'MATCH':
        return NumericalTarget.match_triangular(n, cutoffs=(lo, hi))
    if obj == 'desirability':
        return NumericalTarget.normalized_ramp(n, cutoffs=(lo, hi), descending=(m == 'MIN'))
    return NumericalTarget(n, minimize=(m == 'MIN'))


@read_only
def recommend(manager=None, campaign='', batch_size=None, random_seed=None, evidence='measured'):
    """The next batch of experiments for a campaign (BayBE; optional engine)."""
    chk = campaign_check(manager, campaign)
    if not chk.get('ok'):
        return dict(ok=False, verdict='unknown', campaign=campaign, error=chk.get('error') or 'campaign rows invalid',
                    check=chk)
    evidence = evidence or 'measured'
    used = [m for m in chk['measurements'] if m.get('evidence', 'measured') == evidence]
    other = [m['source'] for m in chk['measurements'] if m.get('evidence', 'measured') != evidence]
    chk = dict(chk, measurements=used, measurements_other_evidence=other, evidence_used=evidence)
    feasible = None
    if chk.get('adapter'):
        from experiment_optimization.custom.design_space import feasible_designs
        feasible = feasible_designs(manager, campaign)
        if not feasible:
            return dict(ok=False, verdict='unknown', campaign=campaign, check=chk,
                        error='a generated campaign recommends only among FEASIBLE candidates and it has none: run '
                              'exo-design-campaign first (no unconstrained product is searched)')
    ok, ver = engine_available()
    if not ok:
        return dict(ok=False, available=False, engine=ENGINE, verdict='unknown', campaign=campaign, check=chk,
                    reason='the BayBE engine is not installed here (%s). It is an optional local engine: it needs '
                           'torch, which has no wheel for the Alpine image; run this where baybe is installed. (The tensormath '
                           'torch worker, TORCH_ENGINES_URL, does not serve BayBE.)' % ver)
    import pandas as pd
    from baybe import Campaign
    from baybe.objectives import DesirabilityObjective, SingleTargetObjective
    from baybe.parameters import CategoricalParameter, NumericalContinuousParameter, NumericalDiscreteParameter
    from baybe.searchspace import SearchSpace
    g, _why = _gather(manager, campaign)
    ps = []
    design_params = [p for p in g['params'] if (_g(p, 'role', 'design') or 'design') == 'design']
    if feasible is not None:
        # discrete over the feasible candidates: each parameter takes only the values feasible builds use
        for p in design_params:
            n, k = _g(p, 'param'), _g(p, 'kind')
            vals = sorted({d[n] for d in feasible if n in d}, key=str)
            if k == 'categorical' or any(not isinstance(v, (int, float)) for v in vals):
                ps.append(CategoricalParameter(n, values=tuple(str(v) for v in vals)))
            else:
                ps.append(NumericalDiscreteParameter(n, values=tuple(float(v) for v in vals)))
    for p in (design_params if feasible is None else ()):
        k, n = _g(p, 'kind'), _g(p, 'param')
        if k == 'numerical-continuous':
            ps.append(NumericalContinuousParameter(n, bounds=(_f(_g(p, 'low')), _f(_g(p, 'high')))))
        elif k == 'numerical-discrete':
            ps.append(NumericalDiscreteParameter(n, values=tuple(float(v) for v in loads(_g(p, 'values_json'), []))))
        else:
            ps.append(CategoricalParameter(n, values=tuple(str(v) for v in loads(_g(p, 'values_json'), []))))
    obj = chk['objective']
    ts = [_target(t, obj) for t in g['targets']]
    objective = SingleTargetObjective(ts[0]) if obj == 'single' else \
        DesirabilityObjective(ts, weights=[_f(_g(t, 'weight')) or 1.0 for t in g['targets']])
    if random_seed not in (None, ''):
        from baybe.utils.random import set_random_seed
        set_random_seed(int(random_seed))
    if feasible is not None:
        names = [_g(p, 'param') for p in design_params]
        df_space = pd.DataFrame([{n: (str(d[n]) if isinstance(ps[i], CategoricalParameter) else float(d[n]))
                                  for i, n in enumerate(names)} for d in feasible]).drop_duplicates()
        space = SearchSpace.from_dataframe(df_space, parameters=ps)
    else:
        space = SearchSpace.from_product(ps)
    camp = Campaign(searchspace=space, objective=objective)
    dn = {_g(p, 'param') for p in design_params}
    if chk['measurements']:
        camp.add_measurements(pd.DataFrame([dict({k: v for k, v in m['params'].items() if k in dn}, **m['targets'])
                                            for m in chk['measurements']]))
    n = int(_f(batch_size) or _f(_g(g['C'], 'batch_size')) or 1)
    df = camp.recommend(batch_size=n)
    recs = [{k: (v.item() if hasattr(v, 'item') else v) for k, v in row.items()} for row in df.to_dict('records')]
    return dict(ok=True, available=True, engine=ENGINE, engine_version=ver, campaign=campaign, batch_size=n,
                search_space='feasible candidates (%d)' % len(feasible) if feasible is not None
                else 'product of the design parameters',
                measurements_used=len(chk['measurements']), recommendations=recs,
                phase='initial (no measurements: space-filling start)' if not chk['measurements'] else
                      'model-based (Gaussian process on %d measurements)' % len(chk['measurements']),
                verdict='unknown', check=chk,
                note='a recommendation is what to try next, never a result')
