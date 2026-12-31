"""
@module shelving.custom.floors

THE FLOOR OF A DRAWER held all round, and with ribs where that is not enough (Dustin 2026-12-31, the size ladder). plywood_drawer and metal_unit take a floor as a strip held at its two sides only: right for a small one, far too
hard on a wide and shallow one, whose floor is joined to the front and the rear wall too and spans the short way.

  plate(q, a, b, t, ea, eb, nu)        q N/mm2 on a plate a x b (a: across the drawer) lying on walls all round, free to turn there -> dict(sag, mpa_a, mpa_b). Navier's sum. ea, eb: stiffness across and front to back; where they
                                       differ (plywood) nu is 0 and the stiffness against twisting is left out, which is on the safe side
  walls(q, a, b, t, high, e)           the front and the rear wall as beams from side to side, each under half the load -> dict(sag, mpa)
  ribs(q, span, t, rib_t, rib_h, pitch, e)   strips on edge under the floor, one with it, from wall to wall over `span`; the floor between two ribs is a strip of its own -> dict(sag, mpa, flow: N for each mm of rib that glue, rivets
                                       or the print must hand on, kg_mm2 of rib over the floor's area)
  fit(o)                               o = dict(q, a, b, t, wall_t, high, ea, eb, use_a, use_b (MPa allowed), sag, turn (may the sheet be laid the other way), heights, pitches or () for none)
                                       -> the floor plain if it does, else with the lowest and then fewest ribs that do, else the best plain one with ok False
NOT here: the walls' own joints; a floor drummed on; ribs fading out before the wall. mm, N, MPa; pure.
"""
import math

ODD = range(1, 40, 2)


def plate(q, a, b, t, ea, eb, nu):
    if min(q, a, b, t, ea, eb) <= 0 or not 0 <= nu < 0.5 or (nu and ea != eb):
        raise ValueError('floors: load, sides, thickness and stiffness above 0; nu only for a stuff alike both ways')
    da, db = (e * t ** 3 / 12.0 / (1 - nu ** 2) for e in (ea, eb))
    twist = 2.0 * da if ea == eb else 0.0
    w = ma = mb = 0.0
    for m in ODD:
        for n in ODD:
            x, y = (m / a) ** 2, (n / b) ** 2
            c = 16.0 * q / (math.pi ** 6 * m * n * (da * x * x + twist * x * y + db * y * y)) * (-1) ** ((m + n) // 2 - 1)
            w += c
            ma += c * math.pi ** 2 * da * (x + nu * y)
            mb += c * math.pi ** 2 * db * (y + nu * x)
    return dict(sag=w, mpa_a=6.0 * ma / t ** 2, mpa_b=6.0 * mb / t ** 2)


def walls(q, a, b, t, high, e):
    f = q * b / 2.0
    return dict(sag=5.0 * f * a ** 4 / (384.0 * e * t * high ** 3 / 12.0), mpa=f * a ** 2 / 8.0 * 6.0 / (t * high ** 2))


def ribs(q, span, t, rib_t, rib_h, pitch, e):
    if rib_t >= pitch:
        raise ValueError('floors: ribs stand farther apart than they are thick')
    a1, a2 = pitch * t, rib_t * rib_h
    c = (a1 * t / 2.0 + a2 * (t + rib_h / 2.0)) / (a1 + a2)               # down from the floor's upper face
    i = pitch * t ** 3 / 12.0 + a1 * (c - t / 2.0) ** 2 + rib_t * rib_h ** 3 / 12.0 + a2 * (t + rib_h / 2.0 - c) ** 2
    f = q * pitch
    own = pitch - rib_t
    return dict(sag=5.0 * f * span ** 4 / (384.0 * e * i) + 5.0 * q * own ** 4 / (384.0 * e * t ** 3 / 12.0), mpa=f * span ** 2 / 8.0 * max(c, t + rib_h - c) / i, mpa_between=6.0 * q * own ** 2 / 8.0 / t ** 2,
                flow=f * span / 2.0 * a1 * (c - t / 2.0) / i, area_share=rib_h * rib_t / pitch)


def fit(o):
    q, a, b, t = o['q'], o['a'], o['b'], o['t']
    same = o['ea'] == o['eb']
    out = []
    for ea, eb, ua, ub, way in ((o['ea'], o['eb'], o['use_a'], o['use_b'], 'across'),) + (((o['eb'], o['ea'], o['use_b'], o['use_a'], 'front to back'),) if o['turn'] and not same else ()):
        p, w = plate(q, a, b, t, ea, eb, 0.3 if same else 0.0), walls(q, a, b, o['wall_t'], o['high'], max(o['ea'], o['eb']))
        out.append(dict(grain=way, rib=None, sag=p['sag'] + w['sag'], times_sag=o['sag'] / (p['sag'] + w['sag']), times_bend=min(ua / p['mpa_a'], ub / p['mpa_b'], max(o['use_a'], o['use_b']) / w['mpa']), flow=None, area_share=0.0))
    best = max(out, key=lambda r: min(r['times_sag'], r['times_bend']))
    good = lambda r: min(r['times_sag'], r['times_bend']) >= 1.0
    if good(best) or not o['heights']:
        return dict(best, ok=good(best))
    e, use = max(o['ea'], o['eb']), max(o['use_a'], o['use_b'])
    weak = min(o['use_a'], o['use_b'])
    for h in sorted(o['heights']):
        for pitch in sorted(o['pitches'], reverse=True):
            for span, way in ((b, 'front to back'), (a, 'across')):
                r = ribs(q, span, t, t, h, pitch, e)
                w = walls(q, a, b, o['wall_t'], o['high'], e)['sag'] if way == 'front to back' else 0.0      # ribs across hand their load straight to the sides
                # between two ribs the floor bends the other way: with plywood's weak direction
                soft = r['sag'] + w + 5.0 * q * (pitch - t) ** 4 / (384.0 * t ** 3 / 12.0) * (1.0 / min(o['ea'], o['eb']) - 1.0 / e)
                c = dict(grain=way, rib=dict(way=way, high=h, thick=t, pitch=pitch), sag=soft, times_sag=o['sag'] / soft, times_bend=min(use / r['mpa'], weak / r['mpa_between']), flow=r['flow'], area_share=r['area_share'])
                if good(c):
                    return dict(c, ok=True)
    return dict(best, ok=False)
