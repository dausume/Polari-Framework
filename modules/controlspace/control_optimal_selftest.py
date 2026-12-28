"""Selftest of optimal linear control in the control space (cs-5b): LQR, LQG, state-space control-plants, kept designs.
Host only (numpy, scipy). From modules/:  PYTHONPATH=.:.. python3 -m controlspace.control_optimal_selftest"""
import json
import math
import sys
from types import SimpleNamespace

import numpy as np

from controlspace import controlspace_seed as S
from controlspace.custom import control_analyses as A
from controlspace.custom import control_fixed as FX
from controlspace.custom import control_sim as CS
from controlspace.custom import control_synthesis as SY
from polariNoCode.analysis_calls import call_analysis, is_read_only

ok = []


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


PAIRS = {}
for _n, _c, _r in S.CONTROLSPACE_SEED_PAIRS:
    PAIRS.setdefault(_n, []).extend(_r)
P = lambda name, kind, params, **k: SimpleNamespace(name=name, kind=kind, params_json=json.dumps(params),
                                                    source=k.pop('source', 'selftest premise'), input_unit='N',
                                                    output_unit='m', **k)
plants = [P('lag', 'first_order', dict(gain=2.0, tau_s=0.5)),
          P('cart', 'mass_damper', dict(mass=1.0, damping=0.4)),
          P('cart-pushed', 'mass_damper', dict(mass=1.0, damping=0.4, load=1.5)),
          P('cart-ss', 'state_space', dict(a=[[0.0, 1.0], [0.0, -0.4]], b=[[0.0], [1.0]], c=[[1.0, 0.0]], time='continuous')),
          P('scalar', 'state_space', dict(a=[[0.9]], b=[[0.5]], c=[[1.0]], time='discrete', period_s=0.01)),
          P('unreachable', 'state_space', dict(a=[[1.2, 0.0], [0.0, 0.5]], b=[[0.0], [1.0]], c=[[1.0, 1.0]], time='discrete',
                                              period_s=0.01)),
          P('nosrc', 'first_order', dict(gain=2.0, tau_s=0.5), source='')]
M = SimpleNamespace(objectTables={
    'ControlPlant': {p.name: p for p in plants}, 'ControlDesign': {}, 'ControlNode': {},
    'AnalysisDefinition': {r['name']: SimpleNamespace(**r) for r in PAIRS['AnalysisDefinition']},
    'GraphCompilerDefinition': {r['name']: SimpleNamespace(**r) for r in PAIRS['GraphCompilerDefinition']}})
run = lambda name, **p: call_analysis(M, name, p)

# ---- the doors
names = [r['name'] for r in PAIRS['AnalysisDefinition']]
check('LQR and LQG are doors of the control space beside the others: two that only read, one that keeps a design',
      {'controlspace-lqr', 'controlspace-lqg', 'controlspace-lqg-design'} <= set(names)
      and is_read_only(A.lqr) and is_read_only(A.lqg) and not is_read_only(A.lqg_design)
      and len(PAIRS['SolutionDefinition']) == len(names), names)

# ---- LQR against a hand solution (one state: the Riccati equation is a quadratic)
a, b, q, r = 0.9, 0.5, 3.0, 0.7
pp = (-(r - q * b * b - a * a * r) + math.sqrt((r - q * b * b - a * a * r) ** 2 + 4 * b * b * q * r)) / (2 * b * b)
k_hand = a * b * pp / (r + b * b * pp)
res = run('controlspace-lqr', control_plant='scalar', period_s=0.01, q=[q], r=r)
check('one-state LQR equals the hand solution of its quadratic: K = %.6f, closed-loop pole a - bK = %.6f'
      % (k_hand, a - b * k_hand),
      res['ok'] and abs(res['K'][0][0] - k_hand) < 1e-9 and abs(res['poles'][0][0] - (a - b * k_hand)) < 1e-9
      and res['riccati_residual'] < 1e-9, res)
res = run('controlspace-lqr', control_plant='cart', period_s=0.01, q=[100.0, 1.0], r=0.1, setpoint=1.0, t_end=4.0)
check('LQR on a 1 kg cart (a mass_damper control-plant row IS a linear model: position, velocity): two gains, both poles '
      'inside the unit circle, residual %.0e; the model\'s step to 1 m settles with under 5 %% overshoot and no '
      'steady error' % res['riccati_residual'],
      res['ok'] and len(res['K'][0]) == 2 and res['slowest_pole'] < 1 and res['riccati_residual'] < 1e-8
      and res['states'] == ['position', 'velocity'] and res['response']['metrics']['overshoot'] < 0.05
      and abs(res['response']['metrics']['steady_state_error']) < 1e-3 and res['response']['metrics']['settling_s'] is not None,
      res.get('response'))
