"""Selftest of shelving.custom.storage_kinds.  From modules/: PYTHONPATH=.:.. python3 -m shelving.storage_kinds_selftest"""
import json
import random
import sys

from shelving.custom import storage_kinds as T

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


part = lambda name, size, g, count=1, shape=None: dict(name=name, size_mm=size, g=g, count=count, shape=shape)
#: the six plates of OpenArm plan A, sizes and weights as in the parts list drawn from its CAD
ARM = [part('forearm plate', (235.7, 142.7, 12.0), 302), part('back', (210.0, 81.0, 8.0), 227), part('holder', (172.0, 120.0, 8.0), 149), part('left', (210.0, 90.0, 4.0), 124), part('right', (275.0, 90.0, 3.0), 115), part('cover', (210.0, 81.0, 13.0), 111)]
HAND, JAW = dict(finger_mm=20.0), dict(opens_mm=66.0, thick_mm=5.0, wide_mm=12.0, deep_mm=25.0)      # the finger is ASSUMED; the jaw: econ's narrow tips, designed, not made
order = lambda **c: dict(dict(parts=ARM, hand=None, jaw=JAW, wides=[100, 160, 220, 300], deeps=[100, 160, 200, 300], columns=[1, 2], pile_mm=30.0, by='litres', load_factor=2.0, tip_margin=2.5, open_rule='all'), **c)


def faults(parts, inside, x, way, air):
    out, n = [], {}
    gap = air + (2 * T.LEAN if way in ('on edge', 'standing') else 0.0)
    for d in x['drawers']:
        cells = {}
        for p in d['puts']:
            n[p['part']] = n.get(p['part'], 0) + 1
            cells.setdefault((p['at_mm'], p['size_mm']), []).append(p)
            out += ['higher than its drawer'] if p['up_mm'] > d['high_mm'] + 1e-9 else []
        b = [(a[0], a[1], a[0] + s[0], a[1] + s[1]) for a, s in cells]
        out += ['over the wall' for q in b if min(q) < -1e-9 or q[2] > inside[0] - gap + 1e-6 or q[3] > inside[1] - gap + 1e-6]
        out += ['two in one place' for i, p in enumerate(b) for q in b[i + 1:] if min(p[2], q[2]) - max(p[0], q[0]) > 1e-6 and min(p[3], q[3]) - max(p[1], q[1]) > 1e-6]
        out += ['under' for v in cells.values() if sorted(p['before'] for p in v) != list(range(len(v)))]
        out += ['a pile that is none' for v in cells.values() if way not in ('piled', 'lanes') and len(v) > 1]
        out += ['a lane of two kinds' for v in cells.values() if way == 'lanes' and len({p['part'] for p in v}) > 1]
        out += ['turned two ways in one drawer'] if way in ('on edge', 'standing') and len({p['turned'] for p in d['puts']}) > 1 else []
    return out + (['lost'] if n != {p['name']: p['count'] for p in parts} else [])


r = {w: T.store(w, order()) for w in T.WAYS}
of = lambda w, k: [a[k] for a in r[w]['access']]
check('each way gives a cabinet the builder passes', all(x['fits'] for x in r.values()), {w: x['why_not'] for w, x in r.items()})
check('PILED takes the least room and costs moves; the others none', all(r['piled']['litres'] < x['litres'] for w, x in r.items() if w != 'piled') and max(of('piled', 'before')) > 0 and not any(sum(of(w, 'before')) for w in T.WAYS if w != 'piled'), {w: x['litres'] for w, x in r.items()})
check('on edge or standing the jaw spans every plate, lying it spans none', set(of('on edge', 'jaw') + of('standing', 'jaw')) == {'yes'} and set(of('lying', 'jaw')) == {'no'})
check('who is not named is unknown, not yes', set(of('lying', 'hand')) == {'unknown'})
both = T.layout('on edge', ARM, (320, 320), order(hand=HAND))
check('a hand named too: the gap is the finger\'s, and both get in', {(a['hand'], a['jaw'], a['clear_mm']) for a in both['access']} == {('yes', 'yes', 20.0)}, both['access'][:1])
check('ALIKE ONES IN A PILE cost no move, another kind on top does: %s' % [a['before'] for a in T.layout('piled', [part('p', (100, 80, 3), 60, 3), part('q', (90, 70, 3), 50, 2)], (120, 100), order())['access']],
      [a['before'] for a in T.layout('piled', [part('p', (100, 80, 3), 60, 3), part('q', (90, 70, 3), 50, 2)], (120, 100), order())['access']] == [2, 0])
wide = part('w', (150, 100, 20), 90, 1, dict(grips=[dict(opens_mm=40.0, along_deg=0.0, touch_mm=9.0)]))
a = T.layout('lying', [wide, dict(wide, name='v', shape=None)], (320, 320), order())['access']
check('a shape that says where the jaw closes goes before the box', [(q['jaw'], q['by']) for q in a] == [('yes', 'shape'), ('no', 'box')], a)
check('LEANING by hand: held over the lower half with 0.3 of air each side, the top comes 0.9 out', abs(T.LEAN - 0.9) < 1e-9 and abs(r['on edge']['access'][0]['clear_mm'] - 6.0) < 1e-9)
rnd, bad = random.Random(5), []
for _ in range(60):
    ps = [part('p%d' % i, (rnd.uniform(60, 240), rnd.uniform(10, 200), rnd.uniform(1, 12)), rnd.uniform(10, 400), rnd.randint(1, 3)) for i in range(rnd.randint(1, 6))]
    ins, hand = (rnd.choice((260, 320)), rnd.choice((260, 320))), rnd.choice((None, HAND))
    for w in T.WAYS:
        x = T.layout(w, ps, ins, order(hand=hand))
        if 'why' not in x:
            bad += faults(ps, ins, x, w, 20.0 if hand else 6.0)
            if abs(sum(d['kg'] for d in x['drawers']) - sum(p['g'] * p['count'] for p in ps) * 1e-3 - x['wood_m2'] * T.PLY * 0.68) > 1e-9:
                bad.append('weight')
