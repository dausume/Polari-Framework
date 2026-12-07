"""@module mech.custom.freecad.gridfinity_gui_probe
Create required Gridfinity sizes with native GUI workbench commands, then restore
those saves independently with FreeCADCmd. Set CX035_GRIDFINITY_GUI_OUT to shared
output directory. Screenshots remain external. Exact raw STEP equality is checked.
"""
import FreeCAD as App, Part, freecad
from pathlib import Path
from datetime import datetime,timezone
import os,json,hashlib,traceback,re,sys
source=Path(__file__).resolve();refs=source.parents[1]/'reference'
sys.path.insert(0,str(source.parent))
from native_step import regenerate,export_shapes
out=Path(os.environ['CX035_GRIDFINITY_GUI_OUT']);out.mkdir(parents=True,exist_ok=True)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
wb=Path(App.getUserAppDataDir())/'Mod/Gridfinity';origin=json.loads((wb/'SOURCE.json').read_text())
assert origin['commit']=='6caeb02812bf3b389110c205c6fd48638353e957'
for name,meta in origin['files'].items():assert sha(wb/name)==meta['sha256'],name
if str(wb/'freecad') not in freecad.__path__:freecad.__path__.append(str(wb/'freecad'))
from freecad.gridfinity_workbench import features
baseline=json.loads((refs/'gridfinity/COMPARE.json').read_text())['records']
cases=[('Bin1x1x3','CreateSimpleStorageBin',1,1,3),('Bin2x2x6','CreateSimpleStorageBin',2,2,6),('Bin3x2x6','CreateSimpleStorageBin',3,2,6),('Plate2x2','CreateBaseplate',2,2,None),('Plate3x2','CreateBaseplate',3,2,None)]
def value(v):
 if isinstance(v,(str,bool,int,float)):return v
 if hasattr(v,'Value'):return v.Value
 return str(v)
