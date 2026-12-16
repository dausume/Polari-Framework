# Motor design campaigns and controller compatibility

Task 2026-12-15. The goal is to find **buildable** designs that can meet a workload **on a specific controller**,
not to rank ideal motor simulations. Every number produced here is SIMULATED or DERIVED unless a row says
`evidence: measured`. No hardware has been run.

## 1. Design campaigns (experiment_optimization + motors adapters)

The campaign rows are `ExperimentCampaign` / `ExperimentParameter` / `ExperimentTarget`
(`experiment_optimization/motor_campaign_seed.py`). They sit beside the binderless-press example, which keeps
working. Each parameter has a **role**:

- `design`: a choice the search makes;
- `condition`: workload or as-built corners. tight / nominal / loose are tolerance cases, not choices;
- `numeric`: solver settings.

The pipeline is `experiment_optimization/custom/design_space.py`:

1. A deterministic bounded generator builds the full product of the design levels. It refuses to run past
   `max_candidates`.
2. The adapter's **gates** run before any solve: geometry, mount/clearance, topology, sourcing, controller. A
   rejected design keeps its reasons as an `ExperimentCandidate` row.
3. **Screen** runs at each condition corner. The full product is used when there are ≤ 9 corners, otherwise
   nominal plus one-at-a-time extremes. The score is the worst corner.
4. **Promotion**: the leaders (positive score) and the near-limit cases (min margin 0..0.15) go to `refine`, the
   higher-fidelity stage. Seeds are kept as controls. Space filling (LHS) happens only inside feasible blocks.
5. BayBE (optional) recommends **only among feasible candidates**, and only from measurements of one evidence class.

| campaign | adapter | what varies | fixed |
|---|---|---|---|
| `exp:solenoid-latch-pilot` | `campaign_solenoid` | 2 geometries × plunger recipe × yoke recipe × short / long pulse | wire, process, 12 V, spring, class F, envelope |
| `exp:srm-6-4-pilot` | `campaign_srm` | radii 18–34 / 22.5–42.5 × tooth A / B × steel recipe | driver, load, bus, cooling, winding limit |
| `exp:pm-coreless-v1909`, `-r4to3` | `campaign_pm` | coil pack × rotor separation × back iron | casing, magnet grade, turns |
| `exp:pm-ferrite-m3` | `campaign_pm` | ferrite casing × rotor separation × back iron | separate block |
| `exp:cold-fit-grooved-vs-smooth` | none (measured only) | process | run sheet only |

Shared contracts:

- `motors/custom/winding_process.py`: a fit derives turns, layers, clearance, MLT, R and copper mass from the
  window and process. A requested turn count is checked against the fit, never allowed to override it.
- `motors/custom/material_recipe.py`: the part recipe covers grade, process state, lamination orientation, stack
  factor, B–H, resistivity and provenance. An unavailable recipe is not a local candidate. A proxy recipe is for
  screening only.

Run a campaign from the CLI (an in-memory manager built from the seed rows; writes JSON + markdown):

```
PYTHONPATH=.:modules:polariApiServer python3 -m motors.custom.design_campaign_cli exp:srm-6-4-pilot --out <dir>
PYTHONPATH=.:modules:polariApiServer python3 -m motors.custom.design_campaign_cli cold-fit --out <dir>
```

Inside Polari, use the analysis `exo-design-campaign` or the solution `exo-run-design-campaign`. Runtimes: PM about
1 min, SRM and solenoid tens of minutes (FEM).

## 2. Controller / firmware / hardware registry

Each of these is a separate versioned row class in `motors/objects/motor_control/`, with seeds in
`motor_control_seed.py`:

- `MotorModelRevision`: what an engine exported (family, parameters, map domains, angle/phase conventions,
  calibration, fallbacks).
- `ControlAlgorithmDefinition`
- `FirmwareBuildProfile`: library at a pinned version, mode, capabilities per level.
- `BoardPinBinding`
- `PowerStageProfile`: voltage states, sensing, gate delay, independent trip.
- `ValidatedOperatingEnvelope`
- `ControllerCompatibilityRun`

`motors/custom/control_compat.py` assesses one combination and reports three results separately:

- **equation match**
- **board binding**: a valid pin assignment is not a timing pass.
- **timing / performance**: the budget is derived from the workload and the torque–angle sensitivity, never from a
  FEM timestep or a CPU clock.

The status is `compatible | derated | unverified | incompatible`, and every step down gives its reason.

Rulings recorded with this work:

- **D-mdc-1**: parameters carry a role; tolerance cases are conditions, not choices.
- **D-mdc-2**: BayBE sees feasible candidates only, and only one evidence class at a time.
- **D-mdc-3**: simulation alone never makes `compatible`. That needs a measured `ValidatedOperatingEnvelope`.
- **D-mdc-4**: SimpleFOC low-side sensing on split ADC units is refused. The docs call the same-ADC rule "a rule
  of thumb"; we refuse rather than guess.
- **D-mdc-5**: SimpleFOC facts are pinned to v2.4.0, as the docs and releases read on 2026-12-15. Re-read them
  before changing the pin.

The SRM timing replay is `motors/custom/srm_timing_replay.py` (analysis `motors-srm-timing-replay`). It runs:

1. an ideal baseline;
2. the sensitivity-derived angle tolerance;
3. one impairment at a time: encoder, PWM, delay, jitter, ADC. Angle events are tested apart from the current
   loop;
4. each seeded controller profile with all its numbers together;
5. speed/load coverage;
6. the reference policy, then an equal tuning budget per controller.

The drive model (`srm_drive_sim.py`) gates late chop orders with the commutation window, as hardware ANDing does.

## 3. Not verified

- **No external solver cross-check** of the campaign FEM: the axisym solenoid and the axial SRM use our own
  engines only.
- **No board timing measured.** Our firmware numbers (`polari-srm-fw` design-1 / design-1b) are design targets.
  The BeagleV-Fire fabric profile has unknown ADC and fabric timing, so it is not replayed and not claimed to pass.
- **No hardware built, flashed or run.** The cold-fit campaign has a run sheet and no measurements.
- SimpleFOC support facts come from its docs and release notes, not from a build.
