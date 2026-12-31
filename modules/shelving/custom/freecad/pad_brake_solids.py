"""
@module shelving.custom.freecad.pad_brake_solids

The caliper, disc and lever of pad_brake as solids, from sizes.json (order, size), run by FreeCAD's python in the CAD container: pad_brake_solids.py <folder>. Frame: z the disc's axis, 0 in its middle plane; y out from the
axis to the caliper; mm. Writes a STEP of each and checks.json: one valid solid each, the disc free between pads and caliper, weights.
"""
import json
import sys

import FreeCAD as App
import Part

V = App.Vector


def cyl(r, h, at, way=(0, 0, 1)):
    return Part.makeCylinder(r, h, V(*at), V(*way))


def box(x, y, z):
    return Part.makeBox(x[1] - x[0], y[1] - y[0], z[1] - z[0], V(x[0], y[0], z[0]))


def main(folder):
    d = json.load(open(folder + '/sizes.json'))
    o, s = d['order'], d['size']
    w, half, gap = o['wide_mm'] / 2.0, s['block_mm'][2] / 2.0, s['slot_mm'] / 2.0
    y0, y1 = s['inner_mm'], s['outer_mm'] + o['bridge_mm']
    cal = box((-w, w), (y0, y1), (-half, half)).cut(box((-w - 1, w + 1), (y0 - 1, s['outer_mm']), (-gap, gap)))
    roots = [e for e in cal.Edges if abs(e.BoundBox.YMin - s['outer_mm']) < 1e-6 and abs(e.BoundBox.YMax - s['outer_mm']) < 1e-6 and e.BoundBox.XLength > 2 * w - 1]
    cal = cal.makeFillet(3.0, roots)
    for x in (-22.0, 22.0):                                          # the slide pins, 8 mm, through the bridge along the disc's axis
        cal = cal.cut(cyl(4.05, 2 * half + 2, (x, s['outer_mm'] + o['bridge_mm'] / 2.0, -half - 1)))
    for x in (-14.0, 14.0):                                          # two 3 mm pins that hold each pad's backing against the disc's pull
        cal = cal.cut(cyl(1.55, 2 * half + 2, (x, o['r_mm'], -half - 1)))
    cal = cal.cut(cyl(5.1, half + 1, (0, o['r_mm'], 0)))             # the nut's body in the upper arm only
    disc = cyl(o['disc_mm'] / 2.0, o['disc_thick_mm'], (0, 0, -o['disc_thick_mm'] / 2.0)).cut(cyl(15.0, 20, (0, 0, -10)))
    for x, y in ((22.5, 0), (0, 22.5), (-22.5, 0), (0, -22.5)):
        disc = disc.cut(cyl(2.75, 20, (x, y, -10)))
    a, r, t = o['pad_mm']
    pads = [box((-a / 2, a / 2), (o['r_mm'] - r / 2, o['r_mm'] + r / 2), z) for z in ((gap - t, gap), (-gap, -gap + t))]
    long_ = o['lever_mm']
    lever = box((0, long_), (-6, 6), (0, 6)).fuse(cyl(9.0, 6, (0, 0, 0))).fuse(cyl(6.0, 6, (long_, 0, 0))).cut(cyl(4.0, 8, (0, 0, -1))).cut(cyl(2.25, 8, (long_, 0, -1)))
    lever = lever.cut(box((-12, 0), (-1, 1), (-1, 7))).cut(cyl(1.7, 30, (-6.5, -15, 3), (0, 1, 0)))      # slit and an M3 across it: it grips the screw's end
    lever = lever.removeSplitter()
    parts = dict(caliper=cal, disc=disc, lever=lever)
    for n, p in parts.items():
        p.exportStep('%s/%s.step' % (folder, n))
    out = dict(solids={n: p.isValid() and len(p.Solids) == 1 for n, p in parts.items()}, fillets=len(roots), kg=dict(caliper=cal.Volume * 2680e-9, disc=disc.Volume * 7850e-9, lever=lever.Volume * 2680e-9), disc_in_caliper_mm3=cal.common(disc).Volume,
               disc_in_pads_mm3=sum(p.common(disc).Volume for p in pads), pads_in_caliper_mm3=sum(p.common(cal).Volume for p in pads), air_pads_mm=min(p.distToShape(disc)[0] for p in pads), air_caliper_mm=cal.distToShape(disc)[0],
               bridge_wall_mm=(o['bridge_mm'] - 8.1) / 2.0)
    json.dump(out, open(folder + '/checks.json', 'w'), indent=1)
    print(out)


main(sys.argv[1])
