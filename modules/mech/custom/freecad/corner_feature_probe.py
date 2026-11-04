"""@module mech.custom.freecad.corner_feature_probe
Verify catalogue angle-bracket feature frames against independent source solids.
CX035_CORNER_FEATURE_OUT=dir FreeCADCmd this.py; catalogue snapshot is adjacent
reference/corner-hardware/CATALOGUE_INPUT.json. This is a geometric frame check.
"""
import hashlib,json,os,sys
from pathlib import Path
import FreeCAD as A
import Part
root=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(root));sys.path.insert(0,str(Path(__file__).parent))
from catalog_import import parse_scad_tuples,_arith
from native_corner_hardware import bracket
import re
source=root/'upstream/nopscadlib-00ec289/vitamins'
input_path=root/'reference/corner-hardware/CATALOGUE_INPUT.json'
rows=json.loads(input_path.read_text());out=Path(os.environ['CX035_CORNER_FEATURE_OUT']);out.mkdir(parents=True,exist_ok=True)
raw=parse_scad_tuples(str(source/'extrusion_brackets.scad'))
screws=(source/'screws.scad').read_text()
doc=A.newDocument('CornerFeatureFrames');report=[]
for series,size in [(20,'M4'),(40,'M8')]:
    row=rows['variants']['bracket-corner-'+str(series)]
    src=raw['E%d_corner_bracket'%series]
    r=_arith(re.search(size+r'_clearance_radius\s*=\s*([^;]+);',screws).group(1))
    group=doc.addObject('App::Part','Bracket'+str(series))
    body=bracket(doc,group,dict(length=src[1][0],width=src[1][2],base_thickness=src[2],side_thickness=src[3],hole_offset=src[4],hole_radius=r))
    body.addProperty('App::PropertyString','PolariVariant','Polari');body.PolariVariant=row['variant']['name']
    shape=body.Shape
    assert shape.isValid() and len(shape.Solids)==1
    for f in row['features']:
        if f['kind']!='bore':continue
        origin=A.Vector(*f['origin_json']);axis=A.Vector(*f['axis_json']);travel=A.Vector(*f['dims_json']['slot_travel_axis']);radius=f['dims_json']['d']/2
        samples=[]
        for offset in [-1.5,0,1.5]:
            start=origin+travel*offset
            inside=Part.makeCylinder(radius-.01,f['extent_mm'],start,axis)
            outside=Part.makeCylinder(radius+.1,f['extent_mm'],start,axis)
            clear=shape.common(inside).Volume;interference=shape.common(outside).Volume
            assert clear<1e-7 and interference>0.01,(f['name'],offset,clear,interference)
            samples.append(dict(offset_mm=offset,undersize_overlap_mm3=clear,oversize_overlap_mm3=interference))
        report.append(dict(feature=f['name'],samples=samples))
    # An extended screw ray in the former hole:0 frame runs along Z into
    # the gusset, rather than outward through the flange.
    old=Part.makeCylinder(r-.01,src[1][2],A.Vector(19.5,0,0),A.Vector(0,0,-1))
    overlap=shape.common(old).Volume
    f=next(f for f in row['features'] if f['name'].endswith(':hole:0'))
    correct=Part.makeCylinder(r-.01,src[1][2],A.Vector(*f['origin_json']),A.Vector(*f['axis_json']))
    correct_overlap=shape.common(correct).Volume
    assert overlap>1 and correct_overlap<1e-7,(series,overlap,correct_overlap)
    report.append(dict(variant=row['variant']['name'],extended_ray_length_mm=src[1][2],
                       old_frame_overlap_mm3=overlap,correct_frame_overlap_mm3=correct_overlap,volume_mm3=shape.Volume))
doc.recompute();doc.saveAs(str(out/'corner-feature-frames.FCStd'))
A.closeDocument(doc.Name);saved=A.openDocument(str(out/'corner-feature-frames.FCStd'))
assert len([o for o in saved.Objects if hasattr(o,'PolariVariant') and o.Shape.isValid()])==2
result=dict(status='match',input_sha256=hashlib.sha256(input_path.read_bytes()).hexdigest(),checks=report,
            scope='Capsule frames and clearance boundary only; no assembly strength or GUI acceptance.')
(out/'COMPARE.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
print('CX035_CORNER_FEATURE_MATCH',len(report))
