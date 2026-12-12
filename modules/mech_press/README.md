# mech_press: heated hydraulic panel presses (arc mfd, mfd-4)

This module is the binderless press test case for mechanical fault derivation. Plan: suite
`AI-Notes/plans/MECH_FAULT_DERIVATION_PLAN.md` §6. Dustin's ruling D-mfd-5, 2026-12-11: "both electric and by hand
solutions that can solve large press cases".

Sourced data is in suite `AI-Notes/plans/research_notes/hydraulic_hot_press_data.md`:
- datasheet figures are cited as facts;
- standards are only vendor restatements, labelled as such;
- no press design is copied. No open design exists for a 2–8 MPa board press, so this one is our own.

## Rows

- **`MechPressComponent`**: datasheet rows for bought parts:
  - hand pumps: Enerpac P142 / P392 / P802, Holmatro PA 18 H 2;
  - electric pumps: Enerpac ZE3–ZE6;
  - cylinders: Enerpac RC-256, RC-506, RR-1006;
  - insulation boards: Glastherm HT 250 M / HT 300, PROMATECT-MST.
- **`MechPressDesign`**: one press, either stated or generated. It covers:
  - the job: panel, pressure, temperature, hold;
  - the drive;
  - the frame: tie rods and crossheads;
  - the heat path: heaters, insulation board, cooling of the cylinder side;
  - safety practice: guidance, stop bars, degassing, opening.

## Analyses

| analysis | does |
|---|---|
| `mpress-check` | the checks of one design (see `custom/press_design.py`) |
| `mpress-family` | generates and checks one press per panel size × drive; `write=yes` stores the designs |

`mfd-derive press=<design>` (in mech_faults) turns every check into a fault candidate. Each candidate carries its
condition, its margin and a consequence class.

## Limits, knobs and gaps

- **Cited limits** (`_shared.LIMITS`):
  - hand force 200 N;
  - relief working ≤ set / 1.1;
  - gauge at ≤ 75 % of full scale;
  - hose burst 4:1;
  - oil and equipment ≤ 65 °C;
  - trapped oil 17 bar/K (a rigid bound);
  - crosshead deflection 0.15 mm/m;
  - degassing ≥ 30 s and opening ≥ 5 s;
  - steam reference panel 56 cm.
- **Knobs**, stated and not sourced: 150 hand strokes per cycle; tie rods at yield / 1.5.
- **Named gaps**, which read unknown:
  - threaded-rod fatigue category;
  - electric pump duty cycle;
  - hot strength of calcium silicate;
  - guide moment capacity;
  - cylinder-side temperature under cooling;
  - degassing time for panels above 56 cm.
