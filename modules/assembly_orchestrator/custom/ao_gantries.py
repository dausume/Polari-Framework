"""
@module assembly_orchestrator.custom.ao_gantries

Several side gantries round one work space, several arms on each, and the DOORWAY a person reaches in through
(Dustin 2026-12-30: more or differently arranged side gantries for more arms in one space; in any arrangement the
arms can move out of the way and leave an opening a person can comfortably reach in through).

  track(...)      one rail along one side of the space, at a height, over a stretch of that side. Several tracks may share
                  a side: one above another (tiers), or end to end with a gap between them.
  carriage(...)   one arm on a track. Carriages on one track keep their order and never pass each other.
  at_work(...)    the most arms that can each have a target of their own at one instant: reach shells, and room on the
                  track for every carriage, the idle ones too. An UPPER bound: arms may still meet in the middle, which
                  ao_clear judges on the plan. It can only show that an arrangement does NOT give more.
  doorway(...)    an opening on one side.   opens(...): can every arm park so that the way in is free, does any rail or
                  other fixed thing cross it, and can a person reach the points they must reach through it?
  may_open(...)   the state every arm and hoist must be in before the doorway may be unlocked.

A RAIL DOES NOT MOVE OUT OF THE WAY. Whatever the arms do, a rail that crosses the opening closes it, so a doorway asks
for rails that pass below it or above it, or that stop short of it on both sides.

What a person needs, as cited (minima, not comfort: how much more to give is the caller's to state, as the opening):
  - both arms in to the shoulders: 500 mm wide, 125 mm high (MIL-STD-1472F, 23 Aug 1999, Figure 39 "Arm and hand access
    dimensions", minimal two-hand access opening WITHOUT VISUAL ACCESS, page 136). Seeing the work needs more height.
  - reach over an obstruction: at most 510 mm deep up to 1220 mm above the floor, at most 635 mm deep up to 1120 mm; and
    nothing lower than 380 mm (2010 ADA Standards 308.2.1 and 308.2.2, forward reach, from a wheelchair).

Side frame: s runs along the side (world x on sides y-, y+; world y on x-, x+), d runs into the space from the side's face
(below 0: outside), z up. mm. Pure: numbers in, dicts out. Nothing has a default.
"""
import itertools
import math
from functools import lru_cache

from assembly_orchestrator.custom import ao_regions as R
from assembly_orchestrator.custom.ao_surfaces import SIDES

EPS = 1e-6
OPENING_MIN_MM = (500.0, 125.0)                       # width, height: MIL-STD-1472F Figure 39
OPENING_START_MM = (600.0, 400.0)                     # width, height to start layouts from: Dustin 2026-12-30. Not a default:
                                                      # doorway() is still told its size
REACH_LOW_MM = 380.0                                  # ADA 308.2.1
REACH_DEPTH_MM = ((510.0, 1220.0), (635.0, 1120.0))   # ADA 308.2.2: (depth at most, height at most)
NOT_MODELLED = ('arms meeting in the middle of the space (ao_clear on the plan)', 'room for the person\'s feet, knees or '
                'wheelchair below the opening', 'the way an arm takes to its parking place', 'cables and hoses')


def _num(what, v):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise ValueError('%s: a finite number (got %r)' % (what, v))
    return float(v)


def _pos(what, v):
    if not _num(what, v) > 0:
        raise ValueError('%s: above 0 (got %r)' % (what, v))
    return float(v)


def _span(what, v):
    if not isinstance(v, (list, tuple)) or len(v) != 2:
        raise ValueError('%s: two numbers, low and high (got %r)' % (what, v))
    a, b = (_num(what, x) for x in v)
    if not b > a:
        raise ValueError('%s: the second is not above the first (%r)' % (what, v))
    return a, b


def _side(what, side):
    if side not in SIDES:
        raise ValueError('%s: a side is one of %s (not %r)' % (what, ', '.join(SIDES), side))
    return side


