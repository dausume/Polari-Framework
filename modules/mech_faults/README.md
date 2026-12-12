# mech_faults: mechanical fault derivation (arc mfd)

Dustin, 2026-12-11: "deriving from mechanical schematics what potential faults exist and under what conditions they
would occur, so we can determine ways to automatically implement fault detection and prevention and schematic
revision". The plan is suite `AI-Notes/plans/MECH_FAULT_DERIVATION_PLAN.md`, with rulings D-mfd-1..5.

## Rows

- **`MechFaultRule`**: one way a schematic can fail, stored as data. A rule names:
  - the subject kind it applies to (`drivetrain`, `network-sim`, `network-element` of named kinds, `guard`,
    `load-path`);
  - a detector, which wraps an existing analysis;
  - the failure mode it raises (composition `FailureModeDefinition`; system faults are `fm-mech-*` rows with locus
    `element`, per D-mfd-2);
  - the operating variable and unit;
  - the observable on a running machine and the sensing channels that can see it;
  - the firmwarefaults techniques it leans on, the guard kinds that contain it, the revision kinds that remove it, and
    its consequence class.

  A new rule over an existing detector needs no code.
- **`MechFaultDerivation`**: one run. Each run is a new row and is never overwritten, so a revised schematic's run sits
  beside the original's.
- **`MechFaultCandidate`**: one rule applied to one subject. It records the condition (a threshold in the operating
  variable), the stated duty, the margin (threshold / duty), the status, the consequence, the rank and the gaps.
- **`MechFaultScore`**: FMEA severity, occurrence and detection scores that a person states for the RPN view (D-mfd-3).
  No score is ever derived.

## Analyses (read-only checks underneath; derive writes rows)

| analysis | does |
|---|---|
| `mfd-derive` | one network and / or one machine's guards: candidates ranked by status, consequence, margin |
| `mfd-derive-all` | every network and every guarded machine |
| `mfd-rank` | a run's candidates; `view=rpn` uses stated scores only |

## Status words

| status | meaning at the stated duty |
|---|---|
| `occurs` | the condition is met |
| `near` | the condition is inside the design margin but not yet met |
| `clear` | the condition is beyond the margin |
| `unknown` | not evaluable; the gaps say why. This is never a pass. |

## Detectors (mfd-1)

Each detector calls an existing analysis and does not re-derive its physics:
- the drivetrain force / speed / back-drive check (`mech-axis-drivetrain-check`);
- the latest simulated move (lost steps, ringing);
- `mech-screw-axis-check` on screw elements (whirl, buckling, nut PV);
- `mpr-guard-check` / `mpr-path-check` on a machine's guards.

## Next

- mfd-2: detection and prevention as suggested guards, with the trip bands they would need.
- mfd-3: revision suggestions, with a before / after derivation.
- mfd-4: the binderless press family (hand and electric drives, coupon to large presses).
- mfd-5: fault injection in mns-sim.
