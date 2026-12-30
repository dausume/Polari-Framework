"""Selftest of controlspace (cs-1). Host only, pure.
From modules/:  PYTHONPATH=.:.. python3 -m controlspace.controlspace_selftest"""
import json
import math
import sys
from types import SimpleNamespace

from controlspace.custom import control_sim as CS
from controlspace.custom import control_state as ST
from controlspace.custom import control_wire as WR

ok = []


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


def node(design, name, kind, params=None, inputs=()):
    return SimpleNamespace(name=name, design_name=design, kind=kind, params_json=json.dumps(params or {}),
                           inputs_json=json.dumps(list(inputs)))


def manager(designs, nodes):
    return SimpleNamespace(objectTables={'ControlDesign': {d.name: d for d in designs},
                                         'ControlNode': {n.name: n for n in nodes}})


def loop(name, kp, ki, kd, out=(-10.0, 10.0), period=0.01, sp=(None, None), n=None):
    pid = dict(kp=kp, ki=ki, kd=kd, out_min=out[0], out_max=out[1])
    if n is not None:
        pid['n'] = n
    return manager([SimpleNamespace(name=name, period_s=period)], [
        node(name, name + '-sp', 'setpoint', dict(lo=sp[0], hi=sp[1], unit='rad')),
        node(name + '', name + '-y', 'measurement', dict(unit='rad')),
        node(name, name + '-err', 'sum', dict(signs=[1, -1]), [name + '-sp', name + '-y']),
        node(name, name + '-pid', 'pid', pid, [name + '-err']),
        node(name, name + '-out', 'output', dict(actuator='drive', unit='N m'), [name + '-pid'])])


def bad(fn):
    try:
        fn()
        return ''
    except ValueError as e:
        return str(e)


# ---- the design as rows
M = loop('p', 4.0, 0.0, 0.0)
d = CS.design_specs(M, 'p')
check('a loop of five nodes validates; evaluation order puts inputs first and the output last',
      d['order'][-1] == 'p-out' and set(d['inputs']) == {'p-sp', 'p-y'} and d['period_s'] == 0.01, d['order'])
check('an unknown kind is refused, naming the node', "node 'x'" in bad(lambda: CS.node_spec(node('p', 'x', 'magic'))))
check('a pid with no kd is refused: no default gain is assumed',
      'missing kd' in bad(lambda: CS.node_spec(node('p', 'x', 'pid', dict(kp=1, ki=0, out_min=-1, out_max=1), ['e']))))
check('a wrong number of inputs is refused', 'takes 1 input' in bad(lambda: CS.node_spec(node('p', 'g', 'gain', dict(k=2)))))
check('sum signs must match its inputs',
      'signs' in bad(lambda: CS.node_spec(node('p', 's', 'sum', dict(signs=[1]), ['a', 'b']))))
check('limits the wrong way round are refused',
      'above' in bad(lambda: CS.node_spec(node('p', 'l', 'limit', dict(lo=2, hi=1), ['a']))))
Mc = manager([SimpleNamespace(name='c', period_s=0.01)], [
    node('c', 'a', 'gain', dict(k=1), ['b']), node('c', 'b', 'gain', dict(k=1), ['a']),
    node('c', 'o', 'output', dict(actuator='x'), ['a'])])
check('a cycle inside the diagram is refused: the loop closes through the control-plant', 'cycle' in bad(lambda: CS.design_specs(Mc, 'c')))
check('a dangling input, no output, and no period are each refused',
      'not a node' in bad(lambda: CS.design_specs(manager([SimpleNamespace(name='q', period_s=0.01)], [
          node('q', 'g', 'gain', dict(k=1), ['ghost']), node('q', 'o', 'output', dict(actuator='x'), ['g'])]), 'q'))
      and 'no output' in bad(lambda: CS.design_specs(manager([SimpleNamespace(name='q', period_s=0.01)], [
          node('q', 'sp', 'setpoint')]), 'q'))
      and 'period' in bad(lambda: CS.design_specs(manager([SimpleNamespace(name='q', period_s=0)], [
          node('q', 'sp', 'setpoint')]), 'q')))

