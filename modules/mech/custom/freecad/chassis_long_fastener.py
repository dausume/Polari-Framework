"""Editable out-of-range M3x35 engineering candidate using pinned WB custom length.

Run FreeCADCmd with CHASSIS_LONG_OUT and CHASSIS_LONG_WB. No main dependencies,
canonical variants or standard-conformance claim. Head underside z0, tip -35.
"""
import os,sys,json,math,traceback
from pathlib import Path
if hasattr(os,'sched_getaffinity'):os.sched_setaffinity(0,sorted(os.sched_getaffinity(0))[:2])
sys.path.insert(0,str(Path(__file__).resolve().parent))
from chassis_fasteners import setup_workbench,sha,geometry,pitch_probe,_save_check,PIN

def build(out,wb):
 import FreeCAD as A
 import Part,MeshPart
 root,source=setup_workbench(wb)
 from FastenersCmd import FSScrewObject
 from FastenerBase import FSParam,FSCacheRemoveThreaded
 if FSParam.GetInt('ScrewToolbarThreadGeneration',0)!=0:raise ValueError('Scaled thread mode refused')
 out=Path(out);out.mkdir(parents=True,exist_ok=True)
 report={'schema':'polari.long-fastener-native.v1','status':'pending','source_commit':PIN,'engine_version':A.Version(),'units':'mm','candidate_variant':'study-button-M3x35-b18','standard_conformant':False,'note':'ISO7380-1 M3 range ends30;35customlength is engineering exception. No source installed grip, material, torque, fit or strength claim. Full-threaded alternative unresolved.','source_hashes':{n:sha(root/n) for n in ['FastenersCmd.py','FsFunctions/FSmakeButtonHeadScrew.py','FsData/iso7380def.csv']},'thread_mode':'standard unscaled RH','algorithm':'WB uses b18 because length-r>b; translates blind cutter by -(length-b)=-17. Physical manufactured runout/engagement remains unknown.'}
 (out/'REPORT.json').write_text(json.dumps(report,indent=2)+'\n')
 print('STAGE create proxy',flush=True)
 doc=A.newDocument('LongFastenerStudy');obj=doc.addObject('Part::FeaturePython','Fastener');FSScrewObject(obj,'ISO7380-1',None)
 obj.Diameter='M3';doc.recompute();obj.Length='Custom';obj.LengthCustom=35;obj.Thread=True
 if hasattr(obj,'LeftHanded'):obj.LeftHanded=False
 obj.addProperty('App::PropertyString','EngineeringScope','Polari');obj.EngineeringScope=report['note']
 print('STAGE threaded recompute',flush=True)
 doc.recompute();print('STAGE geometry',flush=True);assert obj.Length=='Custom' and abs(obj.LengthCustom.Value-35)<1e-9
 shape=obj.Shape;rec=geometry(shape);assert rec['valid'] and rec['solids']==1
 assert abs(rec['bounds_mm'][2]+35)<1e-5 and abs(rec['bounds_mm'][5]-1.65)<1e-5
 print('STAGE pitch line',flush=True)
 rec['thread_pitch']=pitch_probe(shape,-34.5,-17.5)
 # Independent material samples at flank radius: shank stays solid at all
 # angles away from fillet/runout; threaded portion must alternate.
 print('STAGE shank controls',flush=True)
 radius=1.35;shank=[]
 for z in [-1,-5,-10,-15,-16.5]:
  for k in range(12):
   t=k*math.pi/6;inside=shape.isInside(A.Vector(radius*math.cos(t),radius*math.sin(t),z),1e-7,False);shank.append(inside)
 assert all(shank),'Expected unthreaded underhead region is cut'
 print('STAGE onset controls',flush=True)
 samples=[]
 for i in range(61):
  z=-18+i*.025;inside=shape.isInside(A.Vector(radius,0,z),1e-7,False);samples.append([z,bool(inside)])
 thread_samples=[bool(shape.isInside(A.Vector(radius,0,-21+i*.025),1e-7,False)) for i in range(41)]
 assert any(thread_samples) and not all(thread_samples)
 flank_absent=[z for z,v in samples if not v and -34.5<z<-1]
 rec['axial_sampling']={'radius_mm':radius,'step_mm':.025,'classification_tolerance_mm':1e-7,'unthreaded_region_samples':len(shank),'all_unthreaded_samples_inside':True,'highest_flank_void_z_mm':max(flank_absent),'samples':samples,'limitation':'Sampled cutting onset and periodic flank intervals, not continuous manufactured thread/runout length proof.'}
 # Geometric tests support the declared WB b18 cutter placement; no assertion
 # that all18mm is usable engagement (chamfer and runout excluded).
 assert -18 < max(flank_absent) < -16.5
 report['candidate_binding_qualification']='Nominal algorithm b18/cutter placement and sampled partial thread verified; usable engagement unknown'
 obj.addProperty('App::PropertyString','CandidateVariant','Polari');obj.CandidateVariant=report['candidate_variant']
 print('STAGE export/reopen',flush=True)
 _save_check(doc,obj,out,report['candidate_variant'],rec,MeshPart,Part,A)
 # Native custom length edit has a new artifact, leaving35mm primary frozen.
 print('STAGE parameter edit',flush=True)
 edit=A.openDocument(str(out/(report['candidate_variant']+'.FCStd')));target=edit.getObject('Fastener');FSCacheRemoveThreaded();target.LengthCustom=36;target.touch();edit.recompute()
 changed=geometry(target.Shape);assert changed['valid'] and changed['solids']==1 and abs(changed['bounds_mm'][2]+36)<1e-5
 changed['pitch_probe']=pitch_probe(target.Shape,-35.5,-18.5)
 target.CandidateVariant=''
 target.EngineeringScope='Unbound36mm custom length edit diagnostic; not the35mm catalog study variant. No fit/standard claim.'
 edit.saveAs(str(out/'editable-length36-study.FCStd'));A.closeDocument(edit.Name)
 report.update(status='passed',geometry=rec,parameter_edit={'property':'LengthCustom','before_mm':35,'after_mm':36,'geometry':changed},mesh_parameters={'linear_deflection_mm':.025,'angular_deflection_rad':.15,'relative':False},fit_approved=False)
 (out/'REPORT.json').write_text(json.dumps(report,indent=2)+'\n')
 (out/'MANIFEST.json').write_text(json.dumps({'source_commit':PIN,'generator_sha256':sha(__file__),'helper_sha256':sha(Path(__file__).with_name('chassis_fasteners.py')),'files':{p.name:sha(p) for p in out.iterdir() if p.is_file() and p.suffix in ['.FCStd','.step','.stl','.json'] and p.name!='MANIFEST.json'}},indent=2)+'\n')
 print('LONG_FASTENER_PASS',flush=True)

if os.environ.get('CHASSIS_LONG_OUT'):
 try:build(os.environ['CHASSIS_LONG_OUT'],os.environ['CHASSIS_LONG_WB'])
 except Exception:
  out=Path(os.environ['CHASSIS_LONG_OUT']);out.mkdir(parents=True,exist_ok=True)
  (out/'FAILURE.txt').write_text(traceback.format_exc());traceback.print_exc();raise
