"""
@module controlspace.custom.control_analyses

cs-4a (CONTROL_SPACE_PLAN): the control space's DOORS, the house way: each is an analysis callable (a row of
AnalysisDefinition, with a one-call SolutionDefinition beside it), run through the generic solution door. There is
no module API class.

  validate(design_name)                          is the diagram a runnable loop, and in what order        read-only
  step_response(design_name, plant, setpoint,    the design against a ControlPlant: metrics, margins       read-only
                t_end, limits)                   against stated limits, fixed point against float
  step_response_record(...)                      the same, and the trial is KEPT as a ControlRun row       writes
  lqr(plant, period_s, q, r)                     the optimal gain row on a plant's linear model            read-only
  lqg(plant, period_s, q, r, w, v, ...)          the optimal controller from one measurement, as a block   read-only
  lqg_design(design_name, plant, ...)            the same, KEPT as a ControlDesign and its nodes           writes
  compile(design_name[, binding_name])           the fixed-point C / the firmware's design part, through   read-only
                                                 registered graph compiler (its enable knob respected)

Nothing is assumed: a trial states its setpoint and duration; a plant states every number and where they came
from; a limit that is not stated is not judged (verdict empty, never 'met').

A refusal is an answer: {'ok': False, 'error': ...}, never an exception out of the door.
"""
import datetime
import json
import math
from types import SimpleNamespace

from controlspace.custom import control_fixed as FX
from controlspace.custom import control_sim as CS
from polariNoCode.analysis_calls import read_only

PLANT_KINDS = {'first_order': ('gain', 'tau_s'), 'mass_damper': ('mass', 'damping'),
               # cs-5b: any linear model, x' = a x + b u, y = c x (one drive, one measured output); `time` says whether
               # the matrices are continuous or already discrete (then period_s is theirs)
               'state_space': ('a', 'b', 'c', 'time')}
PLANT_OPTIONAL = {'first_order': ('y0',), 'mass_damper': ('load', 'x0', 'v0'), 'state_space': ('period_s', 'x0', 'load')}
#: the limits a trial may state, each an upper bound on that metric (the error one on its size)
LIMITS = ('overshoot_max', 'settling_s_max', 'rise_s_max', 'steady_state_error_max')
TRACE_POINTS = 200


def _g(row, key, default=None):
    return row.get(key, default) if isinstance(row, dict) else getattr(row, key, default)


def _rows(manager, cls):
    t = (getattr(manager, 'objectTables', {}) or {}).get(cls, {}) or {}
    return list(t.values()) if isinstance(t, dict) else list(t)


def _num(what, v):
    if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v):
        raise ValueError('%s: %r is not a finite number' % (what, v))
    return float(v)


