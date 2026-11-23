"""Pinned standard ISO7380-1 M3x30 partial-thread candidate, existing catalog ID.

Run FreeCADCmd with CHASSIS_M3X30_OUT and CHASSIS_M3X30_WB. Reuses pinned
workbench setup, geometry, pitch and native/STEP/mesh verification helpers.
Four source occurrences belong to the existing source closure, not added stock.
"""
import json,math,os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from chassis_fasteners import setup_workbench,sha,geometry,pitch_probe,_save_check,annotate,PIN
IDENTITY='iso7380-1-M3x30'


def build(out,wb):
    import FreeCAD as A
    import Part,MeshPart,Mesh
    from_path,source=setup_workbench(wb)
    from FastenersCmd import FSScrewObject
    from FastenerBase import FsData,FsTitles,FSParam,FSCacheRemoveThreaded
    if FSParam.GetInt('ScrewToolbarThreadGeneration',0)!=0:raise ValueError('Scaled thread mode refused')
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    table=dict(zip(FsTitles['ISO7380-1def'],FsData['ISO7380-1def']['M3']))
    assert table['b']==18 and table['P']==.5
    report={'schema':'polari.chassis-fasteners-reference.v1','source_commit':PIN,'units':'mm','engine_version':A.Version(),'OCC':Part.OCC_VERSION,
        'dimension_tables':{'ISO7380-1def':table},'thread_generation_mode':'standard, unscaled; user 3D-print compensation refused',
        'source_hashes':{n:sha(from_path/n) for n in ['FsData/iso7380def.csv','FsFunctions/FSmakeButtonHeadScrew.py','FastenersCmd.py']},
        'assumptions':{'material':None,'friction':None,'tolerance':None,'preload':None,'fit_verified':False},
        'scope':'Standard-table nominal M3x30 geometry, not certification or source thread/fit equivalence. Four source occurrences are a subset of source123; no added procurement quantity.',
        'items':{},'gui_verified':False}
    doc=A.newDocument('M3x30ButtonHead');obj=doc.addObject('Part::FeaturePython','Fastener');FSScrewObject(obj,'ISO7380-1',None)
    obj.Diameter='M3';doc.recompute()
    choices=list(obj.getEnumerationsOfProperty('Length'));assert '30' in choices and '35' not in choices
    obj.Length='30';obj.Thread=True
    if hasattr(obj,'LeftHanded'):obj.LeftHanded=False
    annotate(obj,IDENTITY,'external partially threaded screw');doc.recompute()
    shape=obj.Shape;rec=geometry(shape);assert rec['valid'] and rec['solids']==1
    assert abs(rec['bounds_mm'][2]+30)<1e-5 and abs(rec['bounds_mm'][5]-1.65)<1e-5
    rec.update(workbench_type='ISO7380-1',diameter='M3',nominal_length_mm=30,thread=True,right_handed=True)
    rec['thread_pitch']=pitch_probe(shape,-29.5,-12.5)
    radius=1.35;shank=[]
    for z in [-1,-3,-6,-9,-11.5]:
        for k in range(12):
            t=.17+k*math.pi/6;shank.append(shape.isInside(A.Vector(radius*math.cos(t),radius*math.sin(t),z),1e-7,False))
    assert all(shank)
    onset=[]
    for i in range(61):
        z=-13+i*.025;onset.append([z,bool(shape.isInside(A.Vector(radius,0,z),1e-7,False))])
    voids=[z for z,inside in onset if not inside];assert voids and -13<max(voids)<-11.5
    thread=[bool(shape.isInside(A.Vector(radius,0,-16+i*.025),1e-7,False)) for i in range(41)]
    assert any(thread) and not all(thread)
    rec['partial_thread']={'basis':'Pinned WB b18, length30, length-r>b; blind cutter translation=-(30-18)=-12mm',
        'nominal_b_mm':18,'cutter_axial_translation_mm':-12,'nominal_unthreaded_underhead_length_mm':12,
        'shank_point_count':60,'all_shank_points_inside':True,'onset_samples':onset,'highest_sampled_flank_void_z_mm':max(voids),
        'thread_samples_count':41,'thread_material_and_void_observed':True,'effective_engagement_mm':None,
        'limit':'Bounded sample checks, not continuous thread/runout or manufactured engagement certification.'}
    print('M3X30_PARTIAL_THREAD_PASS',max(voids),flush=True)
    _save_check(doc,obj,out,IDENTITY,rec,MeshPart,Part,A)
    reloaded=Mesh.Mesh(str(out/(IDENTITY+'.stl')));assert reloaded.isSolid();rec['mesh']['reload_watertight']=True
    edit=A.openDocument(str(out/(IDENTITY+'.FCStd')));target=edit.getObject('Fastener');FSCacheRemoveThreaded();target.Length='25';target.PolariRow='';target.PolariVariant='';target.touch();edit.recompute()
    changed=geometry(target.Shape);assert changed['valid'] and changed['solids']==1 and abs(changed['bounds_mm'][2]+25)<1e-5
    changed['thread_pitch']=pitch_probe(target.Shape,-24.5,-7.5)
    target.PhysicalBasis='Unbound25mm parameter edit diagnostic; not the M3x30 variant. Unknown material/fit.'
    edit.saveAs(str(out/'length25-edit.FCStd'));A.closeDocument(edit.Name)
    FSCacheRemoveThreaded();edit=A.openDocument(str(out/'length25-edit.FCStd'));target=edit.getObject('Fastener');target.touch();edit.recompute()
    assert abs(target.Shape.Volume-changed['volume_mm3'])<1e-7 and target.PolariVariant=='';A.closeDocument(edit.Name)
    report['items'][IDENTITY]=rec;report['parameter_edit']={'length_mm':25,'catalog_identity_cleared':True,'cache_clear_reopen_passed':True,'geometry':changed}
    report['standard_length_choice_verified']=choices
    (out/'REPORT.json').write_text(json.dumps(report,indent=2)+'\n')
    (out/'SOURCE.json').write_text(json.dumps({'workbench_commit':PIN,'source_hashes':report['source_hashes'],'generator_sha256':sha(__file__),'helper_sha256':sha(Path(__file__).with_name('chassis_fasteners.py')),'coordinate_frame':'head undersideZ0; shank/tip negativeZ; headtop1.65; right-handed thread'},indent=2)+'\n')
    files={p.name:{'sha256':sha(p),'bytes':p.stat().st_size} for p in out.iterdir() if p.is_file() and p.suffix in ['.FCStd','.step','.stl','.json'] and p.name!='MANIFEST.json'}
    (out/'MANIFEST.json').write_text(json.dumps({'workbench_commit':PIN,'files':files},indent=2)+'\n')
    print('M3X30_COMPLETE',flush=True)

if os.environ.get('CHASSIS_M3X30_OUT'):build(os.environ['CHASSIS_M3X30_OUT'],os.environ['CHASSIS_M3X30_WB'])
