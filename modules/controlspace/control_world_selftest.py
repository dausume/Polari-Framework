"""Selftest of control-plants taken from the physics bench (cs-7): a MuJoCo world linearised, reviewed against itself, an LQG
controller designed on the linear model and tried against the world. Needs mujoco (a capped container).
From modules/:  PYTHONPATH=.:.. python3 -m controlspace.control_world_selftest"""
import json
import math
import sys
from types import SimpleNamespace

import mujoco
import numpy as np

from controlspace import controlspace_seed as S
from controlspace.custom import control_analyses as A
from controlspace.custom import control_synthesis as SY
from polariNoCode.analysis_calls import call_analysis, is_read_only

ok = []


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


# An inverted pendulum: a 0.5 kg ball 0.3 m ABOVE a hinge, a torque motor on the hinge. Upright (angle 0) is a rest
# point the world leaves on its own; `side` is the same pendulum drawn lying sideways (not a rest point).
MASS, ARM, RADIUS, DAMP, G, H = 0.5, 0.3, 0.02, 0.05, 9.81, 0.002
XML = """
<mujoco>
  <option timestep="%g" gravity="0 0 -%g"/>
  <worldbody>
    <body name="pole" pos="0 0 0.5">
      <joint name="pivot" type="hinge" axis="0 1 0" damping="%g"/>
      <geom type="sphere" pos="%s" size="%g" mass="%g"/>
    </body>
  </worldbody>
  <actuator><motor name="pivot_motor" joint="pivot" ctrlrange="-3 3"/></actuator>
</mujoco>
"""
UP = XML % (H, G, DAMP, '0 0 %g' % ARM, RADIUS, MASS)
SIDE = XML % (H, G, DAMP, '%g 0 0' % ARM, RADIUS, MASS)

PAIRS = {}
for _n, _c, _r in S.CONTROLSPACE_SEED_PAIRS:
    PAIRS.setdefault(_n, []).extend(_r)
M = SimpleNamespace(objectTables={
    'ControlDesign': {}, 'ControlNode': {}, 'ControlPlant': {},
    'AnalysisDefinition': {r['name']: SimpleNamespace(**r) for r in PAIRS['AnalysisDefinition']}})
run = lambda name, **p: call_analysis(M, name, p)

W = dict(world_xml=UP, actuator='pivot_motor', joint='pivot', input_unit='N m', output_unit='rad')
r = run('controlspace-control-plant-from-world', control_plant_name='pend-lin', keep_world_as='pend-world', at='model',
        review_drive=0.01, review_s=0.2, **W)
print('     MuJoCo %s; poles %s; review %s %s' % (mujoco.__version__, r.get('poles'), r.get('review'), r.get('error')))
inertia = MASS * ARM ** 2 + 0.4 * MASS * RADIUS ** 2
ad, _bd = SY.discretize(np.array([[0.0, 1.0], [MASS * G * ARM / inertia, -DAMP / inertia]]), np.array([[0.0], [1.0 / inertia]]), H)
hand = sorted(abs(np.linalg.eigvals(ad)), reverse=True)
check('a MuJoCo world becomes a control-plant: the upright pendulum linearised about its rest point is a 2-state model at the '
      'world\'s 2 ms step whose poles (%.5f, %.5f) are the hand model\'s (m g l over the inertia: %.5f, %.5f); the door '
      'says the rest point is unstable' % (r['poles'][0], r['poles'][1], hand[0], hand[1]),
      r['ok'] and not is_read_only(A.plant_from_world) and len(r['states']) == 2 and r['unstable'] is True
      and max(abs(a - b) for a, b in zip(r['poles'], hand)) < 5e-4 and r['states'][0] == 'position of pivot', r)
row = M.objectTables['ControlPlant']['pend-lin']
check('the control-plant row says how it was made (MuJoCo version, the world\'s hash, the rest point, the method) and carries '
      'its review: a 0.01 N m step held 0.2 s moves the world %.5f rad and the model is %.1e rad off at worst '
      '(%.3f %% of the motion)' % (r['review']['largest_motion'], r['review']['worst_difference'], 100 * r['review']['relative']),
      'mjd_transitionFD' in row.source and mujoco.__version__ in row.source and 'review:' in row.notes
      and r['review']['relative'] < 0.01 and r['review']['largest_motion'] > 0
      and M.objectTables['ControlPlant']['pend-world'].kind == 'mujoco_world', (row.source, row.notes))
