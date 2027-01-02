"""
@module robot_grippers.custom.gripper_fingers

GRIPPER VARIANTS A SEARCH CAN CHOOSE FROM (Dustin 2027-01-01: the goal is to search over sets of arms on benches for the best way to build sub-assemblies and sets of them; the more varieties, the better). Every variant gives the same answer for a part: does it
hold it, how many times over, how well is the part placed, what happens when the power goes, or WHY NOT.

  finger(kind, ...)   one variant. Kinds that fit one hand (same motor, rod, worm; only the fingers change): pads, vee, tips, hook, inside, rib, square. Kinds of their own: suction, magnet
  grow(kind, **lists) variants over every combination of the lists: what the search varies
  hold(part, f, hand, safety)   the answer for one part and one variant
  table(parts, fingers, hand, safety)   every part with what holds it, best first
  sets(parts, fingers, hand, safety, most)   the smallest sets of variants that hold every part, and what no variant holds: how many finger changes, or how many hands, a sub-assembly asks

part: dict(name, size_mm (a, b, c) any order, g, shape 'box' | 'round' | 'ring', steel True | False, and if known: d_mm (round, ring: outside; its length is the size that is left), hole_mm, flat_mm (w, l) the smooth whole patch on top (None: unknown, no suction) or smooth_mm, across the largest smooth circle there,
      free_below_mm how much room a finger finds under its edge as it lies (0: flat on the table), grips [(opens_mm, touch_mm), ...] where flat jaws close on its real outline (then these count for pads and tips, not its box), lies 'flat' (on its largest face; the usual) | 'edge' (standing in a rack on its long narrow side)).
THE HAND COMES FROM ABOVE: it closes across one of the two ways that lie level, never over the height. So a wide plate flat on a table has no grip for fingers, the same plate in a rack has one.
hand: dict(force_n a finger, opens_mm, keeps True if it holds with the power off).
safety: for shaking and speeding up, over the weight.
OUR FINGERS SWING, SO THE JAWS TILT as they open (econ 2027-01-01): a pair stands parallel at ONE width, at_mm, and serves spread_mm to either side (about 20 at a friction of 0.10, 30 at 0.15, 40 at 0.20); beyond it a flat part squirts out. Wide and narrow parts ask different fingers.
FOR BEAMS (Dustin 2027-01-01, square jaws for frames): rib, a flat jaw with a rib that goes into the groove of a beam; square, a flat jaw with a lip under the part and, if inner_high_mm is not 0, a roof over it. A part with a groove says groove_mm (open (narrowest width), lip (how deep that narrow place ends), deep (floor)), running
along its length on the faces the jaws touch. Both tell tilt_deg, how far the jaws stand from parallel at this width, and with pads reach_mm: how far off its middle a long part can be taken before it tips, at the same safety; plays_deg, how far a beam taken at an end rocks in its groove or jaw before that stops it: more than PLAY_MOST counts as loose. custom/beam_grip_run tries them in MuJoCo.
RANK: what the SHAPE holds before what FRICTION holds, then placing (centred both ways, one way, not), then how many times over.
NOT here: marks the fingers leave, parts that bend, reaching between neighbours (shelving part_trays), putting the part down in a tight place, a part held off its middle but for the sagging of plates (droop), changing fingers itself. mm, g, N, kPa; pure; no defaults but the kinds' own.
"""
import itertools
import math

G = 9.80665
ONE_HAND = ('pads', 'vee', 'tips', 'hook', 'inside', 'rib', 'square')
#: what a kind must be told
NEEDS = {'pads': ('friction', 'wide_mm', 'high_mm', 'thick_mm', 'at_mm', 'spread_mm'), 'vee': ('friction', 'd_min', 'd_max', 'wide_mm', 'thick_mm'), 'tips': ('friction', 'wide_mm', 'thick_mm', 'most_n', 'at_mm', 'spread_mm'), 'hook': ('ledge_mm', 'thick_mm', 'wide_mm', 'most_n'),
         'rib': ('friction', 'wide_mm', 'high_mm', 'at_mm', 'spread_mm', 'rib_high_mm', 'rib_deep_mm', 'most_n'), 'square': ('friction', 'wide_mm', 'high_mm', 'at_mm', 'spread_mm', 'ledge_mm', 'thick_mm', 'inner_high_mm', 'most_n'),
         'inside': ('friction', 'd_min', 'd_max'), 'suction': ('cup_mm', 'cups', 'kpa', 'friction'), 'magnet': ('pull_n', 'face_mm', 'friction')}
