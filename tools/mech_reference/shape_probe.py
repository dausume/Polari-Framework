"""FreeCAD-side probe for size-family proofing: per chosen solid, bbox, volume, area, centre of mass,
cross-section areas at 9 evenly spaced stations along each axis, and full-cylinder centres.

  PROBE_JSON='[{"path": "...FCStd", "label": "casterBracket"}, ...]' PROBE_OUT=out.json freecadcmd shape_probe.py
label '' = the largest solid in the file.
"""
import json
import math
import os

import FreeCAD as App
import Part

jobs = json.loads(os.environ['PROBE_JSON'])
out = []
for job in jobs:
    doc = App.openDocument(job['path'])
    cands = [(o.Label, s) for o in doc.Objects if o.TypeId == 'Part::Feature' and not o.Shape.isNull()
             for s in o.Shape.Solids]
    if job.get('label'):
        cands = [c for c in cands if c[0] == job['label']]
    label, s = max(cands, key=lambda c: c[1].Volume)
    s = s.copy()
    bb = s.BoundBox
    s.translate(App.Vector(-bb.XMin, -bb.YMin, -bb.ZMin))           # put the bbox corner at the origin
    bb = s.BoundBox
    lens = [bb.XLength, bb.YLength, bb.ZLength]
    sections = {}
    for ax, n in zip('xyz', [App.Vector(1, 0, 0), App.Vector(0, 1, 0), App.Vector(0, 0, 1)]):
        L = lens['xyz'.index(ax)]
        row = []
        for k in range(1, 10):
            d = L * k / 10
            try:
                wires = s.slice(n, d)
                faces = Part.Face(Part.Shape(wires), 'Part::FaceMakerBullseye') if wires else None
                row.append(round(faces.Area, 2) if faces else 0.0)
            except Exception:                                      # noqa: BLE001
                row.append(None)
        sections[ax] = row
    holes = []
    for f in s.Faces:
        srf = f.Surface
        if type(srf).__name__ != 'Cylinder' or srf.Radius > 200:
            continue
        u0, u1, v0, v1 = f.ParameterRange
        if abs(u1 - u0) < math.pi * 0.9:
            continue
        mid = f.valueAt((u0 + u1) / 2, (v0 + v1) / 2)
        a = srf.Axis
        on_axis = srf.Center.add(App.Vector(a).multiply(mid.sub(srf.Center).dot(a)))
        probe = mid.add(on_axis.sub(mid).normalize().multiply(min(0.05, srf.Radius * 0.1)))
        c = srf.Center
        holes.append(dict(kind='peg' if s.isInside(probe, 1e-6, False) else 'bore', d=round(2 * srf.Radius, 2),
                          axis=[round(abs(a.x), 2), round(abs(a.y), 2), round(abs(a.z), 2)],
                          centre=[round(c.x, 2), round(c.y, 2), round(c.z, 2)], len=round(abs(v1 - v0), 2)))
    cm = s.CenterOfMass
    out.append(dict(path=job['path'], label=label, faces=len(s.Faces), volume=round(s.Volume, 1),
                    area=round(s.Area, 1), bbox=[round(v, 2) for v in lens],
                    com=[round(cm.x, 2), round(cm.y, 2), round(cm.z, 2)], sections=sections, holes=holes))
    App.closeDocument(doc.Name)
json.dump(out, open(os.environ['PROBE_OUT'], 'w'), indent=1)
print('SHAPE_PROBE', len(out))
