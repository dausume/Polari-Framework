"""Selftest of shelving.custom.plywood_cabinet.  From modules/: PYTHONPATH=.:.. python3 -m shelving.plywood_cabinet_selftest"""
import itertools
import math
import random
import sys

from shelving.custom import plywood_cabinet as C
from shelving.custom import plywood_unit as W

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


def meets(a, b, k, lo, hi):
    """does any box of a run into one of b on its way from lo to hi along axis k? exact"""
    o = [i for i in range(3) if i != k]
    return any(all(min(x[i][1], y[i][1]) - max(x[i][0], y[i][0]) > 0.01 for i in o) and y[k][0] - x[k][1] + 0.01 < hi and y[k][1] - x[k][0] - 0.01 > lo for x in a for y in b)


def faults(a, k):
    d, out = a['design'], []
    ps = d['pieces']
    bx = [W.boxes(p) for p in ps]
    out += ['%s in %s' % (ps[i]['name'], ps[j]['name']) for i, j in itertools.combinations(range(len(ps)), 2) if W.clashes(bx[i], bx[j]) > 0]
    fixed = [q for p, b in zip(ps, bx) if p['kind'] in ('side', 'flat') for q in b]
    backs = [q for p, b in zip(ps, bx) if p['kind'] == 'back' for q in b]
    who = {}
    for p, b in zip(ps, bx):
        if p['kind'] == 'drawer':
            who.setdefault(p['name'].rsplit(', ', 1)[0], []).extend(b)
    l = d['box_l']
    for n, one in who.items():
        rest = fixed + [q for m, b in who.items() if m != n for q in b]
        moved = [(x, (y[0] - l, y[1] - l), z) for x, y, z in one]
        out += [n + ' sticks'] if meets(one, rest, 1, -l, 0.0) else []
        out += [n + ' is not stopped'] if not meets(one, fixed, 1, -l - 0.1, -l) else []
        out += [n + ' does not go in from behind'] if meets(one, rest, 1, 0.0, d['whole'] + 60) else []
        out += [n + ' is not shut in'] if not meets(one, backs, 1, 0.0, k['end_gap'] + 1.0) else []
        out += [n + ' does not rest'] if not meets(one, fixed, 2, -k['play_up'] - 0.1, 0.0) else []
        out += [n + ' is not held down when out'] if not meets(moved, fixed, 2, 0.0, k['play_up'] + 0.1) else []
    for c in {p['name'].split(', ')[1] for p in ps if p['kind'] == 'back'}:
        b = [q for p, x in zip(ps, bx) if p['kind'] == 'back' and p['name'].endswith(c) for q in x]
        out += ['the back of %s does not lift out' % c] if meets(b, fixed, 2, 0.0, d['height'] + 20) else []
    room = (k['bed_mm'][0] - k['edge_mm'], k['bed_mm'][1] - k['edge_mm'])
    out += ['%s off the bed' % i['name'] for s in a['sheets'] for i in s['items'] if i['x'] < k['edge_mm'] - 1e-9 or i['y'] < k['edge_mm'] - 1e-9 or i['x'] + i['size_mm'][0] > room[0] + 1e-6 or i['y'] + i['size_mm'][1] > room[1] + 1e-6]
    for s in a['sheets']:
        for p, q in itertools.combinations(s['items'], 2):
            if all(p[c] < q[c] + q['size_mm'][n] + k['gap_mm'] - 1e-6 and q[c] < p[c] + p['size_mm'][n] + k['gap_mm'] - 1e-6 for n, c in enumerate('xy')):
                out.append('%s over %s on the sheet' % (p['name'], q['name']))
    grain = {p['name']: p['grain'] for p in ps}
    want = {p['name']: W.flat(p)[0] for p in ps}
    for s in a['sheets']:
        for i in s['items']:
            x = max(v for v, _ in want[i['name']]), max(v for _, v in want[i['name']])
            if tuple(round(v, 6) for v in i['size_mm']) != tuple(round(v, 6) for v in (x if s['grain'] == 'along' else x[::-1])):
                out.append('%s lies against its grain (%s)' % (i['name'], grain[i['name']]))
    cut = sum(W.area(q) for s in a['sheets'] for i in s['items'] for q in i['loops'])
    out += ['pieces lost in cutting'] if abs(cut - sum(p['area_mm2'] for p in ps)) > 1.0 or sum(len(s['items']) for s in a['sheets']) != len(ps) else []
    return out