LEAST_TOUCH = 3.0                                                    # a jaw must bear on so many mm of a real outline, as shelving part_trays asks
TILT = 0.005                                                         # the swinging jaws turn so many rad for each mm from at_mm (econ: 20 mm is the friction 0.10, 40 mm 0.20)
PLAY_MOST = 3.0
PLACING = {'centred': 2, 'one way': 1, 'loose': 0}


def finger(kind, **k):
    if kind not in NEEDS:
        raise ValueError('gripper_fingers: %r is no kind (%s)' % (kind, ', '.join(NEEDS)))
    if set(k) - {'name'} != set(NEEDS[kind]):
        raise ValueError('gripper_fingers: %s asks %s' % (kind, ', '.join(NEEDS[kind])))
    return dict(k, kind=kind, name=k.get('name') or '%s %s' % (kind, ' '.join('%g' % k[n] for n in NEEDS[kind] if n != 'friction')))


def grow(kind, **lists):
    names = list(lists)
    return [finger(kind, **dict(zip(names, v))) for v in itertools.product(*(lists[n] for n in names))]


def _ways(p):
    """(opening, length along the finger's width, height) for the two ways a hand from above can close"""
    a, b, c = sorted((float(v) for v in p['size_mm']), reverse=True)
    if p.get('lies', 'flat') not in ('flat', 'edge'):
        raise ValueError("gripper_fingers: %s lies 'flat' or 'edge'" % p['name'])
    return [(b, a, c), (a, b, c)] if p.get('lies', 'flat') == 'flat' else [(c, a, b), (a, c, b)]


def _no(f, why):
    return dict(ok=False, finger=f['name'], kind=f['kind'], why=why)


def _yes(f, n, asks, by, placing, keeps, **more):
    if n < asks:
        return _no(f, 'holds %.1f N, asked %.1f' % (n, asks))
    return dict(ok=True, finger=f['name'], kind=f['kind'], times=n / asks, by=by, placing=placing, keeps=keeps, **more)


def _reach(f, slip_n, asks, blocked):
    """how far off its middle a part may be taken. blocked: the jaw stops it both up and down, so the two ends of the jaw bear against each other (two thirds of its width apart); else a lip alone: it tips over the lip's end, friction holding back"""
    w = f['wide_mm']
    if blocked:
        return max(0.0, (2.0 * f['most_n'] - asks) * 2.0 * w / 3.0 / asks)
    return w / 2.0 * (1.0 + slip_n / asks)


