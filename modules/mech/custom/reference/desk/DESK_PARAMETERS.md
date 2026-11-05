# CX-035 desk prototype parameter contract (draft, not mxc-5 acceptance)

`custom/freecad/desk_proto.py` builds one Spreadsheet `Parameters`. Dimensions are
millimetres, counts and selectors dimensionless. The model uses native Part and
Sketcher features plus FreeCAD 1.1.4's bundled Draft array and the pinned
Gridfinity Workbench bin proxy and Fasteners Workbench screw/washer proxies. Install both pinned workbenches to edit/reopen;
see `../gridfinity/REPRODUCTION.md`. No project-specific document proxy is needed.
All unspecified design choices below are **knobs**, not measured capacities.

| Input alias | Default | Export admissible domain | Basis |
|---|---:|---|---|
| DeskWidth / DeskDepth / DeskHeight | 1200 / 600 / 750 | 600–2000 / 400–900 / 600–1000 | ergonomic layout knobs; not structural ratings |
| GridX / GridY | 2 / 3 | integer 1–6, subject to fit | 42 mm catalogue grid, default handoff request |
| CassetteRows | 3 | integer 1–6, subject to fit | layout knob |
| HeightUnits | 6 | integer 3–12 | catalogue 7 mm increment |
| FrameFamily | 0 | 0: 2020; 1: 2040 | catalogue extrusion sections; 2040 long side lies along desk depth for legs |
| SlideFamily | 0 | 0 bearing envelope; 1 native E2020 rail + T-rider | selector; runner fastenings/end stops/process unresolved |
| TopMaterial | 0 | 0 birch plywood; 1 MDF | specification only, no stiffness/mass claim |
| BoxMaterial | 0 | 0 PLA 3 mm; 1 plywood 6 mm | handoff requested thicknesses |
| TopThickness | 18 | positive | handoff choice; both top materials use this thickness |
| Pitch / PlateHeight | 42 / 4.75 | fixed catalogue constants | Gridfinity catalogue |
| RowClearance | 20 | positive, subject to bin access | unmeasured clearance knob |
| SlideLength / BearingWidth / SlideHeight | 300 / 12.7 / 45 | fixed for current slide variant | drawer-slide catalogue envelope |
| RunnerRailWidth | 20 | fixed | catalogue E2020 rail, independent of desk frame selector |
| RunnerClearance | 0.5 | 0.25–0.5 | prototype clearance knob; measured geometric controls |
| RunnerHeadWidth / RunnerHeadThickness | 8 / 1 | fixed for this prototype | design knobs, not a rated standard part |
| RunnerShoeWidth / RunnerShoeThickness | 14 / 2.5 | fixed for this prototype | design knobs, UHMWPE process unresolved |
| BinWall | 0.95 | positive, below half cell width | catalogue bin wall |
| MagnetDiameter / MagnetDepth | 6.5 / 2.4 | positive | catalogue magnet feature diameter/depth |
| ScrewDiameter / ScrewDepth | 3 / 7 | positive | catalogue counterbore feature diameter/depth |
| RunningClearance | 0.5 | positive | unmeasured bin/box clearance per side |
| CassetteMargin | 10 | positive | side-panel thickness/layout knob |
| FrontThickness | 3 | positive | printed front knob |
| BaseClearance | 0.25 | 0 < value ≤ 0.25 | pocket offset per side, same as mfx-2 probe |

Derived aliases: `BoxWall`, `SlideWidth`, `ActualSlideHeight`, `DrawerHeight`,
`RowPitch`, `DrawerWidth`, `DrawerDepth`, `CassetteWidth`, `CassetteHeight`,
`FrameWidth`, `FrameDepth`, `LegLength`, `LongLength`, `CrossLength`,
`RunnerWidth`, `RunnerHeight`. RunnerWidth is rail width + clearance + shoe thickness
(23 mm by default); RunnerHeight equals the 20-mm rail width. Their expressions are saved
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
`desk_validation_probe.py` exercises eight invalid parameter combinations, a null
shape, a mismatched print count, a negative runner print count and a mismatched
runner cut count after reopening the saved model; see
`VALIDATION.json`. Spreadsheet edits alone do not invoke this export validation.
Loading, fastening and the remaining physical fits still need verification; the
script does not publish a MechSystemDefinition until those gaps are resolved.

Changing spreadsheet cells recomputes the model. CSV files are explicit exports,
not live files: import `desk_proto` in FreeCAD's Python console and call
`desk_proto.export_lists(App.ActiveDocument, output_directory)` after editing.
`CUT_LIST.csv` is derived from each modeled profile's expression-bound `CutLength`;
the build asserts its sum equals frame lengths plus selected runner rail lengths.
Runner rails add two 300-mm E2020 members per cassette row when selected; their
array solid counts must match CutQuantity. They add 1800 mm to the default
three-row frame's 9808 mm, for 11608 mm across 18 members. With bearing envelopes,
the runner rail rows are omitted and the frame remains 9808 mm across 12 members.
`PRINT_LIST.csv` currently includes shells, fronts, baseplates, and actual T-riders;
zero quantities mean not selected. It includes actual 1×1 bins: quantity
`GridX*GridY*CassetteRows` is checked against their modeled solid count. Panel blanks are listed separately in `PANEL_LIST.csv`. The runner's UHMWPE print process is unresolved, not a manufacturing
recommendation.