def space(lo_mm, hi_mm, floor_z_mm):
    """The work space, a box. floor_z_mm: the floor the person stands on, in the same z."""
    if len(lo_mm) != 3 or len(hi_mm) != 3:
        raise ValueError('the space: lo_mm and hi_mm are three numbers each')
    for k in range(3):
        _span('the space, axis %s' % 'xyz'[k], (lo_mm[k], hi_mm[k]))
    return dict(lo_mm=[float(x) for x in lo_mm], hi_mm=[float(x) for x in hi_mm], floor_z_mm=_num('floor_z_mm', floor_z_mm))


def track(name, side, s_mm, out_mm, z_mm, basis=''):
    """A rail with everything that is fixed along it: s_mm (from, to) along the side in world coordinates; out_mm (near,
    far): how far outside the side's face it lies, 0 or more; z_mm (low, high)."""
    w = "track '%s'" % name
    out = _span(w + ': out_mm', out_mm)
    if out[0] < 0:
        raise ValueError(w + ': out_mm begins at 0 or more (a rail stands outside the space)')
    return dict(name=name, side=_side(w, side), s_mm=_span(w + ': s_mm', s_mm), out_mm=out, z_mm=_span(w + ': z_mm', z_mm), basis=basis)


def carriage(name, on, length_mm, shoulder_d_mm, shoulder_z_mm, r_out_mm, r_in_mm, parked_d_mm, parked_z_mm, basis=''):
    """One arm on track `on`. length_mm: the stretch of track it takes for itself, working or parked; shoulder_d_mm: its
    shoulder's place across the side's face (below 0: outside); shoulder_z_mm; r_out_mm, r_in_mm: its reach shell;
    parked_d_mm, parked_z_mm: what it fills when parked. All of them in the side's frame, z in the world's."""
    w = "arm '%s'" % name
    c = dict(name=name, on=on, length_mm=_pos(w + ': length_mm', length_mm), shoulder_d_mm=_num(w + ': shoulder_d_mm', shoulder_d_mm),
             shoulder_z_mm=_num(w + ': shoulder_z_mm', shoulder_z_mm), r_out_mm=_pos(w + ': r_out_mm', r_out_mm),
             r_in_mm=_num(w + ': r_in_mm', r_in_mm), parked_d_mm=_span(w + ': parked_d_mm', parked_d_mm),
             parked_z_mm=_span(w + ': parked_z_mm', parked_z_mm), basis=basis)
    if not 0 <= c['r_in_mm'] < c['r_out_mm']:
        raise ValueError(w + ': r_in_mm is 0 or more and below r_out_mm')
    return c


# ---------------------------------------------------------------- frames and boxes

def _world(sp, side, s, d, z):
    """A side-frame point -> world."""
    lo, hi = sp['lo_mm'], sp['hi_mm']
    if side[0] == 'x':
        return [lo[0] + d if side == 'x-' else hi[0] - d, s, z]
    return [s, lo[1] + d if side == 'y-' else hi[1] - d, z]


def _box(sp, side, s, d, z):
    a, b = _world(sp, side, s[0], d[0], z[0]), _world(sp, side, s[1], d[1], z[1])
    return tuple((min(p, q), max(p, q)) for p, q in zip(a, b))


def _meet(a, b):
    """Do two boxes share volume? Touching faces do not count."""
    return all(p[0] < q[1] - EPS and q[0] < p[1] - EPS for p, q in zip(a, b))


def _checked(tracks, arms):
    for what, rows in (('tracks', tracks), ('arms', arms)):
        names = [r['name'] for r in rows]
        twice = sorted({n for n in names if names.count(n) > 1})
        if twice:
            raise ValueError('two %s share a name (%s)' % (what, ', '.join(twice)))
    by = {t['name']: t for t in tracks}
    on = {n: [] for n in by}
    for a in arms:
        if a['on'] not in by:
            raise ValueError("arm '%s' is on track '%s', which is not there" % (a['name'], a['on']))
        on[a['on']].append(a)
    for n, rows in on.items():
        need, have = sum(a['length_mm'] for a in rows), by[n]['s_mm'][1] - by[n]['s_mm'][0]
        if need > have + EPS:
            raise ValueError("track '%s' is %g mm long and its arms need %g mm" % (n, have, need))
    return by, on


