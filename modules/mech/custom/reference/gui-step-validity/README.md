# Independent STEP validity check

Run pinned FreeCADCmd on custom/freecad/step_validity_probe.py with
CX035_STEP_VALIDITY_OUT set to a fresh directory. It reads original headless and
GUI-reopened STEP files, records validity, volume and check() diagnostics per
solid, and never heals or modifies inputs.

Both mfx-1 exports fail for solids 7–10 (the four screws): Self-intersecting wire
and Unorientable shape. The original native screw builders require valid native
solids, so successful native construction and aggregate volume agreement did not
cover this STEP serialization/import failure. mfx-2 and mfx-3 exports are valid.
Further work must resolve screw serialization and exact export equivalence.
