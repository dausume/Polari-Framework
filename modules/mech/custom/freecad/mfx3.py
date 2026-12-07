"""@module mech.custom.freecad.mfx3
CX-035 drawer fixture and native Assembly Motion traces.
Requires the generated mfx-2.FCStd reference for its native baseplate tree.
CX035_FIXTURE_INPUT=fixture_rows.json CX035_MFX3_OUT=dir FreeCADCmd this.py.
Drawer width/height are explicit derived/knob inputs, not pre-existing rows.
"""
import json,os,sys,hashlib,platform,re,csv
from pathlib import Path
from datetime import datetime,timezone


def main():
    import FreeCAD as A
    import Part,JointObject
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
    from native_extrusions import build as extrusion
    from freecad_motion import run_motion
    src=Path(os.environ['CX035_FIXTURE_INPUT']);data=json.loads(src.read_text());f=next(x for x in data['fixtures'] if x['assembly']['name']=='mfx-3-drawer-cassette')
    out=Path(os.environ['CX035_MFX3_OUT']);out.mkdir(parents=True,exist_ok=True)
    plate_file=Path(os.environ.get('CX035_MFX2_MODEL',str(Path(__file__).resolve().parents[1]/'reference/mfx-2/mfx-2.FCStd')))
    source=A.openDocument(str(plate_file));doc=A.newDocument('mfx3');plate=doc.copyObject(source.getObject('plate'),True);A.closeDocument(source.Name)
    sheet=doc.getObject('Parameters');asm=doc.addObject('Assembly::AssemblyObject','Assembly');asm.addObject(plate)
    shapes={'baseplate':plate.Group[-1]};parts={'baseplate':plate}
    params={};rownum=100
    for variant,entry in f['variants'].items():
        params[variant]={}
        for key,value in entry['variant']['dims_json'].items():
            if isinstance(value,(int,float)):
                rownum+=1;alias=variant.replace('-','_')+'_'+key;sheet.set('A'+str(rownum),alias);sheet.set('B'+str(rownum),str(value));sheet.setAlias('B'+str(rownum),alias);params[variant][key]='Parameters.'+alias
    for key,value in [('BoxWall',3),('BoxWidth',90),('BoxHeight',45),('BoxDepth',300)]:
        rownum+=1;sheet.set('A'+str(rownum),key);sheet.set('B'+str(rownum),str(value));sheet.setAlias('B'+str(rownum),key)
    doc.recompute()
    def box(g,l,w,h,x='0',y='0',z='0'):
        o=g.newObject('Part::Box','Block')
        for key,v in [('Length',l),('Width',w),('Height',h),('Placement.Base.x',x),('Placement.Base.y',y),('Placement.Base.z',z)]:o.setExpression(key,v)
        return o
    for inst in f['instances']:
        name=inst['name']
        if name!='baseplate':
            g=asm.newObject('App::Part',name.replace('-','_'));parts[name]=g
            if name=='cabinet':
                # Zero-valued catalogue recess fields mean no recess, not a
                # request for degenerate native cutter boxes.
                vp=params[inst['variant_ref']];vd=f['variants'][inst['variant_ref']]['variant']['dims_json']
                ep={k:vp[k] for k in ['W','H','sq','cw','cwi','t','st','f','d1','L']}
                if vd.get('recess',0)>0 and vd.get('recess_depth',0)>0:
                    ep.update(recess=vp['recess'],recess_depth=vp['recess_depth'])
                shapes[name]=extrusion(doc,g,ep,cells=int(vd['cells_y']))
            elif name.startswith('slide'):
                p=params[inst['variant_ref']];shapes[name]=box(g,p['thickness_per_side'],p['height'],p['length'],'-'+p['thickness_per_side']+'/2','-'+p['height']+'/2')
            else:
                outer=box(g,'Parameters.BoxWidth','Parameters.BoxHeight','Parameters.BoxDepth','Parameters.Pitch/2-Parameters.BoxWidth/2')
                inner=box(g,'Parameters.BoxWidth-2*Parameters.BoxWall','Parameters.BoxHeight','Parameters.BoxDepth-2*Parameters.BoxWall',
                          'Parameters.Pitch/2-Parameters.BoxWidth/2+Parameters.BoxWall','Parameters.BoxWall','Parameters.BoxWall')
                cut=g.newObject('Part::Cut','DrawerShell');cut.Base=outer;cut.Tool=inner;cut.Refine=True;shapes[name]=cut
        g=parts[name];g.Label=inst['variant_ref'] or name;g.Placement.Base=A.Vector(*json.loads(inst['placement_json'])['origin'])
        for key,v in [('PolariRow','MechPartInstance:'+name),('PolariVariant',inst['variant_ref']),('PolariFeature','')]:
            if key not in g.PropertiesList:g.addProperty('App::PropertyString',key,'Polari')
            setattr(g,key,v)
    doc.recompute()
    geometry={n:{'valid':s.Shape.isValid(),'volume_mm3':s.Shape.Volume,'solids':len(s.Shape.Solids),
                  'bbox_mm':[s.Shape.BoundBox.XLength,s.Shape.BoundBox.YLength,s.Shape.BoundBox.ZLength]} for n,s in shapes.items()}
    if not all(g['valid'] and g['solids']==1 for g in geometry.values()):raise RuntimeError(str(geometry))
    if any(abs(a-b)>1e-7 for a,b in zip(geometry['cabinet']['bbox_mm'],[20,40,300])):raise RuntimeError('Cabinet extrusion dimensions wrong')
    jg=asm.newObject('Assembly::JointGroup','Joints');ground=jg.newObject('App::FeaturePython','Grounded');JointObject.GroundedJoint(ground,parts['cabinet'])
    slider=None
    for row in f['joints']:
        j=jg.newObject('App::FeaturePython',row['name'].replace('-','_'));JointObject.Joint(j,JointObject.JointTypes.index('Slider' if row['kind']=='slider' else 'Fixed'))
        j.Detach1=j.Detach2=True
        # Explicit connector frames preserve the instance placements; tz is
        # the row's motion axis. No physical face mate is invented for blanks.
        world=A.Placement()
        for side,index in [('a',1),('b',2)]:
            p=parts[row['instance_'+side]];setattr(j,'Reference'+str(index),(p,['','']));setattr(j,'Placement'+str(index),p.Placement.inverse()*world)
        if row['kind']=='slider':
            limits=json.loads(row['limits_json']);j.EnableLengthMin=j.EnableLengthMax=True;j.LengthMin=limits['length_min'];j.LengthMax=limits['length_max'];slider=j
        j.addProperty('App::PropertyString','PolariRow','Polari');j.PolariRow='MechJoint:'+row['name']
    doc.recompute();rc=asm.solve();doc.recompute()
    bg=asm.newObject('Assembly::BomGroup','Boms');bom=bg.newObject('Assembly::BomObject','BOM');bom.onlyParts=True;bom.detailParts=False;bom.columnsNames=['Index','Name','Quantity'];doc.recompute()
    for o in doc.Objects:
        for key in ['PolariRow','PolariVariant','PolariFeature']:
            if key not in o.PropertiesList:o.addProperty('App::PropertyString',key,'Polari')
        if not o.PolariRow or o.PolariRow.startswith('MechAssembly:'):o.PolariRow='MechAssembly:mfx-3-drawer-cassette'
        if o.ViewObject:o.ViewObject.Visibility=False
    for n,g in parts.items():
        for o in g.Group:o.PolariRow=g.PolariRow;o.PolariVariant=g.PolariVariant
        if g.ViewObject:g.ViewObject.Visibility=True
        if shapes[n].ViewObject:shapes[n].ViewObject.Visibility=True
    if asm.ViewObject:asm.ViewObject.Visibility=True
    model=out/'mfx-3.FCStd'
    from native_step import regenerate, export_shapes
    regenerate(doc)
    from native_gui import save_document
    gui_state=save_document(doc,model)
    exports=[]
    for n,s in shapes.items():
        e=doc.addObject('Part::Feature','ExportShape');shape=s.Shape.copy();shape.Placement=parts[n].Placement*shape.Placement;e.Shape=shape;e.Label=parts[n].Label;exports.append(e)
    pairs=[]
    for i,a in enumerate(exports):
        for b in exports[i+1:]:
            gap=a.Shape.distToShape(b.Shape)[0];pairs.append({'a':a.Label,'b':b.Label,'gap_mm':gap,'overlap_mm3':a.Shape.common(b.Shape).Volume if gap<1e-7 else 0})
    step=out/'mfx-3.step'
    step_export=export_shapes([(parts[name].PolariRow,e.Shape) for name,e in zip(shapes,exports)],step)
    raw=step_export['sha256']
    imported=Part.Shape();imported.read(str(step))
    pla=next(m for m in data['materials'] if m['name']=='pla');density=json.loads(pla['properties_json'])['density_kg_m3']
    identities={g.Label:g.PolariVariant or n for n,g in parts.items()};counts={}
    for c in bom.getNonEmptyCells():
        if c.startswith('B') and c!='B1':
            v=identities[str(bom.get(c))];counts[v]=counts.get(v,0)+int(bom.get('C'+c[1:]))
    expected={m['ref'].removeprefix('pc-mech-'):m['quantity'] for m in json.loads(f['composition_node']['members_json'])}
    report={'acceptance':'partial: drawer dimensional knobs and catalogue envelopes, not a validated physical cassette','geometry':geometry,'solve_return':rc,
            'polari_dof':f['polari_dof'],'freecad_remaining_dof':None,'pair_geometry':pairs,
            'bom_comparison':{'polari':expected,'freecad':counts,'tolerance':0,'verdict':'pass' if counts==expected else 'diverges'},
            'mass':{'shell_volume_mm3':geometry['drawer-box']['volume_mm3'],'density_kg_m3':density,'material_row':'MechMaterialOption:pla',
                    'derived_shell_kg':geometry['drawer-box']['volume_mm3']*density['value']/1e9,'polari_box_load_kg':1.2,
                    'verdict':'different-scope','note':'Polari 1.2 kg knob includes box, front and baseplate. This mass is the shell only; do not replace the aggregate load.'},
            'step_volume_mm3':imported.Volume,'sum_part_volume_mm3':sum(g['volume_mm3'] for g in geometry.values()),
            'parameters_basis':{'BoxWall':'knob: handoff requests 3-mm PLA','BoxWidth':'derived: 84-mm baseplate plus two 3-mm walls',
                                'BoxHeight':'knob: 45 mm slide envelope; no drawer height row','BoxDepth':'cited: assembly depth_mm 300',
                                'drawer_frame':'knob: width X, open top +Y, depth Z to follow slider tz'},
            'limitations':['Slides are catalogue envelopes, not internal raceway geometry','Copied baseplate retains mfx-2 skeleton/magnet-support gap',
                           'Seed placements and empty mate features do not define a physically fitted cassette','No GUI, workbench or remaining-DOF report acceptance']}
    A.closeDocument(doc.Name)
    report['motion_files']=[]
    for index,formula in enumerate(['100*time','50*sin(time)','10*time+20*time^2']):
        d=A.openDocument(str(model));a=d.getObject('Assembly');j=d.getObject('mfx_3_slide');moving=d.getObject('drawer_box')
        run_motion(d,a,j,moving,formula,1.5,.1)
        name=f'motion-{index}.csv'
        with (out/name).open('w',newline='') as handle:
            w=csv.DictWriter(handle,fieldnames=['frame','t_s','x','y','z']);w.writeheader()
            for frame in range(a.numberOfFrames()):
                a.updateForFrame(frame);v=moving.Placement.Base;w.writerow({'frame':frame,'t_s':'' if frame==0 else (frame-1)*.1,'x':v.x,'y':v.y,'z':v.z})
        report['motion_files'].append({'formula':formula,'csv':name,'frames':a.numberOfFrames()});A.closeDocument(d.Name)
    (out/'COMPARE.json').write_text(json.dumps(report,indent=2)+'\n');(out/'INPUT.json').write_text(json.dumps(f,indent=2)+'\n')
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    ref={'engine_version':A.Version(),'machine':platform.node(),'date':datetime.now(timezone.utc).isoformat(),'script_sha256':sha(Path(__file__)),
         'extrusion_helper_sha256':sha(Path(__file__).with_name('native_extrusions.py')),'motion_helper_sha256':sha(Path(__file__).resolve().parents[1]/'freecad_motion.py'),
         'source_sha256':sha(src),'baseplate_model_sha256':sha(plate_file),'gui_verified':False,'gui_state':gui_state,'gui_helper_sha256':hashlib.sha256((Path(__file__).parent/'native_gui.py').read_bytes()).hexdigest(),'raw_step_sha256':raw,
         'step_normalization':'none','step_export':step_export,'step_helper_sha256':sha(Path(__file__).with_name('native_step.py')),
         'files':{p.name:{'sha256':sha(p),'bytes':p.stat().st_size} for p in out.iterdir() if p.suffix in ('.FCStd','.step','.csv') or p.name in ('INPUT.json','COMPARE.json')}}
    (out/'REFERENCE.json').write_text(json.dumps(ref,indent=2)+'\n')

if os.environ.get('CX035_MFX3_OUT'):main()
