"""
@module maker_kits.custom.kit_ways

HOW THE LARGER PARTS OF A STORE LIE SO THAT A HAND OR A GRIPPER GETS HOLD OF THEM (Dustin, 2026-12-31: each shelf tuned to its purpose and the whole unit; access by hand and by gripper is a requirement).

shelving works out five ways to keep a set of parts (analysis shelving-storage-layout, by name): piled, in lanes, lying, on edge, standing. Here the search picks among them, for one lot of parts at every inside size:

  reachable(...)  which ways let those named in `who` take a part at all. Does not depend on the drawer's size
  lay(...)        the drawers of the lot at each inside size: one way for all, or two ways that share the lot, whichever stacks lowest; only ways that reach every part that CAN be reached,
                  with at most moved_first_most others lifted off one of its kind first

ROOM FOR THE HAND, NOT ONLY FOR THE JAWS: a gripper's tips are narrow for tips_free_mm; above that comes the hand, hand_half_mm to each side. So nothing beside a part, the drawer's wall neither, may stand higher than that over the tips.
The back of a drawer lies under the closed fronts above it even when it is right out: there the hand needs its full half width, and a strip stays empty where small parts would lie.
Low parts on edge are raised until all tops are level (level_tops); lying parts of one height get a drawer of their own where that is what it takes.

A part that no way makes reachable is never dropped and never passed over in silence: it is laid as its lot is, and named in no_way.
Only boxes and grips are judged: not the arm's reach, nor what it can carry, nor whether a part bears standing on its edge. Pure but for the analysis call.
"""
import json

from polariNoCode.analysis_calls import call_analysis

WHO = {'hand': ('hand',), 'gripper': ('jaw',), 'both': ('hand', 'jaw')}
LAYOUT = 'shelving-storage-layout'
COMB_MM = 3.0                                                                         # the sheet shelving cuts combs from (storage_kinds.PLY)


def _order(lot, who, k, insides):
    """the lot as shelving reads it; parts of one name and different sizes get their size into the name"""
    names, twice = {}, {p['name'] for p in lot if sum(q['name'] == p['name'] for q in lot) > 1}
    parts = []
    for p in lot:
        n = p['name'] + (' | %g x %g x %g' % tuple(p['size']) if p['name'] in twice else '')
        names[n] = p
        parts.append(dict(name=n, size_mm=p['size'], g=p['g'], count=p['n'], shape=dict(grips=p['shape'].get('grips') or []) if p.get('shape') else None))
    return dict(parts=parts, hand=dict(finger_mm=k['hand_finger_mm']) if 'hand' in who else None, jaw=k['jaw'] if 'jaw' in who else None, pile_mm=k['pile_mm'], kg_most=k['drawer_kg_most'], level_tops='jaw' in who, insides=[list(i) for i in insides]), names


def _ask(manager, order, way=''):
    a = call_analysis(manager, LAYOUT, dict(order_json=json.dumps(order), way=way))
    if not a.get('ok'):
        raise ValueError('%s: %s' % (LAYOUT, a.get('error')))
    return a['ways']


def reachable(manager, lot, who, k):
    """{index in the lot: set of the ways that reach it}"""
    out = {}
    for i, p in enumerate(lot):
        side = max(p['size']) * 2 + 200.0                                           # a floor that is never the reason
        order, _ = _order([dict(p, n=1)], who, dict(k, drawer_kg_most=1e9), [(side, side)])
        out[i] = {w for w, a in _ask(manager, order).items() if a[0]['fits'] and all(x[y] == 'yes' for x in a[0]['access'] for y in who)}
    return out


def _drawers(x, names, k, way):
    """shelving's drawers in the search's own form, each as high as the next height held; None when one is higher than all"""
    out = []
    for d in x['drawers']:
        high = next((h for h in sorted(set(k['heights_mm']) | set(k['reach_heights_mm'])) if h >= d['high_mm'] - 1e-9), None)
        if high is None or (d['kg'] > k['drawer_kg_most'] and len(d['puts']) > 1):
            return None
        spots = {}
        for q in d['puts']:
            spots.setdefault((tuple(q['at_mm']), tuple(q['size_mm'])), []).append(q)
        cells, grabs = [], []                                                       # grabs: the highest and the lowest of a kind in each spot: (x, y, how high it reaches, its own height, part)
        for (at, size), qs in spots.items():
            for q in {(q['part'], f): q for f, pick in ((0, max), (1, min)) for n_ in {q['part'] for q in qs} for q in [pick((v for v in qs if v['part'] == n_), key=lambda v: v['up_mm'])]}.values():
                p = names[q['part']]
                grabs.append((at[0] + size[0] / 2.0, at[1] + size[1] / 2.0, q['up_mm'], p['size'][{'standing': 0, 'on edge': 1}.get(way, 2)], p['name']))
            tags = {}
            for q in qs:
                tags[names[q['part']]['name']] = tags.get(names[q['part']]['name'], 0) + 1
            cells.append((at[0], at[1], size[0], size[1], list(tags.items()), sum(names[q['part']]['g'] for q in qs) / 1000.0))
        out.append(dict(high=high, kg=d['kg'], cells=cells, heaviest=max(cells, key=lambda c: c[5]), needs=sorted({names[q['part']]['need'] for q in d['puts']}), way=way, grabs=sorted(set(grabs))))
    return out


