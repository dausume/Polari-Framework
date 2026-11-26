# mechanical — the Mechanical assembly app, as data

One manifest that names the pieces `mech` already has and the engines they run on, plus one front page. It is
shaped after the Electronics app (`AI-Notes/plans/ELECTRONICS_APP_PLAN.md`): the app is the manifest; its pieces are
the modules it requires. It owns only result rows (MechApp*, MechDesign*), written by its two engines and read by the page through generic CRUDE tables; it never writes a design.

| piece | where it lives | owner |
|---|---|---|
| Parts library, categories, implementations | `/parts`, `/parts/categories/:id`, `/parts/implementations/:id` | mech (Angular + `/api/mech/part-categories`, `/api/mech/implementations`) |
| Part generators | `/parts/customize`, `/parts/generators/:family` | mech (`/api/mech/parametric/*` → `cad` worker) |
| Parts table | `/parts/table` | mech (Assembly Bench) |
| Assembly Bench | `/assembly-bench` | mech (`/api/mech/assembly-bench/*`, saves revisioned designs) |
| Design checks | `/display/mechanical?tab=checks` | **this module** |
| Reference assemblies, motion | `/display/mechanical?tab=fixtures`, `?tab=motion` | mech's analyses as no-code solutions, listed here |
| Display and recording | `/display/mech-rendering` | mech (visualization, econ) |
| Pot and tower studies | `/aquaponics/pot-flow` | aquaponics — a consumer that saves designs into the Bench |

## The front page — `/display/mechanical`
The pieces (each opens where it lives), then tabs: **checks** (each saved Bench design → the DOF count, the planned
join sequence, freedom per occurrence; every row names the engine that answered), **fixtures** (mfx-1..3 with
`mech-run-assembly-check`), **motion** (`mech-run-motion-run`), **engines** (this manifest's `requires.engines`,
resolved on this instance).

## Doors (read-only, `{rows}`)
`GET /api/mechanical/pieces | engines | designs | design-checks?design= | design-steps?design= | design-dof?design=`

## Engines
`cad` — worker, tile `cad-engines` (part generators through `mathshapes.cad_remote`); `freecad` — system
(`freecadcmd`, the native relay; never FEM); `blender` — system (display meshes and recordings; never simulation).

## Admission
Not hand-threaded into the core tables: it admits from `polari-app.json` (sap-3, `manifest_admission`). Registry
entry in `modules/polari-modules.json` carries the `requires` closure for `admit … with deps`.

## Limits, said plainly
Mobility is a nominal joint-coordinate count (`dof_solver`: a count, not a rank test). A screw counts as free until
tightened. The sequence is planned, never physically completed. A design that names no `ground` is counted against
its first occurrence and the page says so.

## Selftest
`PYTHONPATH=.:modules python3 -m mechanical.mechanical_selftest`
