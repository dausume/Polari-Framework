"""
@module shelving.custom.printed_unit_kit

THE KIT is what lies between making the parts and putting them together (Dustin 2026-12-30: two orchestrators; the KIT ASSEMBLER has a printer make bins, their
containment and the parts, takes them out of the printer and makes the complete kit; the ASSEMBLER builds from a kit put approximately in its place). This module says
what one printed unit's kit holds, how each part STANDS in it so that the same jaw, or a hand, takes it as the assembly needs it, and what the printer has to make.

  SOURCES                       where a part can be taken from
  contents(u, w)                -> [dict(part, count, print_mm (as it lies on the printer), stands_mm (as it stands in the kit), take: how it is held, mass_kg)]
  plates(things, bed, gap_mm)   -> [[(name, x, y, size along x, along y)]]: what the printer makes, plate by plate, room left round each thing for finger tips
  bins(u, w, tips_mm, room_mm, wall_mm)  -> [dict(name, kind, outer_mm, holds [(part, count)])]: one place a part, a finger's room beside each, each bin one print

Counting and packing only: no bin is drawn, no print time is held. mm, kg; pure.
"""
import math

from shelving.custom import printed_unit as P
from shelving.custom import printed_unit_build as B

SOURCES = ('shelf or bin', 'kit', 'machine it was made on')


def contents(u, w):
    n, sizes, h = int(u['columns']), P.parts(u), B.handling(u, w)
    s = P.sizes(u)
    out = []

    def add(part, count, print_mm, stands_mm, take, kg):
        out.append(dict(part=part, count=int(count), print_mm=tuple(print_mm), stands_mm=tuple(stands_mm), take=take, mass_kg=kg))
    edge = 'pinched by its upper edge, from above'
    add('side', 2, sizes['side'][1], (u['side_t'], s['side_h'], s['depth']), edge, h['side']['mass_kg'])
    if n > 1:
        add('middle', n - 1, sizes['middle'][1], (2 * u['side_t'], s['side_h'], s['depth']), edge, h['middle']['mass_kg'])
    for sole in ('front sole', 'rear sole'):
        x, y, z = sizes[sole][1]
        add(sole, n, sizes[sole][1], (z, x, y), edge, h[sole]['mass_kg'])
    x, y, z = sizes['back'][1]
    add('back', n, sizes['back'][1], (z, x, y), edge, h['back']['mass_kg'])
    x, y, z = sizes['drawer'][1]
    add('drawer', n * u['drawers'], sizes['drawer'][1], (z, x, y), 'pinched by the fin on its tail, from above', h['drawer']['mass_kg'])
    x, y, z = sizes['top'][1]
    add('top', n, sizes['top'][1], (x, y, z), 'by two of its sunk holes, from above, lying flat', h['top']['mass_kg'])
    screws = 2 * n * (len(w['sole_screws']) + len(w['top_screws']))
    long_ = u['head_h'] + w['length']
    add('screw', screws, (long_, u['head_d'], u['head_d']), (u['head_d'], u['head_d'], long_), 'by its head, standing', None)
    add('nut', screws, (10.0, 10.0, 7.5), (10.0, 7.5, 10.0), 'by two sides, its thread lying level', None)
    return out


def plates(things, bed, gap_mm):
    """things: [(name, (x, y, z))]. bed: (x, y, z) free on the printer. Rows of falling depth (next fit): a plain rule, not the fewest plates there could be. A thing may
    turn a quarter. Refused if one does not fit the printer at all."""
    (bx, by, bz), out, row = bed, [], None
    laid = []
    for name, (x, y, z) in things:
        a, b = max(x, y), min(x, y)
        ways = [(p, q) for p, q in ((a, b), (b, a)) if p <= bx + 1e-9 and q <= by + 1e-9]
        if z > bz + 1e-9 or not ways:
            raise ValueError('plates: %s (%.0f x %.0f x %.0f mm) does not fit the printer' % (name, x, y, z))
        laid.append((name, *ways[0]))
    laid.sort(key=lambda t: (-t[2], -t[1], t[0]))
    for name, a, b in laid:
        if row is not None and row['x'] + a <= bx + 1e-9:
            pass
        elif row is not None and row['y'] + row['deep'] + gap_mm + b <= by + 1e-9:
            row = dict(x=0.0, y=row['y'] + row['deep'] + gap_mm, deep=b)
        else:
            out.append([])
            row = dict(x=0.0, y=0.0, deep=b)
        out[-1].append((name, row['x'], row['y'], a, b))
        row['x'] += a + gap_mm
    return out


