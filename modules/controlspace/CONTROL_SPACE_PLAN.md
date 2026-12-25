# Control Space: plan (cs)

Asked by Dustin, 2026-12-24: "we should design a control-space system if we do not already have that. Like PID
Controller Space similar to how we have made other no-code design spaces. Then we can use those PID Control Space
designs alongside our currently existing electronics and mechanical benches. And those Control Spaces can be part of
how we feed our agents the way to act and determine what their control inputs should be, their control inputs should
be state-objects that go directly to firmware and be formatted like all other objects we format to go to firmware
currently, assuming standard polari firmware design and approaches."

## What existed (surveyed 2026-12-24)

- **No generic control space.** `motors` has a PI speed loop and hysteresis current chopping inside two offline
  simulations (`axf_srm_transient`, `srm_drive_sim`), plus `ControlAlgorithmDefinition` / `MotorControllerProfile`
  rows that NAME an algorithm (foc-voltage, step-dir-chopper). No PID class, no block diagram, no step-response
  analysis, no setpoint or motor-command state object.
- **The no-code pattern to follow**: `hwdigital` (a `LogicBlockDesign` row and its `LogicBlockNode` rows with
  kind / params_json / inputs_json, a shared validator, a compiler registered as a `GraphCompilerDefinition`).
- **The firmware pattern to follow**: a state object is a plain row, the same object down and up (`SimRigState`,
  `LightStateV2` with command_id / last_command_id / last_command_result / boot_session), exposed by a
  `GrpcExposure`, with a generated protobuf contract and a generated C packets header (`c_twin.render_c_header`),
  a pinned contract JSON, and a firmware app that matches `msg_type` and the presence mask.
- **The benches**: electronics is `board`'s `Bench` / `BenchSolution` / `attempt()` storing a `SolveRun`; mechanical
  is `mech`'s `MechBenchDesign` with analyses seeded as AnalysisDefinition / SolutionDefinition rows.

## What a control design is

A block diagram evaluated once per control period, in dependency order. The loop closes outside the diagram,
through the plant (a drive, a MuJoCo joint, a bench rig), so the diagram has no cycles.

| Kind | Does | Parameters (all required: no default gains) |
|---|---|---|
| setpoint | input: the commanded value | lo, hi (optional limits), unit |
| measurement | input: a telemetry value | unit |
| feedforward | input: a computed value added without feedback (the twin's predicted torque) | unit |
| sum | signed sum of its inputs | signs |
| gain | k x input | k |
| pid | u = kp e + ki I + kd D; integral held while saturated in the error's direction (anti-windup) | kp, ki, kd, out_min, out_max; n (derivative filter) optional |
| limit, rate_limit, lowpass, deadband | the usual | lo/hi; per_s; tau_s; width |
| output | the value sent to an actuator | actuator, unit |

`Controller` is the **reference evaluator**: firmware generated from the same design, and the twin, must give the
same outputs for the same inputs. That comparison is the test of both.

## The control input is a state object

`ControlLoopState` (field map in `control_state.FIELDS`), one class, down and up, as `LightStateV2`:
- **down (command)**: `setpoint`, `enable`, `command_id`. Only command fields are sent; the wire's presence mask
  carries which.
- **up (telemetry)**: `measurement`, `output`, `error`, `saturated`, `status`, `seq`, `boot_session`,
  `last_command_id`, `last_command_result` (applied / rejected-invalid / rejected-busy), `design`, `design_rev`.
- A command counts as done only when a report names its number from the same board start.
- **Gains are not in the state object.** They belong to the design the firmware was built from, so a command cannot
  silently retune a loop. A setpoint outside the design's limits is refused at the board.
- A missing or non-finite measurement puts the loop in fault with output 0: it never runs on a guessed value.

**For agents:** a device agent does not emit raw torques. It emits `ControlLoopState` commands (setpoints) for the
loops of its device; the control design turns each into the actuator value at the control period. The orchestrator's
skill commands sit above that. In `ao_composite` terms, `actuation` is a set of these state objects, and the shield
checks them before they are sent.

## Slices

| Slice | Content | Check |
|---|---|---|
| cs-1 | Node kinds, validator, reference evaluator, plants (first order, mass-damper), closed-loop runs and step metrics; the `ControlLoopState` field map and reference board semantics. **Built** (pure code; designs read as rows from a manager) | `controlspace_selftest` 33/33 host; `control_mujoco_selftest` 11/11 in a capped container (a design, commanded by a state object, holds a MuJoCo arm at its hand-computed torque, through the two-world bridge) |
| cs-1b | The fixed-point translation layer (`control_wire`): formats from declared ranges, float to count and back, refusals, accuracy against a stated need. **Built** | `controlspace_selftest` 47/47 host (every count of a 16-bit format round-trips; a loop run through the boundary settles within one count of the float run) |
| cs-2 | Row classes `ControlDesign`, `ControlNode`, `ControlLoopState`; seeds; module registration (feature_imports, module_loading, polari-modules.json, app_taxonomy); `GrpcExposure` and the pinned contract for `ControlLoopState` | `pol modules conform controlspace`; the contract generated by proto_gen / c_twin |
| cs-3 | Compiler (a `GraphCompilerDefinition`): a design to a C step function and the firmware app that applies commands and reports, matching the reference evaluator bit for bit on recorded inputs | reference against generated C in simavr / the host build |
| cs-4 | Benches: a control design as the thing under test on the electronics bench (`BenchSolution`) and beside a mechanical bench design; step-response analyses seeded as AnalysisDefinition / SolutionDefinition; runs stored | a bench attempt with a loop |
| cs-5 | Tuning: gains searched against a plant or a MuJoCo world by the step metrics, every candidate kept; the motors module's speed and current loops re-expressed as designs | the SRM PI loop reproduced |
| cs-6 | Cascades (position over velocity over current), multi-loop devices, gain schedules | – |

## Decided (Dustin 2026-12-25)

- **Fixed point in firmware is fine, with a translation layer at the boundary**: "fixed point can be fine we just
  need to ensure accuracy and that it gets relayed properly, the translation layer should translate it from floating
  to fixed point and then back to floating point at the boundary". Built as `custom/control_wire.py` (cs-1b):
  count = round-half-away(value / lsb); lsb derived from the range the design declares; out of range refused, never
  clipped; one trip moves a value at most half a count; a relayed value translates to the same count again.
- **SI units everywhere**: above the boundary every value is a float in its SI unit; the count size is stated in
  that unit.

## Open decisions (Dustin)

- **Whether the PID numbers (kp, ki, kd) can be changed on a running board**: today they are compiled into the
  firmware from the design, so changing one means building and flashing again. The alternative is a second,
  numbered "tuning" command that changes them live. (Asked 2026-12-24 as "gains changing"; re-explained.)
- **16 or 32 bits per value** on a given board, and the resolution each loop NEEDS (found on the bench, cs-4/cs-5:
  `control_wire.meets` answers unknown until a need is stated).
