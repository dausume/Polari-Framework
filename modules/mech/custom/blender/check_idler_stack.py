"""Portable FreeCAD measurement; never modifies frozen source documents."""
import json, hashlib, math
from pathlib import Path
import FreeCAD as App
ROOT=Path.home()/'collab'
OUT=ROOT/'chassis-20261118/econ-idler-review';OUT.mkdir(exist_ok=True)
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def measure(shape):
 b=shape.optimalBoundingBox(False,False)
 return {'solids':len(shape.Solids),'valid':shape.isValid(),'volume_mm3':shape.Volume,'bounds_mm':[b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax],'cylinder_radii_mm':sorted(set(round(f.Surface.Radius,9) for f in shape.Faces if type(f.Surface).__name__=='Cylinder'))}
p=ROOT/'voron-20261117/cad-extract/A_Idler_source.FCStd';d=App.openDocument(str(p));rows={}
for name in ['Part__Feature003','Part__Feature004','Part__Feature005','Part__Feature006','Part__Feature007','Part__Feature008']:
 o=d.getObject(name);s=o.Shape.copy();s.Placement=o.getGlobalPlacement();rows[name]=measure(s)
 rows[name]['cylindrical_face_axial_extents']=[{'radius_mm':f.Surface.Radius,'y_interval_mm':[f.optimalBoundingBox(False,False).YMin,f.optimalBoundingBox(False,False).YMax]} for f in s.Faces if type(f.Surface).__name__=='Cylinder']
App.closeDocument(d.Name)
q=ROOT/'chassis-20261118/precision-shim/shim-3x6x0.5.FCStd';d=App.openDocument(str(q));c=[o for o in d.Objects if hasattr(o,'Shape') and not o.Shape.isNull()];candidate=measure(c[-1].Shape);App.closeDocument(d.Name)
for name in ['Part__Feature005','Part__Feature008']:
 r=rows[name];assert r['solids']==1 and r['cylinder_radii_mm']==[1.6,3.5];assert abs(r['volume_mm3']-math.pi*(3.5**2-1.6**2)*.5)<1e-7
assert candidate['cylinder_radii_mm']==[1.5,3.0]
result={'passed':True,'engine':{'FreeCAD':App.Version(),'OCC':App.ConfigGet('OCC_VERSION')},'inputs':{str(p):digest(p),str(q):digest(q)},'source':rows,'candidate':candidate,'source_washer_dimensions_mm':{'ID':3.2,'OD':7,'thickness':.5},'candidate_dimensions_mm':{'ID':3,'OD':6,'thickness':.5},'equivalent':False,'middle_axial_gap_mm':rows['Part__Feature006']['bounds_mm'][1]-rows['Part__Feature003']['bounds_mm'][4],'scope':'Geometry measurement only; no collision, contact, preload or assembly certification.'}
(OUT/'NATIVE-MEASUREMENTS.json').write_text(json.dumps(result,indent=2)+'\n');print('IDLER_MEASUREMENT_PASS')
