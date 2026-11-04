# Desk solid-pair interference probe

Run `FreeCADCmd custom/freecad/desk_fit_probe.py` from `modules/mech`.
`CX035_DESK_MODEL` selects a saved desk; `CX035_DESK_FIT_OUT` selects the output
directory. The pinned Gridfinity and Fasteners workbench files are verified before reopening.
No saved model is modified. `REFERENCE.json` identifies the input model, script,
workbench source manifest, runtime and comparison hash.

The probe examines every pair of solids in every `ManufacturingFinal` object,
including pairs within arrays. Separated bounding boxes are excluded; remaining
pairs use exact BRep common-volume calculations. Overlap above 1e-7 mm³ is
reported with both object names and solid indices.

Cases cover the default model, the 2040 frame, the native runner selector,
a combined runner/2040/3×2/plywood/two-row edit, and a bearing-family combined
edit with width 1400 mm, 2040 frame, 3×2 grid, plywood boxes and two cassette
rows. A negative control lowers the desktop by 1 mm into the upper
frame. Restoring its original expression must recover the default result.

The desk with frame hardware has 160 solids (12720 pairs) in the default and
2040 cases; 166 solids (13695 pairs) in the runner case; 153 solids (11628 pairs)
in the combined runner case; and 149 solids (11026 pairs) in the combined
bearing case. All five have zero overlaps above the threshold.
The negative control detects eight overlaps: four legs at approximately
191.915 mm³ each, two upper long rails at 15742.124 mm³ each, and two upper
cross rails at 7599.646 mm³ each. Restoration reproduces the baseline.

This checks the geometry currently present, including all 112 frame-hardware
solids. It cannot certify unmodeled desktop/cassette mountings, bearing raceways
or runner end stops, and makes no claim
about swept motion, contact forces, stiffness, solved DOF or fabrication safety.
