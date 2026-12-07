# Blender consumers for Polari mechanical data

Owned econ implementation, integration base `3a1f311d`. This directory reads
source exports and existing catalogue rows; it does not modify canonical seeds,
CompositionNode quantities, FreeCAD generators, database rows or deployments.

## Build and independently verify

From the framework root, with the isle-core handoff present:

```sh
python3 -m unittest discover -s modules/mech/custom/blender -p 'test_*.py' -v
blender -b -t 2 --python-exit-code 1 --python modules/mech/custom/blender/build_scenes.py -- \
  /path/to/makerbeam-20261118 /path/to/output --input-lock /path/to/SOURCE-LOCK.json
blender -b -t 2 --python-exit-code 1 --python modules/mech/custom/blender/verify_scene.py -- \
  /path/to/output/voron-assembly-studies.blend
```

Add `--render` to the build for four preview PNGs. Add `--video` to verification
for the 168-frame, 24fps continuous fastener motion study. Rendering requires a
working Blender rendering build: econ's distro 3.0.1 currently renders even the
factory default cube black with Cycles CPU. Do not accept those black images.
File/geometry and animation checks work independently of this render defect.
The supplied `SOURCE-LOCK.json` pins the adopted source manifests and corrected
fixture. Keep it independent of future input updates; intentional source changes
need a newly reviewed lock. Do not regenerate it automatically to bypass errors.

Blender 3.0 STL import is supported, with a branch for Blender 4's importer.
Verification must use evaluated dependency-graph objects: raw object fields in
the background 3.0 runtime retain the saved pose across frame changes.

## Source and unit boundaries

`contracts.py` checks native file hashes and the Voron `review/SHA256.json` map
before import. It keeps both distinct profile identities. All six canonical
meshes have centre-at-end0 coordinates along +Z in millimetres; mesh vertices
are converted to metres once. Gallery display placement does not alter them.
Fixture objects instead take the source row quaternion `[w,x,y,z]` and origin.
The corrected source fixture uses A L200 / B L100. Each copy retains provenance,
source hash and local bounds; .blend reopen checks them independently.
An exact vertex/face representation digest also detects internal geometry changes
that leave bounds unchanged. Fixture membership, finite translation and unit
quaternion are checked before import. Playback requires all 168 ordered frames,
agreement with the independently rebuilt catalogue plan, and coupled driver spin.

The fastener study consumes `SEED_PART_VARIANTS` and `SEED_FEATURES`, with
`MechPartVariant:` / `MechFeature:` references carried into the output JSON.
Its initial M3x12 button-head screw and M3 nut are relevant to Voron V0.2 manual
PDF p38, which specifies hex nuts for screws entering extrusion slots. The
9.6mm stack here is a demonstration parameter, not measured chassis geometry.
This study does not claim that the nut has been inserted into an actual slot.

The existing MathShapes `axial_mesh` generates primitive display envelopes in
centimetres, then converts once to metres. The screw has the catalogue's head
underside datum, shank along -Z. Single-start RH rotation about +Z is negative
for advancement toward -Z: `advance = -pitch * theta / (2*pi)`. Engagement is
limited by screw length, declared stack, thread length and nut depth. Nominal
tool selection checks the socket width and nut across-flats dimension.

The helix is an explicit pitch annotation. It is not a physical thread flank;
the head/nut/driver are nominal envelopes. The MathShapes anchored-thread field
reference is retained, but its M5 seed is not misrepresented as M3 geometry.
Actual basic-field and FreeCAD thread assets from isle-core will replace these
proxies in the chassis consumer. No contact, preload, torque, fit or tool-sweep
claim follows from these animation tests. The pure-rule tests include wrong
thread/tool pairs, unavailable catalogue variants, excessive travel, nonfinite
values, hash changes and double unit conversion.

## Appearance

Procedural materials provide silver/copper identity colors and subtle metal
roughness/bump. They do not assign alloy, density, friction or stiffness. Gold
marks the helical pitch; blue identifies the driver. No image texture download
is needed. If printed parts arrive, mild layer-line bump and matte roughness
can distinguish them, without altering their collision mesh. Use explicit
geometry for holes, flats and thread contact, never a normal map as physics.

## Chassis integration

Isle-core owns `custom/chassis/process.py`, operation data, physics evidence and
canonical part bindings. Chassis work supersedes the earlier B-idler task.
Consumer playback must keep source global geometry, actual final pose and
presentation/approach offset separate. Unknown seating, collisions or torque
remain blocked/unverified; planned-state replay is not physical completion.

`build_chassis.py -- ROOT OUTPUT` consumes the canonical `assembly/SCENE.json`
and runs the lead's process evaluator. It verifies all source/evidence hashes,
preserves world-coordinate meshes with identity placement, and separates the
provisional head-fit candidate into a diagnostic scene. The 15mm tool shaft
replays inside a FreeCAD-verified convex hex envelope; its cross-section and
phase match the source BRep sweep. `verify_chassis.py -- ROOT FILE.blend`
independently checks source STL bounds and every shaft vertex at every frame.
Its `--video` renders the six-second access/withdrawal sequence. This does not
include socket engagement, an unverified driver handle or a tightened joint.

`check_loose_tool.py` runs under FreeCAD with `CHASSIS_ROOT`: independently
checks a 25mm shaft's full translational envelope, an outside rotational cylinder,
and a wrong-roll negative control against three source beams and the loose screw.
`build_loose.py ROOT OUT [--render] [--video]` consumes `assembly/LOOSE-STUDY.json`
and that report, keeping the four-body scenario separate from the three-body
source assembly. It preserves recipe operation order, animates E's specified
slide, shows the rear upright without inventing an insertion path, rolls the tool
outside, and inserts without tightening. Geometry hashes must match exactly.
The slide's continuous shaft clearance remains unresolved; playback is conditional.

