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
- **Where the rows come from:** `custom/seed_eco_home_4_order.json`, generated from the fetched sheet by a tool kept
  outside the framework (`ose-tools/buildings/seh4_order.py`). Nothing in it is typed by hand.
- **Not read:** the "Master" sheet the same page links (it has an "Actual Dimensions" column), the page's Drive
  folders, and Seed Eco-Home 7, whose BOM page holds seven product links and no list.

## Selftest

```
PYTHONPATH=<framework>:<framework>/modules python3 modules/buildings_homes/buildings_homes_selftest.py
```