D = lambda high, kg, heaviest=None: dict(high_mm=high, kg=kg, heaviest=heaviest)
K = dict(C.KNOBS, bed_mm=C.laser('fabulaser-mini-laser'))
check('the bed is read from our open tools, %.0f x %.0f; a tool that is no laser is refused' % K['bed_mm'], K['bed_mm'] == (600, 400) and refused(lambda: C.laser('milo-v2.0-cnc')))
order = lambda **c: dict(dict(inside_mm=(460.0, 300.0), columns=[[D(60, 10.4, dict(kg=1.0, size_mm=(20, 300))), D(60, 5.0), D(40, 3.0), D(40, 2.0)]], load_factor=2.0, tip_margin=2.5, open_rule='one', form='bench'), **c)
a = C.build(order(), K)
print('  %.0f x %.0f x %.0f mm, tail %.0f, floors %s, %.1f kg empty, sheets %s' % (*a['outer_mm'], a['tail_mm'], [f['floor_mm'] for f in a['floors']], a['empty_kg'], {t: v['count'] for t, v in a['sheets_used'].items()}))
check('A CABINET FOR A BENCH, heights and loads as ordered: it fits, every piece in its place, every drawer slides, stops, rests and is held down when right out; all pieces on the laser', a['fits'] and not faults(a, K), (a['why_not'], faults(a, K)))
f = a['floors']
check('THE HEAVY DRAWER GETS MORE: a floor of %.0f mm against %.0f, runners of %s against %s; each floor says why' % (f[0]['floor_mm'], f[3]['floor_mm'], f[0]['runner'], f[3]['runner']), f[0]['floor_mm'] > f[3]['floor_mm'] and f[0]['runner'] == 'thick' and f[3]['runner'] == 'thin'
      and all(x['reason'] for x in f) and all(x['sag_mm'] <= x['sag_limit'] and x['floor_mpa'] <= x['floor_allow'] for x in f))
kit = C.build(order(inside_mm=(260.0, 240.0), columns=[[D(60, 3.0), D(40, 2.0)], [D(30, 1.0), D(30, 1.0), D(35, 1.0)]], form='kit'), K)
check('A KIT of two columns with different drawers: it fits, stands %.1f times over with one drawer out on a foot of %.0f mm, a foot 5 shorter would not do' % (kit['margins']['one_out'], kit['foot_mm']), kit['fits'] and not faults(kit, K) and kit['margins']['one_out'] >= 2.5
      and C.stands(C.design(order(inside_mm=(260.0, 240.0), columns=kit and [[D(60, 3.0), D(40, 2.0)], [D(30, 1.0), D(30, 1.0), D(35, 1.0)]], form='kit'), K, [[dict(layers=x['layers'], ribs=x['ribs'], wall=x['wall'], floor_mm=x['floor_mm'], runner=x['runner'], runner_h=x['runner_h'])
          for x in kit['floors'] if x['column'] == c] for c in (1, 2)], kit['tail_mm'], kit['foot_mm'] - 5), order(inside_mm=(260.0, 240.0), columns=[[D(60, 3.0), D(40, 2.0)], [D(30, 1.0), D(30, 1.0), D(35, 1.0)]]))['one'] < 2.5, (kit['why_not'], faults(kit, K)))
