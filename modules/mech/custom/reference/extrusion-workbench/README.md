# Independent BIM extrusion comparison

Run `CX035_EXTRUSION_WB_OUT=/output/path FreeCADCmd custom/freecad/extrusion_workbench.py`
from modules/mech. This uses the pinned FreeCAD 1.1.4 bundled BIM
`ArchProfile._ProfileTSLOT` proxy and native Part extrusion, independently of
our NopSCADlib-derived extrusion helper.

| 300-mm model | Volume mm³ | Error relative to workbench |
|---|---:|---:|
| Native catalogue E2020 | 57574.375814769 | — |
| BIM default T-slot20x20 | 50594.130993728 | 13.7966% |
| BIM with catalogue parameters | 57831.898018692 | 0.4453% |

All tight bounding boxes are 20×20×300 mm. The mapped model passes the 1%
volume gate. Its excess 257.522203923 mm³ equals `4*(1-pi/4)*1²*300`: BIM leaves
all four outside corners square. The source has a TODO for these fillets;
editing FilletRadius and TnutSlotDepth by 1 mm leaves geometry unchanged.
The control records both property values and before/after measurements.

The unmodified preset is a different profile (opening 5.26, wall 1.5,
core 7.32, bore 4.19 mm versus E2020's 6, 2, 8, 4.2). No catalogue correction
is justified by that comparison. The mapping and remaining generator limits
are explicit in COMPARE. Volume agreement is not exact shape or GUI equivalence.

Both solids are valid, STEP imports as two valid solids, and saved volumes
survive reopening. Two isolated-profile STEP/COMPARE runs repeat byte-for-byte
with only the STEP FILE_NAME timestamp normalized. SOURCE records bundled
module/preset hashes, FreeCAD commit and LGPL provenance.
