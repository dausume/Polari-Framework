"""Read-only source screw datum and coaxial receiver interval audit; no Boolean."""
import os,json,math,hashlib
from pathlib import Path
if hasattr(os,'sched_getaffinity'):os.sched_setaffinity(0,sorted(os.sched_getaffinity(0))[:2])
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def vec(p):return [float(p.x),float(p.y),float(p.z)]
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def sub(a,b):return [x-y for x,y in zip(a,b)]
def norm(a):return math.sqrt(dot(a,a))
def unit(a):return [x/norm(a) for x in a]
def transform(m,p,direction=False):return [sum(m[4*i+j]*p[j] for j in range(3))+(0 if direction else m[4*i+3]) for i in range(3)]

def measure_screw(s):
 cylinders=[(i+1,f) for i,f in enumerate(s.Faces) if type(f.Surface).__name__=='Cylinder' and abs(f.Surface.Radius-1.5)<1e-6]
 if not cylinders:raise ValueError('No measured3mm cylindrical shank')
 idx,shaft=max(cylinders,key=lambda pair:pair[1].Area);axis=unit(vec(shaft.Surface.Axis));center=vec(shaft.Surface.Center)
 # Underhead is the annular planar shoulder, with area determined by actual
 # head cylindrical radius and actual3mm shaft, not source label or origin.
 head=[f.Surface.Radius for f in s.Faces if type(f.Surface).__name__=='Cylinder' and f.Surface.Radius>1.5]
 if not head:raise ValueError('No measured head cylindrical band')
 radius=max(head);expected=math.pi*(radius**2-1.5**2);candidates=[]
 for i,f in enumerate(s.Faces):
  plane=f.findPlane()
  if plane is not None and abs(abs(dot(unit(vec(plane.Axis)),axis))-1)<1e-7 and abs(f.Area-expected)<1e-5:candidates.append((i+1,f))
 if len(candidates)!=1:raise ValueError('Underhead annulus not unique')
 seat_i,seat=candidates[0];seatpos=vec(seat.CenterOfMass);origin=[center[j]+axis[j]*dot(sub(seatpos,center),axis) for j in range(3)]
 if dot(sub(vec(shaft.CenterOfMass),origin),axis)<0:axis=[-v for v in axis]
 projections=[dot(sub(vec(v.Point),origin),axis) for v in s.Vertexes];length=max(projections)
 height=-min(projections)
 if abs(length-35)>1e-6 or abs(height-1.65)>1e-6 or abs(radius*2-5.7)>1e-6:raise ValueError('Source geometry differs nominal35button screw')
 return {'underhead_origin_local_mm':origin,'axis_head_to_tip_local':axis,'length_underhead_to_tip_mm':length,'head_height_mm':height,'head_diameter_mm':2*radius,'shank_diameter_mm':3,'shank_face_index':idx,'underhead_face_index':seat_i,'underhead_annulus_area_mm2':seat.Area,'spherical_head_faces':sum(type(f.Surface).__name__=='Sphere' for f in s.Faces),'thread_extent':'Unknown; source shank is smooth cylinder, no helix'}

def measure_insert(s):
 faces=[(i+1,f) for i,f in enumerate(s.Faces) if type(f.Surface).__name__=='Cylinder' and abs(f.Surface.Radius-1.5)<1e-6]
 if not faces:raise ValueError('No nominal3mm smooth receiver bore')
 i,f=max(faces,key=lambda p:p[1].Area);axis=unit(vec(f.Surface.Axis));center=vec(f.Surface.Center)
 span=[dot(sub(vec(v.Point),center),axis) for v in s.Vertexes];lo,hi=min(span),max(span)
 ends=[[center[j]+axis[j]*t for j in range(3)] for t in [lo,hi]]
 return {'axis_local':axis,'axis_point_local_mm':center,'nominal_outer_span_endpoints_local_mm':ends,'outer_axial_span_mm':hi-lo,'bore_face_index':i,'thread_model':'Smooth bore; outer span is not usable threaded engagement'}

