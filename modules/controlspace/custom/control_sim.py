"""
@module controlspace.custom.control_sim

cs-1 (CONTROL_SPACE_PLAN): the CONTROL SPACE, a no-code design space for controllers, in the shape of the other
spaces (hwdigital's logic blocks): a ControlDesign row and its ControlNode rows (kind, params_json, inputs_json), a
shared validator, and a reference evaluator that the firmware build and the twin must both agree with.

A design is a block diagram evaluated once per control period, in dependency order. The loop closes OUTSIDE the
diagram, through the control-plant (a drive, a MuJoCo joint, a bench rig), so the diagram itself has no cycles.

Node kinds (NODE_KINDS):
  setpoint      an input: the commanded value (from a state object's command fields). params: lo, hi (optional
                limits a command is checked against), unit
  measurement   an input: a telemetry value (position, velocity, current, force). params: unit
  feedforward   an input: a computed value added without feedback (a predicted torque from the twin). params: unit
  sum           sum_i signs[i] * input_i. params: signs (one of +1 / -1 per input)
  gain          k * input. params: k
  pid           input is the error. u = kp e + ki I + kd D, with I the integral of e and D the (filtered) derivative.
                params: kp, ki, kd, n (derivative filter, 1/s; absent = unfiltered), out_min, out_max.
                Anti-windup: while the output with this period's addition to the integral would pass a limit in
                the error's direction, the integral is not advanced and the output IS that limit (so a loop held
                against its limit gives the whole of it, not up to one addition less).
                A SECOND input, when given, is the upper limit FOR THIS PERIOD, in the output's unit (a current cap
                that falls with speed, a torque the twin allows now): the output is held to
                out_min .. min(out_max, that input), and the anti-windup sees that limit, so the integral does not
                run on while something outside holds the output back. out_max stays the limit that is never passed;
                a limit input below out_min gives out_min.
  limit         clamp to [lo, hi]. params: lo, hi
  rate_limit    the output moves toward the input by at most per_s * dt. params: per_s
  lowpass       first order, time constant tau_s (backward Euler). params: tau_s
  deadband      0 inside +-width / 2, shifted outside. params: width
  output        the value sent to an actuator. params: actuator, unit

Every parameter a kind needs must be given: there are no default gains.

Pure: rows in, numbers out. Rows are read as hwdigital reads its own (manager.objectTables[class][name]).
"""
import json
import math

NODE_KINDS = ('setpoint', 'measurement', 'feedforward', 'sum', 'gain', 'pid', 'limit', 'rate_limit', 'lowpass',
              'deadband', 'state_space', 'component', 'output')
INPUT_KINDS = ('setpoint', 'measurement', 'feedforward')
#: kind -> (required params, number of inputs: an int, or None for "one or more")
SHAPE = {
    'setpoint': ((), 0), 'measurement': ((), 0), 'feedforward': ((), 0),
    'sum': (('signs',), None), 'gain': (('k',), 1),
    'pid': (('kp', 'ki', 'kd', 'out_min', 'out_max'), (1, 2)),   # 2: the second is this period's upper limit
    'limit': (('lo', 'hi'), 1), 'rate_limit': (('per_s',), 1), 'lowpass': (('tau_s',), 1),
    'deadband': (('width',), 1), 'output': (('actuator',), 1),
    # cs-5a: a linear block in state-space form, DISCRETE time at the design's period (see state_space_shape)
    'state_space': (('a', 'b', 'c', 'd'), None),
    # cs-6: another design used as one block (see expand_components); never reaches the evaluators
    'component': (('design', 'ports'), None),
}


def _rows(manager, cls):
    t = (getattr(manager, 'objectTables', {}) or {}).get(cls, {}) or {}
    return list(t.values()) if isinstance(t, dict) else list(t)


def load_design(manager, design_name):
    design = next((d for d in _rows(manager, 'ControlDesign') if getattr(d, 'name', '') == design_name), None)
    if design is None:
        raise ValueError("no ControlDesign named '%s'" % design_name)
    nodes = [n for n in _rows(manager, 'ControlNode') if getattr(n, 'design_name', '') == design_name]
    if not nodes:
        raise ValueError("design '%s' has no ControlNode rows" % design_name)
    return design, sorted(nodes, key=lambda n: n.name)


