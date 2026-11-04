"""@module mech.custom.freecad.corner_hardware_probe
CX035_CORNER_HARDWARE_OUT=dir FreeCADCmd this.py.
Source angle-bracket assembly with actual WB screws/washers and native T-nuts.
A candidate distinct from the handoff's hidden inner bracket.
"""
import hashlib,json,itertools,os,platform,re,sys
from pathlib import Path
from datetime import datetime,timezone
import FreeCAD as A
import Part
root=Path(__file__).parent.parent;up=root/'upstream/nopscadlib-00ec289'
sys.path.insert(0,str(root));sys.path.insert(0,str(Path(__file__).parent))
from catalog_import import parse_scad_tuples,EXTRUSION_FIELDS
from native_corner_hardware import bracket,tnut
from native_extrusions import build as extrusion
wb=Path(A.getUserAppDataDir())/'Mod/Fasteners';source=json.loads((wb/'SOURCE.json').read_text())
assert source['commit']=='fddd07af422b7d3a69098b32333711c5eeae184c'
for n,v in source['files'].items():assert hashlib.sha256((wb/n).read_bytes()).hexdigest()==v['sha256']
sys.path.insert(0,str(wb));from FastenersCmd import FSScrewObject
bs=parse_scad_tuples(str(up/'vitamins/extrusion_brackets.scad'))['E20_corner_bracket']
nut_name=os.environ.get('CX035_CORNER_NUT',bs[5]);assert nut_name in [bs[5],'M4_hammer_nut']
ns=parse_scad_tuples(str(up/'vitamins/nuts.scad'))[nut_name]
profile=os.environ.get('CX035_CORNER_PROFILE','E2020');assert profile in ['E2020','E2020t']
es=parse_scad_tuples(str(up/'vitamins/extrusions.scad'))[profile];ed=dict(zip(EXTRUSION_FIELDS,es[1:]))
radius=float(re.search(r'M4_clearance_radius\s*=\s*([0-9.]+)',(up/'vitamins/screws.scad').read_text()).group(1))
bd=dict(length=bs[1][0],width=bs[1][2],base_thickness=bs[2],side_thickness=bs[3],hole_offset=bs[4],hole_radius=radius)
nd=dict(length=ns[7],stem_width=ns[2],tab_width=ns[8],tab_height=ns[3],height=ns[4],diameter=ns[1])
if ns[10]:
    nd.update(hammer=True,csg_epsilon=1/128) # pinned global_defs.scad
out=Path(os.environ['CX035_CORNER_HARDWARE_OUT']);out.mkdir(parents=True,exist_ok=True)
doc=A.newDocument('CornerHardware');objects={};shapes={}
relief=float(os.environ.get('CX035_WASHER_RELIEF','0'));assert relief in [0,4.5]
if relief:
    sheet=doc.addObject('Spreadsheet::Sheet','Parameters');sheet.set('A1','Washer bore after machining (mm; prototype knob)');sheet.set('B1',str(relief));sheet.setAlias('B1','WasherBore');doc.recompute()
def keep(name,obj,placement=None):
    if placement:obj.getParentGeoFeatureGroup().Placement=placement
    shape=obj.Shape.copy()
    if placement:shape.Placement=placement*shape.Placement
    shapes[name]=shape;objects[name]=obj
for name,length,origin,rotation in [('XMember',ed['W']+bd['length'],(-ed['W'],-ed['W']/2,0),A.Rotation(A.Vector(0,1,0),90)),
                                   ('YMember',bd['length'],(-ed['W']/2,0,0),A.Rotation(A.Vector(1,0,0),-90))]:
    g=doc.addObject('App::Part',name);p={k:str(ed[k]) for k in ['W','H','sq','cw','cwi','t','st','f','d1']};p['L']=str(length)
    if ed['recess']:p.update(recess=str(ed['recess'][0]),recess_depth=str(ed['recess'][1]))
    keep(name,extrusion(doc,g,p),A.Placement(A.Vector(*origin),rotation))
g=doc.addObject('App::Part','Bracket');keep('Bracket',bracket(doc,g,bd))
for label,rotation in [('X',A.Rotation(A.Vector(0,1,0),90)),('Y',A.Rotation(A.Vector(0,1,0),-90)*A.Rotation(A.Vector(1,0,0),-90))]:
    # Source hole-position transform: rotate, then translate(0, offset, base).
    seat=rotation.multVec(A.Vector(0,bd['hole_offset'],bd['base_thickness']))
    normal=rotation.multVec(A.Vector(0,0,1))
    washer=doc.addObject('Part::FeaturePython','Washer'+label);FSScrewObject(washer,'ISO7089',None);washer.Diameter='M4';doc.recompute()
    wh=washer.Shape.optimalBoundingBox().ZLength
    washer.Placement=A.Placement(seat,rotation);doc.recompute()
    if relief:
        tool=doc.addObject('Part::Cylinder','WasherReliefTool');tool.setExpression('Radius','Parameters.WasherBore/2');tool.Height=wh;tool.Placement=A.Placement(seat,rotation)
        finished=doc.addObject('Part::Cut','RelievedWasher'+label);finished.Base=washer;finished.Tool=tool;finished.Refine=True
        finished.addProperty('App::PropertyString','ManufacturingNote','Manufacturing');finished.ManufacturingNote='ISO7089 M4 blank; bore machined to 4.5 mm, prototype clearance knob'
        doc.recompute();keep('Washer'+label,finished)
    else:keep('Washer'+label,washer)
    screw=doc.addObject('Part::FeaturePython','Screw'+label);FSScrewObject(screw,'ISO4762',None);screw.Diameter='M4';doc.recompute();screw.Length='8';screw.Thread=False
    screw.Placement=A.Placement(seat+normal*wh,rotation);doc.recompute();keep('Screw'+label,screw)
    g=doc.addObject('App::Part','Nut'+label);nut=tnut(doc,g,nd)
    place=A.Placement(seat-normal*(bd['base_thickness']+ed['t']),rotation*A.Rotation(A.Vector(1,0,0),180)*A.Rotation(A.Vector(0,0,1),90))
    keep('Nut'+label,nut,place)
