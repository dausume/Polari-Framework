# controlspace

Control loops as no-code block diagrams, and the state object that commands a built loop.

- **`ControlDesign`** and **`ControlNode`**: a loop drawn as blocks (setpoint, measurement, sum, gain, PID, limits,
  filters, output). Nothing has a default: a design with no period, or a PID with a gain left out, is refused.
- **`ControlLoopState`**: the Polari object that carries a command down (setpoint, enable, a command number) and the
  report up (measurement, output, error, which command was last answered and how). It is the same object to a real
  board, to the twin and to simReal; its wire format is generated from the class by the standing gRPC automation.
- **`ControlPlant`** and **`ControlRun`**: a simple control-plant to try a design against (its numbers must state their
  source), and every trial kept, met or missed.
- **`custom/control_analyses`**: the doors: validate, step response, record a trial, compile; run by row name.
- **`ControlBinding`** and **`custom/control_binding`**: a loop on a board's pins: a potentiometer on an analogue
  pin, a PWM drive (or a replayed table and no drive, for tests). The generated C names no register: it uses the
  board template's hardware layer and requires its extra units of the HAL.
- **The firmware is a variant of the board module's UNO template**, `uno-control-loop` (seeded here, app
  `board/custom/firmware/uno/apps/control_loop.c`). The board's generator runs this module's compiler for the part
  that depends on the design and places it in the project:
  `pol board gen uno --variant uno-control-loop --knob control_design=D --knob control_binding=B --rows rows.json`
  (`--rows` on a machine with no server: `control_firmware.export_rows`), then `pol board build uno`.
- **`custom/control_sim`**: the reference evaluator, control-plants and step metrics.
- **`custom/control_state`**: the reference of what a board does with a command and in one control period.
- **`custom/control_device`**: the simulated device, speaking the same frame bytes as a real board, and the
  shuttle that runs one in simReal and one in the twin.
- **`custom/control_fixed`**: the fixed-point compiler: a design to an integer program and its C.
- **`custom/control_firmware`**: the generated firmware project for the ATmega328P around that C and the standing codec.
- **`custom/control_wire`**: the reference for a fixed-point board's float to count and back translation.

Every value is a float in its SI unit above the board. No rows are seeded: gains come from a bench or from tuning.

Plan and slices: `CONTROL_SPACE_PLAN.md`.

```
# from modules/
PYTHONPATH=.:.. python3 -m controlspace.controlspace_selftest
PYTHONPATH=.:.. python3 -m controlspace.controlspace_rows_selftest
```

## A controller a device loads while it runs (cs-12)

A no-code design is one integer program with two forms that do the same operations, both held bit for bit to
`control_fixed.FixedController`:

| Form | What it is | Changing the controller |
|---|---|---|
| compiled (`control_fixed.render_c`) | C for one design, built into the firmware | a new build |
| loaded (`control_vm.image`) | bytes a fixed interpreter walks every period | new bytes, sent while it runs |

- **`custom/control_vm`**: the image format, `check` (everything the step relies on is checked once, at commit), the
  interpreter's Python model `Machine` (it knows only the bytes), the `Loader` (begin, data, commit; the running
  program is untouched until a complete, checked one is committed, and commit is refused while that program is the
  one running), and
  `render_c()`: `ctl_vm.h`, C99 with integers only, no register and no library call. Capacities
  (`CTL_VM_MAX_NODES`, `_STATE`, `_IMAGE`, `_IO`, `_SS`) are stated by the build; none has a default.
- **`ControlProgramPart`**: the Polari object that carries a program to a device in parts, in the standing generated
  wire format. Coming up from a device the same object is its answer to one part, by number: `result` (ok, repeat,
  busy, ...) and, when the program itself was refused, `reason` (the interpreter's check that failed, or the loop's
  own: its shape, its fraction bits, its period). Its three word fields are `EnumMapping` rows.
- **Door `controlspace-program`**: a design as its program bytes, what a device must hold, how many parts carry it.
- **`custom/control_vm_firmware`** and the C-atom **`custom/catoms/run-control-loop`** (isotope `interpreted`): the
  firmware around the interpreter, generated over the HAL. `ctl_app.c` (the loop) and `ctl_link.h` (the link) name no
  register and have no interrupt syntax of their own: the tick's and the receiver's handlers are declared with the
  HAL's handler headers (`timer.handler`, `uart.rx_handler`) and enabled through `cpu.irq_enable_all`. `isotope.json`
  declares the HAL operations required, so the HAL answers for every chip: `fit(soc)`, `answer(soc, pins, baud_op)`,
  and `project(...)`, the plain-C files for a chip it can answer for. The board's numbers (clock, division factors,
  rates, full-scale counts), the interpreter's capacities, the sensor and drive scales and the link (loop name,
  device id, report intervals, receive ring) are stated, each with its source; nothing has a default.
- **The link** is the standing generated codec and nothing else (`controlloopstate_packets.h`,
  `controlprogrampart_packets.h`, rendered by `grpcbridge.custom.c_twin`). Down: commands and program parts, each
  answered by number and applied once. Up: a `ControlLoopState` report every stated number of periods, and the answer
  to each part. Sending never waits. `boot_session` is not sent: the firmware keeps nothing across a restart yet.
