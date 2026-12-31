"""
@module shelving.custom.support_net

SHELVES THAT HOLD EACH OTHER UP. A shelf too weak for its load need not get thicker: ribs, a prop to the shelf below, a hanger to the shelf above can take part of it (Dustin 2026-12-31: "account for the
reality of being able to use supports to add additional strength for some shelves at the bottom or top or elsewhere if needed"). But what a prop takes off one shelf it puts on another, so all shelves and
supports are solved TOGETHER (the approach of the document Dustin brought from ChatGPT the same day; its worked example is in the selftest).

  solve(beams, links)     beams bending up and down, joined by links; props only press, hangers only pull, and let go when they would do the other
  build(order, stock)     shelves of one width and depth between two side walls, each with its own load -> the lightest found, and what else is worth a look: fewer parts for more weight

  beams  [dict(name, span, ei (N mm2), q (N/mm), points [(x, N)])], each resting on the side walls at both ends, free to turn there
  links  [dict(name, kind 'prop' | 'hanger' | 'spring', a (beam, x), b (beam, x) or 'ground', k (N/mm), gap (mm))]; a is the upper end of a prop and the lower end of a hanger

HOW IT SEARCHES. Every pattern of props and hangers is tried; within one, each shelf starts with its lightest section and only the shelves that fail get the next one. That finds good designs, it does not
prove the best. NOT here: the shelf bending from front to back, a load on one corner, what a wire's end or a prop's foot holds (only its load is given), the side walls, racking. mm, N, MPa, kg; pure.
"""
import itertools
import math

import numpy as np

from material_origami.custom import folded_deck as F
from shelving.custom import plywood_cabinet as PC

G = 9.80665


def solve(beams, links, parts=8):
    """-> dict(sag {beam: mm, largest}, moment {beam: N mm, largest}, force {link: N, pressing or pulling as its kind says}, ends {beam: (N, N)}, ground N)"""
    at, xs, n = {}, {}, 0
    for b in beams:
        pts = {0.0, float(b['span'])} | {b['span'] * i / parts for i in range(parts + 1)} | {float(x) for x, _ in b.get('points', ())}
        pts |= {float(e[1]) for l in links for e in (l['a'], l['b']) if e != 'ground' and e[0] == b['name']}
        xs[b['name']] = sorted(pts)
        for x in xs[b['name']]:
            at[b['name'], x] = n
            n += 1
    k0, f0 = np.zeros((2 * n, 2 * n)), np.zeros(2 * n)
    held = []
    for b in beams:
        p = xs[b['name']]
        for u, v in zip(p, p[1:]):
            h, i, j = v - u, at[b['name'], u], at[b['name'], v]
            e = b['ei'] / h ** 3 * np.array([[12, 6 * h, -12, 6 * h], [6 * h, 4 * h * h, -6 * h, 2 * h * h], [-12, -6 * h, 12, -6 * h], [6 * h, 2 * h * h, -6 * h, 4 * h * h]])
            d = [2 * i, 2 * i + 1, 2 * j, 2 * j + 1]
            k0[np.ix_(d, d)] += e
            f0[d] += b['q'] * h / 2.0 * np.array([1, h / 6.0, 1, -h / 6.0])
        for x, w in b.get('points', ()):
            f0[2 * at[b['name'], float(x)]] += w
        held += [2 * at[b['name'], p[0]], 2 * at[b['name'], p[-1]]]
    free = [d for d in range(2 * n) if d not in set(held)]
    node = lambda e: None if e == 'ground' else 2 * at[e[0], float(e[1])]
    on = [l for l in links]
    seen = set()
    while True:                                                 # downwards is positive; a link that would work the wrong way is let go, one that is touched again is taken back
        k, f = k0.copy(), f0.copy()
        for l in on:
            i, j, g = node(l['a']), node(l['b']), l.get('gap', 0.0)
            s = 1.0 if l['kind'] != 'hanger' else -1.0
            for d, c in ((i, 1.0), (j, -1.0)):
                if d is not None:
                    f[d] += c * s * l['k'] * g
                    k[d, d] += l['k']
            if i is not None and j is not None:
                k[i, j] -= l['k']
                k[j, i] -= l['k']
        w = np.zeros(2 * n)
        w[free] = np.linalg.solve(k[np.ix_(free, free)], f[free])
        go = lambda l: w[node(l['a'])] - (0.0 if l['b'] == 'ground' else w[node(l['b'])])
        works = [l for l in links if l['kind'] == 'spring' or go(l) * 1.0 > l.get('gap', 0.0) - 1e-12]
        key = tuple(l['name'] for l in works)
        if [l['name'] for l in on] == list(key) or key in seen:
            break
        seen.add(key)
        on = works
    force = {l['name']: 0.0 for l in links}
    for l in on:
        force[l['name']] = l['k'] * (go(l) - (l.get('gap', 0.0) if l['kind'] != 'spring' else 0.0))
    react = k0 @ w - f0
    sag, moment, ends = {}, {}, {}
    w = [float(x) for x in w]
    for b in beams:
        p, top = xs[b['name']], 0.0
        for u, v in zip(p, p[1:]):
            h, i, j = v - u, at[b['name'], u], at[b['name'], v]
            d = w[2 * j] - w[2 * i]
            m0 = -b['ei'] * (6 * d / h ** 2 - (4 * w[2 * i + 1] + 2 * w[2 * j + 1]) / h) - b['q'] * h * h / 12.0      # bending at the left end of the piece, sagging positive
            v0 = b['ei'] * (12 * d / h ** 3 - 6 * (w[2 * i + 1] + w[2 * j + 1]) / h ** 2) + b['q'] * h / 2.0
            for x in [0.0, h] + ([v0 / b['q']] if b['q'] and 0 < v0 / b['q'] < h else []):
                top = max(top, abs(m0 + v0 * x - b['q'] * x * x / 2.0))
        sag[b['name']] = max(abs(w[2 * at[b['name'], x]]) for x in p)
        moment[b['name']] = top
        ends[b['name']] = (-react[2 * at[b['name'], p[0]]], -react[2 * at[b['name'], p[-1]]])
    ends = {n: (float(a), float(b)) for n, (a, b) in ends.items()}
    ground = sum(force[l['name']] for l in on if l['b'] == 'ground')
    return dict(sag=sag, moment=moment, force=force, ends=ends, ground=ground)


