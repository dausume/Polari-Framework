# buildings

Building architecture as its own module (arc bld). Dustin, 2026-12-18: "building architecture should likely be it's own
module we put eco-homes into, it has it's own significant sets of considerations seperate from just what we have been
doign for assemblies", and "we should define sub-modules for such things, homes and greenhouses can be different
submodules".

## What is here (bld-1)

| row | what it is |
|---|---|
| `Building` | one building design or build, as its publisher describes it |
| `BuildingSystem` | one system of a building: foundation, framing, envelope, plumbing, electrical, solar ... (15 seeded) |
| `BuildingOrder` | one buy list for one or more builds, with its source file |
| `BuildingOrderLine` | one line of a buy list, as printed |
| `BuildingCostLine` | one cost that is not a material: land, permits, labour, travel |

- **A buy list is not a design quantity.** It may cover several buildings, spares and tools. An order says which
  buildings it covers and quotes what its sheet says about that. Nothing is divided between buildings.
- **Counts keep the unit they were printed with.** Where a sheet states none, the unit is `as printed`.
- **A blank is not 0.** A cost line with nothing printed has `amount_stated` False.
- **Sections and systems:** a line keeps the sheet's own section header. Which system that header belongs to is our
  reading, and is stored separately.
- The machine parts model (`openmachines`: stock sections, parts, part uses) is not used for buildings. A building's
  project page stays an `OpenDesignProject` there, named by `Building.project_ref`.

## Sub-modules

One per kind of building. Each requires `buildings`, owns the rows only its kind needs, and seeds its own buildings.

| sub-module | state |
|---|---|
| `buildings_homes` | built: `HomeModel`; OSE's Seed Eco-Home 4 and 5; the Seed Eco-Home 4 buy list |
| `buildings_greenhouses` | not built. OSE has greenhouse pages (aquaponic greenhouse, Longpond greenhouse) and no list read yet |

## Not yet

Building materials as stock (lumber with nominal and actual sizes, sheet goods, insulation by R-value, pipe and wire
by trade size); design quantities per building; structure, energy and code checks; pages.

## Selftest

```
PYTHONPATH=<framework>:<framework>/modules python3 modules/buildings/buildings_selftest.py
```
