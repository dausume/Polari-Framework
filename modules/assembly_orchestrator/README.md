# assembly_orchestrator

A framework for designing assembly orchestrators: first what is feasible by regions, forces and tools, then the
composite AI that runs an assembly against a live twin.

- **`custom/ao_regions`**: level 0 of the feasibility ladder. Arms, gantries, hoists, lifts, fixtures and tools as
  reach regions and force bounds. It can only reject; every candidate names the replay that checks it.
- **`custom/ao_composite`**: the composite's parts, signals and events (`new_object`, `object_update`,
  `camera_moved`, `force_mismatch`). The twin is the observation; an event is what proves it wrong.
- **`custom/ao_cameras`**: cameras as real/sim pairs, fixed, on a working arm or on a camera arm.
- **`custom/ao_obsfield`**: the observational vector field and its stated equations.
- **`custom/ao_paired`**: objects with a sim side and a real side.
- **`custom/ao_simreal`**: a simulated space standing in for the real one, with purposeful faults and experiments.
- **`custom/ao_bridge`**: two MuJoCo worlds in one engine, stepped together (needs `mujoco`).

Pure code: no rows are registered yet. Plan and slices: `ASSEMBLY_ORCHESTRATOR_PLAN.md`.

```
# from modules/
PYTHONPATH=.:.. python3 -m assembly_orchestrator.assembly_orchestrator_selftest
```

## The device side on the Control Space's loops (ao-6a)

A device agent does not drive motors. It moves the setpoints of loops that already hold position, and reads what
they report (`controlspace.custom.control_actions`). `ao_loops` gives the composite's signals that concrete form:

- **`MoveAgent`**: a classical device agent for joint-space moves. Each decision the setpoint moves toward its
  goal by at most a stated rate times the period. It does not act until every loop of the move has been heard
  from: a starting point is never taken as 0.
  Moving the setpoint in steps is also what makes a lost commander harmless: in the selftest, with the gateway
  silenced at eight instants of an 8 rad/s move, the joint ended within 12.4 mrad of the last setpoint it had been
  given. The same move sent as one far setpoint left the joint to its own stop, which ended at 5.82 rad of a
  3 rad travel.
- **`shield`**: the classical safety shield. It passes an actuation or replaces it by a stop of the whole device,
  for stated reasons only: a number outside the range, a loop silent longer than the stated limit, a loop in fault,
  or an event the policy answers with stop. Nothing is clipped into range.
- **`policy`**: the silence limit and a response (`stop` or `pass`) to every event kind. Which events stop a
  device is settled by experiment in simReal, so it is a table the caller states, not a rule built in.

## The symbolic orchestrator (ao-6b)

`ao_plan` holds a step plan and hands each device agent one skill at a time; it actuates nothing itself. A step is
`name`, `device`, `goal` and `after` (the steps that must be done first).

- Steps on different devices run together once what they come after is done; one device runs one step at a time.
- What a stop does is stated: `halt_all` stops every running step and starts nothing further;
  `continue_independent` carries on with steps that do not depend on the stopped one and marks the rest blocked.
