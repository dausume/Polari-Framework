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
# ---- shapes: a nut, an L-shaped bracket, a bar lying askew in its own frame
hexa = [(5.5 / math.sqrt(3) * math.cos(math.radians(60 * n + 30)), 5.5 / math.sqrt(3) * math.sin(math.radians(60 * n + 30))) for n in range(6)]
nut = dict(part('nut M3', (6.35, 5.5, 2.4), 0.4, 12, 'small'), shape=dict(high_mm=2.4, outline_mm=hexa, grips=[dict(opens_mm=5.5, along_deg=0.0, touch_mm=3.2), dict(opens_mm=5.5, along_deg=60.0, touch_mm=3.2)]))
ell = dict(part('bracket', (50.0, 40.0, 20.0), 40.0, 3), shape=dict(high_mm=20.0, outline_mm=[(-15, -12), (35, -12), (35, 0), (-3, 0), (-3, 28), (-15, 28)], grips=[dict(opens_mm=40.0, along_deg=90.0, touch_mm=9.0)]))
c30, s30 = math.cos(math.radians(30)), math.sin(math.radians(30))
bar = dict(part('bar', (80.0, 10.0, 10.0), 60.0, 2), shape=dict(high_mm=10.0, outline_mm=[(x * c30 - y * s30, x * s30 + y * c30) for x, y in ((-40, -5), (40, -5), (40, 5), (-40, 5))], grips=[dict(opens_mm=10.0, along_deg=120.0, touch_mm=12.0)]))
wide = dict(part('supply', (100.0, 90.0, 30.0), 200.0), shape=dict(high_mm=30.0, outline_mm=[(-50, -45), (50, -45), (50, 45), (-50, 45)], grips=[dict(opens_mm=90.0, along_deg=90.0, touch_mm=12.0)]))
so = order([nut, ell, bar, wide])
S_ = T.build(so, K)
bad_ = []
for t in S_['trays']:
    for p in t['places']:
        z0, z1 = p['at_mm'][2], p['at_mm'][2] + p['size_mm'][2]
        for u, v in T._along([tuple(q) for q in p['outline_mm']], 1.0):      # no point of the true outline in the tray's walls
            bad_ += [(p['part'], 'outline in the tray') for b in t['solid']['boxes'] if b[0][0] + 1e-6 < u < b[0][1] - 1e-6 and b[1][0] + 1e-6 < v < b[1][1] - 1e-6 and min(z1, b[2][1]) - max(z0, b[2][0]) > 1e-6][:1]
        if p['grip']:
            v = 0 if p['grip']['along'] == 'x' else 1
            for side in (-1, 1):
                m = p['grip']['at_mm'][v] + side * (p['grip']['width_mm'] / 2.0 + JAW['thick_mm'] / 2.0 + K['play'])
                jaw_ = [None, None, (z1 - p['grip']['reach_mm'], 200.0)]
                jaw_[v] = (m - JAW['thick_mm'] / 2.0, m + JAW['thick_mm'] / 2.0)
                jaw_[1 - v] = (p['at_mm'][1 - v] - JAW['wide_mm'] / 2.0, p['at_mm'][1 - v] + JAW['wide_mm'] / 2.0)
                bad_ += [(p['part'], 'a jaw in the tray') for b in t['solid']['boxes'] if hit(b, jaw_)][:1]
                bad_ += [(p['part'], 'a jaw in the part') for q in T._along([tuple(q) for q in p['outline_mm']], 1.0) if jaw_[0][0] < q[0] < jaw_[0][1] and jaw_[1][0] < q[1] < jaw_[1][1]][:1]
pl = {p['part']: p for t in S_['trays'] for p in t['places']}
check('REAL SHAPES: a nut, an L-shaped bracket and a bar that lies askew each lie free in their pocket, and the jaws go down beside the true outline', S_['fits'] and not bad_ and sum(len(t['places']) for t in S_['trays']) == 18, (S_['why_not'], bad_[:4]))
check('A FLAT NUT STANDS ON A PAD: %.0f mm up, so the jaws reach %.1f mm down, past all its %.1f' % (K['pad'], pl['nut M3']['grip']['reach_mm'], pl['nut M3']['size_mm'][2]), pl['nut M3']['grip']['reach_mm'] > pl['nut M3']['size_mm'][2]
      and abs(pl['nut M3']['grip']['width_mm'] - 5.5) < 0.2 and not pl['nut M3']['grip']['weak'])
