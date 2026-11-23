# Native E2020t recess verification

Run `CX035_RECESS_OUT=/output/path FreeCADCmd custom/freecad/extrusion_recess_probe.py`
from modules/mech. The pinned source centers a rectangular cutter on each
outer face. Four source-derived cuts remove the material outside the slot
opening: `4 × (recess width − slot opening) × recess depth × length`.

At the catalogue dimensions, 7.2-mm width and 0.5-mm depth, removed volume is
600 mm³ for L300 and 1,000 mm³ for L500, within 0.000001 mm³. The 0.25-mm depth
control removes 300 mm³ at L300; it is a parameter-edit check, not a catalogue
change. Restoring the dimensions restores the measured baseline.

Existing E2020 and E2040 callers omit the optional recess parameters and retain
measured volumes 57574.375814768515 and 103200.38638315549 mm³ respectively.
The saved document reopens with unchanged volumes; STEP reimports as four
valid solids. Two isolated-profile runs produce byte-identical STEP and
COMPARE files; only the STEP FILE_NAME timestamp is normalized.

This verifies native source-derived geometry. Independent extrusion workbench
comparison, GUI acceptance and desk hardware integration remain open.
