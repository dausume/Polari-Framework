# Motors (`motors`)

Electric motors Section C: the M0-M3 ladder of buildable samples (Lavet clock stepper -> reluctance -> ferrite-PM -> dual-stator axial flux), clock control-case sim, torque curves, torque_parity (MAGNETIC_MATERIALS_PLAN.md).

**Kind:** polari-app · **agent tier:** member · **requires:** composition, magnetics

## Objects

`ClockScaleDefinition`, `ClockSceneLayerDefinition`, `ClockViewDefinition`, `CrucibleHoistRequirement`, `MotorControllerProfile`, `MotorDesignDefinition`, `MotorGoalSpec`, `MotorPartDefinition`, `MotorVerificationRun`, `MotorsAPI`, `PhaseBindingDefinition`, `PrinterAxisRequirement`

## Layout (the Standardized Polari App — see modules/README.md for what each entry means)

- **objects** — `objects/clock_scene/ClockSceneLayerDefinition.py`, `objects/clock_scene/_shared.py`, `objects/clock_views/ClockViewDefinition.py`, `objects/clock_views/_shared.py`, `objects/m1_positioning/PrinterAxisRequirement.py`, `objects/m1_positioning/_shared.py`, `objects/m2_lift/CrucibleHoistRequirement.py`, `objects/m2_lift/_shared.py`, `objects/motor/MotorDesignDefinition.py`, `objects/motor/MotorVerificationRun.py`, `objects/motor/_shared.py`, `objects/motor_drive/MotorControllerProfile.py`, … (7 more)
- **basis** — `clock_scene_basis.py`, `clock_views_basis.py`, `m1_positioning_basis.py`, `m2_lift_basis.py`, `motor_basis.py`, `motor_drive_basis.py`, `motor_parts_basis.py`, `scale_goals_basis.py`
- **api** — `motor_api.py`
- **seed** — `clock_assembly_seed.py`, `m1_composition_seed.py`, `m1_product_seed.py`, `m1_relations_seed.py`, `m1_scene_seed.py`, `m1_views_seed.py`, `m2_composition_seed.py`, `m2_product_seed.py`, `m2_scene_seed.py`, `m2_views_seed.py`, `motor_shapes_seed.py`, `physics_equations_seed.py`, … (1 more)
- **page** — `motors_page.py`
- **custom** — `custom/bench_campaign.py`, `custom/clock_product.py`, `custom/composition_splice.py`, `custom/contact_wear.py`, `custom/distributed_traction.py`, `custom/inductance.py`, `custom/lifecycle_cost.py`, `custom/local_route.py`, `custom/m1_sequencing.py`, `custom/m2_rotation.py`, `custom/materials_audit.py`, `custom/motor_designer.py`, … (9 more)
- **selftests** — `m1_selftest.py`, `m2_selftest.py`, `motors_selftest.py`

`polari-app.json` is the manifest the core reads; `objects/` holds one class per file; `custom/` holds code that fits no concept file.

## Axial-flux model motors (arc axf, axf-2)

Open Source Ecology style coreless axial-flux motors: a stator of printed plates holding air-core coils between
two rotors of disc magnets (topology `axial-dual-rotor-coreless`). `custom/axial_flux.py` computes a motor card
from a `MotorDesignDefinition` and writes it as a `MotorModelEntry` (D-axf-6: model cards never go in the
datasheet-only `MotorCatalogEntry`). Every closed-form step is an equation row in `custom/axf_equations.py`.

- **Field:** each magnet is an ideal solenoid integrated as current loops (complete elliptic integrals). Iron back
  discs are handled by images. Every run checks the engine against the closed-form on-axis row.
- **Linkage and torque:** coil flux linkage over one pole pair → fundamental ψ₁ → k = p ψ₁.
- **Winding:** turns from fill or wire length, R hot and cold, L by Wheeler.
- **Rating:** copper loss = h A ΔT, up to the body material's limit.
- **Curve:** voltage-limited torque–speed curve, with copper-only efficiency (an upper bound).
- **Checks:** back-iron saturation, and the pull between the rotors.
- **Saturating back iron:** the card falls back to the no-iron lower bound and reports the ideal-iron upper bound.

**Seeded designs:**

| Design | Source |
|---|---|
| `axf-v1909-n50-2ph` | Michel Dhoore's v1909 geometry; two phases, one per stator plate |
| `axf-v1909-iron3-2ph` | The same with 3.2 mm rotor discs |
| `axf-r4to3-n32-3ph` | Our design at Randazzo's 4:3 magnet-to-coil ratio |

Sources and licences are in `axial_flux_seed.py`.

**Analyses:**
- `motors-axf-pm-card` (one design)
- `motors-axf-pm-cards` (every design)

Drive sizing (`mas-drive-size`) uses model cards only when they are named or `include_models='yes'` is set. Their
options are never better than `unknown`.

## Pages

- `motors.motors_page:SEED_MOTOR_PAGE_DISPLAYS`

## Selftest

```
pol modules selftest motors        # in the running backend
PYTHONPATH=.:modules python3 -m motors.m1_selftest   # on the host, from polari-framework/
```

Conformance: `pol modules conform motors`

<!-- generated from polari-app.json by `pol modules manifests readme`; edit freely — the generator never overwrites a README without this marker -->
