"""@module mech.custom.freecad.desk_fit_probe
Measure pairwise solid overlap in the saved parametric desk, including arrays.
CX035_DESK_MODEL and CX035_DESK_FIT_OUT override the input and output paths.
No loading or Assembly rank acceptance is inferred from empty overlaps.
"""
import hashlib, itertools, json, os, platform, sys
from datetime import datetime, timezone
from pathlib import Path
import FreeCAD as A
import freecad

model = Path(os.environ.get('CX035_DESK_MODEL', str(Path(__file__).resolve().parent.parent/'reference/desk/desk-proto.FCStd')))
out = Path(os.environ.get('CX035_DESK_FIT_OUT', str(model.parent/'fit')))
out.mkdir(parents=True, exist_ok=True)
wb_root = Path(A.getUserAppDataDir())/'Mod/Gridfinity'
wb_source = json.loads((wb_root/'SOURCE.json').read_text())
assert wb_source['commit'] == '6caeb02812bf3b389110c205c6fd48638353e957'
for name, meta in wb_source['files'].items():
    assert hashlib.sha256((wb_root/name).read_bytes()).hexdigest() == meta['sha256'], name
if str(wb_root/'freecad') not in freecad.__path__:
    freecad.__path__.append(str(wb_root/'freecad'))
fasteners=Path(A.getUserAppDataDir())/'Mod/Fasteners'
fasteners_source=json.loads((fasteners/'SOURCE.json').read_text())
assert fasteners_source['commit']=='fddd07af422b7d3a69098b32333711c5eeae184c'
for name,meta in fasteners_source['files'].items():
    assert hashlib.sha256((fasteners/name).read_bytes()).hexdigest()==meta['sha256']
sys.path.insert(0,str(fasteners))
doc = A.openDocument(str(model))
tolerance = 1e-7


def measure():
    doc.recompute()
    objects = [o for o in doc.Objects if 'ManufacturingFinal' in o.PropertiesList and o.ManufacturingFinal]
    solids = []
    for obj in objects:
        assert not obj.Shape.isNull() and obj.Shape.isValid(), obj.Name
        solids.extend((obj.Name, i, solid) for i, solid in enumerate(obj.Shape.Solids))
    overlaps = []
    tested = 0
    for (an, ai, a), (bn, bi, b) in itertools.combinations(solids, 2):
        # Bounding boxes exclude separated pairs; remaining pairs use BRep booleans.
        if not a.BoundBox.intersect(b.BoundBox):
            continue
        tested += 1
        volume = a.common(b).Volume
        if volume > tolerance:
            overlaps.append({'a':an, 'a_solid':ai, 'b':bn, 'b_solid':bi, 'overlap_mm3':volume})
    return {'objects':len(objects), 'solids':len(solids), 'pairs':len(solids)*(len(solids)-1)//2,
            'boolean_pairs':tested, 'overlaps':overlaps,
            'verdict':'interference' if overlaps else 'no-measured-overlap'}


scenarios = [('default', {}), ('frame2040', {'FrameFamily':1}),
             ('runner', {'SlideFamily':1}),
             ('runner_combined', {'SlideFamily':1, 'FrameFamily':1, 'GridX':3, 'GridY':2, 'BoxMaterial':1, 'CassetteRows':2}),
             ('combined', {'DeskWidth':1400, 'FrameFamily':1, 'GridX':3, 'GridY':2, 'BoxMaterial':1, 'CassetteRows':2})]
results = {}
for name, changes in scenarios:
    old = {k:doc.Parameters.getContents(doc.Parameters.getCellFromAlias(k)) for k in changes}
    for k, v in changes.items():doc.Parameters.set(doc.Parameters.getCellFromAlias(k), str(v))
    results[name] = measure()
    print('DESK_FIT_CASE', name, json.dumps(results[name]), flush=True)
    for k, v in old.items():doc.Parameters.set(doc.Parameters.getCellFromAlias(k), v)

# Deliberately move the top 1 mm down into the legs/upper rails. Preserve the
# spreadsheet expression, then prove restoration recovers the baseline result.
doc.recompute()
top = doc.Desktop
expression = dict(top.ExpressionEngine)['.Placement.Base.z']
top.setExpression('Placement.Base.z', '('+expression+') - 1')
negative = measure()
assert any(r['a']==top.Name or r['b']==top.Name for r in negative['overlaps'])
top.setExpression('Placement.Base.z', expression)
assert measure() == results['default']
report = {'scenarios':results, 'negative_control':{'change':'Desktop lowered 1 mm', 'result':negative},
          'restored_matches_default':True, 'overlap_tolerance_mm3':tolerance,
          'scope':'All solid pairs of current ManufacturingFinal objects, including within arrays; no missing hardware, swept motion, contact strength, solver DOF or fabrication acceptance',
          'model_sha256':hashlib.sha256(model.read_bytes()).hexdigest(), 'engine_version':A.Version()}
target = out/'COMPARE.json'
target.write_text(json.dumps(report, indent=2, sort_keys=True)+'\n')
reference = {'date':datetime.now(timezone.utc).isoformat(), 'machine':platform.node(),
             'engine_version':A.Version(), 'script':Path(__file__).name,
             'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
             'model_sha256':report['model_sha256'],
             'gridfinity_source_sha256':hashlib.sha256((wb_root/'SOURCE.json').read_bytes()).hexdigest(),
             'files':{'COMPARE.json':{'sha256':hashlib.sha256(target.read_bytes()).hexdigest(), 'bytes':target.stat().st_size}},
             'gui_verified':False}
(out/'REFERENCE.json').write_text(json.dumps(reference, indent=2, sort_keys=True)+'\n')
A.closeDocument(doc.Name)
print('DESK_FIT_PASS', flush=True)
