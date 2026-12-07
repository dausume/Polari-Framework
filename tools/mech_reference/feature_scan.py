"""FreeCAD-side scan of .FCStd files: per solid, bounding box, volume and every cylindrical face classified as a
BORE (material outside the axis) or a PEG/boss (material on the axis), with diameter and length.

  SCAN_LIST=<file listing .FCStd paths, one per line> SCAN_OUT=<out.json> freecadcmd feature_scan.py
"""
import json
import math
import os

import FreeCAD as App

paths = [l.strip() for l in open(os.environ['SCAN_LIST']) if l.strip()]
result = {}
for path in paths:
    entry = {'solids': [], 'error': None}
    try:
        doc = App.openDocument(path)
        for obj in doc.Objects:
            if obj.TypeId != 'Part::Feature' or obj.Shape.isNull():
                continue
            for i, solid in enumerate(obj.Shape.Solids):
                cyl = {}
                for face in solid.Faces:
                    s = face.Surface
                    if type(s).__name__ != 'Cylinder' or s.Radius > 200:
                        continue
                    u0, u1, v0, v1 = face.ParameterRange
                    sweep = abs(u1 - u0)
                    if sweep < math.pi * 0.9:                       # fillets / partial arcs are not mating features
                        continue
                    mid = face.valueAt((u0 + u1) / 2, (v0 + v1) / 2)
                    axis = s.Axis
                    # step a hair from the face toward the axis: material there -> outer face of a peg/boss/ring;
                    # empty -> the face lines a bore (works for rings, whose axis point is empty either way)
                    rel = mid.sub(s.Center)
                    on_axis = s.Center.add(App.Vector(axis).multiply(rel.dot(axis)))
                    inward = on_axis.sub(mid)
                    probe = mid.add(inward.normalize().multiply(min(0.05, s.Radius * 0.1)))
                    inside = solid.isInside(probe, 1e-6, False)
                    kind = 'peg' if inside else 'bore'
                    d = round(2 * s.Radius, 2)
                    length = round(abs(v1 - v0), 2)
                    key = (kind, d)
                    c = cyl.setdefault(key, {'kind': kind, 'd_mm': d, 'count': 0, 'max_len_mm': 0,
                                             'axis': [round(abs(axis.x), 2), round(abs(axis.y), 2),
                                                      round(abs(axis.z), 2)]})
                    c['count'] += 1
                    c['max_len_mm'] = max(c['max_len_mm'], length)
                bb = solid.BoundBox
                entry['solids'].append({'object': obj.Label, 'index': i, 'volume_mm3': round(solid.Volume, 1),
                                        'bbox_mm': [round(bb.XLength, 2), round(bb.YLength, 2), round(bb.ZLength, 2)],
                                        'cylinders': sorted(cyl.values(), key=lambda c: (c['kind'], c['d_mm']))})
        App.closeDocument(doc.Name)
    except Exception as exc:                                     # noqa: BLE001
        entry['error'] = repr(exc)
    result[path] = entry
json.dump(result, open(os.environ['SCAN_OUT'], 'w'), indent=1)
print('FEATURE_SCAN', len(result))