# ---- the evaluator, by hand
c = CS.Controller(d)
check('P: kp 4 x (1 - 0.25) = 3', abs(c.step({'p-sp': 1.0, 'p-y': 0.25})['drive'] - 3.0) < 1e-12)
check('a missing measurement is refused, never read as 0', 'no value' in bad(lambda: c.step({'p-sp': 1.0})))
ci = CS.Controller(CS.design_specs(loop('i', 0.0, 2.0, 0.0), 'i'))
u = [ci.step({'i-sp': 1.0, 'i-y': 0.0})['drive'] for _ in range(3)]
check('I: ki 2, error 1, dt 0.01 -> 0.02, 0.04, 0.06', all(abs(a - b) < 1e-12 for a, b in zip(u, [0.02, 0.04, 0.06])), u)
cd = CS.Controller(CS.design_specs(loop('d', 0.0, 0.0, 0.5, out=(-1000.0, 1000.0)), 'd'))
u = [cd.step({'d-sp': 0.0, 'd-y': y})['drive'] for y in (0.0, -0.01, -0.02)]
check('D: no kick on the first sample (0), then kd 0.5 x (0.01 / 0.01) = 0.5 for a steady ramp of the error',
      u[0] == 0.0 and abs(u[1] - 0.5) < 1e-9 and abs(u[2] - 0.5) < 1e-9, u)
cw = CS.Controller(CS.design_specs(loop('w', 1.0, 5.0, 0.0, out=(-2.0, 2.0)), 'w'))
for _ in range(500):
    uw = cw.step({'w-sp': 10.0, 'w-y': 0.0})['drive']
tw = cw.telemetry()['w-pid']
check('anti-windup: 5 s saturated at the +2 limit, and the integral did not grow (it would be 50 unprotected)',
      uw == 2.0 and tw['saturated'] and abs(tw['integral']) < 1e-9, tw)
Mx = manager([SimpleNamespace(name='x', period_s=0.1)], [
    node('x', 'in', 'setpoint'), node('x', 'ff', 'feedforward'),
    node('x', 'rl', 'rate_limit', dict(per_s=1.0), ['in']), node('x', 'lp', 'lowpass', dict(tau_s=0.1), ['in']),
    node('x', 'db', 'deadband', dict(width=0.4), ['in']), node('x', 'lim', 'limit', dict(lo=-0.5, hi=0.5), ['in']),
    node('x', 'sm', 'sum', dict(signs=[1, 1]), ['lim', 'ff']),
    node('x', 'o1', 'output', dict(actuator='rl'), ['rl']), node('x', 'o2', 'output', dict(actuator='lp'), ['lp']),
    node('x', 'o3', 'output', dict(actuator='db'), ['db']), node('x', 'o4', 'output', dict(actuator='sm'), ['sm'])])
cx = CS.Controller(CS.design_specs(Mx, 'x'))
cx.step({'in': 0.0, 'ff': 0.0})
o = cx.step({'in': 1.0, 'ff': 0.25})
check('rate limit 1/s over 0.1 s = 0.1; lowpass tau = dt moves half way (0.5); deadband 0.4 leaves 0.8; '
      'limit 0.5 plus feedforward 0.25 = 0.75', abs(o['rl'] - 0.1) < 1e-12 and abs(o['lp'] - 0.5) < 1e-12
      and abs(o['db'] - 0.8) < 1e-12 and abs(o['sm'] - 0.75) < 1e-12, o)

# ---- closed loop against a control-plant: the textbook results
K, TAU = 2.0, 0.5
tr = CS.closed_loop(CS.Controller(d), CS.first_order(K, TAU), 1.0, 5.0, 'p-sp', 'p-y', 'drive')
mt = CS.step_metrics(tr)
check('P on a first-order control-plant (gain 2, kp 4): settles at K kp / (1 + K kp) = 8/9, steady-state error 1/9',
      abs(tr[-1]['y'] - 8 / 9) < 1e-4 and abs(mt['steady_state_error'] - 1 / 9) < 1e-4 and mt['settling_s'] is None, mt)
