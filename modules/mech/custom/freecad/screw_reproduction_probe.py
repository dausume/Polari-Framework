# SPDX-License-Identifier: LGPL-2.0-or-later
"""@module mech.custom.freecad.screw_reproduction_probe
CX035_SCREW_REPRO_OUT=dir FreeCADCmd this.py.
Verify analytic native screw against the sketch reference and pinned WB evidence.
"""
import hashlib,json,os,re,sys
from pathlib import Path
import FreeCAD as A
import Part
sys.path.insert(0,str(Path(__file__).parent))
from native_screws import iso4762,iso4762_sketch
root=Path(__file__).parent.parent/'reference'
inp=root/'mfx-1/INPUT.json';wbpath=root/'fasteners/COMPARE.json'
dims=json.loads(inp.read_text())['variants']['iso4762-M4x10']['variant']['dims_json']
wb=json.loads(wbpath.read_text())['records']['M4x10Unthreaded']
out=Path(os.environ['CX035_SCREW_REPRO_OUT']);out.mkdir(parents=True,exist_ok=True)
doc=A.newDocument('NativeScrewComparison');sheet=doc.addObject('Spreadsheet::Sheet','Parameters');p={}
for i,(key,value) in enumerate(dims.items(),1):
    sheet.set('A'+str(i),key);sheet.set('B'+str(i),str(value));sheet.setAlias('B'+str(i),'Screw_'+key);p[key]='Parameters.Screw_'+key
doc.recompute()
a=iso4762(doc,doc.addObject('App::Part','Analytic'),p)
b=iso4762_sketch(doc,doc.addObject('App::Part','SketchReference'),p)
def compare():
    doc.recompute();difference=[a.Shape.cut(b.Shape).Volume,b.Shape.cut(a.Shape).Volume]
    assert max(difference)<1e-7 and a.Shape.isValid() and len(a.Shape.Solids)==1
    bbox=a.Shape.optimalBoundingBox()
    return {'volume_mm3':a.Shape.Volume,'reference_volume_mm3':b.Shape.Volume,
            'directional_shape_differences_mm3':difference,'bbox_mm':[bbox.XLength,bbox.YLength,bbox.ZLength]}
report={'default':compare(),'gui_verified':False,'normalization':'STEP FILE_NAME timestamp only; no geometric text rounding'}
relative=abs(report['default']['volume_mm3']-wb['volume_mm3'])/wb['volume_mm3'];assert relative<0.01
report['pinned_smooth_workbench']={'volume_mm3':wb['volume_mm3'],'relative_volume_error':relative,'tolerance':0.01}
cell=sheet.getCellFromAlias('Screw_L');sheet.set(cell,'12');report['edited']=compare();assert abs(report['edited']['bbox_mm'][2]-16)<1e-7
sheet.set(cell,'10');restored=compare();assert abs(restored['volume_mm3']-report['default']['volume_mm3'])<1e-7
for o in doc.Objects:
    o.addProperty('App::PropertyString','PolariRow','Polari');o.PolariRow='MechPartVariant:iso4762-M4x10'
    if o.ViewObject:o.ViewObject.Visibility=o==a
doc.saveAs(str(out/'native-screw.FCStd'));Part.export([a],str(out/'native-screw.step'))
step=out/'native-screw.step';s,n=re.subn(r"(FILE_NAME\('Open CASCADE Shape Model',')[^']+",r'\g<1>2000-01-01T00:00:00',step.read_text(),count=1);assert n==1;step.write_text(s)
name=a.Name;A.closeDocument(doc.Name);doc=A.openDocument(str(out/'native-screw.FCStd'));doc.recompute();a=doc.getObject(name)
assert abs(a.Shape.Volume-report['default']['volume_mm3'])<1e-7
doc.Parameters.set(cell,'14');doc.recompute();assert abs(a.Shape.optimalBoundingBox().ZLength-18)<1e-7
report['saved_reopened_edited']=True;A.closeDocument(doc.Name)
(out/'COMPARE.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
reference={'engine_version':A.Version(),'script_sha256':sha(Path(__file__)),'helper_sha256':sha(Path(__file__).with_name('native_screws.py')),'fixture_input_sha256':sha(inp),'workbench_comparison_sha256':sha(wbpath),'files':{n:sha(out/n) for n in ['native-screw.FCStd','native-screw.step','COMPARE.json']}}
(out/'REFERENCE.json').write_text(json.dumps(reference,indent=2,sort_keys=True)+'\n');print('SCREW_REPRO_PASS',json.dumps(report))
