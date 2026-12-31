"""
@module shelving.custom.freecad.forearm_solids

Plan A's forearm as solids, from sizes.json (forearm: a row of arm_brackets.forearm, forearm_order), run by FreeCAD's python in the CAD container beside upper_arm_solids.py and arm_bracket_solids.py: forearm_solids.py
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
    root = cyl(o['root_r_mm'], x1 - x0, (x0, *e), X).fuse(slab(e, u1, 0.0, q['lap_mm'][1], half, x0, x1)).removeSplitter()
    root = root.cut(cyl(10.0, x1 + 5.0, (-5.0, *e), X))                # the journal, a steel pin of 20, pressed in from the right
    ways, zero = [], 0.0
    for i in range(6):
        c = at(e, (1.0, 0.0), 13.5 * math.cos(math.radians(30 + 60 * i)), 13.5 * math.sin(math.radians(30 + 60 * i)))
        root = root.cut(cyl(1.7, 60, (-30, *c), X)).cut(cyl(3.1, 60, (-12.0, *c), X))        # M3, head and key from the right
        ways.append(cyl(3.0, 30.9, (-11.9, *c), X))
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
    left = slab(s, u2, b0, q['second_mm'], half, f0 - o['cheek_mm'], f0).fuse(cyl(half, o['cheek_mm'], (f0 - o['cheek_mm'], *w), X)).removeSplitter().cut(cyl(10.0, 40, (-45, *w), X))
    for b in (-13.0, 13.0):
        c = at(s, u2, b0 + 10.0, b)
        pl, left, bridge = pl.cut(cyl(2.75, 40, (10, *c), X)), left.cut(cyl(2.75, 40, (-45, *c), X)), bridge.cut(cyl(2.1, 60, (-25, *c), X))
    p.update(root=root, plate=pl, bridge=bridge, left_cheek=left)
    for n, v in p.items():
        v.exportStep('%s/forearm_%s.step' % (folder, n))
    names = sorted(p)
    clash = {'%s/%s' % (a, b): round(p[a].common(p[b]).Volume, 3) for i, a in enumerate(names) for b in names[i + 1:]}
    six = cyl(58.5, 129.0, (-110, *s), X).fuse(cyl(43.5, 40.0, (19, *s), X))
    fore = Part.makeCompound(list(p.values()))
    up = Part.makeCompound(list(parts(d).values()) + [cyl(43.5, 31.0, (-52, EY, EZ), X), cyl(58.5, 138.0, (-190.0, EY, EZ), X)])
    least = {}
    for n, v in (('forearm', fore), ('joint 6 drive', six)):
        for a in range(0, 141, 5):
            r = v.copy()
            r.rotate(V(0, EY, EZ), V(1, 0, 0), float(a))
            g = r.distToShape(up)[0]
            if g < least.get(n, (1e9, 0))[0]:
                least[n] = (round(g, 2), a)
    out = dict(ok={n: v.isValid() and len(v.Solids) == 1 for n, v in p.items()}, kg={n: round(v.Volume * 2680e-9, 3) for n, v in p.items()}, clash_mm3={k: v for k, v in clash.items() if v}, in_drive_mm3=round(fore.common(six).Volume, 3),
               screw_ways_mm3=round(sum(z.common(root).Volume for z in ways), 3), least_air=least)
    json.dump(out, open(folder + '/checks_forearm.json', 'w'), indent=1)
    print(json.dumps(out))


if __name__ == '__main__':
    main(sys.argv[1])