def bins(u, w, tips_mm, room_mm, wall_mm):
    """Bins that each fit `room_mm`, what every printer chosen leaves (Dustin 2026-12-30: CORE One for the tests by hand, Voron 0.2 in the automated cell), walls of
    wall_mm included. tips_mm: free room on each side a standing part is pinched on. The plates are as wide as the printer, so nothing can stand round them: they stand in
    COMBS, a foot with one slot a plate, and reach out over it on both sides; tops lie on a foot with two pegs through their holes. Drawers, screws and nuts have boxes.
    -> [dict(name, kind 'comb' | 'foot' | 'box', outer_mm, holds [(part, count)])]"""
    c = {q['part']: q for q in contents(u, w)}
    rx, ry, rz = room_mm
    out = []

    def comb(names):
        long_ = sum(c[p]['stands_mm'][0] for p in names) + tips_mm * (len(names) + 1)
        held = [(p, names.count(p)) for p in dict.fromkeys(names)]
        out.append(dict(name='comb %d' % (1 + sum(q['kind'] == 'comb' for q in out)), kind='comb', outer_mm=(long_, 60.0, 30.0), holds=held))
    row = []
    for p in [p for p in ('middle', 'side', 'front sole', 'rear sole', 'back') if p in c for _ in range(c[p]['count'])]:
        if row and sum(c[x]['stands_mm'][0] for x in row + [p]) + tips_mm * (len(row) + 2) > rx + 1e-9:
            comb(row)
            row = []
        row.append(p)
    comb(row)
    d, left = c['drawer'], c['drawer']['count']
    side = int((rx - wall_mm + 1e-9) // (d['stands_mm'][0] + 2.0 + wall_mm))
    while left > 0:
        k = min(side, left)
        out.append(dict(name='drawers %d' % (1 + sum(q['name'].startswith('drawers') for q in out)), kind='box', holds=[('drawer', k)],
                        outer_mm=(k * (d['stands_mm'][0] + 2.0) + (k + 1) * wall_mm, d['stands_mm'][1] + 2.0 + 2 * wall_mm, d['stands_mm'][2] - 25.0 + wall_mm)))
        left -= k
    out.append(dict(name='tops', kind='foot', outer_mm=(90.0, 90.0, 20.0), holds=[('top', c['top']['count'])]))
    for p, (px, py) in (('screw', (18.0, 18.0)), ('nut', (18.0, 20.0))):
        cols = int((rx - 2 * wall_mm + 1e-9) // px)
        rows, left = int((ry - 2 * wall_mm + 1e-9) // py), c[p]['count']
        while left > 0:
            k = min(cols * rows, left)
            out.append(dict(name='%ss %d' % (p, 1 + sum(q['name'].startswith(p) for q in out)), kind='box', holds=[(p, k)], outer_mm=(cols * px + 2 * wall_mm, -(-k // cols) * py + 2 * wall_mm, 20.0)))
            left -= k
    for q in out:
        x, y, z = q['outer_mm']
        if max(x, y) > max(rx, ry) + 1e-9 or min(x, y) > min(rx, ry) + 1e-9 or z > rz + 1e-9:
            raise ValueError('bins: %s (%.0f x %.0f x %.0f mm) does not fit the printers' % (q['name'], x, y, z))
    return out


def missing(plan, u, w):
    """Every part and fastener a build plan takes against what the kit holds. -> {part: (taken, held)} where they differ"""
    took = {}
    for q in plan:
        if q['kind'] in ('place', 'drive', 'nut'):
            name = 'screw' if q['kind'] == 'drive' else 'nut' if q['kind'] == 'nut' else q['part'].split(',')[0]
            name = 'side' if name.startswith('side') else 'middle' if name.startswith('middle') else 'drawer' if name.startswith('drawer') else name
            took[name] = took.get(name, 0) + 1
    held = {c['part']: c['count'] for c in contents(u, w)}
    return {k: (took.get(k, 0), held.get(k, 0)) for k in set(took) | set(held) if took.get(k, 0) != held.get(k, 0)}
