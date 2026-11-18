# Source-defined beam profiles

`makerbeam_xl.profile_spec(length_mm)` returns the pinned NopSCADlib
MakerbeamXL mathematical abstraction, in mm with the section center at end0
and the beam along +z. Length must be positive and finite. Its signed source
hole dimensions distinguish circular diameters from square sides; this
particular profile has a square core and five circular subtraction primitives.
Four corner cuts apply before merging spars, following upstream CSG order.

This is not exact Voron/vendor geometry. Independent inspection of the pinned
Voron master STEP found corner-bore centers ±5.000 mm rather than ±5.175 mm,
and section area112.78020691 mm² rather than109.74088973 mm². Keep source
identities separate; nominal end/slot frames do not establish physical fit.
The source-backed Voron face can also be extruded with editable length, but
that is an imported profile rather than a dimension-driven sketch.

`opt_in_rows(length_mm)` emits existing DimensionSource, MechPartFamily,
MechPartVariant and MechFeature contracts. It does not alter canonical seeds,
write a database, or invent a MathShapeDefinition primitive. The mathematical
profile and frame specification can become a future supported MathShapes
adapter; existing primitive/CSG contracts use different units and are not
silently repurposed. No material density or stock identity is assigned.
`volume_and_mass` accepts an explicitly evidenced section area and optional,
explicitly evidenced density. It does not measure or guess either input.

Generate native adjustable assets with FreeCADCmd:

```sh
MAKERBEAM_OUT=/absolute/output QT_QPA_PLATFORM=offscreen freecad.cmd \
  modules/mech/custom/freecad/makerbeam_asset.py
```

The generator writes FCStd/STEP/STL, profile/row JSON and ASSETS.json for
80/100/200 mm. Edit the native `Parameters.Length` cell to change cut length.
FreeCAD spreadsheet edits are exploratory and do not automatically update Polari
rows or exported frame JSON. Regenerate through the canonical profile specification
at the chosen length before publishing a bound assembly.
Other spreadsheet dimensions remain editable, but such changes create a custom
design outside the pinned profile identity. Native validity, STEP reimport,
mesh closure/volume, length scaling and saved-file recomputation are checked.
Coordinates remain mm; Blender must convert once to metres. Source hashes
and output hashes travel with the assets. The corner-hole extension of
native_extrusions is opt-in via negative d2; existing callers without it are
unchanged. Square corner holes and round core signs are not supported by that
native helper.

`corner_fixture.fixture_rows()` constructs an opt-in
ideal fixed corner using existing composition, assembly and interface rows.
Dedicated reference planes coincide, normals oppose, and the source slots
are not falsely declared interchangeable with end faces. The fixed constraint
is an ideal fixture assumption, not a bolt/nut/preload representation. Evaluate
per-instance free axes and under-constrained results as well as aggregate DOF;
the existing aggregate mobility alone does not detect a disconnected body.

```sh
PYTHONPATH=.:modules python3 -m mech.custom.profiles.makerbeam_xl_selftest
PYTHONPATH=.:modules python3 -m mech.custom.profiles.corner_fixture_selftest
```

The profile derives from GPL-3.0-or-later NopSCADlib; source commit, file hashes
and license are explicit in the profile record. Voron reference geometry has
its own pinned source and license. Next reusable interfaces need independently
validated Makerbeam slot nuts, threaded end preparations and fasteners; no
existing slot6/slot8 T-nut is accepted as a physical substitute by this work.