- **`custom/control_vm_link`**: `DeviceModel` (the firmware's side, operation for operation), and the host's side:
  `ProgramSender` (one part at a time; an unanswered part is sent again, a refusal ends the load with the device's
  reason), `BoardLoop` (the host's handle of such a loop), which `control_gateway.load_design` uses to put a design
  on a board from `ControlDesign` rows.

### The core controller: compiled in, always there (cs-12d)

The firmware holds two controllers. The **program** is the loaded one above. The **core** is a no-code design
compiled into the firmware at build time (`control_fixed.render_c`, as `ctl_core.h`): it cannot be replaced over the
link, and it is what the board falls back on. The build states it (`core = dict(design, at_restart)`; no default):
the design must have the loop's shape and a period of whole ticks, and its name, revision and travel become the
build's.

| Event | What the loop does |
|---|---|
| `use-core` | runs the core from here, holding: the setpoint becomes the measurement of that moment |
| `use-program` | runs the program from here, holding the same way. Refused `no-program`, or `faulted` |
| a program arrives, or a slot is selected | taken while the program is not the one running: loop off, or on the core |
| the program's arithmetic leaves 32 bits | the loop goes onto the core in that period and holds; the fault is latched: setpoints and `use-program` are refused, turning the loop off is not; a new program committed or selected clears it |
| the core's own arithmetic fails | the loop is off until restart |
| restart, built `at_restart = 'hold'` | the loop comes up enabled on the core, holding where the axis is, with nothing sent |
| restart, built `at_restart = 'off'` | the loop is off with no controller, as before cs-12d |

So a program is changed with the loop on: `BoardLoop.swap(design, slot=None)` goes onto the core, loads the design
(or runs it from the kept library) and goes back; `control_gateway.load_design` does this by itself when the loop is
on and the board's core is stated (`BoardLoop(core=...)`). Reports name the core as the design while it runs.

Limits, stated: a change of controller starts the incoming one from rest, so its output can step (a transfer
without a step is not built). Holding means a position setpoint equal to the present reading; a core for a
speed loop would hold the present speed, which is rarely what is wanted. The fault that hands over to the core is
the arithmetic one only: a program that is wrong but does not overflow keeps running. No watchdog hand-over yet.

### A command may state the load to carry (cs-22)

`output` in a `ControlLoopState` command, with `enable` on, starts the loop from rest carrying just that output,
standing where the joint is (or at the command's setpoint). Refused without enable on, with enable off, or beyond the
drive's full scale. It is the one command behind the guard's `load_of` and `unwind`: a host that knows what a joint
holds takes a gathered push off its loop without dropping the load. Firmware (`ctl_app_command`), its model, the link
model and `BoardLoop.command(load=)` / `TimedLoop.command(load=)`; the C equals the model byte for byte over the
selftest's scenario, on the host and on the simulated chip. No new field: the object's `output` was report-only.

### A joint that does not follow (cs-20)

`ArmScene.guard(follow_rad, for_s, load_of)` is the classical following-error guard: how far each joint may stand from its
setpoint and for how long, both stated (a joint left out has none and is named). A joint beyond that TRIPS: a move
under way is ended, and the joint's setpoint is put where the joint is. If its drive stood at its limit it was
pushing against something, and its loop is started again from rest so the push is taken off; if not, it was only
lagging and its loop is left as it is (its integral part is what holds the load). Every trip is kept (`trips`).
Without it a jammed joint is driven at its limit for the rest of the move and the settle time (3.1 s in the
selftest's case; 0.07 s with the guard). Seen on the OpenArm model in MuJoCo (`robot_mounts` `tool_scene_mujoco_selftest`): a guard tight enough to be useful
trips BEFORE the drive reaches its limit, so by that rule the loop is left as it is and what its integral part gathered
while the joint fell behind stays on the jam (7 % of the joint's effort on average there, where no guard leaves 100 %).
So `guard` also takes `load_of(joint, pose)`, what the twin says the joint holds there (or `None`: not stated). With
it a tripped loop is always started again carrying just that torque: no push stays on the jam (1.5 % of effort there,
which is the load), and a joint whose jam lets go does not fall (0.028 rad without it on the selftest's arm, none with).
The guard also trips a joint whose drive STANDS at its limit for `for_s` while the joint stays where it was, however
near its setpoint it is held: that is a push inside the band. It is asked only once a move's own time is over (within
it the following error is the guard, and a drive at its limit is how a fast move begins).
`unwind(after_move, off_rad)` is what a halt calls. A move that was ended holds where the arm IS: every setpoint is
put where its joint is, and a joint whose holding torque the twin states is started again there carrying just that.
Standing, a joint is touched only when its loop is not holding it where it was told (its drive at its limit, or the
joint further than `off_rad` from its setpoint); a standing joint AT its setpoint is left alone even if its drive
differs from the twin's figure, because the difference may be a load the twin does not know of.
It lives in the host's arm scene for now: on a board it belongs beside the
loop, like the host-silence stop below, and is not in the firmware yet.

### The host goes silent (cs-19)

What a loop that is ON does when nobody talks to its board any more is stated in the build, with no default: the
link's `host_silence_periods` is a number of control periods, or `'never'`.

- A number: on, and no whole frame addressed to this board for that many periods, the loop is turned off (the drive is
  0 from the next period). Nothing is latched: the next command that enables starts it from rest. Reports show a
  loop that is off with its last command still answered `applied`, so the host knows it did not ask for that.
- `'never'`: the loop runs on with no host. That is the right statement for a joint that must go on holding its place,
  and the wrong one for a spindle.
- Any frame with the board's id counts as heard. A host keeps a loop on, changing nothing, by saying its last command
  again byte for byte (`BoardLoop.still_here()`): the board answers a number it has answered and applies nothing twice.
  A frame for another board, or a damaged one, does not count.

It is the link's own count (`ctl_link.h`), not the chip's watchdog timer: it catches a host that died or a line that
broke, not firmware that hangs.

### A damaged frame must not swallow the next one (cs-23)

The generated receiver has two forms (`grpcbridge` `c_twin_v2.RX_PARSERS`). The plain one, on throwing a damaged
frame away and finding a good one among the bytes it holds, dropped the bytes AFTER that good frame, and with them
the start of the next. An independent review sent three frames back to back, a setpoint frame with one bit of its
length flipped, "enable on", "enable off": the chip's C answered the middle one and never saw the off, while the
Python model, on which every simulation runs, did. On a noisy line one bit error could so swallow the stop that
follows it. The firmware is now built with the `keep-tail` receiver (`control_vm_firmware.RX_PARSER`), which keeps
those bytes: C and model agree on that case and on 120 generated scripts of damaged, cut and foreign frames; the build
still fits the ATmega328P and its timing profile was measured again. On the host side a tool scene asks a spindle's
stop again every step until its board takes it, and says so (`faults()`) meanwhile.

### What the board refuses in a program, and where chip and model differed (cs-24)

The board runs any program whose checksum matches, so its own check is the last one. An independent review found it
accepted four things an honest compile never produces: a limit whose low is above its high, a PID whose least output
is above its most, a rate limit with a step below 0 and a deadband with a half width below 0. The last overflows 32
bits in the step: on the chip an error of -2147483647 came out as +2147483644, a full-scale drive the wrong way, with
no fault, while the Python model computed another number. Both checks now refuse all four ("a coefficient is out of
range"). The same review found three places where chip and model answered differently, all now alike: the model's
`saturated` flag stayed set one period longer than the chip's; a program part whose offset is near 2^32 wrapped in C
and was counted as a repeat; a design name with a NUL byte is cut there by the chip (the host now refuses such a
name). With these set aside the reviewer's 3000 generated programs and 400 generated command scripts, run under
address and undefined-behaviour checking, show no difference between the C and its model.

### Where the RAM goes, and the longest name (cs-12e)

Most of this firmware's RAM is the link's: the receive buffer, the object being decoded, the frame being sent, and the
running design's name. Each was sized for 63-byte names (the codec's maximum), twice over in a report (loop and
design). The link now states `name_max`, the longest name the build holds; the codec is generated with string fields
of that size (`grpcbridge.custom.c_twin.render_c_header(..., str_max=)`; byte buffers are unchanged, and so is the
wire). At 32 bytes the simulated ATmega328P build went from 1,705 to 1,484 B of static RAM.

- A longer name arriving is cut to what the build holds, as it was at 63. The host is told the number
  (`BoardLoop(name_max=...)`) and then refuses such a design before sending.
- What is left, measured: the two program buffers (running and arriving, 256 B each at these capacities), the
  interpreter's values and state (144 B), the receive state and buffer (211 B), the decoded object (175 B) and the
  outgoing frame (162 B).
  The stack's own depth in these runs was 254 B, most of it the interpreter's 64-bit step; not reduced.

### The timing profile: the real setup's timing, as simple numbers (cs-13)

The detailed side profiles the real microcontroller setup; the simplified simulation side then runs the same simple
controllers, limited in timing the way the real arm is. What travels between them is a **`ControlTimingProfile`** row
(`custom/control_timing`): which arm and joint (empty until bound), which board and build, and a list of timings in
seconds, each with its basis.

| Action | What is timed |
|---|---|
| `step` | one period's computation, per design and form (`compiled` or `interpreted`) |
| `part`, `load` | one program part, and a whole program over the link |
| `select` | running a program out of the kept library |
| `use-core`, `use-program` | going onto the compiled core and back |
| `restart-hold` | from a restart to the first report |
| `restart-drive` | from a restart to the holding loop's first drive (10.8 ms on the bench build; the first report is ten periods later). This, not `restart-hold`, is how long nothing drives the joint |
| `keep` | storing a program in the kept library |

- A timing that was not measured has seconds null and is refused when asked for; it is never read as 0.
- `rate()` gives the share of its period a step takes; `swap()` gives how long a change of program takes with the
  loop on and how long of that the core holds; `plan()` is that swap as the simplified side plays it;
  `simplified()` is the whole hand-over, with what was not measured listed.
- `pose_set` names the arm sample set that limits the poses (`materialsScience/arm_samples`).

**Ranges and samples (cs-13b).** A timing may state a shortest and a longest time. For a step they are the best and
worst measured period. For an action on the link they are estimated from byte counts (`wire_range`): request plus
answer bytes at the baud rate, plus a processing time taken from the simplest measured action, and at most one report
in the way; the estimate is widened to hold what was measured. `samples(profile, action, design, form, n, seed)`
gives n times for one simulation: the shortest and the longest are always among them, the rest are plain random
between the two, and each simulation draws again with its own seed (the same seed replays the same list). This is
randomization for training, not a model of the chip: only the two ends are tied to it.

As measured (`custom/timing_profiles/atmega328p-bench-loop.json`, simulated ATmega328P at 16 MHz, 115200 baud, the
selftest's bench build, not bound to an arm): interpreted step 0.45 to 0.95 ms against 0.19 to 0.39 ms compiled; one
part 27.8 ms; a load of the general controller 87.6 ms; a select 28.0 ms; use-core and use-program 10.8 and 10.9 ms; a
swap over the link 109.3 ms in all, out of the kept library 49.7 ms; a restart reported holding after 112.3 ms. The
AVR selftest holds the file to a fresh measurement, and the file names the build by the hash of its files, so a
firmware change fails there until the profile is measured again.

Limits, stated: one run each on a simulated chip, not a real board; an answer that waits for a report leaving takes
longer; `keep` is not measured (the simulated chip writes its storage at once); the step timings are of the
selftest's designs, alone, without the loop around them; no profile is bound to an arm or to a pose set yet, and
nothing on the MuJoCo side reads a profile yet.

### The timed loop: the simplified side, with the real setup's delays (cs-14)

`custom/control_timed.TimedLoop` is the loop the simplified simulation side runs per joint. Its controllers are the
plain reference ones; only its timing is the board's, read from a timing profile and drawn once per simulation
(`control_timing.draw`, a seed per simulation):

- every period's output takes effect one `step` time after the period began; a step that does not fit its period
  is an overrun and that output is not applied;
- `swap(t, design, via)` goes through the core: the running program goes on for the `use-core` time, the core holds
  for the `load` (or `select`) and `use-program` times, then the new program starts from rest, holding;
- `restart(t)` drives nothing for the `restart-hold` time, then holds on the core or stays off, as the profiled
  build states.

The caller owns time (`advance(t, measurement)` at every step of its world), so a delay takes effect at the next
step of the world: at MuJoCo's 2 ms step a 0.3 to 0.9 ms step time shows as one step.

What the selftests show (the bench profile, a 0.3 m arm with a 0.5 kg payload, in MuJoCo): the timed and the untimed
loop both hold the arm level, at most 0.0011 rad apart on the way; over a swap through the core (about 120 ms on the
core) the joint moves at most 0.00004 rad, because the weight is handed on at each change of source (cs-15, below;
without the carry the same swap moves it 0.088 rad); over thirty simulations with different draws a swap out of the
kept library took 38.7 to 65.1 ms and every run ended at its target; the same seed replays the same world.

Limits, stated: commands, the sensor's conversion and the reports are not timed; one loop per joint, no arm scene
yet; the step timing a design is taken to cost like is the caller's statement (the profile times the designs that
were profiled, not this one); the profile is the simulated bench chip's, not an arm's.

### The arm scene: timed loops per joint, held to a sample set (cs-16)

`custom/control_arm_scene.ArmScene` is what an orchestrator in training talks to: one `TimedLoop` per joint and one
sample set of the arm (`materialsScience.arm_samples`). `command(pose)` and `move(pose, seconds)` take a pose whole or
not at all (every joint, inside the sample set's travel); `swap` and `restart` are the board actions with their
profiled times; `nearest(pose)` gives the load the sample set states near a pose. A loop may not drive harder than
the sample set's effort for its joint. The scene does not know the engine: the caller hands it the time, a joint's
angle, a drive's command and one step of the world. A board that restarts during a move stops the whole move.

`gains(inertia, damping, omega)` gives PID gains by formula for one joint (stated as a starting point, not a tuning)
and `derivative_ratio(kd, inertia_min, period)` says whether a control period is short enough.

On the OpenArm v2 right arm in MuJoCo (the maker's model with its torque motors; `control_arm_scene_mujoco_selftest`,
which needs the downloaded model: `ARM_MODEL_ROOT`): seven loops move the arm with the 1 kg payload to the sample
that loads the shoulder most (16.8 N m) following the line within 0.03 rad, and hold it within 0.0003 rad; **each
drive then holds minus the load the sample set states for that pose, to within the joint's dry friction**; the
shoulder's controller is swapped under that load with the joint moving 0.0006 rad; six simulations with different
draws of the timing all end at the pose.

What it found: the first joint turns 23 times the inertia stretched out that it turns folded (0.020 to 0.470 kg m^2
over the sample set). One set of gains for it must be made for the largest and run at a period short enough for the
smallest: 1 ms here, where the other joints run at 5 and 10 ms. Gains made at one pose alone lagged 0.72 rad on the
way. That is a case for controllers per region of the workspace, swapped as the arm moves.

Limits, stated. The payload has weight and no inertia (as in the sample sets: a force at the tool point). The left arm
is not in the scene (kept still by the model's own gravity term). Nothing checks collisions or speed on the way between
two poses. The timing profile is the simulated bench chip's, with step times of the bench designs.

### The steady load is carried over a change of source (cs-15)

A swap is only usable in a task if the arm holds steady through it. Two things make it so:

- **The core has integral action.** A core that only answers the error of the moment gives way under a steady load
  (a weight); what the board falls back on must hold against it. The cases' core is a PI (`control_vm_cases.CORE`).
- **The load is handed on.** At every change of source (`use-core`, `use-program`, a program's fault) the firmware
  takes the integral part of the outgoing controller's output, which is what it had built up against the steady
  load, adds it to the carry it ran with, and from there drives the incoming controller's output plus that carry,
  inside the drive's full scale (`ctl_app.c`: `ctl_app_take_carry`, `ctl_app_with_carry`; the models:
  `AppModel._take_carry`, `FixedController.integral_out`, `Machine.integral_out`, `control_sim.Controller.integral_out`,
  `TimedLoop`). The incoming controller still starts from rest with the setpoint at the reading.

What is deliberately not carried: what the outgoing controller was doing about the error of the moment (its
proportional and derivative parts), so a change of source during a move brakes and does not coast; a faulted program's
integral (its state is not trusted: the carry stays as it was); anything over a restart or from off (nothing was on
the drive); a carry under one step of the drive.

Limits, stated. The integral part is read only from a pid that feeds the output directly; any other design hands on
nothing of its own. The carry stays until the loop is turned off: a controller with integral action works off what no
longer fits (after a move the load is another), one without keeps it as a constant offset. A pid's own limits do not
know the carry, so with a large carry its integral can wind up to its own limit while the drive is already full.
After a hand-over the setpoint is the reading of that moment, so over many swaps the held place can creep by the
sensor's resolution each time; the one who asked can send the setpoint again.

On the chip (simulated ATmega328P, the cases' build with the PI core): flash 25,956 of 32,256 B, static RAM 1,488 of
2,048 B. The frame-exact chip scenarios compile a proportional core in (`CORE_PROPORTIONAL`), because they cannot know
in which period an event landed; the integral core and the carry are held on the chip by `whole_carry`, on states that
no longer depend on the period.

### The kept library: more controllers than RAM holds (cs-12c)

A board keeps several programs in storage that survives a restart (on the ATmega328P its EEPROM), in numbered slots,
and changes between them without the program crossing the link again. Changing controller is a change of mode, so it
may be slow; what matters is that the storage lasts and that a bad slot can never be run.

| Step (`ControlProgramPart.step`) | What the board does |
|---|---|
| `keep` (in place of `commit`) | checks the program that arrived, stores it in `slot`, answers `storing` and then `ok` |
| `select` | reads `slot`, checks it again, and runs it (loop off, or on the core). Writes nothing |
| `slot` | says what `slot` holds: the design's name and revision, the program's length |

- **Wear is spent only where needed.** A program is checked in RAM before it is kept, so one the board cannot run
  costs no write. A byte is written only where the slot holds another value: keeping again what a slot already holds
  writes nothing. Selecting and asking write nothing.
- **A slot counts as kept only after every byte read back.** Its mark is cleared before its first byte changes and
  set after its last was read back, so a slot whose writing was cut short reads as empty.
- **A slot is checked again every time it is selected**: its header's checksum, the program's own checksum, and
  everything the interpreter and the loop check at a commit. A slot that no longer reads as it was kept is answered
  `damaged` and the running program stays.
- **Writing never waits.** One byte per pass of the main loop, only when the storage is ready
  (HAL `nv.ready` / `nv.read` / `nv.write`), so the control loop keeps its periods while a program is kept.
- **Nothing is selected at restart.** The board starts with no program and its drive at 0 until the host selects a
  slot. A slot to run at power-up is not built.

Host side (`custom/control_vm_link.BoardLoop`): `keep(design, slot)`, `kept(slot)`, `library()`,
`select(slot, design)`, and `run_kept(design, slot)`, which keeps only if the slot does not already hold that design
at that revision. `control_gateway.load_design(..., slot=n)` calls `run_kept`.

The layout is stated by the build (`store`: the storage's bytes with its source, slots, bytes per slot, longest
name); the selftests use 4 slots of 256 bytes.

As built and tested:

- **ATmega328P**: fits (drive on PB1, PB2, PB3, PD5 or PD6). The generated project builds with avr-gcc
  (`-Os -Wall -Wextra -Werror`): 24,196 B of flash, 1,484 B of static RAM at the selftest's capacities, the core
  included (it added 1,554 B of flash and 29 B of RAM). On the
  simulated chip every frame it sends equals the model's byte for byte, through keeps, selects, a damaged slot and a
  reset part-way through a store; the interpreter equals the integer reference bit for bit. One interpreted period
  costs 0.45 to 0.95 ms at 16 MHz, 2.4 to 2.8 times the same design compiled. The stack reached within 309 B of the
  static data in those runs (88 B before the link's `name_max`, below); that is a measurement of three runs, not a bound, and it is the tightest number here.
- **Not measured**: how long a keep takes on a real chip. The simulated chip finishes an EEPROM write at once, so
  the firmware's behaviour while the storage is slow is shown only on the host build (writes that take several
  passes: the loop's periods all ran). How many writes a real cell lasts is the chip maker's figure, not checked here.
- **ESP32-C3**: does not fit yet. The HAL's rules for it record GPIO only, so its timer, converter, UART, PWM,
  handler and kept-storage needs are answered as missing, by name.
- **Not built**: a real board on a real serial port; `boot_session`; a slot to run at power-up; removing a slot;
  more than one sensor and one drive per loop; `robot_mounts`' arm controllers switching a board loop (they switch
  the twin's units).

```
PYTHONPATH=.:.. python3 -m controlspace.control_vm_selftest
PYTHONPATH=.:.. python3 -m controlspace.control_vm_firmware_selftest
PYTHONPATH=.:.. python3 -m controlspace.control_vm_link_selftest
# on the simulated chip (the board engines image), from the repo root:
docker run --rm --memory 2g --memory-swap 2g --cpus 2 --network none -v "$PWD":/src:ro -w /src/modules \
  prf-board-engines:trixie sh -c 'PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=.:.. python3 -m controlspace.control_vm_firmware_avr_selftest'
```

## Optimal control, layers and control-plants from the bench (cs-5 to cs-7)

Classical control comes first (Dustin 2026-12-27): loops are the instincts under the orchestrator AI, so the bench
offers the classical families side by side, all as the same rows and through the same doors.

| What | How it is stated | Door |
|---|---|---|
| PID and the general blocks | nodes of a `ControlDesign` | validate, step-response, compile |
| A linear block (controller, estimator, filter) | node kind `state_space`: `a`, `b`, `c`, `d` at the design's period | the same |
| LQR | a control-plant row, the period, cost weights `q`, `r` | `controlspace-lqr` (reads) |
| LQG | the same plus noise `w`, `v` and their source, and whether to integrate (`qi`) | `controlspace-lqg` (reads), `controlspace-lqg-design` (keeps a design) |
| A design inside a design | node kind `component`: `design`, `ports` | `controlspace-layers`; trials take `measurements` and `probes` |
| A control-plant from a MuJoCo world | the world, actuator, joint, rest point, a review step | `controlspace-control-plant-from-world` (keeps a control-plant and its review) |

Nothing has a default: weights, noise figures, the period, the rest point and the review are stated or the door
refuses. An LQG controller is one `state_space` node, so it validates, simulates, compiles to integer C and binds to
a board exactly as a PID design does. A layered design expands to one flat diagram whose node names are paths
(`pos/vel/vpi`), so any signal at any depth can be recorded in any trial, each layer stays a design that can be
analysed alone, and the board runs one loop.

Limits as built: one control period per stack; an LQG block is linear, so a long output saturation misleads its
estimate (and winds up its integral); a board binding carries one sensor, so a cascade with two sensors runs in the
simulators but is not yet generated for a board; control-plants from a mechanical bench design are not built.

## Rates and a real joint (cs-6b, cs-10)

Each design in a stack keeps its own period. The stack steps at the fastest one; a slower layer's nodes are computed
every k-th step and held between. `controlspace-layers` shows each layer's period and rate.

A drive joint is a control-plant (`controlspace-drive-control-plant`: phase resistance and inductance, torque constant, gear ratio,
inertia and the shaft it is stated at, friction or the words `not modelled`, and the source) with three named
outputs: `current`, `velocity`, `position`. `control_drive_unit_selftest` builds the YHorizon YH-JM1 joint this way from
its published figures and runs its cascade as three designs: current at 20 kHz under velocity and position at 4 kHz.

A joint behind a CAN bus is driven through `control_can_motor.DriveUnitLink`: the control input is still a
`ControlLoopState` command, answered by number; the link sends the target every send period (which renews the
joint's command lease) and turns the joint's feedback and status frames into the loop's report. `SimDriveUnit` answers
the same frames for the twin. Not run against a real adapter or a real joint.

## Tuning (cs-8)

`controlspace-tune` searches numbers of a design against a control-plant: a PID's gains, a gain block's `k`, a limit.

- **What is searched is stated.** `search` is `{"<node>.<param>": axis}`; a node inside a component is named by its
  path (`vel/vpi.kp`). An axis is `{"values": [...]}` or `{"lo", "hi", "steps", "scale": "linear" | "log"}`.
- **Every combination is run**, up to 2000 per search. Nothing is skipped, so the answer is a map with no holes.
- **`objective`** is the measured value made small: `rise_s`, `settling_s`, `overshoot`, `steady_state_error`,
  `iae` (integral of the absolute error) or `peak_drive`.
- **`limits`** are the step trial's own plus `drive_max`. The best candidate is the one with the smallest
  objective among those that meet them.
- **A candidate that misses or diverges is an answer too**: it is in the table with its verdict and why. When none
  meets the limits the answer names the nearest miss.

`controlspace-tune-record` keeps the search as one `ControlRun` of kind `tuning` holding every candidate.
`controlspace-tune-apply` puts a kept run's best numbers into the design: each goes to the design that owns its
node, and every design changed gets a new revision. It is refused when no candidate met the limits, or when the
design or the number changed since the search.

`controlspace-lqr-tune` searches the **weights of an LQR law** by the same grid: `r` and entries of a diagonal
`q` (`q[0]`, `q[1]`, ...). Each candidate is solved for its gain row and tried as a step on the control-plant's linear
model. That model has no actuator limit, so state `drive_max`: on the YH-JM1 joint a drive weight of 0.001 asks for
154 V of a 10.8 V bus. `controlspace-lqr-tune-record` keeps the search as a run of kind `lqr-tuning`.

### The SRM speed loop as a design

The motors module wrote its SRM speed loop in code (`motors.custom.axf_srm_transient.run`). `control_srm` gives the
same loop as design nodes, with the gains from that module's own rule, and `SampledLoop` runs any design inside a
control-plant that steps on its own finer clock (the controller runs once per period, its output is held between).
The motors run takes it as `speed_loop=`; without it the run is unchanged.

Measured on the synthetic card of the motors selftest (20 rev/s command): the design's speed trace stays within
0.005 rad/s of the motors loop's at 20 kHz and within 0.035 rad/s at 1 kHz (0.03 % of the command).

### A limit that moves: the PID's second input

The machine's current cap falls with speed, and a loop that does not know it is being held back winds up. So a
`pid` node may take a **second input: the upper limit for this period**, in the output's unit. The output is held to
`out_min .. min(out_max, that input)` and the anti-windup sees that limit. (Since 2026-12-29: while this
period's addition to the integral would take the output past a limit in the error's direction, the integral is held
and the output IS the limit; before, it was recomputed from the held integral and could rest up to one addition
short, so a loop held against its limit gave less than asked. The same change in the float simulator, the integer
reference, the compiled C, the interpreter and its C; smaller code by about 400 bytes on the ATmega328P.) `out_max` stays the limit that is never
passed. It is the same in the float reference, the fixed-point model and the generated C (bit for bit).
On the SRM, the same loop without the cap as an input is 0.181 rad/s from the motors loop instead of 0.035.

## The layer above the loops (cs-9, first part)

What plans or learns above the loops acts by moving their setpoints and reads what they report. `control_actions`
states that interface as data, read from the rows that exist:

- **Action space:** one number per loop, where -1..+1 stands for the `lo..hi` of the design's setpoint block.
  `enable` is a yes/no beside it. Gains are not actions.
- **Observation space:** per loop, from its `ControlLoopState` report: setpoint and measurement on the same scale,
  error as a fraction of the range, output, saturated, enabled, status, and whether the last command was
  confirmed (1, 0, or not known).
- **What the loop can do:** the latest kept run of its design at this revision (rise, settling, overshoot). No
  kept run means not known, never 0.

An action beyond -1..+1 is refused or clipped, whichever the caller states; a clipped loop is named. A value not
yet heard is `None`; a vector for a network is made only by stating what `None` becomes, with a `known` flag per
entry. Commands made here travel the same path as any other command (wire frame, gateway, bus).

## A joint as a device: the gateway (cs-11)

A joint is bound like a board: a `ControlBinding` row of board `can-drive-unit` (design, loop name, wire device id; in
its drive entry the node id, send period and speed limit, each with its source). The joint's travel is the lo / hi
of the design's setpoint, where every loop keeps its limits.

    Polari  <- standing frames ->  DriveUnitGateway  <- CAN frames ->  joints (real, or simulated)

- `control_gateway.DriveUnitGateway` is a device like any board towards Polari: the same command bytes, the same
  report bytes, one wire device id per joint. Towards the bus it holds one `DriveUnitLink` per joint.
- `control_can_bus.SocketBus` is the one bus class. `open_can('can0')` gives it a Linux SocketCAN interface;
  `pair()` gives it a local socket pair whose far end holds the simulated joints. Both carry the kernel's own
  16-byte frame, so the gateway cannot tell which it has. That is the point: what is tested against the twin is
  what drives the unit.
- The link is told nothing a joint can say itself. At start it asks for device info and configuration and refuses
  a joint without the command lease (firmware before 1.8). Every request is waited for and retried; a joint that
  stops answering turns its loop to fault within 8 send periods.
- `control_gateway.run` runs a gateway against a clock. However it ends, the bus is sent the broadcast DISABLE.
- `controlspace-drive-unit-link` tries a binding through the whole path against its twin; with `silent_at_s` it answers
  what the joint does when the gateway stops.

An emulated CAN bus needs no hardware: `control_vcan_selftest` runs the gateway and the simulated joints on a
Linux virtual CAN interface, each through its own CAN socket, as on an adapter. An administrator makes the interface
(`sudo modprobe vcan; sudo ip link add dev vcan0 type vcan; sudo ip link set up vcan0`); without one the selftest
says it did not run. It refuses any CAN interface that is not virtual.

What still differs between twin and real, and is said in the code: bus timing and error handling
(`control_can_bus`), and the simulated joint's simplifications (`SimDriveUnit`). Not run against a CAN interface, an
adapter or a joint. Not built: the carrier of the gateway's frames to a running Polari server.

Found on the twin: a joint whose gateway goes silent mid-move stops by its own ramp and knows no travel. At
8.7 rad/s with the YH-JM1's stated 10 rad/s2 it runs 4.1 rad further and ends outside a 3 rad travel. Travel limits
need a mechanical stop or a slower commanded speed; the gateway cannot hold them once it is gone.

## One drive unit shared by several joints (`custom/control_shared.py`)

A selector connects one drive unit to one joint at a time; every other joint is held by a lock of its own
(`robot_mounts.RoboticSwitchedJointMount` describes the mechanics). `SharedUnit` is the controller's part:

- a loop takes commands only while its joint is ENGAGED; the others are held (`DriveUnitLink.hold`), answer
  `rejected-busy`, and say why in their facts;
- `DriveUnitGateway.select(unit, loop)` asks for a change of joint, refused while the current joint is still moving;
- the change runs in one order, each step waited for: lock the old joint while the unit still holds it, unload the
  unit, disengage, align, engage, load the unit on the new joint where it stands, release its lock;
- a step not confirmed in the stated number of periods, or a selector report that disagrees with what was
  commanded, is a fault: the unit goes on holding the joint it is still loaded on, every other loop is off, every
  lock is asked to close. A person clears it, and only when every joint is reported locked.
- a joint is never left unlocked with nothing holding it: when the loop of the engaged joint goes off (switched
  off, a stop from above, a fault, the unit lost), its lock is closed at once; asking for the joint again loads the
  unit where the joint stands and opens the lock. `facts()['takes_commands']` names the one joint that is engaged,
  loaded and unlocked, or `''`.

`robot_mounts.custom.mount_control.share_on_gateway` builds the shared units of an arm from its mount rows, and
`assembly_orchestrator`'s plan puts a select step before each move on a locked joint.

Not there yet: the selector's and locks' real wire; a request to change joint in the standing frames (it is a call
on the gateway); a twin in which one unit physically moves both joints and a lock holds a shaft.

    PYTHONPATH=.:.. python3 -m controlspace.control_shared_selftest

## cs-17: a controller per region of the workspace (`custom/control_regions.py`)

The inertia a joint turns changes with the pose of the joints after it: the first joint of OpenArm v2 turns 0.020 to
0.470 kg m^2 over its sample set, 23 times. One controller for the whole range needs the gains of the largest inertia
and a period short enough for the smallest, which is 1 ms there while the other joints run at 5 and 10 ms.

- `regions(value_min, value_max, damping, omega, period_s, overlap)`: the fewest regions that cover the range at a
  stated period, borders in equal ratio, each with gains by formula for its largest covered inertia. Neighbours overlap
  by a stated share.
- `Scheduler`: which region a value is in; the running region is kept while the value is inside what its controller
  covers, so an arm resting at a border does not swap back and forth.
- `ArmScene.schedule(joint, scheduler)`: each step the value is worked out from the pose the arm is COMMANDED to (the
  orchestrator knows it, the board does not), and when it leaves the running region the next region's controller is
  selected from the board's kept library, through the core. The core is the whole-range controller at the short
  period: it is what runs during every swap, so it must hold everywhere.

On the OpenArm model (`control_regions_mujoco_selftest`), a move from the first joint's lightest sample pose to its
heaviest and back, 3 s each way:

| How the first joint is run | Off the line at most | Control periods | End |
|---|---|---|---|
| whole range, 1 ms | 0.039 rad | 9000 | at the pose |
| the same gains at 5 ms | 0.139 rad | 1800 | 0.017 rad off, the arm still shaking |
| three regions at 5 ms | 0.057 rad | 1913 | at the pose, at rest |

So the regions buy a period five times longer, at the price of about 0.02 rad more lag while a swap is under way (a
swap in mid-move starts the next controller from rest). Limits: the regions are of ONE value (the joint's own
inertia), not of space; that value comes from the model at the commanded pose; gains are by formula, not tuned; the
swap is not timed to avoid the busiest part of a move; a real board must hold every region's design in its kept
library (the simulated bench chip keeps a library, its size against three designs per joint was not checked).

    cd modules && PYTHONPATH=.:.. python3 -m controlspace.control_regions_selftest
    cd modules && ARM_MODEL_ROOT=<dir holding openarm_mujoco> PYTHONPATH=.:.. python3 -m controlspace.control_regions_mujoco_selftest

## cs-18: reading encoders

Dustin 2026-12-29: "we definitely need to be capable of reading encoders ... preferably the open source defined
encoders". The open joint design (YHorizon-JM) defines two, both ABSOLUTE ANGLE encoders read as a frame over a
serial line: the MT6701 (14 bits, 4 status bits, a 6-bit check) and the KTH7812 (16 bits with no check; a -C variant
with 12 bits and a 4-bit check). `custom/control_encoder.py` holds each frame as its datasheet states it, every field
cited (the datasheets are kept in `~/work/downloads/encoder-datasheets`), and is the model of the firmware's reading.

The reading is `ctl_sense_enc.h` (catom `run-control-loop`, isotope `interpreted-encoder`): the frame is clocked in on
THREE ORDINARY PINS (chip select, clock, data), so it needs no serial peripheral and its needs fit every chip the HAL
answers GPIO for (the ESP32-C3 included). The loop firmware takes either sensor: `control_vm_firmware.project(...,
sensor=None, encoder=dict(name, measure, turns_per_output_turn, direction, status_bad_mask, bad_frames_max,
dead_window, zero_count, source))`. `measure` is `speed` (the angle's change per control period, the short way round,
through the gear ratio) or `angle` (the changes added up from a stated zero).

A frame is not used when its check fails, when a status bit the build calls bad is set, or when it is all zeros or
all ones away from the wrap point (what a dead data line reads); `bad_frames_max` of them in a row turn the loop off
with a fault until restart.

What is and is not proven: the C equals the model bit for bit on the host against a stand-in that plays an encoder
(7,200 readings, 12 configurations), with the pin sequence checked against each datasheet's clocking; on the
simulated ATmega328P the firmware builds (about 26.6 kB flash, 1.5 kB RAM) and, with the data line dead, reports
what the model reports. The chip simulator has no encoder to put on the pins, so a frame that carries an angle has
not been read ON the simulated chip. Known limits: a shaft standing exactly on the encoder's zero at power-up is
taken for a dead line (fault, the safe side); more than half an encoder turn per period cannot be told from the
other way; the KTH7812 -N sends no check; encoders that only give edges (A/B tracks) are not read.

    cd modules && PYTHONPATH=.:.. python3 -m controlspace.control_encoder_selftest
    # on the simulated chip: see the top of control_encoder_avr_selftest.py

## cs-25: what a sixth review found in the arm scene, the timed loop and the encoder reading

An independent review with reproductions (2026-12-30), each fault now held by a regression check:

- **Encoder, a dead data line next to the wrap point.** A frame of all zeros or all ones is believed when the last
  angle was within `dead_window` of the wrap point, since it may be the angle. Believing it keeps the angle there, so
  a dead line was believed for ever: no fault, the angle frozen, the loop driving a joint it could not see. Now
  `bad_frames_max` such frames in a row are taken for the dead line and fault (firmware and model alike). The price:
  a joint resting exactly on the encoder's wrap count faults too; do not put a rest pose there.
- **Encoder, frames dropped in a row (stated, NOT cured).** Up to `bad_frames_max - 1` unusable frames pass without a
  fault, and the next good frame's change is still taken as less than half a turn. So the fastest speed read without
  losing a turn is `max_speed_with_drops_rad_s` = `max_speed_rad_s / bad_frames_max`, and in speed mode the first
  reading after a gap is the whole gap's change in one period. Both are in the notes of every compiled reading.
- **ArmScene.** A refused move no longer changes the profile of the move under way (the setpoint jumped back
  0.093 rad). The last setpoint of a move is the goal itself, not `a + 1.0 * (b - a)`, which can round past a travel
  limit and was answered "rejected-invalid" one step short. A move without end (`seconds = inf`) is refused.
- **TimedLoop.** A world stepped by more than the loop's period is refused (the loop ran one period a step and fell
  behind without a word). A setpoint or load that is not a finite number is `rejected-invalid`.

### Feedforward of the move's acceleration: tried as a design, and why it is not the way

On drives with a large reflected inertia the loops ask 1.06 to 1.30 times the peak torque the move followed exactly
would ask (`robot_mounts/arm_drive_plan_mujoco_selftest.py`, "THE LOOP'S RATIO"). The classical cure is to add
inertia x the setpoint's acceleration to the output. Built as a no-code design (a `state_space` block taking the
second difference of the setpoint, times J / Ts^2, summed with the PID and limited) it does NOT work, and the run is
kept as a result:

- in float it cuts the following error about four-fold (0.0053 to 0.0012 rad) but RAISES the torque ratio (to 1.20 to
  1.48): the second difference is one period late, and the PID's derivative part and the feedforward then add;
- its states start at 0, so after any jump of the setpoint or a board's restart it asks J q / Ts^2 for a period: the
  drive at full torque one way, then the other;
- on the board's number format (12 fraction bits) one count of the setpoint is worth more feedforward torque than the
  whole move asks (169 N m a count at joint 1 against a peak of 74), and two joints overflow.

The way that remains: the host knows the profile, so it states the move's own acceleration (as a torque) with each
setpoint, and the loop adds it. That needs a field in the command the board takes; it is not built.

## cs-26: what two more reviews found in the drive-unit link, the gateway, the shared unit and the regions

- **A drive unit that restarts is another board start.** After a restart the link came back ready with the loop
  off, but its report still named the last command as applied under the same `boot_session`: `confirmed()` was True
  for a command the unit no longer ran, and the same number sent again was swallowed as a repeat. A link that starts
  again now moves `boot_session` on and forgets the last answer, so the reader gets "not known, send again".
- **A restart the link could not see.** A unit that restarts while its loop is off still answers feedback, so nothing
  goes silent; it is merely no longer in position mode and drops every position command. Its status frame says so:
  while ready, a status whose mode is not `position` is taken for a restart (event `restarted`).
- **The shared drive unit is unloaded when it SAYS so.** `unload-unit` counted as done when the DISABLE was queued;
  the selector disengaged before the answer, and with that frame lost the unit went to the next joint with its bridge
  closed. The link keeps `disable_acked`; without the answer the change ends in a fault, the unit still on the old joint.
- **One short frame of another protocol** whose id happened to match a node raised out of the gateway's tick and,
  through `run()`, stopped every unit on the bus. Such an id is not read at all; a short frame of this protocol is
  counted (`bad_frames`) and the frames behind it are read.
- **A value that is not a number lies in no region** (it picked the last one: the heaviest configuration's gains).
- **A host that starts again must not number from 1.** The board answers a repeat of its last number the same way
  and does not apply it; `boot_session` is the board's start, not the host's. `control_state.next_command_id(report)`
  gives the first number to send; `BoardLoop` takes it as `first_command_id`.
- Left as it is, on purpose: a payload that cannot be decoded is answered `rejected-invalid` on the link it was
  addressed to while `last_command_id` still names the command before it. A reviewer argued this reads as "that
  earlier command was refused"; an existing check states the present behaviour, so it stands until decided.
