"""@module mech.custom.freecad.mfx2
CX-035 native Gridfinity fixture. All profiles are constrained sketches;
lofts, extrusions and booleans recompute without Python proxies.
CX035_FIXTURE_INPUT=fixture_rows.json CX035_MFX2_OUT=dir FreeCADCmd this.py.
Plate is the 4.75-mm skeleton form; catalogue magnet support is a reported gap.
"""
import json,os,sys,hashlib,platform,re
from pathlib import Path
from datetime import datetime,timezone


def main():
    import FreeCAD as A
    import Part,JointObject
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from native_profiles import rounded_rectangle
    src=Path(os.environ['CX035_FIXTURE_INPUT']);fixture=next(f for f in json.loads(src.read_text())['fixtures'] if f['assembly']['name']=='mfx-2')
    out=Path(os.environ['CX035_MFX2_OUT']);out.mkdir(parents=True,exist_ok=True)
    doc=A.newDocument('mfx2');sheet=doc.addObject('Spreadsheet::Sheet','Parameters');asm=doc.addObject('Assembly::AssemblyObject','Assembly')
    vd={k:v['variant']['dims_json'] for k,v in fixture['variants'].items()};bin_dims=vd['gridfinity-bin-2x2x6'];plate_dims=vd['gridfinity-baseplate-2x2']
    constants_path=Path(__file__).parent.parent/'reference/gridfinity/INPUT.json'
    constants=json.loads(constants_path.read_text())['constants']
    lip_steps=json.loads(constants['lip_steps']) if isinstance(constants['lip_steps'],str) else constants['lip_steps']
    parameters={'BinWidth':bin_dims['footprint_x'],'BinDepth':bin_dims['footprint_y'],'Height':bin_dims['height'],
        'Wall':bin_dims['wall'],'PlateWidth':plate_dims['footprint_x'],'PlateDepth':plate_dims['footprint_y'],
        'PlateHeight':plate_dims['thickness'],'Pitch':42,'BaseTop':41.5,'Radius':3.75,'BaseHeight':4.75,'FloorTop':7,
        'MagnetDiameter':6.5,'MagnetDepth':2.4,'ScrewDiameter':3,'PocketClearance':0.25,
        'LipHeight':bin_dims['lip_h'],'LipDepth':constants['lip_x'],'LipSupport':constants['lip_support_h'],
        'LipBottom':lip_steps[0],'LipVertical':lip_steps[1]}
    for i,(key,v) in enumerate(parameters.items(),1):sheet.set('A'+str(i),key);sheet.set('B'+str(i),str(v));sheet.setAlias('B'+str(i),key)
    doc.recompute()
    def rr(group,name,w,h,r,z,x='Parameters.Pitch/2',y='Parameters.Pitch/2'):
        return rounded_rectangle(doc,group,name,w,h,r,z,x,y)
    def ext(group,profile,length):
        o=group.newObject('Part::Extrusion','Extrusion');o.Base=profile;o.DirMode='Normal';o.Solid=True;o.setExpression('LengthFwd',length);return o
    def loft(group,profiles):
        o=group.newObject('Part::Loft','Loft');o.Sections=profiles;o.Solid=True;o.Ruled=True;return o
    def fuse(group,items):
        o=group.newObject('Part::MultiFuse','Union');o.Shapes=items;o.Refine=True;return o
    def cut(group,a,b):
        o=group.newObject('Part::Cut','Cut');o.Base=a;o.Tool=b;o.Refine=True;return o
    def base(group,x,y,clearance='0'):
        profiles=[]
        for inset,z in [('2.95','0'),('2.15','0.8'),('2.15','2.6'),('0','Parameters.BaseHeight')]:
            width=f'Parameters.BaseTop-2*({inset})+2*({clearance})';radius=f'Parameters.Radius-({inset})+({clearance})'
            profiles.append(rr(group,'BaseSection',width,width,radius,z,x,y))
        return loft(group,profiles)
    parts={};shapes={};hole_tools=[]
    for inst in fixture['instances']:
        name=inst['name'];g=asm.newObject('App::Part',name);g.Label=inst['variant_ref'];parts[name]=g
        for key,v in [('PolariRow','MechPartInstance:'+name),('PolariVariant',inst['variant_ref']),('PolariFeature','')]:g.addProperty('App::PropertyString',key,'Polari');setattr(g,key,v)
        if name=='bin':
            outer=ext(g,rr(g,'Outer','Parameters.BinWidth','Parameters.BinDepth','Parameters.Radius','Parameters.BaseHeight'),'Parameters.Height-Parameters.BaseHeight')
            feet=[base(g,str(x*42),str(y*42)) for x in range(2) for y in range(2)]
            inner=ext(g,rr(g,'Cavity','Parameters.BinWidth-2*Parameters.Wall','Parameters.BinDepth-2*Parameters.Wall','Parameters.Radius-Parameters.Wall','Parameters.FloorTop'),'Parameters.Height')
            solid=cut(g,fuse(g,[outer]+feet),inner)
            unperforated_bin=solid;holes=[]
            for feature in fixture['variants'][inst['variant_ref']]['features']:
                if feature['kind'] not in ('magnet','counterbore'):continue
                c=g.newObject('Part::Cylinder','Pocket');c.Radius=feature['dims_json']['d']/2
                c.Height=feature['dims_json']['depth']
                # Socket axes point out of the part; pocket depth runs inward.
                c.Placement=A.Placement(A.Vector(*feature['origin_json']),A.Rotation(A.Vector(0,0,1),-A.Vector(*feature['axis_json'])))
                c.addProperty('App::PropertyString','PolariFeature','Polari');c.PolariFeature=feature['name']
                holes.append(c);hole_tools.append((feature,c))
            solid=cut(g,solid,fuse(g,holes))
            # Sharp source lip polygon, swept around the rounded bin outline via
            # concentric native loft sections. The 0.6-mm finishing fillet remains
            # a separate unimplemented source detail, not silently approximated.
            body_without_lip=solid
            lip_bottom='Parameters.Height-Parameters.LipSupport-Parameters.LipDepth'
            lip_outer=ext(g,rr(g,'LipOutline','Parameters.BinWidth','Parameters.BinDepth','Parameters.Radius',lip_bottom),
                          'Parameters.LipHeight+Parameters.LipSupport+Parameters.LipDepth')
            sections=[]
            for inset,z in [('0',lip_bottom),('Parameters.LipDepth','Parameters.Height-Parameters.LipSupport'),
                            ('Parameters.LipDepth','Parameters.Height'),('Parameters.LipDepth-Parameters.LipBottom','Parameters.Height+Parameters.LipBottom'),
                            ('Parameters.LipDepth-Parameters.LipBottom','Parameters.Height+Parameters.LipBottom+Parameters.LipVertical'),('0','Parameters.Height+Parameters.LipHeight')]:
                sections.append(rr(g,'LipCavitySection',f'Parameters.BinWidth-2*({inset})',f'Parameters.BinDepth-2*({inset})',f'Parameters.Radius-({inset})',z))
            solid=fuse(g,[solid,cut(g,lip_outer,loft(g,sections))])
        else:
            outer=ext(g,rr(g,'PlateOutline','Parameters.PlateWidth','Parameters.PlateDepth','Parameters.Radius','0'),'Parameters.PlateHeight')
            pockets=[base(g,str(x*42),str(y*42),'Parameters.PocketClearance') for x in range(2) for y in range(2)]
            solid=cut(g,outer,fuse(g,pockets))
        shapes[name]=solid
    doc.recompute()
    geometry={n:{'valid':s.Shape.isValid(),'volume_mm3':s.Shape.Volume,'solids':len(s.Shape.Solids),
                 'bbox_mm':[s.Shape.BoundBox.XLength,s.Shape.BoundBox.YLength,s.Shape.BoundBox.ZLength]} for n,s in shapes.items()}
    if not all(g['valid'] and g['solids']==1 for g in geometry.values()):raise RuntimeError(str(geometry))
    hole_checks=[{'feature':f['name'],'kind':f['kind'],'diameter_mm':2*c.Radius.Value,
                  'depth_mm':c.Height.Value,'material_before_cut_mm3':unperforated_bin.Shape.common(c.Shape).Volume,
                  'residual_material_mm3':shapes['bin'].Shape.common(c.Shape).Volume}
                 for f,c in hole_tools]
    if any(h['residual_material_mm3']>1e-7 for h in hole_checks):raise RuntimeError('Uncut bin pocket')
    if any(h['material_before_cut_mm3']<=1e-7 for h in hole_checks):raise RuntimeError('Pocket tool missed bin material')
    expected_holes=[f['name'] for f in fixture['variants']['gridfinity-bin-2x2x6']['features'] if f['kind'] in ('magnet','counterbore')]
    if sorted(h['feature'] for h in hole_checks)!=sorted(expected_holes):raise RuntimeError('Missing catalogue pockets')
    jg=asm.newObject('Assembly::JointGroup','Joints');ground=jg.newObject('App::FeaturePython','Grounded');JointObject.GroundedJoint(ground,parts['plate'])
    for row in fixture['joints']:
        j=jg.newObject('App::FeaturePython',row['name'].replace(':','_').replace('-','_'));JointObject.Joint(j,JointObject.JointTypes.index('Fixed'))
        j.Detach1=j.Detach2=True
        for side,index in [('a',1),('b',2)]:
            instance=row['instance_'+side];variant=parts[instance].PolariVariant
            feature=next(f for f in fixture['variants'][variant]['features'] if f['name']==row['feature_'+side])
            setattr(j,'Reference'+str(index),(parts[instance],['','']))
            setattr(j,'Placement'+str(index),A.Placement(A.Vector(*feature['origin_json']),A.Rotation()))
        j.addProperty('App::PropertyString','PolariRow','Polari');j.PolariRow='MechJoint:'+row['name']
    doc.recompute();rc=asm.solve();doc.recompute()
    bg=asm.newObject('Assembly::BomGroup','Boms');bom=bg.newObject('Assembly::BomObject','BOM');bom.onlyParts=True;bom.detailParts=False;bom.columnsNames=['Index','Name','Quantity'];doc.recompute()
    for obj in doc.Objects:
        for key in ['PolariRow','PolariVariant','PolariFeature']:
            if key not in obj.PropertiesList:obj.addProperty('App::PropertyString',key,'Polari')
        if not obj.PolariRow:obj.PolariRow='MechAssembly:mfx-2'
        if obj.ViewObject:obj.ViewObject.Visibility=False
    for n,g in parts.items():
        for o in g.Group:o.PolariRow=g.PolariRow;o.PolariVariant=g.PolariVariant
        if g.ViewObject:g.ViewObject.Visibility=True
        if shapes[n].ViewObject:shapes[n].ViewObject.Visibility=True
    if asm.ViewObject:asm.ViewObject.Visibility=True
    from native_gui import save_document
    gui_state=save_document(doc,out/'mfx-2.FCStd')
    exports=[]
    for n,s in shapes.items():
        e=doc.addObject('Part::Feature','ExportShape');shape=s.Shape.copy();shape.Placement=parts[n].Placement*shape.Placement;e.Shape=shape;e.Label=parts[n].Label;exports.append(e)
    Part.export(exports,str(out/'mfx-2.step'));step=out/'mfx-2.step';raw_sha=hashlib.sha256(step.read_bytes()).hexdigest()
    text,count=re.subn(r"(FILE_NAME\('Open CASCADE Shape Model',')[^']+",r"\g<1>2000-01-01T00:00:00",step.read_text(),count=1)
    if count!=1:raise RuntimeError('STEP header unknown')
    step.write_text(text);reimport=Part.Shape();reimport.read(str(step))
    report={'acceptance':'partial; lip finishing and plate magnet-support geometry unresolved','geometry':geometry,'bin_pockets':hole_checks,'solve_return':rc,
            'bin_without_lip_volume_mm3':body_without_lip.Shape.Volume,
            'lip_added_volume_mm3':shapes['bin'].Shape.Volume-body_without_lip.Shape.Volume,
            'placements_after_solve':{n:list(g.Placement.Base) for n,g in parts.items()},'polari_dof':fixture['polari_dof'],'freecad_remaining_dof':None,
            'bom_cells':{c:str(bom.get(c)) for c in bom.getNonEmptyCells()},'polari_bom':fixture['composition_node'],
            'overlap_mm3':exports[0].Shape.common(exports[1].Shape).Volume,'gap_mm':exports[0].Shape.distToShape(exports[1].Shape)[0],
            'step_volume_mm3':reimport.Volume,'sum_part_volume_mm3':sum(g['volume_mm3'] for g in geometry.values()),
            'limitations':['Stacking lip follows sharp catalogue polygon: 4.4 mm above nominal height; 0.6-mm finishing fillet not yet generated',
                           '4.75-mm skeleton plate has no floor supporting magnet sockets; no floor thickness is in its row',
                           'Joint frames use catalogue feature origins, including plate magnet z=4.75 versus bin z=0',
                           'Pocket clearance 0.25 mm per side is a knob derived from the 0.5-mm grid gap, not measured',
                           'No workbench or GUI equivalence claimed']}
    cell=sheet.getCellFromAlias('Height');sheet.set(cell,'49');doc.recompute();report['edited_bin_height_mm']=shapes['bin'].Shape.BoundBox.ZLength
    if abs(report['edited_bin_height_mm']-(49+bin_dims['lip_h']))>1e-7:raise RuntimeError('Spreadsheet height did not regenerate')
    sheet.set(cell,'42');doc.recompute()
    native_counts={str(bom.get(c)):int(bom.get('C'+c[1:])) for c in bom.getNonEmptyCells() if c.startswith('B') and c!='B1'}
    expected={m['ref'].removeprefix('pc-mech-'):m['quantity'] for m in json.loads(fixture['composition_node']['members_json'])}
    report['bom_comparison']={'polari':expected,'freecad':native_counts,'tolerance':0,'verdict':'pass' if expected==native_counts else 'diverges'}
    report['sketches_fully_constrained']=all(o.FullyConstrained for o in doc.Objects if o.TypeId=='Sketcher::SketchObject')
    if not report['sketches_fully_constrained']:raise RuntimeError('Underconstrained profile')
    (out/'COMPARE.json').write_text(json.dumps(report,indent=2)+'\n');(out/'INPUT.json').write_text(json.dumps(fixture,indent=2)+'\n')
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    ref={'engine_version':A.Version(),'machine':platform.node(),'date':datetime.now(timezone.utc).isoformat(),
         'script_sha256':sha(Path(__file__)),'profile_helper_sha256':sha(Path(__file__).with_name('native_profiles.py')),'source_sha256':sha(src),'gridfinity_constants_sha256':sha(constants_path),
         'raw_step_sha256':raw_sha,'step_normalization':'FILE_NAME timestamp only -> 2000-01-01T00:00:00','gui_verified':False,'gui_state':gui_state,'gui_helper_sha256':hashlib.sha256((Path(__file__).parent/'native_gui.py').read_bytes()).hexdigest(),
         'parameter_basis':{'catalogue_dimensions':'cited: fixture INPUT variant dims_json',
                            'base_profile_and_pockets':'cited: vendored gridfinity-rebuilt standard.scad',
                            'PocketClearance':'knob: half the 0.5 mm grid gap; not measured'},
         'standard_sha256':sha(next((Path(__file__).resolve().parents[1]/'upstream').glob('gridfinity-rebuilt-*/src/core/standard.scad'))),
         'files':{p.name:{'sha256':sha(p),'bytes':p.stat().st_size} for p in out.iterdir() if p.suffix in ('.FCStd','.step') or p.name in ('INPUT.json','COMPARE.json')}}
    (out/'REFERENCE.json').write_text(json.dumps(ref,indent=2)+'\n');A.closeDocument(doc.Name)

if os.environ.get('CX035_MFX2_OUT'):main()
