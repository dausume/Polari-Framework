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

The coreless PM campaigns (adapter `pm-3`) rank a saturating back iron on the card's 2-D saturating-FEM
correction (axf-3), not on the no-iron lower bound. The correction uses the frohlich MODEL B–H curve, and the limit
text says so. It is cached on the magnetic parameters only.

Open: for the 1 mm v1909 disc the two iron checks disagree.

- The flux-balance check (pole flux / disc section, width = magnet width) reports 5 T.
- The 2-D section FEM loses only 14 % of linkage.
- Until a 3-D or measured check exists, treat that design's torque as unresolved between the no-iron lower bound and
  the FEM value.

The coreless PM campaigns also rate the winding by its hot spot:

- Every design carries the `axf_thermal` conduction network: a printed PLA stator plate, a plain rim, natural
  convection, no fins and no fan.
- Every design carries the same potting choice as the SRM.
- Compared with the old lumped mean rating, the v1909 air-wound coil's allowed copper loss falls by 59 %.

SRM screen and refine (adapter `srm-4`) rate the winding by its **hot spot**, not its mean temperature (long-term
limits are hard):

- **Potting is a design choice** of the SRM campaign. It sets the material between the turns:
  - `air`: wound, rewindable;
  - `epoxy`: 832C-class epoxy, k 0.3;
  - `alumina-epoxy-31`: alumina-filled epoxy, k 0.98, pourable.
  - Potting changes the thermal model only, so the three options share one magnetic FEM map.
  - A potted coil can't be rewound. That is recorded as `serviceability`, not scored.

- **Hot spot** = the card's lumped surface h·A, which now carries copper plus the known steel loss, plus conduction
  from the coil centre.
  - The conduction path runs through the homogenised wire in air, the 0.5 mm PLA former wall and half the tooth
    height (formulas and cited k from `axf_thermal`).
  - Copper loss is taken at R(T_hot).
  - Slot faces and radiation are not credited.
- **Derating:** if the mean-rated chop current puts the hot spot above `t_winding_max_c`, refine lowers the chop
  current until the hot spot is at the limit, then judges torque there. Both currents are recorded
  (`hot_spot_derate`).
- **Steel loss:** tooth eddy loss comes from the simulated B(t). Tooth hysteresis is given in W only inside the
  grade's open fit domain.
  - Cut steel with no credited anneal counts ×2.
  - Outside the fit domain, or with no coefficients, the value is `None`, never 0, and the hot spot is then marked
    a LOWER bound.
  - Back-disc steel loss (adapter `srm-4`) is estimated by flux balance from the simulated tooth waveform.
    - The disc B is (tooth arc width / 2·disc thickness) × the tooth B.
    - Every disc section carries all three phases' pulses (eddy loss), with one major hysteresis loop per
      electrical period.
    - Minor loops and phase overlap during commutation are not added.

### Review items 7–10 (2026-12-15 review; wording not retained, scope INTERPRETED)

The original wording of these items was lost. The scope below is our reading of their one-line labels, recorded so
the owner can correct it.

- **7 "PM slices":** the axial PM linkage is averaged over each coil's thickness with 3 Gauss–Legendre planes, not
  taken on the midplane only. Done in `axial_flux.pm_card` (`checks.axial_slices`).
  - Stacked-plate 2-phase stators: each phase's coils are taken as centred in their half of the stator. This is a
    layout assumption.
  - Effect: linkage and torque constant rise by 9–11 % (v1909 ×1.112, r4to3 ×1.095, ferrite ×1.106).
- **8 "solenoid prototype":** `motors/custom/solenoid_prototype_sheet.py`, run as
  `design_campaign_cli solenoid-prototype --out <dir>`. It builds a sheet for one solenoid finalist.
  - The finalist chosen is the one with the shortest plunger eddy time constant, because its simulated seat time is
    the one to trust.
  - The sheet lists:
    - parts and their dimensions;
    - the winding (turns, layers, predicted R20);
    - the drive;
    - simulated predictions per corner;
    - acceptance tests, each with a prediction, a pass rule and EMPTY measured columns.
  - No build is scheduled.
  - First sheet: the insulated wire-bundle plunger, 1314 turns, R20 31.1 Ω.
  - It flags the solid pole: its eddy time constant is 17 ms against a 38 ms seat, so the seat time is optimistic
    even with the bundle plunger.
