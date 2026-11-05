"""@module mech.custom.freecad.mathshapes_gui_probe
Native Pad task-panel and Fasteners tap commands, then independent headless
regeneration. Set CX035_MATHSHAPES_GUI_OUT; screenshots remain external.
"""
from pathlib import Path
from datetime import datetime,timezone
import FreeCAD as App,Part
import os,sys,json,hashlib,traceback,math,re
source=Path(__file__).resolve();refs=source.parents[1]/'reference'
sys.path.insert(0,str(source.parent))
from native_step import regenerate,export_shapes
out=Path(os.environ['CX035_MATHSHAPES_GUI_OUT']);out.mkdir(parents=True,exist_ok=True)
shots=Path.home()/'collab/mech-freecad/shots'/out.name;shots.mkdir(parents=True,exist_ok=True)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
wb=Path(App.getUserAppDataDir())/'Mod/Fasteners';origin=json.loads((wb/'SOURCE.json').read_text())
assert origin['commit']=='fddd07af422b7d3a69098b32333711c5eeae184c'
for n,m in origin['files'].items():assert sha(wb/n)==m['sha256']
sys.path.insert(0,str(wb));import FastenersCmd
pad_reference=json.loads((refs/'mathshapes-pad/COMPARE.json').read_text())
thread_reference=json.loads((refs/'mathshapes-iso-thread/COMPARE.json').read_text())
records={};screenshots={};interactions={}
def shot(name):
 Gui.Selection.clearSelection();Gui.updateGui()
 Gui.activeDocument().activeView().viewAxonometric()
 loop=QtCore.QEventLoop();QtCore.QTimer.singleShot(500,loop.quit);loop.exec()
 Gui.activeDocument().activeView().fitAll();Gui.updateGui()
 loop=QtCore.QEventLoop();QtCore.QTimer.singleShot(300,loop.quit);loop.exec()
 p=shots/(name+'.png');Gui.getMainWindow().grab().save(str(p));screenshots[name]=dict(path=str(p),sha256=sha(p))
def measure(doc,kind,obj):
 regenerate(doc);shape=obj.Shape
 errors={o.Name:list(o.State) for o in doc.Objects if 'Invalid' in o.State or 'Error' in o.State}
 assert not errors and shape.isValid() and len(shape.Solids)==1
 expected=pad_reference['total_volume_mm3']['freecad'] if kind=='pad' else thread_reference['groove_volume_mm3']
 row=dict(volume_mm3=shape.Volume,baseline_volume_mm3=expected,volume_error_mm3=abs(shape.Volume-expected),valid=shape.isValid(),solids=len(shape.Solids),errors=errors)
 assert row['volume_error_mm3']<1e-7,row
 if kind=='pad':
  row['pad_length_mm']=float(obj.Length);row['delta_volume_mm3']=shape.Volume-doc.Cylinder.Shape.Volume
  row['polari_delta_volume_mm3']=pad_reference['pad_delta_volume_mm3']['polari']
  assert abs(row['delta_volume_mm3']-row['polari_delta_volume_mm3'])<1e-8
 else:
  tap=obj.Base
  row['tap_volume_mm3']=tap.Shape.Volume;row['tap_diameter']=str(tap.Diameter)
  row['tap_length_mm']=float(tap.Length);row['tap_proxy']=type(tap.Proxy).__name__
  section=tap.Shape.section(Part.makePlane(8,8,App.Vector(-4,-4,-20)))
  radii=[math.hypot(v.x,v.y) for edge in section.Edges for v in edge.discretize(200)]
  row['minor_diameter_mm']=2*min(radii);row['major_diameter_mm']=2*max(radii)
  minor=5-1.25*math.sqrt(3)/2*.8
  line=Part.makeLine(App.Vector((minor+5)/4,0,-40),App.Vector((minor+5)/4,0,0))
  centers=sorted(edge.CenterOfMass.z for edge in shape.common(line).Edges)
  pitches=[centers[i+1]-centers[i] for i in range(1,len(centers)-2)]
  assert len(pitches)>40 and max(abs(v-.8) for v in pitches)<1e-5
  row['pitch_min_mm']=min(pitches);row['pitch_max_mm']=max(pitches);row['pitch_intervals']=len(pitches)
  assert abs(row['minor_diameter_mm']-thread_reference['minor_diameter_mm']['freecad'])<1e-7
  assert abs(row['major_diameter_mm']-thread_reference['major_diameter_mm']['freecad'])<1e-7
  row['existing_field_comparisons']=thread_reference['removed_volume_comparisons']
 if App.GuiUp:
  doc.saveAs(str(out/(kind+'.FCStd')));shot(kind)
  row['visible']=obj.ViewObject.Visibility
 row['step_export']=export_shapes([(obj.PolariRow,obj.Shape)],out/(kind+('.gui.step' if App.GuiUp else '.headless.step')))
 imported=Part.Shape();imported.read(str(out/(kind+('.gui.step' if App.GuiUp else '.headless.step'))))
 row['step_valid']=imported.isValid();row['step_volume_mm3']=imported.Volume;row['step_relative_error']=abs(imported.Volume-shape.Volume)/shape.Volume
 assert row['step_valid'] and row['step_relative_error']<.001
 row['model_sha256']=sha(out/(kind+'.FCStd'))
 if not App.GuiUp:
  a=(out/(kind+'.gui.step')).read_text();b=(out/(kind+'.headless.step')).read_text()
  normalize=lambda s:re.sub(r"(FILE_NAME\([^,]*,\s*')[^']+",r'\g<1>2000-01-01T00:00:00',s,count=1)
  row['raw_step_equal']=a==b;row['timestamp_normalized_step_equal']=normalize(a)==normalize(b)
  assert row['raw_step_equal'],kind
 records[kind]=row
 App.closeDocument(doc.Name)
