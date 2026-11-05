# Dimensioned print-list GUI/headless verification

The shared desk exporter now appends source_object, size_x_mm, size_y_mm,
size_z_mm and solid_volume_mm3 to PRINT_LIST.csv. Measurements describe ONE solid
in model axes, not the envelope of the whole repeated array. Coordinates do not
specify printer build orientation. Quantity zero means that candidate is not
selected. Materials and unresolved manufacturing processes retain their notes.
Dimensions and volume are reported to 1e-6 mm and 1e-6 mm³ respectively. The
exporter rejects a row whose individual solid measures differ by more than 1e-6;
a matching quantity is insufficient. No geometry is rounded or modified.

Two independent pinned GUI/FreeCADCmd processes run desk_gui_probe.py against the
archived input.FCStd. Set CX035_DESK_GUI_MODEL to that file and
CX035_DESK_GUI_OUT to a separate directory for each run. Programmatic Spreadsheet
edits exercise default, width, grid, runner and restored settings. GUI screenshots
use the output directory name under the external shots folder; paths/hashes are
recorded. No keyboard/cell-editor interaction is claimed.

Run desk_gui_compare.py with CX035_DESK_GUI_REFERENCE pointing here and
CX035_DESK_HEADLESS_REFERENCE pointing to ../desk-dimensional-headless.
All four CSVs match across all five cases. Restored defaults reproduce the first
export exactly. The 3×2 grid now changes print-list dimensions: the baseplate
changes from 84×126×4.75 to 126×84×4.75 mm and drawer fronts widen from 116.4 to
158.4 mm. Quantities alone previously hid those changes.

This is a dimensional manufacturing-list improvement, not completion of the
physical mounting, hidden-bracket or printing-process decisions.