pi = CS.Controller(CS.design_specs(loop('pi', 1.0, 4.0, 0.0), 'pi'))
tr = CS.closed_loop(pi, CS.first_order(K, TAU), 1.0, 8.0, 'pi-sp', 'pi-y', 'drive')
mt = CS.step_metrics(tr)
check('PI on the same control-plant: the steady-state error goes to 0, it settles within 2 %, and the output is 1 / K = 0.5',
      abs(mt['steady_state_error']) < 1e-4 and mt['settling_s'] is not None and abs(tr[-2]['u'] - 0.5) < 1e-3, mt)
pd = CS.Controller(CS.design_specs(loop('pd', 100.0, 0.0, 20.0, out=(-1000.0, 1000.0), period=0.001), 'pd'))
tr = CS.closed_loop(pd, CS.mass_damper(1.0, 0.0), 1.0, 3.0, 'pd-sp', 'pd-y', 'drive')
mt = CS.step_metrics(tr)
check('PD on a 1 kg mass (kp 100, kd 20: critically damped, wn 10 rad/s): no overshoot, settles, zero error',
      mt['overshoot'] < 0.005 and mt['settling_s'] is not None and mt['settling_s'] < 1.0
      and abs(mt['steady_state_error']) < 1e-3, mt)
p_only = CS.Controller(CS.design_specs(loop('po', 100.0, 0.0, 0.0, out=(-1000.0, 1000.0), period=0.001), 'po'))
mt2 = CS.step_metrics(CS.closed_loop(p_only, CS.mass_damper(1.0, 2.0), 1.0, 3.0, 'po-sp', 'po-y', 'drive'))
zeta = 2.0 / (2 * math.sqrt(100.0))
check('P on a damped mass (zeta 0.1): overshoot exp(-pi zeta / sqrt(1 - zeta^2)) = 73 % (within 3 points)',
      abs(mt2['overshoot'] - math.exp(-math.pi * zeta / math.sqrt(1 - zeta ** 2))) < 0.03, mt2['overshoot'])
grav = CS.Controller(CS.design_specs(loop('g', 100.0, 0.0, 20.0, out=(-50.0, 50.0), period=0.001), 'g'))
e_pd = CS.step_metrics(CS.closed_loop(grav, CS.mass_damper(1.0, 0.0, load=9.81), 1.0, 3.0, 'g-sp', 'g-y', 'drive'))
sat = CS.Controller(CS.design_specs(loop('ps', 100.0, 0.0, 0.0, out=(-50.0, 50.0), period=0.001), 'ps'))
mt3 = CS.step_metrics(CS.closed_loop(sat, CS.mass_damper(1.0, 2.0), 1.0, 3.0, 'ps-sp', 'ps-y', 'drive'))
check('the same loop with its output limited to +-50 (kp x error starts at 100): the limit cuts the first push, so '
      'the overshoot is lower than the unsaturated 73 %', mt3['overshoot'] < mt2['overshoot'] - 0.05, mt3['overshoot'])
check('a constant load (gravity on 1 kg) leaves PD short by load / kp = 0.0981', abs(e_pd['steady_state_error'] - 0.0981) < 1e-3,
      e_pd)
Mf = manager([SimpleNamespace(name='f', period_s=0.001)], [
    node('f', 'sp', 'setpoint'), node('f', 'y', 'measurement'), node('f', 'ff', 'feedforward', dict(unit='N')),
    node('f', 'err', 'sum', dict(signs=[1, -1]), ['sp', 'y']),
    node('f', 'pid', 'pid', dict(kp=100.0, ki=0.0, kd=20.0, out_min=-50.0, out_max=50.0), ['err']),
    node('f', 'add', 'sum', dict(signs=[1, 1]), ['pid', 'ff']), node('f', 'out', 'output', dict(actuator='drive'), ['add'])])
e_ff = CS.step_metrics(CS.closed_loop(CS.Controller(CS.design_specs(Mf, 'f')), CS.mass_damper(1.0, 0.0, load=9.81),
                                      1.0, 3.0, 'sp', 'y', 'drive', extra={'ff': 9.81}))
