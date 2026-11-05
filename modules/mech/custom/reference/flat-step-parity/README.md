# Reopened fixture STEP export parity

This diagnostic isolates GUI runtime from exporter choice. Both pinned 1.1.4
processes open and recompute canonical mfx-1/2/3, find each instance's unique
finished feature, apply its placement, and call Part.export on temporary features.
This matches the existing builders' geometry-only export approach. It does not
invoke native Std_Export (colored assembly), or regenerate fixture geometry from
Polari rows, or prove a GUI-saved FCStd has the builder's exact STEP hash.

Run `custom/freecad/flat_step_probe.py` using FreeCADCmd and an independent GUI
macro, each with a fresh user config. Set CX035_FLAT_STEP_OUT to this directory;
outputs go under headless/ and gui/. In the GUI macro compile/exec the script with
its actual __file__ path; it schedules execution and closes after completion.
Then run `flat_step_compare.py` with framework Python to verify file/probe hashes
and record both exact and timestamp-normalized comparisons.

Raw STEP files are retained. Separate normalized copies replace only FILE_NAME's
timestamp with 2000-01-01T00:00:00. No style, coordinate, topology or identity text
is stripped. All three normalized pairs match; all raw pairs differ. All shapes
are valid, with 11/2/5 solids. This narrows the difference: GUI runtime alone does
not cause the mismatch for this export path. Native colored-assembly export and
fresh-builder versus reopened-model serialization remain separate observations.
The strict byte gate is open, not waived by normalization or exporter selection.
