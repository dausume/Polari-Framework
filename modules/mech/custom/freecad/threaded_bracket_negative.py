"""@module mech.custom.freecad.threaded_bracket_negative
CX035_THREADED_NEGATIVE_OUT=dir FreeCADCmd this.py.
M5 in the actual source-derived M4 bracket, beside named Polari pairing results.
"""
import hashlib,json,os,platform,re,sys
from pathlib import Path
from datetime import datetime,timezone
import FreeCAD as A
import Part
root=Path(__file__).parent.parent;wb=Path(A.getUserAppDataDir())/'Mod/Fasteners'
source=json.loads((wb/'SOURCE.json').read_text())
assert source['commit']=='fddd07af422b7d3a69098b32333711c5eeae184c'
for n,v in source['files'].items():assert hashlib.sha256((wb/n).read_bytes()).hexdigest()==v['sha256']
sys.path.insert(0,str(wb));import FastenersCmd
model=root/'reference/bracket-grub-contact/grub-contact.FCStd'
inp=root/'reference/threaded-bracket-negative/INPUT.json';polari=json.loads(inp.read_text())
out=Path(os.environ['CX035_THREADED_NEGATIVE_OUT']);out.mkdir(parents=True,exist_ok=True)
doc=A.openDocument(str(model));doc.recompute();screw=doc.ScrewX;bracket=doc.InnerBracket
records={}
for size in ['M4','M5']:
    screw.Diameter=size;doc.recompute();screw.Length='6';doc.recompute()
    shape=screw.Shape;b=shape.optimalBoundingBox();overlap=shape.common(bracket.Shape).Volume
    assert shape.isValid() and len(shape.Solids)==1
    records[size]={'volume_mm3':shape.Volume,'bbox_mm':[b.XLength,b.YLength,b.ZLength],
                   'bracket_pilot_overlap_mm3':overlap,'geometry_valid':True,'raw_overlap_detected':overlap>1e-7,
                   'polari':polari['cases'][size]}
assert records['M4']['raw_overlap_detected'] and records['M5']['raw_overlap_detected']
assert records['M5']['bracket_pilot_overlap_mm3']>records['M4']['bracket_pilot_overlap_mm3']
assert records['M4']['polari']['ok'] and not records['M5']['polari']['ok']
screw.PolariRow='MechPartVariant:iso4026-M5x6'
doc.saveAs(str(out/'wrong-thread.FCStd'));Part.export([doc.XMember,doc.YMember,bracket,screw,doc.ScrewY],str(out/'wrong-thread.step'))
p=out/'wrong-thread.step';s,n=re.subn(r"(FILE_NAME\('Open CASCADE Shape Model',')[^']+",r'\g<1>2000-01-01T00:00:00',p.read_text(),count=1);assert n==1;p.write_text(s)
shape=Part.Shape();shape.read(str(p));assert len(shape.Solids)==5 and all(s.isValid() for s in shape.Solids)
A.closeDocument(doc.Name);doc=A.openDocument(str(out/'wrong-thread.FCStd'));doc.recompute()
assert str(doc.ScrewX.Diameter)=='M5' and abs(doc.ScrewX.Shape.Volume-records['M5']['volume_mm3'])<1e-7
A.closeDocument(doc.Name)
report={'engine_version':A.Version(),'records':records,'overlap_tolerance_mm3':1e-7,
        'polari_verdict':'M4 thread identity accepted but aluminium engagement knob fails (4.7 versus 8 mm); M5 refused by M4x0.7 versus M5x0.8 thread keys',
        'freecad_verdict':'Both solids are valid and both overlap the pre-tap pilot; raw interference alone does not distinguish the intended M4 fit from the wrong M5 screw.',
        'scope':'Actual source-derived bracket body and actual WB smooth ISO4026 screws. Female helical threads absent; no claim of thread-flank contact or automatic FreeCAD semantic thread validation.',
        'saved_wrong_thread_preserved':True,'step_solids':5,'gui_verified':False}
(out/'COMPARE.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
ref={'engine_version':A.Version(),'date':datetime.now(timezone.utc).isoformat(),'machine':platform.node(),'script_sha256':sha(Path(__file__)),
     'input_sha256':sha(inp),'model_sha256':sha(model),'workbench_source_sha256':sha(wb/'SOURCE.json'),
     'files':{n:{'sha256':sha(out/n),'bytes':(out/n).stat().st_size} for n in ['COMPARE.json','wrong-thread.FCStd','wrong-thread.step']}}
(out/'REFERENCE.json').write_text(json.dumps(ref,indent=2,sort_keys=True)+'\n');print('THREADED_NEGATIVE_PASS',json.dumps(records))
