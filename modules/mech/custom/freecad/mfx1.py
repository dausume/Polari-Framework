# SPDX-License-Identifier: GPL-3.0-or-later
# Extrusion cross-section adapted from NopSCADlib, Chris Palmer (2020).
# https://github.com/nophead/NopSCADlib/blob/master/vitamins/extrusion.scad
# Licence text: ../upstream/nopscadlib-00ec289/COPYING
"""@module mech.custom.freecad.mfx1
CX-035 mfx-1 native feature-tree fixture from exported Polari rows.
CX035_FIXTURE_INPUT=fixture_rows.json CX035_MFX1_OUT=dir FreeCADCmd this.py.
Screw threads are cosmetic; smooth screw finishing matches the pinned WB.
Bracket finishing and physical assembly placement remain unresolved.
"""
import json, os, math, hashlib, platform, re, sys
from pathlib import Path
from datetime import datetime, timezone


def main():
    import FreeCAD as A
    import Part, JointObject
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from native_screws import iso4762
    from native_brackets import build as inner_bracket
    src=Path(os.environ['CX035_FIXTURE_INPUT']);data=json.loads(src.read_text())
    fixture=next(f for f in data['fixtures'] if f['assembly']['name']=='mfx-1')
    out=Path(os.environ['CX035_MFX1_OUT']);out.mkdir(parents=True,exist_ok=True)
    doc=A.newDocument('mfx1');sheet=doc.addObject('Spreadsheet::Sheet','Parameters')
    assembly=doc.addObject('Assembly::AssemblyObject','Assembly')
    params={};n=0
    for name,v in fixture['variants'].items():
        params[name]={}
        for key,value in v['variant']['dims_json'].items():
            if isinstance(value,(int,float)):
                n+=1;alias=name.replace('-','_')+'_'+key
                sheet.set('A'+str(n),alias);sheet.set('B'+str(n),str(value));sheet.setAlias('B'+str(n),alias)
                params[name][key]='Parameters.'+alias
    doc.recompute()
    def expr(obj,prop,value):
        if isinstance(value,str):obj.setExpression(prop,value)
        else:setattr(obj,prop,value)
    def pos(obj,x=0,y=0,z=0,angle=0):
        for axis,v in zip('xyz',[x,y,z]):obj.setExpression('Placement.Base.'+axis,str(v))
        obj.Placement.Rotation=A.Rotation(A.Vector(0,0,1),angle)
    def box(group,l,w,h,x=0,y=0,z=0,angle=0):
        o=group.newObject('Part::Box','Block');
        for prop,v in zip(['Length','Width','Height'],[l,w,h]):expr(o,prop,v)
        pos(o,x,y,z,angle);return o
    def cyl(group,r,h,x=0,y=0,z=0):
        o=group.newObject('Part::Cylinder','Cylinder');expr(o,'Radius',r);expr(o,'Height',h);pos(o,x,y,z);return o
    def fuse(group,items):
        o=group.newObject('Part::MultiFuse','Union');o.Shapes=items;o.Refine=True;return o
    def cut(group,a,b):
        o=group.newObject('Part::Cut','Cut');o.Base=a;o.Tool=b;o.Refine=True;return o
    parts={};solids={};initial={}
    for inst in fixture['instances']:
        variant=inst['variant_ref'];p=params[variant]
        group=assembly.newObject('App::Part',inst['name'].replace('-','_'));group.Label=variant
        group.addProperty('App::PropertyString','PolariRow','Polari');group.PolariRow='MechPartInstance:'+inst['name']
        group.addProperty('App::PropertyString','PolariVariant','Polari');group.PolariVariant=variant
        group.addProperty('App::PropertyString','PolariFeature','Polari');group.PolariFeature=''
        if variant.startswith('extrusion-2020'):
            W,L,sq,cw,cwi,t,st,f=[p[k] for k in ['W','L','sq','cw','cwi','t','st','f']]
            pieces=[box(group,sq,sq,L,'-'+sq+'/2','-'+sq+'/2')]
            # Cross-section reconstructed from centre tube, diagonal spars,
            # four rounded corner blocks and lips (all seed dimensions).
            spar=f'{W}/sqrt(2)-({W}-{cwi})/sqrt(2)-{sq}/2+{st}*(1+tan(22.5 deg))'
            for angle in [45,135,225,315]:
                a=math.radians(angle);x=f'({sq}/2-{st}/2)*{math.cos(a)}+{st}/2*{math.sin(a)}';y=f'({sq}/2-{st}/2)*{math.sin(a)}-{st}/2*{math.cos(a)}'
                pieces.append(box(group,spar,st,L,x,y,angle=angle))
            for angle in [0,90,180,270]:
                cs=f'({W}-{cw})/2';inner=f'({W}-{cwi})/2'
                co,si=math.cos(math.radians(angle)),math.sin(math.radians(angle))
                def corner_box(l,w,x,y):
                    return box(group,l,w,L,f'({x})*{co}-({y})*{si}',f'({x})*{si}+({y})*{co}',angle=angle)
                x=y=f'-{W}/2+{f}'
                pieces.extend([corner_box(f'{cs}-{f}',t,f'-{W}/2+{f}',f'-{W}/2'),
                               corner_box(t,f'{cs}-{f}',f'-{W}/2',f'-{W}/2+{f}'),
                               cyl(group,f,L,f'({x})*{co}-({y})*{si}',f'({x})*{si}+({y})*{co}'),
                               corner_box(f'{inner}-{f}',f'{inner}-{f}',x,y)])
            solid=cut(group,fuse(group,pieces),cyl(group,f'abs({p["d1"]})/2',L))
        elif variant.startswith('iso4762'):
            solid=iso4762(doc,group,p)
        elif variant.startswith('tnut'):
            lower=box(group,p['width_bottom'],p['length'],p['thickness'],'-'+p['width_bottom']+'/2','-'+p['length']+'/2')
            upper=box(group,p['width_top'],p['length'],p['height']+'-'+p['thickness'],'-'+p['width_top']+'/2','-'+p['length']+'/2',p['thickness'])
            solid=cut(group,fuse(group,[lower,upper]),cyl(group,p['d']+'/2',p['height']))
        else:
            bp={k:p[k] for k in ['size_x','size_y','thickness','stem_width','tab_width','tab_height','extrusion_tab']}
            bp.update(offset_a=p['screw_offset_a'],offset_b=p['screw_offset_b'],pilot_radius=p['pilot_d']+'/2')
            solid=inner_bracket(doc,group,bp)
        origin=json.loads(inst['placement_json'])['origin'];group.Placement.Base=A.Vector(*origin)
        parts[inst['name']]=group;solids[inst['name']]=solid;initial[inst['name']]=origin
    doc.recompute()
    geometry={}
    for name,obj in solids.items():
        geometry[name]={'valid':obj.Shape.isValid(),'volume_mm3':obj.Shape.Volume,'solids':len(obj.Shape.Solids),
                        'bbox_mm':[obj.Shape.optimalBoundingBox().XLength,obj.Shape.optimalBoundingBox().YLength,obj.Shape.optimalBoundingBox().ZLength]}
    if geometry['beam']['solids']!=1 or any(abs(a-b)>1e-7 for a,b in zip(geometry['beam']['bbox_mm'],[20,20,300])):
        raise RuntimeError('Extrusion cross-section or cut length is wrong: '+str(geometry['beam']))
    jg=assembly.newObject('Assembly::JointGroup','Joints')
    g=jg.newObject('App::FeaturePython','Grounded');JointObject.GroundedJoint(g,parts['beam'])
    def fixed(name,a,b,origin,source_joint=None):
        j=jg.newObject('App::FeaturePython',name.replace('-','_').replace(':','_'));JointObject.Joint(j,JointObject.JointTypes.index('Fixed'))
        j.Detach1=j.Detach2=True;j.Reference1=(parts[a],['','']);j.Reference2=(parts[b],['',''])
        world=A.Placement(A.Vector(*origin),A.Rotation())
        j.Placement1=parts[a].Placement.inverse()*world;j.Placement2=parts[b].Placement.inverse()*world
        j.addProperty('App::PropertyString','PolariRow','Polari');j.PolariRow='MechJoint:'+(source_joint or name)
        if source_joint:
            j.addProperty('App::PropertyString','PolariFastener','Polari');j.PolariFastener='MechPartInstance:'+b
    for j in fixture['joints']:
        origin=json.loads(j['limits_json']).get('origin',[0,0,0]);fixed(j['name'],j['instance_a'],j['instance_b'],origin)
        for fastener in json.loads(j['fastener_refs_json']):fixed(j['name']+'_'+fastener,j['instance_a'],fastener,origin,source_joint=j['name'])
    doc.recompute();rc=assembly.solve();doc.recompute()
    bg=assembly.newObject('Assembly::BomGroup','Boms');bom=bg.newObject('Assembly::BomObject','BOM');bom.onlyParts=True;bom.detailParts=False
    bom.columnsNames=['Index','Name','Quantity'];doc.recompute()
    # Hide construction primitives in the persisted GUI tree.
    for name,group in parts.items():
        for obj in group.Group:
            if obj.ViewObject:obj.ViewObject.Visibility=False
        if solids[name].ViewObject:solids[name].ViewObject.Visibility=True
    for obj in doc.Objects:
        for key in ['PolariRow','PolariVariant','PolariFeature']:
            if key not in obj.PropertiesList: obj.addProperty('App::PropertyString',key,'Polari')
        if not obj.PolariRow: obj.PolariRow='MechAssembly:mfx-1'
    for name,group in parts.items():
        for obj in group.Group:
            obj.PolariRow=group.PolariRow;obj.PolariVariant=group.PolariVariant
    from native_gui import save_document
    gui_state=save_document(doc,out/'mfx-1.FCStd')
    exports=[]
    for name,shapeobj in solids.items():
        e=doc.addObject('Part::Feature','ExportShape');e.Label=parts[name].Label
        shape=shapeobj.Shape.copy();shape.Placement=parts[name].Placement*shape.Placement;e.Shape=shape;exports.append(e)
    Part.export(exports,str(out/'mfx-1.step'))
    step_path=out/'mfx-1.step'
    raw_step_sha=hashlib.sha256(step_path.read_bytes()).hexdigest()
    text,count=re.subn(r"(FILE_NAME\('Open CASCADE Shape Model',')[^']+",r"\g<1>2000-01-01T00:00:00",step_path.read_text(),count=1)
    if count!=1: raise RuntimeError('Unrecognized STEP header')
    step_path.write_text(text)
    reimport=Part.Shape();reimport.read(str(step_path))
    if not reimport.isValid() or len(reimport.Solids)!=len(exports):
        raise RuntimeError('STEP must preserve valid finished solids')
    native_volumes=sorted(e.Shape.Volume for e in exports)
    imported_volumes=sorted(s.Volume for s in reimport.Solids)
    step_part_errors=[abs(a-b)/a for a,b in zip(native_volumes,imported_volumes)]
    if max(step_part_errors)>0.001:
        raise RuntimeError('Per-part STEP volume exceeds 0.1% tolerance')
    world_shapes={name:e.Shape for name,e in zip(solids,exports)}
    pair_checks=[]
    for i,a in enumerate(world_shapes):
        for b in list(world_shapes)[i+1:]:
            sa,sb=world_shapes[a],world_shapes[b]
            gap=sa.distToShape(sb)[0]
            overlap=sa.common(sb).Volume if gap<1e-7 else 0.0
            pair_checks.append({'a':a,'b':b,'gap_mm':gap,'overlap_mm3':overlap})
    # Verify that a spreadsheet edit regenerates the actual extrusion solid.
    alias='extrusion_2020_L300_L';cell=sheet.getCellFromAlias(alias)
    sheet.set(cell,'350');doc.recompute()
    edited_length=solids['beam'].Shape.BoundBox.ZLength
    sheet.set(cell,'300');doc.recompute()
    if abs(edited_length-350)>1e-7: raise RuntimeError('Spreadsheet extrusion regeneration failed')
    screw_cell=sheet.getCellFromAlias('iso4762_M4x10_L');sheet.set(screw_cell,'12');doc.recompute()
    edited_screw_height=solids['screw-1'].Shape.optimalBoundingBox().ZLength
    assert abs(edited_screw_height-16)<1e-7
    sheet.set(screw_cell,'10');doc.recompute()
    report={'acceptance':'partial; geometry and coordinate gaps remain','spreadsheet_screw_edited_height_mm':edited_screw_height,'bbox_method':'optimalBoundingBox','pair_geometry':pair_checks,'spreadsheet_beam_edited_length_mm':edited_length,'geometry':geometry,'solve_return':rc,'placements_after_solve':{n:list(p.Placement.Base) for n,p in parts.items()},
            'polari_dof':fixture['polari_dof'],'polari_fit':fixture['polari_fit'],'freecad_remaining_dof':None,
            'bom_identity_by_label':{p.Label:p.PolariVariant for p in parts.values()},
            'dof_note':'solve return is recorded; no remaining-DOF Python API was found; do not equate success with zero DOF',
            'bom_cells':{c:str(bom.get(c)) for c in bom.getNonEmptyCells()},'polari_bom':fixture['composition_node'],
            'step_valid':reimport.isValid(),'step_per_part_relative_volume_errors':step_part_errors,'step_volume_mm3':reimport.Volume,'sum_part_volume_mm3':sum(g['volume_mm3'] for g in geometry.values()),
            'limitations':['Cosmetic screw threads; native smooth screw now includes end/head chamfers, fillets and drilled socket',
                           'Bracket is source-derived pre-tap body; internal helical threads are not modeled',
                           'Legacy cap screws and separate T-nuts conflict with integrated-grub brackets; fixture not physically accepted',
                           'T-nut bore uses nominal diameter; no modeled internal thread',
                           'Native placement rows preserved, including their unresolved frame conventions',
                           'No workbench volume equivalence or GUI acceptance claimed']}
    counts={}
    for cell in bom.getNonEmptyCells():
        if cell.startswith('B') and cell!='B1':
            label=str(bom.get(cell));variant=report['bom_identity_by_label'][label]
            counts[variant]=counts.get(variant,0)+int(bom.get('C'+cell[1:]))
    expected={m['ref'].removeprefix('pc-mech-'):m['quantity'] for m in json.loads(fixture['composition_node']['members_json'])}
    report['bom_comparison']={'polari':expected,'freecad':counts,'tolerance':0,'verdict':'pass' if counts==expected else 'diverges',
                              'note':'Native BOM labels mapped through each part PolariVariant; FreeCAD makes duplicate labels unique.'}
    (out/'COMPARE.json').write_text(json.dumps(report,indent=2)+'\n')
    (out/'INPUT.json').write_text(json.dumps(fixture,indent=2)+'\n')
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    ref={'engine_version':A.Version(),'machine':platform.node(),'date':datetime.now(timezone.utc).isoformat(),
         'raw_step_sha256':raw_step_sha,'step_normalization':'FILE_NAME timestamp only -> 2000-01-01T00:00:00',
         'script_sha256':sha(Path(__file__)),'native_bracket_helper_sha256':sha(Path(__file__).parent/'native_brackets.py'),'native_screw_helper_sha256':sha(Path(__file__).parent/'native_screws.py'),'source_sha256':sha(src),'gui_verified':False,'gui_state':gui_state,'gui_helper_sha256':hashlib.sha256((Path(__file__).parent/'native_gui.py').read_bytes()).hexdigest(),
         'files':{p.name:{'sha256':sha(p),'bytes':p.stat().st_size} for p in out.iterdir() if p.suffix in ('.FCStd','.step') or p.name in ('INPUT.json','COMPARE.json')}}
    (out/'REFERENCE.json').write_text(json.dumps(ref,indent=2)+'\n');A.closeDocument(doc.Name)

if os.environ.get('CX035_MFX1_OUT'):main()