def check_params(name, kind, params, n_inputs):
    """The checks on one node's numbers (also run on every candidate of a tuning search)."""
    for k, v in params.items():
        if isinstance(v, (int, float)) and not isinstance(v, bool) and not math.isfinite(v):
            raise ValueError("node '%s': %s is not finite" % (name, k))
    if kind == 'sum' and (len(params['signs']) != n_inputs or any(s not in (1, -1) for s in params['signs'])):
        raise ValueError("node '%s': signs must be +1 or -1, one per input" % name)
    for lo, hi in (('lo', 'hi'), ('out_min', 'out_max')):
        if lo in params and hi in params and params[lo] is not None and params[hi] is not None \
                and params[lo] > params[hi]:
            raise ValueError("node '%s': %s is above %s" % (name, lo, hi))
    if kind in ('lowpass',) and params['tau_s'] < 0 or kind == 'rate_limit' and params['per_s'] < 0 \
            or kind == 'deadband' and params['width'] < 0:
        raise ValueError("node '%s': a negative %s" % (name, {'lowpass': 'tau_s', 'rate_limit': 'per_s',
                                                                   'deadband': 'width'}[kind]))
    if kind == 'state_space':
        state_space_shape(name, params, n_inputs)


def node_spec(node):
    """Normalize one row -> {name, kind, params, inputs}; refuses an unknown kind, a missing parameter, a wrong
    number of inputs, a non-finite number."""
    kind = getattr(node, 'kind', '')
    if kind not in NODE_KINDS:
        raise ValueError("node '%s': unknown kind '%s' (kinds: %s)" % (node.name, kind, ', '.join(NODE_KINDS)))
    params = json.loads(getattr(node, 'params_json', '{}') or '{}')
    inputs = json.loads(getattr(node, 'inputs_json', '[]') or '[]')
    need, n_in = SHAPE[kind]
    missing = [p for p in need if p not in params]
    if missing:
        raise ValueError("node '%s' (%s) is missing %s: no default is assumed" % (node.name, kind, ', '.join(missing)))
    if (n_in is None and not inputs) or (isinstance(n_in, int) and len(inputs) != n_in) \
            or (isinstance(n_in, tuple) and len(inputs) not in n_in):
        raise ValueError("node '%s' (%s) takes %s input(s), has %d" % (
            node.name, kind, 'one or more' if n_in is None else n_in if isinstance(n_in, int)
            else ' or '.join(str(c) for c in n_in), len(inputs)))
    check_params(node.name, kind, params, len(inputs))
    return dict(name=node.name, kind=kind, params=params, inputs=inputs)


STATE_SPACE_MAX = (16, 8)        # states, inputs: what one node may hold (the firmware's cost grows as n x (n + m))


def state_space_shape(name, p, n_in):
    """A state_space node's matrices, checked -> (n, m). The block is DISCRETE time at the design's period:
        y[k]   = c . x[k] + d . u[k]          (one output: c is a row of n numbers, d a row of m)
        x[k+1] = a x[k] + b u[k]              (a is n x n, b is n x m; u = the node's inputs, in order)
    x starts at x0 (n numbers) when stated, else at zero, and returns there on reset. A controller, an estimator
    with its controller (LQG) and a filter are all this one block; what its numbers mean is the designer's."""
    def mat(key, rows, cols):
        v = p[key]
        if rows == 1 and isinstance(v, list) and v and not isinstance(v[0], list):
            v = [v]
        ok = isinstance(v, list) and len(v) == rows and all(
            isinstance(r, list) and len(r) == cols and all(
                isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) for x in r) for r in v)
        if not ok:
            raise ValueError("node '%s': %s must be %d row(s) of %d finite number(s)" % (name, key, rows, cols))
        return [[float(x) for x in r] for r in v]
    a = p['a']
    n = len(a) if isinstance(a, list) else 0
    if not 1 <= n <= STATE_SPACE_MAX[0] or not 1 <= n_in <= STATE_SPACE_MAX[1]:
        raise ValueError("node '%s': a state_space block holds 1..%d states and takes 1..%d inputs (has %d, %d)"
                         % (name, STATE_SPACE_MAX[0], STATE_SPACE_MAX[1], n, n_in))
    p['a'], p['b'], p['c'], p['d'] = mat('a', n, n), mat('b', n, n_in), mat('c', 1, n)[0], mat('d', 1, n_in)[0]
    if p.get('x0') is not None:
        p['x0'] = mat('x0', 1, n)[0]
    return n, n_in


