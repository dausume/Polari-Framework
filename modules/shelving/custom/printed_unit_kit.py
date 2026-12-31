"""
@module shelving.custom.printed_unit_kit

THE KIT is what lies between making the parts and putting them together (Dustin 2026-12-30: two orchestrators; the KIT ASSEMBLER has a printer make bins, their
containment and the parts, takes them out of the printer and makes the complete kit; the ASSEMBLER builds from a kit put approximately in its place). This module says
what one printed unit's kit holds, how each part STANDS in it so that the same jaw, or a hand, takes it as the assembly needs it, and what the printer has to make.

  SOURCES                       where a part can be taken from
  contents(u, w)                -> [dict(part, count, print_mm (as it lies on the printer), stands_mm (as it stands in the kit), take: how it is held, mass_kg)]
  things(u, w, kits)            what the printer has to make, for printing_suite.custom.plate_plan, which packs it onto few plates; ALSO: which parts may stand on edge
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


#: how each part may lie on the printer besides the way it is drawn, and why that is allowed: only parts that carry no steady load that would then cross the layers
ALSO = {'top': ('standing on edge', (0, 2, 1), 'on its front or rear edge, never a side edge, so that the pull between the sides stays in the layers (econ 2026-12-30); nothing hangs on it for long; lifting the unit by it is a short pull; on so narrow a foot it also comes off the plate more easily (econ)'), 'back': ('standing on edge', (0, 2, 1), 'it carries nothing, but 114 high on a foot 5 thick it may shake or let go while printing: with a brim, and only once one has been tried'),
        'rear sole': ('standing on edge', (0, 2, 1), 'it is only pressed and carries its own weight')}


UNTRIED = ('back',)                            # may stand on edge only when the caller says one has been printed so and came out well


def things(u, w, kits, tried=(), with_='PLA'):
    """Everything `kits` kits need, for printing_suite.custom.plate_plan: each thing with the ways it may lie. tried: which of UNTRIED have been printed on edge and held."""
    out = []
    for k in range(kits):
        for q in contents(u, w):
            ways = [dict(way='as drawn', size_mm=q['print_mm'])]
            if q['part'] in ALSO and (q['part'] not in UNTRIED or q['part'] in tried):
                way, turn, _ = ALSO[q['part']]
                ways.append(dict(way=way, size_mm=tuple(q['print_mm'][a] for a in turn)))
            out += [dict(name='kit %d: %s %d' % (k + 1, q['part'], n + 1), ways=ways, with_=with_, kind=q['part']) for n in range(q['count'])]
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
    out.append(dict(name='tops', kind='foot', outer_mm=(112.0, 90.0, 20.0), holds=[('top', c['top']['count'])]))
    for p, (px, py), high in (('screw', (18.0, 22.0), 27.0), ('nut', (18.0, 20.0), 13.0)):      # econ's trays: the tips close across, the second way; insert and what stands proud of it
        cols = int((rx - 2 * wall_mm + 1e-9) // px)
        rows, left = int((ry - 2 * wall_mm + 1e-9) // py), c[p]['count']
        while left > 0:
            k = min(cols * rows, left)
            out.append(dict(name='%ss %d' % (p, 1 + sum(q['name'].startswith(p) for q in out)), kind='box', holds=[(p, k)], outer_mm=(cols * px + 2 * wall_mm, -(-k // cols) * py + 2 * wall_mm, high + wall_mm)))
            left -= k
    for q in out:
        x, y, z = q['outer_mm']
        if max(x, y) > max(rx, ry) + 1e-9 or min(x, y) > min(rx, ry) + 1e-9 or z > rz + 1e-9:
            raise ValueError('bins: %s (%.0f x %.0f x %.0f mm) does not fit the printers' % (q['name'], x, y, z))
    return out


FREE = 15.0                                    # mm of a standing part that must look out of its slot, for finger tips that hold 8 mm of its edge (ao_build_reach) or a hand


def solids(u, w, tips_mm, room_mm, wall_mm, play_mm):
    """bins() as simple solids for custom/freecad/printed_unit_bins.py: each bin in its own corner at 0, 0, 0, one outer block, `cuts` taken out, `pegs` put on, and the
    `things` as boxes where they stand (their outer sizes, so a thing that fits here fits). play_mm: room on each side of a thing in its slot or pocket; a choice until one
    is printed. boxes: (x0, x1, y0, y1, z0, z1); pegs: (x, y, z0, z1, d)."""
    c, out = {q['part']: q for q in contents(u, w)}, []
    for q in bins(u, w, tips_mm, room_mm, wall_mm):
        X, Y, Z = q['outer_mm']
        cuts, pegs, things_ = [], [], []
        names = [p for p, k in q['holds'] for _ in range(k)]
        if q['kind'] == 'comb':
            x = tips_mm
            for p in names:
                a, b, h = c[p]['stands_mm']
                deep = min(Z - wall_mm, h - FREE)               # a low part stands in a shallow slot, or nothing of it could be taken hold of
                if deep < 5.0:
                    raise ValueError('solids: %s is too low to stand in a slot and still be taken' % p)
                cuts.append((x - play_mm, x + a + play_mm, -1.0, Y + 1.0, Z - deep, Z + 1.0))
                things_.append((p, (x, x + a, (Y - b) / 2.0, (Y + b) / 2.0, Z - deep, Z - deep + h)))
                x += a + tips_mm
        elif names[0] == 'drawer':
            a, b, h = c['drawer']['stands_mm']
            for k, p in enumerate(names):
                x = wall_mm + k * (a + 2.0 + wall_mm)
                cuts.append((x, x + a + 2.0, wall_mm, Y - wall_mm, wall_mm, Z + 1.0))
                things_.append((p, (x + 1.0, x + 1.0 + a, wall_mm + 1.0, wall_mm + 1.0 + b, wall_mm, wall_mm + h)))
        elif names[0] == 'top':                                # sunk holes up, two pegs through the holes of one side; the robot takes it by the two of the other side
            a, b, h = c['top']['stands_mm']
            x1, x2 = w['top_screws'][:2]
            d, off = w['hole_d'] - 2 * play_mm, a / 2.0 - u['side_t'] + w['slot_af'] / 2.0       # as printed_unit_parts sets the holes: half a nut slot out from the side's inner face
            mid = (x1 + x2) / 2.0
            y0 = Y / 2.0 + mid                                 # the pegs' middle over the foot's middle; the top's front edge lies at y0
            for x in (x1, x2):
                pegs.append((X / 2.0 - off, y0 - x, Z - 1.0, Z + len(names) * h, d))
            for k, p in enumerate(names):
                things_.append((p, (X / 2.0 - a / 2.0, X / 2.0 + a / 2.0, y0, y0 + b, Z + k * h, Z + (k + 1) * h)))
        else:
            cuts.append((wall_mm, X - wall_mm, wall_mm, Y - wall_mm, wall_mm, Z + 1.0))        # econ's insert with its rows of screws or nuts goes in here
        out.append(dict(name=q['name'], kind=q['kind'], outer=(0.0, X, 0.0, Y, 0.0, Z), cuts=cuts, pegs=pegs, things=things_, holds=q['holds'], hole_d=w['hole_d']))
    return out


def refill(u, w, drawn, came_back):
    """What the kit maker does with a kit that comes back (kits are re-usable, Dustin 2026-12-30: per shelf only the shelf's own parts are printed; bins are a one-time cost,
    kept apart here). drawn: solids(). came_back: {bin name: dict(sound: bool, left: {part: count still in it, looked at and good})}, or {} for a new kit; a bin not named did
    not come back. What was left in an unsound bin is used again too.
    -> dict(per_shelf {part: count to make}, once [names of the bins to print], reused [names])"""
    names = [q['name'] for q in drawn]
    odd = [n for n in came_back if n not in names]
    if odd:
        raise ValueError('refill: no such bin in this kit: %s' % ', '.join(odd))
    need = {q['part']: q['count'] for q in contents(u, w)}
    for n, b in came_back.items():
        if not isinstance(b.get('sound'), bool):
            raise ValueError("refill: '%s' came back but nobody says whether it is sound" % n)
        for part, k in b.get('left', {}).items():
            if part not in need or k < 0 or k > need[part]:
                raise ValueError('refill: %s holds %s %s, which this kit does not take' % (n, k, part))
            need[part] -= k
    reused = [n for n in names if came_back.get(n, {}).get('sound')]
    return dict(per_shelf={p: k for p, k in need.items() if k}, once=[n for n in names if n not in reused], reused=reused)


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
