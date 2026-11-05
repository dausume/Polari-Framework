"""@module mech.custom.freecad.step_validity_probe
Check original and GUI STEP solids independently in FreeCADCmd.
CX035_STEP_VALIDITY_OUT selects the output directory. No healing or writes to inputs.
"""
from pathlib import Path
from datetime import datetime,timezone
import os,json,hashlib
import FreeCAD as App, Part
source=Path(__file__).resolve();refs=source.parents[1]/'reference'
out=Path(os.environ['CX035_STEP_VALIDITY_OUT']);out.mkdir(parents=True,exist_ok=True)
rows=[]
for name in ['mfx-1','mfx-2','mfx-3']:
    for kind,file in [('headless',refs/name/(name+'.step')),('gui_reopened',refs/'gui-step-reopened'/(name+'.step'))]:
        shape=Part.Shape();shape.read(str(file));solids=[]
        for i,solid in enumerate(shape.Solids):
            error=None
            if not solid.isValid():
                try:solid.check()
                except Exception as exc:error=str(exc)
            solids.append({'index':i,'valid':solid.isValid(),'volume_mm3':solid.Volume,'check_error':error})
        rows.append({'fixture':name,'kind':kind,'input':str(file),'sha256':hashlib.sha256(file.read_bytes()).hexdigest(),
                     'valid':shape.isValid(),'solid_count':len(shape.Solids),'solids':solids})
data={'engine_version':App.Version(),'gui_up':App.GuiUp,'date':datetime.now(timezone.utc).isoformat(),
      'script_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'cases':rows}
(out/'REFERENCE.json').write_text(json.dumps(data,indent=2)+'\n')
