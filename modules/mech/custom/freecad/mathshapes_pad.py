"""@module mech.custom.freecad.mathshapes_pad
CX-035 F: named Polari offset analyses -> native FreeCAD sketches and Pads.
First run with system Python / PYTHONPATH=.:modules and CX035_PAD_EXPORT=path.
Then FreeCADCmd with CX035_PAD_INPUT=path CX035_PAD_OUT=directory.
MathShapes seed lengths are cm; FreeCAD geometry is mm (factor ten).
"""
import hashlib
import json
import math
import os
import re
from pathlib import Path
from datetime import datetime, timezone


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def export(path):
    from types import SimpleNamespace
    from mathshapes.shape_seed import SEED_MATH_SHAPES
    from mathshapes.shape_anchor_seed import SEED_SHAPE_ANCHORS, SEED_ANCHORED_OFFSETS, SEED_SHAPE_ANCHOR_ANALYSES
    from polariNoCode.analysis_calls import call_analysis
    tables = {name: {r['name']: SimpleNamespace(**r) for r in rows} for name, rows in [
        ('MathShapeDefinition', SEED_MATH_SHAPES), ('ShapeAnchor', SEED_SHAPE_ANCHORS),
        ('AnchoredOffset', SEED_ANCHORED_OFFSETS), ('AnalysisDefinition', SEED_SHAPE_ANCHOR_ANALYSES)]}
    original = vars(tables['AnchoredOffset']['demo-cylinder-top-pad']).copy()
    probe = dict(original, name='cx035-square-pad', extent_json=json.dumps({'side': 2.0}))
    tables['AnchoredOffset'][probe['name']] = SimpleNamespace(**probe)
    manager = SimpleNamespace(objectTables=tables)
    result = call_analysis(manager, 'ms-offset-result', {'offset': probe['name']})
    sampled = call_analysis(manager, 'ms-offset-sample', {'offset': probe['name'], 'grid': 72})
    if not result['ok'] or not sampled['ok']:
        raise RuntimeError((result, sampled))
    p = Path(path); p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({'original_seed': original, 'probe_row': probe,
        'override_basis': 'knob: handoff F explicitly requests side 2 cm',
        'parent': vars(tables['MathShapeDefinition']['demo-cylinder']),
        'anchor': vars(tables['ShapeAnchor'][probe['anchor_ref']]),
        'length_unit': 'cm', 'mm_per_unit': 10, 'result_analysis': result,
        'sample_analysis': sampled, 'script_sha256': sha(__file__)}, indent=2)+'\n')


