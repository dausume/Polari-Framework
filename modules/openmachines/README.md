# Open machine designs (`openmachines`)

OPTIONAL rows for mech's manufacturing feasibility (arc **ose**, slice **ose-1**; suite
`AI-Notes/plans/OSE_MACHINES_SURVEY.md`). Open machine designs that pass the source licence rule (commercial use and
derivatives allowed), as rows of mech's `ManufacturingCapability` and `ManufacturingLimit` classes, referenced by name
(`pkg.mod:Class`, the same pattern as `shopprofiles`). The module owns no classes and imports nothing from mech.
Removing it breaks nothing.

**Kind:** polari-app (sample data) · **agent tier:** member · **requires:** mech

## What it seeds (`openmachines_seed.py`, `OPENMACHINES_SEED_PAIRS`)

**ManufacturingCapability (19).** `is_prior` is set on every capability. Each one's notes give the source page, the
date read (2026-12-11), the status as the page states it, and the licence.

- **Open Source Ecology** (CC BY-SA 4.0):
  - Induction Furnace (research).
  - Welder-driven arc furnace (research).
  - **Aluminum Extractor** (see the warning below).
  - Press Forge and Rod and Wire Mill (research).
  - CEB Press v17.08 (product release).
  - Ironworker.
  - D3D CNC Circuit Mill.
  - CNC Torch Table (rebooting).
  - Four D3D printers.
- **Precious Plastic** (CC BY-SA 4.0): Sheetpress Pro, Extrusion Pro and Basic, Injection Basic.
- **Farm Hack** (CC BY 4.0): BioBeast hydraulic briquetter, and the hop oast / tray drier.

**ManufacturingLimit (37).**
- 36 are cited. Each limit's source is `URL (read 2026-12-11): quote`.
- One is derived: the BioBeast press force, π·2.5²·3000 psi = 262.0 kN (26.7 tf), with the arithmetic in its notes.
- Figures keep the units the page prints.
- D3D bed sizes are `bed_x` / `bed_y`, never `build_*`, because a bed is not a print envelope.
- Machines whose pages state no numbers have **no limits**, so mech-capability-coverage names them as gaps. They are
  the arc furnace, Press Forge, Rod and Wire Mill, Ironworker (its force figures conflict) and Torch Table.

## Aluminum Extractor: taken in with a warning (D-ose-3)

Dustin ruled on 2026-12-11 (relayed by econ-core): take it for now, flagged as **not an ideal solution, and it
carries risks**. Its byproducts **fail byproduct closure** (D-mfr-9):
- **Hydrogen fluoride and fluoride.** ATSDR: "Fluorine cannot be destroyed in the environment; it can only change
  its form", and fluorides "accumulate in plants and animals".
- **PFCs (CF₄ / C₂F₆), inferred** from the Hall-type carbon-electrode cell. EPA gives CF₄ "a lifetime of 50,000 years".

The capability's label and notes, and each of its limits, carry the warning. No emission tolerance is seeded. When
econ's mfr-4 lands, its process row carries "fails closure: accepted with warning".

## Not yet

- **ose-2:** EngineeredItem rows for the machines.
- **ose-3:** links to econ's mfr-4 `RefinementImplementation`, for the furnaces and the extractor.
- The survey §5 reads:
  - the CEB cylinder bore (for its force);
  - Power Cube v15.6;
  - the other OSE repos.

## Selftest

```
pol modules selftest openmachines                                       # in the running backend
PYTHONPATH=.:modules python3 -m openmachines.openmachines_selftest      # on the host, from polari-framework/
```

The selftest checks:
- that every row matches mech's class signatures and vocabularies;
- sources and licences;
- that research machines with no numbers have no limits;
- the extractor warning;
- the BioBeast force, by hand;
- that no bed is recorded as an envelope;
- that the module imports nothing from mech.

Conformance: `pol modules conform openmachines`
