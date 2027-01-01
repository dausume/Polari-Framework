"""
@module shelving.custom.freecad.forearm_solids

Plan A's forearm as solids, from sizes.json (forearm: a row of arm_brackets.forearm, forearm_order, crank_x_mm), run by FreeCAD's python in the CAD container beside upper_arm_solids.py and arm_bracket_solids.py: forearm_solids.py
<folder>. Frame as there, arm straight. STEP of each part; checks_forearm.json: valid single solids, none in another, clear of joint 6's drive, every screw's way open, and the forearm with that drive bent 0 to 140 degrees past
the whole upper arm and joint 4's drive.
"""
import json
import math
import sys

import FreeCAD  # noqa: F401 - before Part, or it crashes
import Part
from arm_bracket_solids import V, cyl
from upper_arm_solids import EY, EZ, X, bar, parts, prism


def main(folder):
    d = json.load(open(folder + '/sizes.json'))
    q, o = d['forearm'], d['forearm_order']
    e, s, w = o['elbow_mm'], o['six_mm'], o['wrist_mm']
    half, t = o['wide_mm'] / 2.0, q['plate_mm']
    x0, x1 = o['root_x_mm']
    u1 = [(s[i] - e[i]) / q['first_mm'] for i in (0, 1)]
    u2 = [(w[i] - s[i]) / q['second_mm'] for i in (0, 1)]
    at = lambda p, u, a, b: (p[0] + u[0] * a - u[1] * b, p[1] + u[1] * a + u[0] * b)          # a along the bar, b across
    slab = lambda p, u, a0, a1, h, xa, xb: prism([at(p, u, a0, -h), at(p, u, a1, -h), at(p, u, a1, h), at(p, u, a0, h)], xa, xb)
    p = {}
    root = cyl(o['root_r_mm'], x1 - x0, (x0, *e), X).fuse(slab(e, u1, 0.0, q['lap_mm'][1], half, x1 - 15.0, x1)).removeSplitter()          # the lap needs 15 of the 39 only
    root = root.cut(cyl(9.0, x1 + 5.0, (-5.0, *e), X))                 # the journal, a steel pin of 18, pressed in from the right AFTER the screws
    ways, zero = [], 0.0
    for i in range(6):
        c = at(e, (1.0, 0.0), 13.5 * math.cos(math.radians(30 + 60 * i)), 13.5 * math.sin(math.radians(30 + 60 * i)))
        root = root.cut(cyl(2.15, 60, (-30, *c), X)).cut(cyl(3.75, 60, (x0 + 7.5, *c), X))        # M4, head and key from the right
        ways.append(cyl(3.6, x1 - x0 - 7.6, (x0 + 7.6, *c), X))
    for i in range(3):
        c = at(e, (1.0, 0.0), 13.5 * math.cos(math.radians(120 * i)), 13.5 * math.sin(math.radians(120 * i)))
        root = root.cut(cyl(2.5, 10.0, (x0, *c), X))
    pl = bar(at(e, u1, 25.0, 0), s, half, x1, x1 + t).fuse(cyl(60.0, t, (x1, *s), X)).fuse(bar(s, w, half, x1, x1 + t)).removeSplitter()
    pl = pl.cut(cyl(o['plate_from_mm'] - 1.0, 40, (10, *e), X)).cut(cyl(45.0, 40, (10, *s), X)).cut(cyl(10.0, 40, (10, *w), X))
    mid = sum(q['lap_mm']) / 2.0
    for a in (-1, 1):
        for b in (-1, 1):
            c = at(e, u1, mid + a * q['lap_at_mm'][0], b * q['lap_at_mm'][1])
            pl, root = pl.cut(cyl(2.75, 40, (10, *c), X)), root.cut(cyl(2.1, 15, (x1 - 15.0, *c), X))
    for i in range(4):                                                  # the drive's rods, turned so that two of them stand across the bars
        a = math.atan2(u2[1], u2[0]) + math.radians(45 + 90 * i)
        pl = pl.cut(cyl(3.3, 40, (10, s[0] + 53.5 * math.cos(a), s[1] + 53.5 * math.sin(a)), X))
    b0 = q['bridge_mm'][0]
    f0, f1 = o['fork_mm']
    bridge = slab(s, u2, b0, b0 + 20.0, half, f0, f1)
    bridge = bridge.cut(slab(s, u2, b0 - 1.0, b0 + 21.0, 8.0, f0 + 5.0, f1 - 5.0))                # lighter: a window between its two screws
    left = slab(s, u2, b0, q['second_mm'], half, f0 - o['cheek_mm'], f0).fuse(cyl(half, o['cheek_mm'], (f0 - o['cheek_mm'], *w), X)).removeSplitter().cut(cyl(10.0, 40, (-45, *w), X))
    for b in (-13.0, 13.0):
        c = at(s, u2, b0 + 10.0, b)
        pl, left, bridge = pl.cut(cyl(2.75, 40, (10, *c), X)), left.cut(cyl(2.75, 40, (-45, *c), X)), bridge.cut(cyl(2.1, 60, (-25, *c), X))
    # the wrist's stop: a pin in the block runs in an arc of 50 degrees each way through the left cheek, on the side away from the bridge
    away, step = math.atan2(u2[1], u2[0]), math.radians(2.5)
    for i in range(-20, 21):
        left = left.cut(cyl(3.1, 40, (-45, w[0] + 16.0 * math.cos(away + i * step), w[1] + 16.0 * math.sin(away + i * step)), X))
    # lighter: past the bridge the plate is past_mm thick but round the bush; milled from its right side
    pl = pl.cut(slab(s, u2, b0 + 24.0, q['second_mm'] + 30.0, half + 1.0, x1 + o['past_mm'], x1 + t + 1.0).cut(cyl(15.0, 40, (10, *w), X)))
    p.update(root=root, plate=pl, bridge=bridge, left_cheek=left)
    for n, v in p.items():
        v.exportStep('%s/forearm_%s.step' % (folder, n))
    names = sorted(p)
    clash = {'%s/%s' % (a, b): round(p[a].common(p[b]).Volume, 3) for i, a in enumerate(names) for b in names[i + 1:]}
    six = cyl(58.5, 129.0, (-110, *s), X).fuse(cyl(28.5, d['crank_x_mm'] - 19.5, (19, *s), X))          # econ's drawn end: housing 57 across, to 0.5 behind the flange's face
    fore = Part.makeCompound(list(p.values()))
    house6 = cyl(28.5, d['crank_x_mm'] - 19.5, (19, *s), X)
    # wrist: block with the six M3 on 27 for the maker's hand on its rear face, shaft, two cranks, two rods
    wy, wz = w
    sy, sz = wy + 16.0 * math.cos(away), wz + 16.0 * math.sin(away)
    block = cyl(17.0, 37.0, (-19.0, *w), X).fuse(Part.makeBox(36.0, 36.0, 20.5, V(-18.0, wy - 18.0, wz))).fuse(cyl(5.0, 10.0, (-19.0, sy, sz), X)).removeSplitter()
    block = block.cut(cyl(8.0, 60, (-30, *w), X)).cut(cyl(11.5, 2, (0, wy, wz + 19.5), (0, 0, 1))).cut(cyl(2.5, 60, (0, wy - 30, wz), (0, 1, 0))).cut(cyl(3.0, 10.0, (-19.0, sy, sz), X))
    for i in range(6):
        block = block.cut(cyl(1.25, 9.0, (13.5 * math.cos(math.radians(60 * i)), wy + 13.5 * math.sin(math.radians(60 * i)), wz + 12.0), (0, 0, 1)))
    cx = d['crank_x_mm']                                              # joint 6's flange face: both cranks lie on it, the rods beside them
    stop, shaft = cyl(3.0, 21.0, (-30.0, sy, sz), X), cyl(8.0, cx + 38.0, (-30.0, *w), X).cut(cyl(4.0, 100.0, (-31.0, *w), X))

    def crank(c, hub, hole):
        k = cyl(hub, 8.0, (cx, *c), X).fuse(prism([at(c, u2, a, b) for a, b in ((-8, -36), (8, -36), (8, 36), (-8, 36))], cx, cx + 8.0))
        for b in (-36.0, 36.0):
            k = k.fuse(cyl(8.0, 8.0, (cx, *at(c, u2, 0, b)), X))
        k = k.removeSplitter()
        for b in (-36.0, 36.0):
            k = k.cut(cyl(3.0, 10, (cx - 1.0, *at(c, u2, 0, b)), X))
        return k.cut(cyl(hole, 10, (cx - 1.0, *c), X)) if hole else k
    crank_w = crank(w, 14.0, 8.0).cut(cyl(2.5, 40, (cx + 4.0, *at(w, u2, -20, 0)), (0.0, u2[0], u2[1])))          # a 5 mm pin across hub and shaft
    crank_6 = crank(s, 19.0, 0.0)
    ring27 = lambda n, off: [at(s, (1.0, 0.0), 13.5 * math.cos(math.radians(off + 360.0 * i / n)), 13.5 * math.sin(math.radians(off + 360.0 * i / n))) for i in range(n)]
    for c in ring27(6, 30.0):
        crank_6 = crank_6.cut(cyl(1.7, 10, (cx - 1.0, *c), X))
    for c in ring27(3, 0.0):
        crank_6 = crank_6.cut(cyl(2.5, 10, (cx - 1.0, *c), X))
    hand = dict(wrist_block=block, wrist_crank=crank_w, joint_6_crank=crank_6)
    heads = Part.makeCompound([cyl(3.0, 3.0, (cx + 8.0, *c), X) for c in ring27(6, 30.0)])

    def turned(v, c, a):
        z = v.copy()
        z.rotate(V(0, *c), V(1, 0, 0), float(a))
        return z
    turn = {}
    for a in range(-50, 51, 5):
        cw, c6, bl, st = turned(crank_w, w, a), turned(crank_6, s, a), turned(block, w, a), turned(stop, w, a)
        ang = math.radians(a)
        v2 = (u2[0] * math.cos(ang) - u2[1] * math.sin(ang), u2[0] * math.sin(ang) + u2[1] * math.cos(ang))
        rods = []
        for b in (-36.0, 36.0):
            p6, pw = at(s, v2, 0, b), at(w, v2, 0, b)
            rods.append(cyl(2.5, q['second_mm'], (cx + 12.0, *p6), (0.0, u2[0], u2[1])).fuse(cyl(7.0, 8.0, (cx + 8.0, *p6), X)).fuse(cyl(7.0, 8.0, (cx + 8.0, *pw), X)))
        pairs = (('rod to rod', rods[0], rods[1]), ('rods to the crank screws', Part.makeCompound(rods), turned(heads, s, a)), ('cranks to one another', cw, c6), ('block to bridge', bl, p['bridge']),
                 ('cranks to forearm and drive', Part.makeCompound([cw, c6]), Part.makeCompound([fore, house6])), ('block to cheeks', bl, Part.makeCompound([p['plate'], p['left_cheek']])), ('stop pin to its slot', st, p['left_cheek']))
        for n, one, two in pairs:
            gap = round(one.distToShape(two)[0], 2)
            if gap < turn.get(n, (1e9, 0))[0]:
                turn[n] = (gap, a)
    for n, v in hand.items():
        v.exportStep('%s/%s.step' % (folder, n))
    up = Part.makeCompound(list(parts(d).values()) + [cyl(43.5, 31.0, (-52, EY, EZ), X), cyl(58.5, 138.0, (-190.0, EY, EZ), X)])
    least = {}
    for n, v in (('forearm', fore), ('joint 6 drive', six)):
        for a in range(0, 141, 5):
            r = v.copy()
            r.rotate(V(0, EY, EZ), V(1, 0, 0), float(a))
            g = r.distToShape(up)[0]
            if g < least.get(n, (1e9, 0))[0]:
                least[n] = (round(g, 2), a)
    p.update(hand)
    out = dict(ok={n: v.isValid() and len(v.Solids) == 1 for n, v in p.items()}, kg={n: round(v.Volume * 2680e-9, 3) for n, v in p.items()}, shaft_steel_kg=round(shaft.Volume * 7850e-9, 3), wrist=turn, clash_mm3={k: v for k, v in clash.items() if v}, in_drive_mm3=round(fore.common(six).Volume, 3),
               screw_ways_mm3=round(sum(z.common(root).Volume for z in ways), 3), least_air=least)
    json.dump(out, open(folder + '/checks_forearm.json', 'w'), indent=1)
    print(json.dumps(out))


if __name__ == '__main__':
    main(sys.argv[1])