def _beam(p, f, hand, asks):
    """rib and square: the jaw's shape carries the part"""
    kind, opens, slip = f['kind'], hand['opens_mm'], 2.0 * f['friction'] * hand['force_n']
    if p['shape'] != 'box':
        return _no(f, 'not a beam')
    ways = [w for w in _ways(p) if w[0] + 2.0 * (f['rib_deep_mm'] if kind == 'rib' else f['ledge_mm']) <= opens and w[1] >= f['wide_mm'] / 2.0]
    if not ways:
        return _no(f, 'no way across it that opens %g mm and lets the jaws in' % opens)
    ways = [w for w in ways if abs(w[0] - f['at_mm']) <= f['spread_mm']]
    if not ways:
        return _no(f, 'made for %g to %g mm' % (f['at_mm'] - f['spread_mm'], f['at_mm'] + f['spread_mm']))
    if kind == 'rib':
        g = p.get('groove_mm')
        ways = [w for w in ways if w[1] == max(p['size_mm'])]                          # the groove runs along the length only
        if not g or not ways:
            return _no(f, 'no groove known on the faces it touches')
        if f['rib_deep_mm'] < g['lip'] or f['rib_deep_mm'] >= g['deep']:
            return _no(f, 'rib %g deep, groove asks %g to %g' % (f['rib_deep_mm'], g['lip'], g['deep']))
        ways = [w for w in ways if f['rib_high_mm'] + f['rib_deep_mm'] * TILT * abs(w[0] - f['at_mm']) < g['open']]
        if not ways:
            return _no(f, 'rib %g high does not go into a groove of %g' % (f['rib_high_mm'], g['open']))
        play = g['open'] - f['rib_high_mm']
    else:
        need, high = f['thick_mm'] + 0.5, f['inner_high_mm']
        if p.get('free_below_mm') is None or p['free_below_mm'] < need:
            return _no(f, 'no %g mm of room under its edge' % need)
        ways = [w for w in ways if w[0] > 2.0 * f['ledge_mm'] and (not high or 0.0 < high - w[2] <= 1.0)]
        if not ways:
            return _no(f, 'does not fit between lip and roof, %g mm' % high if high else 'narrower than two lips')
        play = high - ways[0][2] if high else None
    w = min(ways, key=lambda w: abs(w[0] - f['at_mm']))
    plays = None if play is None else math.degrees(math.atan(play / f['wide_mm']))
    r = _yes(f, 2.0 * f['most_n'], asks, 'shape', 'loose' if plays is not None and plays > PLAY_MOST else 'one way', hand['keeps'], plays_deg=plays, across_mm=w[0], tilt_deg=math.degrees(TILT * abs(w[0] - f['at_mm'])), play_mm=play, reach_mm=_reach(f, slip, asks, play is not None))
    if r['ok'] and r['reach_mm'] < w[1] / 2.0 - f['wide_mm'] / 2.0:
        r['only_at'] = 'within %.0f mm of its middle' % r['reach_mm']
    return r


