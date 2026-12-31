"""Selftest of shelving.custom.plate_store.  From modules/: PYTHONPATH=.:.. python3 -m shelving.plate_store_selftest"""
import random
import sys

from shelving.custom import plate_store as T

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


part = lambda name, size, g, count=1: dict(name=name, size_mm=size, g=g, count=count)
#: the six plates of OpenArm plan A, sizes and weights as in the parts list drawn from its CAD
ARM = [part('forearm plate', (235.7, 142.7, 12.0), 302), part('back', (210.0, 81.0, 8.0), 227), part('holder', (172.0, 120.0, 8.0), 149), part('left', (210.0, 90.0, 4.0), 124), part('right', (275.0, 90.0, 3.0), 115), part('cover', (210.0, 81.0, 13.0), 111)]
order = lambda **c: dict(dict(parts=ARM, gap_mm=6.0, jaw_mm=66.0, wides=[100, 160, 220, 300], deeps=[100, 160, 200, 300], columns=[1, 2], pile_mm=30.0, by='litres', load_factor=2.0, tip_margin=2.5, open_rule='all'), **c)


def faults(parts, inside, x, way, gap):
    out, n = [], {}
    for d in x['drawers']:
        cells = {}
        for p in d['puts']:
            n[p['part']] = n.get(p['part'], 0) + 1
            cells.setdefault((p['at_mm'], p['size_mm']), []).append(p['under'])
        b = [(a[0], a[1], a[0] + s[0], a[1] + s[1]) for a, s in cells]
        out += ['over the wall' for q in b if q[2] > inside[0] - gap + 1e-6 or q[3] > inside[1] - gap + 1e-6]
        out += ['two in one place' for i, p in enumerate(b) for q in b[i + 1:] if min(p[2], q[2]) - max(p[0], q[0]) > 1e-6 and min(p[3], q[3]) - max(p[1], q[1]) > 1e-6]
        out += ['under' for v in cells.values() if sorted(v) != list(range(len(v)))]
        out += ['a pile that is none' for v in cells.values() if way != 'piled' and len(v) > 1]
    return out + (['lost'] if n != {p['name']: p['count'] for p in parts} else [])


r = {w: T.store(w, order()) for w in T.WAYS}
check('each way gives a cabinet the builder passes', all(x['fits'] for x in r.values()), {w: x.get('why_not') for w, x in r.items()})
check('PILED takes the least room and costs moves; the others none', r['piled']['litres'] < min(r['lying']['litres'], r['on edge']['litres']) and r['piled']['access']['moved_most'] > 0 and r['lying']['access']['moved_most'] == r['on edge']['access']['moved_most'] == 0)
check('ON EDGE takes less room than lying singly, and the gripper spans every plate; lying it spans none', r['on edge']['litres'] < r['lying']['litres'] and r['on edge']['access']['jaw'] == 6 and r['lying']['access']['jaw'] == 0, {w: (x['litres'], x['access']) for w, x in r.items()})
check('moves by hand: three alike in a pile: 0, 1 and 2 lie above, 1 in the mean', (lambda a: (a['moved_mean'], a['moved_most']) == (1.0, 2))(T.layout('piled', [part('p', (100, 80, 3), 60, 3)], (120, 100), order())['access']))
rnd, bad = random.Random(5), []
for _ in range(60):
    ps = [part('p%d' % i, (rnd.uniform(60, 240), rnd.uniform(40, 200), rnd.uniform(1, 12)), rnd.uniform(10, 400), rnd.randint(1, 3)) for i in range(rnd.randint(1, 6))]
    ins, gap = (rnd.choice((260, 320)), rnd.choice((260, 320))), rnd.choice((6.0, 20.0))
    for w in T.WAYS:
        x = T.layout(w, ps, ins, order(gap_mm=gap))
        if 'why' not in x:
            bad += faults(ps, ins, x, w, gap)
            if abs(sum(d['kg'] for d in x['drawers']) - sum(p['g'] * p['count'] for p in ps) * 1e-3) > 1e-9:
                bad.append('weight')
check('SIXTY SETS AT RANDOM: no plate lost, none in another, none over the wall, all weight counted', not bad, bad[:5])
check('what does not go in is said', T.layout('lying', ARM, (100, 100), order()).get('why') and not T.store('on edge', order(wides=[100], deeps=[100]))['fits'])
check('an order that lacks something, or a way not known, is refused', refused(lambda: T.store('piled', {k: v for k, v in order().items() if k != 'gap_mm'})) and refused(lambda: T.layout('hung', ARM, (300, 300), order())))
print('%d/%d' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
