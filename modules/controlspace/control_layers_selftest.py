"""Selftest of layered control designs (cs-6): a design used as a block of another, to any depth, analysed at any level.
Host only. From modules/:  PYTHONPATH=.:.. python3 -m controlspace.control_layers_selftest"""
import json
import shutil
import subprocess
import sys
import tempfile
import os
from types import SimpleNamespace

from controlspace import controlspace_seed as S
from controlspace.custom import control_analyses as A
from controlspace.custom import control_fixed as FX
from controlspace.custom import control_sim as CS
from polariNoCode.analysis_calls import call_analysis, is_read_only

ok = []


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


PAIRS = {}
for _n, _c, _r in S.CONTROLSPACE_SEED_PAIRS:
    PAIRS.setdefault(_n, []).extend(_r)
M = SimpleNamespace(objectTables={
    'ControlDesign': {}, 'ControlNode': {}, 'ControlPlant': {},
    'AnalysisDefinition': {r['name']: SimpleNamespace(**r) for r in PAIRS['AnalysisDefinition']},
    'GraphCompilerDefinition': {r['name']: SimpleNamespace(**r) for r in PAIRS['GraphCompilerDefinition']}})
run = lambda name, **p: call_analysis(M, name, p)


def design(name, nodes, period=0.001, **k):
    M.objectTables['ControlDesign'][name] = SimpleNamespace(name=name, period_s=period, revision=1, **k)
    for n, kind, params, inputs in nodes:
        M.objectTables['ControlNode']['%s:%s' % (name, n)] = SimpleNamespace(
            name=n, design_name=name, kind=kind, params_json=json.dumps(params), inputs_json=json.dumps(inputs))


def control_plant(name, kind, **params):
    M.objectTables['ControlPlant'][name] = SimpleNamespace(name=name, kind=kind, params_json=json.dumps(params),
                                                           source='selftest premise', input_unit='N', output_unit='m')


# a 2 kg cart with 4 N s/m of damping. Its velocity alone is a first-order lag: gain 1/4, time constant 2/4 s
control_plant('cart', 'mass_damper', mass=2.0, damping=4.0)
control_plant('cart-velocity', 'first_order', gain=0.25, tau_s=0.5)
VEL = [('vsp', 'setpoint', dict(lo=-0.5, hi=0.5, unit='m/s'), []), ('v', 'measurement', dict(unit='m/s'), []),
       ('verr', 'sum', dict(signs=[1, -1]), ['vsp', 'v']),
       ('vpi', 'pid', dict(kp=80.0, ki=400.0, kd=0.0, out_min=-60.0, out_max=60.0), ['verr']),
       ('force', 'output', dict(actuator='drive', unit='N'), ['vpi'])]
design('vel-loop', VEL)                                     # layer 2: the velocity loop (the "instinct")
design('pos-loop', [('psp', 'setpoint', dict(lo=-2.0, hi=2.0, unit='m'), []), ('p', 'measurement', dict(unit='m'), []),
                    ('v', 'measurement', dict(unit='m/s'), []),
                    ('perr', 'sum', dict(signs=[1, -1]), ['psp', 'p']), ('pk', 'gain', dict(k=6.0), ['perr']),
                    ('vel', 'component', dict(design='vel-loop', ports=['vsp', 'v']), ['pk', 'v']),
                    ('force', 'output', dict(actuator='drive', unit='N'), ['vel'])])      # layer 1: position over velocity
design('axis', [('target', 'setpoint', dict(lo=-2.0, hi=2.0, unit='m'), []), ('p', 'measurement', dict(unit='m'), []),
                ('v', 'measurement', dict(unit='m/s'), []),
                ('ramp', 'rate_limit', dict(per_s=0.4), ['target']),
                ('pos', 'component', dict(design='pos-loop', ports=['psp', 'p', 'v']), ['ramp', 'p', 'v']),
                ('force', 'output', dict(actuator='drive', unit='N'), ['pos'])], frac_bits=18, report_every=10)   # layer 0
# the same thing drawn flat, by hand, as one design
design('axis-flat', [('target', 'setpoint', dict(lo=-2.0, hi=2.0), []), ('p', 'measurement', {}, []), ('v', 'measurement', {}, []),
                     ('ramp', 'rate_limit', dict(per_s=0.4), ['target']), ('plim', 'limit', dict(lo=-2.0, hi=2.0), ['ramp']),
                     ('perr', 'sum', dict(signs=[1, -1]), ['plim', 'p']), ('pk', 'gain', dict(k=6.0), ['perr']),
                     ('vlim', 'limit', dict(lo=-0.5, hi=0.5), ['pk']), ('verr', 'sum', dict(signs=[1, -1]), ['vlim', 'v']),
                     ('vpi', 'pid', dict(kp=80.0, ki=400.0, kd=0.0, out_min=-60.0, out_max=60.0), ['verr']),
                     ('force', 'output', dict(actuator='drive'), ['vpi'])])

