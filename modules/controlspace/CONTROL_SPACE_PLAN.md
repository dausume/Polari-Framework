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
| cs-2 | Row classes `ControlDesign`, `ControlNode`, `ControlLoopState`; module registration (feature_imports, module_loading, polari-modules.json, app_taxonomy, the seed-pair line in polariServer); no seeded rows (a seeded design would carry gains with no source). The wire contract is NOT written here: the standing automation derives it from the class (checked with its own rules: 15 fields, the four values `double`, host and AVR codecs render). **Built** | `controlspace_rows_selftest` 13/13 host; `manifests.conform('controlspace')` ok; appstore 91/91, module_requirements 14/14, app_taxonomy 9/9, module_registry 10/10, module_dependencies 14/14 |
| cs-3b | The simulated device (`control_device`): a loop behind the SAME frame bytes a real board speaks, using the framework's reference codec and a spec built from the class; `Shuttle` puts one device in the simReal world and one in the twin, sends the same command bytes to both, and the two-world bridge compares the twin's predicted report with the real one (`ao_bridge.tick` gained `twin_ctrl`). **Built.** NOT yet: a running server or isle bridge attached to the device's byte link (needs a boot; pushes and deployments are held), and `EnumMapping` rows for the two word fields (the enums are passed in code) | `control_device_selftest` 17/17 host (frames equal the direct loop bit for bit; noise, bad CRC, split and truncated frames; restart); `control_device_mujoco_selftest` 11/11 in a capped container (a 40 % heavier real payload: both hold position, the real report reads 2.033 N m against 1.491 predicted, a force_mismatch event) |
| cs-3a | Fixed-point compiler (`control_fixed`): a design at a STATED number of fraction bits becomes an integer program (32-bit counts of the SI value, coefficients with derived shifts, 64-bit products, saturation with an overflow flag) and the C that does the same sums (`<name>_ctl.h`: integers only, C99). `FixedController` is the integer model. **Built**, and built for the ATmega328P in the board engines image and run on simavr | `control_compile_selftest` 18/18 host: the C, built with `-Wall -Wextra -Werror -pedantic`, equals the integer model bit for bit on 2403 periods of each of three designs (every node kind; saturation and overflow reached); fixed against float MEASURED (PI at 16 bits: plant within 0.52 counts, output within 4.96); `control_avr_selftest` 6/6 in a capped, network-less `prf-board-engines:trixie` container: all 400 periods of three programs equal the integer model bit for bit on the simulated chip; measured there: a PID period 2016 to 2960 CPU cycles (0.13 to 0.18 ms at 16 MHz), every node kind 3880 to 5552 cycles (0.35 ms worst); whole test program 3.4 to 5.6 kB of flash without its test vectors, 19 to 29 B of static RAM |
| cs-3c | The firmware (`control_firmware.project`): a generated project of plain C for the ATmega328P: the STANDING codec header (c_twin, target avr, wire v2) from the class, the design's step function, the 4-byte-float to count edge (integers only), and an app that applies commands by number, runs the loop once a period and reports every `report_every` periods. `control_device.FixedDevice` is its model. **Built.** NOT yet: (1) bound to a real sensor and drive: `ctl_hw_read` / `ctl_hw_write` are left undefined so a build without a binding does not link (cs-4); (2) a variant of `pol board gen`: the app has its own few lines of USART and tick, the board module is untouched; (3) flashed to a real board | `control_firmware_avr_selftest` 13/13 in a capped, network-less `prf-board-engines:trixie` container: built with the board module's flags, run on `polari-avr-twin` with 10 command frames injected at fixed cycles, a missing measurement and a reset; all 31 report frames equal the model byte for byte. Measured: flash 10132 B of 32256, static RAM 1269 B of 2048. Host: `control_device_selftest` 19/19, `control_compile_selftest` 20/20 (the edge conversions against an independent Python reading on 36 000+ cases) |
| cs-3d | The compiler on the core's graph-compiler seam: `control_compile_seed.compile_control_design`, seeded as the `GraphCompilerDefinition` row `controlspace-loop`; `ControlDesign.frac_bits` and `.report_every` (no defaults). **Built.** NOT yet: an API class and endpoints (the no-code screen's doors) | `controlspace_rows_selftest` 18/18 |
| cs-3e | The shuttle runs the FIRMWARE's model (`FixedDevice`) as the device in the simReal world and in the twin, so what sim and simReal exchange is what the board itself would send (fixed point, a report every few periods). **Built** | `control_device_mujoco_selftest` 13/13 in a capped container: the fixed-point loops hold 0.4 rad; with a 40 % heavier real payload the real report reads 2.033 N m against 1.491 predicted and the drive raises a force mismatch |
| cs-4a | The doors, the house way (no API class): analyses `controlspace-validate`, `-step-response`, `-step-response-record`, `-compile`, each an `AnalysisDefinition` row with a one-call `SolutionDefinition`. Rows `ControlPlant` (a simple plant whose numbers must state their source) and `ControlRun` (every trial kept, met or missed, with the margin to each stated limit and the fixed-point difference). **Built.** No plant is seeded | `control_analyses_selftest` 22/22 host (textbook results through the door by row name: critically damped, 73 % overshoot at zeta 0.1, P-control error 1/9) |
| cs-4b | A loop on a real board's pins: row `ControlBinding` (design, loop name, device id, a **potentiometer** on an analogue pin, a **PWM** drive with an optional direction pin; every number stated with its source). `control_binding.py` generates `hw_binding.c` (integers only) and its Python model. **Built**; the whole-project door of this slice (`gen_compiled`, `--compiler`) was replaced by cs-4c | `control_binding_selftest` 18/18 host; `control_binding_avr_selftest` 29/29 on the ATmega328P twin: with 1800 mV on A0 the report is the model's reading of ADC code 368, frames equal the model byte for byte, the PWM compare register holds the model's duty, the direction pin follows the sign |
| cs-4c | FOLDED INTO THE BOARD TEMPLATE (Dustin 2026-12-26). The firmware is the board module's variant `uno-control-loop`: app `apps/control_loop.c` written against the shared hardware layer (`hal.h`: serial, tick, ADC, PWM; no register names), the pinned contract `ControlLoopState.v1.json`, the ONE generated HAL header with only the units this build requires (the binding REQUIRES the direction pin's `gpio.*` units on its pin). What depends on the design reaches the project through a new general step in `board.custom.gen` (`compiled_parts`, table `variants.APP_COMPILED`): gen runs the registered graph compiler named for the app, with the rows the variant's knobs name, and puts the returned `.c/.h` beside the template files, each recorded as a build input by hash. The rows fix the knobs (loop name, device id, pins); a knob that contradicts them is refused. `pol board gen uno --variant uno-control-loop --knob control_design=D --knob control_binding=B [--rows export.json]`; `control_firmware.generate` / `export_rows` in-process. Sensor kind `replay` and drive kind `none` (tests, bench replays). **Built**; not flashed; not yet in cmod's atom catalogue (`cmod/custom/projects.py` lists the variants it parses) | `control_binding_selftest` 21/21 host; on the ATmega328P twin `control_firmware_avr_selftest` 13/13 (every report frame equals the model byte for byte ON THE SHARED LAYER, same start-up offset as before; flash 10386 B, static RAM 1269 B) and `control_binding_avr_selftest` 32/32; board `run_uno` 32/32 |
| cs-5a | BUILT 2026-12-27. Node kind `state_space`: a linear block in discrete state-space form at the design's period (`a`, `b`, `c`, `d`, optional `x0`; up to 16 states, 8 inputs, one output). Float reference, integer model and C, like every other node; each matrix entry is a coefficient (count, shift), a zero entry costs nothing | host: the C equals the integer model bit for bit; simulated ATmega328P: bit for bit at 1, 2, 4, 8 states; 505 to 786 CPU cycles a product (8 states, 2 inputs, dense: 4.42 ms at 16 MHz) |
| cs-5b | BUILT 2026-12-27. Optimal linear control as design steps (`control_synthesis`): doors `controlspace-lqr` (gain row on a plant's linear model), `controlspace-lqg` (LQR on a steady-state Kalman estimate from one measurement, as ONE `state_space` block, with or without integral action) and `controlspace-lqg-design` (keeps it as a `ControlDesign` + nodes). Plant kind `state_space`; `first_order` and `mass_damper` rows give their linear model. Weights (`q`, `r`, `qi`), noise (`w`, `v`, with `noise_source`), the period and whether to integrate are STATED: no defaults | one-state LQR and Kalman gains equal the hand solution; separation of poles; the kept design passes the same step-response and compile doors as a PID design |
| cs-6 | BUILT 2026-12-27 (layers). Node kind `component`: a design used as one block of another, to any depth (`design`, `ports`, optional `output`). Expanded into one flat diagram with path names (`pos/vel/vpi`); an inner input's limits still hold; one period per stack. Door `controlspace-layers` (tree + flat diagram). Trials take `measurements` ({measurement node: plant output}) and `probes` (any node at any depth). The stack compiles to ONE program. PENDING: layers at different periods (multi-rate), gain schedules, several sensors on one board (the binding carries one) | layered = hand-flattened, point for point; each layer analysed alone; an LQG design as a component under a ramp layer |
| cs-6b | BUILT 2026-12-27. Layers at DIFFERENT RATES: each design keeps its own period; the stack steps at the fastest; a slower layer's nodes are computed every k-th step and held, with their own period as dt; an output follows what it reads; the outermost inputs are always fresh. A period that is not a whole number (up to 10000) of the fastest is refused. Reference, integer model and C | host: the two-rate C equals the integer model bit for bit; not yet timed on the simulated chip |
| cs-7 | BUILT 2026-12-27 (MuJoCo side). A plant from the physics bench: door `controlspace-plant-from-world` linearises a MuJoCo world about a stated rest point (MuJoCo's own `mjd_transitionFD`), keeps it as a `state_space` plant whose source says how it was made, WITH its review (the same drive step replayed on world and model); plant kind `mujoco_world` keeps the world itself so any design is tried against the detailed model through the same door. PENDING: a plant from a mechanical bench design; a loop as the thing under test on the electronics bench; other sensors (encoder, hall, current) | an inverted pendulum: poles equal the hand model; LQG designed on the model balances the world, float and fixed point |
| cs-8 | BUILT 2026-12-28 (first part). `control_tune`: numbers of a design (`<node>.<param>`, by path through components) searched on a stated grid against a plant, every combination run (at most 2000), each candidate kept with verdict met / missed / diverged, metrics (step metrics, iae, peak drive) and margins; best = smallest stated objective among those meeting the limits (incl. `drive_max`); nearest miss named when none does; a per-axis map. Doors `controlspace-tune` (read-only), `-tune-record` (one ControlRun of kind `tuning` holding all candidates), `-tune-apply` (numbers to the OWNING designs, revisions raised; refused if nothing met or the design changed). `control_tune_selftest`. LQR weights (`r`, `q[i]`) searched the same way on the plant's linear model: doors `controlspace-lqr-tune`, `-lqr-tune-record` (kind `lqr-tuning`). NOT done: LQG noise weights as axes; search against a MuJoCo world timed; the motors module's CURRENT loop (its model is the average of hysteresis chopping, not a loop with gains). The motors SPEED loop is a design: `control_srm` (gains by the motors rule, `SampledLoop`), run inside `axf_srm_transient.run(speed_loop=)`; `control_srm_selftest` | the SRM PI loop reproduced: MET 2026-12-28 (synthetic card, 20 rev/s: speed traces within 0.005 rad/s at 20 kHz and 0.035 rad/s at 1 kHz, with the machine's current cap fed to the `pid` node's new SECOND input = this period's upper limit, seen by the anti-windup; float, fixed point and generated C agree. Without that input: 0.181 rad/s) |
| cs-9 | The layer above: the loops' setpoints and modes as the action space, and their reports and kept runs as the observations, of the Assembly Orchestrator's learning (Dustin 2026-12-27: classical control is the instincts level) | – |
| cs-10 | BUILT 2026-12-27 (first real multi-state target: the YHorizon YH-JM1 open joint, figures cited from upstream commit f201eae4, no upstream code copied). `control_drive`: motor q-axis + gearbox + inertia as a three-state plant, door `controlspace-drive-plant`. `control_can_motor`: Motor CAN Protocol V1.0 frames (position, velocity, management, gains; feedback, status, ack), `JointLink` (a ControlLoopState in, frames out; frames in, the report out; the joint's command lease and faults carried into the loop's status), `SimJoint` (a joint that answers the same frames, run by a design against a plant). PENDING: a real CAN adapter and a real joint; the link as a ControlBinding kind and a gateway service; Motion (impedance) mode, direct current, group sync; econ's drive-unit rows (`mdu-yh-jm1`) as the source of the plant numbers once that branch is here; inertia and friction of a real unit (identified at commissioning) | current loop model rise 1.00 ms against 0.92 ms measured upstream; three layers at 20 kHz / 4 kHz meet stated limits; lease expiry, disable, clear-fault through the link |
| cs-11 | BUILT 2026-12-27 (Dustin: "the simReal and Real should be as similar as is feasible so it can act as an effective means of testing"). A joint as a device. `ControlBinding` board `can-joint` (no new fields; travel = the design's setpoint lo / hi). `control_can_bus`: ONE bus class over a socket carrying the kernel's struct can_frame, `open_can` (SocketCAN) or `pair` (local socket pair, far end `SimSegment` of simulated joints). `control_gateway`: `JointGateway` speaks the standing ControlLoopState frames upward (one wire device id per joint) and holds one `JointLink` per joint; `run` against a clock, broadcast DISABLE on any exit. `JointLink` reworked: asks device info and configuration page 2 (torque exponent, Kt, gear) instead of being told, refuses firmware before 1.8, waits and retries every request (20 ms, twice), polls status, calls a silent joint offline after 8 periods and starts over when it answers. `SimJoint`: answers those requests, broadcast DISABLE, the two-stage soft stop at lease expiry. Door `controlspace-joint-link` (with `silent_at_s`). `control_gateway_selftest`. NOT done: a CAN interface, adapter or joint; the carrier of the gateway's frames to a running server; Motion mode, direct current, group sync. |

## Decided (Dustin 2026-12-25)

- **Fixed point in firmware is fine, with a translation layer at the boundary**: "fixed point can be fine we just
  need to ensure accuracy and that it gets relayed properly, the translation layer should translate it from floating
  to fixed point and then back to floating point at the boundary". Built as `custom/control_wire.py` (cs-1b):
  count = round-half-away(value / lsb); lsb derived from the range the design declares; out of range refused, never
  clipped; one trip moves a value at most half a count; a relayed value translates to the same count again.
- **SI units everywhere**: above the boundary every value is a float in its SI unit; the count size is stated in
  that unit.

- **The Polari object is the home of the data and the shuttle** (Dustin 2026-12-25: "we already have gRPC
  automation for creation for polari objects which should be the primary home of the data"; "polari and the isle is
  what will be shuttling between the real and sim, therefore it should be our shuttle in the sim and simReal").
  `ControlLoopState` is an ordinary Polari class; its gRPC contract comes from the standing automation (a
  `GrpcExposure` a person enables), never hand-written. The same object, over the same path, commands a real board,
  a simulated device in the twin, and one in simReal. What is new work is on the ENGINE side only: a simulated
  device (MuJoCo) that takes and reports this object the way a board does (cs-3b).
- **Where the fixed-point translation sits**: the standing wire already carries a float as an 8-byte double in SI
  units, to AVR boards too (converted there in software). So the wire is unchanged and the float to count and back
  translation is INSIDE the board's firmware, at its edge; `control_wire` is its reference. An AVR `double` is a
  32-bit float (24 bits of precision): a 16-bit count crosses it exactly, a 32-bit count does not, so AVR loops use
  16-bit formats until measured otherwise.

## Open decisions (Dustin)

- **Whether the PID numbers (kp, ki, kd) can be changed on a running board**: today they are compiled into the
  firmware from the design, so changing one means building and flashing again. The alternative is a second,
  numbered "tuning" command that changes them live. (Asked 2026-12-24 as "gains changing"; re-explained.)
- ~~Whether the control-loop app is folded into the board template~~ Decided 2026-12-26: yes (cs-4c). Dustin: the HAL and no-code exist to generate firmware, "so you would need a way to get the generated code where it needs to be": that way is `gen.compiled_parts`.
- **How many fraction bits a loop needs** (`frac_bits`, stated at compile time; cs-4/cs-5 find it on the bench).
- **16 or 32 bits per value** on a given board, and the resolution each loop NEEDS (found on the bench, cs-4/cs-5:
  `control_wire.meets` answers unknown until a need is stated).