def rails_apart(sp, tracks):
    """Rails that run into each other -> [(name, name)] (at a corner, or two tiers too close)."""
    bx = [(t['name'], _box(sp, t['side'], t['s_mm'], (-t['out_mm'][1], -t['out_mm'][0]), t['z_mm'])) for t in tracks]
    return [(a, b) for (a, x), (b, y) in itertools.combinations(bx, 2) if _meet(x, y)]


# ---------------------------------------------------------------- how many arms at once

def at_work(sp, tracks, arms, targets):
    """targets: {name: [x, y, z]}. -> dict(most, of, assignment {arm: dict(target, s_mm)}, idle [arms], unreachable [targets
    no arm reaches from anywhere on its track], not_modelled). `most` is exact for shells and carriage room, and an upper
    bound for real arms."""
    by, on = _checked(tracks, arms)
    names = sorted(targets)
    for t in names:
        if len(targets[t]) != 3:
            raise ValueError("target '%s': three numbers" % t)
        for x in targets[t]:
            _num("target '%s'" % t, x)
    if len(names) > 20:
        raise ValueError('at_work: at most 20 targets at one instant (got %d)' % len(names))
    row = [a for t in tracks for a in on[t['name']]]
    can = []                                          # per arm, per target: stretches of the track its middle may stand on
    for a in row:
        t = by[a['on']]
        s0, s1 = t['s_mm'][0] + a['length_mm'] / 2.0, t['s_mm'][1] - a['length_mm'] / 2.0
        s1 = max(s0, s1)
        p0, p1 = (_world(sp, t['side'], s, a['shoulder_d_mm'], a['shoulder_z_mm']) for s in (s0, s1))
        can.append([[(s0 + u * (s1 - s0), s0 + v * (s1 - s0)) for u, v in R.track_intervals(p0, p1, 0.0, targets[n], a['r_out_mm'], a['r_in_mm'])]
                    for n in names])
    after = [0.0] * len(row)                          # track the arms behind arm i still need
    for i in range(len(row) - 2, -1, -1):
        after[i] = after[i + 1] + row[i + 1]['length_mm'] if row[i + 1]['on'] == row[i]['on'] else 0.0

    @lru_cache(maxsize=None)
    def best(i, used, free):
        """Arms i.. with targets `used` taken and the track free from `free` on. Standing as far back as it can is never worse
        for the arms behind it."""
        if i == len(row):
            return 0, ()
        a, t = row[i], by[row[i]['on']]
        free = t['s_mm'][0] if free is None else free
        last = i + 1 == len(row) or row[i + 1]['on'] != a['on']
        half, end = a['length_mm'] / 2.0, t['s_mm'][1] - after[i]
        out = None
        for k in [None] + [k for k in range(len(names)) if not used >> k & 1]:
            if k is None:
                s = free + half
            else:
                ss = [max(free + half, lo) for lo, hi in can[i][k] if max(free + half, lo) <= hi + EPS]
                if not ss:
                    continue
                s = min(ss)
            if s + half > end + EPS:
                continue
            n, rest = best(i + 1, used if k is None else used | 1 << k, None if last else round(s + half, 6))
            n += k is not None
            if n >= 0 and (out is None or n > out[0]):
                out = (n, ((k, s),) + rest)
        return out if out is not None else (-10 ** 6, ())

    n, picks = best(0, 0, None)
    got = {a['name']: dict(target=names[k], s_mm=s) for a, (k, s) in zip(row, picks) if k is not None}
    return dict(most=n, of=len(row), assignment=got, idle=[a['name'] for a in row if a['name'] not in got],
                unreachable=[t for k, t in enumerate(names) if not any(c[k] for c in can)], not_modelled=list(NOT_MODELLED[:1]))