COMPONENT_DEPTH = 8
EVERY_MAX = 10000          # the slowest layer of a stack runs at most this many times slower than the fastest


def as_number(v):
    """a number or None, also when it came back as text: a field whose default is None gets a TEXT column, so after a restart 15 is '15' (econ, on a live boot, 2026-12-31). Other words stay, and are refused where they are read"""
    if not isinstance(v, str):
        return v
    try:
        n = float(v)
    except ValueError:
        return None if v.strip() in ('', 'None') else v
    return int(n) if '.' not in v and 'e' not in v.lower() and n == n and abs(n) != float('inf') else n


def _own_specs(manager, design_name):
    design, nodes = load_design(manager, design_name)
    period = float(as_number(getattr(design, 'period_s', 0)) or 0)
    if not period > 0:
        raise ValueError("design '%s' has no control period (period_s)" % design_name)
    specs = {}
    for n in nodes:
        sp = node_spec(n)
        if sp['name'] in specs:
            raise ValueError("two nodes are named '%s'" % sp['name'])
        if '/' in sp['name']:
            raise ValueError("node '%s': '/' is kept for the path of a node inside a component" % sp['name'])
        specs[sp['name']] = sp
    return design, period, specs


def expand_components(manager, design_name, _stack=()):
    """cs-6: a design with every `component` node replaced by the nodes of the design it names -> (design row, period,
    flat specs, layer tree).

    A component node uses ANOTHER DESIGN as one block: params `design` (its name), `ports` (that design's input nodes,
    one per input of this node, in order) and, when it has several outputs, `output` (which one this node gives).
    Inside, every node is named `<component node>/<its own name>`, to any depth, so a signal anywhere in the stack has
    one name and can be recorded in any trial. Each input of the inner design becomes a pass-through of the signal
    wired to it, or a LIMIT when the inner design states lo / hi for it (an inner loop's setpoint limit still holds
    when an outer loop drives it). The inner design's output node becomes a pass-through under the component node's
    own name; its actuator is not used (the outermost design's outputs drive the actuators).
    Each design keeps ITS OWN period (design_specs turns the periods into rates: see there).
    Refused: a design inside itself, a port that is not an input of the inner design or is left unwired."""
    if design_name in _stack:
        raise ValueError('design %s contains itself (%s)' % (design_name, ' > '.join(_stack + (design_name,))))
    if len(_stack) >= COMPONENT_DEPTH:
        raise ValueError('components nested deeper than %d: %s' % (COMPONENT_DEPTH, ' > '.join(_stack)))
    design, period, specs = _own_specs(manager, design_name)
    flat, tree = {}, dict(design=design_name, revision=int(getattr(design, 'revision', 0) or 0), period_s=period,
                          nodes=[], components=[])
    for name, sp in specs.items():
        if sp['kind'] != 'component':
            flat[name] = dict(sp, path=[], inside=design_name, period=period)
            tree['nodes'].append(name)
            continue
        p = sp['params']
        _d, cperiod, cflat, ctree = expand_components(manager, p['design'], _stack + (design_name,))
        c_in = [n for n, c in cflat.items() if c['kind'] in INPUT_KINDS and not c['path']]
        c_out = [n for n, c in cflat.items() if c['kind'] == 'output' and not c['path']]
        ports = list(p['ports'])
        if len(ports) != len(sp['inputs']) or len(set(ports)) != len(ports):
            raise ValueError("component '%s': ports must name one input of %s per wire, each once" % (name, p['design']))
        if sorted(ports) != sorted(c_in):
            raise ValueError("component '%s': design %s has inputs %s; ports wires %s (every input is wired, none is "
                             "invented)" % (name, p['design'], ', '.join(sorted(c_in)), ', '.join(sorted(ports))))
        which = p.get('output')
        if which is None and len(c_out) == 1:
            which = c_out[0]
        if which not in c_out:
            raise ValueError("component '%s': state output, one of %s" % (name, ', '.join(c_out)))
        wire = dict(zip(ports, sp['inputs']))
        pre = lambda n: '%s/%s' % (name, n)
        for n, c in cflat.items():
            c2 = dict(c, name=pre(n), inputs=[pre(i) for i in c['inputs']], path=[name] + c['path'])
            if n in wire:                       # an input of the inner design: the wired signal, limited if it says so
                ip = c['params']
                if ip.get('lo') is not None and ip.get('hi') is not None:
                    c2.update(kind='limit', params=dict(lo=ip['lo'], hi=ip['hi'], unit=ip.get('unit'), port_of=c['kind']))
                else:
                    c2.update(kind='sum', params=dict(signs=[1], unit=ip.get('unit'), port_of=c['kind']))
                c2['inputs'] = [wire[n]]
            elif c['kind'] == 'output' and not c['path']:
                if n != which:
                    continue                     # an output of the inner design this component does not use
                c2.update(name=name, kind='sum', params=dict(signs=[1], unit=c['params'].get('unit'), port_of='output'),
                          path=[])
                c2['inside'] = design_name          # the alias keeps the INNER period: it carries the inner loop's output
            flat[c2['name']] = c2
        tree['nodes'].append(name)
        tree['components'].append(dict(ctree, node=name, ports=wire, output=which))
    return design, period, flat, tree


