"""Selftest of the data shelving.custom.openarm_plan_a_joints.  From modules/: PYTHONPATH=.:.. python3 -m shelving.openarm_plan_a_selftest"""
import math
import sys

from shelving.custom.openarm_plan_a_joints import PLAN_A as D

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


P, F, J = ({r['name']: r for r in D[k]} for k in ('pieces', 'features', 'joints'))
check('every name once: %d pieces and hardware lines, %d features, %d joints' % (len(P), len(F), len(J)), len(P) == len(D['pieces']) and len(F) == len(D['features']) and len(J) == len(D['joints']))
check('every joint names pieces, features and fasteners that are there, and each feature is of its own piece', all(j['instance_a'] in P and j['instance_b'] in P and set(j['fastener_refs_json']) <= set(P) and all(F[f]['variant_ref'] == j['instance_' + s]
      for s in 'ab' for f in j['feature_' + s] or []) for j in D['joints']))


def world(n, v, t):
    m = P[n]['placement_json']
    return [sum(m[i][k] * v[k] for k in range(3)) + t * m[i][3] for i in range(3)]


worst, square = 0.0, 0.0
for j in D['joints']:
    for a, b in zip(j['feature_a'] or [], j['feature_b'] or []):
        p, q = world(j['instance_a'], F[a]['origin_json'], 1), world(j['instance_b'], F[b]['origin_json'], 1)
        u, w = world(j['instance_a'], F[a]['axis_json'], 0), world(j['instance_b'], F[b]['axis_json'], 0)
        d = [y - x for x, y in zip(p, q)]
        along = sum(x * y for x, y in zip(d, u))
        worst = max(worst, math.sqrt(max(0.0, sum(x * x for x in d) - along ** 2)))
        square = max(square, 1.0 - abs(sum(x * y for x, y in zip(u, w))))
check('PUT IN THEIR PLACES THE HOLES MEET: at the worst %.3f mm beside one another, all parallel' % worst, worst < 0.15 and square < 1e-6, (worst, square))
n = {k: sum(1 for j in D['joints'] if k in j['fastener_refs_json']) for k in P if P[k]['quantity_role'] == 'fastener'}
check('as many places as fasteners: a line of screws or pins has one hole each', all(P[j['fastener_refs_json'][0]]['quantity'] == len(j['feature_a']) for j in D['joints'] if j['tool_way']))
check('no torque is claimed, and the order thought of holds every joint once', all(j['preload_json'] is None for j in D['joints']) and sorted(D['order_thought']) == sorted(J))
seen, up = [], {}


def root(q):
    while up.get(q, q) != q:
        q = up[q]
    return q


for k in ('1', '2', '4', '6'):
    up['drive_joint%s_output' % k] = 'drive_joint%s_housing' % k
for name in D['order_thought']:
    j = J[name]
    seen += [(name, q) for q in j['in_the_way_at_rest'] if j['tool_way'] and root(q) in (root(j['instance_a']), root(j['instance_b']))]
    for q in [j['instance_a']] + j['fastener_refs_json']:
        if root(q) != root(j['instance_b']):
            up[root(q)] = root(j['instance_b'])
check('EVERY SCREW CAN BE REACHED WHEN ITS TURN COMES, but for the one that needs the elbow bent; and at the end all hangs together (the rivet nuts sit in the cover)', seen == [('plate-root', 'upper_arm_right')] and 'elbow bent' in J['plate-root']['tool_needs_clear']
      and {k for k in P if root(k) != root('base_plate')} == {'hw-cover-nuts'}, (seen, {k for k in P if root(k) != root('base_plate')}))
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
