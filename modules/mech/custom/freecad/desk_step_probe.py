"""@module mech.custom.freecad.desk_step_probe
Compare exported STEP solids to ManufacturingFinal solids in the saved desk.
CX035_DESK_MODEL selects the FCStd; STEP and STEP_CHECK.json are adjacent.
"""
import hashlib,json,os,sys
from pathlib import Path
from datetime import datetime,timezone
import FreeCAD as A
import Part,freecad
model=Path(os.environ.get('CX035_DESK_MODEL',str(Path(__file__).resolve().parent.parent/'reference/desk/desk-proto.FCStd')))
mods=Path(A.getUserAppDataDir())/'Mod'
freecad.__path__.append(str(mods/'Gridfinity/freecad'))
sys.path.insert(0,str(mods/'Fasteners'))
doc=A.openDocument(str(model));doc.recompute()
solids=[solid for obj in doc.Objects if 'ManufacturingFinal' in obj.PropertiesList and obj.ManufacturingFinal for solid in obj.Shape.Solids]
step=model.with_suffix('.step');shape=Part.Shape();shape.read(str(step));imported=shape.Solids
assert len(solids)==len(imported) and all(s.isValid() for s in imported)
a=sorted(s.Volume for s in solids);b=sorted(s.Volume for s in imported)
error=max(abs(x-y) for x,y in zip(a,b));assert error<1e-5,error
def bounds(s):
 b=s.optimalBoundingBox();return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]
def position_key(s):
 c=s.CenterOfMass;return tuple(round(v,3) for v in [c.x,c.y,c.z,s.Volume])
native_boxes=[bounds(s) for s in sorted(solids,key=position_key)]
step_boxes=[bounds(s) for s in sorted(imported,key=position_key)]
bbox_error=max(abs(x-y) for a,b in zip(native_boxes,step_boxes) for x,y in zip(a,b))
assert bbox_error<1e-5,bbox_error
report={'max_sorted_solid_bbox_error_mm':bbox_error,'bbox_tolerance_mm':1e-5,'bbox_tolerance_basis':'knob: numerical STEP round-trip tolerance, not physical fit tolerance','status':'match','native_solids':len(solids),'step_solids':len(imported),'native_volume_mm3':sum(a),'step_volume_mm3':sum(b),'max_sorted_solid_volume_error_mm3':error,'tolerance_mm3':1e-5,'engine_version':A.Version(),'date':datetime.now(timezone.utc).isoformat(),'model_sha256':hashlib.sha256(model.read_bytes()).hexdigest(),'step_sha256':hashlib.sha256(step.read_bytes()).hexdigest(),'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'scope':'Solid validity, count, per-solid volume and world-space bounding-box preservation; no semantic STEP identity or assembly-solver claim.'}
(model.parent/'STEP_CHECK.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
A.closeDocument(doc.Name);print('DESK_STEP_PASS',error)
