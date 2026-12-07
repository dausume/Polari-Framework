# Native screw reproducibility, CX-035

`native_screws.iso4762` now builds the smooth profile with native cylinders,
cones and toroidal fillets, followed by the same drilled hex-socket booleans.
Its spreadsheet expressions remain editable without a Python document proxy.
The former sketch/revolution function is retained as `iso4762_sketch` for a
geometric comparison, not used in the current mfx-1 solids.

Run `CX035_SCREW_REPRO_OUT=/output/path FreeCADCmd custom/freecad/screw_reproduction_probe.py`
from modules/mech with pinned FreeCAD 1.1.4. It reads the recorded mfx-1 catalogue
input and actual Fasteners Workbench measurements, whose hashes are recorded.

M4×10 volume is 257.81868910049417 mm³, envelope 7×7×14 mm. Subtracting either
native construction from the other yields zero volume. L=12 gives height 16 mm
and volume 282.95143032921266 mm³, again with zero directional shape difference.
After save/reopen, L=14 gives height 18 mm. Relative volume error against the
pinned smooth workbench screw is 7.13e-12, well inside the 1% gate.

Two clean-profile probe runs produce identical STEP/COMPARE bytes. Three full
mfx-1 builds also match: see `../mfx-1/REPRODUCTION.json`. Only the STEP timestamp
is normalized; no geometric text is rounded. The prior sketch-solver residue is
preserved as historical evidence in `../mfx-1/REBUILD_DIFF.txt`.

This closes the observed mfx-1 STEP repeatability failure for the pinned runtime
and tested M4 profile. It does not verify every ISO4762 size, model screw threads,
resolve the fixture's fastening conflicts or provide GUI acceptance.