def design_specs(manager, design_name):
    """The validated design -> dict(name, period_s, specs, order, inputs, outputs, layers). Components are expanded
    (expand_components), so what comes back is one flat diagram whatever the depth. Refuses: a dangling input, a
    cycle (the loop must close through the control-plant), no output, no period."""
    design, period, specs, tree = expand_components(manager, design_name)
    for s in specs.values():
        for src in s['inputs']:
            if src not in specs:
                raise ValueError("node '%s' reads '%s' which is not a node of this design" % (s['name'], src))
            if specs[src]['kind'] == 'output':
                raise ValueError("node '%s' reads the output '%s': an output goes to an actuator only" % (
                    s['name'], src))
    order, done, left = [], set(), sorted(specs)
    while left:
        ready = [n for n in left if all(i in done for i in specs[n]['inputs'])]
        if not ready:
            raise ValueError("the diagram has a cycle among %s: a loop closes through the control-plant, not inside the "
                             "diagram" % ', '.join(left))
        order += ready
        done.update(ready)
        left = [n for n in left if n not in done]
    outputs = [n for n in order if specs[n]['kind'] == 'output']
    if not outputs:
        raise ValueError("design '%s' has no output node" % design_name)
    acts = [specs[n]['params']['actuator'] for n in outputs]
    if len(set(acts)) != len(acts):
        raise ValueError("two outputs drive the same actuator")
    # ---- rates (cs-6b). The stack steps at its FASTEST layer's period; a node of a slower layer is evaluated every
    # `every`-th step and holds its value between (and uses its own layer's period as its dt). The outermost
    # design's inputs are wires: always the latest sample. An output follows the rate of what it reads, so a fast
    # inner loop under a slow outer design still drives the actuator at its own rate.
    base = min(s['period'] for s in specs.values())
    def periods(t):
        return [(t['design'], t['period_s'])] + [x for c in t['components'] for x in periods(c)]
    for dn, per in periods(tree):
        k = per / base
        if abs(k - round(k)) > 1e-9 * k or round(k) > EVERY_MAX:
            raise ValueError("design %s runs at %r s, which is not a whole number (up to %d) of the stack's fastest "
                             "period %r s" % (dn, per, EVERY_MAX, base))
    for n in order:
        s = specs[n]
        if s['kind'] in INPUT_KINDS and not s['path']:
            s['period'] = base
        elif s['kind'] == 'output':
            s['period'] = specs[s['inputs'][0]]['period']
        k = s['period'] / base
        if abs(k - round(k)) > 1e-9 * k or round(k) > EVERY_MAX:
            raise ValueError("node '%s' (in design %s) runs at %r s, which is not a whole number (up to %d) of the "
                             "stack's fastest period %r s" % (n, s['inside'], s['period'], EVERY_MAX, base))
        s['every'], s['dt'] = int(round(k)), s['period']
    return dict(name=design_name, period_s=base, own_period_s=period, specs=specs, order=order, layers=tree,
                rates=sorted({s['every'] for s in specs.values()}),
                revision=int(getattr(design, 'revision', 0) or 0), frac_bits=as_number(getattr(design, 'frac_bits', None)),
                report_every=as_number(getattr(design, 'report_every', None)),
                inputs=[n for n in order if specs[n]['kind'] in INPUT_KINDS], outputs=outputs)


