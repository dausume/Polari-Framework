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
