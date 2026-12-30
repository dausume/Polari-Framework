# Shelving (`shelving`)

This module keeps the results of mech's cubby and shelf-unit work as rows, so they can be found again and compared
(Dustin 2026-11-29: "make a module for shelving specifically that stores that data").

It requires `mech` and refers to it by **name only**. Its analyses run mech's analyses through
`polariNoCode.analysis_calls.call_analysis`, and they read mech rows by class name. Nothing here imports mech, and
mech does not import shelving. If the module is removed, mech is not affected.

## Rows

Rows are kept and never deleted. Each key carries a revision, built from the inputs and the result. Re-running with
the same inputs rewrites the same row. Changed inputs add a new revision and keep the old one.

| class | one row is |
|---|---|
| `ShelvingDesign` | one cubby or shelf unit at one revision: its generator and parameters, the mech assembly, counts, printed mass and volume |
| `ShelvingInterior` | that design's opening, clear box, floor well and volumes (one row per shelf space for a shelf unit) |
| `ShelvingLoadCheck` | one panel check: supports, material, thickness, span, every check, the allowable load, the governing check, grade and gaps |
| `ShelvingOptionStudy` | one option study of a panel (printed, non-printed and hybrid ladder) |
| `ShelvingOptionResult` | one option or ladder step. Options that cannot be evaluated are kept with their missing values named |
| `ShelvingStowageResult` | how many of one item fit (the item is an input), with the floor check and the safe count |
| `ShelvingCostResult` | raw material cost in one currency, with the citations used and print hours (or the gap) |

## Analyses

These are seeded in `shelving_seed.py` and run as `shelving-run-*` solutions.

- `shelving-design-record`
- `shelving-load-study`
- `shelving-stowage-record`
- `shelving-cost-record`
- `shelving-evaluate`, which runs all of the above for one design

## Selftest

    PYTHONPATH=.:modules python3 -m shelving.shelving_selftest

There are no pages yet. A page would list `ShelvingDesign` rows by `design`, newest revision first. For one revision
it would show the interior, cost, stowage and load-check rows, plus the option study as a table sorted by tier and
rank, with the not-evaluated options listed separately. It only needs the module's CRUDE reads.

## The all-printed drawer unit (`custom/printed_unit.py`)

Dustin 2026-12-30: a small unit for nuts and bolts, or a jewelry box, every part and screw printed PLA; it must stand with a
drawer full of steel bolts, and a drawer pulled all the way out stays in. Forces only, before anything is drawn: a drawer taken
as solid steel, tipping at the worst fill, sag, and steady stresses against a planning figure the caller states with its source
(15 MPa is a failure held here). A stress is `ruled out`, `over plan` or `within plan`, never `ok`; without a modulus after long
load the sag is `open`. Each part must fit every printer chosen
(`mech.custom.fab_constraints.common`; Prusa CORE One and Voron 0.2 in `printed_unit_tools_selftest`).

    PYTHONPATH=.:.. python3 -m shelving.printed_unit_selftest
    PYTHONPATH=.:.. python3 -m shelving.printed_unit_tools_selftest

The solid parts: `custom/freecad/printed_unit_parts.py`, run by FreeCAD's python (the cad-engines container) on
`{"unit": FIRST, "screw": FIRST_SCREW, "room_mm": [116, 116, 115]}` as JSON. It writes one STL a part as laid on the printer, a STEP of
the whole and a report, and fails if a part does not fit, two parts overlap, or a drawer does not slide, stop or stay captured.
Screw threads, the labels, the inside dividers and the jigs are not in it yet.

The screw and nut (`custom/printed_screw.py`): econ's printed M6 x 1 (0.3 mm of play on the diameter), written as closed STL surfaces by
numpy alone. That the pair turns freely is not proven until one is printed.

    PYTHONPATH=.:.. python3 -m shelving.printed_screw_selftest

## Emulated shelves and their real partners (`ShelvingEmulation`, `shelving_emulation_seed.py`)

A printed shelf in the shape of plywood, T-slot, V-slot, slotted angle, strut, folded plywood or square tube proves the shapes, not the
material. Each row therefore owes a partner designed, simulated AND built in the material it emulates (Dustin 2026-12-30);
`custom/emulations.owed(row)` says what is missing and which tools or rules are not held yet. All seven owe all three.

`custom/printed_unit_marks.py` names the surfaces of the unit that may carry text, pictures and patterns (drawer front, top) for
`mathshapes.custom.surface_relief`.

`FRAMED` + `FRONT` in `printed_unit.py`: a shelf of three by two drawers with framed fronts, modelled after an old box but no copy of it (sizes chosen): framed front plates with a bar
pull that slide sideways onto a rail on each drawer. Side grips for hoisting (`grip_long`, `grip_high`, `grip_strap`) cost the depth above their lower edge.

`FRONTS` holds the two handles tried on those plates, 'full bar' and 'slim bar'. A drawer that shall come out has `stop='none'`: it leaves by the front.

`printed_unit_marks.front_of(holds, ...)` makes a drawer front from what the drawer holds: a view of the real part, its name and its label code. Change what it
holds and the front changes. The view comes from the module `ornament` (part_grey). `python3 -m shelving.printed_unit_marks_selftest`

`printed_unit_build.steps()` is the plan by which a robot builds the unit, standing on its face so that nothing is turned over until the end;
`custom/freecad/printed_unit_steps.py` moves the solids along it and finds collisions. `python3 -m shelving.printed_unit_build_selftest`

`printed_unit_kit.py`: the kit between making and assembling (Dustin 2026-12-30, two orchestrators): what it holds, how each part stands in it, the print plates and the
bins, drawn by `custom/freecad/printed_unit_bins.py` from `solids()`; the containment they slide into is not drawn yet. `python3 -m shelving.printed_unit_kit_selftest`

`plywood_drawer.py`: the same drawer folded from one flat piece of thin plywood with glued V-folds, printed runners glued on (Dustin 2026-12-30). No strength of a V-fold is held;
`demands()` says what a test has to reach. `python3 -m shelving.plywood_drawer_selftest`
