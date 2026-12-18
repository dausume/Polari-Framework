# buildings_homes

Homes: the sub-module of `buildings` for houses (arc bld). Requires `buildings`.

- **`HomeModel`:** what a home is beyond what any building is: floor area, solar array, materials cost, whether it was
  sold. Each number stands beside its quote. A fact no page states is left empty and marked not stated.
- **Seeded buildings:** OSE's Seed Eco-Home 4 (Maysville, MO; "OSE's first Production Model"; 6 kW PV; materials $60k;
  sold 2026) and Seed Eco-Home 5 (Savanna, Missouri; "the 2000 sf version", 185.80608 m2). Seed 4's floor area is not
  stated on its page.
- **The Seed Eco-Home 4 buy list:** the "Final" sheet that *Seed_Eco-Home_4_BOM* (revision 307303) links first.
  - 367 order lines in 14 systems, under the sheet's own section headers, and 21 cost lines (land, labour, carrying
    costs, travel, tools) in six printed groups.
  - **It covers more than one house.** Its Purpose column says "both houses", "for 3 houses", "150 R2000, 114 R1300".
    The order names both Seed 4 and Seed 5; no count is split between them.
  - **No unit is printed** for the counts. The PV panels line prints 6220, which may be watts.
  - Left out, and counted on the order row: 194 lines with no count, 6 with count 0, 5 whose count is not a plain
    number, 1 that names Savannah. Link and note columns are not copied.
  - The sheet's materials total, $60,000, agrees with the page's "$60k".
- **What it is made of (bld-2):**
  - Core materials for the hardwoods the sheets name: nine red oak species and American basswood with their Wood
    Handbook values, and "red oak" as a group with ranges. Oak, hardwood, pine and softwood with no species named are
    materials without values.
  - Nine products. Two red oak boards carry the actual size their receipt prints (7/16 by 3-1/2 in; 3/4 by 1-1/2 in).
    Three mouldings carry no cross-section, because their printed size is not called actual. Four softwood sections
    (2x4, 2x6, 2x12, 1x4) carry the standard's least size.
  - **The framing lumber's species and grade are not printed anywhere in the sheets**, so no strength is given for it.
  - 12 order lines are linked to a softwood section. Not linked: the "primed" 1x4 and 1x6 (material not said) and the
    1x6 and 1x12 whose Purpose column says LP SmartSide, which is not lumber.
- **Where the rows come from:** `custom/seed_eco_home_4_order.json`, generated from the fetched sheet by a tool kept
  outside the framework (`ose-tools/buildings/seh4_order.py`). Nothing in it is typed by hand.
- **Not read:** the "Master" sheet the same page links (it has an "Actual Dimensions" column), the page's Drive
  folders, and Seed Eco-Home 7, whose BOM page holds seven product links and no list.

## Selftest

```
PYTHONPATH=<framework>:<framework>/modules python3 modules/buildings_homes/buildings_homes_selftest.py
```