check('SIXTY SETS AT RANDOM, FIVE WAYS: no part lost, none in another, none over wall or rim, all weight counted, the combs\' too', not bad, bad[:5])
check('what does not go in is said', T.layout('lying', ARM, (100, 100), order()).get('why') and not T.store('on edge', order(wides=[100], deeps=[100]))['fits'])
check('refused: something left out, a way not known, nobody who reaches in, two parts of one name', refused(lambda: T.store('piled', {k: v for k, v in order().items() if k != 'jaw'})) and refused(lambda: T.layout('hung', ARM, (300, 300), order()))
      and refused(lambda: T.store('piled', order(jaw=None))) and refused(lambda: T.store('piled', order(parts=ARM + ARM[:1]))))
j = json.dumps(order(wides=[220, 300], deeps=[300]))
got = T.kinds_store(order_json=j)
check('CALLED BY NAME: five ways as JSON; a wrong order is an answer, not a crash', got['ok'] and set(got['ways']) == set(T.WAYS) and json.dumps(got) and T.kinds_store(order_json='{}')['ok'] is False and T.kinds_store(order_json='nonsense')['ok'] is False and list(T.kinds_store(order_json=j, way='on edge')['ways']) == ['on edge'], got.get('error'))
from shelving import structural_shelving_seed as SEED  # noqa: E402
check('the analysis is seeded', any(q['name'] == 'shelving-storage-kinds' and q['callable_ref'] == 'shelving.custom.storage_kinds:kinds_store' for q in SEED.SEED_STRUCTURAL_SHELVING_ANALYSES))
lo = dict(parts=ARM, hand=None, jaw=JAW, pile_mm=30.0, insides=[[100, 100], [220, 320], [320, 320]])
y = T.kinds_layout(order_json=json.dumps(lo))
check('THE DRAWERS ALONE, BY NAME: an answer for each inside size in the order given, the same as layout() gives, the misfit with its reason', y['ok'] and set(y['ways']) == set(T.WAYS) and all([q['inside_mm'] for q in v] == lo['insides'] and not v[0]['fits'] and v[0]['why_not'] for v in y['ways'].values())
      and all(json.dumps(y['ways'][w][2]['drawers']) == json.dumps(T.layout(w, ARM, (320, 320), order())['drawers']) for w in T.WAYS) and any(q['name'] == 'shelving-storage-layout' for q in SEED.SEED_STRUCTURAL_SHELVING_ANALYSES), y.get('error'))
z = T.kinds_layout(order_json=json.dumps(dict(lo, kg_most=0.45)))
check('A LIMIT FOR ONE DRAWER: none holds more than 450 g of parts unless one pile does alone, no part lost, never fewer drawers, and two at least where one held all', z['ok'] and all(not faults(ARM, (320, 320), v[2], w, 6.0) and len(v[2]['drawers']) >= max(2, len(y['ways'][w][2]['drawers']))
      and all(sum(p['g'] for q in d['puts'] for p in ARM if p['name'] == q['part']) <= 450 or len({tuple(q['at_mm']) for q in d['puts']}) == 1 for d in v[2]['drawers']) for w, v in z['ways'].items()) and not T.kinds_layout(order_json=json.dumps(dict(lo, kg_most=0)))['ok'], z.get('error'))
v, w = (T.kinds_layout(order_json=json.dumps(dict(lo, level_tops=q)), way='on edge')['ways']['on edge'][2] for q in (False, True))
need = sum(2 * (p['size_mm'][2] + T._need(dict(hand=None, jaw=JAW)) + 2 * T.LEAN) * (142.7 - sorted(p['size_mm'])[1]) * 1e-6 for p in ARM)
check('LEVEL TOPS: every plate on edge reaches as high as the highest, none lost, and the strips under the low ones are counted', len({round(q['up_mm'], 6) for q in w['drawers'][0]['puts']}) == 1 and len({round(q['up_mm'], 6) for q in v['drawers'][0]['puts']}) > 1 and not faults(ARM, (320, 320), w, 'on edge', 6.0)
      and len(w['drawers']) == 1 and abs(w['own_m2'] - v['own_m2'] - need) < 1e-9, (w['own_m2'] - v['own_m2'], need))
a = y['ways']['on edge'][2]
b = T.PC.cabinet_build(order_json=json.dumps(dict(inside_mm=a['inside_mm'], columns=[[{k: d[k] for k in ('high_mm', 'kg', 'heaviest')} for d in a['drawers']]], load_factor=2.0, tip_margin=2.5, open_rule='all', form='kit')))
check('its drawers go into the cabinet builder as they are', b['ok'] and b['fits'], b.get('error') or b.get('why_not'))
check('a wrong order is an answer, not a crash', not any(T.kinds_layout(order_json=json.dumps(q))['ok'] for q in ({}, dict(lo, insides=[]), dict(lo, insides=[[100]]), dict(lo, parts=ARM + ARM[:1]), dict(lo, jaw=None))))
print('%d/%d' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
