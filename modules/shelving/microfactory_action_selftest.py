"""Selftest of shelving.custom.microfactory_action (mfc-3/mfc-4).  python -m shelving.microfactory_action_selftest"""
import sys

import numpy as np

from shelving.custom import microfactory_action as A

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


W = 10.0 * A.G_N * 1.25
B = A.body(10.0, [0, 0, 0])
h = lambda n, x, cap=1000.0, **k: A.lifting_support(n, 'hoist', [x, 0, 500], cap, **k)

r = A.solve(B, [h('h1', -100), h('h2', 300)])
f = {s['name']: s['force_n'] for s in r['shares']}
check('two hoists: the lever rule (0.75 / 0.25 of 10 kg x g x 1.25), unique, ok', r['ok'] and r['verdict'] == 'unique'
      and abs(f['h1'] - 0.75 * W) < 1e-6 and abs(f['h2'] - 0.25 * W) < 1e-6, r)
check('two hoists: utilisation = share / capacity; worst named', abs(r['worst_utilisation'] - 0.75 * W / 1000) < 1e-9
      and r['worst_element'] == 'h1')
check('a capacity below the share is refused', A.solve(B, [h('h1', -100, 50.0), h('h2', 300)])['ok'] is False)
r3 = A.solve(B, [h('h1', -100), h('h2', 0), h('h3', 300)])
check('three collinear position-controlled hoists: indeterminate (degree 1), ok None, a feasible split still shown',
      r3['ok'] is None and r3['verdict'] == 'indeterminate' and r3['redundant_degree'] == 1
      and abs(sum(s['force_n'] for s in r3['shares']) - W) < 1e-6, r3)
# middle hoist force controlled, command c +- 5 N: the outer two take (W - c) by the lever rule; a deviation d in the
# middle moves h1 by -0.75 d and h3 by -0.25 d
rf = A.solve(B, [h('h1', -100), h('h2', 0, control='force', force_tol_n=5.0), h('h3', 300)])
sf = {s['name']: s for s in rf['shares']}
check('force-controlled middle hoist (+-5 N): unique split; worst deviations 3.75 / 5 / 1.25 N by hand',
      rf['verdict'] == 'force-controlled split' and rf['ok']
      and abs(sf['h1']['worst_deviation_n'] - 3.75) < 1e-9 and abs(sf['h2']['worst_deviation_n'] - 5.0) < 1e-9
      and abs(sf['h3']['worst_deviation_n'] - 1.25) < 1e-9, rf)
cmd = (0.75 * W - 1.25) / 1.75
check('force-controlled split: the min-worst command equalises h1 and h2: 0.75 (W - c) + 3.75 = c + 5, by hand',
      abs(sf['h2']['force_n'] - cmd) < 1e-6 and abs(sf['h1']['utilisation'] - sf['h2']['utilisation']) < 1e-9,
      (sf['h2']['force_n'], cmd))
check('force control with no stated tolerance: robust answer unknown (ok None)',
      A.solve(B, [h('h1', -100), h('h2', 0, control='force'), h('h3', 300)])['ok'] is None)
check('one hoist off the centre of mass: mechanism (the body swings), refused',
      A.solve(B, [h('h1', 100)])['ok'] is False and 'mechanism' in A.solve(B, [h('h1', 100)])['why'])
lp = A.solve(B, [A.lifting_support('l1', 'lift', [100, 0, -50], 1000.0), h('h1', 200)])
check('lift and hoist both on one side of the centre of mass: would need a pull from the lift -> infeasible',
      lp['ok'] is False and 'pushing where they pull' in lp['why'], lp)
lu = A.solve(B, [A.lifting_support('l1', 'lift', [0, 0, -50], None), h('h1', 0)])
check('an unknown capacity keeps ok None and is named', lu['ok'] is None and lu['unknown_capacity'] == ['l1'], lu)
# an arm with an identity Jacobian (6 joints, J = I): tau = tau0 + [F; M] at the tool point
arm = A.arm_support('a', [0, 0, 0], tau0_nm=[0, 0, 1.0, 0, 0, 0], jp=np.hstack([np.eye(3), np.zeros((3, 3))]),
                    jr=np.hstack([np.zeros((3, 3)), np.eye(3)]), rating_nm=[200.0] * 6, rating_kind='test')
ra = A.solve(B, [arm])
sa = ra['shares'][0]
check('arm alone at the centre of mass: F = (0, 0, W), tau_z = 1 + W, utilisation (1 + W) / 200',
      ra['ok'] and np.allclose(sa['force_n'], [0, 0, W], atol=1e-6) and abs(sa['tau_nm'][2] - (1 + W)) < 1e-6
      and abs(ra['worst_utilisation'] - (1 + W) / 200) < 1e-9, ra)
ra2 = A.solve(A.body(10.0, [0, 0, 0], [dict(force_n=[0, 4.0, 0], point_mm=[0, 0, 100], basis='test')]), [arm])
check('arm: an insertion load (x 1.25) at 100 mm adds Fy = -5 N and the moment (0.1 m x 5 N) about x',
      np.allclose(ra2['shares'][0]['force_n'], [0, -5.0, W], atol=1e-6)
      and abs(ra2['shares'][0]['moment_nm'][0] - 0.5) < 1e-6, ra2['shares'][0])
rh = A.solve(B, [arm, h('h1', 0, control='force', force_tol_n=2.0)])
sh = {s['name']: s for s in rh['shares']}
check('arm (position) + force-controlled hoist: unique; the arm sees the hoist\'s +-2 N; the hoist takes the most it '
      'can before the arm becomes the worst', rh['ok'] and rh['verdict'] == 'force-controlled split'
      and abs(sh['h1']['worst_deviation_n'] - 2.0) < 1e-9 and sh['h1']['force_n'] > 0.5 * W, rh)
check('unknown mass: no answer', A.solve(A.body(None, [0, 0, 0]), [arm])['ok'] is None)

r1 = A.solve(B, [A.lifting_support('l1', 'lift', [0, 0, -50], 1000.0)])
check('one lift under the centre of mass: balanced, but 5 directions held by nothing (it would tip): reported',
      r1['ok'] and r1['unconstrained'] == 5 and 'tips' in r1['unconstrained_note'] and ra['unconstrained'] == 0, r1)

print('%d/%d' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
