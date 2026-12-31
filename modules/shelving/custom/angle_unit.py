"""
@module shelving.custom.angle_unit

The sample shelf from L-SHAPED BARS WITH PUNCHED HOLES (slotted angle), once in steel and once printed, from the same layout; only the wall differs, a printed one has to be thicker. The drawers are
the printed box of bar_unit, with lugs at its tail.

  POSTS   angles at the four corners, one leg in the side's plane, the other turned OUTWARD, for turned inward it would stand before the drawers. Between the columns flat punched strip.
  RAILS   an angle on each side of each drawer, bolted to the posts: the drawer slides on the lying leg. The FRONT BOLT does three things: it clamps rail and post, its head keeps the drawer's tail down,
          and it is the STOP: the lug's upturned end meets it when the drawer is right out. So the front bolts go in last, when the drawers are in.
  TIES    angles across in front and behind, low and high, their lying legs turned away from the drawers; feet of angle along the ground; four short cleats hold the middle strip to the ties.

  design(given) -> dict(parts, sizes); stands, solve_foot, demands(d, material), cut_list(d) as in bar_unit

Holes: obround `hole` wide and `slot` long along the bar every `pitch` (mech.custom.families.formed_steel's study pattern, NOT a maker's: check the bar bought). Only rail bolts are drawn.
Frame: x across, y from the drawers' front face (0) to the back, z up. mm, N, MPa, kg; pure. NOT here: slip of a bolted joint, which way an angle twists under load (its stiffness against twisting is given).
"""
import math

from shelving.custom import plywood_unit as W
from shelving.custom import printed_unit as P

#: a: leg; t: wall; head: of a bolt M5 (wide, high), the same room for its nut; back: how far the front posts stand behind the drawers' faces
FIRST = dict(columns=2, drawers=2, inside_w=82.4, inside_d=69, inside_h=44, a=25.0, t=1.5, hole=8.0, slot=16.0, pitch=25.0, bolt=5.0, head=(8.5, 5.0), clear=1.0, play=0.3, wall=2.4, floor=4.4, front=4.0, tail=32,
             tail_floor=6.0, up=6.0, back=7.0, over=2.0, foot=37)
#: the foot solve_foot finds, mm
FEET = {'metal': 37, 'printed': 47}
#: steel S235: nominal yield 235 MPa and 210 GPa are the grade's own (EN 10025-2, EN 1993-1-1). Printed wall: more than twice the steel's, still thin enough for the bolt in the middle of a leg to clear the lug
MATERIALS = {'metal': dict(ref='steel-s235', kg_m3=P.STEEL_KG_M3, e=210000.0, yield_mpa=235.0, t=1.5), 'printed': dict(ref='pla', kg_m3=P.PLA_KG_M3, e=None, yield_mpa=None, t=4.0)}


def section(g):
    """of one angle, cut through a hole in each leg: the weakest place. Straight legs, no bend radius."""
    a, t, hole = g['a'], g['t'], g['hole']
    cut = lambda lo, hi: [(lo, a / 2.0 - hole / 2.0), (a / 2.0 + hole / 2.0, hi)]
    # (height from, height to, width) of the lying leg at the bottom and the standing one, with their holes out
    parts = [(0.0, t, sum(y - x for x, y in cut(0.0, a)))] + [(x, y, t) for x, y in cut(t, a)]
    area = sum((y - x) * w for x, y, w in parts)
    c = sum((y - x) * w * (x + y) / 2.0 for x, y, w in parts) / area
    i = sum(w * (y - x) ** 3 / 12.0 + (y - x) * w * ((x + y) / 2.0 - c) ** 2 for x, y, w in parts)
    punched = hole * (g['slot'] - hole) + math.pi * hole ** 2 / 4.0
    return dict(net_mm2=area, i_mm4=i, z_mm3=i / max(c, a - c), mean_mm2=(2 * a - t) * t - 2 * punched * t / g['pitch'], strip_mm2=a * t - punched * t / g['pitch'], twist_mm4=(2 * a - t) * t ** 3 / 3.0)


def _u(g):
    return P.unit(**dict(P.FIRST, **{k: g[k] for k in ('columns', 'drawers', 'inside_w', 'inside_d', 'inside_h', 'tail', 'foot')}, drawer_wall=g['wall'], drawer_floor=g['floor'], drawer_front=g['front'],
                         rib_t=0, rib_h=0, rib_play=0, fin_t=0, fin_h=0, foot_lap=80, sole_at=(12, 40, 68)))


