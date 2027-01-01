# Maker Kits (`maker_kits`)

The parts to make one assembly, organised in a printed box, ready for a maker to build by hand or for an assembly
microfactory (arc **kit**; suite `AI-Notes/plans/MICROFACTORY_KITS_PLAN.md`). Dustin, 2026-12-12: "Making the part
kits before we make the full machine is also how we are standardizing our microfactories, and is also an effective way
to just be organized when making something in general."

Requires `mech` and `shelving`. They are called by analysis name.

## Rows

| class | one row is |
|---|---|
| `MakerKit` | one kit for one MechAssembly: parent kit (a machine is a kit of kits), destination, status, its box (a shelving design) and Gridfinity grid (shelving layout rows), counts, cost per currency, print hours, gaps |
| `MakerKitLine` | one part variant in the kit, derived from the bill of materials: count, print or buy, size and its basis, packing (bin / loose / unknown-size / child-kit), the bins holding it, cost |

The boxes, grids and bins are shelving's own rows (`ShelvingDesign`, `ShelvingGridLayout`, `ShelvingBinPlacement`,
`ShelvingCostResult`).

## Analyses

`maker-kit-derive` and `maker-kit-set-status`, each run as a `maker-kit-run-*` solution.

## What maker-kit-derive does

1. **Lines.** Takes them from `mech-manufacturing-report` and costs them with `mech-bom-cost`.
2. **Sizes.** Each line's size comes from, in order:
   - the variant's own bbox;
   - its L x width x height;
   - the standard dimensions on its catalogue row (screws, nuts, washers, bearings, rods);
   - mech's recipe bbox.

   A line with none of these is named as a gap. Its size is never guessed.
3. **Box.** Either generates a kit box with `shelving-design-record` or uses a given design. Fills its Gridfinity grid
   with `shelving-gridfinity-record`.
4. **Loose parts.** A part too big for any bin travels loose. Each loose part is checked against the box's clear
   interior.
5. **Cost.** Costs the box with `shelving-cost-record`. Cost is kept per currency and never converted. It covers raw
   materials only. Print hours are kept as a separate account.

## Page

`/display/maker-kits` ("Maker Kits").

## Selftest

    PYTHONPATH=.:modules python3 -m maker_kits.maker_kits_selftest

## Handles: people, robots or both (`custom/handles.py`)

Dustin 2026-12-30. `who(handle, pull_n)` judges a handle for a person's fingers (MIL-STD-1472F), for accessible use (2010 ADA 309.4: no pinching) and for each
arm in `kit_handlers.HANDLERS`; what a maker does not state is `unknown`, never yes. `python3 -m maker_kits.handles_selftest`

## What works for people and robots alike (`KitSharedFeature`, `custom/shared_features.py`)

The list Dustin asked for on 2026-12-30: each configurable handle, label, screw, stop or place, how and why it works for people and for robots, what limits it,
and what is not used and why (no knobs: they must be pinched). `refuse_unless_shared(name)` is for generators. `python3 -m maker_kits.shared_features_selftest`
## Storage from any parts list (`custom/kit_storage.py`, kst-1)

Dustin 2026-12-30: "make arbitrary kits or part storage drawers to very specific specs something we can parameter search". `kit-storage-search` takes a `KitPartsList` (or parts as JSON), how
many products, and any `KitStorageKnobs` to change, and gives drawers in which every part has a place.

- **Form.** A kit is boxes a person carries (NIOSH 94-110 lifting limit); when none passes it becomes a bench: drawers below, the top is where the thing is put together.
- **Part kits.** The small parts of one section for one product lie in a printed tray that is lifted out whole. Panels and bars lie in drawers of their own. Parts used in many sections may go to common
  stock instead (`stock_if_sections`).
- **Several products.** `products_json` names several lists; equal parts become one stock. Tried on made-up lists only.
- **Retrieval.** Drawers opened and trays lifted for one build are counted, not timed. `rank='retrieval'` puts the fewest openings first.
- **Builder.** Where shelving's `shelving-cabinet-build` is present it judges the best sizes and prices whole sheets; `built_by` says so. Without it the quick panel model answers alone.
- **Arms.** `arms` = how many stand on the bench; without `arm` it is our own OpenArm with our own drives (`openarm-own-a`, four joints; the seven-joint plan holds only 0.4 kg once its drives are weighed whole), arms with bought motors only when named. Shelving's `shelving-bench-frame`
  carries top, cabinets and arms. `pushed` says whether the bench, its drawers empty, must be fastened to the floor.
