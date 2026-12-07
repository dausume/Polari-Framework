"""Read-only pinned source extraction; artifact outputs only, no fit acceptance."""
from pathlib import Path
import json,hashlib,math
import FreeCAD as A,Part,MeshPart
R=Path('/home/detts/collab/chassis-20261118/rear-joint-source');S=R.parent/'source'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def bounds(s):return [getattr(s.BoundBox,k) for k in ['XMin','YMin','ZMin','XMax','YMax','ZMax']]
def optimal(s):
 b=s.optimalBoundingBox();return [getattr(b,k) for k in ['XMin','YMin','ZMin','XMax','YMax','ZMax']]
def surfaces(s):
 out=[]
 for i,f in enumerate(s.Faces):
  u=f.Surface;d={'face':i,'type':type(u).__name__,'area_mm2':f.Area}
  for k in ['Radius','SemiAngle']:
   if hasattr(u,k):d[k]=getattr(u,k)
  for k in ['Axis','Center','Position']:
   if hasattr(u,k):
    try:d[k]=list(getattr(u,k))
    except TypeError:pass
  out.append(d)
 return out
src=A.openDocument(str(S/'Chassis_source_with_beam_scopes.FCStd'));doc=A.newDocument('SourceRearBCJoint')
# Upper left rear rail joint. All four physical objects already occur in source.
names=['Part__Feature011','Part__Feature013','Part__Feature015','Part__Feature049'];items=[];records=[]
for name in names:
 o=src.getObject(name);g=o.Shape.copy();g.Placement=o.getGlobalPlacement();local=o.Shape.copy();local.Placement=A.Placement()
 n=doc.addObject('PartDesign::Feature',name);n.Label=o.Label;n.Shape=g
 n.addProperty('App::PropertyString','SourceObject','Provenance');n.SourceObject=name
 local.exportStep(str(R/(name+'-local.step')))
 MeshPart.meshFromShape(Shape=g,LinearDeflection=.04,AngularDeflection=.1,Relative=False).write(str(R/(name+'-world.stl')))
 records.append({'name':name,'label':o.Label,'global_matrix_rowmajor':list(o.getGlobalPlacement().toMatrix().A),'local_bounds_mm':bounds(local),'local_optimal_bounds_mm':optimal(local),'global_bounds_mm':bounds(g),'volume_mm3':g.Volume,'valid':g.isValid(),'solids':len(g.Solids),'local_surfaces':surfaces(local),'global_surfaces':surfaces(g)})
 assert g.isValid() and len(g.Solids)==1
 items.append(n)
doc.recompute();doc.saveAs(str(R/'Source_rear_BC_joint.FCStd'));Part.export(items,str(R/'Source_rear_BC_joint.step'))
# Independent replacement nut geometry; inspect native local source versus WB STEP.
wb=Part.Shape();wb.read(str(R.parent/'fasteners/iso4032-M3.step'))
report={'source_fcstd_sha256':sha(S/'Chassis_source_with_beam_scopes.FCStd'),'reduced_step_sha256':sha(S/'Chassis_source_with_beam_scopes.step'),'upstream_master_sha256':'f53f595c547547cdfb0e1891052a855d045b08de872c0a5b1cdb92defba5d6bf','freecad_version':A.Version(),'units':'mm','source_objects':records,'wb_nut':{'sha256':sha(R.parent/'fasteners/iso4032-M3.step'),'bounds_mm':bounds(wb),'volume_mm3':wb.Volume,'surfaces':surfaces(wb)},'manual_pages':[27,28,29],'thread_fit_verified':False,'source_geometry_modified':False}
# Recover exact source nut bore-axis from cylinder, preserve all local coordinates.
nut=src.getObject(names[-1]).Shape.copy();nut.Placement=A.Placement()
report['nut_source_vs_wb']={'source_volume_mm3':nut.Volume,'wb_volume_mm3':wb.Volume,'source_local_bounds_mm':bounds(nut),'wb_local_bounds_mm':bounds(wb),'note':'Local frames differ until normalized from measured source bore axis; no geometric equivalence assumed.'}
# Source nut local coordinates (x,y,z) -> normalized (z,x,y+1.2).
m=A.Matrix(0,0,1,0,1,0,0,0,0,1,0,1.2,0,0,0,1)
normalized=nut.copy();normalized.transformShape(m)
normalized.exportStep(str(R/'source-nut-normalized.step'))
report['nut_source_vs_wb'].update(normalized_source_bounds_mm=optimal(normalized),wb_optimal_bounds_mm=optimal(wb),source_to_normalized_matrix=list(m.A),source_AF_mm=5.5,source_height_mm=2.4,source_bore_diameter_mm=3.0,source_bore_mouth_diameter_mm=3.8,source_bore_chamfer_degrees=45,source_outer_chamfer_degrees=60,source_thread_modeled=False)
sections=[]
for z in [0,.05,.1,.2,.3,1.2,2.1,2.2,2.3,2.35,2.4]:
 plane=Part.makePlane(20,20,A.Vector(-10,-10,z),A.Vector(0,0,1))
 a=normalized.section(plane);b=wb.section(plane)
 sections.append({'z_mm':z,'source_section_bounds_mm':optimal(a),'wb_section_bounds_mm':optimal(b)})
report['nut_source_vs_wb']['section_comparison']=sections
report['source_nut_normalized_to_world']=list(src.getObject(names[-1]).getGlobalPlacement().toMatrix().multiply(m.inverse()).A)
(R/'MEASURED.json').write_text(json.dumps(report,indent=2)+'\n')
A.closeDocument(doc.Name);check=A.openDocument(str(R/'Source_rear_BC_joint.FCStd'))
assert len([o for o in check.Objects if hasattr(o,'Shape')])==4
for o,r in zip(check.Objects,records):assert o.Shape.isValid() and abs(o.Shape.Volume-r['volume_mm3'])<1e-6
print('REAR_JOINT_EXTRACTED',[(r['name'],r['label']) for r in records],flush=True)