def run():
 records={};shots={}
 if App.GuiUp:
  import FreeCADGui as Gui
  Gui.activateWorkbench('GridfinityWorkbench')
 for name,command,x,y,h in cases:
  if App.GuiUp:
   doc=App.newDocument(name)
   Gui.runCommand(command,0)
   candidates=[o for o in doc.Objects if isinstance(getattr(o,'Proxy',None),(features.SimpleStorageBin,features.Baseplate))]
   assert len(candidates)==1,[o.Name for o in candidates]
   obj=candidates[0];obj.xGridUnits=x;obj.yGridUnits=y
   if h is not None:obj.HeightUnits=h
   doc.recompute()
   Gui.activeDocument().activeView().viewAxonometric();Gui.activeDocument().activeView().fitAll();Gui.updateGui()
   doc.saveAs(str(out/(name+'.FCStd')))
   folder=Path.home()/'collab/mech-freecad/shots'/out.name;folder.mkdir(parents=True,exist_ok=True)
   picture=folder/(name+'.png');Gui.getMainWindow().grab().save(str(picture));shots[name]=dict(path=str(picture),sha256=sha(picture))

  else:
   doc=App.openDocument(str(out/(name+'.FCStd')));doc.recompute()
   candidates=[o for o in doc.Objects if hasattr(o,'Shape') and not o.Shape.isNull()]
   assert len(candidates)==1
   obj=candidates[0];obj.touch();doc.recompute()

  regenerate(doc)
  step=out/(name+('.step' if App.GuiUp else '.headless.step'))
  step_export=export_shapes([('reference:gridfinity:'+name,obj.Shape)],step)
  s=obj.Shape;b=s.BoundBox;expected=baseline[name]
  row=dict(command=command,object=obj.Name,application_proxy=type(obj.Proxy).__name__,volume_mm3=s.Volume,bbox_mm=[b.XLength,b.YLength,b.ZLength],valid=s.isValid(),solids=len(s.Solids),properties={p:value(getattr(obj,p)) for p in expected['properties']},errors={o.Name:list(o.State) for o in doc.Objects if 'Invalid' in o.State or 'Error' in o.State},model_sha256=sha(out/(name+'.FCStd')))
  row['step_export']=step_export
  row['volume_error_mm3']=abs(row['volume_mm3']-expected['volume_mm3'])
  row['bbox_error_mm']=max(abs(a-b) for a,b in zip(row['bbox_mm'],expected['bbox_mm']))
  assert row['valid'] and row['solids']==1 and not row['errors']
  assert row['volume_error_mm3']<1e-7 and row['bbox_error_mm']<1e-7
  assert row['properties']==expected['properties']
  exported=Part.Shape();exported.read(str(step))
  row['step_valid']=exported.isValid();row['step_volume_mm3']=exported.Volume
  row['step_volume_error_mm3']=abs(exported.Volume-s.Volume)
  assert row['step_valid'] and len(exported.Solids)==1 and row['step_volume_error_mm3']<1e-5
  if not App.GuiUp:
   raw=(out/(name+'.step')).read_text();other=(out/(name+'.headless.step')).read_text()
   norm=lambda text:re.sub(r"(FILE_NAME\([^,]*,\s*')[^']+",r'\g<1>2000-01-01T00:00:00',text,count=1)
   row['raw_step_equal']=raw==other;row['timestamp_normalized_step_equal']=norm(raw)==norm(other)
   assert row['raw_step_equal'],name
  if App.GuiUp:row['view_proxy']=type(obj.ViewObject.Proxy).__name__;row['visible']=obj.ViewObject.Visibility
  records[name]=row;App.closeDocument(doc.Name)
 # Cover the combined baseline export, including its two diagnostic variants.
 baseline_ref=json.loads((refs/'gridfinity/REFERENCE.json').read_text())
 combined_input=refs/'gridfinity/gridfinity.FCStd' if App.GuiUp else out/'gridfinity-all.FCStd'
 doc=App.openDocument(str(combined_input));regenerate(doc)
 by_identity={o.PolariRow:o for o in doc.Objects if getattr(o,'PolariRow','').startswith('reference:gridfinity:')}
 identities=baseline_ref['step_export']['products']
 combined=export_shapes([(identity,by_identity[identity].Shape) for identity in identities],out/('gridfinity-all'+('.step' if App.GuiUp else '.headless.step')))
 assert combined['sha256']==baseline_ref['step_export']['sha256']
 if App.GuiUp:doc.saveAs(str(out/'gridfinity-all.FCStd'))
 App.closeDocument(doc.Name)
 data=dict(combined_step_export=combined,step_helper_sha256=sha(source.with_name('native_step.py')),engine_version=App.Version(),date=datetime.now(timezone.utc).isoformat(),script_sha256=sha(source),workbench_source_sha256=sha(wb/'SOURCE.json'),workbench_commit=origin['commit'],baseline_sha256=sha(refs/'gridfinity/COMPARE.json'),files={p.name:dict(sha256=sha(p),bytes=p.stat().st_size) for p in out.iterdir() if p.suffix in ['.FCStd','.step'] and (not App.GuiUp or '.headless.' not in p.name)},gui_up=App.GuiUp,cases=records,screenshots=shots,scope='Native GUI commands and parameter assignment, compared to existing independent headless workbench generation; headless mode restores GUI saves, touches objects and regenerates through native workbench proxies. Exact raw STEP equality checked using shared native writer; no keyboard interaction claim.')
 (out/('GUI_REFERENCE.json' if App.GuiUp else 'HEADLESS_REFERENCE.json')).write_text(json.dumps(data,indent=2)+'\n')
 if App.GuiUp:Gui.getMainWindow().close()
if App.GuiUp:
 from PySide import QtCore
 def guarded():
  try:run()
  except Exception:(out/'ERROR.txt').write_text(traceback.format_exc())
 QtCore.QTimer.singleShot(1500,guarded)
else:run()
