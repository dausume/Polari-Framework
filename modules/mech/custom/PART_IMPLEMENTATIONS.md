# Named parts and implementation routes

The grouping layer references existing `MechPartFamily`, `MechPartVariant` and
`PartComponentDefinition` identities. It does not introduce another BOM. A named
specific part has multiple implementation routes: source CAD (manual, imported or
explicit reference fixture), a compact function/input recipe, and derived native
CAD. Family pages describe the configurable kind; generator pages show concrete
parameter sets for that kind; implementation pages compare representations of one
named variant.

The initial pages are `/parts`, `/parts/implementations/:id` and
`/parts/generators/:family`. The generator page reuses the parameter editor and
existing renderer. It can preview current inputs and request native FCStd through
`POST /api/mech/parametric/generate`. That operation reuses CAD provider resolution,
outbound controls and metering. A worker with FreeCAD and the generation capability
must be available. An unavailable worker is reported; no substitute file is emitted.
The generation response verifies the generated document's save/reopen round trip;
it does not automatically establish equivalence to a separately authored source.

## Library contract

`POLARI_PART_IMPLEMENTATIONS_DIR` selects an administrator-controlled package root.
With no root configured, `GET /api/mech/implementations` returns an empty,
unconfigured library. The browser cannot select arbitrary filesystem paths.

`library.json` has schema `polari.part-implementation-library.v1`, `rows` containing
existing part-family/variant/component records, and `groups` containing relative
path/SHA-256 records. Group files use `polari.part-implementation-group.v1` with:

- `id`, `name`, `family_ref`, `variant_ref`, `component_ref`, `catalog_scope`.
- `implementations`: stable IDs and labels; kind `source-cad`, `recipe` or
  `derived-cad`; units, a right-handed rigid `to_part` transform and coverage.
- Native nodes: relative FCStd asset path/hash/format and exact document object
  reference. Source nodes declare `authorship`: `manual`, `imported` or
  `reference-fixture`. This is provenance, not inferred from file appearance.
- Recipe nodes: the validated compact definition. Generator/version and geometry
  revision derive from the allowlisted existing compiler, not client code.
- `relations`: `parameterized-from` (source CAD to recipe) and `generated-from`
  (recipe to derived CAD), with both endpoint revisions and a stated basis.
- `comparisons`: paired native representation IDs, endpoint revisions, explicit
  scope and a pinned comparison-record asset.

The package records reference assets; importing the library does not register new
runtime part rows or mutate existing catalog rows. The pilot library uses explicit
local reference-fixture rows. Production persistence and authoring workflows should
use canonical catalog/CRUDE identities and conflict handling.

## Evidence and identity

Representation identity covers artifact content/object selection or normalized
recipe/generator version, plus units, local frame and geometry coverage. A label
change does not change geometry identity. Recipe input identity and representation
binding identity are distinct; moving a representation changes its binding even if
its mathematical shape is unchanged.

A relationship indicates lineage, not equivalence. Comparison summaries distinguish
unchecked, stale, reported-equivalent and reported-different. Recorded metrics must
agree with their boolean result and explicit tolerances. Evidence is a local record
with validated hashes and identity; it is not signed independent certification.

`reproductions` reports a checked parameter set only when source-to-recipe and
recipe-to-derived lineage are current, native recipe/revision/interface metadata
matches, and all current source/derived comparisons agree. Conflicting evidence
blocks the aggregate claim. A changed recipe can make the reproduction stale even
if the two unchanged CAD files still compare equal. Current generation links require
matching mm units, frame and whole-part coverage; unsupported conversion is refused.

The pilot comparison scope is nominal solid and named interfaces. It does not prove
all possible parameter values, matching CAD edit history, manufacturing tolerance,
material physics or assembly fit. Material/finish selection and physics/rendering
results need their own dependencies and evidence. Availability never authorizes
automatic substitution in an assembly.

`GET /api/mech/implementations/{group_id}/assets/{implementation_id}` serves only
pinned assets from the selected library. The server checks path containment, hash
and native object metadata; the browser also checks the downloaded content hash.
The listing does not execute FreeCAD documents or Python proxies.

## Verification

`python -m mech.custom.implementation_groups_selftest` exercises current/stale
lineage, empty comparisons, changed recipe/frame, conflicting reports, invalid
references/paths/hashes and real in-process Falcon listing/download routes.

Native reference comparison and generation tests live in the existing compact
FreeCAD adapter and CAD worker suites. A numerical reference match across selected
parameter sets is evidence for those cases, not a mathematical proof over an entire
parameter domain. Preserve source CAD until the required scope is established.
