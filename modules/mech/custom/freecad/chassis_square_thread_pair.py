"""Isolated frozen WB screw/square-nut phase and lead sign study.
No source joint pose, chosen minimum fit phase, tolerance or force claim.
FreeCADCmd: CHASSIS_SQUARE_PAIR_ROOT points at chassis artifact root.
"""
from pathlib import Path
import json,hashlib,math,os,time
SCREW_SHA='10fa08358d5b7b0b14548aeb440c5bb7597e3b9634be908341924130fda9a022'
NUT_SHA='e66a12542036a051c34997648336a1aebfb26ebabffa9f43d9eda47d2df8d286'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def build(root):
 import FreeCAD as A,Part
 root=Path(root);out=root/'square-thread-pair';out.mkdir(exist_ok=True)
 records=[];shapes=[]
 for directory,identity,expected in [('fasteners/additions','iso7380-1-M3x6',SCREW_SHA),('fasteners/square-nut','din562-M3',NUT_SHA)]:
  package=root/directory;manifest=json.loads((package/'MANIFEST.json').read_text());paths={}
  for ext in ['step','FCStd','stl']:
   p=package/(identity+'.'+ext);h=sha(p);assert h==manifest['files'][p.name]['sha256'];paths[ext]={'path':str(p.relative_to(root)),'sha256':h}
  assert paths['step']['sha256']==expected
  report=json.loads((package/'REPORT.json').read_text());assert report['items'][identity]['right_handed'] is True
  assert report['thread_generation_mode']=='standard, unscaled; user 3D-print compensation refused'
  s=Part.Shape();s.read(str(package/(identity+'.step')));assert s.isValid() and len(s.Solids)==1
  shapes.append(s);records.append({'identity':identity,'assets':paths,'report_sha256':sha(package/'REPORT.json'),'manifest_sha256':sha(package/'MANIFEST.json'),'valid':True,'solids':1,'volume_mm3':s.Volume})
 screw,nut=shapes
 cases=[('phase-'+str(a),a,0) for a in [0,90,180,270]]
 for sign in [-1,1]:
  for a in [90,180,270]:cases.append(('lead-'+str(sign)+'-'+str(a),a,sign*.5*a/360))
 cases.append(('separated-control',0,10))
 report={'schema':'polari.isolated-square-thread-pair.v1','units':'mm','FreeCAD':A.Version(),'OCC':Part.OCC_VERSION,'inputs':records,'axis_convention':'Both local coordinate axes+Z coincide. Screw local shank runs−Z from underhead0; nut runs+Z from bottom0. Positive rotation is right-hand around+Z.','study_pose':{'nut_bottom_z_mm':0,'nut_top_z_mm':1.8,'screw_underhead_z_mm':4,'screw_tip_z_mm':-2,'screw_head_top_z_mm':5.65,'basis':'Explicit isolated study offset, not source joint seating or calibrated engagement.'},'pitch_mm':.5,'selected_minimum_phase':None,'fit_verified':False,'controls_support_handedness':None,'cases':[],'limits':['Geometry-only isolated actual WB pair; no rear-frame assembly pose or clearance claim.','Neither native empty common nor missing sampled witness establishes no overlap.','Coarse phases and explicit sign hypotheses; no exhaustive phase optimization.','No tolerance class, force, friction, preload, material or manufacturing acceptance.']}
 def save():
  temp=out/'REPORT.tmp';temp.write_text(json.dumps(report,indent=2)+'\n');temp.replace(out/'REPORT.json')
 # Precompute a sparse deterministic probe grid inside internal thread material.
 probes=[]
 for z in [.2,.35,.5,.65,.8,.95,1.1,1.25,1.4,1.55]:
  for radius in [1.28,1.35,1.42,1.49]:
   for deg in [0,45,90,135,180,225,270,315]:
    a=math.radians(deg);p=A.Vector(radius*math.cos(a),radius*math.sin(a),z)
    if nut.isInside(p,1e-8,False):probes.append(p)
 report['witness_probe_policy']={'candidate_grid_points':320,'nut_material_points':len(probes),'inside_tolerance_mm':1e-8,'required_boundary_margin_mm':1e-6,'missing_witness_means':'inconclusive, not clearance'}
 for name,angle,dz in cases:
  pose=A.Placement(A.Vector(0,0,4+dz),A.Rotation(A.Vector(0,0,1),angle));s=screw.copy();s.Placement=pose
  case={'id':name,'phase_degrees':angle,'axial_increment_mm':dz,'screw_local_to_world_rowmajor':list(pose.toMatrix().A),'nut_local_to_world_rowmajor':list(A.Matrix().A),'status':'running'}
  report['cases'].append(case);save();start=time.monotonic()
  witness=None
  for p in probes:
   if s.isInside(p,1e-8,False):
    margins=[Part.Vertex(p).distToShape(Part.makeCompound(q.Faces))[0] for q in [s,nut]]
    if min(margins)>1e-6:witness={'point_mm':list(p),'boundary_margins_mm':margins};break
  case['strict_interior_witness']=witness
  try:
   common=s.common(nut);case['common']={'valid':common.isValid(),'null':common.isNull(),'volume_mm3':common.Volume,'solids':len(common.Solids)}
   case['suspicious_false_empty']=bool(witness and common.Volume<1e-8)
  except Exception as e:case['common']={'error':repr(e)};case['suspicious_false_empty']=None
  case['elapsed_seconds']=time.monotonic()-start;case['status']='complete';save();print('PAIR_CASE',name,case.get('common'),bool(witness),flush=True)
  if name=='phase-0':
   doc=A.newDocument('IsolatedM3x6SquareNut')
   for key,shape in [('Screw',s),('Nut',nut)]:o=doc.addObject('Part::Feature',key);o.Shape=shape
   doc.recompute();doc.saveAs(str(out/'Isolated_pair_phase0.FCStd'));Part.export(doc.Objects,str(out/'Isolated_pair_phase0.step'));A.closeDocument(doc.Name)
 separated=report['cases'][-1];assert separated['common'].get('valid') and separated['common']['volume_mm3']<1e-8 and separated['strict_interior_witness'] is None
 report['status']='completed';save()
 print('SQUARE_THREAD_PAIR_COMPLETE',len(report['cases']),flush=True)
if os.environ.get('CHASSIS_SQUARE_PAIR_ROOT'):build(os.environ['CHASSIS_SQUARE_PAIR_ROOT'])