# by hand: one drawer floor
fl = C.floor_bears(D(40, 6.1), 520.0, 240.0, ['thin'], K, 1.0)
hand = 5 * (6.1 * C.G / (520 * 240)) * 240 ** 4 / (384 * 16471 * 27 / 12.0) * 1.8
check('the floor by hand: %.2f mm of sag after years for 6.1 kg on 520 x 240' % hand, abs(fl['sag'] - hand) < 1e-9 and abs(fl['mpa'] - 6 * (6.1 * C.G / (520 * 240)) * 240 ** 2 / 8 / 9) < 1e-9)
s = C.floor_bears(D(40, 6.1, dict(kg=6.1, size_mm=(30, 30))), 520.0, 240.0, ['thin'], K, 1.0)
whole = C.floor_bears(D(40, 6.1, dict(kg=6.1, size_mm=(520, 240))), 520.0, 240.0, ['thin'], K, 1.0)
check('one part on a spot bears far harder than the same weight spread, and a part as large as the floor bears like a spread load', s['mpa'] > 5 * fl['mpa'] and whole['mpa'] >= fl['mpa'] - 1e-9 and whole['mpa'] < 2.4 * fl['mpa'], (s, fl, whole))
big = C.build(order(inside_mm=(560.0, 400.0)), K)
check('TOO LARGE FOR THE LASER is said piece by piece, not cut down in silence: %d pieces' % len(big['why_not']), not big['fits'] and big['why_not'] and all('laser' in w for w in big['why_not']))
heavy = C.build(order(columns=[[D(40, 90.0, dict(kg=90.0, size_mm=(20, 20)))]]), K)
check('too heavy for any floor we glue: refused with the reason', not heavy['fits'] and 'no thicker floor' in heavy['why_not'][0] and 'blanks' not in heavy, heavy['why_not'])
one, al = (C.build(order(inside_mm=(260.0, 200.0), columns=[[D(60, 3.0), D(40, 1.0)]], form='kit', open_rule=r), K) for r in ('one', 'all'))
check('the rule of how many drawers may be out decides the foot: %.0f mm for one, %.0f for all' % (one['foot_mm'], al['foot_mm']), al['foot_mm'] > one['foot_mm'] and al['margins']['all_out'] >= 2.5)
check('a wrong order is refused: a part heavier than its drawer, a rule not known, a knob missing', refused(lambda: C.build(order(columns=[[D(40, 1.0, dict(kg=2.0, size_mm=(9, 9)))]]), K)) and refused(lambda: C.build(order(open_rule='some'), K))
      and refused(lambda: C.build(order(), {q: v for q, v in K.items() if q != 'air'})))
