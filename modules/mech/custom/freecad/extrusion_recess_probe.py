"""@module mech.custom.freecad.extrusion_recess_probe
Native E2020t face-recess geometry and unchanged E2020/E2040 controls.
CX035_RECESS_OUT selects the output directory. Run under FreeCADCmd.
"""
import hashlib,json,os,platform,re,sys
from datetime import datetime,timezone
from pathlib import Path


def main():
    import FreeCAD as A
    import Part
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from native_extrusions import build
    root=Path(__file__).resolve().parents[1]/'reference'
    catalogue=root/'extrusion-profiles/CATALOGUE.json';rows=json.loads(catalogue.read_text())['variants']
    old2040=root/'mfx-3/INPUT.json';v2040=json.loads(old2040.read_text())['variants']['extrusion-2040-L300']['variant']['dims_json']
    dims=rows['extrusion-2020t-L300']['variant']['dims_json']
    out=Path(os.environ.get('CX035_RECESS_OUT',str(root/'extrusion-profiles/native')));out.mkdir(parents=True,exist_ok=True)
    doc=A.newDocument('ExtrusionRecess');sheet=doc.addObject('Spreadsheet::Sheet','Parameters')
    values={'Length':dims['L'],'RecessWidth':dims['recess'],'RecessDepth':dims['recess_depth']}
    values.update({'Profile_'+k:dims[k] for k in ['W','H','sq','cw','cwi','t','st','f','d1']})
    for i,(name,value) in enumerate(values.items(),1):
        sheet.set('A'+str(i),name);sheet.set('B'+str(i),str(value));sheet.setAlias('B'+str(i),name)
    doc.recompute();finals=[];shapes={}
    for index,(name,vd,recess) in enumerate([('E2020',rows['extrusion-2020-L300']['variant']['dims_json'],False),('E2040',v2040,False),('E2020tRaw',dims,False),('E2020t',dims,True)]):
        group=doc.addObject('App::Part',name);group.Placement.Base.x=index*50
        if name.startswith('E2020t'):
            p={k:'Parameters.Profile_'+k for k in ['W','H','sq','cw','cwi','t','st','f','d1']};p['L']='Parameters.Length'
        else:p={k:str(vd[k]) for k in ['W','H','sq','cw','cwi','t','st','f','d1','L']}
        if recess:p.update(recess='Parameters.RecessWidth',recess_depth='Parameters.RecessDepth')
        shape=build(doc,group,p,cells=int(vd['cells_y']));shapes[name]=shape;finals.append((group,shape))
        for obj in group.Group:
            obj.addProperty('App::PropertyString','PolariRow','Polari');obj.PolariRow='MechPartFamily:extrusion'
            if obj.ViewObject:obj.ViewObject.Visibility=obj==shape
    def measure():
        doc.recompute();raw=shapes['E2020tRaw'].Shape;cut=shapes['E2020t'].Shape
        assert all(o.Shape.isValid() and len(o.Shape.Solids)==1 for o in shapes.values()), {n:(o.Shape.isValid(),len(o.Shape.Solids)) for n,o in shapes.items()}
        expected=4*(float(sheet.RecessWidth)-dims['cw'])*float(sheet.RecessDepth)*float(sheet.Length)
        removed=raw.Volume-cut.Volume
        assert abs(removed-expected)<1e-6
        return {'length_mm':float(sheet.Length),'recess_width_mm':float(sheet.RecessWidth),'recess_depth_mm':float(sheet.RecessDepth),
                'raw_volume_mm3':raw.Volume,'recessed_volume_mm3':cut.Volume,'removed_volume_mm3':removed,'analytic_removed_mm3':expected,
                'tolerance_mm3':1e-6,'verdict':'match','bbox_mm':[cut.BoundBox.XLength,cut.BoundBox.YLength,cut.BoundBox.ZLength]}
    baseline=measure();sheet.set(sheet.getCellFromAlias('RecessDepth'),'.25');half_depth=measure()
    sheet.set(sheet.getCellFromAlias('RecessDepth'),str(dims['recess_depth']));sheet.set(sheet.getCellFromAlias('Length'),'500');longer=measure()
    sheet.set(sheet.getCellFromAlias('Length'),str(dims['L']));restored=measure();assert abs(restored['recessed_volume_mm3']-baseline['recessed_volume_mm3'])<1e-7
    controls={}
    for name,relative,key in [('E2020','mfx-1/COMPARE.json','beam'),('E2040','mfx-3/COMPARE.json','cabinet')]:
        previous=json.loads((root/relative).read_text())['geometry'][key]['volume_mm3'];current=shapes[name].Shape.Volume
        assert abs(current-previous)<1e-7
        controls[name]={'previous_volume_mm3':previous,'current_volume_mm3':current,'tolerance_mm3':1e-7,'verdict':'match'}
    model=out/'extrusion-recess.FCStd';doc.saveAs(str(model));exports=[]
    for group,shape in finals:
        obj=doc.addObject('Part::Feature','Export');solid=shape.Shape.copy();solid.Placement=group.Placement*solid.Placement;obj.Shape=solid;exports.append(obj)
    Part.export(exports,str(out/'extrusion-recess.step'))
    step=out/'extrusion-recess.step';text,n=re.subn(r"(FILE_NAME\('Open CASCADE Shape Model',')[^']+",r'\g<1>2000-01-01T00:00:00',step.read_text(),count=1);assert n==1;step.write_text(text)
    imported=Part.Shape();imported.read(str(step));assert imported.isValid() and len(imported.Solids)==4
    tip_name=shapes['E2020t'].Name;A.closeDocument(doc.Name);doc=A.openDocument(str(model));doc.recompute()
    delta=abs(doc.getObject(tip_name).Shape.Volume-baseline['recessed_volume_mm3']);assert delta<1e-7;A.closeDocument(doc.Name)
    report={'default':baseline,'half_depth_control':half_depth,'catalogue_L500':longer,'restored':restored,'unrecessed_controls':controls,
            'step_reimport_valid':True,'step_solids':4,'restore_volume_delta_mm3':delta,
            'scope':'Source-derived native E2020t positive-square core, circular bore and face recesses; independent OpenSCAD/workbench equivalence remains unverified',
            'engine_version':A.Version(),'gui_verified':False}
    (out/'COMPARE.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    source=Path(__file__).resolve().parents[1]/'upstream/nopscadlib-00ec289/vitamins/extrusion.scad'
    reference={'date':datetime.now(timezone.utc).isoformat(),'machine':platform.node(),'engine_version':A.Version(),
               'script_sha256':sha(Path(__file__)),'helper_sha256':sha(Path(__file__).with_name('native_extrusions.py')),
               'source_geometry_sha256':sha(source),'catalogue_sha256':sha(catalogue),'control_input_sha256':sha(old2040),
               'files':{p.name:{'sha256':sha(p),'bytes':p.stat().st_size} for p in out.iterdir() if p.name in ['COMPARE.json','extrusion-recess.FCStd','extrusion-recess.step']}}
    (out/'REFERENCE.json').write_text(json.dumps(reference,indent=2,sort_keys=True)+'\n')
    print('RECESS_PROBE_PASS',json.dumps(report),flush=True)


try:
    main()
except Exception:
    import traceback
    traceback.print_exc()
    raise
