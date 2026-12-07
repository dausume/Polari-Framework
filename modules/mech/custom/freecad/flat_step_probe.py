"""@module mech.custom.freecad.flat_step_probe
Isolate GUI/headless geometry-only STEP export after reopening canonical fixtures.
Set CX035_FLAT_STEP_OUT. Run same script in a native GUI macro and FreeCADCmd.
Raw files are preserved; normalized files change FILE_NAME timestamp only.
"""
from pathlib import Path
import FreeCAD as A,Part,os,json,re,hashlib,traceback
source=Path(__file__).resolve()
root=source.parents[1]/'reference'
out=Path(os.environ['CX035_FLAT_STEP_OUT'])/('gui' if A.GuiUp else 'headless');out.mkdir(parents=True,exist_ok=True)
def run():
 rows=[]
 for name in ['mfx-1','mfx-2','mfx-3']:
  doc=A.openDocument(str(root/name/(name+'.FCStd')));doc.recompute();exports=[]
  parts=[o for o in doc.Objects if o.TypeId=='App::Part' and getattr(o,'PolariRow','').startswith('MechPartInstance:')]
  for part in parts:
   candidates=[o for o in part.Group if hasattr(o,'Shape') and not o.Shape.isNull() and len(o.Shape.Solids)>0]
   tips=[o for o in candidates if not any(p in candidates for p in o.InList)]
   assert len(tips)==1
   e=doc.addObject('Part::Feature','ExportShape');e.Label=part.Label
   shape=tips[0].Shape.copy();shape.Placement=part.Placement*shape.Placement;e.Shape=shape;exports.append(e)
  path=out/(name+'.step');Part.export(exports,str(path));raw=path.read_text()
  norm=re.sub(r"(FILE_NAME\([^,]*,\s*')[^']+",r'\g<1>2000-01-01T00:00:00',raw,count=1)
  (out/(name+'.normalized.step')).write_text(norm)
  s=Part.Shape();s.read(str(path));rows.append(dict(name=name,valid=s.isValid(),solids=len(s.Solids),volume_mm3=s.Volume,input_sha256=hashlib.sha256((root/name/(name+'.FCStd')).read_bytes()).hexdigest(),canonical_equal=norm==(root/name/(name+'.step')).read_text()))
  A.closeDocument(doc.Name)
 from datetime import datetime,timezone
 data=dict(gui_up=A.GuiUp,engine_version=A.Version(),date=datetime.now(timezone.utc).isoformat(),script_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),rows=rows,files={p.name:dict(sha256=hashlib.sha256(p.read_bytes()).hexdigest(),bytes=p.stat().st_size) for p in out.glob('*.step')},scope='Part.export of finished shapes after opening and recomputing canonical files; not Std_Export or a fresh geometry build; timestamp-only normalization kept separately')
 (out/'REFERENCE.json').write_text(json.dumps(data,indent=2)+'\n')
 if A.GuiUp:
  import FreeCADGui as G
  G.getMainWindow().close()
if A.GuiUp:
 from PySide import QtCore
 def guarded():
  try:run()
  except Exception:(out/'ERROR.txt').write_text(traceback.format_exc())
 QtCore.QTimer.singleShot(1000,guarded)
else:run()
