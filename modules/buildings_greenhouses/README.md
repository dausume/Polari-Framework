# buildings_greenhouses

Greenhouses: the sub-module of `buildings` for greenhouses (arc bld, slice bld-4). Requires `buildings`.

- **`GreenhouseModel`:** what a greenhouse is beyond what any building is: a height (one value or a range, and what it
  measures), the spacing of its frame, what it is glazed with, what it is for, its licence line. Each number stands
  beside its quote, as printed and in mm. A fact no page states is left empty and marked not stated. There is no
  length or area field yet, because no page read states one.
- **`GreenhouseModule`:** one kind of prebuilt module a modular greenhouse is assembled from: how many the build has,
  what one is made of, and the glazing panels cut for it (as printed and in mm).
- **Seeded buildings:**
  - **Aquaponic Greenhouse 1** ("build from 2015", Factor e Farm): front wall 7 ft (2133.6 mm), frame at 4 ft
    centres (1219.2 mm), polycarbonate glazing.
  - **Aquaponic Greenhouse 2** ("build from 2016"): front walls 8 ft (2438.4 mm), frame at 2 ft centres (609.6 mm).
    OSE's review says the closer spacing "is for easy code compliance". Its place, glazing and size are not stated.
  - **LongPond Greenhouse:** a concept, no build. Height "1-2 m", kept as a range. No covering is chosen.
- **The Modular Greenhouse BOM workbook** (linked from *Modular_Greenhouse_BOM*, revision 168537):
  - 60 order lines from its three purchase sheets, under the sheets' own section headers. Left out and counted: 3
    lines that print a length or volume in place of a count, 2 with no count.
  - **No unit column and no currency.** The count for pile weatherstrip (624) is feet, by the glazing sheet's own note.
  - It prints two partial totals (2521 and 847) and no total for the build.
  - It also lists a chicken coop, material for the fish ponds, tools, and glazing for another building ("Fac House").
  - 20 lumber lines are linked to a softwood section (2x4, 2x6, 2x8, 2x12, 1x4) with the standard's least size.
    Not linked: furring strips, "Select Lumber" and plywood.
  - Rebar "Used In" the fish ponds is filed under a new building system, `bsys-growing-systems`. Sections that mix
    sealant, paint and tools name no system.
- **Eight module kinds** from the workbook's module sheets: 13 roof modules, 10 walls with vent, 9 fixed glazed
  walls, 3 doors, 3 triangles, 3 plywood walls, 2 glass windows, and a chicken coop with no count.
  - **Where the sheets disagree, both are kept and the row says so.** The roof sheet lists a 48 by 192 in panel, the
    glazing table 48 by 168 in. The door sheet's name says 3, the glazing table 4.
  - Glazing thickness is mixed: the fixed walls are noted "(6 are 8 mm, and 3 are 6 mm)", the doors 6 mm, and the
    actual order names an 8 mm sheet.
  - **The roof sheet names a species and grade** ("SYP #1", "SYP #2"), the first in any OSE list read. It is kept as
    printed. The purchase sheets list the same sizes with no species, so the products carry no strength.
- **Roof rafters against the code (`custom/roof_check.py`):** the roof sheet's longest named lumber (a 16 ft 2x8,
  "SYP #1", read as Southern pine #1) against the two rafter tables held in `buildings`.
  - **Greenhouse 1, at its stated 4 ft centres: not covered.** The tables list spacings up to 24 in, so the code's
    prescriptive table says nothing about it. That is neither a pass nor a failure; it agrees with OSE's own remark
    that the 2015 version "may pass code, but only with engineering approval".
  - **The same rafter at the 2 ft centres of 2016:** 17-9 allowed at a dead load of 10 psf, so a 16 ft piece meets
    it; 15-4 at 20 psf, where a 16 ft bought length is unknown.
  - Greenhouse 2 has a spacing and no named rafter; LongPond has neither. Both are unknown.
  - Under snow the same rafter at 2 ft centres is allowed 14-9 (30 psf of ground snow), 12-0 (50) or 10-5 (70), at a
    dead load of 10 psf with no ceiling attached. A 16 ft bought length is longer than each, so each is unknown.
  - Always missing: the site's ground snow load (it decides which table applies; none is held), the dead load,
    whether a ceiling hangs from the rafters, and the design span.
  - **Served** as the analysis `bld-greenhouse-roof-rafters` (read-only) and the solution
    `bld-greenhouse-run-roof-rafters`: give a Building name, or none for every greenhouse held.
- **Where the rows come from:** `custom/aquaponic_greenhouse_1_bom.json`, generated from the fetched workbook by a
  tool kept outside the framework (`ose-tools/buildings/gh1_bom.py`). Nothing in it is typed by hand.
- **Not read:** the Drive folders with the Sweet Home 3D designs and build instructions (both greenhouses), the
  FreeCAD files, the slide decks, the "experimental build cost" sheet, and the build log's pond temperatures and
  heater notes. Length, width and floor area of either build are in none of the pages read.

## Selftest

```
PYTHONPATH=<framework>:<framework>/modules python3 modules/buildings_greenhouses/buildings_greenhouses_selftest.py
```
