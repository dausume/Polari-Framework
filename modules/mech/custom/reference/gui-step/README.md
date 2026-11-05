# Native GUI STEP export: failing baseline

This directory records the actual Std_Export file dialog and STEP settings path
for all three existing headless-built fixture documents. It is a negative result,
not a replacement for the canonical mfx-*/mfx-*.step artifacts.

Run custom/freecad/gui_step_probe.py in the pinned GUI through the macro wrapper
used by gui-relay. Set CX035_GUI_OUT to a fresh directory; use a separate -u user
configuration. The private Xvfb display uses Qt xcb. The probe selects each
MechPartInstance App::Part, chooses STEP with colors, and disables Export invisible
objects. The settings and model screenshots live outside Git at
~/collab/mech-freecad/shots/gui-step/. REFERENCE records names and hashes.

All three exports contain zero solids, whereas headless canonical exports have
11/2/5 solids. Empty shape volumes are null, not zero-valued successful geometry.
Both raw and timestamp-normalized STEP bytes differ. Native opening also exposes
12/4/4 joint object errors: the headless-saved joints have no restored native GUI
view-provider implementation, and recomputation calls redrawJointPlacements on
an int proxy. The selected parts are hidden in the native GUI; showing only
visible objects therefore exports no fixture solids. Construction sketches may
remain visible. Source FCStd files were never saved or modified by this probe.

Next work is native GUI initialization/visibility and view-provider repair in the
fixture generation workflow, then repeat real GUI export. Headless geometry
checks do not cover these failures. Exporting all construction history or claiming
zero solids as successful serialization would conceal them.