cheap = run('controlspace-lqr', control_plant='cart', period_s=0.01, q=[100.0, 1.0], r=0.001, setpoint=1.0, t_end=4.0)
check('the weights are the design decision: making the drive 100 times cheaper gives a faster response (rise %.2f s '
      'against %.2f s) that asks for a larger drive (%.0f N against %.0f N)'
      % (cheap['response']['metrics']['rise_s'], res['response']['metrics']['rise_s'], cheap['response']['largest_drive'],
         res['response']['largest_drive']),
      cheap['response']['metrics']['rise_s'] < res['response']['metrics']['rise_s']
      and cheap['response']['largest_drive'] > 2 * res['response']['largest_drive'])
ss = run('controlspace-lqr', control_plant='cart-ss', period_s=0.01, q=[100.0, 1.0], r=0.1)
check('the same cart typed in as a state_space control-plant gives the same gains',
      np.allclose(ss['K'], res['K'], rtol=1e-9), (ss.get('K'), res['K']))
ad, bd = SY.discretize(np.array([[0.0, 1.0], [0.0, 0.0]]), np.array([[0.0], [1.0]]), 0.1)
check('discretisation is exact for a drive held over the period: a free mass gives [[1, dt], [0, 1]] and [dt^2/2, dt]',
      np.allclose(ad, [[1, 0.1], [0, 1]]) and np.allclose(bd, [[0.005], [0.1]]))

# ---- nothing assumed
e = lambda **k: run('controlspace-lqr', **dict(dict(control_plant='cart', period_s=0.01, q=[1.0, 1.0], r=1.0), **k)).get('error', '')
check('nothing is assumed: weights not stated, a weight of the wrong size, a free drive (r = 0), no period, a control-plant '
      'with no source, and a model whose unstable state the drive cannot reach are each refused by name',
      'not stated' in e(q=None) and 'must be 2 numbers' in e(q=[1.0]) and 'positive definite' in e(r=0.0)
      and 'period_s' in e(period_s=None) and 'where its numbers came from' in e(control_plant='nosrc')
      and 'no stabilising solution' in run('controlspace-lqr', control_plant='unreachable', period_s=0.01, q=[1.0, 1.0], r=1.0)['error'],
      [e(q=None), e(q=[1.0]), e(r=0.0), e(period_s=None)])

# ---- the estimator against a hand solution, and LQG's separation
w_, v_ = 0.02, 0.5
pe = (-(v_ - w_ - a * a * v_) + math.sqrt((v_ - w_ - a * a * v_) ** 2 + 4 * w_ * v_)) / 2.0
l_hand = a * pe / (pe + v_)
g = run('controlspace-lqg', control_plant='scalar', period_s=0.01, q=[q], r=r, w=[w_], v=v_, noise_source='selftest', integral=False)
check('the one-state Kalman gain equals the hand solution of its quadratic: L = %.6f' % l_hand,
      g['ok'] and abs(g['L'][0][0] - l_hand) < 1e-9 and abs(g['K'][0][0] - k_hand) < 1e-9, g)
LQ = dict(control_plant='cart', period_s=0.01, q=[100.0, 1.0], r=0.1, w=[1e-6, 1e-4], v=1e-6,
          noise_source='selftest premise: a position sensor of 1 mm standard deviation')
g = run('controlspace-lqg', integral=False, **LQ)
model, _f = A.linear_model(M, 'cart')
blk = SY.lqg_block(model, 0.01, LQ['q'], LQ['r'], LQ['w'], LQ['v'], integral=False)
both = sorted(np.abs(np.concatenate([[complex(*z) for z in blk['controller_poles']], [complex(*z) for z in blk['estimator_poles']]])))
loop = sorted(np.abs(SY.closed_loop_poles(blk)))
check('LQG is ONE state-space block with inputs (setpoint, measurement); in loop with the model its poles are exactly '
      'the controller\'s poles and the estimator\'s poles together (the separation principle): %s'
      % ', '.join('%.4f' % z for z in loop),
      g['ok'] and g['block_states'] == 2 and len(g['b'][0]) == 2 and np.allclose(loop, both, atol=1e-8), (loop, both))
