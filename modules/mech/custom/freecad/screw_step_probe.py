"""@module mech.custom.freecad.screw_step_probe
Isolate native screw STEP transfer defects; never modify canonical fixtures.
CX035_SCREW_STEP_OUT selects an output directory. FreeCADCmd only.
"""
from pathlib import Path
from datetime import datetime,timezone
import json,os,hashlib
import FreeCAD as App, Part
source=Path(__file__).resolve();model=Path(os.environ.get('CX035_SCREW_STEP_INPUT',str(source.parents[1]/'reference/gui-step-prepared/mfx-1.FCStd')))
out=Path(os.environ['CX035_SCREW_STEP_OUT']);out.mkdir(parents=True,exist_ok=True)
doc=App.openDocument(str(model));doc.recompute()
local=doc.getObject('Screw').Shape.copy()
world=local.copy();world.Placement=doc.getObject('screw_1').Placement*world.Placement

def metrics(shape):
    errors=[]
    if not shape.isValid():
        try:shape.check()
        except Exception as exc:errors.append(str(exc))
    return {'valid':shape.isValid(),'volume_mm3':shape.Volume,'solids':len(shape.Solids),
            'faces':len(shape.Faces),'edges':len(shape.Edges),'errors':errors}
rows=[]
for name,shape in [('local',local),('world',world),('world-refined',world.removeSplitter())]:
    for precision in [None,1e-7,1e-5]:
        Part.setStaticValue('write.precision.mode',0 if precision is None else 1)
        if precision is not None:Part.setStaticValue('write.precision.val',precision)
        file=out/(name+'-'+str(precision)+'.step');shape.exportStep(str(file))
        imported=Part.Shape();imported.read(str(file))
        repairs=[]
        for tol in [1e-7,1e-6,1e-5]:
            fixed=imported.copy();rc=fixed.fix(tol,1e-7,tol)
            repairs.append({'tolerance_mm':tol,'fix_return':rc,'result':metrics(fixed),'volume_change_mm3':fixed.Volume-imported.Volume})
        rows.append({'name':name,'precision_mm':precision,'native':metrics(shape),'imported':metrics(imported),
                     'file':file.name,'sha256':hashlib.sha256(file.read_bytes()).hexdigest(),'repairs':repairs})
# Explicitly preserve and measure geometry when changing torus parameterization.
variants=[]
edge=doc.getObject('HeadEdge');screw=doc.getObject('Screw')
for lo,hi in [(-180,0),(0,180),(-90,90)]:
    edge.Angle1=lo;edge.Angle2=hi;doc.recompute()
    file=out/f'torus-{lo}-{hi}.step';screw.Shape.exportStep(str(file))
    imported=Part.Shape();imported.read(str(file))
    variants.append({'angles_deg':[lo,hi],'native':metrics(screw.Shape),'imported':metrics(imported),
                     'baseline_volume_mm3':local.Volume,
                     'symmetric_difference_mm3':screw.Shape.cut(local).Volume+local.cut(screw.Shape).Volume,
                     'import_volume_error_mm3':abs(imported.Volume-screw.Shape.Volume),
                     'file':file.name,'sha256':hashlib.sha256(file.read_bytes()).hexdigest()})
data={'engine_version':App.Version(),'date':datetime.now(timezone.utc).isoformat(),
      'script_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
      'input':str(model),'input_sha256':hashlib.sha256(model.read_bytes()).hexdigest(),'cases':rows,'torus_variants':variants}
(out/'REFERENCE.json').write_text(json.dumps(data,indent=2)+'\n')
App.closeDocument(doc.Name)