check('feeding the known load forward (the twin\'s predicted force) removes that error without an integrator',
      abs(e_ff['steady_state_error']) < 1e-3, e_ff)

# ---- the state object that goes to firmware
check('field map: snake_case names, name is the key, command fields are setpoint / enable / command_id',
      ST.FIELD_NAMES[0] == 'name' and set(ST.COMMAND_FIELDS) == {'enable', 'setpoint', 'command_id'}
      and all(f == f.lower() and ' ' not in f for f in ST.FIELD_NAMES)
      and {'last_command_id', 'last_command_result', 'boot_session', 'seq'} <= set(ST.FIELD_NAMES))
dl = CS.design_specs(loop('arm-j2', 1.0, 4.0, 0.0, sp=(-1.5, 1.5)), 'arm-j2')
lim = ST.setpoint_limits(dl)
s0 = ST.new_state('arm-j2', 'arm-j2', 1, boot_session=77)
cmd = ST.command('arm-j2', 1, setpoint=0.5, enable=True)
check('a command carries only command fields', set(cmd) == {'name', 'command_id', 'setpoint', 'enable'})
s1 = ST.apply_command(s0, cmd, lim)
check('applied: the setpoint and enable are taken, the command number answered',
      s1['setpoint'] == 0.5 and s1['enable'] and s1['last_command_id'] == 1 and s1['last_command_result'] == 'applied')
s2 = ST.apply_command(s1, ST.command('arm-j2', 2, setpoint=9.0), lim)
check('a setpoint outside the design\'s limits: rejected-invalid, answered by number, nothing else changed',
      s2['last_command_id'] == 2 and s2['last_command_result'] == 'rejected-invalid' and s2['setpoint'] == 0.5)
check('no command number, a NaN setpoint, a non-command field, and an empty command are each rejected-invalid',
      ST.apply_command(s1, dict(name='arm-j2', setpoint=0.1), lim)['last_command_result'] == 'rejected-invalid'
      and ST.apply_command(s1, ST.command('arm-j2', 3, setpoint=float('nan')), lim)['last_command_result'] == 'rejected-invalid'
      and ST.apply_command(s1, dict(name='arm-j2', command_id=3, output=5.0), lim)['last_command_result'] == 'rejected-invalid'
      and ST.apply_command(s1, dict(name='arm-j2', command_id=3), lim)['last_command_result'] == 'rejected-invalid')
check('a resend of an answered number is not applied twice; a command for another loop gets no answer',
      ST.apply_command(s1, ST.command('arm-j2', 1, setpoint=-1.0), lim) == s1
      and ST.apply_command(s1, ST.command('arm-j3', 5, setpoint=0.1), lim) == s1)
check('a loop in fault answers rejected-busy',
      ST.apply_command(dict(s1, status='fault'), ST.command('arm-j2', 4, setpoint=0.1), lim)['last_command_result'] == 'rejected-busy')
check('confirmed only by number, result and the same board start; another start is "not known"',
      ST.confirmed(s1, 1, 77) is True and ST.confirmed(s2, 2, 77) is False and ST.confirmed(s1, 1, 78) is None
      and ST.confirmed(s1, 9, 77) is False)

# ---- command -> board loop -> control-plant: the whole path an agent's input takes
ctl = CS.Controller(dl)
step, read = CS.first_order(K, TAU)
st = s0
u = 0.0
for i in range(800):
    if i == 100:
        st = ST.apply_command(st, cmd, lim)
    st, u = ST.loop_tick(st, ctl, read(), 'arm-j2-sp', 'arm-j2-y', 'drive')
    step(u, ctl.dt)
    if i == 99:
        idle = dict(st)
check('before the command the loop is idle and outputs 0; after it, the control-plant reaches the setpoint 0.5',
      idle['status'] == 'idle' and idle['output'] == 0.0 and st['status'] == 'active' and abs(read() - 0.5) < 1e-3
      and abs(st['measurement'] - 0.5) < 1e-3 and st['seq'] == 800, st)