rnd, bad, fits, odd, ribbed = random.Random(7), [], 0, 0, 0
for n in range(40):
    cols = [[D(rnd.choice((22, 30, 40, 55, 80)), round(rnd.uniform(0.2, 9.0), 1)) for _ in range(rnd.randint(1, 4))] for _ in range(rnd.randint(1, 3))]
    for q in [q for c in cols for q in c]:
        if rnd.random() < 0.4:
            q['heaviest'] = dict(kg=round(q['kg'] * rnd.uniform(0.1, 0.9), 2), size_mm=(rnd.randint(10, 120), rnd.randint(10, 200)))
    o = order(inside_mm=(float(rnd.randint(60, 420) // len(cols)), float(rnd.randint(60, 300))), columns=cols, form=rnd.choice(('kit', 'bench')))
    r = C.build(o, dict(K, stock={'thin': (rnd.choice((2.7, 3.0, 3.2)), 3), 'thick': (rnd.choice((5.7, 6.0, 6.4)), 5)}))
    fits += r['fits']
    odd += not r['fits'] and not r['why_not']
    if r['fits']:
        bad += [(n, x) for x in faults(r, K)][:2]
        ribbed += any(x['ribs'] for x in r['floors'])
check('FORTY ORDERS AT RANDOM, sheets measuring 2.7 to 3.2 and 5.7 to 6.4: %d can be built and are right in every piece, %d of them with ribs, %d are refused with a reason' % (fits, ribbed, 40 - fits), not bad and not odd and 10 <= fits < 40 and ribbed >= 3, (bad[:4], odd, fits))
from shelving.custom import builders as BB  # noqa: E402
c = BB.compare(order())
check('CALLED BY NAME, as a search does: %s; designs that do not take such orders yet are listed with what they lack' % ', '.join(BB.names()), c[0]['name'] == 'plywood-cabinet' and c[0]['fits'] and c[0]['empty_kg'] == a['empty_kg'] and all(BB.WAITING.values())
      and not set(BB.WAITING) & set(BB.BUILDERS))
used = sum(x['m2'] for x in a['sheets_used'].values())
one_ = sum(x['count'] for x in a['sheets_used'].values())
two_ = C.together([a, a], K)
small_ = C.build(order(inside_mm=(270.0, 260.0), columns=[[D(60, 5.0), D(40, 2.0), D(40, 2.0)]]), K)
lots_ = [sum(x['count'] for x in C.together([small_] * n, K).values()) for n in (1, 2, 3)]
check('CUTTING: %d whole sheets for one cabinet of 460 x 300, and two as one lot take %d: its large pieces fill a sheet each. A small one of 270 x 260 takes %d, two %d, three %d' % (one_, sum(x['count'] for x in two_.values()), *lots_), one_ <= 13
      and sum(x['count'] for x in two_.values()) <= 2 * one_ and lots_[2] < 3 * lots_[0] and lots_[1] <= 2 * lots_[0], (two_, lots_))
heavy_ = D(60, 10.4, dict(kg=1.0, size_mm=(20, 300)))
rb, sol = C.ribs_bear(heavy_, 460.0, 300.0, f[0]['ribs'], K, 2.0), C.floor_bears(heavy_, 460.0, 300.0, ['thin', 'thick'], K, 2.0)
check('A RIBBED FLOOR: the 10.4 kg lie on 3 mm with %d strips under it, %.2f kg against %.2f for the solid 9 mm, as high as that and still within every limit' % (f[0]['ribs'], f[0]['floor_kg'], 0.46 * 0.3 * 9 * 0.68), f[0]['ribs'] > 0 and f[0]['floor_mm'] == 9.0
      and f[0]['floor_kg'] < 0.6 * 0.46 * 0.3 * 9 * 0.68 and rb['sag'] > sol['sag'] and rb['mpa'] <= rb['allow'] and rb['skin_mpa'] <= rb['skin_allow'] and rb['glue_mpa'] <= rb['glue_allow'], (rb, sol))
q_ = 8.0 * C.G / (460.0 * 300.0)
n_, pit = 5, 92.0
ar, c_ = pit * 3 + 15 * 6, (pit * 3 * 1.5 + 90 * 6.0) / (pit * 3 + 90)
i_ = pit * 27 / 12 + pit * 3 * (c_ - 1.5) ** 2 + 15 * 216 / 12 + 90 * (6 - c_) ** 2
hand_ = C.ribs_bear(D(60, 8.0), 460.0, 300.0, n_, K, 1.0)
check('its strips by hand: %.1f MPa in the glue line would be too much, it bears %.2f' % (hand_['glue_allow'], hand_['glue_mpa']), abs(hand_['mpa'] - q_ * pit * 300 ** 2 / 8 * (9 - c_) / i_) < 1e-9 and abs(hand_['glue_mpa'] - q_ * pit * 150 * 90 * (6 - c_) / i_ / 15) < 1e-9)
hd = a['held_down']
lever = max(y for _, y in a['design']['bolts'])
pull_ = 20.4 * 153.0
by_hand = (2.0 * pull_ - a['margins']['all_out'] * pull_) * C.G / lever / 2.0
check('BOLTED TO THE BENCH: %d bolts, each rear one holds %.0f N with every drawer full and out, the load taken twice; by hand %.0f; washer, base and glue bear it (%s)' % (hd['bolts'], hd['each_n'], by_hand, ', '.join('%.1f of %.1f' % v for v in hd['checks'].values())),
      hd['ok'] and hd['bolts'] == 4 and abs(hd['each_n'] - by_hand) < 1e-6, (hd, by_hand))
base_ = [p for p in a['design']['pieces'] if p['name'].startswith('base')]
check('its base has the four holes in both layers, clear of slots and drawers; a kit has none', all(sum(abs(abs(W.area(q)) - 6.5 ** 2) < 1e-6 for q in p['loops']) == 4 for p in base_) and 'held_down' not in kit and not kit['design']['bolts'])
too = C.build(order(columns=[[D(60, 10.4), D(60, 10.4), D(60, 10.4), D(60, 10.4), D(60, 10.4)]], load_factor=40.0), K)
check('what the base could not hold is refused', not too['fits'])
import json  # noqa: E402
j = C.cabinet_build(order_json=json.dumps(order()))
check('BY NAME AND AS JSON, as another module calls it: the same answer; an unknown builder and a wrong order come back as words, not as a crash', j['ok'] and j['fits'] and json.loads(json.dumps(j))['foot_mm'] == a['foot_mm'] and 'design' not in j and [x['drawer'] for x in j['floors']] == [1, 2, 3, 4]
      and any('bench top' in w for w in j['not_checked']) and not C.cabinet_build(order_json='{}')['ok'] and not C.cabinet_build(order_json=json.dumps(order()), builder='marble')['ok'] and not C.cabinet_build(order_json='nonsense')['ok'])
jj = C.cabinet_build(order_json=json.dumps([order(), order()]))
check('a list of orders by name: both answers and the sheets of the lot', jj['ok'] and jj['fits'] and len(jj['cabinets']) == 2 and jj['sheets_used']['3']['count'] == two_[3.0]['count'] and json.dumps(jj))
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
