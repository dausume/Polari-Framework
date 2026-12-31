"""
@module shelving.custom.freecad.rope_drum_solids

The rope drum and the pad brake's disc that is screwed on its rim, from sizes.json (drum: a row of rope_drum.size, order), run by FreeCAD's python in the CAD container: rope_drum_solids.py <folder>. z from the drive's flange
face outward; mm. STEP of each, and checks.json.
"""
import json
import math
import sys

import FreeCAD as App
import Part

V = App.Vector


def cyl(r, h, x, y, z, way=(0, 0, 1)):
    return Part.makeCylinder(r, h, V(x, y, z), V(*way))


def ring(n, r, off=0.0):
    return [(r * math.cos(math.radians(off + 360.0 * i / n)), r * math.sin(math.radians(off + 360.0 * i / n))) for i in range(n)]


def main(folder):
    d = json.load(open(folder + '/sizes.json'))
    q, rope = d['drum'], d['order']['rope_mm']
    top = q['long_mm']
    s = cyl(q['lip_mm'], 3.0, 0, 0, 0).fuse(cyl(q['body_mm'], top, 0, 0, 0)).removeSplitter()
    s = s.cut(cyl(q['inner_mm'], top, 0, 0, 8.0))
    for x, y in ring(6, 16.0, 30.0):                                  # the drive's M5 and pins, its zero mark at 0
        s = s.cut(cyl(2.75, 20, x, y, -1))
    for x, y in ring(3, 16.0):
        s = s.cut(cyl(3.0, 20, x, y, -1))
    for x, y in ring(6, q['rim_mm']):                                  # M4 threads, 12 deep, cored 3.3
        s = s.cut(cyl(1.65, 12, x, y, top - 12))
    s = s.cut(cyl(rope / 2.0 + 0.2, 60, 0, 0, 8.0 + rope, (math.cos(math.radians(45)), math.sin(math.radians(45)), 0)))      # the rope's end goes in here, a pressed sleeve or knot inside
    disc = cyl(70.0, 4.0, 0, 0, top).cut(cyl(q['inner_mm'], 6, 0, 0, top - 1))
    for x, y in ring(6, q['rim_mm']):
        disc = disc.cut(cyl(2.25, 6, x, y, top - 1))
    heads = [cyl(5.0, top, x, y, 8.01).common(s).Volume for x, y in ring(6, 16.0, 30.0)]
    for n, p in (('drum', s), ('disc', disc)):
        p.exportStep('%s/%s.step' % (folder, n))
    out = dict(drum_ok=s.isValid() and len(s.Solids) == 1, disc_ok=disc.isValid() and len(disc.Solids) == 1, drum_kg=s.Volume * 2680e-9, reckoned_kg=q['kg'], disc_kg=disc.Volume * 7850e-9, heads_in_metal_mm3=max(heads), drum_in_disc_mm3=s.common(disc).Volume,
               block_mm=[s.BoundBox.XLength, s.BoundBox.YLength, s.BoundBox.ZLength])
    json.dump(out, open(folder + '/checks.json', 'w'), indent=1)
    print(out)


main(sys.argv[1])