def run(root,out):
 import Part
 root=Path(root);out=Path(out);out.mkdir(parents=True,exist_ok=True)
 inventory=json.loads((root/'INVENTORY.json').read_text());definitions=json.loads((root/'DEFINITIONS.json').read_text());definitionmap={d['pd']:d for d in definitions}
 screws=[r for r in inventory['occurrences'] if r['source_pd'] in [2452895,2452923]]
 inserts=[r for r in inventory['occurrences'] if r['source_pd'] in [2452904,2452933,2452906,2452935]]
 assert len(screws)==16 and len(inserts)==14
 local={};inputs={}
 for pd in [2452895,2452923,2452904,2452933,2452906,2452935]:
  entry=definitionmap[pd]['local_step'];path=root/entry['path'];assert sha(path)==entry['sha256'];inputs[entry['path']]=sha(path)
  s=Part.Shape();s.read(str(path));assert s.isValid() and len(s.Solids)==1
  local[pd]=measure_screw(s) if pd in [2452895,2452923] else measure_insert(s)
 # Independent native world-face check catches accidental double placement.
 import FreeCAD as A
 native=root/'Late_support_source_108.FCStd';doc=A.openDocument(str(native));world_checks=[]
 for rec in screws+inserts:
  info=local[rec['source_pd']];obj=doc.getObject(rec['native_object']);m=rec['world_matrix_rowmajor']
  if rec in screws:
   f=obj.Shape.Faces[info['underhead_face_index']-1];expected=transform(m,info['underhead_origin_local_mm']);error=norm(sub(vec(f.CenterOfMass),expected))
  else:
   f=obj.Shape.Faces[info['bore_face_index']-1];expected=transform(m,info['axis_point_local_mm']);axis=unit(transform(m,info['axis_local'],True));delta=sub(vec(f.Surface.Center),expected);error=norm([delta[j]-axis[j]*dot(delta,axis) for j in range(3)])
  assert error<1e-5,('Native/local transform discrepancy',rec['source_occurrence_key'],error)
  world_checks.append({'occurrence':rec['source_occurrence_key'],'world_face_error_mm':error})
 A.closeDocument(doc.Name)
 pairs=[];matched=[]
 for screw in screws:
  sd=local[screw['source_pd']];m=screw['world_matrix_rowmajor'];origin=transform(m,sd['underhead_origin_local_mm']);axis=unit(transform(m,sd['axis_head_to_tip_local'],True))
  for insert in inserts:
   ins=local[insert['source_pd']];im=insert['world_matrix_rowmajor'];ip=transform(im,ins['axis_point_local_mm']);ia=unit(transform(im,ins['axis_local'],True));delta=sub(ip,origin);offset=norm([delta[j]-axis[j]*dot(delta,axis) for j in range(3)]);alignment=abs(dot(axis,ia));coaxial=offset<1e-5 and 1-alignment<1e-8
   rec={'screw_occurrence':screw['source_occurrence_key'],'receiver_occurrence':insert['source_occurrence_key'],'receiver_kind':'heatset' if insert['source_pd'] in [2452904,2452933] else 'hexnut','axis_absolute_dot':alignment,'radial_axis_offset_mm':offset,'coaxial':coaxial}
   if coaxial:
    ends=[transform(im,p) for p in ins['nominal_outer_span_endpoints_local_mm']];interval=sorted(dot(sub(p,origin),axis) for p in ends);near,far=interval;overlap=max(0,min(far,35)-max(near,17))
    rec.update(underhead_world_mm=origin,axis_head_to_tip_world=axis,receiver_outer_span_from_underhead_mm=interval,within_b18_assumed_region=near>=17-1e-5 and far<=35+1e-5,nominal_axial_overlap_b18_mm=overlap,fit_approved=False,thread_phase_registered=False,grip_basis='Outer receiver span only; no manufactured thread/runout/usable engagement claim')
    matched.append(rec)
   pairs.append(rec)
 report={'schema':'polari.source-long-grip.v1','source_inventory_sha256':sha(root/'INVENTORY.json'),'source_definitions_sha256':sha(root/'DEFINITIONS.json'),'native_geometry_inputs':inputs,'units':'mm','source_local_datums':local,'native_world_face_checks':world_checks,'source_native_sha256':sha(native),'pair_checks':pairs,'coaxial_matches':matched,'unmatched_receiver_occurrences':[i['source_occurrence_key'] for i in inserts if not any(m['receiver_occurrence']==i['source_occurrence_key'] for m in matched)],'assumed_candidate_thread_region_from_underhead_mm':[17,35],'algorithm':'Unique measured3mm shank cylinder plus5.7mm head cylinder and matching annular planar shoulder; measured35mm underhead→tip. Transform verified source poses; require independent axisparallel and radialcoincidence gates. No nearestneighbor selection.','numerical_knobs':{'axis_radial_tolerance_mm':1e-5,'one_minus_abs_axis_dot_tolerance':1e-8,'interval_boundary_tolerance_mm':1e-5},'limits':['Source smooth screw cannot establish actual full/partial thread extent.','Coaxial and axial interval agreement does not establish screw phase, fit, clearance, head seat, thermal insert retention or strength.','Receivers checked:8drive inserts and6drive hexnuts. Beam endtaps,motor receivers andprinted bores remain outside this bounded audit.','No BRep Booleans, native source edits or installed row bindings performed.']}
 (out/'REPORT.json').write_text(json.dumps(report,indent=2)+'\n');print('GRIP_AUDIT_PASS',len(matched),'coaxial pairs',flush=True)
if os.environ.get('CHASSIS_GRIP_OUT'):run(os.environ['CHASSIS_GRIP_SOURCE'],os.environ['CHASSIS_GRIP_OUT'])
