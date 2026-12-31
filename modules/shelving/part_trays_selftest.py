"""Selftest of shelving.custom.part_trays.  From modules/: PYTHONPATH=.:.. python3 -m shelving.part_trays_selftest"""
import itertools
import json
import math
import random
import sys

from shelving.custom import part_trays as T

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


def refused(fn):
    try:
        fn()
    except ValueError:
        return True
    return False


JAW = dict(opens_mm=60.0, thick_mm=6.0, wide_mm=14.0, deep_mm=25.0)          # MADE UP for this selftest
part = lambda name, size, g, count=1, need='body', screw=None: dict(name=name, size_mm=size, g=g, count=count, need=need, screw=screw)
order = lambda parts, **c: dict(dict(drawer_mm=(460.0, 300.0, 60.0), parts=parts, jaw=JAW, carry_kg=5.0), **c)
hit = lambda a, b: all(min(p[1], q[1]) - max(p[0], q[0]) > 1e-6 for p, q in zip(a, b))
K = T.KNOBS


def solid_of(x):
    c, s = x['at_mm'], x['size_mm']
    return ((c[0] - s[0] / 2.0, c[0] + s[0] / 2.0), (c[1] - s[1] / 2.0, c[1] + s[1] / 2.0), (c[2], c[2] + s[2]))


def faults(a, o):
    """every part free in its pocket, every jaw free beside it, nothing over the rim, nothing lost"""
    out, seen = [], {}
    screws = {p['name']: p['screw'] for p in o['parts']}
    for n, t in enumerate(a['trays']):
        W, D, H = t['outer_mm']
        out += ['tray %d too large' % n] if W > min(K['most'][0], o['drawer_mm'][0]) or D > min(K['most'][1], o['drawer_mm'][1]) or H > o['drawer_mm'][2] else []
        lying = [(p, solid_of(p)) for p in t['places'] if not screws[p['part']]]
        for p, s in lying:
            out += ['%s sits in the tray' % p['part'] for b in t['solid']['boxes'] if hit(b, s)][:1]
            out += ['%s over the rim' % p['part']] if s[2][1] > H - K['over'] + 1e-6 else []
            if p['grip']:
                v = 0 if p['grip']['along'] == 'x' else 1
                for side in (-1, 1):                              # each jaw, open as wide as the gap allows, down to its reach
                    m = p['at_mm'][v] + side * (p['size_mm'][v] / 2.0 + JAW['thick_mm'] / 2.0 + K['play'])
                    j = [None, None, (s[2][1] - p['grip']['reach_mm'], H + 50)]
                    j[v] = (m - JAW['thick_mm'] / 2.0, m + JAW['thick_mm'] / 2.0)
                    j[1 - v] = (p['at_mm'][1 - v] - JAW['wide_mm'] / 2.0, p['at_mm'][1 - v] + JAW['wide_mm'] / 2.0)
                    out += ['a jaw at %s meets the tray' % p['part'] for b in t['solid']['boxes'] if hit(b, j)][:1]
                    out += ['a jaw at %s meets %s' % (p['part'], q['part']) for q, r in lying if q is not p and hit(r, j)][:1]
        out += ['%s in %s' % (p['part'], q['part']) for (p, s), (q, r) in itertools.combinations(lying, 2) if hit(s, r)]
        for x in t['places']:
            seen[x['part']] = seen.get(x['part'], 0) + 1
        for c in t['cells']:
            seen[c['part']] = seen.get(c['part'], 0) + c['count']
    want = {}
    for p in o['parts']:
        want[p['name']] = want.get(p['name'], 0) + p['count']
    return out + (['lost or doubled: %s' % {k: (want[k], seen.get(k)) for k in want if want[k] != seen.get(k)}] if a['fits'] and want != seen else [])


M3 = dict(shank_mm=3.0, head_mm=5.5, long_mm=8.0)
parts = [part('plate', (90.0, 40.0, 6.0), 30.0, 4), part('motor', (42.0, 42.0, 34.0), 250.0, 2), part('board', (100.0, 70.0, 15.0), 60.0, 1, 'board'), part('screw M3x8', (5.5, 5.5, 11.0), 0.7, 40, 'small', M3), part('insert', (4.0, 4.0, 4.0), 0.3, 60, 'small')]
a = T.build(order(parts), K)
f = faults(a, order(parts))
print('  %d trays: %s' % (len(a['trays']), '; '.join('%.0f x %.0f x %.0f, %.2f kg, %.2f full' % (*t['outer_mm'], t['kg'], t['full_kg']) for t in a['trays'])))
check('EVERY PART HAS ITS PLACE: none lost, none in another, none in the tray, none over the rim, and the open jaws go down beside each one that is gripped', a['fits'] and not f, (a['why_not'], f))
check('EACH PLACE SAYS HOW TO TAKE IT: where, how turned, grip across its narrower way, from above, how far to lift', all(p['grip'] is None or (p['grip']['from'] == 'above' and p['grip']['lift_mm'] > 0 and p['grip']['width_mm'] <= JAW['opens_mm']) for t in a['trays'] for p in t['places'])
      and all(p['grip']['width_mm'] == 40.0 for t in a['trays'] for p in t['places'] if p['part'] == 'plate'))
