"""
@module model_regimes.custom.regime_check

Arc mrg (mrg-1): evaluate PhysicsModelApplicability rows against a set of input values (D-mrg-7..9).

For every registry row whose regime equation can be bound from the inputs:
  Pi            the regime number (EquationDefinition row)
  band          the band classification Pi falls in
  activation    a(Pi) = 3u^2 - 2u^3, u = clamp((ln Pi - ln start) / (ln full - ln start), 0, 1)  (log smoothstep;
                start > full activates as Pi falls)
  decision      'baseline sufficient' (a = 0) | 'correction considered' (0 < a < escalate_at) |
                'escalate' (a >= escalate_at) -> the successor model / analysis, or the named gap
                | 'successor applied' when the caller says the successor already ran
A row whose inputs are missing is reported 'not evaluated' with the missing symbols: unknown stays unknown.
Activation selects models; it never blends their predictions (D-mrg-9).
"""
import json
import math

from model_regimes.custom.regime_equations import eq, symbols


def _g(r, k, d=None):
    return r.get(k, d) if isinstance(r, dict) else getattr(r, k, d)


def _loads(t, d):
    try:
        return json.loads(t) if isinstance(t, str) and t else (t if t is not None else d)
    except ValueError:
        return d


def activation(pi, start, full):
    if pi is None or start <= 0 or full <= 0 or start == full:
        return None
    if pi <= 0:
        u = 0.0 if full > start else 1.0
    else:
        u = (math.log(pi) - math.log(start)) / (math.log(full) - math.log(start))
    u = min(max(u, 0.0), 1.0)
    return 3 * u * u - 2 * u ** 3


def band_of(pi, bands):
    for b in bands:
        if b.get('max') is None or pi < float(b['max']):
            return b.get('classification')
    return bands[-1].get('classification') if bands else None


def registry(manager):
    rows = list(((getattr(manager, 'objectTables', None) or {}).get('PhysicsModelApplicability') or {}).values())
    if not rows:
        from model_regimes.model_regimes_seed import SEED_MRG_MODELS
        rows = SEED_MRG_MODELS
    return rows


def check(manager, inputs, models=None, applied=(), category=''):
    """inputs: {model_id or '*': {symbol: value}} -- values per model (a model's own block wins over '*').
    -> list of per-model results"""
    out = []
    for r in registry(manager):
        mid = _g(r, 'name')
        if models and mid not in models:
            continue
        if category and _g(r, 'category') != category:
            continue
        eqn = _g(r, 'regime_equation')
        need = symbols(eqn)
        vals = dict(inputs.get('*', {}))
        vals.update(inputs.get(mid, {}))
        miss = [s for s in need if vals.get(s) is None]
        res = dict(model=mid, regime=_g(r, 'regime_name'), category=_g(r, 'category'),
                   threshold_type=_g(r, 'threshold_type'), validation=_g(r, 'validation_status'))
        if vals.get('_static_frame'):
            res.update(pi=0.0, band=band_of(0.0, _loads(_g(r, 'bands_json'), [])), activation=0.0,
                       decision='baseline sufficient', note=vals.get('_note', 'no alternating flux in the part frame '
                                                                             '(D-mrg-14)'))
            out.append(res)
            continue
        if miss:
            res.update(decision='not evaluated', missing=miss)
            out.append(res)
            continue
        try:
            pi = eq(eqn, manager, **{s: float(vals[s]) for s in need})
        except (ZeroDivisionError, ValueError, OverflowError) as e:
            res.update(decision='not evaluated', error=str(e))
            out.append(res)
            continue
        a = activation(pi, float(_g(r, 'activation_start')), float(_g(r, 'activation_full')))
        esc = float(_g(r, 'escalate_at', 0.5))
        if a is None:
            dec = 'not evaluated'
        elif mid in applied and a > 0:
            dec = 'successor applied'
        elif a is None:
            dec = 'not evaluated'
        elif a <= 0:
            dec = 'baseline sufficient'
        elif a < esc:
            dec = 'correction considered'
        else:
            dec = 'escalate'
        res.update(pi=round(pi, 6), band=band_of(pi, _loads(_g(r, 'bands_json'), [])),
                   activation=None if a is None else round(a, 4), decision=dec,
                   successor=_g(r, 'successor') if dec in ('escalate', 'successor applied', 'correction considered')
                   else '', solver_hint=_loads(_g(r, 'solver_hint_json'), {}) if dec == 'escalate' else {},
                   inputs={s: vals[s] for s in need}, **({'note': vals['_note']} if vals.get('_note') else {}))
        out.append(res)
    return out


def summary(results):
    esc = [r for r in results if r['decision'] == 'escalate']
    gaps = sorted({r['successor'] for r in esc if str(r.get('successor', '')).startswith('gap')})
    hints = {}
    for r in esc:
        for k, v in (r.get('solver_hint') or {}).items():
            hints.setdefault(k, set()).add(v)
    return dict(escalate=[r['model'] for r in esc], gaps=gaps,
                not_evaluated=[r['model'] for r in results if r['decision'] == 'not evaluated'],
                solver_needs={k: sorted(v) for k, v in hints.items()})


def model_regime_check(manager, inputs_json='', models='', applied='', category='', **_):
    """analysis model-regime-check: evaluate the registry against stated input values"""
    inputs = _loads(inputs_json, {})
    if not isinstance(inputs, dict) or not inputs:
        return dict(error="give inputs_json: {'*': {symbol: value}, '<model id>': {...}}")
    ms = [m.strip() for m in str(models or '').split(',') if m.strip()] or None
    ap = [m.strip() for m in str(applied or '').split(',') if m.strip()]
    res = check(manager, inputs, ms, ap, category or '')
    return dict(results=res, summary=summary(res),
                note='activation selects or escalates a model; it is not a measured contribution (D-mrg-7/9)')
