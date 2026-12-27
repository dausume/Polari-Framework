"""
@module controlspace.custom.control_analyses

cs-4a (CONTROL_SPACE_PLAN): the control space's DOORS, the house way: each is an analysis callable (a row of
AnalysisDefinition, with a one-call SolutionDefinition beside it), run through the generic solution door. There is
no module API class.

  validate(design_name)                          is the diagram a runnable loop, and in what order        read-only
  step_response(design_name, plant, setpoint,    the design against a ControlPlant: metrics, margins       read-only
                t_end, limits)                   against stated limits, fixed point against float
  step_response_record(...)                      the same, and the trial is KEPT as a ControlRun row       writes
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

PLANT_KINDS = {'first_order': ('gain', 'tau_s'), 'mass_damper': ('mass', 'damping')}
PLANT_OPTIONAL = {'first_order': ('y0',), 'mass_damper': ('load', 'x0', 'v0')}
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
    from controlspace.controlspace_basis import ControlRun
    base = '%s@%d:%s' % (res['design'], res['design_rev'], plant)
    n = 1 + sum(1 for r in _rows(manager, 'ControlRun') if str(_g(r, 'name', '')).startswith(base + ':'))
    fields = dict(name='%s:%d' % (base, n), design_name=res['design'], design_rev=res['design_rev'], plant_name=plant,
                  kind='step-response', inputs_json=json.dumps(res['inputs'], sort_keys=True),
                  metrics_json=json.dumps(res['metrics'], sort_keys=True),
                  margins_json=json.dumps(res['margins'], sort_keys=True), verdict=res['verdict'],
                  fixed_json=json.dumps(res['fixed'], sort_keys=True), trace_json=json.dumps(res['trace']),
                  ran_at=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'), notes=notes or '')
    if isinstance(manager, SimpleNamespace):
        if getattr(manager, 'objectTables', None) is None:
            manager.objectTables = {}
        manager.objectTables.setdefault('ControlRun', {})[fields['name']] = SimpleNamespace(**fields)
    else:
        ControlRun(manager=manager, **fields)
        try:
            from polariApiServer.persist_debounce import schedule_persist
            schedule_persist(manager, reason='controlspace step-response run')
        except Exception:                                      # noqa: BLE001 - a stub manager cannot persist
            pass
    return dict(res, run=fields['name'])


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
