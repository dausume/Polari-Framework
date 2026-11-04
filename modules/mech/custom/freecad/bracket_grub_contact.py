"""@module mech.custom.freecad.bracket_grub_contact
CX035_GRUB_OUT=directory FreeCADCmd this.py.
Actual ISO4026 WB screws against the recorded native E2020t corner.
"""
import hashlib,json,os,platform,re,sys
from pathlib import Path
from datetime import datetime,timezone

def main():
    import FreeCAD as A
    import Part
    root=Path(__file__).parent.parent
    wb=Path(A.getUserAppDataDir())/'Mod/Fasteners';source=json.loads((wb/'SOURCE.json').read_text())
    assert source['commit']=='fddd07af422b7d3a69098b32333711c5eeae184c'
    for name,meta in source['files'].items():assert hashlib.sha256((wb/name).read_bytes()).hexdigest()==meta['sha256']
    sys.path.insert(0,str(wb));from FastenersCmd import FSScrewObject
    inp=root/'reference/bracket-slot-fit/bracket-slot-fit.FCStd'
    prior=A.openDocument(str(inp));shapes={}
    for name in ['XMember','YMember','InnerBracket']:
        group=prior.getObject(name)
        obj=next(o for o in group.Group if o.Name.startswith('RecessedExtrusion')) if name!='InnerBracket' else next(o for o in group.Group if o.Name=='BracketUnion')
        s=obj.Shape.copy();s.Placement=group.Placement*s.Placement;shapes[name]=s
    A.closeDocument(prior.Name)
    out=Path(os.environ['CX035_GRUB_OUT']);out.mkdir(parents=True,exist_ok=True)
    doc=A.newDocument('GrubContact');sheet=doc.addObject('Spreadsheet::Sheet','Parameters')
    catalogue=root/'reference/extrusion-profiles/CATALOGUE.json'
    pd=json.loads(catalogue.read_text())['variants']['extrusion-2020t-L300']['variant']['dims_json']
    bracket_ref=root/'reference/inner-brackets/COMPARE.json'
    bd=json.loads(bracket_ref.read_text())['brackets']['20']['source_values']
    depth=(pd['W']-pd['sq'])/2;offset=bd['extrusion_tab']+bd['tab_height']
    # M4x6 is the catalogue variant selected for this contact check.
    parameters=[('CoreDepth',depth),('ScrewLength',6),('Insertion',0),
                ('HolePositionX',bd['size_y']-bd['offset_b']-offset),
                ('HolePositionY',bd['size_x']-bd['offset_a']-offset)]
    for i,(name,value) in enumerate(parameters,1):
        sheet.set('A'+str(i),name);sheet.set('B'+str(i),str(value));sheet.setAlias('B'+str(i),name)
    objects={}
    for name,shape in shapes.items():
        o=doc.addObject('Part::Feature',name);o.Shape=shape;objects[name]=o
    for name,axis in [('ScrewX','y'),('ScrewY','x')]:
        o=doc.addObject('Part::FeaturePython',name);FSScrewObject(o,'ISO4026',None)
        o.Diameter='M4';doc.recompute();o.Length='6';o.Thread=False
        o.Placement.Rotation=A.Rotation(A.Vector(0,0,1),A.Vector(0,1,0) if axis=='y' else A.Vector(1,0,0))
        o.setExpression('Placement.Base.'+axis,'Parameters.ScrewLength-Parameters.CoreDepth-Parameters.Insertion')
        o.setExpression('Placement.Base.'+('x' if axis=='y' else 'y'),'Parameters.HolePosition'+name[-1])
        objects[name]=o
    doc.recompute()
    def measure():
        rows=[]
        for screw,member in [('ScrewX','XMember'),('ScrewY','YMember')]:
            a,b=objects[screw].Shape,objects[member].Shape
            rows.append({'screw':screw,'member':member,'gap_mm':a.distToShape(b)[0],
                         'overlap_mm3':a.common(b).Volume,
                         'nominal_thread_pilot_overlap_mm3':a.common(objects['InnerBracket'].Shape).Volume})
        return rows
    baseline=measure()
    assert all(r['gap_mm']<1e-7 and r['overlap_mm3']<1e-7 for r in baseline),baseline
    sheet.set('B3','1');sheet.recompute();doc.recompute();over=measure()
    assert all(r['overlap_mm3']>1 for r in over),over
    sheet.set('B3','-1');sheet.recompute();doc.recompute();withdrawn=measure()
    assert all(abs(r['gap_mm']-1)<1e-7 and r['overlap_mm3']<1e-7 for r in withdrawn),withdrawn
    sheet.set('B3','0');sheet.recompute();doc.recompute();assert measure()==baseline
    for name,o in objects.items():
        assert o.Shape.isValid() and len(o.Shape.Solids)==1
        o.addProperty('App::PropertyString','PolariRow','Polari');o.PolariRow='MechPartVariant:'+('iso4026-M4x6' if name.startswith('Screw') else 'bracket-inner-20' if name=='InnerBracket' else 'extrusion-2020t-L300 (cut reference coupon)')
    volumes={n:o.Shape.Volume for n,o in objects.items()}
    doc.saveAs(str(out/'grub-contact.FCStd'));Part.export(list(objects.values()),str(out/'grub-contact.step'))
    step=out/'grub-contact.step';s,n=re.subn(r"(FILE_NAME\('Open CASCADE Shape Model',')[^']+",r'\g<1>2000-01-01T00:00:00',step.read_text(),count=1);assert n==1;step.write_text(s)
    shape=Part.Shape();shape.read(str(step));assert shape.isValid() and len(shape.Solids)==5
    A.closeDocument(doc.Name);doc=A.openDocument(str(out/'grub-contact.FCStd'));doc.recompute()
    assert all(abs(doc.getObject(n).Shape.Volume-v)<1e-7 for n,v in volumes.items());A.closeDocument(doc.Name)
    report={'engine_version':A.Version(),'baseline':baseline,'overinsert_1mm':over,'withdraw_1mm':withdrawn,
            'parameters':dict(parameters),'volumes_mm3':volumes,'gap_tolerance_mm':1e-7,'overlap_tolerance_mm3':1e-7,'step_valid_solids':5,
            'saved_volumes_match':True,'gui_verified':False,
            'basis':'Pinned extrusion_bracket.scad screw depth=(profile width-central square)/2; standard M4x6 screw seats at core.',
            'scope':'Smooth nominal screws against native source-derived E2020t. Pilot/thread overlap is intentional, not a contact error. No thread engagement profile, preload, force, capacity or desk attachment acceptance.'}
    (out/'COMPARE.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    ref={'engine_version':A.Version(),'date':datetime.now(timezone.utc).isoformat(),'machine':platform.node(),
         'script_sha256':sha(Path(__file__)),'input_model_sha256':sha(inp),'catalogue_sha256':sha(catalogue),'bracket_reference_sha256':sha(bracket_ref),'workbench_source_manifest_sha256':sha(wb/'SOURCE.json'),
         'source_sha256':{n:sha(root/'upstream/nopscadlib-00ec289'/n) for n in ['vitamins/extrusion_bracket.scad','vitamins/extrusions.scad','vitamins/extrusion_brackets.scad']},
         'files':{n:{'sha256':sha(out/n),'bytes':(out/n).stat().st_size} for n in ['COMPARE.json','grub-contact.FCStd','grub-contact.step']}}
    (out/'REFERENCE.json').write_text(json.dumps(ref,indent=2,sort_keys=True)+'\n');print('GRUB_CONTACT_PASS',json.dumps(report))

try:main()
except Exception:
    import traceback;traceback.print_exc();raise