check('the report an agent reads back has every field of the map and nothing else', set(st) == set(ST.FIELD_NAMES))
stf, uf = ST.loop_tick(st, ctl, None, 'arm-j2-sp', 'arm-j2-y', 'drive')
check('a missing measurement: the loop goes to fault, output 0, disabled; it never runs on a guessed value',
      stf['status'] == 'fault' and uf == 0.0 and stf['enable'] is False)
check('a design with two setpoints cannot be one loop state', 'one setpoint' in bad(lambda: ST.setpoint_limits(
    CS.design_specs(manager([SimpleNamespace(name='t', period_s=0.01)], [
        node('t', 'a', 'setpoint'), node('t', 'b', 'setpoint'), node('t', 's', 'sum', dict(signs=[1, 1]), ['a', 'b']),
        node('t', 'o', 'output', dict(actuator='x'), ['s'])]), 't'))))


# ---- the translation layer: float above the boundary, fixed point on it, float again (Dustin 2026-12-25)
def wire_loop(sp=(-1.0, 1.0), y=(-2.0, 2.0), out=(-10.0, 10.0), sp_unit='rad'):
    n = 'w'
    return CS.design_specs(manager([SimpleNamespace(name=n, period_s=0.01)], [
        node(n, 'w-sp', 'setpoint', dict(lo=sp[0], hi=sp[1], unit=sp_unit)),
        node(n, 'w-y', 'measurement', dict(lo=y[0], hi=y[1], unit='rad') if y else dict(unit='rad')),
        node(n, 'w-err', 'sum', dict(signs=[1, -1]), ['w-sp', 'w-y']),
        node(n, 'w-pid', 'pid', dict(kp=5.0, ki=20.0, kd=0.0, out_min=out[0], out_max=out[1]), ['w-err']),
        node(n, 'w-out', 'output', dict(actuator='drive', unit='N m', lo=out[0], hi=out[1]), ['w-pid'])]), n)


wd = wire_loop()
F16 = WR.formats_for(wd, 16)
check('formats come from the ranges the design declares: setpoint +-1 rad over 16 bits is 1/32767 rad a count; '
      'the error range is derived (+-3 rad)',
      set(F16) == set(WR.FLOAT_FIELDS) and abs(F16['setpoint']['lsb'] - 1.0 / 32767) < 1e-15
      and abs(F16['error']['lsb'] - 3.0 / 32767) < 1e-15 and F16['output']['unit'] == 'N m', F16)
check('a design that declares no measurement range cannot be put on a fixed-point wire: refused, naming the field',
      'measurement' in bad(lambda: WR.formats_for(wire_loop(y=None), 16)))
check('a format with no basis or a non-positive count size is refused',
      'basis' in bad(lambda: WR.fixed_format('x', 0.001, 16, 'rad', ''))
      and 'lsb' in bad(lambda: WR.fixed_format('x', 0.0, 16, 'rad', 'b'))
      and 'bits' in bad(lambda: WR.fixed_format('x', 0.001, 12, 'rad', 'b')))
fm = WR.fixed_format('setpoint', 0.001, 16, 'rad', 'test: 1 mrad a count')
check('rounding is half away from zero, the same for both signs (at 1 mrad a count: +-0.5 mrad -> +-1 count)',
      WR.to_fixed(0.0005, fm) == 1 and WR.to_fixed(-0.0005, fm) == -1 and WR.to_fixed(0.00049, fm) == 0
      and WR.to_fixed(0.2504, fm) == 250 and WR.to_fixed(-0.2506, fm) == -251)
worst = 0.0
for i in range(-4000, 4001):
    v = i * 1.737e-5                                          # values that fall between counts
    for f in (fm, F16['setpoint']):
        if abs(v) <= f['value_max']:
            worst = max(worst, abs(WR.from_fixed(WR.to_fixed(v, f), f) - v) / f['lsb'])
check('one trip moves a value by at most half a count', 0.4 < worst <= 0.5 + 1e-9, worst)
check('a relayed value translates to the same count again, for every count of a 16-bit format: what the board '
      'reports back is exactly what it was sent',
      all(WR.to_fixed(WR.from_fixed(c, f), f) == c for f in (fm, F16['setpoint'], F16['error'])
          for c in range(f['count_min'], f['count_max'] + 1)))