across = max(q[0 if pl['bar']['grip']['along'] == 'x' else 1] for q in pl['bar']['outline_mm']) - min(q[0 if pl['bar']['grip']['along'] == 'x' else 1] for q in pl['bar']['outline_mm'])
check('the bar is turned until the jaws close straight across it (%.0f degrees): %.1f mm wide there' % (pl['bar']['turn_deg'], across), abs(across - 10.0) < 1e-6 and abs(pl['bar']['grip']['width_mm'] - 10.0) < 1e-6)
check('the bracket is gripped along its arm, %.0f mm, where the outline under its middle of weight is; what no jaw spans is left to a hand' % pl['bracket']['grip']['width_mm'], abs(pl['bracket']['grip']['width_mm'] - 40.0) < 0.6 and pl['supply']['grip'] is None and S_['only_by_hand'] == ['supply'], pl['bracket']['grip'])
j = T.trays_build(order_json=json.dumps(order(parts)))
check('by name and as JSON it gives the same, and words for a wrong order', j['ok'] and len(json.loads(json.dumps(j))['trays']) <= len(a['trays']) and 'solid' not in j['trays'][0] and max(t['outer_mm'][0] for t in j['trays']) <= 340 and not T.trays_build(order_json='{}')['ok'])
# ---- cut by laser
from shelving.custom import plywood_unit as W  # noqa: E402


def cut_faults(x, o):
    out = []
    for t in x['trays']:
        bx = [(p['name'], b) for p in t['pieces'] for b in W.boxes(p)]
        for (n, a_), (m, b_) in itertools.combinations(bx, 2):
            out += ['%s in %s' % (n, m)] if n != m and hit(a_, b_) else []
        wall = [b for n, b in bx if 'handle' not in n]
        for p in t['places']:
            z0, z1 = p['at_mm'][2], p['at_mm'][2] + p['size_mm'][2]
            screw = next(q['screw'] for q in o['parts'] if q['name'] == p['part'])
            ring = [tuple(q) for q in p['outline_mm']] if p.get('outline_mm') else None
            if screw:
                r_ = screw['shank_mm'] / 2.0
                body = ((p['at_mm'][0] - r_, p['at_mm'][0] + r_), (p['at_mm'][1] - r_, p['at_mm'][1] + r_), (z0, z0 + screw['long_mm']))
                out += ['%s sticks' % p['part'] for b in wall if hit(b, body)][:1]
            elif ring:
                out += ['%s: outline in the wood' % p['part'] for u, v in T._along(ring, 1.0) for b in wall if b[0][0] + 1e-6 < u < b[0][1] - 1e-6 and b[1][0] + 1e-6 < v < b[1][1] - 1e-6 and min(z1, b[2][1]) - max(z0, b[2][0]) > 1e-6][:1]
            else:
                out += ['%s sits in the wood' % p['part'] for b in wall if hit(b, solid_of(p))][:1]
            if p['grip'] and not screw:
                v = 0 if p['grip']['along'] == 'x' else 1
                mid = p['grip'].get('at_mm', p['at_mm'])
                for side in (-1, 1):
                    m = mid[v] + side * (p['grip']['width_mm'] / 2.0 + JAW['thick_mm'] / 2.0 + K['play'])
                    j_ = [None, None, (z1 - min(p['grip']['reach_mm'], p['size_mm'][2] + (2.0 if p['size_mm'][2] < K['flat'] else 0.0)), 300.0)]
                    j_[v] = (m - JAW['thick_mm'] / 2.0, m + JAW['thick_mm'] / 2.0)
                    j_[1 - v] = (p['at_mm'][1 - v] - JAW['wide_mm'] / 2.0, p['at_mm'][1 - v] + JAW['wide_mm'] / 2.0)
                    out += ['a jaw at %s meets the wood' % p['part'] for b in wall if hit(b, j_)][:1]
    return out