- **9 "NEMA adapter study":** `motors/custom/nema_study.py`, run as
  `design_campaign_cli nema-study --out <dir>`. It reads the campaign JSONs in that folder.
  - For each rotary finalist or promoted design it reports which NEMA face the case fits (the adapter class). The
    adapter plate itself is not designed.
  - It compares the design's worst-corner torque at its own top speed with the catalogue steppers of that frame.
    Catalogue torque is interpolated only inside each published datasheet curve, never extrapolated.
  - First result (simulated vs datasheet):
    - Every SRM and PM candidate fits a NEMA 34 face.
    - Each delivers 1–3 % of the weakest catalogue NEMA 34 stepper's torque at the same speed: SRM 0.011 N·m at
      3000 rpm against 0.74 N·m (one row has a curve there); v1909 0.028 N·m at 600 rpm against 0.94 N·m.
    - Torque per kg is 7–30× below the catalogue median.
    - The campaign loads (0.01–0.02 N·m) are small by design, but these machines are large for their torque.
  - After the wire-gauge rerun the SRM finalists (wide radii, 97 mm case) need a NEMA 42 face, and no NEMA 42
    catalogue row publishes a curve at 3000 rpm, so they are not compared (no extrapolation). The 86 mm
    baseline designs above still compare against NEMA 34.
- **10 "1.25× geometry":** `scale` is an SRM design parameter (1.0, 1.25; adapter srm-5). Radii and axial lengths
  scale; air gap, lamination gauge and case wall stay fixed; turns are re-fit (AWG 24 is still fixed by the experiment).
  Result (simulated, run exp:srm-6-4-pilot):
  - Wide radii at 1.25× give a 118 mm case and are rejected by the 100 mm envelope (rows kept).
  - Baseline radii at 1.25× fit 189 turns per coil (112 at 1.0×) in a 97 mm case. No 1.25× design carries
    0.010 N·m at every corner: best screen 0.0062 N·m (tooth A, mild steel).
  - The limit is voltage, not heat. At 3000 rpm the larger turn count makes current rise take 0.95–1.1 of the
    dwell at 21.6–24 V, so peak current falls to ~0.3 A and torque to 0.006–0.007 N·m. At 1500 rpm the same design
    gives 0.021–0.026 N·m at 25 °C and 40 °C with hot-spot headroom (1.0× drops to 0.008 N·m at 40 °C).
  - So 1.25× with AWG 24 at full fill trades the thermal limit for a voltage limit.
- **Wire gauge (follow-up to 10):** `wire_awg` is an SRM design parameter (24, 22; adapter srm-6); the winding
  re-fits the same window, so AWG 22 means fewer, thicker turns. Campaign cap raised to 128 so all 96 designs stay
  rows (an existing DB keeps its old cap: seeding is add-only). Result (simulated, 97 rows, 24 rejected by the
  envelope):
  - AWG 22 changes the answer. Finalists are now **wide radii, tooth A, M400, AWG 22 (91 turns)**, potted:
    refined worst corner 0.0196 N·m (alumina-epoxy-31 and epoxy alike) against the 0.010 N·m load; hot spot held
    at ≤ 50 °C by the derate; current rise ≤ 0.40 of the dwell at 3000 rpm / 21.6 V.
  - The previous finalists (baseline, AWG 24, ~0.011 N·m) remain rows, now outranked.
  - Air-wound designs now carry the load at screen: wide / A / M400 / AWG 22 at +0.25 margin, baseline 1.25× / A /
    AWG 22 at +0.02–0.06. None was refined (promotion budget), so that is screen-level only.
  - 1.25× baseline with AWG 22 (112 turns) passes (screen 0.0166–0.0176 N·m) but below the 1.0× wide AWG 22
    designs; every 1.25× AWG 24 row still fails (best margin −0.38).
  - Timing replay (analysis `motors-srm-timing-replay`, which now takes `scale` and `wire_awg`) of the
    alumina-epoxy finalist at 3000 rpm, 0.010 N·m: both MCU design targets meet the load (0.024 N·m at 25 °C,
    chop 1.85 A; 0.020 N·m at 40 °C, chop derated to 1.07 A, hot spot ≤ 49.98 °C), no limit misses or trips.
    Status stays `unverified` (simulation only, D-mdc-3). The angle tolerance tightens to 0.72° at 25 °C (1.29°
    at 40 °C) from 1.9° on the old finalist; still above the encoder's 0.088° step.

