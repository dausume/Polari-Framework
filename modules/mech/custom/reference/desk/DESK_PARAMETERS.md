# CX-035 desk prototype parameter contract (draft, not mxc-5 acceptance)

`custom/freecad/desk_proto.py` builds one Spreadsheet `Parameters`. Dimensions are
millimetres, counts and selectors dimensionless. The model uses native Part and
Sketcher features plus FreeCAD 1.1.4's bundled Draft array and the pinned
Gridfinity Workbench bin proxy. Install that workbench to edit/reopen the bins;
see `../gridfinity/REPRODUCTION.md`. No project-specific document proxy is needed.
All unspecified design choices below are **knobs**, not measured capacities.

| Input alias | Default | Export admissible domain | Basis |
|---|---:|---|---|
| DeskWidth / DeskDepth / DeskHeight | 1200 / 600 / 750 | 600–2000 / 400–900 / 600–1000 | ergonomic layout knobs; not structural ratings |
| GridX / GridY | 2 / 3 | integer 1–6, subject to fit | 42 mm catalogue grid, default handoff request |
| CassetteRows | 3 | integer 1–6, subject to fit | layout knob |
| HeightUnits | 6 | integer 3–12 | catalogue 7 mm increment |
| FrameFamily | 0 | 0: 2020; 1: 2040 | catalogue extrusion sections; 2040 long side lies along desk depth for legs |
| SlideFamily | 0 | 0 bearing envelope; 1 UHMWPE runner envelope | selector; runner capture/fastenings unresolved |
| TopMaterial | 0 | 0 birch plywood; 1 MDF | specification only, no stiffness/mass claim |
| BoxMaterial | 0 | 0 PLA 3 mm; 1 plywood 6 mm | handoff requested thicknesses |
| TopThickness | 18 | positive | handoff choice; both top materials use this thickness |
| Pitch / PlateHeight | 42 / 4.75 | fixed catalogue constants | Gridfinity catalogue |
| RowClearance | 20 | positive, subject to bin access | unmeasured clearance knob |
| SlideLength / BearingWidth / SlideHeight | 300 / 12.7 / 45 | fixed for current slide variant | drawer-slide catalogue envelope |
| RunnerWidth / RunnerHeight | 6 / 8 | positive | prototype knobs, not a tested printable design |
| BinWall | 0.95 | positive, below half cell width | catalogue bin wall |
| MagnetDiameter / MagnetDepth | 6.5 / 2.4 | positive | catalogue magnet feature diameter/depth |
| ScrewDiameter / ScrewDepth | 3 / 7 | positive | catalogue counterbore feature diameter/depth |
| RunningClearance | 0.5 | positive | unmeasured bin/box clearance per side |
| CassetteMargin | 10 | positive | side-panel thickness/layout knob |
| FrontThickness | 3 | positive | printed front knob |
| BaseClearance | 0.25 | 0 < value ≤ 0.25 | pocket offset per side, same as mfx-2 probe |

Derived aliases: `BoxWall`, `SlideWidth`, `ActualSlideHeight`, `DrawerHeight`,
`RowPitch`, `DrawerWidth`, `DrawerDepth`, `CassetteWidth`, `CassetteHeight`,
`FrameWidth`, `FrameDepth`, `LegLength`, `LongLength`, `CrossLength`. Their expressions are saved
in the sheet. Frame member lengths are 4 × (H − top thickness), 4 × (W − 40), and
4 × (D − 2*FrameDepth), where FrameDepth is 20 or 40. Cross sections use the
catalogue's 2020/2040 dimensions and the native extrusion derivation attributed
in `../mfx-1/SOURCE.json`. Three cut lengths each have two hidden native templates;
twelve App::Links select the actual profile through spreadsheet expressions.
CUT_LIST profile labels follow that same selector. Upper rails align with the
leg tops; the 2040 cross rails use their 40-mm vertical section for placement.

The explicit list exporter enforces these domains and checks coupled cassette,
drawer, slide and bin clearances before writing the CSVs. It also rejects null
or invalid final manufacturing shapes and positive print quantities that differ
from modeled solid counts. A refusal leaves existing CSVs untouched.
`desk_validation_probe.py` exercises six invalid parameter combinations, a null
shape and a mismatched print count after reopening the saved model; see
`VALIDATION.json`. Spreadsheet edits alone do not invoke this export validation.
Loading, fastening and the remaining physical fits still need verification; the
script does not publish a MechSystemDefinition until those gaps are resolved.

Changing spreadsheet cells recomputes the model. CSV files are explicit exports,
not live files: import `desk_proto` in FreeCAD's Python console and call
`desk_proto.export_lists(App.ActiveDocument, output_directory)` after editing.
`CUT_LIST.csv` is derived from each modeled profile's expression-bound `CutLength`;
the build asserts its sum equals the native profile shapes' longitudinal lengths.
`PRINT_LIST.csv` currently includes shells, fronts, baseplates, and runner demand;
zero quantities mean not selected. It includes actual 1×1 bins: quantity
`GridX*GridY*CassetteRows` is checked against their modeled solid count. Panel blanks are listed separately in `PANEL_LIST.csv`. The runner's UHMWPE print process is unresolved, not a manufacturing
recommendation.

Remaining E requirements: brackets and T-nuts with actual
mounting geometry, resolved runner/slide geometry and cassette
joints, full manufacturing lists, fit checks, and desktop verification. This
prototype is not ready to fabricate.


Bins are actual `SimpleStorageBin` objects from Gridfinity WB commit
`6caeb02812bf3b389110c205c6fd48638353e957`, arrayed at the 42-mm pitch and drawer
row pitch. Their nominal height is `HeightUnits*7`; the workbench lip adds 4 mm
to their envelope. Their bottoms are placed on the shell floor, within the
native plate's pockets. The generator verifies bin/plate and bin/shell overlap
volumes ≤1e-7 mm³ and nonnegative vertical gap to the next row for each edit
scenario. This is limited geometric clearance evidence, not a fit, loading or
fabrication certification for the remaining desk components.


`PANEL_LIST.csv` includes the desktop in the selected birch-plywood/MDF material,
two cassette-side blanks, and (when BoxMaterial=1) five plywood panels per
drawer. The cassette sides use birch plywood as an explicit prototype choice;
their thickness is CassetteMargin, not a measured stock thickness. Drawer panels
use a full-footprint bottom, two full-depth sides above the bottom, and two ends
between the sides. The sum of their blank volumes must equal the modeled shell
volume. Dimensions come from the native box features and current spreadsheet;
changing rows, wall material, grid or desktop dimensions updates the export.
Printed drawer fronts remain in PRINT_LIST for either shell material.

These are rectangular blanks without kerf, grain orientation, joinery allowances,
holes or fastening design. They complete the panel quantities for the present
geometry, not a fabrication-ready cutting plan. A material switch changes the
specification; no material strength or mass certification is implied.

`desk_fit_probe.py` independently reopens the saved model and checks every pair
of final solids, including members within arrays, for BRep overlap above
1e-7 mm³. Its default, 2040, runner-envelope and combined-edit cases, deliberate
desktop collision and restoration check are recorded under `fit/`. This checks
the current envelope/layout geometry; the missing hardware and motion paths
remain outside that evidence.
