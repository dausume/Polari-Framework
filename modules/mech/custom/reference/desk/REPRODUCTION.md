# Reproduce the partial desk layout

From the framework root, export the current Polari fixture inputs:

```sh
PYTHONPATH=.:modules python3 -m mech.custom.freecad.export_fixture_rows /tmp/desk-input.json
CX035_FIXTURE_INPUT=/tmp/desk-input.json CX035_DESK_OUT=/tmp/desk-reference \
  ~/opt/freecad/bin/freecadcmd -u /tmp/desk-user.cfg -s /tmp/desk-system.cfg \
  modules/mech/custom/freecad/desk_proto.py
```

Use fresh config paths for a clean-profile run. The generator checks eight edits,
restores defaults, saves the FCStd, exports the final shapes, and writes both CSVs
and comparison data. Only the STEP header's timestamp is normalized. Model-file
bytes are not claimed deterministic. Read DESK_PARAMETERS before interpreting
this as manufacturing output: several E requirements remain unfinished.

The extrusion geometry derives from NopSCADlib as attributed in
`../mfx-1/SOURCE.json`; helper hashes and the exact input hash are in REFERENCE.
The Draft array proxy comes from the pinned FreeCAD installation and is restored
by FreeCAD itself. The bins use the approved pinned Gridfinity Workbench in the user profile;
its installation and source hashes are documented in `../gridfinity/`. The
generator verifies those hashes before creating bins. No proprietary geometry
is used.


FrameFamily switches native App::Links between 2020 and 2040 profiles via their
`LinkedObject` expressions. It does not require a Python proxy. The native
profiles for each of the three cut lengths remain in hidden template groups;
only the twelve selected links enter STEP and CUT_LIST. Profile labels and
cut lengths update from the same sheet. The Gridfinity bins still require their
pinned workbench dependency as described above.