`check_nut_phase.py` runs under FreeCAD with `CHASSIS_ROOT` and compares pinned
M3x12 and M3 nut solids at 30-degree phase samples and both helical travel signs.
This measures nominal overlap, not friction, thread strength, preload or torque.
The reverse travel sign is not a manufactured left-handed counterpart.

`verify_loose.py ROOT OUT` independently reopens the 216-frame scene, reimports
all four hash-verified source meshes, compares exact mesh topology/vertices,
reconstructs every prescribed pose and visibility state, and checks each driver
vertex against its outside rotation cylinder or full insertion prism. Bound
reports must match study/native-beam/screw hashes and pass measurement/control
validation. This is presentation and envelope validation, not completion of the
unresolved beam-slide clearance or tightening physics.

`build_frame_overview.py FRAME_SOURCE OUT --render` verifies the supplied source
manifest and preserves all nineteen occurrence poses, with early/late/support
stage metadata. It saves and reopens the native Blender scene before accepting
geometry and identity placement. Appearance colors carry no physical material
assignment; no joints, hardware or prepared variants are inferred.

`check_kernel_witness.py` runs under FreeCAD with `CHASSIS_ROOT`. It reads cached
prepared-beam and screw solids and tests a strict interior witness separately
from Boolean intersection. The portable FreeCAD/OCC 7.8.1 run reproduced a point
inside both solids with zero Boolean intersection volume: prepared thread fit
must remain unaccepted. This finding is not a new physics model or a repair to
the supplied source geometry.

`build_stages.py ROOT PINNED_MANUAL_PDF OUT` exports `STAGES.json`, a native
23-stage appearance timeline, three labelled PNGs and a 552-frame reopen report.
Intermediate occurrence ambiguities remain unassigned, temporary H squaring has
no fabricated trajectory, and all nineteen final source poses stay unchanged.
Visibility binds full Polari instance references, not Blender's truncated object
names. Hardware reservations, audit observations and preparation requirements do
not become installed hardware. The support-context page range is a dependency
window, not an asserted exact installation page. No long video is generated.

`build_prepared_display.py ROOT OUT` uses only hash-bound indexed float64 PLY
for D/H approximations. In each comparison scene frame 1 shows the unchanged
source tessellation and frame 2 shows the separately prepared approximation at
the matched source occurrence pose. Millimetres convert once; local-to-world
placement applies once. Exported evidence includes input hashes, float32 vertex
loss, local/world bounds and exact reopened vertex/face digests. The native BRep
failures remain; Blender float32 display inherits no Mesh64 fit qualification.

`build_nut_comparison.py ROOT OUT --render` compares pinned native RH hex/square
nut tessellations with four supplied polygon/thread math fields. It evaluates the
actual final MatrixEquation field at thread boundaries, polygon flats and end
caps, then samples that boundary for a separate Blender display. Hex math gets
an explicitly recorded +30-degree visual alignment; its thread phase remains
unregistered to the native nut. LH has no supplied physical asset. The square
candidate stays uncatalogued, with no new canonical family or assigned quantity.
The scene and report retain source hashes, actual rows, field references, exact
reopened mesh digests and float32 display limitations. This comparison does not
choose a slot pose, prescribe insertion or establish fit/torque.

Stage planning now reads the authoritative root `ASSEMBLY-ROADMAP.json`.
Earlier artifacts retain their original input hashes; rebuild changed inputs
into a new artifact directory rather than overwriting a frozen review snapshot.

`build_stages.py ... --membership-review` verifies every source/page hash in
`stage-membership-review.json`, then applies resolved E/B source memberships to
preparation-group displays. Temporary H identity becomes known while temporary
poses stay null and hidden. Use a new directory such as `econ-stages-v2`; the
review binds the frozen original STAGES file. Membership resolution is not an
installation trajectory or completion claim.

FreeCAD probes `check_nut_representations.py` and `check_slot_envelope.py` use
`CHASSIS_ROOT` and write only owned review artifacts. The first compares selected
native nut exterior corner points to actual final math fields, away from the
unregistered thread region. The second checks the isolated source square-nut
swept envelope, controls, strict witnesses and native endpoint optimal bounds.
It uses `optimalBoundingBox(False,False)`; the ordinary bounding box can include
loose spline control-point bounds. Neither probe certifies forces or assembly.

Canonical square loading:
1. `build_slot_loading.py ROOT OUT [--canonical-helper REFERENCE_FILE]` uses
   root-owned `custom.chassis.slot_loading.validate_contract/sample_motion`.
   Optional reference loading supports an isolated consumer worktree; no helper
   implementation is copied into this adapter. Two canonical operations produce
   144 display frames, no rotation or extrapolation, and nine refusal checks.
2. `verify_slot_loading.py ROOT OUT [--canonical-helper REFERENCE_FILE]` reimports
   both source meshes and checks all 144 evaluated poses and every nut vertex
   against the source-local sweep. It reports strict native-envelope containment
   separately from a quantified float32 display budget.
3. Run `check_slot_display_bound.py` with FreeCAD and `CHASSIS_ROOT`. This checks
   the explicitly enlarged display envelope against the cached isolated beam.
   It does not alter the canonical native sweep, source meshes or physical fit.
4. `render_slot_loading.py ROOT OUT [--closeup | --video]` refuses stale/missing
   reopen or display-envelope evidence. The short video keeps both operation
   labels and the unchanged overview camera. Stills may use a close-up camera.

The original native sweep has a1e-6mm numerical margin. Blender float32 poses
can slightly exceed that box, so strict containment is not silently rounded to
true. The separately checked larger display envelope retains nominal clearance;
this allowance is not a manufacturing tolerance, contact model or fit certificate.