### Torque-speed curve and operating envelope (SRM, simulated)

- `motors/custom/srm_torque_speed.py` (`design_campaign_cli torque-speed --out <dir> [--design JSON]`): continuous
  torque at 250–6000 rpm, three conditions (24 V / 25 °C, 24 V / 40 °C, 21.6 V / 40 °C), each point the campaign's
  refine evaluation (FEM map, drive in time, steel loss, hot-spot derate, eddy edge). Catalogue NEMA curves of the
  adapter frame and NEMA 34 alongside, interpolated only inside published ranges.
- Direct comparison at the same rpm (2026-12-17): `design_campaign_cli torque-compare --out <dir> --rpm 600[,1000]
  [--frames 23,34,42]` lists this design's simulated continuous torque next to the datasheet torque of every
  catalogue motor of those NEMA frames at that rpm ("-" outside a published curve). At 600 rpm the finalist gives
  0.062 N·m (25 °C) / 0.025 (40 °C); catalogue NEMA 23: 0.45–1.17, NEMA 34: 0.94–3.25, NEMA 42: 0.65–10.8.
  Screening only (not a designed motor): the same geometry with the winding limit at 100 °C instead of 50 °C
  (PLA former conduction kept, so understated for a better-conducting former) gives 0.154 (25 °C) / 0.126 (40 °C)
  at 600 rpm. Dustin 2026-12-17: PLA / 50 °C is the extreme-budget family; a non-PLA family aims at ~100 °C.
- `motors/custom/srm_operating_envelope.py` (`design_campaign_cli operating-envelope --out <dir> [--ambient C]`):
  ways to RUN one design for more torque or speed, each tagged by cost: commutation advance 0/4/8/12° × turn-off
  −3/0/+3° (firmware), duty 100/50/25 % at the cycle-averaged loss bound (firmware), supply 24/36/48 V
  (hardware: bus + driver). Currents capped so the chop band stays inside the solved map; zeros carry their
  reason. "Best angles" is chosen on continuous torque; "angles searched per duty" (2026-12-17) reruns the whole
  angle grid at each duty's current and rates the reference, the continuous-best and the top 3 by torque, so it
  is never below "best angles". Duty points now take their steel loss from the waveform at the duty current
  (before: scaled by i² from the continuous point), so some duty numbers moved against the first run.
- `motors/custom/srm_winding_thermal.py` (2026-12-17): the winding's thermal TIME behaviour, a two-node lumped
  network (winding hot spot → stator steel → ambient) whose steady state is the campaign's hot-spot formula.
  Heat capacities are cited (copper, steel: Wikipedia table, CC BY-SA; epoxy: the 832C datasheet already in the
  material rows); anything without a cited value is not counted (alumina-filled epoxy, rotor, formers, case),
  which shortens every time. Each duty point of the searched angles carries: the longest single burst from a
  motor soaked at ambient, the longest on-period that can repeat for ever at that current, and the current and
  torque that hold the periodic PEAK hot spot at 50 °C for 10 / 60 / 600 s on-periods.
