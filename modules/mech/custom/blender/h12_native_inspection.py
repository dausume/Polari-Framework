"""Read-only H12 cached native/STEP inspection; does not qualify regeneration."""
import json,sys
from pathlib import Path
import FreeCAD as App, Part
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contracts import read,sha,verified
ROOT=Path.home()/'collab/chassis-20261118';SOURCE=ROOT/'native-H-reverse-order';OUT=ROOT/'econ-H12-review'
assert sha(SOURCE/'MANIFEST.json')=='b103829b175545efadd68c60cb928f6f87f1be5ee02b34b968ddcd76803fe0fe'
assets=read(SOURCE/'ASSET-BINDINGS.json')['assets'];results={}
for asset in assets:
    path=verified(SOURCE,asset['path'],asset['sha256'])
    if asset['format']=='native':
        doc=App.openDocument(str(path));shape=doc.HPreparedReverseOrder.Shape
    elif asset['format']=='STEP':
        shape=Part.Shape();shape.read(str(path))
    else:continue
    print('CACHED_SHAPE',asset['format'],shape.isValid(),len(shape.Solids),shape.Volume,flush=True)
    assert shape.isValid() and len(shape.Solids)==1, 'Invalid cached shape: '+asset['format']
    bb=shape.optimalBoundingBox(False,False);bounds=[bb.XMin,bb.YMin,bb.ZMin,bb.XMax,bb.YMax,bb.ZMax]
    assert max(abs(x-y) for x,y in zip(bounds,[-7.5,-7.5,-100,7.5,7.5,100]))<1e-5, str(bounds)
    assert abs(shape.Volume-read(SOURCE/'QUALIFICATION.json')['cases']['12']['volume_mm3'])<.01, 'Volume mismatch '+str(shape.Volume)
    results[asset['format']]=dict(sha256=sha(path),valid=True,solids=1,bounds_method='optimalBoundingBox(False,False), matching root qualification',bounds_mm=bounds,volume_mm3=shape.Volume)
App.closeDocument(doc.Name)
(OUT/'NATIVE-STEP-INSPECTION.json').write_text(json.dumps(dict(passed=True,assets=results,scope='Cached FreeCAD native and STEP read-only inspection. No recompute, proxy restoration, parameter edit or regeneration claim; delivered root evidence qualifies12 only;8 remains UNQUALIFIED.'),indent=2)+'\n')
print('H12_NATIVE_STEP_INSPECTION_PASS',flush=True)
