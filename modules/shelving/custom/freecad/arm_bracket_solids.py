"""
@module shelving.custom.freecad.arm_bracket_solids

Plan A's shoulder piece and base plate as solids, from the sizes arm_brackets gives (sizes.json: arm, shoulder, plate), run by FreeCAD's python inside the CAD container: arm_bracket_solids.py <folder>. Writes a STEP of
each and checks.json: one solid each, valid, weight against the reckoned one, the shoulder clear of joint 2's drive and of the upper arm's plates at every 2 degrees of its swing, least distance told.
"""
import json
import math
import sys

import FreeCAD as App
import Part

V = App.Vector


def cyl(r, h, at, way):
    return Part.makeCylinder(r, h, V(*at), V(*way))


def box(b):
    (x0, x1), (y0, y1), (z0, z1) = b
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def ring_of(n, r, off=0.0):
    return [(r * math.cos(math.radians(off + i * 360.0 / n)), r * math.sin(math.radians(off + i * 360.0 / n))) for i in range(n)]


SCREWS = ring_of(6, 16.0, 30.0)


def shoulder(q):
    z0, z1 = q['z_mm']
    t, n, f = z1 - z0, q['neck_mm'] / 2.0, q['foot_high_mm'] / 2.0
    # ring and neck, the foot across at the end, a fillet of 3 where they meet (the cutter's), then all the holes
    s = cyl(60.0, t, (0, 0, z0), (0, 0, 1)).fuse(box(((30.0, 72.0), (-n, n), (z0, z1)))).fuse(box(((64.0, 72.0), (-n, n), (30.0 - f, 30.0 + f)))).removeSplitter()
    inner = [e for e in s.Edges if abs(e.BoundBox.XMin - 64.0) < 1e-6 and abs(e.BoundBox.XMax - 64.0) < 1e-6 and e.BoundBox.YLength > 2 * n - 1 and min(abs(e.BoundBox.ZMin - z0), abs(e.BoundBox.ZMin - z1)) < 1e-6]
    s = s.makeFillet(3.0, inner)
    s = s.cut(cyl(46.0, 80.0, (0, 0, -10), (0, 0, 1)))
    for x, y in ring_of(4, 53.5, 45.0):
        s = s.cut(cyl(3.3, 80.0, (x, y, -10), (0, 0, 1)))
    # the screws go in from the ring's side: a way for each head and its key, 10 wide, from the ring's hole to the foot. Turned so that no screw lies in the middle of the neck. Pins from the flange's side
    for y, z in SCREWS:
        s = s.cut(cyl(2.75, 20.0, (60.0, y, 30.0 + z), (1, 0, 0))).cut(cyl(5.0, 34.0, (30.0, y, 30.0 + z), (1, 0, 0)))
    for y, z in ring_of(3, 16.0, 0.0):
        s = s.cut(cyl(3.0, 8.0, (64.0, y, 30.0 + z), (1, 0, 0)))
    return s, len(inner)


def shoulder_two(q, w):
    """the same in two pieces: (ring, angle)"""
    z0, z1 = w['ring_z_mm']
    n, f = q['neck_mm'] / 2.0, q['foot_high_mm'] / 2.0
    ring = cyl(60.0, z1 - z0, (0, 0, z0), (0, 0, 1)).fuse(box(((30.0, 60.0), (-n, n), (z0, z1)))).removeSplitter().cut(cyl(46.0, 80.0, (0, 0, -10), (0, 0, 1)))
    for x, y in ring_of(4, 53.5, 45.0):
        ring = ring.cut(cyl(3.3, 80.0, (x, y, -10), (0, 0, 1)))
    foot = box(((47.0, 72.0), (-n, n), (30.0 - f, z0))).fuse(box(((60.0, 72.0), (-n, n), (30.0 - f, 30.0 + f)))).removeSplitter()
    for y, z in SCREWS:
        foot = foot.cut(cyl(2.75, 20.0, (55.0, y, 30.0 + z), (1, 0, 0))).cut(cyl(5.0, 35.5, (30.0, y, 30.0 + z), (1, 0, 0)))
        ring = ring.cut(cyl(5.0, 35.5, (30.0, y, 30.0 + z), (1, 0, 0)))
    for y, z in ring_of(3, 16.0, 0.0):
        foot = foot.cut(cyl(3.0, 8.0, (64.0, y, 30.0 + z), (1, 0, 0)))
    for y in w['bolts_y_mm']:
        for s in (-1, 1):
            foot = foot.cut(cyl(2.75, 60.0, (w['bolt_x_mm'], s * y, -5.0), (0, 0, 1)))
            ring = ring.cut(cyl(2.1, 60.0, (w['bolt_x_mm'], s * y, -5.0), (0, 0, 1)))            # M5 thread, cored 4.2
    return ring, foot


