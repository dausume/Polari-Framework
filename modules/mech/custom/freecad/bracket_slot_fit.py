# SPDX-License-Identifier: GPL-3.0-or-later
"""@module mech.custom.freecad.bracket_slot_fit
CX035_BRACKET_FIT_OUT=directory FreeCADCmd this.py.
Native corner fit controls using pinned NopSCADlib test placements.
"""
import hashlib,json,os,re,sys
from pathlib import Path
from datetime import datetime,timezone
import FreeCAD as A
import Part
sys.path.insert(0,str(Path(__file__).parent));sys.path.insert(0,str(Path(__file__).parent.parent))
from native_extrusions import build as extrusion
from native_brackets import build as bracket
from catalog_import import parse_scad_tuples,EXTRUSION_FIELDS

root=Path(__file__).parent.parent;up=root/'upstream/nopscadlib-00ec289'
tables=parse_scad_tuples(str(up/'vitamins/extrusions.scad'))
source=json.loads((root/'reference/inner-brackets/COMPARE.json').read_text())['brackets']['20']['source_values']
out=Path(os.environ['CX035_BRACKET_FIT_OUT']);out.mkdir(parents=True,exist_ok=True)
doc=A.newDocument('BracketSlotFit');records=[];finals=[]
for index,(profile,adapt) in enumerate([('E2020t',False),('E2020',False),('E2020',True)]):
    dims=dict(zip(EXTRUSION_FIELDS,tables[profile][1:]));W=dims['W'];offset=source['tab_height']+(dims['t'] if adapt else source['extrusion_tab'])
    shift=source['extrusion_tab']-dims['t'] if adapt else 0
    case=doc.addObject('App::Part','Case');case.Label=profile+(' adapted offset' if adapt else ' source offset')
    case.Placement.Base.z=index*40 # Presentation separation only; relative fits unchanged.
    shapes={};objects={}
    for name,length,origin,rotation in [('XMember',W+source['size_y']-offset,(-W,-W/2,0),A.Rotation(A.Vector(0,1,0),90)),
                                       ('YMember',source['size_x']-offset,(-W/2,0,0),A.Rotation(A.Vector(1,0,0),-90))]:
        g=case.newObject('App::Part',name)
        p={k:str(dims[k]) for k in ['W','H','sq','cw','cwi','t','st','f','d1']};p['L']=str(length)
        if dims['recess']:
            p.update(recess=str(dims['recess'][0]),recess_depth=str(dims['recess'][1]))
        obj=extrusion(doc,g,p);g.Placement=A.Placement(A.Vector(*origin),rotation)
        objects[name]=obj
        for child in g.Group:
            child.addProperty('App::PropertyString','PolariRow','Polari');child.PolariRow='reference:NopSCADlib:'+profile
            if child.ViewObject:child.ViewObject.Visibility=child==obj
        shape=obj.Shape.copy();shape.Placement=g.Placement*shape.Placement;shapes[name]=shape
    g=case.newObject('App::Part','InnerBracket');obj=bracket(doc,g,{k:str(v) for k,v in source.items()});g.Placement.Base=A.Vector(shift,shift,0);objects['Bracket']=obj
    for child in g.Group:
        child.addProperty('App::PropertyString','PolariRow','Polari');child.PolariRow='MechPartVariant:bracket-inner-20'
        if child.ViewObject:child.ViewObject.Visibility=child==obj
    shape=obj.Shape.copy();shape.Placement=g.Placement*shape.Placement;shapes['Bracket']=shape
    doc.recompute();pairs=[]
    for a,b in [('Bracket','XMember'),('Bracket','YMember'),('XMember','YMember')]:
        pairs.append({'a':a,'b':b,'overlap_mm3':shapes[a].common(shapes[b]).Volume,'gap_mm':shapes[a].distToShape(shapes[b])[0]})
    valid=all(s.isValid() and len(s.Solids)==1 for s in shapes.values());assert valid
    verdict='clear' if all(p['overlap_mm3']<1e-7 for p in pairs) else 'interference'
    records.append({'profile':profile,'adapted_offset':adapt,'bracket_translation_mm':[shift,shift,0],
                    'profile_tab_mm':dims['t'],'profile_spar_mm':dims['st'],'profile_slot_opening_mm':dims['cw'],'profile_slot_internal_mm':dims['cwi'],
                    'profile_recess_mm':dims['recess'] or None,
                    'pairs':pairs,'valid_single_solids':valid,'tolerance_mm3':1e-7,'verdict':verdict})
    finals.extend((case,obj) for obj in objects.values())
assert records[0]['verdict']=='clear' and all(r['verdict']=='interference' for r in records[1:])
for o in doc.Objects:
    for key in ['PolariRow','PolariVariant','PolariFeature']:
        if key not in o.PropertiesList:o.addProperty('App::PropertyString',key,'Polari')
    if not o.PolariRow:o.PolariRow='reference:bracket-slot-fit'
doc.saveAs(str(out/'bracket-slot-fit.FCStd'))
exports=[]
for case,obj in finals:
    e=doc.addObject('Part::Feature','Export');s=obj.Shape.copy();s.Placement=case.Placement*obj.getParentGeoFeatureGroup().Placement*s.Placement;e.Shape=s;exports.append(e)
Part.export(exports,str(out/'bracket-slot-fit.step'));step=out/'bracket-slot-fit.step';s,n=re.subn(r"(FILE_NAME\('Open CASCADE Shape Model',')[^']+",r'\g<1>2000-01-01T00:00:00',step.read_text(),count=1);assert n==1;step.write_text(s)
roundtrip=Part.Shape();roundtrip.read(str(step));assert roundtrip.isValid() and len(roundtrip.Solids)==9
volumes={obj.Name:obj.Shape.Volume for case,obj in finals}
A.closeDocument(doc.Name);doc=A.openDocument(str(out/'bracket-slot-fit.FCStd'));doc.recompute()
assert all(abs(doc.getObject(name).Shape.Volume-volume)<1e-7 for name,volume in volumes.items());A.closeDocument(doc.Name)
report={'records':records,'gui_verified':False,'basis':'Pinned tests/extrusion_brackets.scad inner_bracket_test, before its common outer display rotation.',
        'step_reimport_valid':True,'step_solids':9,'save_reopen_volumes_match':True,
        'scope':'Native source-derived geometry controls, including E2020t face recesses; no grub screws or force/capacity claim. E2020t is a distinct upstream profile, not silently substituted for catalogue E2020. No independent OpenSCAD/workbench equivalence is claimed.'}
(out/'COMPARE.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
ref={'date':datetime.now(timezone.utc).isoformat(),'engine_version':A.Version(),'commit':'00ec2898c0a2cdebd446f0175671b633d5ae7d5f','script_sha256':sha(Path(__file__)),
     'source_sha256':{n:sha(up/n) for n in ['tests/extrusion_brackets.scad','vitamins/extrusions.scad','vitamins/extrusion.scad']},
     'helper_sha256':{n:sha(Path(__file__).parent/n) for n in ['native_extrusions.py','native_brackets.py']},
     'bracket_reference_sha256':sha(root/'reference/inner-brackets/COMPARE.json'),
     'files':{n:sha(out/n) for n in ['bracket-slot-fit.FCStd','bracket-slot-fit.step','COMPARE.json']}}
(out/'REFERENCE.json').write_text(json.dumps(ref,indent=2,sort_keys=True)+'\n');print('BRACKET_FIT_PASS',json.dumps(report))
