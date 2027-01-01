"""
@module shelving.custom.freecad.upper_arm_solids

Plan A's whole upper arm as solids, from sizes.json (arm, shoulder, two, plate, elbow, edges, forearm_order: arm_brackets), run by FreeCAD's python in the CAD container beside arm_bracket_solids.py: upper_arm_solids.py <folder>. Frame as there.
STEP of each part; checks_arm.json: valid single solids, none in another, the elbow bent 0 to 140 degrees with the bodies econ states for joint 4's and 6's drives (2026-12-31), and the arm with joint 4's drive swung 190 and 10
degrees about joint 2 past shoulder, base plate and drives: least air of each pair, and where.
"""
import json
import sys

import FreeCAD  # noqa: F401 - before Part, or it crashes
import Part
from arm_bracket_solids import V, box, cyl, plate, ring_of, shoulder_two

X = (1, 0, 0)
EY, EZ = -220.0, 30.0


def prism(points, x0, x1):
    """a flat plate square to x from its outline [(y, z)]"""
    w = Part.makePolygon([V(x0, y, z) for y, z in points] + [V(x0, *points[0])])
    return Part.Face(w).extrude(V(x1 - x0, 0, 0))


def bar(a, b, half, x0, x1):
    """a flat bar with round ends between two places (y, z)"""
    n = ((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5
    u, v = -(b[1] - a[1]) / n * half, (b[0] - a[0]) / n * half
    s = prism([(a[0] + u, a[1] + v), (b[0] + u, b[1] + v), (b[0] - u, b[1] - v), (a[0] - u, a[1] - v)], x0, x1)
    return s.fuse(cyl(half, x1 - x0, (x0, *a), X)).fuse(cyl(half, x1 - x0, (x0, *b), X)).removeSplitter()


def parts(d):
    e, back = d['elbow'], d['arm']['back_mm']
    p = {}
    b = box(((-40.0, 41.0), (-180.0, 30.0), (-back, 0.0)))
    cover = box(((-40.0, 41.0), (-180.0, 30.0), (-25.0, -23.0))).fuse(box(((-40.0, -38.0), (-180.0, 30.0), (-25.0, -12.0)))).fuse(box(((39.0, 41.0), (-180.0, 30.0), (-25.0, -12.0)))).removeSplitter()      # bent of one sheet, its flanges inside
    for x, y in ring_of(6, 16.0, 30.0):                               # joint 2's flange: screws, and their heads and key through the cover
        b, cover = b.cut(cyl(2.75, 40, (x, y, -30), (0, 0, 1))), cover.cut(cyl(5.0, 10, (x, y, -30), (0, 0, 1)))
    for x, y in ring_of(3, 16.0):
        b = b.cut(cyl(3.0, 40, (x, y, -30), (0, 0, 1)))
    # lighter: the back 3 mm thick but for 9 mm along its edges and round the flange, milled from the drive's side of the box's inside
    b = b.cut(box(((-31.0, 32.0), (-171.0, 21.0), (-back, -3.0))).cut(cyl(29.0, 40, (0, 0, -30), (0, 0, 1))))
    left = prism([(30, -25), (30, 0), (-50, 0), (-50, 65), (-168, 65), (-168, 0), (-180, 0), (-180, -25)], -44.0, -40.0)
    right = prism([(30, -25), (30, 0), (-50, 0), (-50, 65), (-245, 65), (-245, 0), (-180, 0), (-180, -25)], 41.0, 44.0)
    holder = cyl(60.0, 8.0, (-52.0, EY, EZ), X).fuse(prism([(-108, 0), (-108, 65), (-168, 65), (EY + 20, EZ + 56), (EY + 20, EZ - 56), (-168, 0)], -52.0, -44.0)).removeSplitter().cut(cyl(45.0, 20, (-60, EY, EZ), X))
    for a, c in ring_of(4, 53.5, 45.0):
        holder = holder.cut(cyl(2.5, 20, (-60, EY + a, EZ + c), X))                # threaded M6: the drive's rods screw into it. A nut on the lower front one would stand in the left and back plates
    holder = holder.cut(cyl(4.5, 20, (-60, -171.0, -4.0), X))                       # room for the head of the last screw along the back's edge, which lies under it
    # holder 5 mm thick but round its screws and rods: 3 mm milled from its right side
    pocket = cyl(57.0, 3.0, (-47.0, EY, EZ), X).fuse(prism([(-125, 17), (-125, 48), (-160, 48), (EY + 20, EZ + 40), (EY + 20, EZ - 40), (-160, 17)], -47.0, -44.0)).cut(cyl(48.0, 9, (-50, EY, EZ), X))
    for a, c in ring_of(4, 53.5, 45.0):
        pocket = pocket.cut(cyl(7.0, 9, (-50, EY + a, EZ + c), X))
    for y, z in e['screws']:
        pocket = pocket.cut(cyl(7.0, 9, (-50, y, z), X))
    holder = holder.cut(pocket)
    right = right.cut(cyl(22.0, 9, (38, -85.0, 33.0), X)).cut(cyl(22.0, 9, (38, -145.0, 33.0), X))
    left = left.cut(cyl(18.0, 9, (-46, -78.0, 33.0), X))
    for y, z in e['screws']:
        left, holder = left.cut(cyl(2.25, 20, (-55, y, z), X)), holder.cut(cyl(1.65, 20, (-60, y, z), X))
    # round, for the forearm widens to x 27 only 30 mm from the axis and sweeps round it
    block = cyl(27.5, 20.0, (21.0, EY, EZ), X).cut(cyl(12.0, 40, (10, EY, EZ), X))
    right = right.cut(cyl(9.5, 20, (35, EY, EZ), X))
    for y, z in ring_of(4, 20.5, 45.0):
        block, right = block.cut(cyl(1.65, 40, (28, EY + y, EZ + z), X)), right.cut(cyl(2.25, 20, (35, EY + y, EZ + z), X))
    for q in d['edges']['places_mm']:                                # M4 along the edges: threads in the back's edges, rivet nuts of 6 in the cover's flanges
        y = 30.0 - q
        for x, side in ((-41.0, 'l'), (32.0, 'r')):
            b, cover = b.cut(cyl(1.65, 10.0 if side == 'r' else 11.0, (x, y, -4.0), X)), cover.cut(cyl(3.0, 10.0, (x, y, -19.0), X))
        for z in (-4.0, -19.0):
            left, right = left.cut(cyl(2.25, 9, (-46, y, z), X)), right.cut(cyl(2.25, 9, (38, y, z), X))
    p.update(back=b, cover=cover, left=left, right=right, holder=holder, block=block)
    return p


def main(folder):
    d = json.load(open(folder + '/sizes.json'))
    p = parts(d)
    for n, s in p.items():
        s.exportStep('%s/upper_arm_%s.step' % (folder, n))
    names = sorted(p)
    clash = {'%s/%s' % (a, b): p[a].common(p[b]).Volume for i, a in enumerate(names) for b in names[i + 1:]}
    clash = {k: round(v, 3) for k, v in clash.items() if v > 1e-3}
    arm = Part.makeCompound(list(p.values()))
    house4 = cyl(37.5, 25.5, (-52, EY, EZ), X)
    body4 = cyl(58.5, 130.0, (-190.0, EY, EZ), X).fuse(cyl(58.5, 8.0, (-60.0, EY, EZ), X))
    fixed = Part.makeCompound([arm, house4, body4])
    # the forearm as an envelope: a boss on the axis, a bar leaning back to joint 6's drive, and on to the wrist. Straight down it would strike the foot of the box from 100 degrees on: that corner lies 126 degrees round
    fo = d['forearm_order']
    lean = dict(half_mm=fo['wide_mm'] / 2.0, six=fo['six_mm'], wrist=fo['wrist_mm'])
    root = cyl(22.0, 37.0, (-18.0, EY, EZ), X).fuse(bar((EY, EZ), lean['six'], lean['half_mm'], -19.0, 19.0)).fuse(bar(lean['six'], lean['wrist'], lean['half_mm'], -30.0, 31.0))
    six = {'forearm root': root, 'joint 6 drive': cyl(58.5, 129.0, (-110, -320, 100), X), 'joint 6 housing': cyl(28.5, 33.5, (19, -320, 100), X), 'joint 6 crank': cyl(45.0, 20.0, (53, -320, 100), X)}
    bend = {}
    for n, s in six.items():
        for a in range(0, 141, 5):
            q = s.copy()
            q.rotate(V(0, EY, EZ), V(1, 0, 0), float(a))
            for m, f in (('arm', arm), ('housing 4', house4), ('drive 4', body4)):
                g = f.distToShape(q)[0]
                if g < bend.get((n, m), (1e9, 0))[0]:
                    bend[n, m] = (g, a)
    ring, foot = shoulder_two(d['shoulder'], d['two'])
    base = plate(d['plate'])
    base.rotate(V(0, 0, 0), V(0, 1, 0), 90.0)
    base.translate(V(108.0, 0, 30))                                   # on the front of the drive's plate, 46 behind its flange's face at x 72
    still = {'shoulder': Part.makeCompound([ring, foot]), 'base plate': base, 'joint 1 housing': cyl(41.0, 37.5, (80.5, 0, 30), X), 'joint 1 drive': cyl(58.5, 200.0, (118.0, 0, 30), X), 'joint 2 drive': cyl(58.5, 193.0, (0, 0, 37), (0, 0, 1)).fuse(cyl(44.0, 28.5, (0, 0, 8.5), (0, 0, 1)))}
    swing = {}
    for a in range(-190, 11, 5):
        q = fixed.copy()
        q.rotate(V(0, 0, 0), V(0, 0, 1), float(a))
        for m, f in still.items():
            g = q.distToShape(f)[0]
            if g < swing.get(m, (1e9, 0))[0]:
                swing[m] = (g, a)
    out = dict(ok={n: s.isValid() and len(s.Solids) == 1 for n, s in p.items()}, kg={n: round(s.Volume * 2680e-9, 3) for n, s in p.items()}, clash_mm3=clash, bend={'%s / %s' % k: [round(v[0], 2), v[1]] for k, v in bend.items()},
               swing={k: [round(v[0], 2), v[1]] for k, v in swing.items()}, own_drive4=round(arm.common(Part.makeCompound([house4, body4])).Volume, 3))
    json.dump(out, open(folder + '/checks_arm.json', 'w'), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main(sys.argv[1])
