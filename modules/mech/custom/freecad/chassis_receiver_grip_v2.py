"""Read-only M3x30/source-insert nominal interval audit; original35study frozen."""
import os,sys,json,math
from pathlib import Path
if hasattr(os,'sched_getaffinity'):os.sched_setaffinity(0,sorted(os.sched_getaffinity(0))[:2])
sys.path.insert(0,str(Path(__file__).resolve().parent))
from chassis_long_grip import sha,vec,dot,sub,norm,unit,transform,measure_insert

def screw_datum(shape,nominal_length):
 cylinders=[(i+1,f) for i,f in enumerate(shape.Faces) if type(f.Surface).__name__=='Cylinder']
 shanks=[x for x in cylinders if abs(x[1].Surface.Radius-1.5)<1e-6]
 idx,shank=max(shanks,key=lambda p:p[1].Area);axis=unit(vec(shank.Surface.Axis));center=vec(shank.Surface.Center)
 headradius=max(f.Surface.Radius for _,f in cylinders);area=math.pi*(headradius**2-1.5**2)
 seats=[]
 for i,f in enumerate(shape.Faces):
  p=f.findPlane()
  if p is not None and abs(abs(dot(unit(vec(p.Axis)),axis))-1)<1e-7 and abs(f.Area-area)<1e-5:seats.append((i+1,f))
 if len(seats)!=1:raise ValueError('Measured underhead annulus ambiguous')
 fi,face=seats[0];origin=[center[j]+axis[j]*dot(sub(vec(face.CenterOfMass),center),axis) for j in range(3)]
 if dot(sub(vec(shank.CenterOfMass),origin),axis)<0:axis=[-x for x in axis]
 projections=[dot(sub(vec(v.Point),origin),axis) for v in shape.Vertexes];length=max(projections);height=-min(projections)
 if abs(length-nominal_length)>1e-6 or abs(height-1.65)>1e-6 or abs(2*headradius-5.7)>1e-6:raise ValueError('Source length/button head differs expected dimensions')
 return dict(origin=origin,axis=axis,underhead_face=fi,shank_face=idx,length_mm=length,head_height_mm=height,head_diameter_mm=2*headradius,shank_diameter_mm=3,spherical_head_faces=sum(type(f.Surface).__name__=='Sphere' for f in shape.Faces),source_thread_extent='Unknown: smooth cylinder, not a modeled helix')

def run(source,out):
 import FreeCAD as A
 import Part
 source=Path(source);out=Path(out);out.mkdir(parents=True,exist_ok=True)
 inventory=json.loads((source/'INVENTORY.json').read_text());defs={r['pd']:r for r in json.loads((source/'DEFINITIONS.json').read_text())}
 screws=[r for r in inventory['occurrences'] if r['source_pd'] in [2452894,2452924]];inserts=[r for r in inventory['occurrences'] if r['source_pd'] in [2452904,2452933]];assert len(screws)==4 and len(inserts)==8
 measures={};hashes={}
 for pd in [2452894,2452924,2452904,2452933]:
  p=source/defs[pd]['local_step']['path'];assert sha(p)==defs[pd]['local_step']['sha256'];hashes[str(pd)]=sha(p);s=Part.Shape();s.read(str(p));assert s.isValid() and len(s.Solids)==1;measures[pd]=screw_datum(s,30) if pd in [2452894,2452924] else measure_insert(s)
 native=source/'Late_support_source_108.FCStd';doc=A.openDocument(str(native));worldchecks=[]
 for row in screws+inserts:
  m=row['world_matrix_rowmajor'];data=measures[row['source_pd']];obj=doc.getObject(row['native_object'])
  if row in screws:
   expected=transform(m,data['origin']);actual=vec(obj.Shape.Faces[data['underhead_face']-1].CenterOfMass);error=norm(sub(actual,expected))
  else:
   expected=transform(m,data['axis_point_local_mm']);actual=vec(obj.Shape.Faces[data['bore_face_index']-1].Surface.Center);axis=unit(transform(m,data['axis_local'],True));delta=sub(actual,expected);error=norm([delta[j]-axis[j]*dot(delta,axis) for j in range(3)])
  assert error<1e-5;worldchecks.append({'occurrence':row['source_occurrence_key'],'native_world_face_error_mm':error})
 A.closeDocument(doc.Name);pairs=[]
 for screw in screws:
  data=measures[screw['source_pd']];sm=screw['world_matrix_rowmajor'];origin=transform(sm,data['origin']);axis=unit(transform(sm,data['axis'],True))
  for insert in inserts:
   ins=measures[insert['source_pd']];im=insert['world_matrix_rowmajor'];ia=unit(transform(im,ins['axis_local'],True));point=transform(im,ins['axis_point_local_mm']);delta=sub(point,origin);offset=norm([delta[j]-axis[j]*dot(delta,axis) for j in range(3)]);alignment=abs(dot(axis,ia));match=offset<1e-5 and 1-alignment<1e-8
   rec={'screw_occurrence':screw['source_occurrence_key'],'insert_occurrence':insert['source_occurrence_key'],'radial_axis_offset_mm':offset,'absolute_axis_dot':alignment,'coaxial':match}
   if match:
    interval=sorted(dot(sub(transform(im,p),origin),axis) for p in ins['nominal_outer_span_endpoints_local_mm']);near,far=interval;rec.update(underhead_world_mm=origin,screw_axis_head_to_tip_world=axis,insert_axis_local=ins['axis_local'],insert_definition_to_world_matrix=im,receiver_outer_interval_mm=interval,nominal_b18_region_mm=[12,30],entire_nominal_outer_span_in_assumed_thread=near>=12-1e-5 and far<=30+1e-5,nominal_overlap_mm=max(0,min(far,30)-max(near,12)),fit_approved=False,usable_engagement_verified=False)
   pairs.append(rec)
 matches=[p for p in pairs if p['coaxial']]
 report={'schema':'polari.receiver-grip-v2.v1','units':'mm','source_inventory_sha256':sha(source/'INVENTORY.json'),'source_native_sha256':sha(native),'source_definition_hashes':hashes,'local_measurements':measures,'native_world_face_checks':worldchecks,'pair_checks':pairs,'coaxial_matches':matches,'manual_pages':[72,78],'scope':'FourM3x30 drive-half screws againsteightdriveheatsets; no physical installedbindings','basis':'Actual head/shank faces establish datum and30length; two independent axiscoincidence gates plusnativeworldfacecheck. Smooth source geometry cannot establish threadextent. b18onL30 givesstudyregion12..30.','limits':['Insert outerspan isnot usablethreadlength; endpointchamfers/runout unresolved.','SourceinsertOD5.56/H3.8 differsgeneratedIUT5x4; do not substitute receivergeometry or equatefit.','No phase, collision, preload, thermalretention or physicalfit claim.','Remaining35 classifications8motor+2uprightendtaps+6sourcehexnuts are contextual source/manual mapping, notendtapdepth verification.','Two central lowerinserts correspondlatermotorpanelM3x6manual219; upperclipM3x10 mapping has sourceposeoffsets and is not resolved bythisaudit.']}
 (out/'REPORT.json').write_text(json.dumps(report,indent=2)+'\n');print('RECEIVER_GRIP_V2_PASS',len(matches),flush=True)
if os.environ.get('CHASSIS_RECEIVER_GRIP_OUT'):run(os.environ['CHASSIS_RECEIVER_GRIP_SOURCE'],os.environ['CHASSIS_RECEIVER_GRIP_OUT'])