L = run('controlspace-layers', design_name='axis')
flat = {f['name']: f for f in L['flat']}
check('a design can be a block of another, to any depth: the axis is three designs in three layers (axis > pos-loop > '
      'vel-loop); the layers door (read-only) gives the tree, how each is wired in, and the one flat diagram, every '
      'node named by its path (pos/vel/vpi sits in layer 2, inside vel-loop)',
      L['ok'] and is_read_only(A.layers) and L['depth'] == 2 and L['designs_used'] == 3
      and L['tree']['components'][0]['design'] == 'pos-loop' and L['tree']['components'][0]['components'][0]['design'] == 'vel-loop'
      and L['tree']['components'][0]['components'][0]['wired'] == {'vsp': 'pk', 'v': 'v'}
      and flat['pos/vel/vpi']['layer'] == 2 and flat['pos/vel/vpi']['inside'] == 'vel-loop'
      and sorted(L['inputs']) == ['p', 'target', 'v'] and L['outputs'] == ['force'], L)
MEAS = dict(v='velocity')
r = run('controlspace-step-response', design_name='axis', control_plant='cart', setpoint=1.0, t_end=6.0, measurements=MEAS,
        probes=['ramp', 'pos/vel/vsp', 'pos/vel/vpi', 'pos/pk'],
        limits=dict(overshoot_max=0.02, steady_state_error_max=0.002, settling_s_max=4.5))
f = run('controlspace-step-response', design_name='axis-flat', control_plant='cart', setpoint=1.0, t_end=6.0, measurements=MEAS)
check('the layered design IS the flat diagram: against the cart, its trace equals the same loops drawn by hand as '
      'one design, point for point (%d points)' % len(r['trace']),
      r['ok'] and f['ok'] and [(p['y'], p['u']) for p in r['trace']] == [(p['y'], p['u']) for p in f['trace']], (r.get('error'), f.get('error')))
pr = r['probes']
check('any signal at any depth can be recorded in a trial by its path: the outer gain asked for up to %.2f m/s, and the '
      'inner loop\'s own setpoint limit held it to %.2f m/s (a layer\'s limits still hold when the layer above drives '
      'it); the whole stack met stated limits (overshoot %.4f, settled in %.2f s)'
      % (pr['pos/pk']['max'], pr['pos/vel/vsp']['max'], r['metrics']['overshoot'], r['metrics']['settling_s']),
      pr['pos/pk']['max'] > 0.5 and pr['pos/vel/vsp']['max'] == 0.5 and pr['pos/vel/vpi']['inside'] == 'vel-loop'
      and pr['pos/vel/vsp']['path'] == ['pos', 'vel'] and r['verdict'] == 'met', (pr, r['metrics'], r['margins']))
i1 = run('controlspace-step-response', design_name='vel-loop', control_plant='cart-velocity', setpoint=0.3, t_end=1.0,
         limits=dict(overshoot_max=0.2, steady_state_error_max=0.001))
i2 = run('controlspace-step-response', design_name='pos-loop', control_plant='cart', setpoint=0.2, t_end=4.0, measurements=MEAS)
check('each layer stays a design of its own, so it can be analysed alone at any time: the velocity loop against the '
      'cart\'s velocity (rise %.3f s), the position-over-velocity pair against the cart (rise %.2f s): the inner '
      'loop is the faster one, as a cascade needs' % (i1['metrics']['rise_s'], i2['metrics']['rise_s']),
      i1['ok'] and i1['verdict'] == 'met' and i2['ok'] and i1['metrics']['rise_s'] * 5 < i2['metrics']['rise_s'],
      (i1.get('metrics'), i2.get('metrics')))
check('the trial also runs the firmware\'s fixed point through the whole stack: at 18 fraction bits the cart ends '
      '%.1f counts from the float reference, no overflow' % r['fixed']['final_difference_counts'],
      r['fixed'].get('overflow') is False and r['fixed']['final_difference_counts'] < 300, r['fixed'])

