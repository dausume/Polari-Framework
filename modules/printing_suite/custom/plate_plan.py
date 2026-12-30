"""
@module printing_suite.custom.plate_plan

Many things on few prints, planned by itself (Dustin 2026-12-30: "planning/modulating so multiple parts can be packed onto singular prints to cut down time automatically").

  plan(things, bed_mm, gap_mm, tries, seed)     -> [plate]: each a list of dict(name, way, x, y, size (x, y, z))
      things   [dict(name, ways [dict(way: words, size_mm (x, y, z))], with_: a name of what may share a plate, e.g. the filament and layer height)]
      a thing may lie in any of its WAYS, and turn a quarter in each; which ways are allowed is the caller's to say (strength, supports), never guessed here
      gap_mm   free room between two things: for a robot's finger tips or a hand
  least(things, bed_mm, gap_mm)                 a number of plates no plan can go below, by floor area alone
  worth(plates, change_s, hours)                what fewer plates save: the CHANGES, and how much is lost when one print fails

WHAT IT SAVES AND WHAT NOT. The plastic takes the same time to lay whichever plate it is on, travel apart; a plate saved is one warming, one cooling and one unloading saved. The more
on a plate, the more is lost if it fails. The plan is the best of `tries` orders, not proven to be the best there is. mm; pure.
"""
import random


def _fits(free, w, d):
    return [(min(fw - w, fd - d), max(fw - w, fd - d), k) for k, (x, y, fw, fd) in enumerate(free) if w <= fw + 1e-9 and d <= fd + 1e-9]


def _put(free, k, w, d):
    """Place w x d in the corner of free rectangle k, and cut it out of every free rectangle (maximal rectangles)."""
    x, y, _, _ = free[k]
    out = []
    for fx, fy, fw, fd in free:
        if x >= fx + fw - 1e-9 or x + w <= fx + 1e-9 or y >= fy + fd - 1e-9 or y + d <= fy + 1e-9:
            out.append((fx, fy, fw, fd))
            continue
        if x > fx + 1e-9:
            out.append((fx, fy, x - fx, fd))
        if x + w < fx + fw - 1e-9:
            out.append((x + w, fy, fx + fw - x - w, fd))
        if y > fy + 1e-9:
            out.append((fx, fy, fw, y - fy))
        if y + d < fy + fd - 1e-9:
            out.append((fx, y + d, fw, fy + fd - y - d))
    keep = [a for i, a in enumerate(out) if not any(i != j and (a != b or i > j) and b[0] <= a[0] + 1e-9 and b[1] <= a[1] + 1e-9 and b[0] + b[2] >= a[0] + a[2] - 1e-9 and b[1] + b[3] >= a[1] + a[3] - 1e-9
                                                    for j, b in enumerate(out))]
    return (x, y), keep


def _ways(thing, bed):
    out = []
    for w in thing['ways']:
        x, y, z = w['size_mm']
        if min(x, y, z) <= 0:
            raise ValueError("plate_plan: '%s' has a size of 0 or less" % thing['name'])
        if z <= bed[2] + 1e-9:
            out += [(w['way'], a, b, z) for a, b in {(x, y), (y, x)} if a <= bed[0] + 1e-9 and b <= bed[1] + 1e-9]
    if not out:
        raise ValueError("plate_plan: '%s' does not fit the printer in any way it may lie" % thing['name'])
    return sorted(out, key=lambda t: (t[1] * t[2], t))


def _once(order, bed, gap):
    plates = []
    for thing, ways in order:
        best = None
        for n, p in enumerate(plates):
            if p['with_'] != thing.get('with_'):
                continue
            for way, a, b, z in ways:
                for score in _fits(p['free'], a + gap, b + gap):
                    cand = ((a * b, n) + score[:2], n, score[2], way, a, b, z)
                    if best is None or cand[0] < best[0]:
                        best = cand
        if best is None:
            plates.append(dict(with_=thing.get('with_'), free=[(0.0, 0.0, bed[0] + gap, bed[1] + gap)], on=[]))
            way, a, b, z = ways[0]
            best = (None, len(plates) - 1, 0, way, a, b, z)
        _, n, k, way, a, b, z = best
        (x, y), plates[n]['free'] = _put(plates[n]['free'], k, a + gap, b + gap)
        plates[n]['on'].append(dict(name=thing['name'], way=way, x=x, y=y, size=(a, b, z)))
    return plates


def plan(things, bed_mm, gap_mm, tries, seed):
    if gap_mm < 0 or tries < 1 or len({t['name'] for t in things}) != len(things):
        raise ValueError('plate_plan: a gap of 0 or more, one try or more, and a name of its own for each thing')
    rng, sized = random.Random(seed), [(t, _ways(t, bed_mm)) for t in things]
    big = sorted(sized, key=lambda t: (-t[1][0][1] * t[1][0][2], t[0]['name']))
    best = None
    for k in range(tries):
        order = list(big)
        if k:                                                # large before small still, but shaken
            order.sort(key=lambda t: -t[1][0][1] * t[1][0][2] * rng.uniform(0.4, 1.6))
        got = _once(order, bed_mm, gap_mm)
        # fewer plates; then the last one as empty as can be, so that the next kit's first things may go on it
        rank = (len(got), min(sum(o['size'][0] * o['size'][1] for o in p['on']) for p in got) if got else 0.0)
        if best is None or rank < best[0]:
            best = (rank, got)
    return [p['on'] for p in best[1]]


def least(things, bed_mm, gap_mm):
    groups = {}
    for t in things:
        w = _ways(t, bed_mm)[0]
        groups[t.get('with_')] = groups.get(t.get('with_'), 0.0) + (w[1] + gap_mm) * (w[2] + gap_mm)
    whole = (bed_mm[0] + gap_mm) * (bed_mm[1] + gap_mm)
    return sum(int(-(-a // whole)) for a in groups.values())


def worth(plates, change_s, hours):
    """change_s: from the end of one print to the start of the next (cool, unload, warm), as measured or stated. hours: {name: print hours of a thing} or {} if not held.
    -> dict(plates, changes_h, print_h or None, most_lost_h: on the fullest plate, or None)"""
    per = [sum(hours[o['name']] for o in p) if hours and all(o['name'] in hours for o in p) else None for p in plates]
    known = None not in per and bool(per)
    return dict(plates=len(plates), changes_h=len(plates) * change_s / 3600.0, print_h=sum(per) if known else None, most_lost_h=max(per) if known else None)