check('what only a hand can take is said: %s' % ', '.join(a['only_by_hand']), a['only_by_hand'] == ['board', 'insert'])
s = [(p, t) for t in a['trays'] for p in t['places'] if p['part'].startswith('screw')]
check('SCREWS STAND HEAD UP, each in its own hole: %d of 40, no two heads touch' % len(s), len(s) == 40 and all(math.dist(p['at_mm'][:2], q['at_mm'][:2]) >= 5.5 + K['screw_gap'] - 1e-6 for (p, t), (q, u) in itertools.combinations(s, 2) if t is u)
      and sum(len(t['solid']['holes']) for t in a['trays']) == 40)
t = a['trays'][0]
foot = t['solid']['boxes'][0]
check('TRAYS STACK: the foot goes into a rim of the same size with %.1f mm of play, and one more adds %.0f mm' % (K['foot_play'], t['stacks_mm']), foot[0][0] == K['wall'] + K['foot_play'] and t['stacks_mm'] == t['outer_mm'][2] - K['foot'])
check('a tray holds no more than one may carry', all(t['full_kg'] <= 1.0 for t in T.build(order(parts, carry_kg=1.0), K)['trays']) and len(T.build(order(parts, carry_kg=1.0), K)['trays']) >= len(a['trays']))
low = T.build(order([part('plate', (90.0, 40.0, 6.0), 30.0, 4)], drawer_mm=(460.0, 300.0, 20.0)), K)
check('A LOW DRAWER: the tray fits %.0f mm, without handle slots; a higher one has two' % low['trays'][0]['outer_mm'][2], low['fits'] and low['trays'][0]['handles'] == [] and len(a['trays'][0]['handles']) == 2 and not faults(low, order([part('plate', (90.0, 40.0, 6.0), 30.0, 4)], drawer_mm=(460.0, 300.0, 20.0))))
no = T.build(order([part('beam', (400.0, 20.0, 20.0), 300.0), part('tall', (50.0, 50.0, 49.0), 100.0, need='body')], drawer_mm=(460.0, 300.0, 40.0)), K)
check('what does not go into a tray is named with the reason: %s' % '; '.join(no['why_not']), not no['fits'] and len(no['why_not']) == 2)
check('a wrong order is refused', refused(lambda: T.build(order([]), K)) and refused(lambda: T.build(order([part('x', (1.0, 1.0, 0.0), 1.0)]), K)) and refused(lambda: T.build(order(parts), {})))
rnd, bad, fits = random.Random(3), [], 0
for n in range(60):
    ps = []
    for m in range(rnd.randint(1, 9)):
        need = rnd.choice(('body', 'body', 'board', 'small'))
        size = tuple(round(rnd.uniform(*((3, 9) if need == 'small' else (8, 120))), 1) for _ in range(3))
        ps.append(part('p%d' % m, size, round(rnd.uniform(0.2, 400.0), 1) if need != 'small' else 1.0, rnd.randint(1, 60) if need == 'small' else rnd.randint(1, 5), need, M3 if need == 'small' and rnd.random() < 0.5 else None))
    o = order(ps, drawer_mm=(float(rnd.randint(150, 500)), float(rnd.randint(150, 330)), float(rnd.randint(40, 140))))
    r = T.build(o, K)
    fits += r['fits']
    bad += [(n, x) for x in faults(r, o)][:2]
check('SIXTY LISTS OF PARTS AT RANDOM: %d go into trays whole, the others name what does not; every place and every jaw is free' % fits, not bad and 10 < fits < 60, bad[:5])
g = T.solids(a['trays'], (250.0, 220.0, 270.0))
check('the drawing file for the printer holds every tray', len(json.loads(json.dumps(g))['parts']) == len(a['trays']))
j = T.trays_build(order_json=json.dumps(order(parts)))
check('by name and as JSON it gives the same, and words for a wrong order', j['ok'] and len(json.loads(json.dumps(j))['trays']) == len(a['trays']) and 'solid' not in j['trays'][0] and not T.trays_build(order_json='{}')['ok'])
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