def plant_factory(manager, plant_name):
    """A ControlPlant row -> (a function making a fresh (step, read) pair, the row's facts). Refuses an unknown
    kind, a missing number, and a plant that does not say where its numbers came from."""
    row = next((r for r in _rows(manager, 'ControlPlant') if _g(r, 'name') == plant_name), None)
    if row is None:
        raise ValueError("no ControlPlant named '%s'" % plant_name)
    kind = _g(row, 'kind', '')
    if kind not in PLANT_KINDS:
        raise ValueError("plant '%s': kind %r is not one of %s" % (plant_name, kind, ', '.join(sorted(PLANT_KINDS))))
    if not str(_g(row, 'source', '') or '').strip():
        raise ValueError("plant '%s' does not say where its numbers came from (source)" % plant_name)
    try:
        p = json.loads(_g(row, 'params_json', '{}') or '{}')
    except ValueError:
        raise ValueError("plant '%s': params_json is not JSON" % plant_name)
    missing = [k for k in PLANT_KINDS[kind] if k not in p]
    if missing:
        raise ValueError("plant '%s' (%s) is missing %s" % (plant_name, kind, ', '.join(missing)))
    extra = sorted(set(p) - set(PLANT_KINDS[kind]) - set(PLANT_OPTIONAL[kind]))
    if extra:
        raise ValueError("plant '%s' (%s) has numbers it does not use: %s" % (plant_name, kind, ', '.join(extra)))
    if kind == 'state_space':
        model = _linear_of(plant_name, kind, p)
        import numpy as np
        from controlspace.custom import control_synthesis as SY
        x0 = [0.0] * len(model['a']) if p.get('x0') is None else [_num('x0', v) for v in p['x0']]
        load = _num('load', p.get('load', 0.0))
        if len(x0) != len(model['a']):
            raise ValueError("plant '%s': x0 has %d numbers for %d states" % (plant_name, len(x0), len(model['a'])))

        def make():
            st = dict(x=np.array(x0, dtype=float), m={})

            def step(u, dt):
                if dt not in st['m']:
                    st['m'][dt] = SY.model_matrices(model, dt)
                ad, bd, _c = st['m'][dt]
                st['x'] = ad @ st['x'] + bd[:, 0] * (u + load)
            return step, lambda: float(np.dot(np.array(model['c'], dtype=float).ravel(), st['x']))
        return make, dict(name=plant_name, kind=kind, params=p, source=_g(row, 'source', ''))
    p = {k: _num("plant '%s' %s" % (plant_name, k), v) for k, v in p.items()}
    p = {k: _num("plant '%s' %s" % (plant_name, k), v) for k, v in p.items()}
    if kind == 'first_order':
        if p['tau_s'] <= 0:
            raise ValueError("plant '%s': tau_s must be above 0" % plant_name)
        make = lambda: CS.first_order(p['gain'], p['tau_s'], p.get('y0', 0.0))
    else:
        if p['mass'] <= 0:
            raise ValueError("plant '%s': mass must be above 0" % plant_name)
        make = lambda: CS.mass_damper(p['mass'], p['damping'], p.get('x0', 0.0), p.get('v0', 0.0), p.get('load', 0.0))
    return make, dict(name=plant_name, kind=kind, params=p, source=_g(row, 'source', ''))


def _linear_of(plant_name, kind, p):
    """The linear model of a plant row's numbers -> dict(a, b, c, time, period_s, states). first_order and mass_damper
    ARE linear models, so the optimal designs work on them as they stand."""
    if kind == 'first_order':
        tau, gain = _num('tau_s', p['tau_s']), _num('gain', p['gain'])
        return dict(a=[[-1.0 / tau]], b=[[gain / tau]], c=[[1.0]], time='continuous', period_s=None, states=['output'])
    if kind == 'mass_damper':
        m, c = _num('mass', p['mass']), _num('damping', p['damping'])
        return dict(a=[[0.0, 1.0], [0.0, -c / m]], b=[[0.0], [1.0 / m]], c=[[1.0, 0.0]], time='continuous', period_s=None,
                    states=['position', 'velocity'])
    if p['time'] not in ('continuous', 'discrete'):
        raise ValueError("plant '%s': time must be continuous or discrete" % plant_name)
    if p['time'] == 'discrete' and p.get('period_s') is None:
        raise ValueError("plant '%s': a discrete model states its period_s" % plant_name)
    from controlspace.custom import control_synthesis as SY
    a = SY._mat("plant '%s' a" % plant_name, p['a'])
    n = a.shape[0]
    b, c = SY._mat("plant '%s' b" % plant_name, p['b'], rows=n, cols=1), SY._mat("plant '%s' c" % plant_name, p['c'], rows=1, cols=n)
    if a.shape != (n, n):
        raise ValueError("plant '%s': a must be square" % plant_name)
    return dict(a=a.tolist(), b=b.tolist(), c=c.tolist(), time=p['time'],
                period_s=None if p.get('period_s') is None else _num('period_s', p['period_s']),
                states=['x%d' % i for i in range(n)])


def linear_model(manager, plant_name):
    """A ControlPlant row -> its linear model and facts. Same refusals as plant_factory (source, kind, numbers)."""
    _make, facts = plant_factory(manager, plant_name)
    return _linear_of(plant_name, facts['kind'], facts['params']), facts