def hand_fits(d, inside, k, left=(), turned=False):
    """can the hand come down on every part of this drawer that is to be taken? left: parts nobody can grip anyway; turned: the drawer goes in with its long side"""
    r, free = k['hand_half_mm'], k['tips_free_mm']
    top = {}
    for x, y, up, _, _ in d['grabs']:
        top[x, y] = max(top.get((x, y), 0.0), up)
    boxes = [(c[0], c[1], c[0] + c[2], c[1] + c[3], top[c[0] + c[2] / 2.0, c[1] + c[3] / 2.0]) for c in d['cells']]
    for x, y, up, h, part in d['grabs']:
        if part in left:
            continue
        most = up - min(10.0, h / 2.0) + free
        if (inside[0] - x if turned else inside[1] - y) < r:
            return False
        if d['high'] > most and min(x, y, inside[0] - x, inside[1] - y) < r:
            return False
        for x0, y0, x1, y1, t in boxes:
            if t > most and not (x0 <= x <= x1 and y0 <= y <= y1) and max(x0 - x, x - x1, 0.0) ** 2 + max(y0 - y, y - y1, 0.0) ** 2 < r * r:
                return False
    return True


def _bands(lot, idx, k):
    """lying parts sorted by height into lots in which a hand over the lowest clears the highest"""
    out = []
    for i in sorted(idx, key=lambda i: lot[i]['size'][2]):
        low = out and lot[out[-1][0]]['size'][2]
        if out and lot[i]['size'][2] <= low - min(10.0, low / 2.0) + k['tips_free_mm']:
            out[-1].append(i)
        else:
            out.append([i])
    return out


def lay(manager, lot, insides, who, k, turned=False):
    """{inside: (drawers or None, why not, m2 of combs)}, and the names of the parts no way reaches"""
    ways = reachable(manager, lot, who, k)
    every = sorted(set().union(*ways.values())) or ['piled']
    never = [i for i in ways if not ways[i]]
    fine = lambda i, w: w in ways[i] or not ways[i]
    plans = [[(w, list(range(len(lot))))] for w in every if all(fine(i, w) for i in ways)]
    for a in every:                                                                 # two ways share the lot: what the first reaches, and the rest
        for b in every:
            mine = [i for i in ways if a in ways[i]]
            rest = [i for i in ways if i not in mine]
            if a != b and mine and rest and all(fine(i, b) for i in rest):
                plans.append([(a, mine), (b, rest)])
    if not plans:                                                                   # more than two ways are needed: each part the way most parts share
        most = sorted(every, key=lambda w: -sum(w in v for v in ways.values()))
        by = {}
        for i in ways:
            by.setdefault(next((w for w in most if w in ways[i]), most[0]), []).append(i)
        plans = [list(by.items())]
    jaw, names_never = 'jaw' in who, {lot[i]['name'] for i in never}
    if jaw:
        plans += [q for q in ([(w, b) for w, idx in plan for b in ([idx] if w in ('on edge', 'standing') else _bands(lot, idx, k))] for plan in plans) if q not in plans]
    asked, best = {}, {}
    for plan in plans:
        for w, idx in plan:
            if (w, tuple(idx)) not in asked:
                # for a gripper each size is asked twice: whole, and with the strip at its back left empty
                less = [(a - k['back_strip_mm'], b) if turned else (a, b - k['back_strip_mm']) for a, b in insides] if jaw else []
                order, names = _order([lot[i] for i in idx], who, k, list(insides) + less)
                asked[w, tuple(idx)] = (_ask(manager, order, w)[w], names)
        for n, inside in enumerate(insides):
            ds, m2 = [], 0.0
            for w, idx in plan:
                got, names = asked[w, tuple(idx)]
                x = None
                for a_ in ([got[n], got[n + len(insides)]] if jaw else [got[n]]):
                    x = _drawers(a_, names, k, w) if a_['fits'] and all(a['before'] <= k['moved_first_most'] for a in a_['access']) else None
                    if x is not None and jaw and not all(hand_fits(d, inside, k, names_never, turned) for d in x):
                        x = None
                    if x is not None:
                        break
                if x is None:
                    ds = None
                    break
                ds += x
                m2 += a_['own_m2']
            if ds is not None:
                key = (sum(d['high'] + k['drawer_pitch_extra_mm'] for d in ds), m2)
                if inside not in best or key < best[inside][0]:
                    best[inside] = (key, ds, m2)
    return {i: (best[i][1], '', best[i][2]) if i in best else (None, '%s: no drawer of %g x %g mm, up to %g high, holds them all within reach' % ((lot[0]['need'],) + tuple(i) + (max(list(k['heights_mm']) + list(k['reach_heights_mm'])),)), 0.0) for i in insides}, [lot[i]['name'] for i in never]
