"""@module mech.custom.freecad.gui_relay_restore
Reopen the GUI-created relay in FreeCADCmd without substituting its objects.
Set CX035_GUI_RESTORE_INPUT and CX035_GUI_RESTORE_OUT to input/output directories.
"""
import hashlib
import json
import os
from pathlib import Path
from datetime import datetime, timezone
import FreeCAD as App

source = Path(__file__).resolve()
in_dir = Path(os.environ['CX035_GUI_RESTORE_INPUT'])
out = Path(os.environ['CX035_GUI_RESTORE_OUT'])
out.mkdir(parents=True, exist_ok=True)
file = in_dir/os.environ.get('CX035_GUI_RESTORE_FILE','native-relay.FCStd')
reference = json.loads((in_dir/'REFERENCE.json').read_text())
assert hashlib.sha256(file.read_bytes()).hexdigest() == reference['files'][file.name]['sha256']
doc = App.openDocument(str(file))
doc.recompute()
asm = doc.getObject('Assembly')
sim = doc.getObject('Simulation')
slide = doc.getObject('Slide')
joint = doc.getObject('Slider')
rc = asm.generateSimulation(sim)
count = asm.numberOfFrames()
rows = []
for f in range(count):
    asm.updateForFrame(f)
    rows.append({'frame':f, 'z_mm':slide.Placement.Base.z,
                 'distance_mm':joint.Distance.Value})
errors = [abs(rows[r['frame']]['z_mm']-r['z_mm']) for r in reference.get('samples', reference.get('playback', []))] if count == reference['frames'] else []
result = {'engine_version':App.Version(), 'gui_up':App.GuiUp,
          'date':datetime.now(timezone.utc).isoformat(),
          'script_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
          'input_sha256':hashlib.sha256(file.read_bytes()).hexdigest(),
          'gui_reference_sha256':hashlib.sha256((in_dir/'REFERENCE.json').read_bytes()).hexdigest(),
          'generate_return':rc, 'frames':count, 'gui_frames':reference['frames'],
          'simulation_proxy_type':type(sim.Proxy).__name__,
          'motion_proxy_type':type(sim.Group[0].Proxy).__name__,
          'max_enabled':joint.EnableLengthMax, 'max_mm':joint.LengthMax.Value,
          'samples':rows, 'max_gui_difference_mm':max(errors) if errors else None,
          'tolerance_mm':1e-9,
          'kinematics_verdict':'pass' if rc == 0 and errors and max(errors) <= 1e-9 else 'fail',
          'proxy_restore_verdict':'pass' if sim.Proxy is not None and sim.Group[0].Proxy is not None else 'fail',
          'proxy_restore_note':'Native CommandCreateSimulation module has Qt-bound class definition; inspect stderr. No replacement proxies injected.'}
(out/'REFERENCE.json').write_text(json.dumps(result,indent=2)+'\n')
App.closeDocument(doc.Name)
assert result['kinematics_verdict'] == 'pass', result