- **Set out for a robot.** `robot_ready` products have posed trays from shelving's `shelving-part-trays`; cut from plywood
  by our laser unless `trays_made='printed'`. By default one product is set out when an arm is asked for.
- **Heavy parts** (from 1 kg) lie in drawers of their own, low down, not in part kits.
- **Nothing found.** `decided` says which gate stopped the options that came furthest, the nearest miss in mm, whether a limit of the search's own knobs was met (`at_the_end_of_knobs`, then `proven` is false) and
  for which bed it holds. A bench takes as many cabinets as it needs; a base or side is one piece a layer and has to go whole on the laser's 600 x 400 bed: the bed is that laser's own size, the unjointed piece is a choice.
- **Limits.** Joints, sliding, grips and making time are not checked; every answer says so in `not_checked`. Nothing is built yet.

`custom/parts_lists/voron_0_2_parts.json`: read from the VoronDesign/Voron-0 CAD (GPL-3.0). Board, motor and supply weights are assumed. `voron_0_2_shapes.json`
(GPL-3.0, from the same CAD): resting pose, outline from above and grips of every part that goes into a part kit.

`openarm_own_b7_*.json`: one OpenArm 2.0 (CERN-OHL-S-2.0) with our own seven drives (simulated, none built) in place of the bought ones; hand motor still bought; how our drives are fastened is not designed.

    PYTHONPATH=.:modules python3 -m maker_kits.kit_storage_selftest

`access` = hand | gripper | both (Dustin 2026-12-31: access by hand and by gripper is a requirement): the larger parts are then kept in one of the five ways shelving works out
(`shelving-storage-layout`: piled, in lanes, lying, on edge, standing), whichever keeps every part in reach and stacks lowest; two ways may share a lot. What no way makes reachable is named in
`access.no_way`. Left out, parts are packed tight and nobody asks how they are got hold of. Judged from boxes and grips only: not the arm's reach, its load, or the combs' strength (`custom/kit_ways.py`).

For a gripper the hand counts too, not only the jaws: nothing within `hand_half_mm` of a part, the drawer's wall neither, may rise more than `tips_free_mm` over the tips. Low parts on edge are
therefore raised on strips until all tops are level, and drawer heights go in finer steps (`reach_heights_mm`).

`carriage` = a `KitArmCarriage` row (Dustin 2026-12-31: arms ride gantries that lock, and only then the arm works): where the arm's plate can be locked and which way it faces. `custom/kit_reach.py`
then judges the best benches by the arm's real poses (`arm_poses.py`, its shape in the row KitStorageKnobs `poses:<build>`): every drawer pulled open, everything lifted out upright, each step from one
locked place. The first bench served whole is taken, else the one served most; `reach` names every drawer missed and what is left to a person or a hoist. Only arms with a `poses:` row are judged:
today our own four-joint one. Computed; no gantry, arm or bench has been built.
`reach.rounds` then empties every drawer once from the FEWEST lock places (every place tried, smallest set proven), pushes it shut again, and says where each thing is put down: with the shoulder under 1200 the top is out of reach, so the row
`front-gantry-tray` carries a tray beside the arm (one Voron: 35 locks and 20 trayfuls, against 172 locks without). The gantry alone sets a full tray on a stand past the end of the bench and takes an empty one, never with a drawer open. Times are estimates.
Every store says what its top is for (`top_use`: workspace | storage only), how parts get to the assembly (`handover`, else 'not settled') and what starts from them (`assembly_ref`, blank = nothing yet). The fetching arm itself reaches
only the front 80 mm of the top (`reach.rounds.top_reach`): it cannot assemble there as it is mounted.

`kit-storage-keep` runs the same search under a title and keeps the answer: one `KitStorageDesign`, and a `KitStoragePlace` for every place a part has (box, column, drawer from the bottom, tray, corner). The page `/display/kit-storage`
runs it and shows both. Asked again under the same title the design gets a new revision; older places are not deleted, only no longer shown.

## Which drawers can an arm serve? (`custom/arm_poses.py`)

Real poses of the arm row's joints instead of a straight line: opening the drawer by a grip at its front, taking each tray upright, nothing struck (bench, open drawer, the column behind the arm's plate, the drives' own size). A gantry goes to a place,
LOCKS, and only then does the arm move (Dustin 2026-12-31), so each step is asked from one place that stands still. Not in the search yet: `arm.reaches` there is still the straight-line upper bound, far too kind.

    PYTHONPATH=.:modules python3 -m maker_kits.arm_poses_selftest
