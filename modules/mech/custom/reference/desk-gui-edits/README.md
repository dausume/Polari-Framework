# Desk Spreadsheet GUI/headless evidence

Pinned FreeCAD 1.1.4 opens the canonical `../desk/desk-proto.FCStd` with all
35 ManufacturingFinal objects visible. A private Xvfb GUI process and independent
FreeCADCmd process run `../../freecad/desk_gui_probe.py`. The script edits actual
Spreadsheet cells with `Spreadsheet.set`; this is not keyboard/cell-editor testing.

Set `CX035_DESK_GUI_MODEL` to the absolute canonical model and
`CX035_DESK_GUI_OUT` to a fresh output directory. Run the script with FreeCADCmd
and a fresh `-u` config. For GUI, execute it through a macro with `__file__` set to
the script path, using the private display and a separate fresh `-u` config.
The script closes its document after all cases. Run `desk_gui_compare.py` with
framework Python after collecting outputs in the two reference directories.

Cases reset defaults before applying width 1400 mm, grid 3×2, or runner family 1;
the last case restores defaults. Grid defaults are 2×3. The grid edit swaps drawer
outer dimensions 91×133 to 133×91 mm while preserving cell count and these CSV
quantities. The existing print list records quantities/materials, not full part
manufacturing dimensions; equality does not close that separate scope gap.

All four CSVs match headless bytes in five cases. Geometry-derived profile totals
match cut lists: 9808 mm default/grid/restored, 10608 mm width, 11608 mm runner.
Final solid counts are 160 except runner 166. Both runs report no object errors;
the GUI records no hidden final objects. Screenshots are external, with hashes
and paths in REFERENCE.json. No screenshot is stored in this repository.

The shared native GUI metadata writer now handles ManufacturingFinal objects.
The canonical rebuild preserves prior STEP, eleven-scenario COMPARE and four CSV
bytes (desk/GUI_METADATA_REBUILD.json); prior full fit/refusal probes were not
rerun. STEP_CHECK verifies 160 valid solids and per-solid volume preservation.
The literal hidden-inner-bracket requirement, remaining manufacturing details,
and exact GUI/headless STEP serialization acceptance remain open.
