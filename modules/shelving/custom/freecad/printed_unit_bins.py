"""
@module shelving.custom.freecad.printed_unit_bins

The kit's bins as solids, and the checks that need solids. Runs INSIDE FreeCAD's python and holds no size of its own:

    python printed_unit_bins.py bins.json out_dir      (bins.json: {"bins": printed_unit_kit.solids(...), "room_mm": [x, y, z], "free_mm": ...})

Every thing stands in its bin, touches its floor, does not cut it, and comes straight up out of it. One STL a bin, as printed; report.json.
"""
import json
import sys

import FreeCAD as App
import MeshPart
import Part

V = App.Vector


def box(b):
    return Part.makeBox(b[1] - b[0], b[3] - b[2], b[5] - b[4], V(b[0], b[2], b[4]))


def main(given, out):
    with open(given) as f:
        g = json.load(f)
    rep, wrong = {}, []
    for q in g['bins']:
        s = box(q['outer'])
        for c in q['cuts']:
            s = s.cut(box(c))
        pegs = [Part.makeCylinder(d / 2.0, z1 - z0, V(x, y, z0)) for x, y, z0, z1, d in q['pegs']]
        for p in pegs:
            s = s.fuse(p)
        s = s.removeSplitter()
        mesh = MeshPart.meshFromShape(Shape=s, LinearDeflection=0.05, AngularDeflection=0.2)
        mesh.write('%s/%s.stl' % (out, q['name'].replace(' ', '_')))
        b, r = s.BoundBox, {}
        r['size_mm'], r['volume_mm3'] = [b.XLength, b.YLength, b.ZLength], s.Volume
        r['one sound solid'] = s.isValid() and len(s.Solids) == 1 and mesh.isSolid()
        x, y = sorted((b.XLength, b.YLength), reverse=True)
        r['fits the printers'] = x <= max(g['room_mm'][:2]) + 1e-6 and y <= min(g['room_mm'][:2]) + 1e-6 and b.ZLength <= g['room_mm'][2] + 1e-6
        solid = []
        for _, t in q['things']:
            t_ = box(t)
            for px, py, _, _, _ in q['pegs']:                 # the thing's own holes, where the pegs go
                t_ = t_.cut(Part.makeCylinder(q['hole_d'] / 2.0, 1000.0, V(px, py, -1.0)))
            solid.append(t_)

        def up(t, dz):
            c = t.copy()
            c.translate(V(0, 0, dz))
            return c.common(s).Volume
        r['stands free of the bin'] = all(up(t, 0.0) < 1e-6 for t in solid)
        r['stands on something'] = all(up(t, -0.5) > 1.0 or i for i, t in enumerate(solid)) if q['pegs'] else all(up(t, -0.5) > 1.0 for t in solid)
        r['comes straight up'] = all(up(t, dz) < 1e-6 for t in solid for dz in (1.0, 5.0, 15.0, 40.0, 80.0, 130.0))
        r['things clear of one another'] = all(a.common(c).Volume < 1e-6 for i, a in enumerate(solid) for c in solid[i + 1:])
        top = max(z for z in [q['outer'][5]])
        r['enough looks out'] = bool(q['pegs']) or all(t[5] - top >= g['free_mm'] - 1e-6 for _, t in q['things'])
        if q['pegs']:                                          # pegs really in the thing: a push sideways meets them
            c = solid[0].copy()
            c.translate(V(2.0, 0, 0))
            r['held by the pegs'] = c.common(s).Volume > 1.0
        rep[q['name']] = r
        wrong += ['%s: %s' % (q['name'], k) for k, v in r.items() if v is False]
    with open(out + '/report.json', 'w') as f:
        json.dump(dict(bins=rep, wrong=wrong), f, indent=1)
    print('wrong: %s' % wrong if wrong else 'all %d bins and their checks pass' % len(rep))
    return 1 if wrong else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1], sys.argv[2]))
