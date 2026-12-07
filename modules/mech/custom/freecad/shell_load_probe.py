"""@module mech.custom.freecad.shell_load_probe
CX035_SHELL_LOAD_OUT=dir FreeCADCmd this.py.
Verify the derived shell-only load and centroid against the saved native model.
"""
import hashlib,json,os,platform
from pathlib import Path
from datetime import datetime,timezone
import FreeCAD as A
root=Path(__file__).parent.parent
inp=root/'reference/mfx-3/shell-load/INPUT.json'
model=root/'reference/mfx-3/mfx-3.FCStd'
case=json.loads(inp.read_text());load=json.loads(case['loads_json'])[0]
doc=A.openDocument(str(model));doc.recompute();shape=doc.getObject('DrawerShell').Shape
assert shape.isValid() and len(shape.Solids)==1
com=shape.Solids[0].CenterOfMass
# Native drawer depth is +Z and its width is centred at X=Pitch/2.
# Load coordinates are x=-depth, y=width offset, z=vertical height.
point={'x_mm':-com.z,'y_mm':com.x-float(doc.Parameters.Pitch)/2,'z_mm':com.y}
mass=shape.Volume*load['derivation']['density_kg_m3']/1e9
report={'engine_version':A.Version(),'load_case':case['name'],
        'mass':{'polari_kg':load['value'],'freecad_kg':mass,'tolerance_kg':1e-12,'verdict':'match' if abs(mass-load['value'])<=1e-12 else 'diverges'},
        'centroid':{'polari_mm':load['point_json'],'freecad_load_frame_mm':point,'tolerance_mm':1e-7,
                    'verdict':'match' if all(abs(point[k]-load['point_json'][k])<=1e-7 for k in point) else 'diverges'},
        'scope':'Shell only; 1240 kg/m3 is a textbook prior, not measured density. No aggregate load or fixture placement correction.',
        'gui_verified':False}
assert report['mass']['verdict']==report['centroid']['verdict']=='match',report
A.closeDocument(doc.Name)
out=Path(os.environ['CX035_SHELL_LOAD_OUT']);out.mkdir(parents=True,exist_ok=True)
(out/'COMPARE.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
ref={'engine_version':A.Version(),'date':datetime.now(timezone.utc).isoformat(),'machine':platform.node(),
     'script_sha256':sha(Path(__file__)),'model_sha256':sha(model),'input_sha256':sha(inp),
     'seed_sha256':sha(root.parent/'mech_motion_seed.py'),
     'files':{'COMPARE.json':{'sha256':sha(out/'COMPARE.json'),'bytes':(out/'COMPARE.json').stat().st_size}}}
(out/'REFERENCE.json').write_text(json.dumps(ref,indent=2,sort_keys=True)+'\n')
print('SHELL_LOAD_PASS',json.dumps(report))