def design(given):
    if set(given) != set(FIRST):
        raise ValueError('angle_unit: state exactly %s' % ', '.join(FIRST))
    g = dict(given)
    a, t, (hd, hh) = float(g['a']), float(g['t']), g['head']
    bw, l, h = g['inside_w'] + 2 * g['wall'], g['inside_d'] + g['front'] + g['wall'], g['inside_h'] + g['floor']
    whole, gap = l + g['tail'], t + hh + g['clear']              # from a post's face to the drawer: rail, bolt head, air
    nc, nd = int(g['columns']), int(g['drawers'])
    yb = g['back'] + a / 2.0                                    # the front bolt, in the middle of the post's leg
    lug_y = yb + hd / 2.0 + l                                    # the lug's upturned end, drawer shut
    if lug_y + g['up'] > whole + 1e-9:
        raise ValueError('angle_unit: a tail of %.1f mm at least, or its lug has no upturned end' % (lug_y + g['up'] - l))
    lug_z = a / 2.0 - hd / 2.0 - g['play'] - t                    # how thick a lug may be, between the rail's leg and the bolt's head
    if lug_z < 3.0:
        raise ValueError('angle_unit: only %.1f mm left for the drawer\'s lug under the bolt' % lug_z)
    yr = whole + 1.0 + hd / 2.0                                   # the rear bolt, behind the shut drawer's lug
    depth = yr + a / 2.0 + g['back']
    levels = [2 * a + i * (t + h + g['over']) for i in range(nd)]
    top = levels[-1] + t + h + g['over']
    col = bw + 2 * gap + t
    parts = []

    def add(name, kind, bx, length=0.0):
        parts.append(dict(name=name, kind=kind, boxes=[tuple((float(min(q)), float(max(q))) for q in b) for b in bx], bar=kind in ('angle', 'strip'), length=float(length)))

    # ---- the side planes: faces x .. x + t of the posts' standing legs
    xs = [a - t + k * col for k in range(nc + 1)]
    ends = {'front': (g['back'], g['back'] + a, 1.0), 'rear': (depth - g['back'] - a, depth - g['back'], -1.0)}
    for k, x in enumerate(xs):
        for n, (y0, y1, s) in ends.items():
            edge = y0 if s > 0 else y1                            # the leg turned outward lies in the outer plane, against the ties
            if 0 < k < nc:
                add('middle strip %d, %s' % (k, n), 'strip', [((x, x + t), (y0, y1), (0, top + a))], top + a)
                for m, z in (('low', a), ('high', top)):
                    add('cleat %d, %s, %s' % (k, n, m), 'angle', [((x + t, x + 2 * t), (y0, y1), (z + t if m == 'low' else z, z + a if m == 'low' else z + a - t)),
                                                                  ((x + t, x + t + a), (edge, edge + s * t), (z + t if m == 'low' else z, z + a if m == 'low' else z + a - t))], a - t)
            else:
                far = x - (a - t) if k == 0 else x + a
                add('post %s, %s' % ('left' if k == 0 else 'right', n), 'angle', [((x, x + t), (y0, y1), (0, top + a)), ((far, x if k == 0 else x + t), (edge, edge + s * t), (0, top + a))], top + a)
        fx = x + t if k < nc else x - t                           # feet inside, under the drawers
        add('foot %d' % (k + 1), 'angle', [((fx, fx + t), (-g['foot'], depth), (0, a)), ((fx, fx + a) if k < nc else (fx + t - a, fx + t), (-g['foot'], depth), (0, t))], depth + g['foot'])
    width = xs[-1] + a
    for n, (y0, y1, s) in ends.items():
        e = y0 if s > 0 else y1
        for m, z, lying in (('low', a, a), ('high', top, top + a - t)):
            add('tie %s, %s' % (m, n), 'angle', [((0, width), (e - s * t, e), (z, z + a)), ((0, width), (e - s * a, e), (lying, lying + t))], width)
    # ---- rails, bolts, drawers
    for k in range(nc):
        for i, z in enumerate(levels):
            f0, f1 = xs[k] + t, xs[k + 1]                          # faces of the two side planes
            for n, f, s in (('left', f0, 1.0), ('right', f1, -1.0)):
                add('rail %d, column %d, %s' % (i + 1, k + 1, n), 'angle', [((f, f + s * t), (0, depth - g['back']), (z, z + a)), ((f, f + s * a), (0, depth - g['back']), (z, z + t))], depth - g['back'])
                for m, y in (('front', yb), ('rear', yr)):
                    c = z + a / 2.0
                    add('bolt %d, column %d, %s, %s' % (i + 1, k + 1, n, m), 'bolt', [((f + s * t, f + s * (t + hh)), (y - hd / 2.0, y + hd / 2.0), (c - hd / 2.0, c + hd / 2.0))])
            x0, z0, who = f0 + gap, z + t, 'drawer %d, column %d' % (i + 1, k + 1)
            bx = [((x0, x0 + bw), (0, l), (z0, z0 + g['floor'])), ((x0, x0 + bw), (0, g['front']), (z0, z0 + h)), ((x0, x0 + bw), (l - g['wall'], l), (z0, z0 + h)), ((x0, x0 + g['wall']), (0, whole), (z0, z0 + h)),
                  ((x0 + bw - g['wall'], x0 + bw), (0, whole), (z0, z0 + h)), ((x0, x0 + bw), (l, whole), (z0, z0 + g['tail_floor']))]
            for e, s in ((x0, -1.0), (x0 + bw, 1.0)):
                out = e + s * (hh + g['clear'] - g['play'])
                bx += [((e, out), (l, whole), (z0, z0 + lug_z)), ((e, out), (lug_y, lug_y + g['up']), (z0, z0 + a - 2 * t))]
            add(who, 'drawer', bx)
    return dict(given=g, u=_u(g), parts=parts, width=width, depth=depth, height=top + a, box_l=l, whole=whole, box=(bw, whole, h), levels=levels, lug=lug_z, yb=yb, yr=yr, gap=gap)


