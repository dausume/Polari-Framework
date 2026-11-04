# Desk solid-pair interference probe

Run `FreeCADCmd custom/freecad/desk_fit_probe.py` from `modules/mech`.
`CX035_DESK_MODEL` selects a saved desk; `CX035_DESK_FIT_OUT` selects the output
directory. The pinned Gridfinity workbench files are verified before reopening.
No saved model is modified. `REFERENCE.json` identifies the input model, script,
workbench source manifest, runtime and comparison hash.

The probe examines every pair of solids in every `ManufacturingFinal` object,
including pairs within arrays. Separated bounding boxes are excluded; remaining
pairs use exact BRep common-volume calculations. Overlap above 1e-7 mm³ is
reported with both object names and solid indices.

Cases cover the default model, the 2040 frame, the runner-envelope selector,
and a combined edit: width 1400 mm, 2040 frame, 3×2 grid, plywood boxes and two
cassette rows. A negative control lowers the desktop by 1 mm into the upper
frame. Restoring its original expression must recover the default result.

Both isolated user-profile runs produce identical COMPARE bytes. The default,
2040 and runner cases each have 48 solids (1128 pairs); the combined case has
37 solids (666 pairs). All four have zero overlaps above the threshold.
The negative control detects eight overlaps: four legs at approximately
191.915 mm³ each, two upper long rails at 15742.124 mm³ each, and two upper
cross rails at 7599.646 mm³ each. Restoration reproduces the baseline.

This checks the geometry currently present. It cannot certify missing brackets,
T-nuts, mountings, bearing raceways or captured runners, and makes no claim
about swept motion, contact forces, stiffness, solved DOF or fabrication safety.
