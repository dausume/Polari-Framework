# Compact recipe native generation

`POST /api/mech/parametric/generate` accepts exactly `{ "recipe": ... }` using the
same supported compact recipe contract as preview. `cad_generation.generation_plan`
compiles existing MathShapeDefinition rows into a bounded declarative CAD plan.
It delegates to `/cad/generate` using the existing `mathshapes.cad_remote.remote_post`
provider resolution, outbound controls and metering. No FreeCAD import or subprocess
runs in the backend handler.

The worker returns an actual native FCStd download, artifact SHA-256, generation
plan SHA-256, geometry revision and save/reopen verification. Before returning it,
the backend checks the requested revision/plan, bounded base64 artifact, SHA-256,
filename/format/MIME, native ZIP `Document.xml` membership and scoped verification.

HTTP 400 means invalid recipe/payload; 503 means the worker is absent or generation
was refused; 502 means the worker output failed validation. A missing worker never
falls back to a fake CAD file. This does not alter catalog rows or assembly mates.

The UI must retain the draft/request identity and compare `geometry_revision` to
its current accepted preview before downloading. A file response for an obsolete
draft must not appear as a current successful generation. `roundtrip-passed` means
the worker preserved the generated native model through save/reopen; source CAD
equivalence and physical qualification remain explicitly false.

Run `python -m mech.custom.cad_generation_selftest` with the framework and modules
on PYTHONPATH. Tests cover plan translation, route admission, worker absence,
invalid recipes before delegation, and response revision/hash/native-format
controls. Native worker tests live alongside `cad-engines/cad_service.py`.
