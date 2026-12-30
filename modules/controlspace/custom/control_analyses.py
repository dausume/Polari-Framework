"""
@module controlspace.custom.control_analyses

cs-4a (CONTROL_SPACE_PLAN): the control space's DOORS, the house way: each is an analysis callable (a row of
AnalysisDefinition, with a one-call SolutionDefinition beside it), run through the generic solution door. There is
no module API class.

  validate(design_name)                          is the diagram a runnable loop, and in what order        read-only
  layers(design_name)                            the designs a design is built from, and its flat diagram   read-only
  step_response(design_name, control-plant, setpoint,    the design against a ControlPlant: metrics, margins       read-only
                t_end, limits)                   against stated limits, fixed point against float
  step_response_record(...)                      the same, and the trial is KEPT as a ControlRun row       writes
  lqr(control-plant, period_s, q, r)                     the optimal gain row on a control-plant's linear model            read-only
  lqg(control-plant, period_s, q, r, w, v, ...)          the optimal controller from one measurement, as a block   read-only
  lqg_design(design_name, control-plant, ...)            the same, KEPT as a ControlDesign and its nodes           writes
  drive_plant(control_plant_name, source, ...)           a motor + gearbox + inertia as a three-state control-plant         writes
  plant_from_world(control_plant_name, world_xml, ...)   a MuJoCo world linearised into a control-plant, with its review   writes
  compile(design_name[, binding_name])           the fixed-point C / the firmware's design part, through   read-only
                                                 registered graph compiler (its enable knob respected)

Nothing is assumed: a trial states its setpoint and duration; a control-plant states every number and where they came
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
               'state_space': ('a', 'b', 'c', 'time'),
               # cs-7: the physics bench itself (needs MuJoCo): a world, the actuator driven, the joint measured, the
               # rest point worked about. Drive and position are deviations from that rest point
               'mujoco_world': ('world_xml', 'actuator', 'joint', 'at')}
PLANT_OPTIONAL = {'first_order': ('y0',), 'mass_damper': ('load', 'x0', 'v0'), 'state_space': ('period_s', 'x0', 'load', 'states', 'rest'),
                  'mujoco_world': ()}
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


def plant_factory(manager, control_plant_name):
    """A ControlPlant row -> (a function making a fresh (step, read) pair, the row's facts). Refuses an unknown
    kind, a missing number, and a control-plant that does not say where its numbers came from."""
    row = next((r for r in _rows(manager, 'ControlPlant') if _g(r, 'name') == control_plant_name), None)
    if row is None:
        raise ValueError("no ControlPlant named '%s'" % control_plant_name)
    kind = _g(row, 'kind', '')
    if kind not in PLANT_KINDS:
        raise ValueError("control-plant '%s': kind %r is not one of %s" % (control_plant_name, kind, ', '.join(sorted(PLANT_KINDS))))
    if not str(_g(row, 'source', '') or '').strip():
        raise ValueError("control-plant '%s' does not say where its numbers came from (source)" % control_plant_name)
    try:
        p = json.loads(_g(row, 'params_json', '{}') or '{}')
    except ValueError:
        raise ValueError("control-plant '%s': params_json is not JSON" % control_plant_name)
    missing = [k for k in PLANT_KINDS[kind] if k not in p]
    if missing:
        raise ValueError("control-plant '%s' (%s) is missing %s" % (control_plant_name, kind, ', '.join(missing)))
    extra = sorted(set(p) - set(PLANT_KINDS[kind]) - set(PLANT_OPTIONAL[kind]))
    if extra:
        raise ValueError("control-plant '%s' (%s) has numbers it does not use: %s" % (control_plant_name, kind, ', '.join(extra)))
    if kind == 'mujoco_world':
        from controlspace.custom import control_linearize as LZ
        make = LZ.world_plant(p['world_xml'], p['actuator'], p['joint'], p['at'])
        return make, dict(name=control_plant_name, kind=kind, params=dict(p, world_xml='(%d characters)' % len(p['world_xml'])),
                          source=_g(row, 'source', ''))
    if kind == 'state_space':
        model = _linear_of(control_plant_name, kind, p)
        import numpy as np
        from controlspace.custom import control_synthesis as SY
        x0 = [0.0] * len(model['a']) if p.get('x0') is None else [_num('x0', v) for v in p['x0']]
        load = _num('load', p.get('load', 0.0))
        if len(x0) != len(model['a']):
            raise ValueError("control-plant '%s': x0 has %d numbers for %d states" % (control_plant_name, len(x0), len(model['a'])))

        def make():
            st = dict(x=np.array(x0, dtype=float), m={})

            def step(u, dt):
                if dt not in st['m']:
                    st['m'][dt] = SY.model_matrices(model, dt)
                ad, bd, _c = st['m'][dt]
                st['x'] = ad @ st['x'] + bd[:, 0] * (u + load)

            def kick(state, delta):
                """Something outside the loop changes one named state by `delta` (a hand on the arm, a test's applied
                force, integrated by whoever calls). Not a drive input: the loop does not know of it."""
                if state not in model['states']:
                    raise ValueError("control-plant '%s' has no state '%s' (%s)" % (control_plant_name, state, ', '.join(model['states'])))
                st['x'][model['states'].index(state)] += float(delta)
            step.kick = kick
            crow = np.array(model['c'], dtype=float).ravel()
            return step, CS._reader(lambda: float(np.dot(crow, st['x'])),
                                    lambda: dict({nm: float(v) for nm, v in zip(model['states'], st['x'])},
                                                 y=float(np.dot(crow, st['x']))))
        return make, dict(name=control_plant_name, kind=kind, params=p, source=_g(row, 'source', ''))
    p = {k: _num("control-plant '%s' %s" % (control_plant_name, k), v) for k, v in p.items()}
    if kind == 'first_order':
        if p['tau_s'] <= 0:
            raise ValueError("control-plant '%s': tau_s must be above 0" % control_plant_name)
        make = lambda: CS.first_order(p['gain'], p['tau_s'], p.get('y0', 0.0))
    else:
        if p['mass'] <= 0:
            raise ValueError("control-plant '%s': mass must be above 0" % control_plant_name)
        make = lambda: CS.mass_damper(p['mass'], p['damping'], p.get('x0', 0.0), p.get('v0', 0.0), p.get('load', 0.0))
    return make, dict(name=control_plant_name, kind=kind, params=p, source=_g(row, 'source', ''))


def _linear_of(control_plant_name, kind, p):
    """The linear model of a control-plant row's numbers -> dict(a, b, c, time, period_s, states). first_order and mass_damper
    ARE linear models, so the optimal designs work on them as they stand."""
    if kind == 'mujoco_world':
        raise ValueError("control-plant '%s' is a physics world, not a linear model: make one from it with "
                         "controlspace-control-plant-from-world" % control_plant_name)
    if kind == 'first_order':
        tau, gain = _num('tau_s', p['tau_s']), _num('gain', p['gain'])
        return dict(a=[[-1.0 / tau]], b=[[gain / tau]], c=[[1.0]], time='continuous', period_s=None, states=['output'])
    if kind == 'mass_damper':
        m, c = _num('mass', p['mass']), _num('damping', p['damping'])
        return dict(a=[[0.0, 1.0], [0.0, -c / m]], b=[[0.0], [1.0 / m]], c=[[1.0, 0.0]], time='continuous', period_s=None,
                    states=['position', 'velocity'])
    if p['time'] not in ('continuous', 'discrete'):
        raise ValueError("control-plant '%s': time must be continuous or discrete" % control_plant_name)
    if p['time'] == 'discrete' and p.get('period_s') is None:
        raise ValueError("control-plant '%s': a discrete model states its period_s" % control_plant_name)
    from controlspace.custom import control_synthesis as SY
    a = SY._mat("control-plant '%s' a" % control_plant_name, p['a'])
    n = a.shape[0]
    b, c = SY._mat("control-plant '%s' b" % control_plant_name, p['b'], rows=n, cols=1), SY._mat("control-plant '%s' c" % control_plant_name, p['c'], rows=1, cols=n)
    if a.shape != (n, n):
        raise ValueError("control-plant '%s': a must be square" % control_plant_name)
    return dict(a=a.tolist(), b=b.tolist(), c=c.tolist(), time=p['time'],
                period_s=None if p.get('period_s') is None else _num('period_s', p['period_s']),
                states=list(p.get('states') or ['x%d' % i for i in range(n)]))


def linear_model(manager, control_plant_name):
    """A ControlPlant row -> its linear model and facts. Same refusals as plant_factory (source, kind, numbers)."""
    _make, facts = plant_factory(manager, control_plant_name)
    return _linear_of(control_plant_name, facts['kind'], facts['params']), facts


def _single(design, measurements=None):
    """(setpoint node, primary measurement node, actuator, {other measurement node: control-plant output name}). A trial
    drives ONE setpoint and ONE output; a design with several measurements (a cascade: each loop has its own
    sensor) says which control-plant output feeds each, and the one named `primary` (or the only one left) is the y the
    step is measured on."""
    sps = [n for n in design['inputs'] if design['specs'][n]['kind'] == 'setpoint']
    ys = [n for n in design['inputs'] if design['specs'][n]['kind'] == 'measurement']
    others = [n for n in design['inputs'] if n not in sps + ys]
    if len(sps) != 1 or not ys or others or len(design['outputs']) != 1:
        raise ValueError("a step trial needs one setpoint, at least one measurement and one output; design '%s' has "
                         "%d, %d, %d other input(s) and %d output(s)" % (design['name'], len(sps), len(ys), len(others),
                                                                         len(design['outputs'])))
    m = dict(measurements or {})
    unknown = sorted(set(m) - set(ys))
    if unknown:
        raise ValueError('measurements names %s, not measurement node(s) of this design (%s)'
                         % (', '.join(unknown), ', '.join(ys)))
    prim = [n for n in ys if n not in m or m[n] == 'primary']
    if len(prim) != 1:
        raise ValueError("design '%s' has measurements %s: state measurements, {node: control-plant output}, for all but the "
                         "one the step is measured on (or name that one 'primary')" % (design['name'], ', '.join(ys)))
    return sps[0], prim[0], design['specs'][design['outputs'][0]]['params']['actuator'], \
        {n: o for n, o in m.items() if n != prim[0]}


def _trial(manager, design_name, control_plant, setpoint, t_end, limits, measurements=None, probes=None, design=None):
    design = design or CS.design_specs(manager, design_name)
    sp, y, act, more = _single(design, measurements)
    probes = list(probes or [])
    gone = [p_ for p_ in probes if p_ not in design['specs']]
    if gone:
        raise ValueError('probe(s) %s are not nodes of this design; a node inside a component is named '
                         '<component>/<node>' % ', '.join(gone))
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
    make, facts = plant_factory(manager, control_plant)
    pl = make()
    have = pl[1].outputs()
    bad_out = sorted(o for o in more.values() if o not in have)
    if bad_out:
        raise ValueError("control-plant '%s' has no output %s; it measures %s" % (control_plant, ', '.join(bad_out), ', '.join(sorted(have))))
    trace = CS.closed_loop(CS.Controller(design), pl, setpoint, t_end, sp, y, act, measurements=more, probes=probes)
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
        try:
            ftrace = CS.closed_loop(fx, make(), setpoint, t_end, sp, y, act, measurements=more)
            worst = max(abs(a_['y'] - b_['y']) for a_, b_ in zip(ftrace, trace))
            fixed = dict(frac_bits=prog['frac_bits'], lsb=prog['lsb'], worst_difference_counts=worst / prog['lsb'],
                         final_difference_counts=abs(ftrace[-1]['y'] - trace[-1]['y']) / prog['lsb'], overflow=fx.overflow)
        except ValueError as exc:
            fixed = dict(frac_bits=prog['frac_bits'], refused=str(exc))
    stride = max(1, int(math.ceil(len(trace) / float(TRACE_POINTS))))
    thin = [dict(dict(t=round(p_['t'], 9), y=p_['y'], u=p_['u']), **({'probe': p_['probe']} if 'probe' in p_ else {}))
            for p_ in trace[::stride]]
    seen = {}
    for p_ in probes:
        vals = [pt['probe'][p_] for pt in trace[:-1]]
        seen[p_] = dict(min=min(vals), max=max(vals), final=vals[-1], inside=design['specs'][p_]['inside'],
                        path=design['specs'][p_]['path'], kind=design['specs'][p_]['kind'])
    return dict(ok=True, design=design['name'], design_rev=design['revision'], period_s=design['period_s'], control_plant=facts,
                inputs=dict(setpoint=setpoint, t_end=t_end, limits=limits, measurements=more, probes=probes),
                metrics=m, margins=margins, verdict=verdict, fixed=fixed, probes=seen, trace=thin)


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
def layers(manager, design_name='', **_):
    """The layers of a design: which designs it is built from, to any depth, how each is wired in, and the one flat
    diagram it all becomes (every node with the layer it sits in). The names here are the probe names of a trial."""
    def run():
        d = CS.design_specs(manager, design_name)

        def walk(t, depth, path):
            me = dict(design=t['design'], revision=t['revision'], depth=depth, path=path, own_nodes=len(t['nodes']),
                      period_s=t['period_s'], every=int(round(t['period_s'] / d['period_s'])),
                      components=[])
            for c in t['components']:
                sub = walk(c, depth + 1, path + [c['node']])
                sub.update(node=c['node'], wired={port: src for port, src in c['ports'].items()}, output=c['output'])
                me['components'].append(sub)
            return me
        tree = walk(d['layers'], 0, [])

        def deepest(t):
            return max([t['depth']] + [deepest(c) for c in t['components']])

        def count(t):
            return 1 + sum(count(c) for c in t['components'])
        return dict(ok=True, design=d['name'], period_s=d['period_s'], rates=d['rates'], depth=deepest(tree), designs_used=count(tree),
                    tree=tree, inputs=d['inputs'], outputs=d['outputs'],
                    flat=[dict(name=n, kind=d['specs'][n]['kind'], layer=len(d['specs'][n]['path']),
                               inside=d['specs'][n]['inside'], every=d['specs'][n]['every'],
                               reads=d['specs'][n]['inputs']) for n in d['order']])
    return _answer(run)


@read_only
def step_response(manager, design_name='', control_plant='', setpoint=None, t_end=None, limits=None, measurements=None,
                  probes=None, **_):
    """Try a design against a ControlPlant. Nothing is kept. measurements: for a design with several, {measurement
    node: control-plant output}; probes: nodes anywhere in the stack (`<component>/<node>`) whose signal is recorded."""
    return _answer(lambda: _trial(manager, design_name, control_plant, setpoint, t_end, limits, measurements, probes))


def step_response_record(manager, design_name='', control_plant='', setpoint=None, t_end=None, limits=None, notes='',
                         measurements=None, probes=None, **_):
    """The same trial, KEPT as a ControlRun row whether it meets its limits or not. A refused trial keeps nothing."""
    res = step_response(manager, design_name, control_plant, setpoint, t_end, limits, measurements, probes)
    if not res.get('ok'):
        return res
    base = '%s@%d:%s' % (res['design'], res['design_rev'], control_plant)
    n = _next_run(manager, base)
    fields = dict(name='%s:%d' % (base, n), design_name=res['design'], design_rev=res['design_rev'], control_plant_name=control_plant,
                  kind='step-response', inputs_json=json.dumps(res['inputs'], sort_keys=True),
                  metrics_json=json.dumps(res['metrics'], sort_keys=True),
                  margins_json=json.dumps(res['margins'], sort_keys=True), verdict=res['verdict'],
                  fixed_json=json.dumps(res['fixed'], sort_keys=True), trace_json=json.dumps(res['trace']),
                  ran_at=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'), notes=notes or '')
    _keep(manager, 'ControlRun', fields, 'controlspace step-response run')
    return dict(res, run=fields['name'])


def _next_run(manager, base):
    """The next free number for a kept run named `base:<n>`: one above the highest in use (a deleted run's number
    is not given out again while a higher one exists, so no kept run is overwritten)."""
    used = [0]
    for r in _rows(manager, 'ControlRun'):
        head, _, tail = str(_g(r, 'name', '')).rpartition(':')
        if head == base and tail.isdigit():
            used.append(int(tail))
    return max(used) + 1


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
def lqr(manager, control_plant='', period_s=None, q=None, r=None, setpoint=None, t_end=None, **_):
    """LQR on a control-plant's linear model, every state measured: the gain row K (u = setpoint_gain x setpoint - K x), the
    closed-loop poles, the solution's own residual; and, when setpoint and t_end are stated, the step response of
    the MODEL under that law (rise, overshoot, settling, the largest drive asked for). Nothing is kept."""
    def run():
        import numpy as np
        from controlspace.custom import control_synthesis as SY
        model, facts = linear_model(manager, control_plant)
        dt = _period(period_s)
        res = SY.lqr_design(model, dt, q, r)
        out = dict(ok=True, control_plant=facts['name'], states=model['states'], weights=dict(q=q, r=r), **{
            k: res[k] for k in ('period_s', 'K', 'setpoint_gain', 'rest_state', 'rest_drive', 'poles', 'slowest_pole',
                                'riccati_residual')})
        if setpoint is not None or t_end is not None:
            if setpoint is None or t_end is None:
                raise ValueError('for a response state both the setpoint and t_end (s)')
            sp, te = _num('setpoint', setpoint), _num('t_end', t_end)
            trace, umax = _model_step(res, sp, te, dt)
            out['response'] = dict(setpoint=sp, t_end=te, metrics=CS.step_metrics(trace), largest_drive=umax)
        return out
    return _answer(run)


def _model_step(res, sp, te, dt):
    """The step response of the linear MODEL under an LQR law (control_synthesis.lqr_design's result). -> (trace, the
    largest drive asked for). The model has no limit: a drive beyond what the real actuator gives shows as that number."""
    import numpy as np
    ad, bd, c, k = np.array(res['ad']), np.array(res['bd']), np.array(res['c']), np.array(res['K'])
    x, trace, umax = np.zeros(ad.shape[0]), [], 0.0
    for i in range(int(round(te / dt)) + 1):
        u = float(res['setpoint_gain'] * sp - (k @ x)[0])
        trace.append(dict(t=i * dt, y=float((c @ x)[0]), u=u, r=sp))
        umax = max(umax, abs(u))
        x = ad @ x + bd[:, 0] * u
    return trace, umax


def _lqr_tune(manager, control_plant, period_s, q, r, search, objective, limits, setpoint, t_end):
    import math as _m
    from controlspace.custom import control_synthesis as SY
    from controlspace.custom import control_tune as TU
    model, facts = linear_model(manager, control_plant)
    dt = _period(period_s)
    if setpoint is None or t_end is None:
        raise ValueError('a search states its setpoint and its duration t_end (s); neither is assumed')
    sp, te = _num('setpoint', setpoint), _num('t_end', t_end)
    if sp == 0 or te < 2 * dt:
        raise ValueError('the setpoint must not be 0 and t_end must cover at least two control periods')
    if r is None:
        raise ValueError('state r, the weight on the drive (the search replaces it only where the search names it)')
    axes = TU.weight_axes(q, r, search)
    gains = {}

    def one(params):
        qq, rr = list(q), r
        for key, which, ix, _vals in axes:
            if which == 'r':
                rr = params[key]
            else:
                qq[ix] = params[key]
        try:
            res = SY.lqr_design(model, dt, qq, rr)
            trace, umax = _model_step(res, sp, te, dt)
        except (ValueError, ArithmeticError) as exc:
            return None, str(exc)
        except Exception as exc:                                   # noqa: BLE001 - a solver that does not converge
            return None, '%s: %s' % (type(exc).__name__, exc)
        if not all(_m.isfinite(p_['y']) and _m.isfinite(p_['u']) for p_ in trace):
            return None, 'the response is not finite'
        m = CS.step_metrics(trace)
        m['iae'] = sum(abs(p_['r'] - p_['y']) for p_ in trace[:-1]) * dt
        m['peak_drive'] = umax
        m['steady_state_error'] = abs(m['steady_state_error'])
        m['slowest_pole'] = res['slowest_pole']
        gains[tuple(sorted(params.items()))] = dict(K=res['K'], setpoint_gain=res['setpoint_gain'], q=qq, r=rr)
        return m, ''
    res = TU.judge(axes, one, objective, limits)
    best = res['best']
    chosen = gains[tuple(sorted(best['params'].items()))] if best is not None else {}
    return dict(ok=True, control_plant=facts['name'], states=model['states'], period_s=dt,
                inputs=dict(q=q, r=r, search=search, objective=objective, limits=res['limits'], setpoint=sp, t_end=te),
                axes=[dict(key=a_[0], weight=a_[1], index=a_[2], values=a_[3]) for a_ in axes], counts=res['counts'],
                map=res['map'], best=best, nearest_miss=res['nearest_miss'], weights=dict(q=chosen.get('q'), r=chosen.get('r')),
                K=chosen.get('K'), setpoint_gain=chosen.get('setpoint_gain'),
                no_best=res['no_best'],
                verdict='' if not res['limits'] else 'met' if res['counts']['met'] else 'missed', candidates=res['candidates'],
                note='each candidate is tried on the control-plant\'s LINEAR MODEL, which has no actuator limit: state drive_max '
                     'to hold the search to what the actuator gives')


@read_only
def lqr_tune(manager, control_plant='', period_s=None, q=None, r=None, search=None, objective='', limits=None, setpoint=None,
             t_end=None, **_):
    """Search the WEIGHTS of an LQR design: r and entries of a diagonal q (`r`, `q[0]`, ...), every combination
    solved for its gain row and tried as a step on the control-plant's linear model. The best is the candidate with the
    smallest objective among those that meet the limits; its weights and gains are returned. Nothing is kept."""
    return _answer(lambda: _lqr_tune(manager, control_plant, period_s, q, r, search, objective, limits, setpoint, t_end))


def lqr_tune_record(manager, control_plant='', period_s=None, q=None, r=None, search=None, objective='', limits=None,
                    setpoint=None, t_end=None, notes='', **_):
    """The same search, KEPT as one ControlRun row (kind `lqr-tuning`, no design: the law is a gain row on a control-plant)
    holding every candidate."""
    res = lqr_tune(manager, control_plant, period_s, q, r, search, objective, limits, setpoint, t_end)
    if not res.get('ok'):
        return res
    base = 'lqr:%s:tune' % control_plant
    n = _next_run(manager, base)
    best = res['best'] or {}
    fields = dict(name='%s:%d' % (base, n), design_name='', design_rev=0, control_plant_name=control_plant, kind='lqr-tuning',
                  inputs_json=json.dumps(dict(res['inputs'], period_s=res['period_s'], weights=res['weights'], K=res['K'],
                                              setpoint_gain=res['setpoint_gain'], counts=res['counts']), sort_keys=True),
                  metrics_json=json.dumps(best.get('metrics') or {}, sort_keys=True),
                  margins_json=json.dumps(best.get('margins') or {}, sort_keys=True), verdict=res['verdict'],
                  fixed_json='{}', trace_json=json.dumps(res['candidates']),
                  ran_at=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'), notes=notes or '')
    _keep(manager, 'ControlRun', fields, 'controlspace lqr tuning run')
    return dict(res, run=fields['name'])


def _lqg(manager, control_plant, period_s, q, r, w, v, noise_source, integral, qi):
    from controlspace.custom import control_synthesis as SY
    model, facts = linear_model(manager, control_plant)
    if not str(noise_source or '').strip():
        raise ValueError('state noise_source: where w and v came from (a sensor datasheet, a measured variance, a '
                         'tuning choice). They decide how far the estimate trusts the model against the sensor')
    blk = SY.lqg_block(model, _period(period_s), q, r, w, v, integral=integral, qi=qi)
    return model, facts, blk


@read_only
def lqg(manager, control_plant='', period_s=None, q=None, r=None, w=None, v=None, noise_source='', integral=None, qi=None, **_):
    """LQG on a control-plant's linear model from ONE measurement: the controller as a state_space block (a, b, c, d for
    inputs setpoint, measurement), the estimator gain, the controller's and the estimator's poles. Nothing is kept."""
    def run():
        model, facts, blk = _lqg(manager, control_plant, period_s, q, r, w, v, noise_source, integral, qi)
        return dict(ok=True, control_plant=facts['name'], state_names=model['states'],
                    weights=dict(q=q, r=r, w=w, v=v, qi=qi, noise_source=noise_source),
                    **{k: blk[k] for k in blk if k not in ('ad', 'bd', 'c_model')})
    return _answer(run)


def lqg_design(manager, design_name='', control_plant='', period_s=None, q=None, r=None, w=None, v=None, noise_source='',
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
        model, facts, blk = _lqg(manager, control_plant, period_s, q, r, w, v, noise_source, integral, qi)
        prow = next(x for x in _rows(manager, 'ControlPlant') if _g(x, 'name') == control_plant)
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
        why = ('LQG for control-plant %s at %r s: q=%s r=%s w=%s v=%s (%s), integral=%s%s. Controller poles |z| <= %.4f, '
               'estimator poles |z| <= %.4f. The block is linear: with a limit after it the estimate still assumes '
               'the unlimited drive, so a long saturation misleads it (and with integral action, winds it up).'
               % (control_plant, blk['period_s'], json.dumps(q), json.dumps(r), json.dumps(w), json.dumps(v), noise_source,
                  blk['integral'], '' if qi is None else ' qi=%r' % qi,
                  max(math.hypot(*z) for z in blk['controller_poles']), max(math.hypot(*z) for z in blk['estimator_poles'])))
        design = dict(name=design_name, display_name=design_name, description='LQG controller derived from control-plant %s' % control_plant,
                      period_s=blk['period_s'], revision=1, frac_bits=frac_bits, report_every=report_every, control_plant_ref=control_plant,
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
        return dict(ok=True, design=design_name, control_plant=facts['name'], nodes=[n for n, _k, _p, _i in nodes],
                    block_states=blk['block_states'], controller_poles=blk['controller_poles'],
                    estimator_poles=blk['estimator_poles'], notes=why)
    return _answer(run)


def drive_plant(manager, control_plant_name='', source='', phase_resistance_ohm=None, phase_inductance_h=None,
                torque_constant_nm_per_a=None, gear_ratio=None, inertia_kg_m2=None, inertia_side=None, friction=None,
                notes='', **_):
    """The control-plant of a drive unit (motor q-axis, gearbox, inertia), KEPT as a ControlPlant of three named states:
    current (A), velocity (rad/s) and position (rad) of the OUTPUT shaft; the drive is the q-axis voltage (V).
    Every number and where they came from (source) is stated; friction is a number or 'not modelled'."""
    def run():
        from controlspace.custom import control_drive as DR
        if not control_plant_name or not str(source or '').strip():
            raise ValueError('state control_plant_name and source (where the motor and gearbox numbers came from)')
        if any(_g(r, 'name') == control_plant_name for r in _rows(manager, 'ControlPlant')):
            raise ValueError("a ControlPlant named '%s' exists: it is not overwritten" % control_plant_name)
        m = DR.model(phase_resistance_ohm, phase_inductance_h, torque_constant_nm_per_a, gear_ratio, inertia_kg_m2,
                     inertia_side, friction)
        left_out = ('NOT in this model: gearbox efficiency and backlash, Coulomb friction, cogging, the inverter\'s '
                    'delay and voltage limit, saturation of the inductance%s.'
                    % ('; viscous friction (not modelled)' if friction == 'not modelled' else ''))
        _keep(manager, 'ControlPlant', dict(
            name=control_plant_name, display_name=control_plant_name, kind='state_space', input_unit='V', output_unit='rad',
            params_json=json.dumps(dict(a=m['a'], b=m['b'], c=m['c'], time='continuous', states=m['states'])),
            source=source, notes=(left_out + ' ' + str(notes or '')).strip(), is_prior=False,
            provenance_id='controlspace-drive-control-plant'), 'controlspace control-plant')
        return dict(ok=True, control_plant=control_plant_name, states=m['states'], drive='q-axis voltage, V', facts=m['facts'],
                    notes=left_out)
    return _answer(run)


def plant_from_world(manager, control_plant_name='', world_xml='', actuator='', joint='', at='', review_drive=None,
                     review_s=None, input_unit='', output_unit='', keep_world_as='', **_):
    """A control-plant taken from the physics bench: the MuJoCo world linearised about a stated rest point, KEPT as a
    ControlPlant (kind state_space, discrete at the world's timestep) whose source says how it was made, with the
    review that every simplification owes: the same drive step replayed on the world and on the model, and how far
    apart they end. keep_world_as: also keep the world itself as a control-plant (kind mujoco_world) under that name, so
    any design can be tried against the detailed model at any time. Existing control-plants are not overwritten."""
    def run():
        from controlspace.custom import control_linearize as LZ
        if not control_plant_name or not world_xml:
            raise ValueError('state control_plant_name (the new control-plant) and world_xml (the MuJoCo world)')
        have = {_g(r, 'name') for r in _rows(manager, 'ControlPlant')}
        for nm in (control_plant_name, keep_world_as):
            if nm and nm in have:
                raise ValueError("a ControlPlant named '%s' exists: it is not overwritten" % nm)
        if review_drive is None or review_s is None:
            raise ValueError('state review_drive (a drive step, in the actuator\'s unit) and review_s: the model is kept '
                             'only with a replay against the world it simplifies')
        lin = LZ.linearise(world_xml, actuator, joint, at)
        rev = LZ.review(world_xml, actuator, joint, at, lin, _num('review_drive', review_drive), _num('review_s', review_s))
        f = lin['facts']
        src = ('linearised from a MuJoCo %s world (sha256 %s) about rest point %r by %s; actuator %s, joint %s; drive and '
               'position are deviations from the rest drive %r and rest position %r'
               % (f['mujoco'], f['world_sha256'][:16], at, f['method'], actuator, joint, lin['rest']['drive'],
                  lin['rest']['position']))
        notes = ('review: a drive step of %r held %r s moves the world %.6g and the model differs by at most %.3g (%s of '
                 'the motion). The model holds for motions of that size about the rest point; replay again for larger ones.'
                 % (rev['drive'], rev['seconds'], rev['largest_motion'], rev['worst_difference'],
                    'n/a' if rev['relative'] is None else '%.2f %%' % (100 * rev['relative'])))
        _keep(manager, 'ControlPlant', dict(
            name=control_plant_name, display_name=control_plant_name, kind='state_space', input_unit=input_unit, output_unit=output_unit,
            params_json=json.dumps(dict(a=lin['a'], b=lin['b'], c=lin['c'], time='discrete', period_s=lin['period_s'],
                                        states=lin['states'], rest=lin['rest'])),
            source=src, notes=notes, is_prior=False, provenance_id='controlspace-control-plant-from-world'), 'controlspace control-plant')
        if keep_world_as:
            _keep(manager, 'ControlPlant', dict(
                name=keep_world_as, display_name=keep_world_as, kind='mujoco_world', input_unit=input_unit,
                output_unit=output_unit, params_json=json.dumps(dict(world_xml=world_xml, actuator=actuator, joint=joint, at=at)),
                source='the MuJoCo world itself (sha256 %s), stepped by MuJoCo; deviations from rest point %r'
                       % (f['world_sha256'][:16], at), notes='', is_prior=False,
                provenance_id='controlspace-control-plant-from-world'), 'controlspace control-plant')
        return dict(ok=True, control_plant=control_plant_name, world_plant=keep_world_as or None, states=lin['states'],
                    period_s=lin['period_s'], rest=lin['rest'], poles=f['poles'], unstable=f['poles'][0] > 1 + 1e-9,
                    review=rev, source=src)
    return _answer(run)


def _tune(manager, design_name, control_plant, setpoint, t_end, search, objective, limits, measurements):
    from controlspace.custom import control_tune as TU
    design = CS.design_specs(manager, design_name)
    sp, y, act, more = _single(design, measurements)
    if setpoint is None or t_end is None:
        raise ValueError('a search states its setpoint and its duration t_end (s); neither is assumed')
    setpoint, t_end = _num('setpoint', setpoint), _num('t_end', t_end)
    if setpoint == 0 or t_end < 2 * design['period_s']:
        raise ValueError('the setpoint must not be 0 and t_end must cover at least two control periods')
    lim = design['specs'][sp]['params']
    if (lim.get('lo') is not None and setpoint < lim['lo']) or (lim.get('hi') is not None and setpoint > lim['hi']):
        raise ValueError("setpoint %r is outside the design's limits %r..%r" % (setpoint, lim.get('lo'), lim.get('hi')))
    make, facts = plant_factory(manager, control_plant)
    have = make()[1].outputs()
    bad_out = sorted(o for o in more.values() if o not in have)
    if bad_out:
        raise ValueError("control-plant '%s' has no output %s; it measures %s" % (control_plant, ', '.join(bad_out), ', '.join(sorted(have))))
    res = TU.search(design, make, sp, y, act, more, setpoint, t_end, search, objective, limits)
    best, apply, fixed, owners = res['best'], {}, {}, []
    if best is not None:
        apply = dict(best['params'])
        tuned = TU.with_params(design, {(a_['node'], a_['param']): best['params'][a_['key']] for a_ in res['axes']})
        step_limits = {k: v for k, v in res['limits'].items() if k in LIMITS}
        try:
            fixed = _trial(manager, design_name, control_plant, setpoint, t_end, step_limits, more, design=tuned)['fixed']
        except ValueError as exc:                  # the search stands; what fails is the best one's fixed point
            fixed = dict(error=str(exc))
    for a_ in res['axes']:
        spec = design['specs'][a_['node']]
        places = {tuple(x['path']) for x in design['specs'].values() if x['inside'] == spec['inside']}
        owners.append(dict(key=a_['key'], design=spec['inside'], node=a_['node'].rsplit('/', 1)[-1], param=a_['param'],
                           now=spec['params'][a_['param']], uses_in_stack=len(places),
                           design_rev=next((int(_g(r, 'revision') or 0) for r in _rows(manager, 'ControlDesign')
                                            if _g(r, 'name') == spec['inside']), 0)))
    return dict(ok=True, design=design['name'], design_rev=design['revision'], period_s=design['period_s'], control_plant=facts,
                inputs=dict(setpoint=setpoint, t_end=t_end, search=search, objective=objective, limits=res['limits'],
                            measurements=more),
                axes=res['axes'], owners=owners, counts=res['counts'], map=res['map'], best=best,
                nearest_miss=res['nearest_miss'], apply=apply, fixed=fixed,
                no_best=res['no_best'],
                verdict='' if not res['limits'] else 'met' if res['counts']['met'] else 'missed', candidates=res['candidates'])


@read_only
def tune(manager, design_name='', control_plant='', setpoint=None, t_end=None, search=None, objective='', limits=None,
         measurements=None, **_):
    """Search numbers of a design (gains, limits) against a ControlPlant by the step metrics. Every combination of
    the stated values is run and returned with what it did; `best` is the one with the smallest objective among
    those that meet the limits, `apply` its numbers. Nothing is kept and the design is not changed."""
    return _answer(lambda: _tune(manager, design_name, control_plant, setpoint, t_end, search, objective, limits, measurements))


def tune_record(manager, design_name='', control_plant='', setpoint=None, t_end=None, search=None, objective='', limits=None,
                measurements=None, notes='', **_):
    """The same search, KEPT as one ControlRun row (kind `tuning`) holding every candidate, whether any met the
    limits or not: the candidates that missed or diverged are the map of what does not work."""
    res = tune(manager, design_name, control_plant, setpoint, t_end, search, objective, limits, measurements)
    if not res.get('ok'):
        return res
    base = '%s@%d:%s:tune' % (res['design'], res['design_rev'], control_plant)
    n = _next_run(manager, base)
    best = res['best'] or {}
    fields = dict(name='%s:%d' % (base, n), design_name=res['design'], design_rev=res['design_rev'], control_plant_name=control_plant,
                  kind='tuning', inputs_json=json.dumps(dict(res['inputs'], owners=res['owners'], apply=res['apply'], no_best=res['no_best'],
                                                             counts=res['counts']), sort_keys=True),
                  metrics_json=json.dumps(best.get('metrics') or {}, sort_keys=True),
                  margins_json=json.dumps(best.get('margins') or {}, sort_keys=True), verdict=res['verdict'],
                  fixed_json=json.dumps(res['fixed'], sort_keys=True), trace_json=json.dumps(res['candidates']),
                  ran_at=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'), notes=notes or '')
    _keep(manager, 'ControlRun', fields, 'controlspace tuning run')
    return dict(res, run=fields['name'])


def tune_apply(manager, run_name='', **_):
    """Put a kept tuning run's best numbers into the design's rows. Each number goes to the design that OWNS its
    node (a layer inside the stack may be another design, shared by other stacks: the answer names every design
    changed), and the revision goes up by one on the tuned design, on each design changed, and on every other
    design that holds a changed one as a component (their firmware changes too). Several numbers of one node are
    written together. Refused, with nothing changed: when the run has no best candidate; when the tuned design, an
    owning design or a tuned number changed since the run; when a changed design is used more than once in the
    stack and the search changed it in one place only."""
    def run():
        row = next((r for r in _rows(manager, 'ControlRun') if _g(r, 'name') == run_name), None)
        if row is None or _g(row, 'kind') != 'tuning':
            raise ValueError("no kept tuning run named '%s'" % run_name)
        asked = json.loads(_g(row, 'inputs_json') or '{}')
        apply, owners = asked.get('apply') or {}, asked.get('owners') or []
        if not apply:
            raise ValueError("tuning run '%s' has no best candidate (%s): there is nothing to apply. Its candidates "
                             'are kept' % (run_name, asked.get('no_best') or 'none met its limits'))
        top = _g(row, 'design_name')
        now = CS.design_specs(manager, top)
        if now['revision'] != _g(row, 'design_rev'):
            raise ValueError("design '%s' is at revision %d; the run tuned revision %d: search again"
                             % (top, now['revision'], _g(row, 'design_rev')))
        for o in owners:
            if o['design'] != top and o.get('uses_in_stack', 1) > 1:
                raise ValueError("design '%s' is used %d times in this stack and the search changed it in one place "
                                 "only (%s): applying would change every use, a stack that was never tried. Nothing was "
                                 'changed' % (o['design'], o['uses_in_stack'], o['key']))
        for o in owners:
            rev = next((int(_g(r, 'revision') or 0) for r in _rows(manager, 'ControlDesign') if _g(r, 'name') == o['design']), None)
            if 'design_rev' in o and rev != o['design_rev']:
                raise ValueError("design '%s' is at revision %s; the run tuned it at revision %d: search again. Nothing "
                                 'was changed' % (o['design'], rev, o['design_rev']))
        changed, nodes = [], {}
        for o in owners:                                           # check everything first, write after
            key = (o['design'], o['node'])
            if key not in nodes:
                node = next((r for r in _rows(manager, 'ControlNode')
                             if _g(r, 'design_name') == o['design'] and _g(r, 'name') == o['node']), None)
                if node is None:
                    raise ValueError("node '%s' of design '%s' is gone; nothing was changed" % (o['node'], o['design']))
                nodes[key] = (node, json.loads(_g(node, 'params_json') or '{}'))
            params = nodes[key][1]
            if params.get(o['param']) != o['now']:
                raise ValueError("%s.%s of design '%s' is %r now, not the %r the run started from; nothing was changed"
                                 % (o['node'], o['param'], o['design'], params.get(o['param']), o['now']))
        for o in owners:                                           # several numbers of ONE node go into one write
            nodes[(o['design'], o['node'])][1][o['param']] = apply[o['key']]
            changed.append(dict(design=o['design'], node=o['node'], param=o['param'], was=o['now'], now=apply[o['key']]))
        for node, params in nodes.values():
            _set(node, 'params_json', json.dumps(params))
        users, grew = {top} | {o['design'] for o in owners}, True
        while grew:                                                # every design that holds a changed one as a component
            grew = False
            for r in _rows(manager, 'ControlNode'):
                if _g(r, 'kind') == 'component' and json.loads(_g(r, 'params_json') or '{}').get('design') in users \
                        and _g(r, 'design_name') not in users:
                    users.add(_g(r, 'design_name'))
                    grew = True
        revs = {}
        for name in sorted(users):
            d = next(r for r in _rows(manager, 'ControlDesign') if _g(r, 'name') == name)
            _set(d, 'revision', int(_g(d, 'revision') or 0) + 1)
            revs[name] = int(_g(d, 'revision'))
        try:
            from polariApiServer.persist_debounce import schedule_persist
            schedule_persist(manager, reason='controlspace tuning applied')
        except Exception:                                      # noqa: BLE001 - a stub manager cannot persist
            pass
        return dict(ok=True, run=run_name, changed=changed, revisions=revs,
                    note='firmware built from an earlier revision of these designs reports that revision; rebuild it')
    return _answer(run)


def _set(row, key, value):
    if isinstance(row, dict):
        row[key] = value
    else:
        setattr(row, key, value)


@read_only
def drive_unit_link(manager, binding_name='', setpoint=None, t_end=None, silent_at_s=None, **_):
    """A can-drive-unit ControlBinding tried against its twin THROUGH THE GATEWAY: the command goes down as the standing
    frame a real device gets, the gateway (control_gateway) turns it into CAN frames on a bus (control_can_bus, a
    local socket pair carrying the kernel's own frame layout), the simulated drive unit the binding's `twin` entry states
    answers, and the report comes back up as standing frames. The gateway and the link are the code that drives a
    real unit; only the far end of the bus differs.
    silent_at_s: the gateway stops at that time (it crashed, the cable was cut) while the drive unit goes on: what the
    drive unit's own command lease then does, and where the shaft ends."""
    def run():
        from controlspace.custom import control_can_bus as BUS
        from controlspace.custom import control_device as DEV
        from controlspace.custom import control_gateway as GW
        from controlspace.custom import control_state as ST
        if setpoint is None or t_end is None:
            raise ValueError('state the setpoint (the step, rad of the output shaft) and t_end (how long to run, s)')
        sp, T = _num('setpoint', setpoint), _num('t_end', t_end)
        if T <= 0:
            raise ValueError('t_end must be above 0')
        quiet = None if silent_at_s is None else _num('silent_at_s', silent_at_s)
        if quiet is not None and not 0 < quiet < T:
            raise ValueError('silent_at_s must lie between 0 and t_end')
        b = GW.read_binding(manager, binding_name)
        near, far = BUS.pair()
        try:
            gw = GW.DriveUnitGateway(near, {b['device_id']: GW.link_of(b, 1)})
            seg = GW.twin_segment(manager, [binding_name], far)
            link, drive_unit, dt = gw.links[b['device_id']], seg.drive_units[0], gw.period
            parser, reports = DEV.new_parser(), []
            for _ in range(int(round(1.0 / dt))):               # the link's start: it asks the drive unit what it is
                gw.tick()
                seg.pump(dt)
                if link.phase in ('ready', 'unsupported'):
                    break
            if link.phase != 'ready':
                raise ValueError("the link did not come ready on drive unit %d: %s" % (link.node, link.lost or link.phase))
            start_s = gw.ticks * dt
            gw.receive(DEV.command_frame(gw.spec, 1, ST.command(b['loop_name'], 1, setpoint=sp, enable=True),
                                         device_id=b['device_id']))
            answer = link.state['last_command_result']
            if answer != 'applied':
                raise ValueError('the command was answered %s (the travel the design states is %g to %g rad)'
                                 % (answer, b['limits'][0], b['limits'][1]))
            trace, stop, t_open, p_quiet = [], None, None, None
            for k in range(int(round(T / dt))):
                t = k * dt
                if quiet is None or t < quiet - 1e-12:
                    for r in DEV.read_reports(parser, gw.spec, gw.tick()):
                        reports.append(r)
                        trace.append(dict(t=t, r=sp, y=r['measurement'], u=r['output']))
                elif p_quiet is None:
                    p_quiet, v_quiet, bridge_was = drive_unit.read(), drive_unit.read.outputs()['velocity'], drive_unit.bridge
                seg.pump(dt)
                if p_quiet is not None and t_open is None and not drive_unit.bridge:
                    t_open = (k + 1) * dt - quiet
            if quiet is not None:
                lo, hi = b['limits']
                stop = dict(silent_at_s=quiet, velocity_then_rad_s=v_quiet, bridge_was_closed=bridge_was,
                            lease_s=drive_unit.lease_s, bridge_open_after_s=t_open, travel_after_rad=drive_unit.read() - p_quiet,
                            final_position_rad=drive_unit.read(), inside_travel=lo <= drive_unit.read() <= hi,
                            unit_fault=[n for bit, n in sorted(GW.CAN.FAULTS.items()) if drive_unit.fault & bit])
            last = reports[-1]
            m = CS.step_metrics(trace) if len(trace) > 1 else {}
            stride = max(1, int(math.ceil(len(trace) / float(TRACE_POINTS))))
            return dict(ok=True, binding=binding_name, design=b['design']['name'], loop=b['loop_name'],
                        inputs=dict(setpoint=sp, t_end=T, silent_at_s=quiet), start_s=start_s, drive_unit=link.facts(),
                        confirmed=ST.confirmed(last, 1, 1), report=last, metrics=m, stop=stop,
                        bus=dict(gateway=near.counts(), far_end=far.counts()),
                        trace=[dict(t=round(p_['t'], 9), y=p_['y'], u=p_['u']) for p_ in trace[::stride]])
        finally:
            near.close()
            far.close()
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


@read_only
def program(manager, design_name='', **_):
    """cs-12: the design as a PROGRAM for a device's interpreter (controlspace.custom.control_vm): the bytes a running
    firmware loads in place of its controller, with what a device must hold to run them and how many parts carry
    them. The same integer program the compile door renders as C; nothing is sent by this door."""
    def run():
        from controlspace.custom import control_fixed as FX
        from controlspace.custom import control_vm as VM
        design = CS.design_specs(manager, design_name)
        if design.get('frac_bits') is None:
            raise ValueError("design '%s' does not state frac_bits: the fixed-point format is not guessed" % design['name'])
        prog = FX.compile_design(design, int(design['frac_bits']))
        img = VM.image(prog, design_rev=int(design['revision']))
        m = VM.Machine(img)
        return dict(ok=True, design=design['name'], revision=design['revision'], frac_bits=prog['frac_bits'], period_s=prog['period_s'],
                    bytes=len(img), image_hex=img.hex(), crc32='%08x' % int.from_bytes(img[-4:], 'little'), needs=VM.needs(img),
                    inputs=[dict(slot=i, kind=k, lo=lo, hi=hi) for i, (k, (lo, hi)) in enumerate(zip(m.input_kinds, m.input_limits))],
                    outputs=len(prog['outputs']), parts=2 + -(-len(img) // VM.PART_DATA_MAX), part_bytes=VM.PART_DATA_MAX,
                    coefficients=prog['coefficients'], notes=prog['notes'])
    return _answer(run)
