"""
@module materialsScience.coupled_models

mpe-6 (MULTIPHYSICS_ENGINE_PLAN.md §2.6 two-way iterated coupling, D-mpe-4): run two or more studies in turn,
passing named results of one into named inputs of the next, until the monitored values stop changing (a fixed-point
or Picard iteration), and report the whole iteration history.

Spec (the `coupledModels` stage entry carries it; `run_coupled` takes it directly):
    {"models": ["wire-current", "wire-heat"],            run order within one sweep
     "transfers": [
        {"from": "wire-current", "result": "jouleW",       a key (dotted for nested) of the source's result
         "to": "wire-heat", "input": "sources",            an ENGINE INPUT key of the target (the resolved study input)
         "transform": {"kind": "scale", "factor": 1.2732e5},
         "template": [{"r0": 0, "z0": 0, "r1": 0.001, "z1": 0.1, "q_W_m3": "$value"}]},   optional: "$value" is
                                                                                            replaced by the value
        {"from": "wire-heat", "result": "TMeanK", "to": "wire-current", "input": "sigma",
         "transform": {"kind": "sigma_of_T", "sigma0": 5.96e7, "alpha": 0.00393, "T0": 293.15}}],
     "converge": {"on": [{"model": "wire-heat", "result": "TMeanK", "abs_tol": 1e-3}],
                  "max_iterations": 40, "relaxation": 1.0}}

Transforms are a FIXED list (no expression evaluation): identity; scale (a x + b); sigma_of_T (sigma0 / (1 + alpha
(T - T0)), the linear-resistivity metal: rho = rho0 (1 + alpha dT) — refuses when 1 + alpha dT <= 0, where the linear
law has left its range); rho_of_T (rho0 (1 + alpha (T - T0))).

The studies are prepared once (model_execution.prepare_model: resolver, validation, capability, inputs) and their
rows are never mutated during the iteration; only the converged sweep is persisted on each row (and leaves field
results), with `__coupled` {stage, converged, iterations} in its last result so a stage gate can read it.

Convergence and its absence are both answers. A fixed point x = g(x) iterated from x0 converges when |g'| < 1 near
the answer; for self-heating, g'(dT) = alpha P0 Rth, and alpha P0 Rth >= 1 is thermal runaway: no steady state. The
iteration then grows without settling, and the report says so ("no steady state found"), with the successive-change
ratio as evidence, instead of returning the last iterate as an answer.
"""
import copy
import json
import math


def _sigma_of_t(t, p):
    d = 1.0 + float(p['alpha']) * (t - float(p['T0']))
    if d <= 0:
        raise ValueError('1 + alpha (T - T0) = %.3g <= 0: the linear resistivity law is out of its range' % d)
    return float(p['sigma0']) / d


TRANSFORMS = {
    'identity': lambda x, p: x,
    'scale': lambda x, p: float(p.get('factor', 1.0)) * x + float(p.get('offset', 0.0)),
    'sigma_of_T': _sigma_of_t,
    'rho_of_T': lambda t, p: float(p['rho0']) * (1.0 + float(p['alpha']) * (t - float(p['T0']))),
}


def _dig(result, path):
    cur = result
    for part in str(path).split('.'):
        if isinstance(cur, list):
            cur = cur[int(part)]
        elif isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            raise KeyError(path)
    return cur


def _fill(template, value):
    if template == '$value':
        return value
    if isinstance(template, dict):
        return {k: _fill(v, value) for k, v in template.items()}
    if isinstance(template, list):
        return [_fill(v, value) for v in template]
    return template


def spec_problems(spec):
    """What is wrong with a coupling spec, in words ([] = fine)."""
    out = []
    models = spec.get('models') or []
    if len(models) < 2 or len(set(models)) != len(models):
        out.append('models must name at least two distinct studies')
    for i, t in enumerate(spec.get('transfers') or []):
        for k in ('from', 'result', 'to', 'input'):
            if not t.get(k):
                out.append('transfer %d needs %s' % (i, k))
        if t.get('from') not in models or t.get('to') not in models:
            out.append('transfer %d: from / to must be among models' % i)
        kind = (t.get('transform') or {}).get('kind', 'identity')
        if kind not in TRANSFORMS:
            out.append('transfer %d: transform %r is not one of %s' % (i, kind, ', '.join(TRANSFORMS)))
    if not spec.get('transfers'):
        out.append('no transfers: nothing couples the studies')
    conv = spec.get('converge') or {}
    if not conv.get('on'):
        out.append('converge.on must name at least one monitored result')
    for c in conv.get('on') or []:
        if c.get('model') not in models or not c.get('result'):
            out.append('converge.on entries need a model among models and a result')
        if not (c.get('abs_tol') or c.get('rel_tol')):
            out.append('converge.on %s.%s needs abs_tol or rel_tol' % (c.get('model'), c.get('result')))
    relax = conv.get('relaxation', 1.0)
    if not (isinstance(relax, (int, float)) and 0 < relax <= 1):
        out.append('converge.relaxation must be in (0, 1]')
    return out