def _single(design):
    sps = [n for n in design['inputs'] if design['specs'][n]['kind'] == 'setpoint']
    ys = [n for n in design['inputs'] if design['specs'][n]['kind'] == 'measurement']
    others = [n for n in design['inputs'] if n not in sps + ys]
    if len(sps) != 1 or len(ys) != 1 or others or len(design['outputs']) != 1:
        raise ValueError("a step trial needs one setpoint, one measurement and one output; design '%s' has %d, %d, "
                         "%d other input(s) and %d output(s)" % (design['name'], len(sps), len(ys), len(others),
                                                                  len(design['outputs'])))
    return sps[0], ys[0], design['specs'][design['outputs'][0]]['params']['actuator']


def _trial(manager, design_name, plant, setpoint, t_end, limits):
    design = CS.design_specs(manager, design_name)
    sp, y, act = _single(design)
    if setpoint is None or t_end is None:
        raise ValueError('a trial states its setpoint and its duration t_end (s); neither is assumed')
    setpoint, t_end = _num('setpoint', setpoint), _num('t_end', t_end)
    if setpoint == 0:
        raise ValueError('the setpoint is 0: no step to measure')
    if t_end < 2 * design['period_s']:
        raise ValueError('t_end %r s is shorter than two control periods' % t_end)
    lim = design['specs'][sp]['params']
    if (lim.get('lo') is not None and setpoint < lim['lo']) or (lim.get('hi') is not None and setpoint > lim['hi']):
        raise ValueError("setpoint %r is outside the design's limits %r..%r: a board would refuse it"
                         % (setpoint, lim.get('lo'), lim.get('hi')))
    limits = dict(limits or {})
    unknown = sorted(set(limits) - set(LIMITS))
    if unknown:
        raise ValueError('unknown limit(s) %s; the limits are %s' % (', '.join(unknown), ', '.join(LIMITS)))
    limits = {k: _num(k, v) for k, v in limits.items()}
    make, facts = plant_factory(manager, plant)
    trace = CS.closed_loop(CS.Controller(design), make(), setpoint, t_end, sp, y, act)
    m = CS.step_metrics(trace)
    measured = dict(overshoot_max=m['overshoot'], settling_s_max=m['settling_s'], rise_s_max=m['rise_s'],
                    steady_state_error_max=abs(m['steady_state_error']))
    margins = {}
    for k, bound in limits.items():
        v = measured[k]
        margins[k] = None if v is None else bound - v          # a value that never happened misses its limit
    verdict = '' if not limits else 'met' if all(v is not None and v >= 0 for v in margins.values()) else 'missed'
    fixed = {}
    if design.get('frac_bits') is not None:
        prog = FX.compile_design(design, int(design['frac_bits']))
        fx = FX.FixedController(prog)
        step, read = make()
        worst = 0.0
        try:
            for i, pt in enumerate(trace[:-1]):
                worst = max(worst, abs(read() - pt['y']))
                step(fx.step({sp: setpoint, y: read()})[act], design['period_s'])
            fixed = dict(frac_bits=prog['frac_bits'], lsb=prog['lsb'], worst_difference_counts=worst / prog['lsb'],
                         final_difference_counts=abs(read() - trace[-1]['y']) / prog['lsb'], overflow=fx.overflow)
        except ValueError as exc:
            fixed = dict(frac_bits=prog['frac_bits'], refused=str(exc))
    stride = max(1, int(math.ceil(len(trace) / float(TRACE_POINTS))))
    thin = [dict(t=round(p_['t'], 9), y=p_['y'], u=p_['u']) for p_ in trace[::stride]]
    return dict(ok=True, design=design['name'], design_rev=design['revision'], period_s=design['period_s'], plant=facts,
                inputs=dict(setpoint=setpoint, t_end=t_end, limits=limits), metrics=m, margins=margins, verdict=verdict,
                fixed=fixed, trace=thin)


def _answer(fn):
    try:
        return fn()
    except ValueError as exc:
        return dict(ok=False, error=str(exc))


