# plant_composites (arc bpc)

Binderless plant-fibre boards: the data and checks for pressing panels from plant feedstocks without synthetic glue.

- Plan and rulings: suite `AI-Notes/plans/BINDERLESS_PLANT_COMPOSITES_PLAN.md` (D-bpc-1..8).
- Evidence: `BINDERLESS_PLANT_COMPOSITES_RESEARCH.md` and `BINDERLESS_PROCESS_RULES_EVIDENCE.md`.

## Rows (bpc-1)

| class | what |
|---|---|
| PlantCompositeFeedstock | species + part, role, binderless evidence, setpoint family; rice straw / husk excluded with the reason (D-bpc-7) |
| PlantCompositeBenchmark | a published board result with conditions, properties, source, year and evidence label |
| PlantCompositeProcessLimit | press process limits: 220 C setpoint, 235 C abort, 250 C exception, straw 200-210 C, time cap (open), no hot stacking, fume chain, citric-acid glue |
| PlantCompositeByproduct | the D-bpc-8 closure table: treatment, fate if leaked, verdict, the limits that prevent it |
| PlantCompositeLevel | capability levels L0-L6 with the research verdict and the gate to pass |
| PlantCompositeLayup / Ply | a formulation (plan §9 digital definition) and its plies |
| PlantCompositePressRun | one logged press cycle; qualification is derived, never stored |

Test methods (EN 310, 319, 317, 312, 314-2, ISO 16985, ASTM D1037) are seeded as material_standards
`MaterialUseStandard` / `MaterialUseStandardEdition` rows. EN 312 thresholds are unread, so no requirements are seeded.

## Read-only analyses (solutions `bpc-run-*`)

`bpc-press-force`, `bpc-press-run-check`, `bpc-layup-check`, `bpc-feedstock-rank`, `bpc-benchmark-limits`,
`bpc-coupon-plan`, `bpc-factorial`.

An open limit (no value yet) makes its check `unknown`, never `passes`, so no run qualifies until the per-recipe
time-at-temperature cap is set.

## Not yet

- mfr-4 `RefinementProcess` rows for the hot press and steam pretreatment.
- Test-result rows and laminate (CLT) property estimates.
- Moisture model, cohesive-zone interface, Bayesian campaign.

Selftest: `PYTHONPATH=.:modules python3 -m plant_composites.plant_composites_selftest`
