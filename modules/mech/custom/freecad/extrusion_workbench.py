"""@module mech.custom.freecad.extrusion_workbench
CX035_EXTRUSION_WB_OUT=dir FreeCADCmd this.py.
Independent bundled BIM T-slot generator versus native catalogue E2020.
"""
import hashlib,json,math,os,platform,re,sys
from pathlib import Path
from datetime import datetime,timezone

def main():
    import FreeCAD as A
    import Part,ArchProfile
    root=Path(__file__).parent.parent;out=Path(os.environ['CX035_EXTRUSION_WB_OUT']);out.mkdir(parents=True,exist_ok=True)
    inp=root/'reference/mfx-1/INPUT.json';dims=json.loads(inp.read_text())['variants']['extrusion-2020-L300']['variant']['dims_json']
    native_path=root/'reference/mfx-1/COMPARE.json';native=json.loads(native_path.read_text())['geometry']['beam']
    preset=next(p for p in ArchProfile.readPresets() if p[2]=='T-slot20x20')
    mapped=[0,'T-slot','Catalogue E2020 parameters','TSLOT',dims['W'],dims['cw'],dims['t'],dims['cwi'],
            (dims['W']-dims['sq'])/2,dims['sq'],abs(dims['d1']),dims['f']]
    doc=A.newDocument('ExtrusionWorkbench');records={};objects=[];profiles=[]
    def metrics(o):
        s=o.Shape;b=s.optimalBoundingBox();assert s.isValid() and len(s.Solids)==1
        return {'volume_mm3':s.Volume,'bbox_mm':[b.XLength,b.YLength,b.ZLength],'valid':True,'solids':1}
    for i,(name,values) in enumerate([('Preset2020',preset),('CatalogueParameters',mapped)]):
        p=doc.addObject('Part::FeaturePython',name+'Profile');ArchProfile._ProfileTSLOT(p,values)
        e=doc.addObject('Part::Extrusion',name);e.Base=p;e.DirMode='Normal';e.LengthFwd=dims['L'];e.Solid=True;e.Placement.Base.x=i*30
        doc.recompute();records[name]={'profile':values,'measured':metrics(e)};objects.append(e);profiles.append(p)
        for obj in [p,e]:
            obj.addProperty('App::PropertyString','PolariRow','Polari');obj.PolariRow='MechPartVariant:extrusion-2020-L300' if i else 'reference:BIM:T-slot20x20'
    baseline=metrics(objects[1]);p=profiles[1]
    original_f,original_d=float(p.FilletRadius),float(p.TnutSlotDepth)
    p.FilletRadius=original_f+1;p.TnutSlotDepth=original_d+1;doc.recompute();ignored=metrics(objects[1])
    assert ignored==baseline
    p.FilletRadius=original_f;p.TnutSlotDepth=original_d;doc.recompute();assert metrics(objects[1])==baseline
    comparisons=[]
    for name,record in records.items():
        wb=record['measured'];err=abs(native['volume_mm3']-wb['volume_mm3'])/wb['volume_mm3']
        comparisons.append({'case':name,'polari_native':native,'workbench':wb,'relative_volume_error':err,'tolerance':0.01,
                            'volume_verdict':'match' if err<=.01 else 'diverges',
                            'identity_verdict':'different-profile' if name=='Preset2020' else 'different-generator-detail'})
    corner_delta=4*(1-math.pi/4)*dims['f']**2*dims['L']
    measured_delta=baseline['volume_mm3']-native['volume_mm3']
    assert abs(measured_delta-corner_delta)<1e-7
    doc.saveAs(str(out/'extrusion-workbench.FCStd'));Part.export(objects,str(out/'extrusion-workbench.step'))
    step=out/'extrusion-workbench.step';s,n=re.subn(r"(FILE_NAME\('Open CASCADE Shape Model',')[^']+",r'\g<1>2000-01-01T00:00:00',step.read_text(),count=1);assert n==1;step.write_text(s)
    imp=Part.Shape();imp.read(str(step));assert imp.isValid() and len(imp.Solids)==2
    A.closeDocument(doc.Name);doc=A.openDocument(str(out/'extrusion-workbench.FCStd'));doc.recompute()
    for name,r in records.items():assert abs(doc.getObject(name).Shape.Volume-r['measured']['volume_mm3'])<1e-7
    A.closeDocument(doc.Name)
    report={'engine_version':A.Version(),'generator':'Bundled BIM ArchProfile._ProfileTSLOT + Part::Extrusion',
            'records':records,'comparisons':comparisons,
            'corner_rounding_delta':{'measured_mm3':measured_delta,'analytic_mm3':corner_delta,'formula':'4*(1-pi/4)*f^2*L','tolerance_mm3':1e-7,'verdict':'match'},'unused_property_control':{'FilletRadius_mm':[original_f,original_f+1],
            'TnutSlotDepth_mm':[original_d,original_d+1],'before':baseline,'after':ignored,'verdict':'no-geometric-effect'},
            'parameter_mapping':{'Size':'W','SlotSize':'cw','WallThickness':'t','TnutSlotWidth':'cwi','TnutSlotDepth':'(W-sq)/2; unused by generator','CoreSize':'sq','HoleDiameter':'abs(d1)','FilletRadius':'f; unused by generator'},
            'limitations':['Preset2020 is not source-identical to NopSCADlib E2020; equal outer dimensions are insufficient.',
              'BIM ties spar geometry to WallThickness and does not implement its FilletRadius or TnutSlotDepth inputs.',
              'Mapped E2020 volume differs exactly by the omitted four corner fillets; volume gate passes, exact shape identity and GUI equivalence are not claimed.'],
            'step_valid_solids':2,'saved_volumes_match':True,'gui_verified':False,'corrected_catalogue_rows':[]}
    (out/'COMPARE.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    files=[Path(ArchProfile.__file__),next(Path(p) for p in ArchProfile.profilefiles if Path(p).exists() and 'share' in str(p))]
    source={'repository':'https://github.com/FreeCAD/FreeCAD','commit':A.Version()[-1],
            'license':'LGPL-2.1-or-later','license_statement':'ArchProfile.py SPDX header and FreeCAD distribution licence',
            'files':{str(p):{'sha256':sha(p),'bytes':p.stat().st_size} for p in files}}
    (out/'SOURCE.json').write_text(json.dumps(source,indent=2,sort_keys=True)+'\n')
    ref={'engine_version':A.Version(),'date':datetime.now(timezone.utc).isoformat(),'machine':platform.node(),'script_sha256':sha(Path(__file__)),
         'input_sha256':sha(inp),'native_compare_sha256':sha(native_path),
         'files':{n:{'sha256':sha(out/n),'bytes':(out/n).stat().st_size} for n in ['COMPARE.json','SOURCE.json','extrusion-workbench.FCStd','extrusion-workbench.step']}}
    (out/'REFERENCE.json').write_text(json.dumps(ref,indent=2,sort_keys=True)+'\n');print('EXTRUSION_WB_PASS',json.dumps(comparisons))

try:main()
except Exception:
    import traceback;traceback.print_exc();raise