el = lambda **k: run('controlspace-lqg', **dict(dict(LQ, integral=False), **k)).get('error', '')
check('LQG refuses what it would have to guess: whether to use integral action, the cost on the summed error, where '
      'the noise figures came from, a measurement with no noise',
      'state integral' in el(integral=None) and 'state qi' in el(integral=True) and 'noise_source' in el(noise_source='')
      and 'positive definite' in el(v=0.0), [el(integral=None), el(integral=True), el(noise_source=''), el(v=0.0)])

# ---- kept as a design, then used like any other design
d1 = run('controlspace-lqg-design', design_name='cart-lqg', actuator='drive', integral=False, setpoint_lo=-2.0, setpoint_hi=2.0,
         out_min=-50.0, out_max=50.0, frac_bits=18, report_every=5, **LQ)
d2 = run('controlspace-lqg-design', design_name='cart-lqgi', actuator='drive', integral=True, qi=2000.0, setpoint_lo=-2.0,
         setpoint_hi=2.0, out_min=-50.0, out_max=50.0, frac_bits=18, report_every=5, **LQ)
dz = M.objectTables['ControlDesign']
check('lqg-design keeps the controller as ordinary rows: a design with its period, control-plant and the weights in its notes, '
      'and five nodes (setpoint, measurement, the block, a limit, the output); a second call with the same name is '
      'refused, not overwritten',
      d1['ok'] and d2['ok'] and d1['nodes'] == ['cart-lqg-sp', 'cart-lqg-y', 'cart-lqg-lqg', 'cart-lqg-lim', 'cart-lqg-out']
      and dz['cart-lqg'].period_s == 0.01 and dz['cart-lqg'].control_plant_ref == 'cart' and 'q=[100.0, 1.0]' in dz['cart-lqg'].notes
      and d2['block_states'] == 3
      and 'not overwritten' in run('controlspace-lqg-design', design_name='cart-lqg', actuator='drive', integral=False, **LQ)['error'],
      (d1, d2.get('error')))
v1 = run('controlspace-validate', design_name='cart-lqg')
r1 = run('controlspace-step-response', design_name='cart-lqg', control_plant='cart', setpoint=1.0, t_end=5.0,
         limits=dict(overshoot_max=0.1, settling_s_max=3.0, steady_state_error_max=0.005))
check('the kept design validates and runs through the SAME step-response door as a PID design, against the control-plant '
      'row: it meets stated limits (overshoot %.3f, settled in %.2f s, steady error %.1e)'
      % (r1['metrics']['overshoot'], r1['metrics']['settling_s'] or float('nan'), r1['metrics']['steady_state_error']),
      v1['ok'] and r1['ok'] and r1['verdict'] == 'met', (r1.get('metrics'), r1.get('margins')))
check('and, as the design states its fraction bits, the trial says how far the firmware\'s fixed point is from the '
      'float reference: %.1f counts at worst at 18 bits, no overflow' % r1['fixed']['worst_difference_counts'],
      r1['fixed']['overflow'] is False and r1['fixed']['worst_difference_counts'] * 2.0 ** -18 < 1e-3, r1['fixed'])
p0 = run('controlspace-step-response', design_name='cart-lqg', control_plant='cart-pushed', setpoint=1.0, t_end=12.0)
p1 = run('controlspace-step-response', design_name='cart-lqgi', control_plant='cart-pushed', setpoint=1.0, t_end=12.0)
check('a steady 1.5 N push the model does not know about: without integral action the loop rests %.4f m off the '
      'setpoint (an LQG design trusts its model); with integral action it rests on it (%.1e m)'
      % (p0['metrics']['steady_state_error'], p1['metrics']['steady_state_error']),
      abs(p0['metrics']['steady_state_error']) > 0.01 and abs(p1['metrics']['steady_state_error']) < 1e-3,
      (p0['metrics'], p1['metrics']))
c = run('controlspace-compile', design_name='cart-lqg')
prog = FX.compile_design(CS.design_specs(M, 'cart-lqg'), 18)
note = next(n for n in prog['notes'] if n['what'] == 'state-space block')
check('it compiles to the firmware\'s integer C through the same compiler: one block of 2 states and 2 inputs, %d '
      'products a period' % note['products'],
      c['ok'] and 'cart_lqg_ctl_step' in c['artifacts'][0]['text'] and note['states'] == 2 and note['inputs'] == 2, c)


def main():
    print('%d/%d checks passed' % (sum(ok), len(ok)))
    return 0 if all(ok) else 1


if __name__ == '__main__':
    sys.exit(main())