check('a value outside the format is refused, not clipped or wrapped; so are nan and infinity',
      'refused, not clipped' in bad(lambda: WR.to_fixed(32.768, fm)) and WR.to_fixed(32.767, fm) == 32767
      and 'finite' in bad(lambda: WR.to_fixed(float('nan'), fm))
      and 'finite' in bad(lambda: WR.to_fixed(float('inf'), fm))
      and 'count' in bad(lambda: WR.from_fixed(40000, fm)))
check('accuracy is a comparison with a stated need: 1 mrad a count meets a 2 mrad need, not a 0.1 mrad one, and '
      'with no need stated the answer is unknown',
      WR.meets(fm, 0.002) is True and WR.meets(fm, 0.0001) is False and WR.meets(fm, None) is None
      and WR.worst_error(fm) == 0.0005)
cmd = ST.command('w', 3, setpoint=0.123456, enable=True)
wire_cmd = WR.encode(cmd, F16)
got = WR.decode(wire_cmd, F16)
check('a command crosses as integers and comes out a float in SI units within half a count; the other fields are '
      'untouched',
      isinstance(wire_cmd['setpoint'], int) and abs(got['setpoint'] - 0.123456) <= WR.worst_error(F16['setpoint'])
      and got['enable'] is True and got['command_id'] == 3 and got['name'] == 'w', (wire_cmd, got))
check('a float field with no format cannot cross', 'no fixed-point format' in bad(
    lambda: WR.encode(cmd, {k: v for k, v in F16.items() if k != 'setpoint'})))
check('a setpoint the design allows always fits its wire format; one outside is refused at the boundary before it '
      'is sent',
      WR.encode(ST.command('w', 4, setpoint=1.0), F16)['setpoint'] == 32767
      and WR.encode(ST.command('w', 4, setpoint=-1.0), F16)['setpoint'] == -32767
      and 'setpoint' in bad(lambda: WR.encode(ST.command('w', 4, setpoint=1.01), F16)))

# the same loop run twice: floats all the way, and with every command and report crossing a 16-bit boundary
def run(formats):
    ctl = CS.Controller(wd)
    step, read = CS.first_order(1.0, 0.2)
    st = ST.new_state('w', 'w', 1, 7)
    reports = []
    for i in range(400):
        if i == 10:
            c = ST.command('w', 1, setpoint=0.700013, enable=True)
            st = ST.apply_command(st, WR.relay(c, formats) if formats else c, ST.setpoint_limits(wd))
        y = read()
        if formats:
            y = WR.relay(dict(measurement=y), formats)['measurement']     # the board reads its sensor in counts
        st, u = ST.loop_tick(st, ctl, y, 'w-sp', 'w-y', 'drive')
        if formats:
            u = WR.relay(dict(output=u), formats)['output']               # and drives in counts
        step(u, ctl.dt)
        reports.append(WR.relay(st, formats) if formats else dict(st))
    return reports, read()


ref, y_ref = run(None)
fx, y_fx = run(F16)
half = {f: WR.worst_error(F16[f]) for f in WR.FLOAT_FIELDS}
check('through the boundary the command is still confirmed by number, and the setpoint read back is the one sent '
      'within half a count',
      ST.confirmed(fx[-1], 1, 7) is True and abs(fx[-1]['setpoint'] - 0.700013) <= half['setpoint']
      and fx[-1]['setpoint'] == fx[20]['setpoint'], fx[-1])
check('the control-plant settles on the relayed setpoint within one count of the measurement, the same place as the float '
      'run within the counts involved',
      abs(y_fx - fx[-1]['setpoint']) <= F16['measurement']['lsb']
      and abs(y_fx - y_ref) <= half['setpoint'] + F16['measurement']['lsb'], (y_fx, y_ref))
check('every report of the fixed-point run is a float report in SI units with the full field map',
      all(set(r) == set(ST.FIELD_NAMES) and all(isinstance(r[f], float) for f in WR.FLOAT_FIELDS) for r in fx))


def main():
    print('%d/%d checks passed' % (sum(ok), len(ok)))
    return 0 if all(ok) else 1


if __name__ == '__main__':
    sys.exit(main())
