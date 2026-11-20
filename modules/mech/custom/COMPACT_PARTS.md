# Compact part pilot

The pilot provides four stateless configurable families: `annular-spacer`,
`drilled-plate`, `solid-round-rod` and `rectangular-tube`.
It adapts existing MathShapes primitives/CSG and native FreeCAD
primitives/cuts. It does not introduce a geometry kernel or solver.

`GET /api/mech/parametric/families` supplies parameter JSON schemas, defaults and
cross-field constraints. `POST /api/mech/parametric/preview` accepts
`{"recipe": {...}, "resolution": 24}` and returns the canonical recipe, geometry
revision, named interfaces, real MathShapeDefinition rows and a sampled mesh.
The mech manifest admits these routes through `mech_endpoints`.

```json
{
  "schema": "polari.compact-part.v1",
  "family": "drilled-plate",
  "units": "mm",
  "parameters": {"width_mm": 40, "height_mm": 20, "thickness_mm": 6},
  "features": [
    {"id": "mount-A", "kind": "through-hole", "x_mm": -10,
     "y_mm": 0, "diameter_mm": 3},
    {"id": "mount-B", "kind": "through-hole", "x_mm": 10,
     "y_mm": 0, "diameter_mm": 3}
  ]
}
```

Spacer parameters are `inner_diameter_mm`, `outer_diameter_mm`, `thickness_mm`,
with an empty features array. A solid round rod takes `diameter_mm` and `length_mm`.
A rectangular tube takes `width_mm`, `height_mm`, `wall_mm` and `length_mm`:
the wall is uniform, both ends are open, corners are sharp, and both inner
section dimensions must be at least 0.01 mm. Rods and tubes require an empty
features array. They are ideal geometric families, not source-backed stock,
T-slot extrusion, T-junction or vendor product definitions.

Version 1 supports dimensions from 0.01 to 10000 mm,
at most 32 disjoint through-holes, and at least 0.01 mm walls/clearances. These are
computational support limits, not manufacturing recommendations. Arbitrary code,
unknown fields, nonfinite numbers, invalid booleans and unknown families are
refused. Material and finish belong in separate existing part bindings, not this
geometry recipe. Their changes must invalidate simulation/render results even
when the geometry revision remains the same.

The local frame is centered XY with bottom Z=0. Recipes and semantic interfaces
use mm; MathShapes rows and mesh points use cm. Apply the explicit scale once when
placing in a mechanical mm scene. No occurrence placement is baked into geometry.
The sampled preview can omit thin walls/small holes and is never native geometry
verification. Preview resolution is bounded to 8–48.

The SHA-256 geometry revision covers the normalized recipe and the allowlisted
family adapter version. Existing spacer and plate definitions retain
`compact-primitives-1`; rods use `compact-round-rod-1` and rectangular tubes use
`compact-rectangular-tube-1`. Adding a family does not change existing revisions.
Feature order does not change identity; feature IDs are stable. Bump only the
affected family's generator version when geometry semantics change.
Future source-backed families must also include pinned dimension-source and engine
contracts in the revision. Do not add vendor profiles under this generic identity.

The API does not save catalog variants, update assembly mates, or assert physical
completion. Publishing a shared definition versus creating a new variant needs an
explicit catalog/CRUDE operation with conflict handling. The UI must invalidate
stale preview/evidence immediately after a draft edit and accept geometry and
interfaces together only for the current request. Deleted features must leave
mates unresolved, not retarget them by position or list index.

## Native regeneration

Inside FreeCAD Python, with this framework and its `modules` on `sys.path`:

```python
from mech.custom.freecad.compact_parts import regenerate_file
report = regenerate_file('/absolute/part.json', '/absolute/part.FCStd')
```

This creates native FreeCAD primitives/cuts, stores the normalized recipe,
revision and interface metadata, saves and reopens the document, and compares the
round trip. Existing output files are refused. No Python proxy is required to
reopen/recompute the native feature tree. Editing the FreeCAD tree directly does
not synchronize recipe metadata back to Polari; use recipe regeneration for
controlled revisions. The report hashes the input recipe and generated artifact.

`compare(reference_shape, candidate_shape, reference_interfaces=...,
candidate_interfaces=...)` compares valid single solids in the same local frame,
bounds, volume, both directional Boolean differences, and validated named
interface coverage. Explicit tolerances/residuals accompany the result; no
automatic realignment or topology-index identity is assumed. Pilot interfaces
require bottom/top planes and complete finite plane/bore/axial definitions.
A rod's `axis` is an `axial` interface with positive `diameter_mm` and `length_mm`;
it is not a bore or a female mating feature. Rectangular tubes expose named
`inner-x-positive`, `inner-x-negative`, `inner-y-positive`, `inner-y-negative`
planes at the inner walls, with normals pointing into the cavity. Plane origins
are datums, not claims that a fastener or mating object can occupy those points.
A successful
check means nominal geometry and interface equivalence within the stated limits,
not identical feature history, manufacturing tolerance, material equivalence,
thread fit, load capacity or simulation validation.

`regenerate_file` verifies its own save/reopen round trip. Comparison to a vendor
or imported reference remains a separate call with independently established
reference geometry and semantic interfaces. The selftest uses independent ideal
reference solids; it does not claim to reverse-engineer arbitrary FreeCAD files.

## Verification

Run `python -m mech.custom.parametric_parts_selftest` with framework and modules on
PYTHONPATH. This checks canonical identity, field changes, namespace collisions,
invalid inputs, preview output and actual Falcon route admission.

Inside FreeCAD Python run:

```python
from mech.custom.freecad.compact_parts_selftest import run
run('/absolute/new-output-directory')
```

The native suite saves/reopens all four families plus changed rod/tube dimension
cases, regenerates again from their compact
recipes, checks analytic volume and tests file regeneration/refusal to overwrite.
Negative controls reject an equal-volume moved hole, wrong placement, renamed
interface and malformed semantic coverage. It also rejects changed rod length,
changed tube wall and malformed axial interfaces. The contract suite preserves
the original spacer/plate revision pins and refuses unsupported features,
collapsed tube interiors and out-of-domain dimensions. Use a new output directory per run.

Next families should bind existing fastener/profile generators and source tables
rather than add another geometry implementation. Native CAD generation remains a
local adapter in this pilot, not a deployed CAD-worker operation.