def build():
    import FreeCAD as App
    import Part
    import Sketcher
    source = Path(os.environ['CX035_PAD_INPUT'])
    data = json.loads(source.read_text())
    out = Path(os.environ['CX035_PAD_OUT']); out.mkdir(parents=True, exist_ok=True)
    scale = data['mm_per_unit']
    params = json.loads(data['parent']['parameters_json'])
    side = json.loads(data['probe_row']['extent_json'])['side'] * scale
    height = data['probe_row']['t'] * scale
    radius, depth = params['radius']*scale, params['height']*scale
    doc = App.newDocument('MathShapesPad')
    sheet = doc.addObject('Spreadsheet::Sheet', 'Parameters')
    for n,(alias,value) in enumerate([('Radius',radius),('Depth',depth),('Side',side),('PadHeight',height)],1):
        sheet.set('A'+str(n),alias);sheet.set('B'+str(n),str(value)+' mm');sheet.setAlias('B'+str(n),alias)
    body = doc.addObject('PartDesign::Body','CylinderWithPad')
    circle = body.newObject('Sketcher::SketchObject','CylinderSketch')
    circle.addGeometry(Part.Circle(App.Vector(),App.Vector(0,0,1),radius),False)
    circle.addConstraint(Sketcher.Constraint('Diameter',0,radius*2))
    circle.addConstraint(Sketcher.Constraint('Coincident',0,3,-1,1))
    circle.setExpression('Constraints[0]','Parameters.Radius * 2')
    circle.setExpression('Placement.Base.z','-Parameters.Depth / 2')
    cylinder = body.newObject('PartDesign::Pad','Cylinder')
    cylinder.Profile=circle;cylinder.setExpression('Length','Parameters.Depth')
    doc.recompute()
    base_volume=cylinder.Shape.Volume
    sketch = body.newObject('Sketcher::SketchObject','PadSketch')
    sketch.setExpression('Placement.Base.z','Parameters.Depth / 2')
    points=[(-side/2,-side/2),(side/2,-side/2),(side/2,side/2),(-side/2,side/2)]
    for i in range(4):
        a,b=points[i],points[(i+1)%4]
        sketch.addGeometry(Part.LineSegment(App.Vector(*a,0),App.Vector(*b,0)),False)
    # Block each endpoint through dimensional expressions rather than a frozen shape.
    for i in range(4):
        sketch.addConstraint(Sketcher.Constraint('Coincident',i,2,(i+1)%4,1))
        sketch.addConstraint(Sketcher.Constraint('Horizontal' if i%2==0 else 'Vertical',i))
    k=sketch.addConstraint(Sketcher.Constraint('DistanceX',0,1,-side/2));sketch.setExpression('Constraints[%d]'%k,'-Parameters.Side / 2')
    k=sketch.addConstraint(Sketcher.Constraint('DistanceY',0,1,-side/2));sketch.setExpression('Constraints[%d]'%k,'-Parameters.Side / 2')
    k=sketch.addConstraint(Sketcher.Constraint('Distance',0,side));sketch.setExpression('Constraints[%d]'%k,'Parameters.Side')
    k=sketch.addConstraint(Sketcher.Constraint('Distance',1,side));sketch.setExpression('Constraints[%d]'%k,'Parameters.Side')
    pad=body.newObject('PartDesign::Pad','SquarePad');pad.Profile=sketch;pad.setExpression('Length','Parameters.PadHeight')
    for obj in (body,sketch,pad):
        obj.addProperty('App::PropertyString','PolariRow','Polari');obj.PolariRow='AnchoredOffset:'+data['probe_row']['name']
        obj.addProperty('App::PropertyString','PolariAnchor','Polari');obj.PolariAnchor=data['probe_row']['anchor_ref']
    doc.recompute()
    if pad.Shape.isNull() or not pad.Shape.isValid(): raise RuntimeError('Pad geometry invalid')
    total=pad.Shape.Volume; delta=total-base_volume
    doc.saveAs(str(out/'mathshapes-pad.FCStd'))
    Part.export([body],str(out/'mathshapes-pad.step'))
    # OCCT inserts wall-clock time in STEP metadata. Canonicalize only that
    # header field, preserving every DATA entity, for byte-reproducible export.
    step_path=out/'mathshapes-pad.step'
    text=step_path.read_text()
    raw_step_sha=sha(step_path)
    text,count=re.subn(r"(FILE_NAME\('Open CASCADE Shape Model',')[^']+",
                       r"\g<1>2000-01-01T00:00:00",text,count=1)
    if count != 1: raise RuntimeError('Unrecognized STEP header; refusing normalization')
    step_path.write_text(text)
    restored=Part.Shape();restored.read(str(step_path))
    polari=data['sample_analysis']['deltaVolume']*scale**3
    cmp={'pad_delta_volume_mm3':{'polari':polari,'freecad':delta,'tolerance':1e-8,
         'verdict':'pass' if abs(polari-delta)<=1e-8 else 'diverges',
         'note':data['sample_analysis']['method']},
         'total_volume_mm3':{'polari':data['sample_analysis']['resultVolume']*scale**3,
                            'freecad':total,'tolerance_relative':0.02,
                            'note':'Polari parent cylinder volume is sampled; FreeCAD is analytic'},
         'step_reimport_delta_mm3':abs(restored.Volume-total)}
    cmp['total_volume_mm3']['relative_error']=abs(cmp['total_volume_mm3']['polari']-total)/total
    cmp['total_volume_mm3']['verdict']='pass' if cmp['total_volume_mm3']['relative_error']<=0.02 else 'diverges'
    # Exercise the spreadsheet, then restore the reference values.
    sheet.set('B3','10 mm');doc.recompute()
    cmp['spreadsheet_side_10_delta_mm3']=pad.Shape.Volume-base_volume
    sheet.set('B3',str(side)+' mm');doc.recompute()
    if not math.isclose(cmp['spreadsheet_side_10_delta_mm3'],500,abs_tol=1e-8):
        raise RuntimeError('Spreadsheet change failed to regenerate the pad')
    if cmp['step_reimport_delta_mm3']>1e-8: raise RuntimeError('STEP reimport changed volume')
    (out/'COMPARE.json').write_text(json.dumps(cmp,indent=2)+'\n')
    ref={'engine_version':App.Version(),'date':datetime.now(timezone.utc).isoformat(),
         'script_sha256':sha(__file__),'input_sha256':sha(source),'gui_verified':False,
         'raw_step_sha256':raw_step_sha,
         'step_normalization':'FILE_NAME timestamp only -> 2000-01-01T00:00:00; DATA entities unchanged',
         'files':{p.name:{'sha256':sha(p),'bytes':p.stat().st_size} for p in out.iterdir()
                  if p.suffix in ('.FCStd','.step') or p.name=='COMPARE.json'}}
    (out/'REFERENCE.json').write_text(json.dumps(ref,indent=2)+'\n')
    App.closeDocument(doc.Name)

if os.environ.get('CX035_PAD_EXPORT'):
    export(os.environ['CX035_PAD_EXPORT'])
if os.environ.get('CX035_PAD_INPUT'):
    build()
