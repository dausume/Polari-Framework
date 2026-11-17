# Voron V0.2 A-idler reference

This opt-in reference reuses mech/composition rows and the `mech-motion-run`
AnalysisDefinition. It is an offline candidate, not a deployed printer app.
The initial specimen is historical V0.2 at VoronDesign/Voron-0 commit
`a4d02db92a7dd71e8f2c72d6f74f6bc3b9d020c8` (GPL-3.0 source).

`specimen.py` consumes the source-derived `OCCURRENCES.json`, checks the pinned
extracted STEP hash, and exports 38 existing-class rows. It retains 13 CAD
solids and explicitly records that these represent 11 physical occurrences.
No catalogue mass, material, feature fit, or complete joint network is invented.
The assembly generator parameters contain ordered, tool-specific draft steps.
They are planned/blocked data. Optional geometric tool evidence can qualify one
approach; no contact-force, socket-engagement, or tightening claim is made.

A separate two-body reduction holds one source bearing outer ring on an ideal
revolute axis. Its inertia is source geometric Iyy in mm^5 multiplied by a
homogeneous density knob in kg/m^3 and 1e-15. The default 7850kg/m^3 is an
assumption, not a certified bearing material. Constant torque1e-7N*m and zero
losses are verification knobs. No balls, cage, seals, belt, preload, compliance,
or material/thermal coupling are simulated. Input/output ports name torque,
angle and angular velocity for future SimulationCouplingDefinition bindings;
no live coupling is registered.

From the framework root:

```sh
PYTHONPATH=.:modules python3 -m mech.custom.voron.specimen INVENTORY OUTPUT_DIR
PYTHONPATH=.:modules python3 -m mech.custom.voron.specimen_selftest INVENTORY

# Optional measured-source tool-access evidence:
PYTHONPATH=.:modules python3 -m mech.custom.voron.specimen INVENTORY OUTPUT_DIR --tool-evidence TOOL_APPROACH.json
PYTHONPATH=.:modules python3 -m mech.custom.voron.specimen_selftest INVENTORY TOOL_APPROACH.json
```

`--tool-evidence` binds the source-matched FreeCAD BRep probe by canonical JSON
SHA256 in assembly parameters. Validation checks the pinned source/target,
socket/tool/frame consistency, complete collision inventory and required
positive/negative outcomes. It does not rerun the BRep calculation or authenticate
the report. The original five specimen checks remain; six additional checks cover
binding, mismatches, false clearance, missing contacts and the negative control.
Without an evidence file the extra checks are skipped and the draft stays
explicitly unverified.

The measured source socket is 2mm across flats. The probe's 50mm shaft and
0.1mm stop before the socket are explicit knobs. The installed cam obstructs
the coaxial path (14.0262mm3 intersection); with the cam absent that path clears
other source solids. A deliberately misaligned path still hits the upper housing
(23.0753mm3). These results add a separate `pivot-driver-approach` step before
`cam-and-check`, with a `cam absent` precondition. Screw insertion remains a
distinct hand-placement draft. The driver step remains blocked for unverified
engagement, frame support and torque/preload; handle/hand clearance and cam
removal/reinstallation require further work. These are editable procedure
specifications, not an executable tool controller.

The output `physics-input.json` is directly accepted by
`mech.custom.physics.rotary_bullet_probe`. Run that with optional PyBullet3.2.7
and numpy installed in an isolated environment. It compares three timesteps
against Polari and analytic constant torque. The Bullet carrier has equivalent
axial inertia and disabled collisions; this comparison proves reduced dynamics,
not Voron collision geometry or assembly physics.

`blender_scene.py` takes inventory, Polari run and output blend paths after `--`.
It verifies mesh SHA256 and run source/units, imports the common-frame millimetre
meshes, converts once to metres, and plays the Polari angular states. Blender
is a visual output here; it is not the independent dynamics solver.

`freecad_identity.py`, run by FreeCADCmd with `VORON_SAMPLE_ROOT`, augments the
source-derived FCStd with stable Polari identities and native GUI visibility.
It validates save/reopen identities and unchanged solid volumes. Geometry is
imported, not a parametric reconstruction of the printed housings.

Source extraction, upstream files/licenses, CAD inventory, binaries, dependency
provenance and reports are kept as task artifacts rather than committed to the
framework. Each generator is reproducible with those pinned inputs. The source
assembly graph has not yet been rebuilt as native solved FreeCAD Assembly joints.

Next useful work: formal action-row/schema integration with the existing routing
and capability model; frame mates, other tool paths and engagement checks; measured material
and bearing losses; a belt force/motor coupling; native joint-solver comparison;
then a coordinated deployment to the Mechanical Engineering app.

`blender_tool_approach.py` takes the reference `.blend`, CAD evidence directory,
and output directory after `--`. It verifies the tool report/STL hashes and
source binding, then saves three scenes and renders: installed cam obstruction,
cam-absent clearance, and offset obstruction. The colored shaft is the entire
swept envelope, not just the physical driver at its final pose. Clearance comes
from the FreeCAD BRep report; Blender only illustrates those results.
