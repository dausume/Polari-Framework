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

## Materials, products and sizes (bld-2)

| row | what it is |
|---|---|
| `BuildingSource` | one document rows are read from, with its file's SHA-1, what was read and what was not |
| `BuildingStandardSize` | one line of a size table: a nominal name and the least size the piece must have |
| `BuildingProduct` | one thing a building is made of, as sold: a 2x6, a red oak board |

- **Buildings keeps no material table** (Dustin 2026-12-18). A building material is a core `MaterialsScienceMaterial`.
  Its values are `MaterialSection` and `MaterialPropertyValue` rows contributed by `buildings`, in the core
  vocabulary's keys and units. `custom/materials.py` builds them; the sub-module that uses a material seeds it.
- **Wood values** are read from the Wood Handbook's Table 5-3a (113 species, in `custom/wood_handbook_5_3a.json`).
  They are for small clear specimens, not graded lumber. Taken: bending strength, bending modulus, crushing strength
  and shear, all along the grain, green and at 12 % moisture. Not taken: specific gravity (it is not a density),
  compression across the grain (a proportional limit, not a strength), and four columns with no vocabulary key.
- **A group is a range.** "Red oak" is nine species in the table. The group material carries the lowest and highest
  of them, marked derived. A material named no closer than "softwood" has no value.
- **A nominal size is a name.** PS 20-25 Table 3 gives the least dressed size for each nominal name, dry and green
  (`custom/ps20_table3.json`, 39 sizes). A 2x6 is 38.1 by 139.7 mm at least. Inches are the standard's units of
  record and are kept as printed beside its own millimetres.
- **GD&T** (Dustin 2026-12-18): each product's thickness and width is a `TolSizeTolerance` row of the `tolerancing`
  module. A standard minimum is one-sided: lower deviation 0, no upper deviation. A size a seller prints as actual has
  no tolerance. `tolerancing` answers "unknown" for both today, because it needs both deviations.
- The two data files are written by a tool kept outside the framework (`ose-tools/buildings/bld2_sources.py`).

## Sub-modules

One per kind of building. Each requires `buildings`, owns the rows only its kind needs, and seeds its own buildings.

| sub-module | state |
|---|---|
| `buildings_homes` | built: `HomeModel`; OSE's Seed Eco-Home 4 and 5; the Seed Eco-Home 4 buy list |
| `buildings_greenhouses` | not built. OSE has greenhouse pages (aquaponic greenhouse, Longpond greenhouse) and no list read yet |

## Not yet

Sheet goods, insulation by R-value, pipe and wire by trade size; density, shrinkage and the across-the-grain constants
of wood; design values of graded lumber; treated lumber; design quantities per building; structure, energy and code
checks; engines; pages.

## Selftest

```
PYTHONPATH=<framework>:<framework>/modules python3 modules/buildings/buildings_selftest.py
```

## Building codes (bld-5)

| Row | What it is |
|---|---|
| `BuildingCodeValue` | one value a building code prints: a least live load, a deflection limit, the longest span a table allows |

The first code held is the 2012 International Residential Code (`bsrc-icc-irc-2012`), read from the scan
Public.Resource.Org published as law incorporated by reference: Table R301.5 (loads per area), Table R301.7 and both
floor joist tables in full, R502.3.1(1) (sleeping areas, 30 psf) and R502.3.1(2) (living areas, 40 psf): 2 x 6, 2 x 8,
2 x 10 and 2 x 12, 1024 cells. Also all eight rafter tables, R802.5.1(1) to (8): roof live load 20 psf, and ground
snow loads of 30, 50 and 70 psf, each with the ceiling not attached (L/180) and attached (L/240); 2 x 4 to 2 x 12, 5120
cells. 149 print "Note b" (span exceeds 26 feet) and are held as "more than 26 ft", not as a span. Where the scan or the
code itself is odd, the cell is kept as printed and its row says so: one cell printed without its inches ("10-", held
as "at least 10 ft"), and one cell where table (6) allows more than table (4) although its limit is tighter. No ground
snow load is held for any site: the code leaves it to the jurisdiction. `custom/codes.py` builds the rows from `custom/irc2012_floor.json` and answers `judge_span` for one size and one
use (a floor use or a rafter table), narrowed by whatever is stated (species group, grade, dead load, spacing). A
spacing wider than the table lists is "not covered", neither a pass nor a failure. The tables were read by eye from page images; the selftest checks
that no span grows with wider spacing, a lower grade, a heavier dead load, a shallower joist or a heavier live load,
and the 2 x 12 columns of the living-area table were read twice with the same result. One cell is kept as the scan
prints it although its neighbours suggest a longer span (sleeping areas, Hem-fir #2, 2 x 12 at 19.2 in: "17-1"). A row says what one edition prints, never which edition is in force at a site. Pounds per square foot
become kPa by the code's own factor (0.0479); the printed cell is kept. A length known only as an upper bound on a span
can meet a table, never fail it.
