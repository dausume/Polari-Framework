"""srx-6: the two small purpose campaigns (pure SRM): axial pushed for torque, radial for speed. Gates only (no FEM)."""
import itertools
import json
import importlib
import sys

from experiment_optimization.motor_campaign_seed import SEED_MOTOR_CAMPAIGNS as C, SEED_MOTOR_PARAMETERS as P
from motors.custom import campaign_srm as A

n = [0, 0]


def check(msg, ok):
    n[0] += 1; n[1] += bool(ok)
    print(('PASS' if ok else 'FAIL') + ': ' + msg)


check('a swept key wins over the held default; a held key fills in',
      A.with_defaults({'teeth': 'A'}, {'design_defaults': {'teeth': 'B', 'steel': 's'}}) == {'teeth': 'A', 'steel': 's'})
check('no design_defaults leaves the design as it is', A.with_defaults({'x': 1}, {}) == {'x': 1})
for name, cond in (('exp:srm-axial-torque', [300.0, 600.0]), ('exp:srm-radial-speed', [3000.0, 6000.0])):
    c = next(x for x in C if x['name'] == name)
    fx = json.loads(c['fixed_json'])
    ad = importlib.import_module(c['adapter'].split(':')[0])
    ps = [p for p in P if p['campaign_ref'] == name and p['role'] == 'design']
    combos = list(itertools.product(*[json.loads(p['values_json']) for p in ps]))
    check('%s: 3 levers x 2 levels = 8 designs, cap 8' % name, len(ps) == 3 and len(combos) == 8 and
          c['max_candidates'] == 8)
    sp = next(p for p in P if p['campaign_ref'] == name and p['param'] == 'speed_rpm')
    check('%s: its purpose speed corners %s' % (name, cond), json.loads(sp['values_json']) == cond)
    ok = all(all(g['ok'] for g in ad.gates({p['param']: v for p, v in zip(ps, k)}, fx)[0]) for k in combos)
    check('%s: every design passes every gate (held choices filled from design_defaults)' % name, ok)
print('%d/%d checks passed' % (n[1], n[0]))
sys.exit(0 if n[0] == n[1] else 1)
