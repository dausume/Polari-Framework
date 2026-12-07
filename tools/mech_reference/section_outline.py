"""FreeCAD-side: outlines of plane sections of one solid, as polylines (for curve fitting).

  SEC_JSON='{"path": "...FCStd", "label": "", "cuts": [{"name": "r0", "normal": [0,1,0], "point": [0,0,0]}, ...],
            "origin": "bbox_min"|"bbox_center_xy"}' SEC_OUT=out.json freecadcmd section_outline.py
"""
import json
import os

import FreeCAD as App

job = json.loads(os.environ['SEC_JSON'])
doc = App.openDocument(job['path'])
cands = [(o.Label, s) for o in doc.Objects if o.TypeId == 'Part::Feature' and not o.Shape.isNull() for s in o.Shape.Solids]
if job.get('label'):
    cands = [c for c in cands if c[0] == job['label']]
label, s = max(cands, key=lambda c: c[1].Volume)
s = s.copy()
bb = s.BoundBox
if job.get('origin') == 'bbox_center_xy':
    s.translate(App.Vector(-(bb.XMin + bb.XMax) / 2, -(bb.YMin + bb.YMax) / 2, -bb.ZMin))
else:
    s.translate(App.Vector(-bb.XMin, -bb.YMin, -bb.ZMin))
bb = s.BoundBox
out = dict(label=label, bbox=[bb.XMin, bb.XMax, bb.YMin, bb.YMax, bb.ZMin, bb.ZMax], volume=s.Volume, cuts={})
for c in job['cuts']:
    n = App.Vector(*c['normal'])
    d = App.Vector(*c['point']).dot(n)
    polys = []
    for w in s.slice(n, d):
        pts = w.discretize(Distance=job.get("step", 0.1))
        polys.append([[round(p.x, 3), round(p.y, 3), round(p.z, 3)] for p in pts])
    out['cuts'][c['name']] = polys
json.dump(out, open(os.environ['SEC_OUT'], 'w'))
print('SECTION_OUTLINE', label, len(out['cuts']))