def plate(p):
    t = p['thick_mm']
    s = Part.makeBox(130.0, 130.0, t, V(-65, -65, 0)).cut(cyl(p['hole_mm'] / 2.0, 3 * t, (0, 0, -t), (0, 0, 1)))
    for x, y in p['rods'] + p['bolts']:
        s = s.cut(cyl(3.3, 3 * t, (x, y, -t), (0, 0, 1)))
    return s


def main(folder):
    d = json.load(open(folder + '/sizes.json'))
    sh, fillets = shoulder(d['shoulder'])
    pl = plate(d['plate'])
    ring, foot = shoulder_two(d['shoulder'], d['two'])
    heads, meet = None, 0.0
    for y in d['two']['bolts_y_mm']:
        for s in (-1, 1):
            h = cyl(4.25, 5.0, (d['two']['bolt_x_mm'], s * y, 30.0 - d['shoulder']['foot_high_mm'] / 2.0 - 5.0), (0, 0, 1))
            meet += 0.0 if heads is None else heads.common(h).Volume
            heads = h if heads is None else heads.fuse(h)
    for n, s in (('shoulder', sh), ('base_plate', pl), ('shoulder_ring', ring), ('shoulder_foot', foot)):
        s.exportStep('%s/%s.step' % (folder, n))
    drive = cyl(23.5, 8.0, (0, 0, 0), (0, 0, 1)).fuse(cyl(44.0, 28.5, (0, 0, 8.5), (0, 0, 1))).fuse(cyl(58.5, 193.0, (0, 0, 37), (0, 0, 1)))
    arm = None
    for b in d['arm']['solids'].values():
        arm = box(b) if arm is None else arm.fuse(box(b))
    both = Part.makeCompound([ring, foot, heads])
    two_least = 1e9
    least, worst, struck = 1e9, None, []
    for k in range(-95, 6):                                           # 2 degrees a step, 190 away from the post, 10 toward it
        a = arm.copy()
        a.rotate(V(0, 0, 0), V(0, 0, 1), 2.0 * k)
        gap = a.distToShape(sh)[0]
        two_least = min(two_least, a.distToShape(both)[0])
        if gap < least:
            least, worst = gap, 2 * k
        if gap < 1e-6 and a.common(sh).Volume > 1e-3:
            struck.append(2 * k)
    # can each screw be put in: head and key (10 wide) straight from inside the ring, before the drive is there
    ways = [cyl(4.9, 33.9, (30.0, y, 30.0 + z), (1, 0, 0)).common(sh).Volume for y, z in SCREWS]
    out = dict(screw_ways_mm3=ways, shoulder_ok=sh.isValid() and len(sh.Solids) == 1, plate_ok=pl.isValid() and len(pl.Solids) == 1, fillets=fillets, shoulder_kg=sh.Volume * 2680e-9, plate_kg=pl.Volume * 2680e-9, in_drive_mm3=sh.common(drive).Volume,
               arm_in_drive_mm3=arm.common(drive).Volume, least_air_mm=least, at_deg=worst, struck=struck, reckoned=dict(shoulder=d['shoulder']['kg'], plate=d['plate']['kg']))
    out['two'] = dict(ring_ok=ring.isValid() and len(ring.Solids) == 1, foot_ok=foot.isValid() and len(foot.Solids) == 1, kg=(ring.Volume + foot.Volume) * 2680e-9, in_each_other_mm3=ring.common(foot).Volume, in_drive_mm3=ring.common(drive).Volume + foot.common(drive).Volume,
                      heads_meet_mm3=meet, heads_in_drive_mm3=heads.common(drive).Volume, foot_from_drive_mm=foot.distToShape(drive)[0], arm_least_air_mm=two_least,
                      screw_ways_mm3=[cyl(4.9, 35.0, (30.0, y, 30.0 + z), (1, 0, 0)).common(both).Volume for y, z in SCREWS])
    json.dump(out, open(folder + '/checks.json', 'w'), indent=1)
    print(out)


if __name__ == '__main__':
    main(sys.argv[1])
