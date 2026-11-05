# Native GUI initialization and export repair

The `native_gui.prepare(doc)` helper initializes FreeCAD's own JointObject view
providers and finished-shape visibility. It selects one terminal solid feature
per instance from the feature dependency graph, refuses ambiguous tips, hides
construction history, and shows the finished features and their containers.
No shapes, joint references, expressions, placements or custom proxy classes
are substituted. Attach the native view provider before exposing it as Proxy,
so restoration callbacks never see incompletely initialized marker fields.

Run gui_step_probe.py in the GUI with CX035_GUI_PREPARE=1 and CX035_GUI_OUT set
to a fresh directory. This saves GUI-initialized FCStd copies, then exercises
Std_Export. To verify persistence, start a separate fresh GUI process/config,
set CX035_GUI_INPUT to this directory and a different CX035_GUI_OUT, and omit
CX035_GUI_PREPARE. The ../gui-step-reopened evidence uses that unassisted path.
Canonical headless fixture files remain unchanged: this explicit GUI finishing
stage has not yet been integrated into their headless rebuild pipeline.

All three initialized documents save/reopen with no invalid joint objects and
export 11/2/5 solids. Aggregate volumes match headless exports to about 2e-14
relative error. This is not full B acceptance: raw and timestamp-normalized STEP
bytes still differ, and four mfx-1 screw solids are invalid after STEP import in
both original and GUI exports. See ../gui-step-validity for independent checks.
Screenshots are outside Git under ~/collab/mech-freecad/shots/gui-step-prepared/.
