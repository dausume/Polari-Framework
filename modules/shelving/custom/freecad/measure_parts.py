"""
@module shelving.custom.freecad.measure_parts

Outer size and volume of every STEP in a folder, for a parts list: measure_parts.py <folder>, FreeCAD's python in the CAD container. The size is that of the least box found by turning the piece in half degrees about each of
its three axes: flat pieces that lie askew in the machine (a forearm) are told as they lie on a table. -> parts_measured.json {name: dict(size_mm (longest first), cm3)}
"""
import glob
import json
import os
import sys

import FreeCAD as App
import Part

V = App.Vector


def least(s):
    best = None
    for axis in (V(1, 0, 0), V(0, 1, 0), V(0, 0, 1)):
        for coarse in range(0, 90, 3):
            t = s.copy()
            t.rotate(V(0, 0, 0), axis, float(coarse))
            b = t.optimalBoundingBox(False)
            v = b.XLength * b.YLength * b.ZLength
            if best is None or v < best[0] - 1e-6:
                best = (v, axis, coarse, b)
    for k in range(-6, 7):
        t = s.copy()
        t.rotate(V(0, 0, 0), best[1], best[2] + k * 0.5)
        b = t.optimalBoundingBox(False)
        v = b.XLength * b.YLength * b.ZLength
        if v < best[0] - 1e-6:
            best = (v, best[1], best[2] + k * 0.5, b)
    b = best[3]
    return sorted((round(b.XLength, 1), round(b.YLength, 1), round(b.ZLength, 1)), reverse=True)


out = {}
for f in sorted(glob.glob(sys.argv[1] + '/*.step')):
    s = Part.read(f)
    out[os.path.basename(f)[:-5]] = dict(size_mm=least(s), cm3=round(s.Volume / 1000.0, 2))
json.dump(out, open(sys.argv[1] + '/parts_measured.json', 'w'), indent=1)
print(json.dumps(out))
