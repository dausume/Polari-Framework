"""Measure exact source heat inserts and nearby printed drive pockets.
Source entities/occurrence transforms unchanged; no thermal/retention simulation.
FreeCADCmd: CHASSIS_HEAT_SOURCE_ROOT=artifact chassis root.
"""
from pathlib import Path
import json,hashlib,math,os,collections
STEP_SHA='87112120ce2752602446289ab0c8c3f7385603cdac6e78d68e4cd5c4c1130d07'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def build(root):
 import FreeCAD as A,Part,Import,MeshPart
 r=Path(root)/'heat-insert-source';step=r/'Drive_inserts_and_printed_hosts.step';assert sha(step)==STEP_SHA
 transforms=json.loads((r/'SOURCE_TRANSFORMS.json').read_text());expected=transforms['occurrences']
 doc=A.newDocument('SourceDriveInsertsAndHosts');Import.insert(str(step),doc.Name);doc.recompute()
 def bb(s):
  b=s.optimalBoundingBox();return [getattr(b,k) for k in ['XMin','YMin','ZMin','XMax','YMax','ZMax']]
 def surfaces(s):
  out=[]
  for i,f in enumerate(s.Faces):
   u=f.Surface;d={'face_index':i,'type':type(u).__name__,'area_mm2':f.Area,'center_of_mass_mm':list(f.CenterOfMass)}
   for k in ['Radius','SemiAngle']:
    if hasattr(u,k):d[k]=getattr(u,k)
   for k in ['Axis','Center','Position']:
    if hasattr(u,k):
     try:d[k]=list(getattr(u,k))
     except TypeError:pass
   out.append(d)
  return out
 items=[];geoms={};unique={};leaves=[o for o in doc.Objects if o.TypeId=='Part::Feature' and len(o.Shape.Solids)]
 assert len(leaves)==18,len(leaves)
 for o in leaves:
  matrix=list(o.getGlobalPlacement().toMatrix().A)
  candidates=[x for x in expected if o.Label.startswith(x['label_path'][-1]) and max(abs(a-b) for a,b in zip(matrix,x['matrix_global_rowmajor']))<1e-7]
  assert len(candidates)==1,(o.Name,o.Label,len(candidates))
  e=candidates[0];local=o.Shape.copy();local.Placement=A.Placement();world=o.Shape.copy();world.Placement=o.getGlobalPlacement()
  assert world.isValid() and len(world.Solids)==1
  role='insert' if 'Threaded Insert' in e['label_path'][-1] else 'printed-host-context'
  entry={'name':o.Name,'label':o.Label,'role':role,'source_occurrence_key':e['occurrence_key'],'source_product_definition':e['step_product_definition'],'source_label_path':e['label_path'],'matrix_global_rowmajor':matrix,'independent_transform_max_error':max(abs(a-b) for a,b in zip(matrix,e['matrix_global_rowmajor'])),'volume_mm3':world.Volume,'local_bounds_mm':bb(local),'world_bounds_mm':bb(world),'solids':len(world.Solids),'valid':world.isValid()}
  path=r/(o.Name+'-world.stl');MeshPart.meshFromShape(Shape=world,LinearDeflection=.05,AngularDeflection=.12,Relative=False).write(str(path));entry['world_mesh']={'path':path.name,'sha256':sha(path),'units':'mm','placement_baked':True}
  pd=str(e['step_product_definition'])
  if pd not in unique:
   path=r/('pd-'+pd+'-local.step');local.exportStep(str(path))
   unique[pd]={'source_product_definition':int(pd),'source_label':e['label_path'][-1],'role':role,'local_step':{'path':path.name,'sha256':sha(path)},'local_bounds_mm':bb(local),'volume_mm3':local.Volume,'surface_type_counts':dict(collections.Counter(type(f.Surface).__name__ for f in local.Faces)),'local_surfaces':surfaces(local) if role=='insert' else None}
  geoms[o.Name]=world;items.append(entry)
 matches=[]
 for insert in [x for x in items if x['role']=='insert']:
  shape=geoms[insert['name']];cyl=[f.Surface for f in shape.Faces if isinstance(f.Surface,Part.Cylinder)]
  # The smallest source cylinder provides a bore-axis candidate, not thread certification.
  assert cyl
  bore=min(cyl,key=lambda c:c.Radius);axis=bore.Axis;center=shape.CenterOfMass
  hosts=[]
  for host in [x for x in items if x['role']!='insert' and x['source_label_path'][3]==insert['source_label_path'][3]]:
   h=geoms[host['name']];near=[]
   for fi,f in enumerate(h.Faces):
    u=f.Surface
    if not isinstance(u,Part.Cylinder) or abs(abs(u.Axis.dot(axis))-1)>1e-6:continue
    delta=u.Center-center;radial=(delta-axis*delta.dot(axis)).Length
    axial=abs((f.CenterOfMass-center).dot(axis))
    if radial<.05 and axial<6:near.append({'face_index':fi,'radius_mm':u.Radius,'axis':list(u.Axis),'center_mm':list(u.Center),'face_center_mm':list(f.CenterOfMass),'axis_radial_offset_mm':radial,'axial_face_center_distance_mm':axial,'face_area_mm2':f.Area})
   distance=None
   if near:
    hosts.append({'host_name':host['name'],'host_label':host['label'],'source_product_definition':host['source_product_definition'],'source_occurrence_key':host['source_occurrence_key'],'min_distance_mm':distance,'distance_status':'not computed: complex knurled BRep distance search exceeded bounded time; allocation uses coaxial surfaces','raw_common_valid':None,'raw_overlap_mm3':None,'overlap_status':'not computed: full knurl/printed-host common exceeded bounded diagnostic time; no zero inferred','coaxial_pocket_surfaces':near,'process_qualification':'Geometric context only; interference may be intentional for heat/press insertion. Thermal/deformation process and retention strength unmodeled.'})
  matches.append({'insert_name':insert['name'],'source_occurrence_key':insert['source_occurrence_key'],'bore_axis_candidate_global':list(axis),'center_of_mass_global_mm':list(center),'smallest_cylinder_radius_mm':bore.Radius,'host_candidates':hosts,'host_assignment_status':'candidate geometry evidence; inspect pocket surfaces before confirming upper/lower allocation'})
 doc.saveAs(str(r/'Source_drive_inserts_and_hosts.FCStd'))
 report={'units':'mm','FreeCAD':A.Version(),'OCC':Part.OCC_VERSION,'upstream_master_sha256':transforms['source_sha256'],'reduced_step_sha256':STEP_SHA,'source_occurrences':items,'unique_definitions':unique,'pocket_context':matches,'counts':{'source_insert_occurrences':8,'source_unique_insert_definitions':2,'drive_preparation_manual_count':8,'whole_build_configurator_count':50},'limits':['50 whole-build quantity is not drive-only quantity.','Source geometry/expected positions do not simulate heating, press deformation, installed retention or strength.','Brass is a BOM material description; alloy, density and constitutive properties are not specified.','Source and generated WB IUT-derived profiles are separate; no geometric equivalence presumed.']}
 assert sum(x['role']=='insert' for x in items)==8
 (r/'REPORT.json').write_text(json.dumps(report,indent=2)+'\n')
 A.closeDocument(doc.Name);doc=A.openDocument(str(r/'Source_drive_inserts_and_hosts.FCStd'))
 for e in items:
  o=doc.getObject(e['name']);assert o.Shape.isValid() and abs(o.Shape.Volume-e['volume_mm3'])<1e-6
 print('SOURCE_HEAT_INSERT_COMPLETE',len(items),len(unique),flush=True)
if os.environ.get('CHASSIS_HEAT_SOURCE_ROOT'):build(os.environ['CHASSIS_HEAT_SOURCE_ROOT'])
