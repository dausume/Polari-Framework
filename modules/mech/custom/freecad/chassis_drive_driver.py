"""Bounded socket/straight-shaft requirements audit; no Boolean or toolfit claim."""
import os,sys,json,math
from pathlib import Path
if hasattr(os,'sched_getaffinity'):os.sched_setaffinity(0,sorted(os.sched_getaffinity(0))[:2])
sys.path.insert(0,str(Path(__file__).resolve().parent))
from chassis_receiver_grip_v2 import screw_datum
from chassis_long_grip import sha,vec,dot,sub,norm,unit,transform

def socket_measure(shape,underhead,axis,head_height):
 # Source andWB axispoint must lie onshaft. Mouth is the head-side axial
 # extremum, independent ofsourceobjectname or assumed zeroorigin.
 mouth=[underhead[j]-axis[j]*head_height for j in range(3)]
 walls=[];floors=[]
 for i,f in enumerate(shape.Faces):
  plane=f.findPlane()
  if plane is None:continue
  normal=unit(vec(plane.Axis));center=vec(f.CenterOfMass);depth=dot(sub(center,mouth),axis)
  if abs(dot(normal,axis))<1e-7 and 0<depth<head_height:
   distance=abs(dot(sub(center,mouth),normal))
   if .5<distance<1.5:walls.append({'face_index':i+1,'normal_local':normal,'axis_to_plane_distance_mm':distance,'area_mm2':f.Area})
  if abs(abs(dot(normal,axis))-1)<1e-7 and 1e-6<depth<head_height-1e-6:
   radii=[norm([v.Point[j]-mouth[j]-axis[j]*dot(sub(vec(v.Point),mouth),axis) for j in range(3)]) for v in f.Vertexes]
   if radii and max(radii)<1.5:floors.append({'face_index':i+1,'depth_from_mouth_mm':depth,'area_mm2':f.Area})
 if len(walls)!=6 or len(floors)!=1:raise ValueError('Hexsocket faces not uniquelyidentified')
 afs=[2*w['axis_to_plane_distance_mm'] for w in walls]
 if max(afs)-min(afs)>1e-6:raise ValueError('Socketwalls notuniformAF')
 af=sum(afs)/6
 return {'mouth_local_mm':mouth,'shaft_tip_direction_local':axis,'socket_AF_mm':af,'socket_floor_depth_mm':floors[0]['depth_from_mouth_mm'],'walls':walls,'floor':floors[0],'nominal2mm_tool_total_AF_clearance_mm':af-2,'fit_approved':False}

def run(root,out,wb_step):
 import Part
 root=Path(root);out=Path(out);out.mkdir(parents=True,exist_ok=True)
 inv=json.loads((root/'INVENTORY.json').read_text());defs={d['pd']:d for d in json.loads((root/'DEFINITIONS.json').read_text())};screws=[r for r in inv['occurrences'] if r['source_pd'] in [2452894,2452924]];assert len(screws)==4
 local={};hashes={}
 for pd in [2452894,2452924]:
  p=root/defs[pd]['local_step']['path'];assert sha(p)==defs[pd]['local_step']['sha256'];hashes[str(pd)]=sha(p)
  shape=Part.Shape();shape.read(str(p));datum=screw_datum(shape,30);local[pd]={'datum':datum,'socket':socket_measure(shape,datum['origin'],datum['axis'],datum['head_height_mm'])}
 wb=Part.Shape();wb.read(str(wb_step));assert wb.isValid() and len(wb.Solids)==1
 # Independentlyrequireflat measuredseat atz0 and headtop1.65 beforeusingWBaxis.
 planes=[f for f in wb.Faces if f.findPlane() is not None];seats=[f for f in planes if abs(f.CenterOfMass.z)<1e-7 and f.Area>10]
 if len(seats)!=1:raise ValueError('WBunderheadseat ambiguous')
 bbox=wb.optimalBoundingBox(False,False);assert abs(bbox.ZMax-1.65)<1e-6 and abs(bbox.ZMin+30)<1e-5
 wb_socket=socket_measure(wb,[0,0,0],[0,0,-1],bbox.ZMax)
 # CircumscribedcylinderAABB of25mmstraight2AF shaft isconservative. It only
 # flagspossiblecollisions; zero candidates cannotprovecompleteassemblyaccess.
 radius=2/math.sqrt(3);length=25;approaches=[]
 for screw in screws:
  socket=local[screw['source_pd']]['socket'];m=screw['world_matrix_rowmajor'];mouth=transform(m,socket['mouth_local_mm']);axis=unit(transform(m,socket['shaft_tip_direction_local'],True));far=[mouth[j]-axis[j]*length for j in range(3)];lo=[min(mouth[j],far[j])-radius for j in range(3)];hi=[max(mouth[j],far[j])+radius for j in range(3)]
  nearby=[]
  for other in inv['occurrences']:
   if other['source_occurrence_key']==screw['source_occurrence_key']:continue
   b=other['bounds_world_mm']
   if all(lo[j]<=b[j+3] and hi[j]>=b[j] for j in range(3)):nearby.append({'occurrence':other['source_occurrence_key'],'label':other['source_label_path'][-1],'pd':other['source_pd'],'asset_role':other['asset_role']})
  approaches.append({'screw_occurrence':screw['source_occurrence_key'],'mouth_world_mm':mouth,'insertion_axis_world':axis,'shaft_start_mouth_world_mm':mouth,'shaft_far_world_mm':far,'shaft_length_study_mm':25,'shaft_across_flats_study_mm':2,'circumscribed_radius_mm':radius,'swept_AABB_mm':lo+hi,'potential_obstacles':nearby,'scope':'Staticshaftstopsatmouth: no insertion trajectory, socketengagement, rotation orhandle. All108sourceclosureobjects considered byAABBonly; framebeams andfuturepanels/braces notallincluded.','path_verified':False})
 report={'schema':'polari.drive-half-driver-axis-audit.v1','units':'mm','source_inventory_sha256':sha(root/'INVENTORY.json'),'source_definition_hashes':hashes,'source_local_sockets':local,'WB_candidate':{'step_sha256':sha(wb_step),'socket':wb_socket,'identity':'iso7380-1-M3x30; distinctfromsourcePD2894/2924'},'approaches':approaches,'manual_basis':{'pages':[11,72,78],'note':'Manual11explicit2mmtool; drivehalvesM3BHCSmappingviafamily/socket.25mmshaftlength studyknob, notmanualtoolgeometry.'},'classification':'Socketrequirements/axis andconservativebroadphaseonly; source2mmAF givesnominalzeroclearancefor2mmshaft. No fit/pathaccepted.','remaining':['Needphysicalbit/socket tolerances, tipchamfer, phaseandinsertdepth beforeengagement.','Needstageappropriatefullcontext andnarrowphasepositivecontrols beforeaccessclaim. Finalsourceposesincludecomponentsinstalledlater; no automaticobstacleclassificationasblocked.','Handle, angularballend, torque andfulltoolgeometry unknown.','Thermalinsert/seat/thread andprocessphysicalgates remainblocked.'],'Booleans_performed':0}
 (out/'REPORT.json').write_text(json.dumps(report,indent=2)+'\n');print('DRIVER_AXIS_AUDIT_PASS',flush=True)
if os.environ.get('CHASSIS_DRIVE_DRIVER_OUT'):run(os.environ['CHASSIS_DRIVE_DRIVER_SOURCE'],os.environ['CHASSIS_DRIVE_DRIVER_OUT'],os.environ['CHASSIS_DRIVE_DRIVER_WB_STEP'])
