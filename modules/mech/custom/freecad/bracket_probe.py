# SPDX-License-Identifier: GPL-3.0-or-later
"""@module mech.custom.freecad.bracket_probe
CX035_BRACKET_OUT=directory FreeCADCmd bracket_probe.py.
Pinned inner-bracket source reconstruction, prior to fixture integration.
"""
import hashlib,json,os,re,sys,math
from pathlib import Path
import FreeCAD as A
import Part
sys.path.insert(0,str(Path(__file__).parent))
sys.path.insert(0,str(Path(__file__).parent.parent))
from native_brackets import build
from catalog_import import parse_scad_tuples

root=Path(__file__).parent.parent/'upstream/nopscadlib-00ec289'
catalogue_path=Path(__file__).parent.parent/'reference/inner-brackets/CATALOGUE.json'
catalogue=json.loads(catalogue_path.read_text())
brackets=parse_scad_tuples(str(root/'vitamins/extrusion_brackets.scad'))
nuts=parse_scad_tuples(str(root/'vitamins/nuts.scad'))
extrusions=parse_scad_tuples(str(root/'vitamins/extrusions.scad'))
out=Path(os.environ['CX035_BRACKET_OUT']);out.mkdir(parents=True,exist_ok=True)
doc=A.newDocument('InnerBrackets');sheet=doc.addObject('Spreadsheet::Sheet','Parameters');bodies={};rows={};results={}
keys=['size_x','size_y','thickness','stem_width','tab_width','tab_height','extrusion_tab','offset_a','offset_b','pilot_radius']
for series in [20,40]:
    raw=brackets[f'E{series}_inner_corner_bracket'];nut=nuts[raw[2]];ext=extrusions[raw[3]]
    match=re.search(r'M'+str(nut[1])+r'_tap_radius\s*=\s*([\d.]+)\s*/\s*2', (root/'vitamins/screws.scad').read_text())
    if not match:raise RuntimeError('Missing pinned tap radius')
    values=[*raw[1],nut[2],nut[8],nut[3],ext[8],*raw[4],float(match[1])/2]
    rows[series]=dict(zip(keys,values));p={}
    for key,value in rows[series].items():
        cell='B'+str(len(sheet.getNonEmptyCells())//2+1);sheet.set('A'+cell[1:],f'B{series}_{key}');sheet.set(cell,str(value));sheet.setAlias(cell,f'B{series}_{key}');p[key]=f'Parameters.B{series}_{key}'
    doc.recompute();g=doc.addObject('App::Part',f'Bracket{series}');body=build(doc,g,p);bodies[series]=body
    for leg in [o for o in g.Group if o.TypeId=='Part::Cut']:
        removed=leg.Base.Shape.Volume-leg.Shape.Volume
        assert abs(removed-math.pi*rows[series]['pilot_radius']**2*rows[series]['thickness'])<1e-7
    for o in g.Group:
        for key,value in [('PolariRow',f'MechPartVariant:bracket-inner-{series}'),('PolariVariant',f'bracket-inner-{series}'),('PolariFeature','')]:o.addProperty('App::PropertyString',key,'Polari');setattr(o,key,value)
        if o.ViewObject:o.ViewObject.Visibility=False
    if body.ViewObject:body.ViewObject.Visibility=True
    v=rows[series];offset=v['extrusion_tab']+v['tab_height'];expected=[v['size_y'],v['size_x'],v['tab_width']]
    box=body.Shape.optimalBoundingBox();actual=[box.XLength,box.YLength,box.ZLength]
    assert all(abs(a-b)<1e-7 for a,b in zip(actual,expected))
    holes=[]
    for origin,axis in [([v['size_y']-v['offset_b']-offset,-offset,0],[0,1,0]),([-offset,v['size_x']-v['offset_a']-offset,0],[1,0,0])]:
        probe=Part.makeCylinder(v['pilot_radius'],v['thickness'],A.Vector(*origin),A.Vector(*axis));residual=body.Shape.common(probe).Volume
        assert residual<1e-7
        holes.append({'origin_mm':origin,'inward_axis':axis,'pilot_diameter_mm':2*v['pilot_radius'],'length_mm':v['thickness'],'residual_material_mm3':residual})
    results[str(series)]={'dimensions_mm':actual,'volume_mm3':body.Shape.Volume,'valid':body.Shape.isValid(),'solids':len(body.Shape.Solids),'holes':holes,'source_values':v}
    catalogue_holes=[]
    for f in catalogue['variants'][str(series)]['features']:
        if f['kind']!='thread':continue
        assert f['role']=='female' and abs(f['dims_json']['pilot_d']-2*v['pilot_radius'])<1e-9
        probe=Part.makeCylinder(f['dims_json']['pilot_d']/2,f['extent_mm'],A.Vector(*f['origin_json']),A.Vector(*f['axis_json']))
        residual=body.Shape.common(probe).Volume
        assert residual<1e-7
        # The row cylinder must occupy the same space as a source-axis probe,
        # not merely miss the solid at an unrelated origin.
        matches=[h for h in holes if abs(probe.common(Part.makeCylinder(h['pilot_diameter_mm']/2,h['length_mm'],A.Vector(*h['origin_mm']),A.Vector(*h['inward_axis']))).Volume-probe.Volume)<1e-7]
        assert len(matches)==1
        catalogue_holes.append({'feature':f['name'],'residual_material_mm3':residual,'matches_source_axis':True})
    assert len(catalogue_holes)==2
    results[str(series)]['catalogue_holes']=catalogue_holes
    cell=sheet.getCellFromAlias(f'B{series}_size_x');sheet.set(cell,str(v['size_x']+2));doc.recompute()
    assert body.Shape.isValid() and abs(body.Shape.optimalBoundingBox().YLength-v['size_x']-2)<1e-7
    sheet.set(cell,str(v['size_x']));doc.recompute()
doc.saveAs(str(out/'inner-brackets.FCStd'))
Part.export(list(bodies.values()),str(out/'inner-brackets.step'))
p=out/'inner-brackets.step';s,n=re.subn(r"(FILE_NAME\('Open CASCADE Shape Model',')[^']+",r'\g<1>2000-01-01T00:00:00',p.read_text(),count=1);assert n==1;p.write_text(s)
names={k:v.Name for k,v in bodies.items()};A.closeDocument(doc.Name);doc=A.openDocument(str(out/'inner-brackets.FCStd'));doc.recompute()
for k,name in names.items():assert abs(doc.getObject(name).Shape.Volume-results[str(k)]['volume_mm3'])<1e-7
report={'brackets':results,'edit_and_restore':True,'save_reopen':True,'gui_verified':False,'scope':'Source-derived pre-tap body only; no helical thread or grub screws. Catalogue pilot frames verified; not yet integrated into mfx-1. No independent OpenSCAD/workbench volume equivalence claimed.'}
(out/'COMPARE.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
ref={'commit':'00ec2898c0a2cdebd446f0175671b633d5ae7d5f','licence':'GPL-3.0-or-later','engine_version':A.Version(),'script_sha256':sha(Path(__file__)),'catalogue_sha256':sha(catalogue_path),'helper_sha256':sha(Path(__file__).with_name('native_brackets.py')),'source_sha256':{name:sha(root/'vitamins'/name) for name in ['extrusion_brackets.scad','extrusion_bracket.scad','extrusions.scad','nuts.scad','nut.scad','screw.scad','screws.scad']},'files':{name:sha(out/name) for name in ['inner-brackets.FCStd','inner-brackets.step','COMPARE.json']}}
(out/'REFERENCE.json').write_text(json.dumps(ref,indent=2,sort_keys=True)+'\n')
A.closeDocument(doc.Name);print('BRACKET_COMPLETE',json.dumps(report))
