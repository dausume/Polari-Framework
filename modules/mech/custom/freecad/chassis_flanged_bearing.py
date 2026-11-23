"""Core-Part editable flanged annular envelope; no bearing internals/equivalence."""
import os,sys,json,hashlib
from pathlib import Path
if hasattr(os,'sched_getaffinity'):os.sched_setaffinity(0,sorted(os.sched_getaffinity(0))[:2])
REPO=Path(__file__).resolve().parents[4];sys.path[:0]=[str(REPO/'modules'),str(REPO)]
from mech.custom.profiles.flanged_bearing import specification,NOTE

def run(out):
 import FreeCAD as A
 import Part,MeshPart,Mesh
 out=Path(out);out.mkdir(exist_ok=True,parents=True);doc=A.newDocument('FlangedBearingEnvelope')
 p=doc.addObject('App::FeaturePython','Parameters')
 for key,value in [('InnerDiameter',3.),('OuterDiameter',10.),('Width',4.),('FlangeDiameter',11.7),('FlangeThickness',1.)]:p.addProperty('App::PropertyLength',key,'Envelope');setattr(p,key,value)
 body=doc.addObject('Part::Cylinder','Body');flange=doc.addObject('Part::Cylinder','Flange');bore=doc.addObject('Part::Cylinder','Bore')
 body.setExpression('Radius','Parameters.OuterDiameter/2');body.setExpression('Height','Parameters.Width')
 flange.setExpression('Radius','Parameters.FlangeDiameter/2');flange.setExpression('Height','Parameters.FlangeThickness')
 bore.setExpression('Radius','Parameters.InnerDiameter/2');bore.setExpression('Height','Parameters.Width')
 union=doc.addObject('Part::Fuse','EnvelopeUnion');union.Base=body;union.Tool=flange
 final=doc.addObject('Part::Cut','Envelope');final.Base=union;final.Tool=bore;final.addProperty('App::PropertyString','Qualification','Evidence');final.Qualification=NOTE
 records=[]
 for width,name in [(4.,'F623-source-dimension-envelope'),(5.,'width5-edit-envelope')]:
  p.Width=width;doc.recompute();s=final.Shape;spec=specification(inner_diameter_mm=3,outer_diameter_mm=10,width_mm=width,flange_diameter_mm=11.7,flange_thickness_mm=1,units='mm')
  assert s.isValid() and len(s.Solids)==1
  assert abs(s.Volume-spec['volume_mm3'])<1e-7
  inertia=s.Solids[0].MatrixOfInertia;ivals=[inertia.A11,inertia.A22,inertia.A33]
  assert max(abs(a-b) for a,b in zip(ivals,spec['volume_inertia_about_centroid_mm5']))<1e-6
  assert abs(s.Solids[0].CenterOfMass.z-spec['centroid_mm'][2])<1e-8
  for xyz,inside in [((5.7,0,.5),True),((5.7,0,1.1),False),((1.4,0,2),False),((3,0,width-.01),True),((3,0,width+.01),False)]:assert s.isInside(A.Vector(*xyz),1e-7,False)==inside
  doc.saveAs(str(out/(name+'.FCStd')));Part.export([final],str(out/(name+'.step')))
  m=MeshPart.meshFromShape(Shape=s,LinearDeflection=.005,AngularDeflection=.1,Relative=False);assert m.isSolid();m.write(str(out/(name+'.stl')))
  reload=Mesh.Mesh(str(out/(name+'.stl')));assert reload.isSolid() and not reload.hasNonManifolds() and not reload.hasNonUniformOrientedFacets()
  exchange=Part.Shape();exchange.read(str(out/(name+'.step')));assert exchange.isValid() and len(exchange.Solids)==1 and abs(exchange.Volume-s.Volume)<1e-7
  rec={'name':name,'spec':spec,'volume_error_mm3':abs(s.Volume-spec['volume_mm3']),'inertia_error_mm5':max(abs(a-b) for a,b in zip(ivals,spec['volume_inertia_about_centroid_mm5'])),'step_volume_error_mm3':abs(exchange.Volume-s.Volume),'mesh_facets':m.CountFacets,'mesh_closed_after_reload':True,'mesh_volume_relative_error':abs(reload.Volume-s.Volume)/s.Volume};assert rec['mesh_volume_relative_error']<.005;records.append(rec)
 A.closeDocument(doc.Name)
 for rec in records:
  d=A.openDocument(str(out/(rec['name']+'.FCStd')))
  for obj in d.Objects:obj.touch()
  d.recompute();s=d.getObject('Envelope').Shape;assert s.isValid() and abs(s.Volume-rec['spec']['volume_mm3'])<1e-7;rec['reopen_recompute_passed']=True;A.closeDocument(d.Name)
 report={'schema':'polari.flanged-bearing-envelope-native.v1','units':'mm','FreeCAD':A.Version(),'OCC':Part.OCC_VERSION,'examples':records,'limits':NOTE,'mass_equivalent_to_real_bearing':False,'fit_verified':False,'datum':'Bottom flange0..1; concentric+Z body0..width; sharp shoulders','mesh_parameters':{'linear_deflection_mm':.005,'angular_deflection_rad':.1}}
 (out/'REPORT.json').write_text(json.dumps(report,indent=2)+'\n');print('FLANGED_ENVELOPE_PASS',flush=True)
if os.environ.get('CHASSIS_FLANGED_OUT'):run(os.environ['CHASSIS_FLANGED_OUT'])
