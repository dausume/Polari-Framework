"""Headless STEP/STL -> FreeCAD .FCStd conversion (run by FreeCAD's own python, not system python).

  STEP_IN=<file.step|.stl> FCSTD_OUT=<file.FCStd> ~/opt/freecad/bin/freecadcmd step_to_fcstd.py

STEP keeps the B-rep: each solid becomes a Part::Feature (assemblies keep their part names via ImportGui-free
Import.insert). STL becomes a Mesh::Feature plus a refined Part solid when the mesh is closed. Prints one JSON line
with object/solid counts, volume and bounding box so the caller can record it.
"""
import json
import os

import FreeCAD as App
import Part

src, out = os.environ['STEP_IN'], os.environ['FCSTD_OUT']
name = os.path.splitext(os.path.basename(out))[0].replace('-', '_').replace('.', '_')
doc = App.newDocument(name)
ext = src.lower().rsplit('.', 1)[-1]
if ext in ('step', 'stp'):
    import Import
    Import.insert(src, doc.Name)
elif ext == 'stl':
    import Mesh
    mesh = Mesh.Mesh(src)
    feat = doc.addObject('Mesh::Feature', 'Mesh')
    feat.Mesh = mesh
    if mesh.isSolid() and not mesh.hasNonManifolds():
        shape = Part.Shape()
        shape.makeShapeFromMesh(mesh.Topology, 0.05)
        solid = Part.makeSolid(Part.Shell(shape.Faces)).removeSplitter()
        doc.addObject('Part::Feature', 'Solid').Shape = solid
else:
    raise SystemExit('unsupported input: ' + src)
doc.recompute()
solids = [s for o in doc.Objects if hasattr(o, 'Shape') and not o.Shape.isNull() for s in o.Shape.Solids
          if o.TypeId == 'Part::Feature']
bb = None
for s in solids:
    bb = s.BoundBox if bb is None else bb.united(s.BoundBox)
doc.saveAs(out)
print('STEP_TO_FCSTD ' + json.dumps({
    'input': os.path.basename(src), 'output': out, 'objects': len(doc.Objects), 'solids': len(solids),
    'valid': all(s.isValid() for s in solids), 'volume_mm3': round(sum(s.Volume for s in solids), 3),
    'bbox_mm': [round(v, 3) for v in (bb.XLength, bb.YLength, bb.ZLength)] if bb else None,
    'freecad': '.'.join(App.Version()[:3])}))