lo = order(parts + [nut, ell, bar], drawer_mm=(460.0, 330.0, 70.0))
lz = T.build_laser(lo, T.LASER)
lf = cut_faults(lz, lo)
print('  by laser: %s; sheets %s' % ('; '.join('%.0f x %.0f x %.0f, %.2f kg' % (*t['outer_mm'], t['kg']) for t in lz['trays']), {k_: v['count'] for k_, v in lz['sheets_used'].items()}))
check('CUT BY LASER: the same parts in plywood layers, every one free in its place, every jaw free down to its reach, a nut on the wood left standing between its slots', lz['fits'] and not lf and sum(len(t['places']) for t in lz['trays']) == sum(p['count'] for p in lo['parts'] if p['name'] != 'insert'), (lz['why_not'], lf[:5]))
check('each layer is one piece and every tray has its handles', all(len([1 for q in p['loops'] if W.area(q) > 0]) == 1 for t in lz['trays'] for p in t['pieces']) and all(len(t['handles']) == 2 for t in lz['trays']))
bad2, fit2 = [], 0
for n in range(30):
    ps = [dict(rnd.choice((nut, ell, bar)), name='x%d' % m, count=rnd.randint(1, 6)) if rnd.random() < 0.5 else part('p%d' % m, tuple(round(rnd.uniform(8, 90), 1) for _ in range(3)), 20.0, rnd.randint(1, 4)) for m in range(rnd.randint(1, 8))] + [part('s', (5.5, 5.5, 11.0), 0.7, rnd.randint(1, 80), 'small', M3)]
    o2 = order(ps, drawer_mm=(460.0, 330.0, float(rnd.randint(50, 120))))
    x = T.build_laser(o2, T.LASER)
    fit2 += x['fits']
    bad2 += [(n, f_) for f_ in cut_faults(x, o2)][:2] if x['fits'] else []
check('THIRTY LISTS AT RANDOM BY LASER: %d fit, all of them right' % fit2, not bad2 and fit2 > 10, bad2[:5])
jl = T.trays_build(order_json=json.dumps(lo), made='laser')
check('by name, made by laser, as JSON', jl['ok'] and jl['fits'] and set(jl['sheets_used']) == {'3', '6'} and json.dumps(jl) and not T.trays_build(order_json=json.dumps(lo), made='cast')['ok'])
few = [order([part('plate', (90.0, 40.0, 6.0), 30.0, 2 + n)], drawer_mm=(460.0, 330.0, 70.0)) for n in range(6)]
jm = T.trays_build(order_json=json.dumps(few), made='laser')
alone = sum(v['count'] for e in jm['orders'] for v in e['sheets_used'].values())
as_lot = sum(v['count'] for v in jm['sheets_used'].values())
check('SEVERAL ORDERS AS ONE LOT: six small ones apart take %d sheets, together %d; each answer stays apart; a wrong one among them is said' % (alone, as_lot), jm['ok'] and jm['fits'] and len(jm['orders']) == 6 and as_lot < alone / 2
      and [sum(len(t['places']) for t in e['trays']) for e in jm['orders']] == [2, 3, 4, 5, 6, 7] and not T.trays_build(order_json=json.dumps(few + [{}]), made='laser')['ok'] and T.trays_build(order_json=json.dumps(few))['sheets_used'] == {})
many = order(parts + [part('panel', (110.0, 100.0, 8.0), 90.0, 6)])
got = {n: T.build(many, dict(K, most=T.printer(n)[0])) for n in ('voron-0.2-fdm', 'voron-2.4-250-fdm', 'voron-2.4-300-fdm', 'voron-2.4-350-fdm')}
check('EVERY VORON SIZE BY NAME: trays needed %s; the 0.2 cannot hold the panels and says so; a printer we do not have is refused' % ', '.join('%s %s' % (n[6:-4], len(x['trays']) if x['fits'] else 'no') for n, x in got.items()),
      not got['voron-0.2-fdm']['fits'] and all(got[n]['fits'] for n in list(got)[1:]) and len(got['voron-2.4-350-fdm']['trays']) <= len(got['voron-2.4-250-fdm']['trays'])
      and all(t['outer_mm'][0] <= 340 and t['outer_mm'][1] <= 340 for t in got['voron-2.4-350-fdm']['trays']) and refused(lambda: T.printer('ender-3')))
lw = [T.build_laser(dict(lo, carry_kg=c), T.LASER) for c in (5.0, 0.9 * max(t['full_kg'] for t in lz['trays']))]
n_of = lambda x: sorted(p['part'] for t in x['trays'] for p in t['places'])
check('A PLYWOOD TRAY TOO HEAVY IS SHARED OUT: a tenth less than the heaviest may be carried: more trays, each light enough, no part lost', lw[1]['fits'] and len(lw[1]['trays']) > len(lw[0]['trays']) and all(t['full_kg'] <= 0.9 * max(q['full_kg'] for q in lz['trays']) + 1e-9 for t in lw[1]['trays']) and n_of(lw[1]) == n_of(lw[0]), lw[1]['why_not'])
x = T.build_laser(dict(lo, carry_kg=0.01), T.LASER)
check('a limit no tray can keep is said, not hidden', not x['fits'] and x['why_not'])
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
