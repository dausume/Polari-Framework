"""@module mech.custom.freecad.fixture_step_probe
Verify fresh builder outputs in native GUI, then reopen GUI saves headlessly.
CX035_STEP_BUILD_ROOT contains mfx-1/2/3 builder output directories. Run this
script first through a GUI macro, then FreeCADCmd. Raw hashes must match each
builder and repeat exports in one process. No timestamp normalization.
"""
import FreeCAD as A,Part,sys,os,json,hashlib,traceback
from pathlib import Path
source=Path(__file__).resolve()
sys.path.insert(0,str(source.parent))
from native_step import regenerate,export_shapes
root=Path(os.environ['CX035_STEP_BUILD_ROOT']);out=root/('gui' if A.GuiUp else 'reopened');out.mkdir(exist_ok=True)
def run():
 rows=[]
 for name in ['mfx-1','mfx-2','mfx-3']:
  input=root/name/(name+'.FCStd') if A.GuiUp else root/'gui'/(name+'.FCStd')
  doc=A.openDocument(str(input));regenerate(doc)
  parts=[o for o in doc.Objects if o.TypeId=='App::Part' and getattr(o,'PolariRow','').startswith('MechPartInstance:')]
  items=[]
  for p in parts:
   candidates=[o for o in p.Group if hasattr(o,'Shape') and not o.Shape.isNull() and o.Shape.Solids]
   tips=[o for o in candidates if not any(parent in candidates for parent in o.InList)];assert len(tips)==1
   shape=tips[0].Shape.copy();shape.Placement=p.Placement*shape.Placement;items.append((p.PolariRow,shape))
  ref=json.loads((root/name/'REFERENCE.json').read_text());order=ref['step_export']['products'];items.sort(key=lambda item:order.index(item[0]))
  result=export_shapes(items,out/(name+'.step'));again=export_shapes(items,out/(name+'.repeat.step'));assert result['sha256']==again['sha256']
  assert result['sha256']==ref['raw_step_sha256'],name
  doc.saveAs(str(out/(name+'.FCStd')))
  rows.append(dict(name=name,input_sha256=hashlib.sha256(input.read_bytes()).hexdigest(),result=result,repeat_equal=True,canonical_build_equal=True))
  A.closeDocument(doc.Name)
 report=dict(gui_up=A.GuiUp,engine_version=A.Version(),script_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),rows=rows,files={p.name:dict(sha256=hashlib.sha256(p.read_bytes()).hexdigest(),bytes=p.stat().st_size) for p in out.iterdir() if p.suffix in ('.FCStd','.step')})
 (out/'RESULT.json').write_text(json.dumps(report,indent=2)+'\n')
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