e = lambda **k: run('controlspace-control-plant-from-world', **dict(dict(W, control_plant_name='x', at='model', review_drive=0.01, review_s=0.2), **k)).get('error', '')
check('refused by name: no rest point stated, a pose that is not a rest point (the same pendulum lying sideways), no '
      'review, a joint the world does not have, an existing control-plant name',
      'state `at`' in e(at='') and 'not a rest point' in e(world_xml=SIDE) and 'review_drive' in e(review_drive=None)
      and "no joint 'elbow'" in e(joint='elbow') and 'not overwritten' in e(control_plant_name='pend-lin'),
      [e(at=''), e(world_xml=SIDE), e(review_drive=None), e(joint='elbow'), e(control_plant_name='pend-lin')])

# ---- design on the linear model, try on the world
LQ = dict(control_plant='pend-lin', period_s=0.01, q=[10.0, 0.1], r=1.0, w=[1e-8, 1e-6], v=1e-8,
          noise_source='selftest premise', actuator='pivot_motor', setpoint_lo=-0.5, setpoint_hi=0.5, out_min=-3.0, out_max=3.0)
d = run('controlspace-lqg-design', design_name='balance', integral=False, frac_bits=20, report_every=10, **LQ)
di = run('controlspace-lqg-design', design_name='balance-i', integral=True, qi=200.0, **LQ)
check('an LQG controller is designed on that model at a 10 ms loop (five world steps: the model is carried to the '
      'loop\'s period exactly) and kept as a design', d['ok'] and di['ok'], (d.get('error'), di.get('error')))
lin = run('controlspace-step-response', design_name='balance', control_plant='pend-lin', setpoint=0.2, t_end=4.0)
wld = run('controlspace-step-response', design_name='balance', control_plant='pend-world', setpoint=0.2, t_end=4.0)
wli = run('controlspace-step-response', design_name='balance-i', control_plant='pend-world', setpoint=0.2, t_end=6.0)
print('     linear %s\n     world  %s\n     world+i %s' % (lin.get('metrics') or lin.get('error'), wld.get('metrics') or wld.get('error'),
                                                          wli.get('metrics') or wli.get('error')))
check('through the SAME step-response door, the design holds the pendulum 0.2 rad off upright on the linear model '
      '(steady error %.1e rad) and on the MuJoCo world itself (%.4f rad off: the world\'s gravity torque is m g l '
      'sin(angle), the model\'s is m g l x angle, and this design has no integral action to take up the difference)'
      % (lin['metrics']['steady_state_error'], wld['metrics']['steady_state_error']),
      lin['ok'] and wld['ok'] and abs(lin['metrics']['steady_state_error']) < 1e-6
      and 1e-5 < abs(wld['metrics']['steady_state_error']) < 0.02 and wld['metrics']['settling_s'] is not None,
      (lin.get('metrics'), wld.get('metrics')))
check('with integral action the same weights rest on the setpoint in the world (%.1e rad)' % abs(wli['metrics']['steady_state_error']),
      wli['ok'] and abs(wli['metrics']['steady_state_error']) < 1e-4, wli.get('metrics'))
check('and the firmware\'s fixed point (20 fraction bits) balances the world too: it ends %.1f counts from the float '
      'reference, no overflow' % wld['fixed'].get('final_difference_counts', float('nan')),
      wld['fixed'].get('overflow') is False and wld['fixed']['final_difference_counts'] < 2000, wld['fixed'])
make, _f = A.plant_factory(M, 'pend-world')
step, read = make()
step(0.01, 0.01)
for _ in range(300):
    step(0.0, 0.01)
check('left alone after a 0.01 N m nudge the world falls (%.2f rad after 3 s): the balance above is the controller\'s doing'
      % read(), abs(read()) > 1.0, read())


def main():
    print('%d/%d checks passed' % (sum(ok), len(ok)))
    return 0 if all(ok) else 1


if __name__ == '__main__':
    sys.exit(main())