# ---- the stack compiles as ONE program
c = run('controlspace-compile', design_name='axis')
prog = FX.compile_design(CS.design_specs(M, 'axis'), 18)
CC = shutil.which('cc') or shutil.which('gcc')
built = None
if c['ok'] and CC:
    tmp = tempfile.mkdtemp(prefix='ctl-layers-')
    try:
        open(os.path.join(tmp, 'axis_ctl.h'), 'w').write(FX.render_c(prog))
        open(os.path.join(tmp, 'm.c'), 'w').write('#include "axis_ctl.h"\nint main(void) { axis_ctl_t s; int32_t in[3] = {0, 0, 0}, out[1]; axis_ctl_reset(&s); '
                                                'return axis_ctl_step(&s, in, out); }\n')
        b = subprocess.run([CC, '-std=c99', '-Wall', '-Wextra', '-Werror', '-pedantic', '-o', os.path.join(tmp, 'm'),
                            os.path.join(tmp, 'm.c')], capture_output=True, text=True, timeout=120)
        built = b.returncode == 0 or b.stderr
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
check('the three layers compile to ONE integer program for a board (%d nodes; the C builds with -Wall -Wextra '
      '-Werror -pedantic): layers are a way of designing and analysing; the board runs one loop' % len(prog['order']),
      c['ok'] and len(prog['order']) == len(L['flat']) and (built is True or not CC), (c.get('error'), built))

# ---- an optimal controller as a layer under a classical one
control_plant('cart-model', 'mass_damper', mass=2.0, damping=4.0)
d = run('controlspace-lqg-design', design_name='cart-lqg', control_plant='cart-model', period_s=0.001, q=[400.0, 1.0], r=0.01,
        w=[1e-8, 1e-5], v=1e-6, noise_source='selftest premise', integral=True, qi=40000.0, actuator='drive',
        setpoint_lo=-2.0, setpoint_hi=2.0, out_min=-60.0, out_max=60.0)
design('axis-lqg', [('target', 'setpoint', dict(lo=-2.0, hi=2.0, unit='m'), []), ('p', 'measurement', dict(unit='m'), []),
                    ('ramp', 'rate_limit', dict(per_s=0.4), ['target']),
                    ('pos', 'component', dict(design='cart-lqg', ports=['cart-lqg-sp', 'cart-lqg-y']), ['ramp', 'p']),
                    ('force', 'output', dict(actuator='drive', unit='N'), ['pos'])])
q = run('controlspace-step-response', design_name='axis-lqg', control_plant='cart', setpoint=1.0, t_end=6.0,
        probes=['pos/cart-lqg-lqg'], limits=dict(overshoot_max=0.02, steady_state_error_max=0.002))
check('kinds mix freely: the same ramp layer over an LQG design (made by the lqg-design door, used as a component) '
      'drives the cart from the position sensor alone, within the same limits (overshoot %.4f, steady error %.1e)'
      % (q['metrics']['overshoot'], q['metrics']['steady_state_error']),
      d['ok'] and q['ok'] and q['verdict'] == 'met' and q['probes']['pos/cart-lqg-lqg']['kind'] == 'state_space',
      (d.get('error'), q.get('error'), q.get('metrics')))

# ---- refusals
design('slow', VEL, period=0.0015)
design('bad-period', [('s', 'setpoint', {}, []), ('m', 'measurement', {}, []),
                      ('c', 'component', dict(design='slow', ports=['vsp', 'v']), ['s', 'm']), ('o', 'output', dict(actuator='d'), ['c'])])
design('selfish', [('s', 'setpoint', {}, []), ('c', 'component', dict(design='selfish', ports=['s']), ['s']),
                   ('o', 'output', dict(actuator='d'), ['c'])])
design('unwired', [('s', 'setpoint', {}, []), ('c', 'component', dict(design='vel-loop', ports=['vsp']), ['s']),
                   ('o', 'output', dict(actuator='d'), ['c'])])
design('slash', [('a/b', 'setpoint', {}, []), ('o', 'output', dict(actuator='d'), ['a/b'])])
err = lambda n: run('controlspace-validate', design_name=n).get('error', '')
check('what would be guessed is refused by name: a component whose period is not a whole number of the fastest, a design inside itself, an inner '
      'input left unwired, a node name using the path separator; and in a trial, an unstated second measurement, a '
      'control-plant output that does not exist, a probe that is not a node',
      'not a whole number' in err('bad-period') and 'contains itself' in err('selfish')
      and 'every input is wired' in err('unwired') and "'/' is kept" in err('slash')
      and 'state measurements' in run('controlspace-step-response', design_name='axis', control_plant='cart', setpoint=1.0, t_end=1.0)['error']
      and 'has no output' in run('controlspace-step-response', design_name='axis', control_plant='cart', setpoint=1.0, t_end=1.0,
                                 measurements=dict(v='speed'))['error']
      and 'not nodes of this design' in run('controlspace-step-response', design_name='axis', control_plant='cart', setpoint=1.0,
                                            t_end=1.0, measurements=MEAS, probes=['pos/nothing'])['error'],
      [err('bad-period'), err('selfish'), err('unwired'), err('slash')])


def main():
    print('%d/%d checks passed' % (sum(ok), len(ok)))
    return 0 if all(ok) else 1


if __name__ == '__main__':
    sys.exit(main())
