# Native Simulation task-panel observation

FreeCAD 1.1.4 runs with Qt xcb on a private Xvfb display. This is a rendered
native GUI observation, not a physical-desktop observation or offscreen Qt
constructor dump. The user's locked desktop is untouched.

Run a FreeCAD macro containing:

```python
from pathlib import Path
p = Path('/path/to/framework/modules/mech/custom/freecad/gui_relay_probe.py')
exec(compile(p.read_text(), str(p), 'exec'), {'__file__': str(p)})
```

Set `DISPLAY` and `XAUTHORITY` for an accessible display, `QT_QPA_PLATFORM=xcb`,
`CX035_GUI_OUT` to a fresh output directory, and `CX035_GUI_METHOD` to describe
the display. Start the pinned FreeCAD GUI with that macro. The probe invokes
the native Simulation command, edits the task-panel controls, clicks Generate,
sets the frame slider, captures the rendered panel, and saves the native model.
Motion creation uses the task panel's createMotionObject method; the Add-motion
editor dialog and animated playback have not yet been exercised by this probe.

REFERENCE records version/revision, date, source/helper hashes, artifact hashes,
native and property-built simulation properties, and measured positions. The
helper is run in the GUI process for direct comparison; independent headless
relay evidence remains in ../relay-restore. This run does not claim independent
headless restoration of the GUI-created saved document.

At frames 0, 1, 2, 31, native/helper positions agree within 1e-9 mm. Native GUI
time labels are 0.00, 0.10, 0.20, 3.10 seconds, whereas solver times for frames
1, 2, 31 are 0.0, 0.1, 3.0 seconds. The last position is 300 mm despite enabled
LengthMax 250 mm; joint Distance remains zero. The native Simulation has a
Python Proxy and LockDynamic properties; the property-built object has neither.
Native playback defaults to 30 fps versus the helper's 10 fps. These distinctions
remain explicit; matching sampled kinematics does not make the objects identical.

Screenshots live outside Git in ~/collab/mech-freecad/shots/gui-relay/; REFERENCE records their absolute paths and hashes.