doc.recompute();pairs=[]
for a,b in itertools.combinations(shapes,2):
    pairs.append({'a':a,'b':b,'overlap_mm3':shapes[a].common(shapes[b]).Volume,'gap_mm':shapes[a].distToShape(shapes[b])[0]})
for n,s in shapes.items():assert s.isValid() and len(s.Solids)==1,n
report={'engine_version':A.Version(),'profile':profile,'bracket':'E20_corner_bracket','bracket_dims':bd,'nut_dims':nd,'nut_source':nut_name,
        'screw':'ISO4762 M4x8','washer':'ISO7089 M4 blank; bore relieved to 4.5 mm' if relief else 'ISO7089 M4','washer_bore_relief_mm':relief or None,'washer_relief_basis':'prototype machining knob; 4.5 mm corresponds to the existing ISO273-medium M4 clearance table, not an ISO7089 default','washer_thickness_mm':wh,'pairs':pairs,
        'volumes_mm3':{n:s.Volume for n,s in shapes.items()},'overlap_tolerance_mm3':1e-7,
        'raw_overlap_count':sum(p['overlap_mm3']>1e-7 for p in pairs),'gui_verified':False,
        'scope':'Separate angle bracket candidate, not hidden inner-bracket substitution or desk acceptance; threads cosmetic, capacity/preload unverified.'}
doc.saveAs(str(out/'corner-hardware.FCStd'))
exports=[]
for n,s in shapes.items():o=doc.addObject('Part::Feature','Export'+n);o.Shape=s;exports.append(o)
Part.export(exports,str(out/'corner-hardware.step'));p=out/'corner-hardware.step';s,n=re.subn(r"(FILE_NAME\('Open CASCADE Shape Model',')[^']+",r'\g<1>2000-01-01T00:00:00',p.read_text(),count=1);assert n==1;p.write_text(s)
s=Part.Shape();s.read(str(p));assert len(s.Solids)==9 and all(x.isValid() for x in s.Solids)
saved_volumes={o.Name:o.Shape.Volume for o in objects.values()}
A.closeDocument(doc.Name)
doc=A.openDocument(str(out/'corner-hardware.FCStd'));doc.recompute()
assert all(abs(doc.getObject(name).Shape.Volume-v)<1e-7 for name,v in saved_volumes.items())
report['saved_volumes_match']=True
if relief:
    def washer_overlap():return doc.RelievedWasherX.Shape.common(doc.ScrewX.Shape).Volume
    before=washer_overlap();doc.Parameters.set('B1','4.3');doc.Parameters.recompute();doc.recompute();small=washer_overlap()
    doc.Parameters.set('B1','4.5');doc.Parameters.recompute();doc.recompute();restored=washer_overlap()
    assert before<1e-7 and small>1e-7 and restored==before
    report['washer_bore_edit_control']={'before_4_5_mm_overlap':before,'edited_4_3_mm_overlap':small,'restored_4_5_mm_overlap':restored,'basis':'prototype bore dimension edit; no catalogue correction'}
A.closeDocument(doc.Name)
(out/'COMPARE.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
ref={'engine_version':A.Version(),'date':datetime.now(timezone.utc).isoformat(),'machine':platform.node(),'script_sha256':sha(Path(__file__)),
     'helpers':{n:sha(Path(__file__).with_name(n)) for n in ['native_corner_hardware.py','native_extrusions.py']},
     'source_files':{n:sha(up/n) for n in ['vitamins/extrusion_bracket.scad','vitamins/extrusion_brackets.scad','vitamins/extrusions.scad','vitamins/nut.scad','vitamins/nuts.scad','vitamins/screws.scad']},
     'workbench_source_sha256':sha(wb/'SOURCE.json'),'utility_source_sha256':sha(root/'reference/corner-hardware/SOURCE.json'),
     'files':{n:{'sha256':sha(out/n),'bytes':(out/n).stat().st_size} for n in ['COMPARE.json','corner-hardware.FCStd','corner-hardware.step']}}
(out/'REFERENCE.json').write_text(json.dumps(ref,indent=2,sort_keys=True)+'\n');print('CORNER_HARDWARE_PASS',json.dumps(report))
