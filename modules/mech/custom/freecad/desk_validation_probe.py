"""@module mech.custom.freecad.desk_validation_probe
Reopen desk model and prove refused exports preserve existing CSVs.
Run with FreeCADCmd; CX035_DESK_MODEL and CX035_VALIDATION_OUT override paths.
"""
import hashlib, json, os, sys, tempfile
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
                    {'BaseClearance':0.5}, {'SlideLength':350}]:
        old = {k:doc.Parameters.getContents(doc.Parameters.getCellFromAlias(k)) for k in changes}
        for k,v in changes.items():
            doc.Parameters.set(doc.Parameters.getCellFromAlias(k), str(v))
        refused(changes)
        for k,v in old.items():
            doc.Parameters.set(doc.Parameters.getCellFromAlias(k), v)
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
    assert export_lists(doc, out) == baseline
    assert hashes() == before
report = {'default':baseline['parameter_validation'], 'rejected':tests,
          'existing_exports_unchanged':True, 'restored_valid_export':True,
          'model_sha256':hashlib.sha256(model.read_bytes()).hexdigest(),
          'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
          'engine_version':A.Version()}
target = Path(os.environ.get('CX035_VALIDATION_OUT', str(model.parent/'VALIDATION.json')))
target.write_text(json.dumps(report, indent=2, sort_keys=True)+'\n')
A.closeDocument(doc.Name)
print('VALIDATION_PASS', json.dumps(report))
