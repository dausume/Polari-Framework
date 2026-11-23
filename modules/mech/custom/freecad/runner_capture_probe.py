"""@module mech.custom.freecad.runner_capture_probe
CX-035 native T-slot runner capture prototype, before desk integration.
CX035_RUNNER_OUT selects the output directory. Run with FreeCADCmd.
"""
import hashlib,json,os,platform,re,sys
from datetime import datetime,timezone
from pathlib import Path


def main():
    import FreeCAD as A
    import Part
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from native_extrusions import build as extrusion
    from native_runner import build as runner
    root=Path(__file__).resolve().parents[1]/'reference'
    inp=root/'mfx-1/INPUT.json';data=json.loads(inp.read_text())
    dims=data['variants']['extrusion-2020-L300']['variant']['dims_json']
    out=Path(os.environ.get('CX035_RUNNER_OUT',str(root/'runner-capture')));out.mkdir(parents=True,exist_ok=True)
    doc=A.newDocument('RunnerCapture');sheet=doc.addObject('Spreadsheet::Sheet','Parameters')
    values={'RailLength':300,'RiderLength':133,'Clearance':.5,'HeadWidth':8,'HeadThickness':1,'ShoeWidth':14,'ShoeThickness':2.5}
    values.update({'Profile_'+k:dims[k] for k in ['W','H','sq','cw','cwi','t','st','f','d1']})
    for i,(name,value) in enumerate(values.items(),1):
        sheet.set('A'+str(i),name);sheet.set('B'+str(i),str(value));sheet.setAlias('B'+str(i),name)
    doc.recompute()
    rail_group=doc.addObject('App::Part','Rail');p={k:'Parameters.Profile_'+k for k in ['W','H','sq','cw','cwi','t','st','f','d1']};p['L']='Parameters.RailLength'
    rail=extrusion(doc,rail_group,p)
    rider_group=doc.addObject('App::Part','Rider')
    p={k:'Parameters.'+v for k,v in {'W':'Profile_W','cw':'Profile_cw','t':'Profile_t','L':'RiderLength','clearance':'Clearance','head_width':'HeadWidth','head_thickness':'HeadThickness','shoe_width':'ShoeWidth','shoe_thickness':'ShoeThickness'}.items()}
    rider=runner(doc,rider_group,p)
    def measure(dx=0,dy=0,dz=0):
        doc.recompute();a=rail.Shape;b=rider.Shape.copy();b.translate(A.Vector(dx,dy,dz))
        assert a.isValid() and b.isValid() and len(a.Solids)==len(b.Solids)==1
        return {'displacement_mm':[dx,dy,dz],'gap_mm':a.distToShape(b)[0],'overlap_mm3':a.common(b).Volume,
                'rail_volume_mm3':a.Volume,'rider_volume_mm3':b.Volume}
    travel=[measure(dz=z) for z in [0,125,250]]
    assert all(r['overlap_mm3']<1e-7 and r['gap_mm']>.49 for r in travel)
    controls={name:measure(*d) for name,d in [('outward',(0,1,0)),('inward',(0,-1,0)),('lateral',(1,0,0)),('outward_at_250',(0,1,250))]}
    assert all(r['overlap_mm3']>1e-7 for r in controls.values())
    sheet.set(sheet.getCellFromAlias('Clearance'),'.25');edited=measure();assert edited['overlap_mm3']<1e-7 and edited['gap_mm']>.24
    sheet.set(sheet.getCellFromAlias('Clearance'),'.5');assert measure()==travel[0]
    for obj in doc.Objects:
        obj.addProperty('App::PropertyString','PolariRow','Polari')
        obj.PolariRow='MechPartVariant:extrusion-2020-L300' if obj in rail_group.Group or obj==rail_group else 'proposed:UHMWPE-slot-runner'
        if obj.ViewObject:obj.ViewObject.Visibility=False
    for obj in (rail_group,rail,rider_group,rider):
        if obj.ViewObject:obj.ViewObject.Visibility=True
    doc.saveAs(str(out/'runner-capture.FCStd'))
    Part.export([rail,rider],str(out/'runner-capture.step'))
    step=out/'runner-capture.step';text,n=re.subn(r"(FILE_NAME\('Open CASCADE Shape Model',')[^']+",r'\g<1>2000-01-01T00:00:00',step.read_text(),count=1);assert n==1;step.write_text(text)
    imported=Part.Shape();imported.read(str(step));assert imported.isValid() and len(imported.Solids)==2
    report={'travel_samples':travel,'transverse_capture_controls':controls,'clearance_edit_025':edited,
            'parameters':values,'basis':{'profile':'catalogue E2020 source dimensions','rider_length':'derived from desk default drawer depth: 3*42+2*3+2*0.5 mm',
            'clearance_head_shoe':'design knobs; no manufacturing or load rating','material':'UHMWPE requested role; process and friction unresolved'},
            'engaged_length_at_250_mm':50,'step_reimport_valid':True,'step_reimport_solids':len(imported.Solids),
            'scope':'Geometric clearance and collision under selected transverse displacements; not force, elastic deformation, lifetime, fastener, print-process or end-stop proof',
            'engine_version':A.Version(),'gui_verified':False}
    A.closeDocument(doc.Name);doc=A.openDocument(str(out/'runner-capture.FCStd'));doc.recompute()
    report['restore_rider_volume_delta_mm3']=abs(doc.RunnerSolid.Shape.Volume-travel[0]['rider_volume_mm3']);assert report['restore_rider_volume_delta_mm3']<1e-7
    A.closeDocument(doc.Name)
    (out/'COMPARE.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    reference={'date':datetime.now(timezone.utc).isoformat(),'machine':platform.node(),'engine_version':A.Version(),
               'script_sha256':sha(Path(__file__)),'input_sha256':sha(inp),
               'dependencies_sha256':{n:sha(Path(__file__).with_name(n)) for n in ['native_runner.py','native_extrusions.py']},
               'files':{p.name:{'sha256':sha(p),'bytes':p.stat().st_size} for p in out.iterdir() if p.name in ['COMPARE.json','runner-capture.FCStd','runner-capture.step']},'gui_verified':False}
    (out/'REFERENCE.json').write_text(json.dumps(reference,indent=2,sort_keys=True)+'\n')
    print('RUNNER_CAPTURE_PASS',json.dumps(report),flush=True)


main()