class Controller:
    """The reference evaluator of one design: step() once per control period. Firmware generated from the same
    design, and the twin, must give the same outputs for the same inputs (the comparison is the test of both)."""

    def __init__(self, design):
        self.design = design
        self.dt = design['period_s']
        self.reset()

    def reset(self):
        self.state = {n: {} for n in self.design['order']}
        self.values = {}
        self.ticks = 0

    def integral_out(self, actuator):
        """The integral part of the output to `actuator`: what the pid that feeds that output directly has built up
        against a steady load. 0.0 for a design with no such pid. As the fixed-point controllers' integral_out."""
        d = self.design
        out = next(n for n in d['outputs'] if d['specs'][n]['params']['actuator'] == actuator)
        src = d['specs'][out]['inputs'][0]
        if d['specs'][src]['kind'] != 'pid':
            return 0.0
        return d['specs'][src]['params']['ki'] * self.state[src].get('i', 0.0)

    def step(self, inputs):
        """inputs: {input node name: value}. Every input node must be given (a missing measurement is refused,
        never read as 0). -> {actuator: value}."""
        d, v, dt = self.design, {}, self.dt
        missing = [n for n in d['inputs'] if n not in inputs or inputs[n] is None]
        if missing:
            raise ValueError('no value for input(s): %s' % ', '.join(missing))
        for n in d['order']:
            s = d['specs'][n]
            p, st = s['params'], self.state[n]
            if s.get('every', 1) > 1 and self.ticks % s['every']:
                v[n] = self.values[n]                    # a slower layer's node between its own periods: held
                continue
            dt = s.get('dt', self.dt)
            x = [v[i] for i in s['inputs']]
            k = s['kind']
            if k in INPUT_KINDS:
                y = float(inputs[n])
                if not math.isfinite(y):
                    raise ValueError("input '%s' is not finite" % n)
            elif k == 'sum':
                y = sum(sg * xi for sg, xi in zip(p['signs'], x))
            elif k == 'gain':
                y = p['k'] * x[0]
            elif k == 'pid':
                e = x[0]
                i_ = st.get('i', 0.0)
                if p['kd']:
                    raw = 0.0 if 'e' not in st else (e - st['e']) / dt
                    nf = p.get('n')
                    dterm = raw if not nf else st.get('d', 0.0) + (raw - st.get('d', 0.0)) * (nf * dt / (1 + nf * dt))
                else:
                    dterm = 0.0
                i_try = i_ + e * dt
                u = p['kp'] * e + p['ki'] * i_try + p['kd'] * dterm
                lo, hi = p['out_min'], p['out_max']
                if len(x) == 2:                                             # this period's upper limit, from an input
                    hi = x[1] if hi is None else min(hi, x[1])
                    if lo is not None and hi < lo:
                        hi = lo
                sat_hi, sat_lo = hi is not None and u > hi, lo is not None and u < lo
                if not ((sat_hi and e > 0) or (sat_lo and e < 0)):
                    i_ = i_try              # else the integral is held (anti-windup) and the output is AT the limit
                y = hi if hi is not None and u > hi else lo if lo is not None and u < lo else u
                st.update(i=i_, e=e, d=dterm, saturated=bool(y != u))
            elif k == 'limit':
                y = min(max(x[0], p['lo']), p['hi'])
            elif k == 'rate_limit':
                prev = st.get('y', x[0])
                y = prev + min(max(x[0] - prev, -p['per_s'] * dt), p['per_s'] * dt)
                st['y'] = y
            elif k == 'lowpass':
                prev = st.get('y', x[0])
                y = prev + (x[0] - prev) * (dt / (p['tau_s'] + dt))
                st['y'] = y
            elif k == 'deadband':
                h = p['width'] / 2.0
                y = 0.0 if abs(x[0]) <= h else x[0] - math.copysign(h, x[0])
            elif k == 'state_space':
                xs = st.get('x') or list(p.get('x0') or [0.0] * len(p['a']))
                y = sum(ci * xi for ci, xi in zip(p['c'], xs)) + sum(di * ui for di, ui in zip(p['d'], x))
                st['x'] = [sum(aij * xj for aij, xj in zip(ar, xs)) + sum(bij * uj for bij, uj in zip(br, x))
                           for ar, br in zip(p['a'], p['b'])]
            else:   # output
                y = x[0]
            v[n] = y
        self.values, self.ticks = v, self.ticks + 1
        return {d['specs'][n]['params']['actuator']: v[n] for n in d['outputs']}

    def telemetry(self):
        """What the loop reports beside its outputs: every pid's error, integral and saturation flag."""
        return {n: dict(error=st['e'], integral=st['i'], saturated=st['saturated'])
                for n, st in self.state.items() if 'e' in st}