# ---------------------------------------------------------------- the doorway

def doorway(name, side, s_mm, z_mm):
    """An opening on one side: s_mm (from, to) along it, z_mm (low, high). Refused below the cited minimum for both arms."""
    w = "doorway '%s'" % name
    s, z = _span(w + ': s_mm', s_mm), _span(w + ': z_mm', z_mm)
    if s[1] - s[0] < OPENING_MIN_MM[0] - EPS or z[1] - z[0] < OPENING_MIN_MM[1] - EPS:
        raise ValueError('%s: %g x %g mm is below the least for both arms to the shoulders, %g wide x %g high (MIL-STD-1472F '
                         'Figure 39)' % (w, s[1] - s[0], z[1] - z[0], OPENING_MIN_MM[0], OPENING_MIN_MM[1]))
    return dict(name=name, side=_side(w, side), s_mm=s, z_mm=z)


def reach_ok(depth_mm, height_mm):
    """May a person be asked to reach this far in, at this height above their floor? -> '' or the reason why not."""
    if height_mm < REACH_LOW_MM - EPS:
        return '%.0f mm above the floor: below %g mm' % (height_mm, REACH_LOW_MM)
    if any(depth_mm <= d + EPS and height_mm <= h + EPS for d, h in REACH_DEPTH_MM):
        return ''
    return '%.0f mm deep at %.0f mm above the floor: at most %s' % (depth_mm, height_mm, ', or '.join(
        '%g deep up to %g high' % (d, h) for d, h in REACH_DEPTH_MM))


