# Rebuild mfx-1 native fixture

From the framework root, export the row inputs and run with new configuration
paths for a clean profile:

```sh
PYTHONPATH=.:modules python3 -m mech.custom.freecad.export_fixture_rows /tmp/fixture-input.json
CX035_FIXTURE_INPUT=/tmp/fixture-input.json CX035_MFX1_OUT=/tmp/mfx1-reference \
  ~/opt/freecad/bin/freecadcmd -u /tmp/mfx1-user.cfg -s /tmp/mfx1-system.cfg \
  modules/mech/custom/freecad/mfx1.py
```

Smooth ISO4762 screws use `native_screws.py`: a fully constrained profile sketch
and revolution for the body, plus native prism/cone booleans for the drilled
socket. This reproduces the pinned Fasteners WB smooth screw volume to 7.13e-12
relative error. All four survive reopen and a 10→12 mm shank length edit.
Threaded equivalence is not claimed. Geometry bounding boxes use
`optimalBoundingBox()` to avoid conservative curved-surface bounds.

The script also edits beam cut length 300→350 mm, verifies the result, and
restores defaults. Original physical placement gaps and overlaps remain in
COMPARE. Solver return 0 is not remaining-DOF proof; see
`../motion-grammar/SOURCE_AUDIT.md`. No GUI equivalence is claimed.

STEP normalization changes only its FILE_NAME timestamp. Exporter whitespace
is retained. REPRODUCTION.json records the repeated normalized STEP/COMPARE
hashes and the saved-model edit check. See SOURCE.json for extrusion provenance
and the added native screw helper's source attribution.

The upgraded screw introduced a rebuild-byte discrepancy: native sketch/Boolean
results differ around 1e-16 mm in near-zero circle coordinates and 1e-32 in
direction components. COMPARE is identical, but STEP hashes differ. The exact
text diff is preserved in REBUILD_DIFF.txt. No geometry-coordinate rounding is
applied; the handoff's STEP byte gate remains open despite the volume match.

## STEP torus correction, 2026-11-05 UTC

The current analytic native screw uses outer head-torus meridian -90..90 degrees.
It preserves the old native exterior (zero symmetric-difference volume) but fixes
self-intersecting STEP wires and a 16.0747 mm³ import-volume loss per M4 screw.
All 11 imported fixture solids now validate; maximum per-part relative volume
error is 2.057e-10. Two fresh-profile STEP/COMPARE builds repeat exactly after
timestamp normalization. Earlier sketch-description and byte-discrepancy notes
above are historical, superseded by the analytic helper and this reproduction.
GUI/headless exporter serialization remains a separate unresolved comparison.
