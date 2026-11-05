# Native motion editor and playback

Run `custom/freecad/gui_editor_probe.py` through the same macro wrapper and
DISPLAY/XAUTHORITY/CX035_GUI_OUT setup documented in ../gui-relay/README.md.
The probe clicks Add Motion, enters `100*time`, opens Help, captures that dialog,
clicks OK, clicks Generate, clicks Play Forward, then clicks Stop. Recorded
frame changes come from the native animation timer, not manually stepped frames.

REFERENCE includes rendered screenshots, editor labels/tooltips, accepted formula,
per-frame positions, playback error, engine version, script hash and saved model.
The Help examples cover linear, quadratic, harmonic, exponential, smooth step,
smooth square impulse and smooth ramp-top impulse formulas. This is not a claim
that every illustrated derivative is supported; see motion-grammar source/runtime
results for the solver's limits. The ordinary physical desktop remains locked.

Independent FreeCADCmd restoration is recorded in ../gui-editor-restore.
Kinematics reproduce exactly at observed playback frames. Simulation and Motion
Python proxies fail to restore: CommandCreateSimulation.py references QtCore in
its class declaration although QtCore is imported only when GuiUp is true.
Persistent object properties still feed the C++ solver. No proxy was substituted.

Screenshots live outside Git in ~/collab/mech-freecad/shots/gui-editor/; REFERENCE records their absolute paths and hashes.