- Result for the wide / A / M400 / AWG 22 finalist (simulated, N·m):
  - The 50 °C winding limit dominates: continuous torque at 500–1000 rpm is 0.061 at 25 °C ambient but 0.024 at
    40 °C. A former rated hotter than PLA would be the largest single gain (a design change, not tested).
  - Firmware-only commutation advance (8° earlier above ~3000 rpm) lifts the 24 V top speed at the 0.010 N·m load
    from 4000 rpm to ≥ 5500 rpm (the sampled maximum; the eddy-model edge is ~5770 rpm, so the true top speed is
    not resolved), and at 25 °C raises 3000 rpm torque from 0.024 to 0.045.
  - Duty: 50 % roughly doubles low-speed torque; at 25 °C both 50 % and 25 % hit the map edge (0.092), so more
    current is not modelled rather than not possible.
  - 36 / 48 V only matter above ~2500 rpm or under duty (40 °C, 25 % duty, 3000 rpm: 0.024 at 24 V, 0.073 at
    48 V). At continuous rating and 40 °C they add little: heat is the limit.
- Angles searched per duty and on-time limits (2026-12-17; same finalist, alumina-epoxy potting, simulated,
  N·m; the cycle-averaged bound unless an on-period is stated):
  - Searching the angles per duty matters most where the phase is voltage-limited. At 40 °C, 24 V, 25 % duty:
    0.051 → 0.080 at 2000 rpm and 0.024 → 0.063 at 3000 rpm (8° advance, turn-off +3°); 50 % duty at 3000 rpm
    0.024 → 0.038. A later turn-off (+3°) also lifts low-speed duty torque about 10 % (0.092 → 0.104 at
    500 rpm, 25 %). Above 4000 rpm at 24 V the search adds almost nothing: the bus voltage is the limit.
  - With searched angles 36 / 48 V pay off more under duty: 40 °C, 25 %, 5000 rpm: 0.025 at 24 V, 0.056 at
    36 V, 0.064 at 48 V.
  - Time constants: about 32 s (winding to steel) and about 27 min (stator to air), with the alumina-epoxy
    potting's heat capacity not counted (no cited value; epoxy 832C adds about 46 J/K and gives 56 s / 30 min).
  - At 40 °C a duty point rated at the averaged bound only holds for short on-periods (longest repeatable
    on-period mostly 1–15 s). Rated for a stated on-period instead, 500 rpm, 24 V: 50 % duty gives 0.051 for
    10 s on, 0.048 for 60 s, 0.041 for 600 s (continuous: 0.024); 25 % duty gives 0.099 / 0.085 / 0.059.
    One burst from an ambient-soaked motor lasts about 18 min at the 50 % point and about 6 min at the 25 % point.
  - At 25 °C most duty points sit at the map edge / driver cap (chop 2.27 A), not at the thermal bound, so the
    25 % points can repeat on-periods of roughly 6–17 min and 50 % points lose about 13–25 % at 600 s on. At 24 V
    from 4000 rpm up the capped current is sustainable continuously (no on-time limit): voltage, not heat,
    limits there.
  - Limits of these numbers: lumped model, natural convection, no measured thermal data; on-periods are rated
    at one speed (no speed profile within the on-period); starting current is not treated separately.
- Earlier first-pass envelope (speeds to 8000, duty cap at the bare map edge) zeroed 25 % duty at low speed because
  the chop band left the map; fixed (cap = map edge / 1.06), kept in the scratch outputs only.

### Motor families (constraint sets, 2026-12-17)

Dustin 2026-12-17: designed motors are grouped into constraint-defined families (`MotorFamilyDefinition` rows,
`motors/custom/motor_families.py`). A campaign names its family in `fixed_json`; the family sets the hard winding
limit and gates the coil-stack materials (adapter `srm-7`, new design choice `former`).

- `mfam-mpsrs`, MPSRS (Mostly Printed Switched Reluctance Motor Series): PLA formers and body, winding ≤ 50 °C.
  The extreme-budget family; it stays. The pilot `exp:srm-6-4-pilot` is this family's sweep.
- `mfam-hot-100`: no PLA, winding ≤ 100 °C. Sweep: `exp:srm-6-4-hot100` (same driver, load and cooling as the
  pilot).
