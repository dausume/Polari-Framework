"""
@module shelving.custom.bar_unit

The sample shelf from STANDARD BARS: a frame of 20 x 20 slotted bars, once with T-slots and once with V-slots, each twice: PRINTED and in METAL from the same drawing (Dustin 2026-12-30: "both 3D printed
equivalents and original/normal metal equivalent shelves ... For the parts where it makes sense"). The drawers and small plates are the same in each pair, so a difference between two shelves is a
difference between their bars.

  FRAME    a foot bar along the ground at each side and middle, posts on them, bars across in front and behind at each level, and two RAILS under every drawer with a slot facing up.
           Ends are screwed: a screw through the one bar into the tapped core of the other. Flat strips with slot nuts tie each level in front and behind.
  DRAWERS  a printed box, the same in all four shelves, sliding on its two rails. Behind the box a tail floor carries two PADS that run in the slots, straight for the T-slot, a wedge for the V-slot,
           which centres itself; under each pad a slot nut M3 on the same screw (M5 would leave the pad no walls). They hold the tail down when the drawer is out, and meet the bar in front when it is RIGHT out. Two screws undone, the
           drawer comes away. (No rib under the box itself: it would run into the front bar.)

  design(given)              -> dict(parts [dict(name, kind, boxes, bar, length)], sizes); given: exactly FIRST's keys
  section(slot)              area, second moment, section modulus of the bar, from mech.custom.families.extrusion_lattice
  stands(d, material), solve_foot(...), demands(d, material), cut_list(d), joints(d)

Bars are drawn square with the up-facing slot of a rail cut in as rectangles; the 45 degree flanks are left out (fits are judged on the narrower shape). Frame: x across, y from the front face (0) to the
back, z up. mm, N, MPa, kg; pure. A printed bar stands on its end as it is printed, so its layers lie across it: that weakness is part of the comparison. NOT here: how much a slot nut or an end screw holds before it slips (no measured figure is held: test it), creep of the printed bars, a cover for top and back.
"""
import math

from shelving.custom import plywood_unit as W
from shelving.custom import printed_unit as P

#: slot figures: mech extrusion_lattice system p20-s6 (Misumi 5 series). nut: a slot nut's (long, wide, high) inside the undercut; play: rib and nut, each side; clear: drawer to post
FIRST = dict(columns=2, drawers=2, inside_w=82.4, inside_d=69, inside_h=44, bar=20, opening=6.0, lip=2.0, depth=6.0, undercut=12.0, wall=2.4, floor=4.4, front=4.0, tail=32, tail_floor=6.0, nut=(11.0, 10.5, 3.0),
             play=0.3, clear=1.0, over=2.0, strip=3.0, slot='t-slot', foot=36)
#: the foot solve_foot finds for each of the four, mm
FEET = {('t-slot', 'metal'): 36, ('v-slot', 'metal'): 37, ('t-slot', 'printed'): 45, ('v-slot', 'printed'): 46}
SLOTS = ('t-slot', 'v-slot')
#: metal: 6063-T5 as mech.custom.registry.material_properties holds it. printed: PLA, printed_unit's density; its stiffness after long load is not held
MATERIALS = {'metal': dict(ref='aluminium-6063', kg_m3=2700.0, e=68900.0, yield_mpa=145.0), 'printed': dict(ref='pla', kg_m3=P.PLA_KG_M3, e=None, yield_mpa=None)}
_SEC = {}


def profile(slot):
    """the bar's outline as mech.custom.families.extrusion_lattice builds it; printed and metal bars have the same one. Printed ones stand on their end: lying, the slots' lips would hang in the air,
    and the flat-printable form with sloped lips takes no ordinary slot nut."""
    from mech.custom.families import extrusion_lattice as X
    spec = X.presets()['20x20-4']['spec']
    return dict(spec, sides={k: slot if v == 't-slot' else v for k, v in spec['sides'].items()})


def section(slot):
    from mech.custom.families import extrusion_lattice as X
    if slot not in SLOTS:
        raise ValueError('bar_unit: slot is one of %s' % ', '.join(SLOTS))
    if slot not in _SEC:
        spec = profile(slot)
        bad = X.check(spec)
        if bad:
            raise ValueError('bar_unit: %s' % (bad,))
        _SEC[slot] = {k: float(v) for k, v in X.build(X.FAMILY, spec, emit_equations=False)['section'].items() if isinstance(v, (int, float, X.np.floating))}
    return _SEC[slot]


def _u(g):
    return P.unit(**dict(P.FIRST, **{k: g[k] for k in ('columns', 'drawers', 'inside_w', 'inside_d', 'inside_h', 'tail', 'foot')}, drawer_wall=g['wall'], drawer_floor=g['floor'], drawer_front=g['front'],
                         rib_t=0, rib_h=0, rib_play=0, fin_t=0, fin_h=0, foot_lap=80, sole_at=(12, 40, 68)))