def run_coupled(manager, spec, stage_key='', stage_context=None, persist=True):
    """Iterate the coupled studies (module docstring).
    -> {'ok', 'converged', 'iterations', 'history', 'results', 'inputs', 'monitored', 'persisted'?, 'fieldResults'?}
       or {'ok': False, 'error', ...}. `ok` is True only when the iteration converged."""
    from materialsScience.model_execution import prepare_model
    problems = spec_problems(spec)
    if problems:
        return {'ok': False, 'error': 'coupling spec invalid: ' + '; '.join(problems), 'problems': problems}
    models = spec['models']
    preps = {}
    for name in models:
        prep = prepare_model(manager, name, stage_context)
        if not prep['ok']:
            return {'ok': False, 'error': 'study %s could not be prepared: %s' % (name, prep.get('error')),
                    'model': name, 'refusal': {k: v for k, v in prep.items() if k != 'ok'}}
        preps[name] = prep
    inputs = {n: copy.deepcopy(p['inputs']) for n, p in preps.items()}
    conv = spec['converge']
    max_it = int(conv.get('max_iterations', 40))
    relax = float(conv.get('relaxation', 1.0))
    incoming = {}
    for t in spec['transfers']:
        incoming.setdefault(t['to'], []).append(t)
    last_scalar = {}                                       # (to, input) -> last transferred scalar, for relaxation
    results, history, prev = {}, [], None
    changes = []
    for it in range(1, max_it + 1):
        for name in models:
            for t in incoming.get(name, []):
                if t['from'] not in results:
                    continue                                # first sweep: the target keeps its own initial input
                try:
                    raw = float(_dig(results[t['from']], t['result']))
                    tr = t.get('transform') or {}
                    val = TRANSFORMS[tr.get('kind', 'identity')](raw, tr)
                except (KeyError, IndexError, TypeError, ValueError) as e:
                    return _stopped(history, results, inputs, 'transfer %s.%s -> %s.%s failed at iteration %d: %s'
                                    % (t['from'], t['result'], name, t['input'], it, e))
                key = (name, t['input'])
                if relax < 1.0 and key in last_scalar:
                    val = last_scalar[key] + relax * (val - last_scalar[key])
                last_scalar[key] = val
                inputs[name][t['input']] = _fill(t['template'], val) if 'template' in t else val
            try:
                res = preps[name]['runner'](inputs[name])
            except Exception as e:                          # an engine crash is a refusal with its history
                res = {'ok': False, 'error': '%s: %s' % (type(e).__name__, e)}
            if not res.get('ok'):
                return _stopped(history, results, inputs, 'study %s refused at iteration %d: %s'
                                % (name, it, res.get('error', 'engine refused')))
            results[name] = res
        mon = {}
        for c in conv['on']:
            try:
                mon['%s.%s' % (c['model'], c['result'])] = float(_dig(results[c['model']], c['result']))
            except (KeyError, IndexError, TypeError, ValueError):
                return _stopped(history, results, inputs, 'monitored %s.%s is not a number in the result'
                                % (c['model'], c['result']))
        if not all(math.isfinite(v) for v in mon.values()):
            return _stopped(history, results, inputs, 'a monitored value became non-finite at iteration %d' % it)
        history.append({'iteration': it, 'monitored': mon})
        if prev is not None:
            worst = 0.0
            done = True
            for c in conv['on']:
                k = '%s.%s' % (c['model'], c['result'])
                d = abs(mon[k] - prev[k])
                worst = max(worst, d)
                tol = c.get('abs_tol') or abs(mon[k]) * float(c['rel_tol'])
                if d > float(tol):
                    done = False
            history[-1]['change'] = worst
            changes.append(worst)
            if done:
                out = {'ok': True, 'converged': True, 'iterations': it, 'history': history,
                       'results': _strip(results), 'inputs': _strip(inputs), 'monitored': mon}
                if persist:
                    out.update(_persist(manager, preps, results, stage_key, it))
                return out
        prev = mon
    ratio = (changes[-1] / changes[-2]) if len(changes) >= 2 and changes[-2] else None
    why = ('no steady state found in %d iterations' % max_it)
    if ratio is not None and ratio >= 1.0:
        why += ('; successive changes GROW (ratio %.3g): the coupling gain is >= 1, e.g. thermal runaway, so no '
                'fixed point exists or it is unstable' % ratio)
    elif ratio is not None:
        why += ('; changes shrink by %.3g per sweep, so more iterations (or relaxation < 1) would settle it'
                % ratio)
    return {'ok': False, 'converged': False, 'iterations': max_it, 'error': why, 'changeRatio': ratio,
            'history': history, 'results': _strip(results), 'inputs': _strip(inputs)}


def _stopped(history, results, inputs, why):
    return {'ok': False, 'converged': False, 'error': why, 'history': history, 'results': _strip(results),
            'inputs': _strip(inputs)}


def _strip(d):
    """Results / inputs without bulky field payloads (they go to field results, not into the report)."""
    return {n: {k: v for k, v in (r or {}).items() if k != 'field'} for n, r in d.items()}


def _persist(manager, preps, results, stage_key, iterations):
    from materialsScience.field_results import persist_from_run
    from materialsScience.model_execution import _now
    from materialsScience.multiphysics_resolver import study_keys
    saved, fields = {}, {}
    for name, prep in preps.items():
        row = prep['row']
        payload = {k: v for k, v in results[name].items() if k != 'ok'}
        payload['__coupled'] = {'stage': stage_key, 'converged': True, 'iterations': iterations}
        row.last_result_json = json.dumps(payload)
        row.last_executed_at = _now()
        try:
            manager.db.saveInstanceInDB(row)
            saved[name] = True
        except Exception:
            saved[name] = False
        try:
            fr = persist_from_run(manager, name, prep['engine'], payload, picked=prep['picked'],
                                  reduction=study_keys(row)['reduction'])
        except Exception as e:                              # a failed export never fails the coupled run
            fr = {'ok': False, 'error': str(e)}
        if fr is not None:
            fields[name] = fr
    return {'persisted': saved, 'fieldResults': fields}
