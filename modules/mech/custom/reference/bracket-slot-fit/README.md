# Inner bracket versus extrusion profiles, CX-035

Run `CX035_BRACKET_FIT_OUT=/output/path FreeCADCmd custom/freecad/bracket_slot_fit.py`
from modules/mech. The native corner layout follows the pinned
`tests/extrusion_brackets.scad` example before its common display rotation.
Its X member starts at (−20,−10,0), Y member at (−10,0,0). Three controls are
separated by 40 mm in Z for presentation; their relative fit calculations use
the same local corner coordinates.

| Profile / bracket placement | Bracket–X overlap mm³ | Bracket–Y overlap mm³ |
|---|---:|---:|
| E2020t, source default | 0 | 0 |
| E2020, source default | 16.8000 | 15.2026 |
| E2020, −0.2 mm offset in X/Y | 9.9201 | 12.8384 |

The third case adapts the placement for the 2-mm E2020 lip versus the source
default E2020t's 1.8-mm lip; it is derived from the source offset expression.
It does not remove all interference. E2020 also has 2-mm spars versus 1.5 mm,
a 6-mm opening versus 6.2 mm, and 12-mm internal channel width versus 11 mm.
Thus rounded `slot-B6/20` identity alone does not establish this geometric fit.

All nine native bodies are valid single solids; the two beams do not overlap
in any control. STEP reimports as nine valid solids, saved-model volumes survive
reopening, and two clean-profile STEP/COMPARE outputs are byte-identical.

This measures the native source-derived representations. The extrusion helper
does not model recess/corner-hole details; no independent OpenSCAD or workbench
equivalence is claimed. There are no grub screws, preload, capacity or solved
Assembly DOF claims here. E2020t is a distinct upstream profile and is not
silently substituted for the catalogue's E2020 or the desk's current members.