#: what a shelf may be made of, plywood our laser cuts: sheets glued [names], depth of ribs below it (0 = none; glued strips of the thick sheet on edge, their grain along), how many. A prop: two thick layers,
#: `prop` wide; a hanger: two steel wires, front and back. Either works on a
#: BEARER at each end, two thick layers on edge, `bearer` high, from the shelf's front to its back: one point cannot hold a shelf 300 deep
STOCK = dict(stock={'thin': (3.0, 3), 'thick': (6.0, 5)}, layers=(('thin',), ('thick',), ('thin', 'thick'), ('thick', 'thick')), ribs=(0.0, 10.0, 20.0, 30.0), rib_count=(2, 3, 4), prop=30.0, bearer=30.0, wire=2.0, wire_mpa=105.0,
             sag_share=200.0)


def sections(depth, st):
    """every section for a shelf so deep, lightest first: dict(layers, rib, ribs, kg_m, ei, wt (section modulus, the weaker side), high)"""
    out = []
    for layers in st['layers']:
        ts = [st['stock'][n] for n in layers]
        t = sum(x for x, _ in ts)
        a = [PC.allowed(p) for _, p in ts]
        e, bend = min(x['e'] for x in a), min(x['bend'] for x in a)
        for r in st['ribs']:
            for n in (st['rib_count'] if r else (0,)):
                b = st['stock']['thick'][0]
                area = depth * t + n * b * r
                c = (depth * t * t / 2.0 + n * b * r * (t + r / 2.0)) / area
                i = depth * t ** 3 / 12.0 + depth * t * (c - t / 2.0) ** 2 + n * (b * r ** 3 / 12.0 + b * r * (t + r / 2.0 - c) ** 2)
                e_ = min(e, PC.allowed(st['stock']['thick'][1])['e']) if r else e
                out.append(dict(layers=layers, rib=r, ribs=n, kg_m=area * PC.DENSITY * 1e-6, ei=e_ * i, wt=i / max(c, t + r - c), bend=min(bend, PC.allowed(5)['bend']) if r else bend, high=t + r,
                                glue_q=(n * b * r * (t + r / 2.0 - c)) / i / max(n * b, 1e-9)))
    out.sort(key=lambda s: (s['kg_m'], -s['ei']))
    keep, best = [], 0.0                                        # a heavier section that is no stiffer is never needed
    for s in out:
        if s['ei'] > best * (1 + 1e-9):
            keep.append(s)
            best = s['ei']
    return keep