# ---------------------------------------------------------------- control-plants for bench runs

def _reader(primary, outputs):
    """A control-plant's read(): the primary measurement, with read.outputs() -> every named quantity it can measure."""
    def read():
        return primary()
    read.outputs = outputs
    return read


def first_order(gain, tau_s, y0=0.0):
    """tau y' = -y + gain u. Stepped exactly over a period with u held (zero-order hold)."""
    st = dict(y=y0)

    def step(u, dt):
        a = math.exp(-dt / tau_s)
        st['y'] = a * st['y'] + (1 - a) * gain * u
        return st['y']
    return step, _reader(lambda: st['y'], lambda: dict(output=st['y']))


def mass_damper(mass, damping, x0=0.0, v0=0.0, load=0.0, substeps=50):
    """mass x'' = u - damping x' - load. Semi-implicit Euler with substeps; returns position."""
    st = dict(x=x0, v=v0)

    def step(u, dt):
        h = dt / substeps
        for _ in range(substeps):
            st['v'] += h * (u - damping * st['v'] - load) / mass
            st['x'] += h * st['v']
        return st['x']
    return step, _reader(lambda: st['x'], lambda: dict(position=st['x'], velocity=st['v']))


def closed_loop(controller, control_plant, setpoint, t_end, setpoint_node, measurement_node, actuator, extra=None,
                measurements=None, probes=None):
    """Run a design against a control-plant: each period the measurement is read, the controller steps, the control-plant advances
    with the output held. setpoint: a number or a function of time. -> the trace.
    measurements: {measurement node: control-plant output name} for a design with more measurements than the primary one
    (an inner loop's own sensor). probes: node names, anywhere in the stack, whose value is kept each period."""
    step, read = control_plant
    controller.reset()
    t, tr = 0.0, []
    n = int(round(t_end / controller.dt))
    for _ in range(n):
        r = setpoint(t) if callable(setpoint) else setpoint
        y = read()
        ins = {setpoint_node: r, measurement_node: y}
        if measurements:
            outs = read.outputs()
            ins.update({node: outs[name] for node, name in measurements.items()})
        ins.update(extra or {})
        u = controller.step(ins)[actuator]
        pt = dict(t=t, r=r, y=y, u=u)
        if probes:
            pt['probe'] = {p: controller.values[p] for p in probes}
        tr.append(pt)
        step(u, controller.dt)
        t += controller.dt
    tr.append(dict(t=t, r=setpoint(t) if callable(setpoint) else setpoint, y=read(), u=None))
    return tr


def step_metrics(trace, band=0.02):
    """Of a step response from 0 to a constant setpoint: rise time (10 % to 90 %), overshoot (fraction of the
    step), settling time (last time outside +-band of the setpoint), steady-state error (at the end).
    A value that never happens is None."""
    r = trace[-1]['r']
    if not r:
        return dict(error='the setpoint is 0: no step to measure')
    ys, ts = [p['y'] for p in trace], [p['t'] for p in trace]
    first = lambda f: next((t for t, y in zip(ts, ys) if y / r >= f), None)
    t10, t90 = first(0.1), first(0.9)
    peak = max(y / r for y in ys)
    outside = [t for t, y in zip(ts, ys) if abs(y - r) > band * abs(r)]
    settled = abs(ys[-1] - r) <= band * abs(r)
    return dict(rise_s=None if t10 is None or t90 is None else t90 - t10,
                overshoot=max(0.0, peak - 1.0),
                settling_s=(outside[-1] + (ts[1] - ts[0]) if outside else 0.0) if settled else None,
                steady_state_error=r - ys[-1], band=band)