- Each material has a cited limit per role: as a FORMER (where it softens or changes) and as a POTTING (the
  maker's service range). No cited limit = unknown = refused. Limits are never relaxed into a derate.
- Each family needs a primary route makeable from widely available materials (an open-make former and potting);
  commercial compounds are extras. Hot series primary route: geopolymer or aluminium 6061 former, unpotted.
  Refused at 100 °C: alumina-filled epoxy (cited resin Tg 87 °C), PLA. Commercial extras: 832C / 832HT potting.
- An aluminium former must be slit and lined; liner resistance and induced loss are not modelled, so those rows
  carry an "upper bound" limit note.
- Open item: no locally makeable wire enamel is cited for either family (class 105 covers a 100 °C winding).
- `design_campaign_cli torque-compare | torque-speed | operating-envelope` take `--family <name>`.

### Winding insulation: two routes (2026-12-17)

Dustin 2026-12-17: turns are kept apart in one of two physically different ways (`motors/custom/winding_insulation.py`,
design choice `insulation`; absent = the earlier nominal bought wire).

- Wire coat: a flexible enamel on the wire. The model takes only its add-on to the wire diameter (fewer turns) and
  gates its thermal class against the winding limit. The enamels are material rows (`mech/custom/material_enamels.py`,
  family tree `enamel-family > wire-enamel-family`), classes 105-240 °C, cited. Only the oleoresinous "plain enamel"
  (105 °C) is makeable from plant materials; its row carries an open, UNTESTED low-toxicity recipe (no drier, or
  iron resinate; ester gum or limed rosin) with breakdown voltage and life unknown.
- Spool-embedded: bare wire in a spool whose matrix (geopolymer, epoxy, sodium silicate) is the insulation, the
  former and the fill. Nothing is added to the wire; the turn spacing is bare wire + a 0.2 mm separation, an
  adjustable value that is NOT cited or tested. The matrix is judged as a structure: at 100 °C geopolymer passes,
  832HT epoxy (Tg 89 °C) is refused, sodium silicate is unknown (no cited conductivity or limit).

### Motor gangs and scaling (2026-12-17)

Dustin 2026-12-17: to reach commercial-size torque, study scaling one motor up AND ganging identical units, the
second as a peer-production strategy (many makers build one small unit to a standard; units are combined).

- `MotorGangDefinition` rows (`motors/custom/motor_gangs.py`; engineering name: tandem motor / multi-stack): the
  unit design, family, unit count, coupling, clocking, drive, driver current per unit, spacing, the unit-to-unit
  interface and the acceptance tests a built unit must pass. Seeds: 3 hot-series units x the standard gang counts 2 / 4 / 6 / 8 (`GANG_STANDARD_COUNTS`; other whole counts
  stay expressible).
  The interface dimensions and acceptance tolerances are NOT set yet.
- Modelled: SRM design choice `stack` (units touching on one shaft keep their rim and a 1/n share of the two end
  faces as cooling surface), driver current per unit, bus voltage. Not modelled, stated on every result: shaft and
  bearings, clocking error, unit-to-unit variation, spacers, shared drivers. A gang row outside the modelled case
  (staggered, spaced, belt- or gear-summed, shared driver) is refused, not approximated.
- `design_campaign_cli gang --gang <name> --out <dir> --rpm 600` evaluates a gang row beside catalogue motors;
  `--driver-amps` sets the driver current limit on torque-compare / torque-speed / operating-envelope.
- Scaling: `scale` now also takes 1.5 and 2.0 and `wire_awg` 18 and 20 (study values; the pilot sweeps are
  unchanged). The 3 A driver is a campaign constant, not a motor limit: scaled or ganged results state the driver
  current they assume.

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
- The SRM hot spot is a steady conduction estimate with an assumed stack (PLA former 0.5 mm; potting k from cited tables, the fill quality and voids unmeasured). Nothing has been
  measured with a thermocouple.
  - The mild-steel recipe has no open hysteresis coefficients, so its hot spot is a lower bound.
  - Back-disc steel loss is a flux-balance estimate, not a field solve of the disc.