def _judge(order, picks, pattern, secs, st):
    """-> (faults {shelf index: words}, link faults, answer of the service load)"""
    span, depth, f = float(order['wide_mm']), order['deep_mm'], order['load_factor']
    long_term = 1 + PC.SAGS_ON
    answers = []
    for load, soft in ((1.0, long_term), (f, 1.0)):              # sag: the real load, for years; strength: the load taken f times
        beams, links = [], []
        for i, s in enumerate(order['shelves']):
            q = (s['kg'] + secs[picks[i]]['kg_m'] * span * 1e-3) * G * load / span
            spot = s.get('spot_kg', 0.0) * G * load
            beams.append(dict(name=i, span=span, ei=secs[picks[i]]['ei'] / soft, q=q - spot / span, points=[(span / 2.0, spot)] if spot else []))
            p = pattern[i]
            if p == 'prop':
                h = s['above_mm'] - max(secs[picks[i]]['high'] - secs[picks[i]]['rib'], 0.0) - 2 * st['bearer']      # between its two bearers
                k = PC.allowed(5)['e'] / soft * 2 * st['stock']['thick'][0] * st['prop'] / h
                links.append(dict(name='prop under %d' % i, kind='prop', a=(i, span / 2.0), b=(i - 1, span / 2.0) if i else 'ground', k=k, long=h))
            elif p == 'hanger':
                h = order['shelves'][i + 1]['above_mm']
                k = 210000.0 * 2 * math.pi * st['wire'] ** 2 / 4.0 / h
                links.append(dict(name='hanger over %d' % i, kind='hanger', a=(i, span / 2.0), b=(i + 1, span / 2.0), k=k, long=h))
        answers.append((solve(beams, links), links))
    bad, limit = {}, span / st['sag_share']
    serve, strong = answers[0][0], answers[1][0]
    for i in range(len(picks)):
        s = secs[picks[i]]
        mpa = strong['moment'][i] / s['wt']
        slide = max(strong['ends'][i]) * s['glue_q'] if s['rib'] else 0.0
        why = [w for w, x in (('sags %.1f mm, %.1f allowed' % (serve['sag'][i], limit), serve['sag'][i] > limit), ('bears %.1f MPa, %.1f allowed' % (mpa, s['bend']), mpa > s['bend']),
                              ('its rib glue bears %.2f MPa, %.2f allowed' % (slide, PC.allowed(5)['between']), slide > PC.allowed(5)['between'])) if x]
        if why:
            bad[i] = '; '.join(why)
    weak = []
    for l in answers[1][1]:
        n = strong['force'][l['name']]
        if l['kind'] == 'prop':
            t = 2 * st['stock']['thick'][0]
            hold = min(math.pi ** 2 * PC.allowed(5)['e'] * PC.LASTS / PC.SAFETY * st['prop'] * t ** 3 / 12.0 / l['long'] ** 2, PC.allowed(5)['press'] * t * st['prop'])
        else:
            hold = 2 * math.pi * st['wire'] ** 2 / 4.0 * st['wire_mpa']
        across = 8.0 / order['deep_mm'] * PC.allowed(5)['bend'] * 2 * st['stock']['thick'][0] * st['bearer'] ** 2 / 6.0      # the bearer, bent by a load along all its length
        hold = min(hold, across)
        if n > hold:
            weak.append('%s bears %.0f N, %.0f allowed' % (l['name'], n, hold))
    return bad, weak, serve, strong