@read_only
def validate(manager, design_name='', **_):
    """Is this diagram a runnable loop? -> its evaluation order, inputs, outputs, period; or the refusal."""
    def run():
        d = CS.design_specs(manager, design_name)
        return dict(ok=True, design=d['name'], revision=d['revision'], period_s=d['period_s'], order=d['order'],
                    inputs=d['inputs'], outputs=d['outputs'], frac_bits=d.get('frac_bits'),
                    report_every=d.get('report_every'),
                    actuators=[d['specs'][n]['params']['actuator'] for n in d['outputs']])
    return _answer(run)


@read_only
def step_response(manager, design_name='', plant='', setpoint=None, t_end=None, limits=None, **_):
    """Try a design against a ControlPlant. Nothing is kept."""
    return _answer(lambda: _trial(manager, design_name, plant, setpoint, t_end, limits))


def step_response_record(manager, design_name='', plant='', setpoint=None, t_end=None, limits=None, notes='', **_):
    """The same trial, KEPT as a ControlRun row whether it meets its limits or not. A refused trial keeps nothing."""
    res = step_response(manager, design_name, plant, setpoint, t_end, limits)
    if not res.get('ok'):
        return res
    base = '%s@%d:%s' % (res['design'], res['design_rev'], plant)
    n = 1 + sum(1 for r in _rows(manager, 'ControlRun') if str(_g(r, 'name', '')).startswith(base + ':'))
    fields = dict(name='%s:%d' % (base, n), design_name=res['design'], design_rev=res['design_rev'], plant_name=plant,
                  kind='step-response', inputs_json=json.dumps(res['inputs'], sort_keys=True),
                  metrics_json=json.dumps(res['metrics'], sort_keys=True),
                  margins_json=json.dumps(res['margins'], sort_keys=True), verdict=res['verdict'],
                  fixed_json=json.dumps(res['fixed'], sort_keys=True), trace_json=json.dumps(res['trace']),
                  ran_at=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'), notes=notes or '')
    _keep(manager, 'ControlRun', fields, 'controlspace step-response run')
    return dict(res, run=fields['name'])


def _keep(manager, cls_name, fields, reason):
    """Write one row of a controlspace class (a stub manager keeps a plain object)."""
    if isinstance(manager, SimpleNamespace):
        if getattr(manager, 'objectTables', None) is None:
            manager.objectTables = {}
        manager.objectTables.setdefault(cls_name, {})[fields['name']] = SimpleNamespace(**fields)
        return
    from controlspace import controlspace_basis as B
    getattr(B, cls_name)(manager=manager, **fields)
    try:
        from polariApiServer.persist_debounce import schedule_persist
        schedule_persist(manager, reason=reason)
    except Exception:                                      # noqa: BLE001 - a stub manager cannot persist
        pass


def _period(period_s):
    if period_s is None:
        raise ValueError('state the loop\'s period_s: the gains are for one period and no other')
    period_s = _num('period_s', period_s)
    if period_s <= 0:
        raise ValueError('period_s must be above 0')
    return period_s


@read_only
def lqr(manager, plant='', period_s=None, q=None, r=None, setpoint=None, t_end=None, **_):
    """LQR on a plant's linear model, every state measured: the gain row K (u = setpoint_gain x setpoint - K x), the
    closed-loop poles, the solution's own residual; and, when setpoint and t_end are stated, the step response of
    the MODEL under that law (rise, overshoot, settling, the largest drive asked for). Nothing is kept."""
    def run():
        import numpy as np
        from controlspace.custom import control_synthesis as SY
        model, facts = linear_model(manager, plant)
        dt = _period(period_s)
        res = SY.lqr_design(model, dt, q, r)
        out = dict(ok=True, plant=facts['name'], states=model['states'], weights=dict(q=q, r=r), **{
            k: res[k] for k in ('period_s', 'K', 'setpoint_gain', 'rest_state', 'rest_drive', 'poles', 'slowest_pole',
                                'riccati_residual')})
        if setpoint is not None or t_end is not None:
            if setpoint is None or t_end is None:
                raise ValueError('for a response state both the setpoint and t_end (s)')
            sp, te = _num('setpoint', setpoint), _num('t_end', t_end)
            ad, bd, c, k = np.array(res['ad']), np.array(res['bd']), np.array(res['c']), np.array(res['K'])
            x, trace, umax = np.zeros(ad.shape[0]), [], 0.0
            for i in range(int(round(te / dt)) + 1):
                u = float(res['setpoint_gain'] * sp - (k @ x)[0])
                trace.append(dict(t=i * dt, y=float((c @ x)[0]), u=u, r=sp))
                umax = max(umax, abs(u))
                x = ad @ x + bd[:, 0] * u
            out['response'] = dict(setpoint=sp, t_end=te, metrics=CS.step_metrics(trace), largest_drive=umax)
        return out
    return _answer(run)


def _lqg(manager, plant, period_s, q, r, w, v, noise_source, integral, qi):
    from controlspace.custom import control_synthesis as SY
    model, facts = linear_model(manager, plant)
    if not str(noise_source or '').strip():
        raise ValueError('state noise_source: where w and v came from (a sensor datasheet, a measured variance, a '
                         'tuning choice). They decide how far the estimate trusts the model against the sensor')
    blk = SY.lqg_block(model, _period(period_s), q, r, w, v, integral=integral, qi=qi)
    return model, facts, blk


@read_only
def lqg(manager, plant='', period_s=None, q=None, r=None, w=None, v=None, noise_source='', integral=None, qi=None, **_):
    """LQG on a plant's linear model from ONE measurement: the controller as a state_space block (a, b, c, d for
    inputs setpoint, measurement), the estimator gain, the controller's and the estimator's poles. Nothing is kept."""
    def run():
        model, facts, blk = _lqg(manager, plant, period_s, q, r, w, v, noise_source, integral, qi)
        return dict(ok=True, plant=facts['name'], state_names=model['states'],
                    weights=dict(q=q, r=r, w=w, v=v, qi=qi, noise_source=noise_source),
                    **{k: blk[k] for k in blk if k not in ('ad', 'bd', 'c_model')})
    return _answer(run)


def lqg_design(manager, design_name='', plant='', period_s=None, q=None, r=None, w=None, v=None, noise_source='',
               integral=None, qi=None, setpoint_lo=None, setpoint_hi=None, out_min=None, out_max=None, actuator='',
               frac_bits=None, report_every=None, **_):
    """The LQG controller of `lqg`, KEPT as a design: a ControlDesign row and its nodes (setpoint, measurement, one
    state_space block, a limit when out_min / out_max are stated, the output). From there it is a design like any
    other: validate, step-response, compile, bind to a board. An existing design of that name is not overwritten."""
    def run():
        if not design_name or not actuator:
            raise ValueError('state design_name (the new design) and actuator (what its output drives)')
        if any(_g(d, 'name') == design_name for d in _rows(manager, 'ControlDesign')):
            raise ValueError("a ControlDesign named '%s' exists: it is not overwritten; choose another name" % design_name)
        if (out_min is None) != (out_max is None) or (setpoint_lo is None) != (setpoint_hi is None):
            raise ValueError('state both ends of a limit or neither (out_min / out_max, setpoint_lo / setpoint_hi)')
        model, facts, blk = _lqg(manager, plant, period_s, q, r, w, v, noise_source, integral, qi)
        prow = next(x for x in _rows(manager, 'ControlPlant') if _g(x, 'name') == plant)
        yu, uu = _g(prow, 'output_unit', '') or '', _g(prow, 'input_unit', '') or ''
        nm = lambda x: '%s-%s' % (design_name, x)
        spp, outp = dict(unit=yu), dict(actuator=actuator, unit=uu)
        if setpoint_lo is not None:
            spp.update(lo=_num('setpoint_lo', setpoint_lo), hi=_num('setpoint_hi', setpoint_hi))
        nodes = [(nm('sp'), 'setpoint', spp, []), (nm('y'), 'measurement', dict(unit=yu), []),
                 (nm('lqg'), 'state_space', dict(a=blk['a'], b=blk['b'], c=blk['c'], d=blk['d']), [nm('sp'), nm('y')])]
        last = nm('lqg')
        if out_min is not None:
            lo, hi = _num('out_min', out_min), _num('out_max', out_max)
            nodes.append((nm('lim'), 'limit', dict(lo=lo, hi=hi), [last]))
            outp.update(lo=lo, hi=hi)
            last = nm('lim')
        nodes.append((nm('out'), 'output', outp, [last]))
        why = ('LQG for plant %s at %r s: q=%s r=%s w=%s v=%s (%s), integral=%s%s. Controller poles |z| <= %.4f, '
               'estimator poles |z| <= %.4f. The block is linear: with a limit after it the estimate still assumes '
               'the unlimited drive, so a long saturation misleads it (and with integral action, winds it up).'
               % (plant, blk['period_s'], json.dumps(q), json.dumps(r), json.dumps(w), json.dumps(v), noise_source,
                  blk['integral'], '' if qi is None else ' qi=%r' % qi,
                  max(math.hypot(*z) for z in blk['controller_poles']), max(math.hypot(*z) for z in blk['estimator_poles'])))
        design = dict(name=design_name, display_name=design_name, description='LQG controller derived from plant %s' % plant,
                      period_s=blk['period_s'], revision=1, frac_bits=frac_bits, report_every=report_every, plant_ref=plant,
                      notes=why, is_prior=False, provenance_id='controlspace-lqg-design')
        # validate BEFORE keeping anything: the rows must be a runnable loop
        probe = SimpleNamespace(objectTables={
            'ControlDesign': {design_name: SimpleNamespace(**design)},
            'ControlNode': {n: SimpleNamespace(name=n, design_name=design_name, kind=k, params_json=json.dumps(p),
                                               inputs_json=json.dumps(i)) for n, k, p, i in nodes}})
        CS.design_specs(probe, design_name)
        _keep(manager, 'ControlDesign', design, 'controlspace lqg design')
        for n, k, p, i in nodes:
            _keep(manager, 'ControlNode', dict(name=n, design_name=design_name, kind=k, params_json=json.dumps(p),
                                               inputs_json=json.dumps(i), description='', is_prior=False,
                                               provenance_id='controlspace-lqg-design'), 'controlspace lqg design')
        return dict(ok=True, design=design_name, plant=facts['name'], nodes=[n for n, _k, _p, _i in nodes],
                    block_states=blk['block_states'], controller_poles=blk['controller_poles'],
                    estimator_poles=blk['estimator_poles'], notes=why)
    return _answer(run)


@read_only
def compile(manager, design_name='', binding_name='', **_):   # noqa: A001 - the door's name
    """The design's fixed-point C; with binding_name (a ControlBinding row) also the design-dependent part of its
    firmware (config, sensor and drive binding) as text, the files the board module's uno-control-loop variant
    places beside its template. Through the registered graph compiler row (a disabled row refuses). Making the
    project and building it is `pol board gen` / `pol board build`."""
    def run():
        from controlspace.control_compile_seed import NAME, SEED_CONTROLSPACE_COMPILER
        from polariNoCode.graph_compilers import compile_with
        row = next((r for r in _rows(manager, 'GraphCompilerDefinition') if _g(r, 'name') == NAME), None)
        if row is None:
            row = SimpleNamespace(**SEED_CONTROLSPACE_COMPILER)
        elif isinstance(row, dict):
            row = SimpleNamespace(**row)
        try:
            out = compile_with(row, {'manager': manager, 'design_name': design_name, 'binding_name': binding_name or ''})
        except RuntimeError as exc:                             # the disabled knob
            raise ValueError(str(exc))
        return dict(ok=True, design=design_name, firmware_part=bool(out.get('board_part')), artifacts=out['artifacts'])
    return _answer(run)