- The outcome is kept in full: done, stopped (with the shield's reason), blocked (by which step), halted.
- A step has a `kind`: `move` (the default) or `select`, a change of joint on a drive unit several joints share
  (`controlspace` `control_shared`). `with_selects(steps, shared)` puts a select step before every move on a joint
  its unit is not on, and chains the steps on one unit so it is where the plan says when a move starts. Two joints
  of one shared unit in one move are refused. `ao_loops.SelectAgent` carries a select out: it asks the gateway,
  asks again for a stated number of periods while the old joint has not come to rest, and waits for the unit to
  report the joint engaged, loaded and unlocked; a fault of the unit is a stop with the unit's words.
  `not_engaged(step, shared)` lets whoever runs a plan stop a move on a locked joint instead of waiting for ever.
  `ao_shared_selftest` runs all of it from mount rows to motion.

## One call for a job (`custom/ao_job.py`)

`run_job(label, steps, scenes, stated, advance, now, checkpoint_path, records_path)` puts the parts below together in
the one order that is safe: take up a checkpoint an earlier orchestrator left (halt, make safe), see the plan through
(screen every round, run, make safe, resume or give up by the stated policy) with the checkpoint kept at every step
and events taken from the stated watches, append the run to the record, and remove the checkpoint only when the plan
is complete. One orchestrator a job: `who` and `if_held` are stated, the lock lies beside the checkpoint. `stated` holds EVERY choice (`ao_job.STATED`); a check that is not wanted is stated as `None` and the
record says so.

    PYTHONPATH=.:.. python3 -m assembly_orchestrator.ao_job_selftest

## What can go wrong, and what catches it

Each row is carried by a selftest (the one named); "paper" is the screen before anything moves.

| What goes wrong | What notices | What follows | Selftest |
|---|---|---|---|
| a step the scene's rules do not allow (wrong head, station taken, arm locked) | paper; the scene again in the run | `refused on paper`; in a run the step is `refused` and what hangs on it is blocked | `ao_tools` |
| a move faster than a joint is stated to turn | paper | refused, the shortest allowed time given | `control_arm_scene`, `ao_tools` |
| standing with more than a joint is stated to hold at rest | paper (`standing`) | `stands_over`, by step and joint | `ao_tools`, `tool_scene_mujoco` |
| two arms that could meet, whatever the timing | paper (`clear`, `ao_clear.may_meet`): spheres swept along each move, grown by what a centre can move between two looks (`lever_m`) and by how far a joint may be off the plan's line (`stray_rad`) | `may_meet`, the pair of steps named; a device with no spheres or a step of an unknown kind is `not_checked`, never passed | `ao_clear` |
| a device whose step stopped | the plan (`continue_independent`) | its later steps are blocked, whether or not the plan says they come after | `ao_plan` |
| two arms after one place | shared places (`takes` / `frees`) | one waits; a ring of waits is `stuck` on paper | `ao_plan`, `ao_tools`, `ao_job` |
| steps whose order the plan leaves open and the world decides | `races()` | named on paper | `ao_plan`, `ao_tools_random` |
| a plan that ends with a spindle running or a place held | paper | `ends_open` | `ao_tools` |
| the arm does not arrive | the step's own time and settle time | `not-settled`; retried if the step says so | `ao_tools` |
| a joint jams | the arm's following-error guard | `fault` within the guard's time; the push taken off | `control_arm_scene`, `ao_tools`, `tool_scene_mujoco` |
| the screw does not seat | the work step's stated end | `not-seated`; made safe, resumed by policy | `ao_tools`, `tool_scene_mujoco` |
| a board reports a fault (encoder line cut), or refuses a start | the board's own words | `fault` at once | `ao_tools`, `tool_dock_board` |
| a joint's board restarts | `not_driven` | `fault`; the plan waits for the board, makes safe, resumes by policy | `ao_tools`, `tool_scene_mujoco` |
| a board comes up with nothing running | `not_driven` after the wait | `not made safe`, the joint named: for a person | `ao_tools` |
| the arm carries something else than stated | `ForceWatch` while it stands | `force_mismatch` event; stop or pass by the stated policy | `ao_tools`, `tool_scene_mujoco` |
| the arm runs into something that gives (the loop pushes through, the guard is content) | `ContactWatch` while it moves; `ForceWatch` once it stands | `force_mismatch` event; the move stops there (no retreat by itself) | `ao_tools` |
| the twin sees something (new object, laser off its sensor) | the twin's events | stop or pass by kind, only the device it concerns | `ao_tools` |
| the orchestrator dies | the board (host silence, cs-19); the checkpoint | the spindle stops by itself; the next orchestrator halts, makes safe and takes the job up | `ao_job`, `ao_job_random`, `control_vm_firmware` |
| two orchestrators on one job | the job's lock (`ao_job.take_job`), asked before ANYTHING is sent to a device (`run_plan(fence=)`) | the second is refused, or STATES the first dead and takes over; a first that was only slow raises `Superseded` before its next start, retry, halt or record | `ao_job` |
| making safe would move an arm where another arm is | `safe_moves_refused`: a shared place held by another device, or the stated clearance check | `not made safe`, the place and its holder named: for a person | `ao_job` |
| a job that died after its last step, before it could say so | the checkpoint with nothing left | recorded `complete` by the next call | `ao_job` |
| a done move no longer holds (a guard trip or a restart moved the arm's setpoint) | `stand_again` after every stop and at recovery | the move is made again before the steps left are screened | `ao_job_random` |
| a loop that gathered a push (jam inside the guard's band, something leaning on the arm) | the guard: a drive that stands at its limit; every halt (`unwind`) | `fault`; the push is taken off, the joint restarted carrying what the twin says it holds | `ao_tools`, `ao_job_random` |
| a damaged frame on the line to a board, a stop right behind it | the board's receiver keeps what follows a rescued frame (cs-23); the scene asks a stop again until it is taken | the stop arrives; an untaken stop is a `fault` in words | `control_vm_firmware`, `tool_scene` |
| a torque limit that is no number above 0; work at a dock whose board is another dock's | the changer and the scene, before anything turns | refused in words | `tool_heads`, `tool_scene` |
| the plan was changed between two runs of a job | the checkpoint's fingerprint | refused | `ao_job` |
| a checkpoint or a record line that does not read | `run_job`, `records` | refused / reported as torn; never guessed at | `ao_job` |

Known and NOT caught (each is a decision or a piece of work, none is hidden):

- **Power loss.** The paper says what falls (`falls`); nothing holds a joint whose drive unit is unpowered unless the
  drive unit does (a brake, a gear that does not back-drive). That is econ's side and Dustin's decision.
- **A joint drive whose host goes silent.** The spindle board stops by itself; for a joint, stopping the drive drops
  the arm unless something holds it, so nothing is built until that is decided.
- **The guard is on the host**, not beside the loop on the board: a host that is slow sees a jam late.
- **A sensor that freezes while the arm stands** reads as an arm that stands. One sensor a joint cannot tell.
- **A slow orchestrator and a takeover in the very same moment.** The lock is asked before every start, retry, halt
  and record, so a superseded orchestrator sends nothing more once it looks. Between its look and its send there is
  still no fence: closing that needs the boards to know who their host is.
- **A make-safe move with no clearance check stated** is screened by shared places only.
- **The clearance check is sound and cautious.** On the OpenArm v2 model's two arms (`ao_clear_mujoco_selftest`: one
  sphere a body, built from the model's own bounding spheres; truth from MuJoCo's geom distances over both moves at
  once) it gave no false ok on 300 random two-arm plans at 5, 20 or 80 samples. Its price at 20 samples, with the
  lever stated per joint: 245 called ok, 55 flagged, of which 18 truly come too close and 26 are false alarms (135
  when one lever stood for all joints). With every joint allowed 0.04 rad off the line (the tool scene's guard) all
  300 were flagged, because every shape was grown by the reach of ALL joints. With the lever stated per shape (a
  shape is moved only by the joints between it and the base) the same stray passes 181 of the 271 plans that are
  truly clear, still with no false ok. Capsules fitted for the least radius are no gain yet: at the two first links,
  which turn about one line 0.176 m apart, the capsule leaves 0.055 m on paper and the sphere 0.085 m.
- **The clearance check is as true as what it is told**: that the spheres cover the arm and what it carries, and that
  `lever_m` and `stray_rad` are no smaller than the arm's. It sweeps from each arm's SETPOINTS at the start.
- **The speed check bounds the setpoint, not the joint.** A joint catching up with a 'line' move turned 1.15 to 1.42
  times its stated limit on the selftest's arm ('smooth': 1.00 to 1.08). It is no longer silent: every step's row
  names a joint SEEN faster than its stated limit, with both figures (`over_speed`), and does not stop for it. econ's
  answer (2026-12-30): their speed limit is a rating (the fastest at which the unit still gives its hold torque
  without end), their model ends at 565 rad/s at the motor, and nothing is modelled beyond; so moves are planned
  'smooth', and whether to stop at the end of the simulated range is a decision still open.
- **An arm whose guard is not told the twin's holding torque** starts a tripped loop again from rest; it has to find
  its load again and may trip in its next move (2 of 200 random jobs ended that way and stayed for a person).
- **Something in the way that the twin has not seen** is felt only once the arm presses on it: as a jam (guard), as a
  drive beyond what a move takes (`ContactWatch`; its tolerance is three times an ordinary move's, so about 4 N m at
  the selftest's joint against 12 N m without it), or as a load once it stands. Nothing sees it BEFORE contact.
  After a contact stop the arm holds where it IS (not where it was last told, which lies further in): on the OpenArm
  model it then presses 1.9 N on a 2000 N/m thing, 1.6 N when the guard has the twin's holding torque, where holding
  the last setpoint pressed 10 N. No retreat is made by itself.
- **A load the twin does not know of, on a joint already beyond its drive.** A halt leaves a standing joint that is at
  its setpoint alone (its loop is all that holds an unknown load); a joint at its drive limit is past holding.

## A plan carried out on a tool scene (ao-6c, `custom/ao_tools.py`)

`ao_plan` knows the TOOL step kinds: `move_to` and `path` (the arm to a pose, or through poses, in a stated time and
profile), `take`, `put_down`, `top_on`, `top_off`, `finish` (at a station), `work` (the head on the arm seated in a
dock and its spindle run, ending when the fastener is seated within a stated time or after a stated time) and `wait`.
A step states its whole goal; nothing has a default. `ao_tools` carries such a plan out on a tool scene
(`robot_mounts` `ToolScene`: an arm with swappable heads, stations, docks):

- **`screen`**: the plan ON PAPER first (`tool_scene.paper()`: a copy of the scene's state with nothing behind it).
  What can be known beforehand is refused before anything moves, at its step and in the scene's own words: the wrong
  head on the arm, a full station, a dock that does not hold the torque, a pose outside the travel, a move faster
  than a joint is stated to turn, a speed outside a spindle's travel. It also gives the plan's time from its stated
  times (a lower bound while a dwell or a seating time is not stated) and where everything is at the end.
- **`ToolStepper`** / **`run_plan`**: the plan in the world. A step is done when its stated end is reached. A stop
  has a KIND: `refused`, `not-settled`, `not-seated`, `fault`, `timeout`. Only `not-settled` is tried again, as many
  further times as the step's `retry` states. A station step waits the stated settle time for the arm to be at the
  station (what the arm carries changes when a dock locks, and it is briefly off its pose).
- **`make_safe`**: after a stop, the steps that bring the scene to a state it can stay in, read from the changer: a
  head running or left in a working station is finished (spindle stopped, head back on the arm, station released),
  the arm going back first if it went away.
- **`resume`**: the steps not done, to be screened from where the scene now stands and run again.

- **Faults**: a fault a spindle's board reports (an encoder whose line went dead, say) ends the step at once as
  `fault`, in the board's words, without waiting for a time to run out. The board stays faulted until it is
  restarted; the orchestrator reports that and does not do it.
- **Power lost**: `screen` also asks at the end of every step what would be held by nothing if power were lost then
  (the changer's own rule) and lists it by step (`falls`).

- **Several devices**: one stepper a device, all stepped together under one plan; a step on one arm may come after a
  step on another, and a stop on one halts the others (`halt_all`) or leaves what does not depend on it running
  (`continue_independent`). In the selftest each arm has its own scene; on the OpenArm MuJoCo scene the driver task
  runs as a plan (`robot_mounts` `tool_scene_mujoco_selftest`).

- **Standing still**: given what each joint must hold at a pose and what its drive holds AT REST, `screen` holds
  every step's end pose to the at-rest figure (a drive holds less standing than turning, and a step ends with the
  arm standing for a time that is not stated). A step that would leave a joint above it is listed (`stands_over`)
  and the plan does not pass; a joint whose figure is not stated is named.
- **Shared places** (`ao_plan`): a step may state `takes` and `frees`, lists of names (a dock two arms use, a stretch
  of the cell only one may be in). A device holds a name from the start of the step that takes it to the end of the
  step that frees it, and a step that takes a held name waits. Two devices that each hold what the other needs are
  told as `stuck`, on paper, before anything moves. A stopped step frees nothing.
  A step that frees a place its device does not hold is refused when it would start (`wrong`). Two devices that take
  the same place with nothing saying who is first are a RACE (`races`, and `screen`'s `races`): the paper shows one
  order and says so; the world may take the other.
- **`supervise`**: a plan seen through. Screened, run, and after a stop made safe and resumed, under a policy that
  states for EVERY kind of stop whether it is resumed or given up, and for a stated number of rounds at most. Every
  round is kept whole, the failed ones too. Results: `complete`, `refused on paper`, `gave up`, `rounds used up`,
  `not made safe`.

- **A joint that jams**: an arm with a following-error guard (`controlspace` `ArmScene.guard`) ends the step as a
  `fault` when a joint trips, moving or standing; without one the plan learns of a jam only when the move's time and
  the settle time are up, and the paper screen names the joints that have no guard.
- **A board that restarts**: a joint that is not driven (`ArmScene.not_driven`) ends whatever step is under way as a
  `fault`. `supervise` waits for a restarting board to be up again before it makes safe and resumes (it used to use up
  its rounds in no time on a board that could not answer); a joint that stays undriven ends the plan `not made safe`,
  named. `make_safe` goes back to a station the arm is no longer held at. Known and measured, not solved: nothing
  drives the joint while its board is down (0.075 rad fall in the selftest's move; a brake or the drive unit's own
  holding is econ's side), and a board comes up holding from rest, so the joint gives way until its loop has the load.
- **Events**: `run_plan(..., events, on_event, whose)` takes the divergence monitor's events (`ao_composite.event`)
  while a plan runs. `on_event` states `stop` or `pass` for every event kind (found by experiment, so a table, not a
  rule built in). A stop ends that device's step as `event` and bars the device until somebody has looked.
- **`ForceWatch`**: a source of `force_mismatch` events, the classical way. While an arm stands, what each joint's loop
  commands is held against what the twin says the joint holds there with what the scene believes it carries (the same
  `hold_of` the standstill check takes). A head or part that fell off, or a load heavier than stated, shows within
  the stated time. Not looked at while the arm moves, while a spindle runs, or right after a load change.
- **Runs kept**: `record` makes a run plain data (JSON), a stopped run exactly as a completed one; `tally` counts many
  records by step: done, stopped by kind, tried again, seconds.

- **The orchestrator itself may die**: `checkpoint_to(path)` keeps where the plan stands on disk at every step's start
  and end (whole or not at all); `recover(steps, snapshot)` gives the orchestrator that starts again the steps left
  and the steps that were under way, which are neither known done nor not done: halt, make safe, screen, then run.
  Meanwhile nobody talks to the devices: a spindle board built with a host-silence limit (`controlspace` cs-19) turns
  its spindle off by itself, and the orchestrator that starts again hears that from the board before it speaks.
- **Random plans** (`ao_tools_random_selftest`): many random plans, most wrong on purpose, each screened, run, and run
  again under a random disturbance (a jam, no screw, a late screw, a cut encoder line) and seen through. Six rules
  must hold for every one: nothing raises; undisturbed, paper and world agree; every step is accounted for; heads
  are conserved; a disturbed plan ends in a named result and safe; a round that passed on paper has nothing refused
  in the world. A plan that breaks a rule is printed whole.

- **Several arms in one space** (`ao_clear`, and `screen(..., clear=)`): each arm is a handful of spheres the caller
  gives for a pose. No time is trusted (paper times are lower bounds): two steps on different devices that the plan
  does not order (`after`) and that do not hold the same shared place may happen at once, and are compared, moves
  swept along their joint-space line and an arm that STANDS where its last step left it counted like a move. A pair
  that could come closer than the stated clearance is listed and the plan does not pass. Conservative: a finding
  says they could meet, and the cure is an `after`, a shared place or another pose.

Not done: several arms stepped in ONE physics world (each arm's scene is its own here; the clearance check is on paper); a `move_to` does not
put select steps before joints behind a shared drive unit; a faulted board is not restarted by a step.

    PYTHONPATH=.:.. python3 -m assembly_orchestrator.ao_tools_selftest
    PYTHONPATH=.:.. python3 -m assembly_orchestrator.ao_tools_random_selftest      # AO_RANDOM_PLANS=600 for a long run

## What the tasks ask of the drives (`custom/ao_envelope.py`)

A drive plan is only as good as the task it was sized for: the physics side's seven-joint plan, sized for "every joint
to 1.3 rad/s in 1.5 s", fell short on the driver/dock task, whose third joint must reach 1.33 rad/s in 0.75 s.
`envelope({task: dict(steps, start_pose, stands)})` reads the worst case per joint off ALL the named plans on paper:
the fastest setpoint speed, in how long it is reached from rest, the mean and greatest speeding-up, the longest move,
and the most each joint holds standing still (the paper screen's `stands`), each with the task and step it comes
from. A straight-ramp move asks its speed in no time, so it is named and left out of the accelerations; a hold the
twin could not state is named, never 0. The row is what goes to the physics side; the figures come back as a plan.
A path that bends or turns back at one of its poses is named the same way: the arm scene smooths a path as a whole,
so at the corner the setpoint's speed changes at once.

`short_of(row, drives)` holds a stated drive plan against the row before any simulation: speed against the speed
limit, hold against the hold at rest, and the drive's own inertia times the setpoint's greatest speeding-up against
the peak torque. All three are lower bounds, so "short" is certain and "not refuted" proves nothing. On the OpenArm
it calls the seven-joint plan sized for another task short at joint 3 on speed and on its own inertia (54 N m asked,
45.3 peak) and does not refute the one sized for this task; the MuJoCo runs say the same
(`robot_mounts/arm_drive_plan_mujoco_selftest.py`). What the paper cannot see is the loop: in those runs the loops ask
1.1 to 1.3 times the peak torque of the move followed exactly, and a plan's margin must cover that.

`run_on(row, drives)` states how far each joint runs on after a HALT at its fastest, at the least: speed^2 x the
drive's inertia / (2 x peak). A halt puts the setpoint where the arm is; the joint is still turning, and the drive
stands at its peak until it has stopped. For the seven-joint plan sized for the driver/dock task the paper gives
0.057 / 0.025 / 0.162 / 0.004 / 0.051 / 0.002 / 0.004 rad for joints 1 to 7; a move halted half-way on the MuJoCo arm
ran on 0.065 / 0.024 / 0.179 / 0.005 / 0.070 / 0.004 / 0.008 rad, every drive at its peak. So with heavy drives a stop
is not where it was asked: the clearance check's `stray_rad` beside a moving arm must be at least this, and nothing
sets it from this yet (the caller states it).

`stray_short(stray_rad, run_on_rad)` sets the two side by side: a joint a clearance check allows less stray than its
run-on is named short. It can only refute a stray (the run-on is a lower bound, and the stray also has lag and the
guard's limit to cover); a joint with no run-on figure is named, never passed. Nothing sets the stray by itself.

## Arm-alignment lasers (`custom/ao_lasers.py`)

Fixed photo-sensors sit in corners of the orchestration space; a laser is mounted at a stated place on an arm. The
twin casts a ray from that same place (what is expected); the sensor is lit or dark (what is). Agreeing, they prove
the arm aligned within what the check can tell, which is stated: the aperture's radius sideways, about radius over
beam length in tilt, nothing along or about the beam. Disagreeing, they raise an `alignment_mismatch` event.
`observability()` takes a set of checks as readings of one rigid error of the arm's base and says which of its six
directions are caught, so sensors and check poses are added until none is left. In simReal the fault `shift_arm`
moves the real arm and leaves the twin alone; an error no beam can see is a coverage gap, not a miss. A dark sensor
says "outside", not by how much; beam spread, reflections and the sensor's threshold are not modelled.

    PYTHONPATH=.:.. python3 -m assembly_orchestrator.ao_lasers_selftest

## Mounting surfaces and mixed cells (`custom/ao_surfaces.py`)

A gantry all round the space is one option. Work surfaces with hole grids (threaded or through holes), on the floor
and on chosen sides, take jigs, fixed arms, sensors and cameras by a bolt pattern. `layout()` says whether the mounts
fit; `bolt_loads()` what each bolt carries under a force and a moment (elastic bolt group; prying not modelled; a
bolt's allowable is stated or the answer is unknown). A `cell()` is a mix: surfaces, side gantries on none, some or
all sides, a top gantry or not, mounts. `elements()` turns it into the feasibility ladder's elements (a fixed arm is
an arm whose shoulder is where its mount puts it) and `compare()` screens one assembly against several cells, each
kept with its verdict.

    PYTHONPATH=.:.. python3 -m assembly_orchestrator.ao_surfaces_selftest

**Bolt loads, corrected 2026-12-30.** The tension of each bolt is a plane over the pattern, `t = Fn / N + beta a +
gamma b`, in balance with the moment on the mount. The first form left out the pattern's product sum(a b): right
for a pattern symmetric about the grid's two directions, wrong otherwise (an L pattern read 87.5 N where 97.1 N is
in balance, and bolts on one slanted line read "ok" with no load under a moment they cannot carry). A pattern that
cannot carry the moment is `cannot`; a force, moment, allowance or dimension that is not a finite number is refused
or `unknown`, never `ok`; two surfaces or two mounts under one name are refused.

## Several side gantries and the doorway (`custom/ao_gantries.py`)

Rule (Dustin 2026-12-30): in ANY arrangement of gantries the robots can move out of the way and leave an opening a person
can comfortably reach in through. `track()` is one rail on one side at a height (several per side: tiers, or end to end),
`carriage()` one arm on it, `at_work()` the most arms that can each have a target at once, `doorway()` / `opens()` whether the
opening can be cleared and what a person reaches through it, `may_open()` the state everything must be in to unlock it.

- More rails do give more arms at once, and reach the far row. `at_work` is an upper bound: arms meeting in the middle
  are `ao_clear`'s to judge.
- A rail does not move out of the way: it passes below or above the opening, or stops short of it on both sides.
- Arms per rail are limited by where they PARK. A rail run past the corners gives parking room; tiers need arms that fold low.
- The person's reach is counted from outside the rail, so a rail standing further out costs depth: at most 635 mm in all,
  up to 1120 mm above the floor (510 mm up to 1220 mm; 2010 ADA Standards 308.2.2). A deeper space needs a doorway on two sides.
- The least opening is 500 x 125 mm (MIL-STD-1472F Figure 39, both arms to the shoulders, WITHOUT seeing in). That is a
  minimum, not comfort: the opening to provide is stated by the caller. Start layouts from 600 x 400 mm
  (`OPENING_START_MM`, Dustin 2026-12-30: "a good enough starting point").
- `rails_apart()` names rails that cross each other at a corner; `opens()` does not include it.

## Is the kit all here? (`custom/ao_kit.py`)

Dustin 2026-12-30: printed text in designated places that the cameras read, and a designated place a kit is loaded into, before
the assembler may run. `label()` makes the text to print (a code and an ISO 7064 MOD 37,36 check character; no I, no O),
`slot()` names what belongs in each place, `account()` compares what was read and counted with the kit, `gate()` is the check
`ao_job.run_job` asks before its first step (the stated choice `kit`; None = not checked, and the record says so).

- A label says what SHOULD be in a bin. Its contents need a count of their own; a label printed on a part shows the part itself.
- Unknown is a problem, never a pass: a place not looked at, a reading too old, a dock that does not say it is latched.
- The dock's switches and the program that reads text from a picture are not here: this takes their results.

    PYTHONPATH=.:.. python3 -m assembly_orchestrator.ao_kit_selftest

## Building a shelf from start to finish (`custom/ao_build_reach.py`)

Dustin 2026-12-30. Can a two-armed robot follow every movement of `shelving.custom.printed_unit_build`? The joints follow each straight way without a jump, and
the holding torque is compared with their rating. `Around` puts the placed parts, the fixture and the table in the way. OpenArm v2 with the unit on a turntable:
all 41 ways of placing, pushing and screwing go without a touch, but only with slim finger tips 90 mm long; with its own jaw 3 of 15 parts. The nuts, what the held part
meets on its way with the arm, slipping, changing heads and both arms at once are not in it.

    ARM_MODEL_ROOT=... PYTHONPATH=.:.. python3 -m assembly_orchestrator.ao_build_reach_mujoco_selftest

## Three kinds of arm for one bench, all on our own open motors (`custom/ao_arm_layouts.py`, 2027-01-01)

Plan A on a rail, a scara and a six-joint arm are kept side by side; none is the winner (Dustin: many arms to try is ideal, as long as we can make them). Share of
places and directions reached over a station of 300 x 250 mm at 0, 60 and 175 mm (the station is a choice, the mount the best of a small search, strikes against bench, work and itself NOT looked at):

| | screw straight down | part, one way round | part, any way round |
|---|---|---|---|
| plan A on a rail | 92 % | 92 % | 11 % (a turntable under the work makes it the one-way share) |
| scara, links 200 + 200 | 100 % | 100 % | 100 % (never tilted) |
| six joints, maker's lengths and stops | 85 % | 48 % | 38 % |

**Cords, six joints** (mech_pulleys' own checks, 144 poses, 0.5 kg at the tip, hand not weighed): each of joints 3, 4, 5, 6 by itself keeps its cord at every pose. Side by side they do
not fit yet: two drives in lanes 5.5 mm off the middle need 1.6 to 3.2 mm of take-up (4 are there), drives in lanes 16.5 mm off up to 24 mm. In the best order of lanes the two redirect idlers of joint 3, and those of
joint 5, still stand 13 mm too near one another by the cautious rule. So TWO joints by cord (4 and 6) and the rest at the joint is the arrangement the checks support today.
Weight on the joints with the maker's links (his motors in them), hand and 0.5 kg: joint 2 at most 14.1 N m, joint 4 5.9, joints 5 to 7 1.1.

**Screwdriver**: a cord wound on a drum runs out after a few turns, so the bit needs an endless loop, a belt or a shaft. The motor may be one that also turns a joint, switched by robot_mounts' sleeve
(locked | both | connected), while that joint stands locked: the scara's hand, joint 5 of the six-joint arm, joint 6 of plan A. Not designed: the loop, the torque limit, the bit's spring feed.

## Arm studies by product and sub-assembly (`custom/ao_arm_studies.py`, `custom/ao_bench_study.py`)

Dustin 2027-01-01: study the combinations of arms, grippers and hoists an assembly needs, ordered by sub-assembly and by the product it belongs to: the Vorons, Bill the Bootstrap Mill, the Milo, our arm itself, the shelves. A bench is asked every job of every step: grip each part, screw it, set the
sub-assembly in, turn the whole over, lift it out. The answer is who does it or what is lacking; then the smallest benches that lack nothing, the smallest that never change fingers, and what each device is there for.
LACKS NOTHING MEANS NOT YET SHOWN IMPOSSIBLE: reach, room, collisions, time, accuracy, cables and belts are not looked at.

First run, plan A arms of 0.5 kg (lists: maker_kits voron_0_2 and openarm_own_a, which come with econ's releases; printed shelf from its own generator, printed screws and nuts with it: `shelf_steps`):

| Product | Sub-assemblies | Smallest bench for the whole | Without changing fingers |
|---|---|---|---|
| Voron 0.2 | 11 | 1 arm, racks, shaped fingers, screwdriver, hoist, cradle | 3 arms, the same helpers |
| our arm, plan A | 7 | 1 arm, racks, shaped fingers, screwdriver, hoist | 3 arms, the same |
| printed shelf, six drawers | 2 | 1 arm, screwdriver, hoist | 2 arms, the same |
| Voron 2.4, Milo V2.0, Bill | - | no parts list yet | |

- The bench "1 arm, screwdriver, hoist" makes five sub-assemblies of three products: the Voron's frame, our arm's shoulder, upper arm and elbow, the shelf's case (its drawers need no screwdriver). One arm and a screwdriver make four more.
- Our arm's drives weigh 2.2 to 4.3 kg: no arm of 0.5 kg lifts them, the hoist does, an arm hooks it on.
- Without hoist and cradle a Voron needs arms that carry 3.5 kg (two) or 2.5 (three); we have none.
- Fingers of their own: hotend, latch, shuttle on the Voron; in our hand the old motor and three small bought parts.

## From which side is each screw driven (`custom/ao_screw_sides.py`, 2027-01-02)

The bench studies count screws but not their direction, and for Bill the Bootstrap Mill that decides. `fits` stands our two-motor screwdriver (75 across, 224 long) over a screw with a six-sided bit of each length and says which parts it would touch; `sides` and `layings` say how often the work must be laid another way for a screwdriver that works down, down and level, or also from below. Only the tool standing over the screw is looked at, not the arm behind it or the way in.

Bill, 245 screw places worked out from holes that line up, on the finished geometry:
- Turned another way by a screwdriver that only works downward: gantry 3 times, X slide with Z axis 3, Y drive 2, covers 3, base and table never. One that also works LEVEL brings all of these to none but the gantry's, where 12 come from below: 4 under the overtravel box and the 8 M12 that hold it to the base.
- ORDER IT FORCES: Y and X rails first; table plate before fixture plate; the Z axis plate on its X carriages BEFORE the Z rails go on, or 12 of its 16 screws are covered. So the Z axis is built with its X carriages loose and then slid onto the X rails from an open end.
- 12 screws no straight screwdriver reaches: 4 M6 of the overtravel brackets (in a pocket 29 wide, about 70 long) and 8 M4 inside the two sensor mounts. The flat head of `robot_mounts` (`custom/offset_head.py`), its screwdriver standing 50 beside the screw, reaches all 12 (`beside`), with the way in over a screw just started and also carrying the screw in on its bit (M6 x 40, M4 x 16), if the mounts are screwed to their plates before these go on the mill and the float bracket comes after the overtravel brackets.
- A TOOL THAT TILTS HANGS FROM A POST (`hung`; `robot_mounts` `open_driver_tilt.py`): fork and post over it stand free at all 130 level screws a straight tool reaches, each group driven when its turn comes. With the flat head on, the two upper bracket screws of the gantry go as it stands; the two lower ones once it lies on its head, which its 12 screws from below ask for anyway. So Bill is turned ONCE, its gantry, in place of 12 times.
- Else bits of 25 to 50 mm do, 100 for the tool setter's plate.
Ball nut screws, motors without a file and the belt cover are not in it.

## Does the gantry bear a screwdriver that works level? (`custom/ao_bridge_stiff.py`, 2027-01-02)

Level there are no posts that take the screw's torque: it goes up the tool's post into the bridge. A small space frame solver (checked against the closed formulas) on a bridge of 1500 x 1250 x 1350, room for the whole of Bill, pushes with 50 N and twists with the screw's torque at the worst of four places and four sides.
- M6, post of 1200 down to the lowest screws: aluminium tube of 80 x 80 x 4 gives 0.20 mm to the side, 0.98 back along the screw, leans 0.05 degrees. 44 kg, 8 of it moving. Steel of 60 x 60 x 3 gives the same with 72 kg. M8: aluminium 100 x 100 x 4.
- IT IS THE POST THAT GIVES, not the frame: diagonals change nothing; half the post is a third of the give.
- A factor of 2 is kept for what is NOT reckoned: play and give of carriages and rails, bolted corners, feet, swinging. Nothing built. The hoist's load is not on this bridge.
