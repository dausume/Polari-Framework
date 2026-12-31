"""
@module shelving.custom.wire_unit

First sizes of the sample shelf made of nothing but STEEL WIRE (Dustin 2026-12-30: "making a small shelf out of just steel wire"). Baskets for drawers, their rims hung on two rails each, posts, and feet
that reach out in front. Not drawn yet: this only finds which wire and which spacing can do it.

  search(need, wires_mm, pitches_mm, e_mpa, allow_mpa) -> the lightest floor, and the thinnest rail and foot wire, that stay within sag and stress; with every pair that was ruled out and why
  pair(moment, d, apart)                               two wires one above the other instead of one thick bar: the pull in each, which a joint or an unbroken bend has to carry
  frame(k, basket_kg, rail_d, foot_d, post_d)          every wire of the whole shelf with its length: weight, outer size, and how many times it stands over with all four baskets full and out
  solve_foot(want, ...)                                the shortest feet with which it does
  need(foot_mm, feet)                                  the loads, from printed_unit: same room in a drawer, full of steel

Every joint is taken to hold and to give no stiffness. NOT here: what a joint of two wires bears (wrapped, brazed or welded: none is held, and no welder is among our tools), small things falling through
the mesh, posts leaning sideways. mm, N, MPa; pure.
"""
import math

from shelving.custom import printed_unit as P

STEEL = 7850.0


def need(foot_mm, feet):
    u = P.unit(**dict(P.FIRST, drawer_wall=3, drawer_floor=3, drawer_front=3))      # wall of 3: the room a basket's wires take
    load = P.loads(u)
    n = u['columns'] * u['drawers']
    return dict(across=u['inside_w'], deep=u['inside_d'], high=u['inside_h'], q=load['contents_n'] / (u['inside_w'] * u['inside_d']), hang_n=load['contents_n'] / 2.0, rail=P.sizes(u)['drawer_l'],
                sag=P.sag_limit(u), foot=foot_mm, feet=feet, front_n=n * load['contents_n'], unit=u)


def _i(d):
    return math.pi * d ** 4 / 64.0


def _w(d):
    return math.pi * d ** 3 / 32.0


def floor(k, d, pitch, e):
    """one floor wire across the basket, held at its two ends only"""
    w = k['q'] * pitch
    return dict(sag=5 * w * k['across'] ** 4 / (384 * e * _i(d)), mpa=w * k['across'] ** 2 / 8.0 / _w(d))


def rail(k, d, e):
    """half a full drawer in the middle of a rail held at both ends"""
    return dict(sag=k['hang_n'] * k['rail'] ** 3 / (48 * e * _i(d)), mpa=k['hang_n'] * k['rail'] / 4.0 / _w(d))


def foot(k, d, e):
    """every full drawer on the tips of the feet; each a bar fixed at the front posts"""
    f = k['front_n'] / k['feet']
    return dict(sag=f * k['foot'] ** 3 / (3 * e * _i(d)), mpa=f * k['foot'] / _w(d))


def pair(moment, d, apart):
    """thin wire can be bent on a small open bender, thick bar cannot: so a rail or a foot becomes a pair, or a triangle bent from one wire"""
    if apart <= d:
        raise ValueError('pair: the two wires lie in one another')
    n = moment / apart
    return dict(pull_n=n, mpa=n / (math.pi * d ** 2 / 4.0))


def moments(k):
    return dict(rail=k['hang_n'] * k['rail'] / 4.0, foot=k['front_n'] / k['feet'] * k['foot'])


def basket_mm(k, pitch):
    """wire in one basket: U-shaped wires across, the same front to back only at the walls, a rim and three runners along"""
    n = math.floor(k['deep'] / pitch) + 1
    ends = 2 * (math.floor(k['across'] / pitch) + 1) * k['high']
    return n * (k['across'] + 2 * k['high']) + ends + 2 * (k['across'] + k['deep']) + 3 * k['deep'], n


ROOM, LEVEL, LAP = 10.0, 8.0, 20.0                                  # a column is so much wider than its basket's inside, a level so much higher; a foot runs so far back under the frame