def design(given):
    if set(given) != set(FIRST):
        raise ValueError('bar_unit: state exactly %s' % ', '.join(FIRST))
    g = dict(given)
    b, w, lip, dep, c = float(g['bar']), g['opening'], g['lip'], g['depth'], g['clear']
    nl, nw, nh = g['nut']
    if g['slot'] not in SLOTS or nw + 2 * g['play'] > g['undercut'] or nh + 2 * g['play'] > dep - lip or nw <= w + 2 * g['play']:
        raise ValueError('bar_unit: a T- or V-slot, and a nut that goes into the undercut and cannot come out of the opening')
    bw, l, h = g['inside_w'] + 2 * g['wall'], g['inside_d'] + g['front'] + g['wall'], g['inside_h'] + g['floor']
    nc, nd = int(g['columns']), int(g['drawers'])
    col = b + bw + 2 * c
    width, whole = nc * col + b, l + g['tail']
    ny = b + l + nl / 2.0                                      # a nut's middle, drawer shut: right out it stands at the front bar's back
    depth = max(ny + nl / 2.0, whole) + 2.0 + b                 # clear of the bar behind
    zl = [b + i * (b + h + g['over']) for i in range(nd)]        # under each level's bars
    top = zl[-1] + b + h + g['over']
    parts = []

    def add(name, kind, bx, bar=False, length=0.0):
        parts.append(dict(name=name, kind=kind, boxes=[tuple((float(a), float(e)) for a, e in q) for q in bx], bar=bar, length=float(length)))

    xs = [k * col for k in range(nc + 1)]
    for k, x in enumerate(xs):
        add('foot bar %d' % (k + 1), 'frame', [((x, x + b), (-g['foot'], depth), (0, b))], True, depth + g['foot'])
        for n, y in (('front', 0.0), ('rear', depth - b)):
            add('post %d, %s' % (k + 1, n), 'frame', [((x, x + b), (y, y + b), (b, top + b))], True, top)
    for i, z in enumerate(zl + [top]):
        for n, y in (('front', 0.0), ('rear', depth - b)):
            for k, x in enumerate(xs[:-1]):
                add('cross bar %d, %s, column %d' % (i + 1, n, k + 1), 'frame', [((x + b, x + col), (y, y + b), (z, z + b))], True, col - b)
            out = (-g['strip'], 0.0) if n == 'front' else (depth, depth + g['strip'])
            add('strip %d, %s' % (i + 1, n), 'strip', [((0.0, width), out, (z, z + b))])
    flank = lip if g['slot'] == 'v-slot' else 0.0               # how much wider a V-slot is at its face, each side
    rails = []
    for k, x in enumerate(xs[:-1]):
        x0 = x + b + c
        for i, z in enumerate(zl):
            t = z + b                                           # the rails' upper face, on which the box slides
            for n, rx in (('left', x0), ('right', x0 + bw - b)):
                m = rx + b / 2.0
                rails.append(m)
                body = [((rx, rx + b), (b, depth - b), (z, t - dep)), ((rx, m - g['undercut'] / 2.0), (b, depth - b), (t - dep, t - lip)), ((m + g['undercut'] / 2.0, rx + b), (b, depth - b), (t - dep, t - lip)),
                        ((rx, m - w / 2.0 - flank), (b, depth - b), (t - lip, t)), ((m + w / 2.0 + flank, rx + b), (b, depth - b), (t - lip, t))]
                if flank:                                       # the wedge under the wide mouth, as steps
                    body += [((m - w / 2.0 - flank, m - w / 2.0 - flank / 2.0), (b, depth - b), (t - lip, t - flank / 2.0)), ((m + w / 2.0 + flank / 2.0, m + w / 2.0 + flank), (b, depth - b), (t - lip, t - flank / 2.0))]
                add('rail %d, column %d, %s' % (i + 1, k + 1, n), 'frame', body, True, depth - 2 * b)
            who = 'drawer %d, column %d' % (i + 1, k + 1)
            y1 = float(l)
            bx = [((x0, x0 + bw), (0.0, y1), (t, t + g['floor'])), ((x0, x0 + bw), (0.0, g['front']), (t, t + h)), ((x0, x0 + bw), (y1 - g['wall'], y1), (t, t + h)),
                  ((x0, x0 + g['wall']), (0.0, float(whole)), (t, t + h)), ((x0 + bw - g['wall'], x0 + bw), (0.0, float(whole)), (t, t + h)), ((x0, x0 + bw), (y1, float(whole)), (t, t + g['tail_floor']))]
            add(who, 'drawer', bx)
            p, e = g['play'], (ny - nl / 2.0, ny + nl / 2.0)
            low = t - lip - p                                   # a pad is a little deeper than the lip, so the nut pulled up against it still slides
            pads, nuts = [], []
            for m in (x0 + b / 2.0, x0 + bw - b / 2.0):
                pads.append(((m - w / 2.0 + p, m + w / 2.0 - p), e, (low, t)))
                if flank:
                    pads.append(((m - w / 2.0 - flank / 2.0 + p, m + w / 2.0 + flank / 2.0 - p), e, (t - flank / 2.0 + p, t)))
                nuts.append(((m - nw / 2.0, m + nw / 2.0), e, (low - nh, low)))
            add(who + ', pads', 'pad', pads)
            add(who + ', nuts', 'nut', nuts)
    return dict(given=g, u=_u(g), parts=parts, width=width, depth=depth, height=top + b, box_l=l, whole=whole, box=(bw, whole, h), col=col, nut_y=ny, levels=zl + [top], xs=xs)


