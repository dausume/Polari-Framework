"""@module mech.custom.freecad.fasteners_workbench
CX-035 pinned Fasteners WB comparison, preserving its actual document proxy.
CX035_FASTENERS_OUT=dir FreeCADCmd this.py. Requires user Mod/Fasteners install.
"""
import hashlib,json,os,platform,re,sys
from pathlib import Path
from datetime import datetime,timezone


def main():
    import FreeCAD as A
    import Part
    root=Path(A.getUserAppDataDir())/'Mod/Fasteners';source=json.loads((root/'SOURCE.json').read_text())
    assert source['commit']=='fddd07af422b7d3a69098b32333711c5eeae184c'
    for name,meta in source['files'].items():
        assert hashlib.sha256((root/name).read_bytes()).hexdigest()==meta['sha256'],name
    sys.path.insert(0,str(root));from FastenersCmd import FSScrewObject
    from FastenerBase import FsData,FsTitles
    out=Path(os.environ['CX035_FASTENERS_OUT']);out.mkdir(parents=True,exist_ok=True)
    inp=Path(__file__).parent.parent/'reference/mfx-1/INPUT.json';data=json.loads(inp.read_text())
    # Input is the fixture itself, not the outer fixture-export bundle.
    variant=data['variants']['iso4762-M4x10'];dims=variant['variant']['dims_json']
    doc=A.newDocument('FastenersWorkbench');objects=[];records={}
    def bbox(b):return [b.XLength,b.YLength,b.ZLength]
    for threaded in [False,True]:
        name='M4x10Threaded' if threaded else 'M4x10Unthreaded';o=doc.addObject('Part::FeaturePython',name);FSScrewObject(o,'ISO4762',None)
        o.Diameter='M4';o.Length=str(dims['L']);o.Thread=threaded;o.LeftHanded=False;doc.recompute();s=o.Shape
        assert not s.isNull() and s.isValid() and len(s.Solids)==1
        for key,v in [('PolariRow','MechPartVariant:iso4762-M4x10'),('PolariVariant','iso4762-M4x10'),('PolariFeature','')]:o.addProperty('App::PropertyString',key,'Polari');setattr(o,key,v)
        records[name]={'volume_mm3':s.Volume,'bbox_mm':bbox(s.optimalBoundingBox()),'ordinary_bbox_mm':bbox(s.BoundBox),'valid':s.isValid(),'solids':len(s.Solids),'threaded':threaded};objects.append(o)
    native_path=Path(__file__).parent.parent/'reference/mfx-1/COMPARE.json';native=json.loads(native_path.read_text())['geometry']['screw-1']
    rows=[]
    for name,rec in records.items():
        err=abs(native['volume_mm3']-rec['volume_mm3'])/rec['volume_mm3'];rows.append({'case':name,'polari_parameter_model':native,'workbench':rec,'relative_volume_error':err,'tolerance':0.01,'verdict':'match' if err<=0.01 else 'different','note':'Native probe now includes the WB smooth-profile rounding, chamfers and drilled socket using native editable features. Its threads remain cosmetic; the threaded WB case is intentionally a different detail level.'})
    table=dict(zip(FsTitles['ISO4762def'],FsData['ISO4762def']['M4']))
    report={'variant':'iso4762-M4x10','records':records,'comparisons':rows,'catalogue_dims':dims,'workbench_dimension_table':table,'corrected_catalogue_rows':[],
        'bounding_box_note':'Ordinary BoundBox is conservative for curved surfaces. optimalBoundingBox reports the tight 7x7x14-mm envelope; using the conservative box would create a false head-diameter mismatch.',
        'gui_verified':False,'remaining':'Smooth screw geometry comparison passes if its recorded relative error is within 1%; modeled-thread and GUI equivalence remain unverified.'}
    doc.recompute();doc.saveAs(str(out/'fasteners.FCStd'));Part.export(objects,str(out/'fasteners.step'))
    step=out/'fasteners.step';s,n=re.subn(r"(FILE_NAME\('Open CASCADE Shape Model',')[^']+",r'\g<1>2000-01-01T00:00:00',step.read_text(),count=1);assert n==1;step.write_text(s)
    imported=Part.Shape();imported.read(str(step));report['step_reimport']={'valid':imported.isValid(),'solids':len(imported.Solids),'volume_mm3':imported.Volume,'sum_parts_mm3':sum(r['volume_mm3'] for r in records.values())}
    A.closeDocument(doc.Name);doc=A.openDocument(str(out/'fasteners.FCStd'));doc.recompute();report['restore_volumes_match']=all(abs(doc.getObject(k).Shape.Volume-v['volume_mm3'])<1e-7 for k,v in records.items());assert report['restore_volumes_match'];A.closeDocument(doc.Name)
    (out/'COMPARE.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');(out/'SOURCE.json').write_bytes((root/'SOURCE.json').read_bytes());(out/'INPUT.json').write_text(json.dumps(variant,indent=2,sort_keys=True)+'\n')
    ref={'engine_version':A.Version(),'date':datetime.now(timezone.utc).isoformat(),'machine':platform.node(),'workbench_commit':source['commit'],'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'native_reference_sha256':hashlib.sha256(native_path.read_bytes()).hexdigest(),'gui_verified':False,'step_normalization':'FILE_NAME timestamp only -> 2000-01-01T00:00:00','files':{p.name:{'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'bytes':p.stat().st_size} for p in out.iterdir() if p.name in ['INPUT.json','SOURCE.json','COMPARE.json','fasteners.FCStd','fasteners.step']}}
    (out/'REFERENCE.json').write_text(json.dumps(ref,indent=2)+'\n');print('FASTENERS_COMPLETE',json.dumps(records))

if os.environ.get('CX035_FASTENERS_OUT'):main()