def opens(sp, tracks, arms, door, points, fixed):
    """Can `door` be opened, and does it serve? points: {name: [x, y, z]} a person must reach through it; fixed: {name: (lo_mm,
    hi_mm)} other things that stay (posts, a jig, a bin). The way in is a straight passage the size of the opening, from
    outside everything on that side to the deepest point; a point must lie in line with the opening (reaching round its edge
    is not counted on). The reach is measured from the outermost thing on that side in front of the opening, whatever its
    height: the person stands outside it.
    -> dict(ok, crossed_by [fixed things in the way], cannot_park [why], parked {arm: (from, to) along its side}, reach
    {point: dict(depth_mm, height_mm, why ('' = within reach))}, not_modelled)"""
    by, on = _checked(tracks, arms)
    if not points:
        raise ValueError('opens: name the points a person must reach through the doorway')
    side, k = door['side'], 0 if door['side'][0] == 'x' else 1
    lo, hi = sp['lo_mm'], sp['hi_mm']
    if door['s_mm'][0] < lo[1 - k] - EPS or door['s_mm'][1] > hi[1 - k] + EPS:
        raise ValueError("doorway '%s' runs past the end of side %s (%g to %g mm)" % (door['name'], side, lo[1 - k], hi[1 - k]))
    local = {}
    for n, p in points.items():
        for x in p:
            _num("point '%s'" % n, x)
        local[n] = (p[1 - k], (p[k] - lo[k]) if side[1] == '-' else (hi[k] - p[k]), p[2])
    rails = {t['name']: _box(sp, t['side'], t['s_mm'], (-t['out_mm'][1], -t['out_mm'][0]), t['z_mm']) for t in tracks}
    solids = dict(rails)
    for n, (a, b) in fixed.items():
        if n in solids:
            raise ValueError("fixed '%s' has the name of a track" % n)
        solids[n] = tuple(_span("fixed '%s'" % n, (a[i], b[i])) for i in range(3))

    def outside(b):                                   # how far box b stands out in front of the opening
        if min(b[1 - k][1], door['s_mm'][1]) - max(b[1 - k][0], door['s_mm'][0]) <= EPS:
            return 0.0
        return max(0.0, lo[k] - b[k][0] if side[1] == '-' else b[k][1] - hi[k])
    stand = max([0.0] + [outside(b) for b in solids.values()])
    deep = max(max(d for _, d, _ in local.values()), EPS * 10)
    far = max([stand] + [t['out_mm'][1] for t in tracks] + [-a['parked_d_mm'][0] for a in arms]) + 1.0
    way = _box(sp, side, door['s_mm'], (-far, deep), door['z_mm'])
    crossed = sorted(n for n, b in solids.items() if _meet(b, way))

    # parking: on each track the arms keep their order; the first j go to its near end, the rest to its far end
    choices, cannot = [], []
    for t in tracks:
        rows = on[t['name']]
        if not rows:
            continue
        good = []
        for j in range(len(rows), -1, -1):
            at, s = {}, t['s_mm'][0]
            for a in rows[:j]:
                at[a['name']] = (s, s + a['length_mm'])
                s += a['length_mm']
            s = t['s_mm'][1]
            for a in reversed(rows[j:]):
                at[a['name']] = (s - a['length_mm'], s)
                s -= a['length_mm']
            boxes = {a['name']: _box(sp, t['side'], at[a['name']], a['parked_d_mm'], a['parked_z_mm']) for a in rows}
            if not any(_meet(b, way) for b in boxes.values()):
                good.append((at, boxes))
        if good:
            choices.append(good)
        else:
            cannot.append("track '%s': its arms (%s) cannot all stand clear of the opening" % (t['name'], ', '.join(a['name'] for a in rows)))
    parked = {}
    if not cannot:
        for pick in itertools.product(*choices):
            boxes = [b for _, bs in pick for b in bs.items()]
            others = [(n, b) for n, b in solids.items() if n in fixed]
            if not any(_meet(x, y) for (_, x), (_, y) in itertools.combinations(boxes, 2)) \
                    and not any(_meet(x, y) for _, x in boxes for _, y in others):
                parked = {n: s for at, _ in pick for n, s in at.items()}
                break
        else:
            cannot.append('every way of parking clear of the opening puts one parked arm into another, or into something fixed')
    reach = {}
    for n, (s, d, z) in sorted(local.items()):
        h, dep = z - sp['floor_z_mm'], stand + max(d, 0.0)
        in_line = door['s_mm'][0] - EPS <= s <= door['s_mm'][1] + EPS and door['z_mm'][0] - EPS <= z <= door['z_mm'][1] + EPS
        reach[n] = dict(depth_mm=dep, height_mm=h, why=reach_ok(dep, h) if in_line else 'not in line with the opening')
    return dict(ok=not crossed and not cannot and not any(r['why'] for r in reach.values()), crossed_by=crossed, cannot_park=cannot,
                parked=parked, reach=reach, not_modelled=list(NOT_MODELLED))


# ---------------------------------------------------------------- when it may be opened

ARM_REST = dict(parked=True, carriage_locked=True, moving=False, holds_load=False, drives_off=True, rests_unpowered=True)
HOIST_REST = dict(locked=True, moving=False, holds_load=False, drives_off=True)


def may_open(arm_states, hoist_states):
    """The doorway stays locked until every arm and hoist SAYS it is at rest. arm_states: {arm: dict(parked, carriage_locked,
    moving, holds_load, drives_off, rests_unpowered)}: True, False or None for not known; rests_unpowered: the parking place
    itself carries the arm (no joint is known to hold with its drives off). hoist_states: {hoist: dict(locked, moving,
    holds_load, drives_off)}. -> dict(ok, why [one line per thing that is not so, or not known])"""
    why = []
    for rows, want in ((arm_states, ARM_REST), (hoist_states, HOIST_REST)):
        for n in sorted(rows):
            if set(rows[n]) != set(want):
                raise ValueError("may_open: '%s' states %s, each of them (None: not known) and nothing else" % (n, ', '.join(want)))
            for key, v in want.items():
                got = rows[n][key]
                if got is not v:
                    why.append("'%s': %s is %s" % (n, key, 'not known' if got is None else got))
    return dict(ok=not why, why=why)
