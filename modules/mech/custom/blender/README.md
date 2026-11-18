# Blender consumers for Polari mechanical data

Owned econ implementation, integration base `3a1f311d`. This directory reads
source exports and existing catalogue rows; it does not modify canonical seeds,
CompositionNode quantities, FreeCAD generators, database rows or deployments.

## Build and independently verify

From the framework root, with the isle-core handoff present:

```sh
python3 -m unittest discover -s modules/mech/custom/blender -p 'test_*.py' -v
blender -b -t 2 --python-exit-code 1 --python modules/mech/custom/blender/build_scenes.py -- \
  /path/to/makerbeam-20261118 /path/to/output
blender -b -t 2 --python-exit-code 1 --python modules/mech/custom/blender/verify_scene.py -- \
  /path/to/output/voron-assembly-studies.blend
```

Add `--render` to the build for four preview PNGs. Add `--video` to verification
for the 168-frame, 24fps continuous fastener motion study. Rendering requires a
working Blender rendering build: econ's distro 3.0.1 currently renders even the
factory default cube black with Cycles CPU. Do not accept those black images.
File/geometry and animation checks work independently of this render defect.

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