def frame(k, basket_kg, rail_d, foot_d, post_d):
    """three planes of posts, front and rear; four rails a level (one at each outer plane, two at the middle); cross wires below and above, front and rear; the feet. Wrapping and joints not weighed.
    -> dict(kg, margin, size_mm, wires [(what, how many, long, d, y: its middle behind the front posts)])"""
    u, deep = k['unit'], k['rail']
    cols, lev = int(u['columns']), int(u['drawers'])
    wide, high = cols * (k['across'] + ROOM), lev * (k['high'] + LEVEL) + foot_d
    wires = [('front post', cols + 1, high, post_d, 0.0), ('rear post', cols + 1, high, post_d, deep), ('rail', 2 * cols * lev, deep, rail_d, deep / 2.0), ('cross wire, front', 2, wide, post_d, 0.0),
             ('cross wire, rear', 2, wide, post_d, deep), ('foot', k['feet'], k['foot'] + LAP, foot_d, (LAP - k['foot']) / 2.0), ('sole wire', cols + 1, deep - LAP, post_d, (deep + LAP) / 2.0)]
    kg = lambda n, long_, d: n * long_ * math.pi * d ** 2 / 4.0 * STEEL * 1e-9
    n, reach, d = cols * lev, u['drawer_wall'] + k['deep'], k['deep']
    f = min(1.0, max(0.0, (reach - k['foot']) / d))               # contents heaped to the front as badly as can be, as printed_unit.tipping
    pull = n * 2.0 * k['hang_n'] / 9.80665 * f * (reach - f * d / 2.0 - k['foot'])
    have = sum(kg(m, long_, w) * (y + k['foot']) for _, m, long_, w, y in wires) + n * basket_kg * (k['foot'] - reach / 2.0)
    return dict(kg=sum(kg(m, long_, w) for _, m, long_, w, _ in wires) + n * basket_kg, margin=have / pull if pull > 0 else math.inf, size_mm=(wide, deep + k['foot'], high), wires=wires)


def solve_foot(want, feet, basket_kg, wires_mm, post_d, e_mpa, allow_mpa, longest_mm=100):
    """the shortest feet with which it stands `want` times over; longer feet want thicker wire, so rail and foot are chosen anew each time -> (foot_mm, frame, rail_d, foot_d) or None"""
    for long_ in range(10, longest_mm + 1):
        k = need(float(long_), feet)
        pick = lambda fn, sag: next((d for d in sorted(wires_mm) if fn(k, d, e_mpa)['mpa'] <= allow_mpa and fn(k, d, e_mpa)['sag'] <= sag), None)
        r, t = pick(rail, k['sag']), pick(foot, 1.0)
        if r and t:
            got = frame(k, basket_kg, r, t, post_d)
            if got['margin'] >= want:
                return long_, got, r, t
    return None


def search(k, wires_mm, pitches_mm, e_mpa, allow_mpa):
    out, no = [], []
    for d in wires_mm:
        for p in pitches_mm:
            r = floor(k, d, p, e_mpa)
            why = [w for w, bad in (('sag %.2f' % r['sag'], r['sag'] > k['sag']), ('%.0f MPa' % r['mpa'], r['mpa'] > allow_mpa), ('wires touch', p <= d)) if bad]
            if why:
                no.append((d, p, ', '.join(why)))
            else:
                length, n = basket_mm(k, p)
                out.append(dict(d=d, pitch=p, gap=p - d, kg=length * math.pi * d ** 2 / 4.0 * STEEL * 1e-9, wires=n, **r))
    pick = lambda f, sag: next((dict(d=d, **f(k, d, e_mpa)) for d in sorted(wires_mm) if f(k, d, e_mpa)['mpa'] <= allow_mpa and f(k, d, e_mpa)['sag'] <= sag), None)
    return dict(floor=min(out, key=lambda x: x['kg']) if out else None, floors=out, ruled_out=no, rail=pick(rail, k['sag']), foot=pick(foot, 1.0))