def hold(p, f, hand, safety):
    asks, kind, shape = p['g'] / 1000.0 * G * safety, f['kind'], p['shape']
    F, opens, keeps = hand['force_n'], hand['opens_mm'], hand['keeps']
    if kind in ('rib', 'square'):
        return _beam(p, f, hand, asks)
    if kind in ('pads', 'tips'):
        if kind == 'pads' and shape != 'box':
            return _no(f, 'round: it rolls between flat pads')
        F = min(F, f.get('most_n', F))
        real = p.get('grips') if p.get('lies', 'flat') == 'flat' else None
        fits = [(o, t, min(p['size_mm'])) for o, t in real if o <= opens and t >= LEAST_TOUCH] if real is not None else [w for w in (_ways(p) if shape == 'box' else [(p['d_mm'] or max(p['size_mm']), max(p['size_mm']), p['d_mm'] or min(p['size_mm']))]) if w[0] <= opens]
        open_enough = bool(fits)
        fits = [w for w in fits if abs(w[0] - f['at_mm']) <= f['spread_mm']]
        if open_enough and not fits:
            return _no(f, 'made for %g to %g mm' % (max(0.0, f['at_mm'] - f['spread_mm']), min(opens, f['at_mm'] + f['spread_mm'])))
        if kind == 'pads' and real is None:                                             # the pad must bear on enough of the part
            fits = [w for w in fits if min(w[2], f['high_mm']) * min(w[1], f['wide_mm']) >= 0.25 * f['high_mm'] * f['wide_mm']]
        elif min(p['size_mm']) > 12.0 * f['thick_mm']:
            return _no(f, 'too big for thin tips')
        if not fits:
            return _no(f, 'no way across it that opens %g mm and bears' % opens)
        best = max(fits, key=lambda w: w[0])                           # the widest way that fits leaves least standing out
        n = 2.0 * f['friction'] * F
        long = max(best[1], 0.0)
        # held at the middle of an edge the weight turns the part between the pads: a third of the pad's width is the lever of the friction
        droop = n * f['wide_mm'] / 3.0 / (p['g'] / 1000.0 * G * long / 2.0) if long > 3.0 * f['wide_mm'] else None
        r = _yes(f, n, asks, 'friction', 'one way', keeps, across_mm=best[0], reach_mm=n * f['wide_mm'] / 3.0 / asks)
        if r['ok'] and droop is not None and droop < 1.0:
            r['only_at'] = 'over its middle: taken at an end it sags'
        return r
    if kind == 'vee':
        if shape == 'box' or not p.get('d_mm'):
            return _no(f, 'not round')
        if not f['d_min'] <= p['d_mm'] <= f['d_max'] or p['d_mm'] > opens:
            return _no(f, '%g across, takes %g to %g' % (p['d_mm'], f['d_min'], min(f['d_max'], opens)))
        return _yes(f, 2.0 * f['friction'] * F / math.sin(math.radians(45.0)), asks, 'friction', 'centred', keeps)
    if kind == 'hook':
        need = f['thick_mm'] + 0.5
        if p.get('free_below_mm') is None or p['free_below_mm'] < need:
            return _no(f, 'no %g mm of room under its edge' % need)
        fits = [w for w in _ways(p) if w[0] + 2.0 <= opens and w[1] >= f['wide_mm'] / 2.0 and w[0] > 2.0 * f['ledge_mm']]
        if not fits:
            return _no(f, 'no way across it that opens %g mm over two ledges' % opens)
        return _yes(f, 2.0 * f['most_n'], asks, 'shape', 'one way', keeps, across_mm=min(w[0] for w in fits))
    if kind == 'inside':
        if not p.get('hole_mm') or not f['d_min'] <= p['hole_mm'] <= f['d_max']:
            return _no(f, 'no hole of %g to %g' % (f['d_min'], f['d_max']))
        return _yes(f, 2.0 * f['friction'] * F, asks, 'friction', 'centred', keeps)
    if kind == 'suction':
        per = f['cup_mm'] + 2.0
        if p.get('smooth_mm') and not p.get('flat_mm'):
            if f['cups'] > 2 or f['cups'] * per > p['smooth_mm']:                      # one circle in it, or two side by side
                return _no(f, 'smooth circle of %g, too small for %d cups of %d' % (p['smooth_mm'], f['cups'], f['cup_mm']))
            p = dict(p, flat_mm=(f['cups'] * per, per))
        if p.get('flat_mm') is None:
            return _no(f, 'no smooth whole patch known')
        nx, ny = int(p['flat_mm'][0] // per), int(p['flat_mm'][1] // per)
        if nx * ny < f['cups']:
            return _no(f, 'room for %d cups of %d' % (nx * ny, f['cups']))
        pull = f['cups'] * math.pi / 4.0 * f['cup_mm'] ** 2 * f['kpa'] / 1000.0
        return _yes(f, pull * min(1.0, f['friction']), asks, 'vacuum', 'loose', False)
    if not p['steel']:
        return _no(f, 'not steel')
    a = sorted(p['size_mm'])
    bears = min(1.0, a[1] * a[2] / f['face_mm'] ** 2) if shape == 'box' else 0.3       # a round part touches along a line: a guess
    return _yes(f, f['pull_n'] * bears * min(1.0, f['friction']), asks, 'magnet', 'loose', True)


def rank(r):
    return (r['by'] == 'shape', PLACING[r['placing']], bool(r['keeps']), r['times'])


def table(parts, fingers, hand, safety):
    out = {}
    for p in parts:
        a = [hold(p, f, hand, safety) for f in fingers]
        out[p['name']] = dict(holds=sorted((r for r in a if r['ok']), key=rank, reverse=True), why_not={r['finger']: r['why'] for r in a if not r['ok']})
    return out


def sets(parts, fingers, hand, safety, most):
    """-> dict(size, sets (each a tuple of names, best first), none [parts nothing holds]). Best: how well the parts are held by their best finger in the set, worst part first. Looks at every combination of up to `most`"""
    t = table(parts, fingers, hand, safety)
    none = [n for n, r in t.items() if not r['holds']]
    can = {n: {h['finger']: rank(h) for h in r['holds']} for n, r in t.items() if r['holds']}
    # variants that hold the same parts alike are one for the count; of these the best ranked stands for all
    use = sorted({h for r in can.values() for h in r})
    for k in range(1, most + 1):
        found = [c for c in itertools.combinations(use, k) if all(any(f in r for f in c) for r in can.values())]
        if found:
            score = lambda c: sorted(max(r[f] for f in c if f in r) for r in can.values())
            return dict(size=k, sets=sorted(found, key=score, reverse=True), none=none)
    return dict(size=None, sets=[], none=none)
