"""@module mech.custom.freecad.desk_validation_probe
Reopen desk model and prove refused exports preserve existing CSVs.
Run with FreeCADCmd; CX035_DESK_MODEL and CX035_VALIDATION_OUT override paths.
"""
import hashlib, json, os, sys, tempfile
from datetime import datetime, timezone
from pathlib import Path
import FreeCAD as A

sys.path.insert(0, str(Path(__file__).resolve().parent))
from desk_proto import export_lists

model = Path(os.environ.get('CX035_DESK_MODEL', str(Path(__file__).resolve().parent.parent/'reference/desk/desk-proto.FCStd')))
doc = A.openDocument(str(model))
tests = []
with tempfile.TemporaryDirectory(prefix='cx035-desk-validation-') as directory:
    out = Path(directory)
    baseline = export_lists(doc, out)
    def hashes():
        return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in out.iterdir()}
    before = hashes()
    def refused(case):
        try:
            export_lists(doc, out)
        except ValueError as error:
            tests.append({'case': case, 'refusal': str(error)})
        else:
            raise AssertionError('Invalid case exported: '+str(case))
        assert hashes() == before, 'Refusal changed existing exports'
    for changes in [{'CassetteRows':6,'HeightUnits':12,'DeskHeight':600},
                    {'FrameFamily':2}, {'GridX':1.5}, {'RunningClearance':200},
                    {'BaseClearance':0.5}, {'SlideLength':350},
                    {'RunnerClearance':.6}, {'RunnerHeadWidth':9}]:
        old = {k:doc.Parameters.getContents(doc.Parameters.getCellFromAlias(k)) for k in changes}
        for k,v in changes.items():
            doc.Parameters.set(doc.Parameters.getCellFromAlias(k), str(v))
        refused(changes)
        for k,v in old.items():
            doc.Parameters.set(doc.Parameters.getCellFromAlias(k), v)
    # A matching quantity alone must not disguise mixed-size printable parts.
    import Part
    mixed=doc.addObject('Part::Feature','MixedPrintControl')
    mixed.Shape=Part.makeCompound([Part.makeBox(2,3,4),Part.makeBox(5,3,4,A.Vector(10,0,0))])
    mixed.addProperty('App::PropertyInteger','PrintQuantity');mixed.PrintQuantity=2
    mixed.addProperty('App::PropertyString','PrintMaterial');mixed.PrintMaterial='control'
    refused('mixed solid dimensions under one print row')
    doc.removeObject(mixed.Name)
    hardware=next(o for o in doc.Objects if 'HardwareSetQuantity' in o.PropertiesList)
    hardware.HardwareSetQuantity=2
    refused('hardware set quantity differs from modeled solids')
    hardware.HardwareSetQuantity=1
    invalid = doc.addObject('Part::Feature', 'InvalidManufacturingProbe')
    invalid.addProperty('App::PropertyBool', 'ManufacturingFinal')
    invalid.ManufacturingFinal = True
    refused('null manufacturing shape')
    doc.removeObject(invalid.Name)
    printable = next(o for o in doc.Objects if 'PrintQuantity' in o.PropertiesList and o.PrintQuantity > 0)
    expression = dict(printable.ExpressionEngine)['PrintQuantity']
    printable.setExpression('PrintQuantity', None)
    printable.PrintQuantity += 1
    refused('print quantity differs from modeled solids')
    printable.setExpression('PrintQuantity', expression)
    doc.Parameters.set(doc.Parameters.getCellFromAlias('SlideFamily'), '1');doc.recompute()
    with tempfile.TemporaryDirectory(prefix='cx035-runner-restored-') as runner_directory:
        runner_export=export_lists(doc,runner_directory)
    runner_export['selected_slide_solids']=len(doc.SelectedSlides.Shape.Solids)
    runner_export['gaps_mm']=[doc.RunnerRailLeft.Shape.distToShape(doc.RunnerRiderLeft.Shape)[0],doc.RunnerRailRight.Shape.distToShape(doc.RunnerRiderRight.Shape)[0]]
    assert runner_export['cut_parts']==18 and runner_export['cut_total_mm']==11608
    assert runner_export['selected_slide_solids']==12 and all(abs(v-.5)<1e-7 for v in runner_export['gaps_mm'])
    rider=next(o for o in doc.Objects if o.Label.startswith('Runner rider') and 'PrintQuantity' in o.PropertiesList)
    expression=dict(rider.ExpressionEngine)['PrintQuantity']
    rider.setExpression('PrintQuantity',None);rider.PrintQuantity=-1
    refused('negative runner print quantity')
    rider.setExpression('PrintQuantity',expression)
    rail=next(o for o in doc.Objects if 'CutQuantity' in o.PropertiesList)
    expression=dict(rail.ExpressionEngine)['CutQuantity']
    rail.setExpression('CutQuantity',None);rail.CutQuantity+=1
    refused('runner cut quantity differs from modeled solids')
    rail.setExpression('CutQuantity',expression)
    doc.Parameters.set(doc.Parameters.getCellFromAlias('SlideFamily'), '0')
    assert export_lists(doc, out) == baseline
    assert hashes() == before
report = {'default':baseline['parameter_validation'], 'rejected':tests,
          'runner_after_reopen':runner_export,
          'existing_exports_unchanged':True, 'restored_valid_export':True,
          'model_sha256':hashlib.sha256(model.read_bytes()).hexdigest(),
          'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
          'engine_version':A.Version(),
          'date':datetime.now(timezone.utc).isoformat(),
          'exporter_sha256':hashlib.sha256(Path(__file__).with_name('desk_proto.py').read_bytes()).hexdigest()}
target = Path(os.environ.get('CX035_VALIDATION_OUT', str(model.parent/'VALIDATION.json')))
target.write_text(json.dumps(report, indent=2, sort_keys=True)+'\n')
A.closeDocument(doc.Name)
print('VALIDATION_PASS', json.dumps(report))
