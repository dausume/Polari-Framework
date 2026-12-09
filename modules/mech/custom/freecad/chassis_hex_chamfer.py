"""Native opposing-cone outer-chamfer study; frozen WB threaded nut is unchanged.
Run FreeCADCmd with CHASSIS_HEX_CHAMFER_ROOT or default artifact root.
Derived external profile, not ISO4032 certification or physical fit acceptance.
"""
from pathlib import Path
import hashlib,json,math,os,sys
WB_SHA='ed5eef3e8e41e5af384fb7f752dac0526aa5edf22afe1a47c519433ff731e7a1'
SOURCE_SHA='0448615312be79690d6ad4fa399db533ee993ff13d0d5ab47eb32b891f2c9b68'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def build(root):
 import FreeCAD as A,Part,MeshPart,Mesh
 root=Path(root);out=root/'hex-chamfer-study';out.mkdir(exist_ok=True)
 wbpath=root/'fasteners/iso4032-M3.step';sourcepath=root/'rear-joint-source/source-nut-normalized.step'
 assert sha(wbpath)==WB_SHA and sha(sourcepath)==SOURCE_SHA,'Frozen input hash mismatch'
 wb=Part.Shape();wb.read(str(wbpath));source=Part.Shape();source.read(str(sourcepath))
 assert wb.isValid() and source.isValid() and len(wb.Solids)==len(source.Solids)==1
 sourcecones=[f.Surface for f in source.Faces if isinstance(f.Surface,Part.Cone) and abs(f.Surface.Radius-2.75)<1e-6]
 assert sourcecones and all(abs(c.SemiAngle-math.pi/3)<1e-10 for c in sourcecones)
 doc=A.newDocument('DerivedHexOuterChamfer')
 p=doc.addObject('App::FeaturePython','Parameters')
 p.addProperty('App::PropertyAngle','ChamferAngle','Study');p.ChamferAngle=60
 p.addProperty('App::PropertyLength','Height','Source');p.Height=2.4;p.setEditorMode('Height',1)
 p.addProperty('App::PropertyLength','EndRadius','Source');p.EndRadius=2.75;p.setEditorMode('EndRadius',1)
 p.addProperty('App::PropertyString','Qualification','Study');p.Qualification='Source-derived external chamfer study on frozen WB threaded base; not certified ISO4032, not exact source smooth-bore nut; no fit or material claim.'
 blank=doc.addObject('Part::Feature','FrozenThreadedWB');blank.Shape=wb
 blank.addProperty('App::PropertyString','SHA256','Source');blank.SHA256=WB_SHA
 cones=[]
 for name,upper in [('LowerEnvelope',False),('UpperEnvelope',True)]:
  c=doc.addObject('Part::Cone',name);c.setExpression('Radius1','Parameters.EndRadius');c.setExpression('Radius2','Parameters.EndRadius + Parameters.Height * tan(Parameters.ChamferAngle)');c.setExpression('Height','Parameters.Height')
  if upper:c.Placement=A.Placement(A.Vector(0,0,2.4),A.Rotation(A.Vector(1,0,0),180))
  cones.append(c)
 first=doc.addObject('Part::Common','LowerTrim');first.Base=blank;first.Tool=cones[0]
 final=doc.addObject('Part::Common','ChamferCandidate');final.Base=first;final.Tool=cones[1]
 report={'units':'mm','FreeCAD':A.Version(),'OCC':Part.OCC_VERSION,'wb_sha256':WB_SHA,'source_normalized_sha256':SOURCE_SHA,'base_volume_mm3':wb.Volume,'thread_retention_basis':'Both envelopes contain full axial cylinder radius2.75; WB M3 thread region radius<=1.5 is untouched. Supported by sampled membership checks.','fit_verified':False,'ISO4032_certified':False,'cases':{},'limits':['Only external end corners changed; no thread-phase, manufactured-clearance, material, preload or torque claim.','Derived source outer angle with WB actual thread is not exact source nut (source bore is smooth).','OCC booleans are qualified by local checks here, not accepted as general contact truth.']}
 def check(angle,label):
  assert 0<angle<90
  p.ChamferAngle=angle;doc.recompute();s=final.Shape
  assert s.isValid() and len(s.Solids)==1 and s.Volume>0,(label,'invalid native result')
  assert s.Volume<=wb.Volume+1e-6,'Added material'
  # Independent analytic halfspaces constrain material deletion to outer corners.
  changes=0;checked=0
  for z in [.025,.05,.1,.18,.24,.4,.75,1,1.2,1.6,2,2.16,2.22,2.3,2.35,2.375]:
   for radius in [1.24,1.28,1.35,1.42,1.49,1.6,2.1,2.7,2.76,2.85,2.95,3.05,3.15]:
    for deg in [0,7,15,23,30,45,60]:
     a=math.radians(deg);v=A.Vector(radius*math.cos(a),radius*math.sin(a),z)
     old=wb.isInside(v,1e-8,False);new=s.isInside(v,1e-8,False)
     limit=min(2.75+z*math.tan(math.radians(angle)),2.75+(2.4-z)*math.tan(math.radians(angle)))
     if abs(radius-limit)<1e-6:continue
     expected=old and radius<limit
     assert new==expected,(label,'membership',list(v),old,new,limit)
     if old!=new:
      changes+=1;assert radius>2.75 and min(z,2.4-z)<.246
     checked+=1
  if angle==60:assert changes>0 and wb.Volume-s.Volume>0.01
  if angle==67.5:assert abs(wb.Volume-s.Volume)<1e-5
  name='derived-hex-'+label
  doc.saveAs(str(out/(name+'.FCStd')))
  Part.export([final],str(out/(name+'.step')))
  exchange=Part.Shape();exchange.read(str(out/(name+'.step')))
  assert exchange.isValid() and len(exchange.Solids)==1
  delta=abs(exchange.Volume-s.Volume)/s.Volume;assert delta<.001
  mesh=MeshPart.meshFromShape(Shape=s,LinearDeflection=.025,AngularDeflection=.08,Relative=False)
  mesh.write(str(out/(name+'.stl')));read=Mesh.Mesh(str(out/(name+'.stl')))
  assert read.isSolid(),'Mesh not closed';mesh_delta=abs(abs(read.Volume)-s.Volume)/s.Volume;assert mesh_delta<.001
  report['cases'][label]={'angle_deg':angle,'valid':s.isValid(),'solids':len(s.Solids),'volume_mm3':s.Volume,'removed_volume_mm3':wb.Volume-s.Volume,'sampled_membership_points':checked,'changed_points':changes,'step_relative_volume_error':delta,'mesh_closed':True,'mesh_relative_volume_error':mesh_delta,'mesh_facets':read.CountFacets}
  return s.Volume
 v60=check(60,'60deg');v675=check(67.5,'67p5deg')
 # Reopen and edit saved native expression graph, no Python proxy needed.
 A.closeDocument(doc.Name);doc=A.openDocument(str(out/'derived-hex-60deg.FCStd'));p=doc.getObject('Parameters');final=doc.getObject('ChamferCandidate')
 p.ChamferAngle=67.5;doc.recompute();assert abs(final.Shape.Volume-v675)<1e-6
 p.ChamferAngle=60;doc.recompute();assert abs(final.Shape.Volume-v60)<1e-6 and final.Shape.isValid()
 doc.saveAs(str(out/'derived-hex-saved-edit.FCStd'))
 report['native_saved_edit_roundtrip']='60 ->67.5 ->60; volume delta<1e-6mm3; native expression graph no external proxy'
 assert sha(wbpath)==WB_SHA and sha(sourcepath)==SOURCE_SHA
 (out/'REPORT.json').write_text(json.dumps(report,indent=2)+'\n')
 print('HEX_CHAMFER_PASS',report['cases'],flush=True)
if __name__=='__main__' or os.environ.get('CHASSIS_HEX_CHAMFER_ROOT'):build(os.environ.get('CHASSIS_HEX_CHAMFER_ROOT',os.path.expanduser('~/collab/chassis-20261118')))