def _kg(d, p, m):
    """a bar by its section; a printed drawer and its plates by volume, boxes that overlap counted once"""
    g = d['given']
    if p['bar']:
        return section(g['slot'])['area_mm2'] * p['length'] * m['kg_m3'] * 1e-9
    vol = lambda q: math.prod(b - a for a, b in q)
    if p['kind'] == 'drawer':
        bw, _, h = d['box']
        v = bw * d['box_l'] * g['floor'] + 2 * g['wall'] * (h - g['floor']) * d['box_l'] + (bw - 2 * g['wall']) * (h - g['floor']) * (g['front'] + g['wall']) + g['tail'] * (bw * g['tail_floor'] + 2 * g['wall'] * (h - g['tail_floor']))
        return v * P.PLA_KG_M3 * 1e-9
    return sum(vol(q) for q in p['boxes']) * {'strip': m['kg_m3'], 'pad': P.PLA_KG_M3, 'nut': P.STEEL_KG_M3}[p['kind']] * 1e-9


def stands(d, material):
    """every full drawer right out; screws not weighed"""
    m, foot, have, total = MATERIALS[material], d['given']['foot'], 0.0, 0.0
    for p in d['parts']:
        k = _kg(d, p, m)
        y = (d['whole'] / 2.0) if p['kind'] == 'drawer' else (min(q[1][0] for q in p['boxes']) + max(q[1][1] for q in p['boxes'])) / 2.0
        have += k * (y + foot - (d['box_l'] if p['kind'] in ('drawer', 'nut', 'pad') else 0.0))
        total += k
    need = d['given']['columns'] * d['given']['drawers'] * P.tipping(d['u'], 1)['need_kg_mm']
    return dict(margin=have / need, kg=total)


def solve_foot(given, want, material, longest_mm):
    for foot in range(1, int(longest_mm) + 1):
        if stands(design(dict(given, foot=foot)), material)['margin'] >= want:
            return foot
    return None


def demands(d, material):
    """one full drawer right out on the front bar; every full drawer on the tips of the foot bars. slip_n: what the joint of a front bar to its post has to hold, on each end"""
    g, m, load = d['given'], MATERIALS[material], P.loads(d['u'])
    s = section(g['slot'])
    z, i = min(s['wx_mm3'], s['wy_mm3']), min(s['ixx_mm4'], s['iyy_mm4'])
    arm = g['bar'] + g['nut'][0] / 2.0                        # from the front bar's edge back to the nuts
    c = d['box_l'] - g['front'] - g['inside_d'] / 2.0          # the middle of the contents, before the front bar's edge
    down = load['contents_n'] * c / arm                # the nuts hold the tail down with this, both together; the drawer's own weight nearly balances itself
    front = down + load['contents_n'] + load['drawer_n']
    span, a = d['col'] - g['bar'], g['clear'] + g['bar'] / 2.0
    on = (load['contents_n'] * g['columns'] * g['drawers'] + 9.80665 * stands(d, material)['kg']) / (g['columns'] + 1)
    sag = lambda f, l: None if m['e'] is None else f * l ** 3 / (3 * m['e'] * i)
    return dict(front_n=front, slip_n=front / 2.0, nut_n=down / 2.0, cross_mpa=front / 2.0 * a / z, foot_mpa=on * g['foot'] / z, foot_sag_mm=sag(on, g['foot']), rail_mpa=down / 2.0 * g['nut'][0] / 2.0 / z,
                cross_e_needed_mpa=(front / 2.0) * a * (3 * span ** 2 - 4 * a ** 2) / (24 * i * 0.3), z_mm3=z)


def cut_list(d):
    """-> [(length, how many, names of the kinds)] bars to saw or print"""
    out = {}
    for p in d['parts']:
        if p['bar']:
            out.setdefault(round(p['length'], 2), []).append(p['name'].split(',')[0].rstrip('0123456789 '))
    return [(l, len(n), sorted(set(n))) for l, n in sorted(out.items(), reverse=True)]


def joints(d):
    """screws: an end screw at each end of a rail and at the foot of each post; slot nuts: one for each strip at every post, two at every cross bar, two under each drawer"""
    g = d['given']
    nc, nd = int(g['columns']), int(g['drawers'])
    rails, posts, strips = 2 * nc * nd, 2 * (nc + 1), 2 * (nd + 1)
    return dict(end_screws=2 * rails + posts, slot_nuts=strips * ((nc + 1) + 2 * nc) + 2 * nc * nd)