def _kg(d, p, m):
    g, s = d['given'], section(d['given'])
    vol = lambda q: math.prod(b - a for a, b in q)
    if p['bar']:
        return (s['mean_mm2'] if p['kind'] == 'angle' else s['strip_mm2']) * p['length'] * m['kg_m3'] * 1e-9
    if p['kind'] == 'drawer':
        bw, _, h = d['box']
        v = bw * d['box_l'] * g['floor'] + 2 * g['wall'] * (h - g['floor']) * d['box_l'] + (bw - 2 * g['wall']) * (h - g['floor']) * (g['front'] + g['wall']) + g['tail'] * (bw * g['tail_floor'] + 2 * g['wall'] * (h - g['tail_floor']))
        return (v + sum(vol(q) for q in p['boxes'][6:])) * P.PLA_KG_M3 * 1e-9
    return sum(vol(q) for q in p['boxes']) * P.STEEL_KG_M3 * 1e-9


def stands(d, material):
    """every full drawer right out; of the bolts only the rails' heads are weighed"""
    m, foot, have, total = MATERIALS[material], d['given']['foot'], 0.0, 0.0
    for p in d['parts']:
        k = _kg(d, p, m)
        y = d['whole'] / 2.0 - d['box_l'] if p['kind'] == 'drawer' else (min(q[1][0] for q in p['boxes']) + max(q[1][1] for q in p['boxes'])) / 2.0
        have += k * (y + foot)
        total += k
    return dict(margin=have / (d['given']['columns'] * d['given']['drawers'] * P.tipping(d['u'], 1)['need_kg_mm']), kg=total)


def solve_foot(given, want, material, longest_mm):
    for foot in range(1, int(longest_mm) + 1):
        if stands(design(dict(given, foot=foot)), material)['margin'] >= want:
            return foot
    return None


def demands(d, material):
    """one full drawer right out: the tail pushes up under the front bolts, the rails' front ends carry the rest. The rail in front of the post is a cantilever; its lying leg is one across."""
    g, m, load, s = d['given'], MATERIALS[material], P.loads(d['u']), section(d['given'])
    c = d['box_l'] - g['front'] - g['inside_d'] / 2.0
    down = load['contents_n'] * c / d['yb']
    front = down + load['contents_n'] + load['drawer_n']
    on = (load['contents_n'] * g['columns'] * g['drawers'] + 9.80665 * stands(d, material)['kg']) / (g['columns'] + 1)
    lever = d['gap'] - g['t'] + 1.0                            # from the standing leg to where the drawer's wall presses, 1 mm in
    spread = lever + 2.0                                      # 45 degrees to one side, at the very front
    lip = 6.0 * front / 2.0 * lever / (spread * g['t'] ** 2)
    reach = d['yb']                                           # the front edge to the bolt
    lug = 6.0 * down / 2.0 * g['head'][1] / (g['head'][0] * d['lug'] ** 2)
    return dict(front_n=front, bolt_up_n=down / 2.0, joint_n=front / 2.0 - down / 2.0, rail_mpa=front / 2.0 * reach / s['z_mm3'], lip_mpa=lip, foot_mpa=on * g['foot'] / s['z_mm3'], lug_mpa=lug,
                foot_sag_mm=None if m['e'] is None else on * g['foot'] ** 3 / (3 * m['e'] * s['i_mm4']))


def cut_list(d):
    out = {}
    for p in d['parts']:
        if p['bar']:
            out.setdefault((p['kind'], round(p['length'], 2)), []).append(p['name'].split(',')[0].rstrip('0123456789 '))
    return [(k, l, len(n), sorted(set(n))) for (k, l), n in sorted(out.items(), key=lambda x: -x[0][1])]