def build(order, st):
    """order: dict(wide_mm (between the side walls), deep_mm, load_factor, shelves [dict(kg, above_mm: clear height from the shelf below or the floor to this one, spot_kg: of it on the middle, optional,
    keep_clear: True = nothing may stand in the space under it)] from the bottom up)
    -> dict(fits, best, others, tried, not_checked); a design: dict(kg, parts, shelves [...], supports [...])"""
    if not order['shelves'] or order['load_factor'] < 1 or min(order['wide_mm'], order['deep_mm']) <= 0 or any(s['kg'] < 0 or s['above_mm'] <= 0 or s.get('spot_kg', 0.0) > s['kg'] for s in order['shelves']):
        raise ValueError('support_net: shelves with a load, a clear height, a spot not heavier than the load; factor 1 or more')
    secs, n, found, tried = sections(order['deep_mm'], st), len(order['shelves']), [], 0
    may = []
    for i, s in enumerate(order['shelves']):
        w = ['none']
        if not s.get('keep_clear') and s['above_mm'] > secs[-1]['high'] + 3 * st['bearer']:
            w.append('prop')
        if i + 1 < n and not order['shelves'][i + 1].get('keep_clear'):
            w.append('hanger')
        may.append(w)
    last = ''
    bar = 2 * 2 * st['stock']['thick'][0] * st['bearer'] * order['deep_mm'] * PC.DENSITY * 1e-9        # the two bearers of one support
    for pattern in itertools.product(*may):
        if any(p == 'hanger' and pattern[i + 1] == 'prop' for i, p in enumerate(pattern[:-1])):
            continue                                            # the same gap would hold a prop and a wire that work against one another
        picks = [0] * n
        while True:
            tried += 1
            bad, weak, serve, strong = _judge(order, picks, pattern, secs, st)
            if not bad:
                break
            grow = [i for i in bad if picks[i] + 1 < len(secs)]
            if len(grow) < len(bad):
                last = 'shelf %d %s' % (min(set(bad) - set(grow)) + 1, bad[min(set(bad) - set(grow))])
                break
            for i in grow:
                picks[i] += 1
        if bad or weak:
            last = last or '; '.join(weak)
            continue
        kg = sum(secs[p]['kg_m'] * order['wide_mm'] * 1e-3 for p in picks)
        sup = []
        for i, p in enumerate(pattern):
            if p == 'prop':
                h = order['shelves'][i]['above_mm'] - max(secs[picks[i]]['high'] - secs[picks[i]]['rib'], 0.0) - 2 * st['bearer']
                m = 2 * st['stock']['thick'][0] * st['prop'] * h * PC.DENSITY * 1e-9
                sup.append(dict(shelf=i + 1, kind='prop', to='the floor' if not i else 'shelf %d' % i, bears_n=strong['force']['prop under %d' % i], kg=m + bar))
            elif p == 'hanger':
                m = 2 * math.pi * st['wire'] ** 2 / 4.0 * order['shelves'][i + 1]['above_mm'] * 7850e-9
                sup.append(dict(shelf=i + 1, kind='hanger', to='shelf %d' % (i + 2), bears_n=strong['force']['hanger over %d' % i], kg=m + bar))
            kg += sup[-1]['kg'] if p != 'none' else 0.0
        count = sum(len(secs[p]['layers']) + secs[p]['ribs'] for p in picks) + 6 * len(sup)
        found.append(dict(kg=kg, parts=count, shelves=[dict(sheet_mm=sum(st['stock'][x][0] for x in secs[p]['layers']), rib_mm=secs[p]['rib'], ribs=secs[p]['ribs'], sag_mm=serve['sag'][i], kg=secs[p]['kg_m'] * order['wide_mm'] * 1e-3)
                                                       for i, p in enumerate(picks)], supports=sup))
    found.sort(key=lambda d: (d['kg'], d['parts']))
    front, least = [], math.inf                                  # lightest first, then only those with fewer parts
    for d in found:
        if d['parts'] < least:
            front.append(d)
            least = d['parts']
    long_ = max(order['wide_mm'], order['deep_mm']) - max(PC.KNOBS['bed_mm']) + 2 * PC.KNOBS['edge_mm']
    return dict(fits=bool(front), best=front[0] if front else None, others=front[1:], why_not='' if front else last, tried=tried,
                not_checked=(['THE JOINT: shelves of %.0f mm do not go on our laser in one piece, and no joint is designed' % max(order['wide_mm'], order['deep_mm'])] if long_ > 0 else []) + ['slip in the rib glue: only its stress is judged, any slip adds sag', 'how a prop is kept in place, how a wire is held in plywood', 'where ribs and bearers cross: one must be notched', 'bending from front to back between the bearer and the walls, a load on a corner', 'the side walls and racking',
                             'whether a support stands in the way of a hand or a gripper, except where keep_clear says so'])