def finish():
 data=dict(step_helper_sha256=sha(source.with_name('native_step.py')),engine_version=App.Version(),gui_up=App.GuiUp,date=datetime.now(timezone.utc).isoformat(),script_sha256=sha(source),workbench_commit=origin['commit'],workbench_source_sha256=sha(wb/'SOURCE.json'),baseline_sha256={n:sha(refs/n/'COMPARE.json') for n in ['mathshapes-pad','mathshapes-iso-thread']},input_pad_sha256=sha(refs/'mathshapes-pad/mathshapes-pad.FCStd'),cases=records,screenshots=screenshots,interactions=interactions,files={p.name:dict(sha256=sha(p),bytes=p.stat().st_size) for p in out.iterdir() if p.suffix in ['.FCStd','.step'] and (not App.GuiUp or '.headless.' not in p.name)},method='Pad command on existing constrained sketch, task-panel height entry; Fasteners FSScrewTap with property assignment and native Part_Cut. Headless mode forces saved features to regenerate. Not physical-display evidence.')
 (out/('GUI_REFERENCE.json' if App.GuiUp else 'HEADLESS_REFERENCE.json')).write_text(json.dumps(data,indent=2)+'\n')
 if App.GuiUp:Gui.getMainWindow().close()
def thread():
 doc=App.newDocument('NativeMetricThread');Gui.activateWorkbench('FastenersWorkbench');Gui.Selection.clearSelection();Gui.runCommand('FSScrewTap',0)
 taps=[o for o in doc.Objects if hasattr(o,'Diameter') and hasattr(o,'Thread')];assert len(taps)==1
 tap=taps[0];tap.Label='MetricTap'
 tap.Diameter='M5';tap.Length=40;tap.Thread=True;tap.LeftHanded=False;doc.recompute()
 minor=5-1.25*math.sqrt(3)/2*.8
 bore=doc.addObject('Part::Cylinder','MinorBore');bore.Radius=minor/2;bore.Height=40;bore.Placement.Rotation=App.Rotation(App.Vector(1,0,0),180)
 doc.recompute();Gui.activateWorkbench('PartWorkbench');Gui.Selection.clearSelection();Gui.Selection.addSelection(tap);Gui.Selection.addSelection(bore);Gui.runCommand('Part_Cut',0)
 cuts=[o for o in doc.Objects if o.TypeId=='Part::Cut'];assert len(cuts)==1
 for o in doc.Objects:
  if o.ViewObject:o.ViewObject.Visibility=False
 cuts[0].ViewObject.Visibility=True
 for o in [tap,bore,cuts[0]]:
  o.addProperty('App::PropertyString','PolariRow','Polari');o.PolariRow='AnchoredOffset:demo-m5-internal-thread'
 measure(doc,'thread',cuts[0]);finish()
def accept_pad():
 try:
  edit=Gui.getMainWindow().findChild(QtWidgets.QAbstractSpinBox,'lengthEdit');assert edit is not None
  line=edit.findChild(QtWidgets.QLineEdit);assert line is not None
  line.setFocus();line.selectAll();QtTest.QTest.keyClicks(line,'5 mm');QtTest.QTest.keyClick(line,QtCore.Qt.Key_Tab)
  buttons=[b for b in Gui.getMainWindow().findChildren(QtWidgets.QPushButton) if b.isVisible() and b.text().replace('&','')=='OK'];assert len(buttons)==1,[b.text() for b in buttons]
  interactions['pad_length_control_text']=edit.text();interactions['accept_button']=buttons[0].text();shot('pad-task')
  buttons[0].click();doc=App.ActiveDocument;pad=doc.getObject('Pad');assert abs(float(pad.Length)-5)<1e-9
  for prop in ['PolariRow','PolariAnchor']:
   pad.addProperty('App::PropertyString',prop,'Polari');setattr(pad,prop,getattr(doc.CylinderWithPad,prop))
  pad.setExpression('Length','Parameters.PadHeight');doc.recompute()
  for o in doc.Objects:
   if o.ViewObject:o.ViewObject.Visibility=False
  doc.CylinderWithPad.ViewObject.Visibility=True;pad.ViewObject.Visibility=True
  measure(doc,'pad',pad);thread()
 except Exception:(out/'ERROR.txt').write_text(traceback.format_exc())
def run_gui():
 try:
  doc=App.openDocument(str(refs/'mathshapes-pad/mathshapes-pad.FCStd'));doc.removeObject('SquarePad');doc.CylinderWithPad.Tip=doc.Cylinder;doc.recompute()
  doc.CylinderWithPad.ViewObject.Visibility=True;doc.Cylinder.ViewObject.Visibility=True;doc.PadSketch.ViewObject.Visibility=True
  Gui.activateWorkbench('PartDesignWorkbench');Gui.Selection.clearSelection();Gui.Selection.addSelection(doc.PadSketch);Gui.runCommand('PartDesign_Pad',0)
  QtCore.QTimer.singleShot(1000,accept_pad)
 except Exception:(out/'ERROR.txt').write_text(traceback.format_exc())
if App.GuiUp:
 import FreeCADGui as Gui
 from PySide import QtCore,QtWidgets
 from PySide6 import QtTest
 QtCore.QTimer.singleShot(1500,run_gui)
else:
 for kind in ['pad','thread']:
  doc=App.openDocument(str(out/(kind+'.FCStd')))
  for o in doc.Objects:
   if hasattr(o,'Shape'):o.touch()
  doc.recompute()
  obj=doc.getObject('Pad') if kind=='pad' else next(o for o in doc.Objects if o.TypeId=='Part::Cut')
  measure(doc,kind,obj)
 finish()