Remaining E requirements: resolve the requested hidden inner brackets versus the
separate angle-bracket candidate, desktop/cassette mounting, bearing-slide internals, runner fastening/end stops and cassette
joints and full manufacturing details. GUI Spreadsheet API edits and list parity are now verified as described below; this does not establish fabrication readiness. This
prototype is not ready to fabricate.


Bins are actual `SimpleStorageBin` objects from Gridfinity WB commit
`6caeb02812bf3b389110c205c6fd48638353e957`, arrayed at the 42-mm pitch and drawer
row pitch. Their nominal height is `HeightUnits*7`; the workbench lip adds 4 mm
to their envelope. Their bottoms are placed on the shell floor, within the
native plate's pockets. The generator verifies bin/plate and bin/shell overlap
volumes ≤1e-7 mm³ and nonnegative vertical gap to the next row for each edit
scenario. This is limited geometric clearance evidence, not a fit, loading or
fabrication certification for the remaining desk components.

The runner option is a pair of native E2020 rails and mirrored T-riders per row,
selected through an App::Link to the runner compound. The bearing option selects
the original envelope array. Hidden templates use the existing native extrusion
helper and `native_runner.py`; all changes remain ordinary feature expressions.
Rails run along desk Y. Each rider's outer shoe meets the drawer side; the right
assembly mirrors the left. Rider length follows DrawerDepth, and rail length
follows SlideLength. The slot clearance is measured on both sides for the default,
combined 2040/plywood/3×2/two-row edit, and 0.25-mm clearance edit.

Geometry controls are recorded separately in `../runner-capture`: free travel
samples and transverse interference with the slot lip. UHMWPE is the requested
material role, not a validated printing process. Attachment holes, axial stops,
friction and capacity remain unresolved. No bracket or T-nut geometry has been
invented to hide the known inner-bracket/E2020 mismatch.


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
the current envelope/layout geometry; unmodeled mountings and motion paths
remain outside that evidence.


The frame hardware candidate uses 16 catalogue `bracket-corner-20` gusseted angles,
32 `tnut-hammer-slot6-M4`, 32 `iso4762-M4x8` and 32 `iso7089-M4` blanks whose
bores are explicitly machined to 4.5 mm (prototype clearance knob). The operation
is in `HARDWARE_LIST.csv`; it does not change the catalogue washer dimension.
Native templates and Fasteners proxies feed seven-solid App::Link sets at the
ends of all eight rails. Placements follow desk dimensions and the 2020/2040
selector, using the inner channel on each 2040 long face. Both source profiles
have 2 mm outer lips. Hardware quantities are checked against modeled solids.

These are separate angle brackets, not the requested hidden inner brackets.
D-astra-12 records the candidate and the source mismatch; the change does not
close that acceptance requirement. Preload, capacity, insertion/tool access,
frame racking, desktop/cassette fastenings and runner stops remain unverified.


## GUI/headless edit verification — 2026-11-05

The canonical headless build now embeds native GUI visibility/camera metadata,
so opening it displays all 35 ManufacturingFinal objects without a repair macro.
`../desk-gui-edits` and `../desk-headless-edits` record independent pinned GUI and
FreeCADCmd runs of default, width 1400, grid 3×2, runner, and restored settings.
Actual Spreadsheet cells are changed programmatically, not through keyboard input.
Four exported CSVs agree byte-for-byte in every case. The geometry-derived profile
sum independently matches each cut list (9808/10608/9808/11608/9808 mm).
The grid edit swaps drawer X/Y dimensions; six-cell quantities stay unchanged.
Lists remain explicit exports and do not yet include every manufacturing detail.
The angle-bracket candidate does not fulfill the requested hidden-bracket choice.


## Dimensioned print list

PRINT_LIST.csv retains part/material/quantity and adds source_object plus
size_x_mm, size_y_mm, size_z_mm and solid_volume_mm3. Each measurement is for
one repeated solid in model axes, reported to 1e-6 mm or 1e-6 mm³. These are
geometry-derived envelopes, not slicer orientation or process instructions.
All solids represented by one row must agree within 1e-6 in those measures;
the exporter refuses mixed-size rows before replacing any CSV. Zero-quantity
rows describe unselected candidates. The 2×3 → 3×2 edit now changes the plate
and front dimensions even though print counts remain equal. GUI/headless evidence
is recorded in ../desk-dimensional-gui and ../desk-dimensional-headless.


## Current native STEP export contract — 2026-11-05

After editing supported spreadsheet parameters, call
`desk_proto.export_step(App.ActiveDocument, step_path)` for a reproducible
geometry-only manufacturing STEP. Generated static rotations are preserved as
full-precision `GeneratorRotationQuaternion` strings and restored before native
regeneration; these are generator parameters, not additional user-facing desk
inputs. Direct manual placement edits are outside this spreadsheet contract.
The exporter validates these parameters before writing and uses stable product
identities through the shared native STEP writer; it does not rewrite STEP text.

`../desk-step-parity/REFERENCE.json` indexes the current fresh build and five
GUI/reopened-headless cases. Raw STEP and all four CSV files match in every
case; default and restored STEP also match the fresh build. The earlier edit
references above remain historical evidence. Seven malformed rotation inputs
preserve existing STEP; fourteen list refusals preserve existing CSVs. This
byte-reproduction result does not resolve the hidden-bracket choice or physical
prototype limitations.
