# Robot Mounts

How a mechanical drive unit reaches one axis of a robot arm (Dustin 2026-12-28).

A **mechanical drive unit** (engine, gearbox, encoder, with its engine input shaft and its exposed output shaft) is
a row of its own (`MechanicalDriveUnitDefinition`) and knows nothing of arms: the same unit drives a gantry or a
printer. A **mount** is the arm's side of it.

| Row | What it is |
|---|---|
| `RoboticJointMount` | one revolute axis of an arm and the drive unit that moves it: the axis, the unit (by name), the direction, the axis angle at which the unit reads 0, the variant |
| `JointMechanicalDriveMount` | variant `drive-at-joint`: the unit sits at the joint; its shaft is the axis |
| `RoboticCableBoxJointMount` | variant `cable-box`: the unit sits in a cable actuation box and moves the joint through pulleys |
| `RoboticSwitchedJointMount` | variant `switched`: ONE unit shared by several joints through a selector (dog clutch, friction clutch, differential with brakes), one joint at a time; every other joint held by its own lock |

A linear axis is not here: a gantry or printer axis driven through a belt or screw is `mech.MechAxisDriveTrain`.

## What a mount gives (`custom/mount_map.py`)

- **At the joint**: ratio exactly 1, no coupling, no loss. The unit's mass rides on the link its body is fixed to,
  so every joint before it carries it.
- **Cable box**: the ratio joint pulley / drive pulley; the **coupling** to every axis the cable crosses (turning
  that axis winds or unwinds the cable, so the unit must turn to keep its own joint still); the cable's stiffness
  seen at the axis, `runs x r_joint^2 x E A / L`; the torque up to which two pretensioned runs both stay taut,
  `2 x pretension x r_joint`; the loss at the idlers. The unit's mass rides where the box is.
- **Switched** (several mounts naming one `drive_unit_instance`): the ratio through the selector; the lock of each
  joint (kind, does it hold without power, how much torque, at which places); where teeth let the joint rest (the
  coarser of the clutch's and the lock's pitch, so at worst half of it from the angle wanted); and for a list of
  moves the steps in their one safe order: lock, confirm, unload the unit, disengage, align, engage, confirm,
  take the load with the unit, release the lock. The joints move one at a time. What is unsafe is named: a joint with no lock, a lock that lets
  go without power, a lock weaker than its load, a clutch that can slip.
- **An arm's mounts together** (`arm_map`): `shafts = M (q - q0)`, one row per mount, and the axes from the
  shafts by solving it.

Every number is stated with its source. What is left out is the words `not modelled` / `not stated` and comes back
as unknown, never as 0. Not modelled at all: cable creep and sheath friction, pulley and bearing compliance, the
change of free length as crossed axes move.

## From the rows to the controller (`custom/mount_control.py`)

`share_on_gateway(manager, gateway, arm_ref, selectors, settle_rad, settle_periods, confirm_periods)` turns the
switched mounts that name one `drive_unit_instance` into a controlspace `SharedUnit` on a gateway: one joint
engaged, the others locked and refusing commands. Each mount says which loop is its joint's by `binding_ref`. A
settle tolerance is stated at the axis and becomes `ratio` times that at the loop. Refused before any loop is held:
a joint with no lock, a mount with no binding, a loop the gateway does not carry, a selector or tolerance not given.
The rows' hazards and unknowns come back with the unit, in words.

## The arm's state object (`RoboticArmState`, `custom/arm_state.py`)

One row per arm, saying at one moment which joints each drive unit can be switched onto, which joint it is on, and
which joints are locked. A joint whose unit sits at the joint is flagged `directly_mounted` and is
`always-connected`, with nothing that can select it. A switched joint is `selected`, `locked`, `engaged-locked`,
`changing`, `free` (lock open, nothing holding it: listed as a hazard) or `not-known`. What CAN be comes from the
mount rows; what IS comes only from a live report (a gateway's `facts()['shared']`), and without one a switched joint
is `not-known`, never taken as locked. `keep(...)` writes the row only when something changed; the door
`robot-mounts-arm-state` reads it.

Each joint also holds where it IS (`known`, its loop's measurement) and where it is WANTED (`desired`, its setpoint
while the loop is on), the actions pending to get there, and two flags against a stated tolerance: `off_target`
(loop on, joint not where wanted) and `moved_unasked` (loop off, joint not where it was left). The sensors are read
with the loop off too, so a joint moved by hand or by a test's applied force is seen. In the twin such a push is
`SimDriveUnit.outside_torque_nm` (controlspace).

## The physical lock and connection (`SwitchedJointSleeveMechanism`, `custom/sleeve_mechanism.py`)

A switched joint is locked and connected by ONE part: a three-position sliding dog sleeve on the joint's input
shaft, between a ground ring fixed to the link (the lock) and a drive ring turned by the shared unit (the
connection). A spring pushes it into the ground ring, an actuator toward the drive ring: home = locked, middle =
locked and connected, full stroke = connected. The two engagements together are longer than the stroke, so the
sleeve is never in neither ring and the joint cannot be free.

`check()` and the door `robot-mounts-sleeve-check` say whether a stated sleeve is sound: dog shear, bearing and
bending from the material model's yield strength; the flanks' axial push against spring and actuator with the
material model's friction; the torque the lock holds with no power and the connection carries; up to what load the
lock can be pulled out; the window in which the joint must rest for the lock to enter; the play when locked; how far
a joint can move if power is lost; and whether the mount row claims more than the sleeve gives. `SleeveSelector` is
the twin's selector made of such sleeves, so the controller's order is run against the travel and the lock places.
No sleeve is seeded: its numbers come from a drawing.

    cd modules && PYTHONPATH=.:.. python3 -m robot_mounts.sleeve_mechanism_selftest

## Swappable controllers (`RoboticArmController`, `custom/arm_controllers.py`)

The arm's state and how it is measured stay the same; what is swapped per task is the controller: the axes it
commands, the loop design on each, its rates, the ACTIONS it offers and the state that is its own. A row whose scope
is every axis and that offers every action is the single large controller the swappable ones are compared with.

- `ArmControllers.activate(name)` changes controller only when every axis either one commands is at rest and no
  shared drive unit of theirs is changing joint or in fault. Everything is checked first; designs are loaded only
  where they differ; a change that fails part way is undone and the old controller stays.
- `act(action, **params)` turns a defined action of the active controller into goals for a device agent. An action
  is a stated LINEAR map from its parameters to changes of the axes' desired places, with the range where it holds
  ("move the head 3 mm left" taken at a pose); outside it, or outside a loop's travel, it is refused.
- A controller's own state is kept while another is active. `RoboticArmState.controller_json` says which is active.
- Loading a design on a running loop is `controlspace` `load_design`: built for the twin only, and a real drive unit
  is refused rather than relabelled. The device's side now exists (controlspace cs-12: an interpreter and loader in
  firmware generated over the HAL, taking a design as `ControlProgramPart` objects), but the gateway does not send
  programs through it yet. A command sent straight to a
  loop outside the active scope is not refused at the gateway.

    cd modules && PYTHONPATH=.:.. python3 -m robot_mounts.arm_controllers_selftest

## Swappable heads (`RoboticToolCoupling`, `RoboticToolHead`, `RoboticToolStation`, `custom/tool_heads.py`)

The head of an arm is swapped for a compact screwdriver or a drill, and used docked into a jig (Dustin 2026-12-29).
It builds on the shelving plan's "Tools at jigs": the arm carries, the jig's dock holds, a vice presses (D-mfc-7); the
arm lets go during the press and heads are swapped whole from a rack on a kinematic coupling (D-mfc-8).

| Row | What it is |
|---|---|
| `RoboticToolCoupling` | the place on the arm where a head is taken and let go: the link and face, the two halves' masses, the lock (kind, does it hold without power, what it holds), the lines that pass to the head |
| `RoboticToolHead` | one head: kind, mass and centre of mass from the face, the working point, the spindle axis, WHERE ITS ENGINE IS (`in-head`, `at-station`, `none`), the drive unit by name, the ratio to the bit, what the work asks at the bit, what it needs fed to it (`electrical_json`) |
| `RoboticToolStation` | where a head sits without the arm: a rack pocket or a jig's dock; its lock and what it holds, whether it reports a seated head, whether it has a drive unit or feeds a seated head |

A drive unit is named, never described: its mass, torque and speed are given by hand, as for a mount.

- `carried(coupling, head, unit)`: every mass that rides on the coupling's link and where. A mass not stated makes the
  total unknown, never lighter. `materialsScience.arm_samples.from_mujoco(..., carried=...)` puts those weights into
  an arm's sample set, so "can this arm carry this head" is the sample set made again.
- `spindle(head, station, unit)`: torque and speed at the bit from the unit that turns it, against what the work asks.
- `reaction(torque, coupling, station, ...)`: who takes the running spindle's torque (x 1.25, shelving's declared
  factor): the dock's lock, or with no dock the coupling's lock and the arm's joints.
- `hazards(...)`: in words. Among them: **a head whose engine is in the head and fed only through the coupling cannot
  be let go of while it runs**, which D-mfc-8 asks for. Either the dock feeds the seated head, or the engine is fixed
  to the dock and the head is a bare spindle (`at-station`: the arm then carries no engine and no line for one).
- `engine_choice(coupling, variants, station, scenario, units)`: the engine's place is chosen per scenario (Dustin
  2026-12-29), with both kept as variants of one tool: each variant's result for that dock, torque and whether the arm
  lets go, and the pick, which is the passing variant the arm carries least with. Nothing is picked from an unknown.
- **Heads in series** (a wire feed; Dustin 2026-12-29: the guide is always there, the stripper and cutter in series
  with it): a head names the head it is fitted onto (`stacks_on_ref`) and is measured from that head's stack face.
  `carried_stack` gives the whole stack's masses on the link. `wire_feed(coupling, heads, wire)` checks the order
  (guide, strip, cut), gives the sequence of one feed (feed through the guide, strip briefly, cut) and whether the
  wire passes every way through: the coupling's `passage` line and each head's `passage_json` (bore wider than the
  wire, lip no tighter than its least bend radius). A head marked `always_fitted` is never put down. The cut falls
  INSIDE the bared length (`cut_place`), so the laid piece ends bare and the next starts bare; where in it is stated
  per feed, and the answer gives how far to feed between strip and cut. The feed sits on its OWN coupling on the link
  before the hand (link 6 on OpenArm), so the wire does not cross the last joint; `sampler_loads` puts several
  couplings' loads into one arm sample set. A wire the arm's twist joints turn (`needs_swivel`) must be able to turn
  freely in some way through (`swivel` on a passage), or the spool must swivel instead. The `Changer` changes the outermost head of a stack at a station
  (`top_off`, `top_on`), the rest staying on the arm: another cutter for another wire kind.
- `Changer`: the state of one coupling and its stations and the only order allowed. A head is at every moment held by
  the locked coupling or by a station; the spindle runs only where its torque is taken and its engine is fed;
  `power_lost()` says what would fall.

`custom/tool_scene.py` puts a `Changer` on controlspace's `ArmScene`: a station is a pose of the arm, the arm does not
leave while a station and the coupling both hold a head, the world is told what rides on the arm after every change,
and each head with an engine has a spindle loop that is a timed loop like a joint's.

`custom/tool_task.py` runs a task on the tool scene step by step and measures it: each step's time, and per joint
the time moving, the peak speed and the rms and peak drive torque; the spindle's running time, torque and turns.
These are the orchestration's figures the physics side builds duty, heat and supply on (division of work, Dustin
2026-12-29). A lock closing or a head seating has no duration unless the caller states one (`dwell`): a missing one
is named and the task's time is then a lower bound. `feed_steps` gives one feed of a wire as timed steps.
A step can be a tool path: `materialsScience/arm_path.py` turns a path of the tool point (a polyline) into joint
poses, each solved from the one before so the arm goes along it as one motion or the path is refused where it cannot;
`ArmScene.follow` / `ToolScene.follow` go through such a list. With `TOOL_TASK_REPORT=1` the OpenArm selftest prints
the driver task at three move times, long reaches of the first two joints, and a wire laid round a made-up test
assembly.

### One board at a dock, a program per head (rm-head-10)

A station's engine serves several heads, so its board cannot have ONE spindle design compiled in.
`tool_spindle_board.build_dock(dock, rest, heads, ...)` builds one firmware project for the dock: the `rest` design is
compiled in (what the board runs with no head docked, and off after a restart), and each head's spindle design is a
program kept in a stated slot of the board's kept library. The sensor (or encoder), the drive and the pins are the
board's, so every head's design is held to them. `DockBoard`: `prepare()` keeps each program in its slot (sent only
where the slot does not already hold it at that revision), `dock(head)` runs that head's program from its slot
(nothing is written; the loop must be off), `undock()` goes back to the rest design. With no head docked a command
is refused. After a power cut the programs are still in their slots and the board comes back off.

    cd modules && PYTHONPATH=.:.. python3 -m robot_mounts.tool_dock_board_selftest

In a `ToolScene` every head of the dock gets its own view of the one board (`DockBoard.loop_for(head)`). The board
does not sense which head sits in its dock: the host knows it from the changer, and turning a head's spindle on is
what tells the board (the head docked before is left, this one's program run from its slot). Those exchanges are counted
at the line's speed and are on the world's clock: the board stands that long (37 to 45 ms in the selftest, at a
1 kHz tick and the selftest's line speed) before the "on" that follows reaches it. A stopped board's time now passes in the scene (`idle`), so the "off"
still on its line reaches it; and a start the loop refuses leaves the loop off.

On the chip (`tool_dock_board_avr_selftest`, board engines image): the dock project builds for the ATmega328P
(25,258 bytes of flash, 1,482 of RAM); with no head docked and nothing kept the board itself refuses a speed and
answers "empty" for a slot, as the model does; after a restart it is off. Keeping and running a program from a slot
on the chip is controlspace's proof (same C).

**The host goes silent (cs-19).** A board built with a host-silence limit (`host_silence_periods` in its link) turns its
loop off when it has heard nothing for that long. `BoardSpindle` / `DockBoard` keep a running spindle on by saying the
last command again at half the limit (`repeats` counts them), so one repeat lost on the line does not stop the work.
`host_dead = True` models a host that is gone: nothing more is sent. `fault()` then reports a loop this host turned on
and the board turned off by itself; turning it off (a `finish`) clears that, and nothing is latched.

### Wire routes (rm-wire-1)

Dustin 2026-12-29: the wire is usually laid round the ASSEMBLY, "since the wire is usually something that is a part of
the assembly and must be held in its proper place indefinitely". `custom/wire_route.py`: a route is a list of points
ON the assembly, in its own frame: `terminal` (an end of the wire is fixed), `holder` (a named part of the assembly
holds the wire) or `bend` (the wire only turns, round a stated radius). `check(assembly_ref, wire, points,
max_unheld_span_m, span_source)` says whether the route is FINISHED: both ends at terminals, every holding point
keeping the wire with no power and no tool, every bend no tighter than the wire's least bend radius, no stretch
between holding points longer than the stated span. `tool_points` puts the route in the arm's frame for a stated pose
of the assembly and a stated standoff; `lay_steps` gives one path per stretch and a stop at each holding point. `plan_steps` gives the lay as steps of the orchestrator's plan (`assembly_orchestrator`
`ao_plan` / `ao_tools`), for a finished route only: an unfinished one, or one with a figure not stated, is not laid,
and an arm that would outrun the wire feed is refused. The
holders' mechanical design is the physics side's: here they are only named.

    cd modules && PYTHONPATH=.:.. python3 -m robot_mounts.wire_route_selftest

On the OpenArm v2 model with the plan's benchmark driver (0.31 kg, 5 N m; `tool_scene_mujoco_selftest`): the arm
carries it at every pose of its sample set (no joint above 46 % of its effort with the 1 kg payload as well); taking
it moves the arm 0.015 rad for a moment; at the dock none of the spindle's torque reaches the arm; with no dock the
arm at that pose could take 5 N m (worst joint at 86 % of what it has left) but is pushed 0.083 rad while the screw
seats, which is the case for the dock. The maker's model does not separate the hand from the wrist link, so there the
head is taken at the hand and no coupling part is added.

Not modelled: the approach into a seat (contact), the time a lock takes, a head's own inertia, the coupling's and the
dock's stiffness, wear and dirt on the seat. No coupling, head or station is seeded: none is designed yet.

### The spindle's loop as firmware (rm-head-9)

`custom/tool_spindle_board.py` builds a head's spindle design as the general HAL firmware (controlspace's C-atom
`run-control-loop:interpreted`, the design compiled in as the board's core controller), so the loop exists for any
board the HAL answers for. `build(head, design, soc, pins, knobs, caps, sensor, drive, link, baud_op, store)` refuses
what cannot work (a sensor that cannot read the speed the design may be asked, full duty below the design's torque
limit, both ways with no direction pin, an output with no stated limit) and says what one step is worth: one
converter code in rad/s, one duty step in N m. `BoardSpindle(built)` is that board in a `ToolScene` in place of the
idealised loop: speed through the converter, torque through the PWM duty, commands as frames at the line's speed.

Rules taken: after a restart the spindle's loop is OFF. The speed comes from an encoder (`encoder=`, controlspace
cs-18: the open joint design's absolute angle encoders on three pins; `BoardSpindle(built, angle=fn)`) or from one
analogue signal (`sensor=`); encoders that only give edges are not read yet. What full duty means is the drive
unit's and is passed in with its source.

Measured (selftest numbers, not a drive unit's): on the simulated ATmega328P the project takes 25,292 B of flash
and 1,486 B of static RAM; a stalled spindle told 20 rad/s rests AT its 1 N m limit (full duty). Until 2026-12-29
it rested at 0.978 N m: the pid block recomputed its output from the held integral, up to one addition short of the
limit. The block now gives the limit itself while its integral is held (controlspace, all of its implementations).


    cd modules && PYTHONPATH=.:.. python3 -m robot_mounts.tool_heads_selftest
    cd modules && PYTHONPATH=.:.. python3 -m robot_mounts.tool_scene_selftest
    cd modules && PYTHONPATH=.:.. python3 -m robot_mounts.tool_spindle_board_selftest
    # on the simulated chip: see the top of tool_spindle_board_avr_selftest.py (board engines image)
    cd modules && ARM_MODEL_ROOT=<dir holding openarm_mujoco> PYTHONPATH=.:.. python3 -m robot_mounts.tool_scene_mujoco_selftest

## Doors

`robot-mounts-tool-head` (one swappable head: carried, engine, reaction, hazards), `robot-mounts-check` (one mount; with the unit's torque and speed at its shaft, those at the axis),
`robot-mounts-arm` (every mount of an arm; shafts for axes, or axes for shafts) and `robot-mounts-shared-unit`
(the joints of one shared unit: locks, hazards, the steps and time of a list of moves). All read-only.

## Not yet

No mount is seeded (no built arm's figures have a source yet). The drive unit's own figures are passed in by hand
until the analysis `motors-drive-control-numbers` is on a branch this module can read. The gateway still takes
one unit's shaft as one axis: an arm is commanded in its loops' units (shaft angles), not yet in axis angles through
`arm_map`. And it wants one bus node per loop, where a real shared unit is one node behind several joints.

    cd modules && PYTHONPATH=.:.. python3 -m robot_mounts.robot_mounts_selftest
    cd modules && PYTHONPATH=.:.. python3 -m robot_mounts.mount_control_selftest
    cd modules && PYTHONPATH=.:.. python3 -m robot_mounts.arm_state_selftest

## Our own screwdriver (`custom/open_driver.py`, 2027-01-01)

One core (motor block, three planetary stages, clutch, spindle), two forms. In the second and third stage the ring slides: forward it stands in the case and the stage reduces, back it is held to the planet carrier and the stage turns as one. A spring
ball keeps it there without power. The fork of each ring comes out of the case as one pin: a thumb slide moves it in the hand-held form, two solenoids (one up, one down) in the robotic one. Everything else is the same part. All four patents behind it have run out (named in the file).

The datapoint asked for first, hand-held with four of our motors straight behind the gears (motor figures simulated by econ; clutch, spindle, grip, board ASSUMED weights): 3.7 kg, 270 mm long, 80 across; M3 x 10 in 2.9 s, M4 x 16 in 4.2 s, M5 x 20 in 9.0 s, half a second a
change of gear, 15 % of the torque while running in and 45 degrees from loose to tight being ASSUMED. The control must bring the motor down to about 930, 1470, 2070 a minute (M3, M4, M5) before the head seats, in any gear, or the turning rotors overtighten the screw.
BUILD FIRST: the block of TWO motors as econ has drawn it (`motors/custom/gang_block.py`), two more of the same parts added later. With 3 A for the seconds of tightening: 8.5 N m sure in the lowest gear (M5 asks 6.0) with two phases at once, see below, 2.2 kg, 196 mm, 75 across; M3, M4, M5 in 2.6, 3.5, 8.4 s. Four, set as two like pairs: 17 N m, 3.5 kg, 262 mm.
Each motor has its own driver: two rotors set alike on one driver are sure of 7.0 N m, but of 5.8 with the disc 1 degree off. The current limit protects the screws, and with four motors the teeth: at the peak of 3 A their margin is 1.7, so four are to be held below 3 A in the lowest gear.
HEAT: motors side by side cool less than one alone. Without end the lowest gear holds 2.3 N m with two motors, 3.3 with four (not 6.5 as first given); for the seconds of a screw 8.5 and 17 stand. At full current all the time, two motors: an M5 every 40 s for ever; four, held back by the inner ones: every 66 s.
Gears and ring: econ's row gbx-driver-switched-96. The ring must let go of the case before it meets the carrier. The solenoids of the two rings go on opposite sides of the case. Open: how the tool knows that the head is about to seat, rotor sensor, heat at the hand, clutch, the sliding teeth's strength, electrics.

### The hand-held form (`custom/open_driver_hand.py`)

Gear case (58 across, aluminium) on the block's front cap with six M3; grip under the balance point, in the rims of both caps; a cover over the block's back end (the block is closed all round by its own rings; only the wires' two slots on top want covering). Two motors: 2.4 kg, 196 mm, 75 across; the wrist holds 1.8 N m pointing down, 86 N at the hand
at 7.5 N m, so a second handle on the case for M5. Four motors: 3.7 kg, 262 mm. Weights of clutch, spindle, slides, sensor, grip with board are ASSUMED.
- One thumb slide a ring, upper left and upper right: on one side their covers would meet (4 mm short). Both back = fast, one forward = middle, both forward = strong.
- TRIGGER AND SLIDES HOLD EACH OTHER. The trigger lifts a fork into a notch of each slide: while it is pulled no slide moves, and with a slide half way it cannot be pulled. A switch on the slide would be too late: the rotors take about 0.32 s to stop, the ring lets go after 2.5 mm.
- Not shut out: a slide moved within that third of a second after the trigger is let go. Open: strength of case and fork, spring ball, springs, bit holder, clutch, cable and supply (36 V from outside first).

### Rotor place and seating (`custom/open_driver_control.py`)

A steel disc with four teeth and ONE row of three yes/no sensors tells the rotors' place to 15 degrees from standstill, for both motors and both ways of turning. All on or all off means a broken sensor.
THE RULE: each phase is on from 45 degrees before its aligned place to it, so for half the time two phases pull at once. M5 asks 6.0 N m; two motors are sure of 8.5, with the disc 1 degree off 7.2, 2 off 6.1, 3 off 5.1. Each driver must carry two phases, 6 A. One phase at a time gives only 6.7 and would need a second row of sensors to take screws out.
Stopping puts up to 8 J (two rotors at 5400 a minute) partly back into the supply: the board needs a brake resistor or a battery that takes it. The share is not worked out.
A screw whose length nobody gives: run in only so fast that the tool can still stop once the torque rises: two motors M3 x 10, M4 x 16, M5 x 20 in 5.5, 5.5, 11.8 s (told the length: 2.6, 3.5, 8.4), with 45 degrees from loose to tight and notice at 40 % of the torque ASSUMED. Not here: switching on earlier at speed, the sensor itself, a tight thread that looks like a seated head, firmware.

### M8 and wood screws of 8 to 10 mm (Dustin 2027-01-01)

What is above stops at M5; this is the target now. A THIRD SWITCHED STAGE (`STAGES_M8`, econ's sizing): same teeth, four planets, suns and planets those of the other stages two side by side. Gears 6, 24, 96, 384 to 1. Two motors: 33 N m sure (M8 class 8.8 asks 25), 14 a minute; M5 x 20, M6 x 25, M8 x 30 in 8, 10, 28 s; 3.2 kg, 224 mm with a side handle.
- Wood screws: drive-in torque not known; at the most an approval allows (15 and 27 N m) a turn takes 4.3 s with two motors; with four 1.1 s for 8 mm, 4.3 for 10.
- econ has drawn all gears: 0.59 kg of steel, half as much again as the gear tool had estimated (every gear weight here is raised by that), 76.5 mm from the front cap to the clutch.
- econ's row gbx-driver-switched-384; a steel ring in the case takes the third ring's dogs, the case is 68 across there.
- Shift the FRONT ring first: then the small teeth of the stages before see less. Gear number = how many slides are forward.
- The hand: 286 N at the grip alone for 25 N m, 83 N at a side handle 300 mm out. The side handle is part of the tool, clamped on the gear case; the top gear is given free only when asked for, with its own current limit.
- Limits near: a 6 mm bit on a 1/4 inch shank takes 43 N m, the peak is 39. Four motors must be held to half the torque in the top gear. 
- STRENGTH at the 39 N m peak (`custom/open_driver_strength.py`, hand formulas, what the materials bear ASSUMED): bit 1.4 times, grip's screws 1.3 if the grip held it alone (6 mm of thread in the cap are needed, 4 would strip), side handle of aluminium tube 25 x 2.5 and its clamp 3.3, spindle 14 mm 4.3. Held to what an M8 asks the bit has 1.9: so the top gear's current limit stands at 25 N m sure, not at full current. Shock and fatigue not looked at.

### Which screwdriver: variants to choose from (`custom/open_driver_split.py`)

Dustin 2027-01-01: one slower gear is fine; also four motors in two boxes, one each side; choose by need, resources and what a robot can carry. All variants use the same motor block, switched stages and spindle; `variants()` gives the table, `choose()` what fits and why the others do not.

| | hand / robot kg | long mm | to the side mm | M5x20, M6x25, M8x30 s | 8, 10 mm wood s a turn | coils, drivers |
|---|---|---|---|---|---|---|
| two motors, to M5 | 2.5 / 2.6 | 196 | 38 | 8.4, no, no | no, no | 24, 2 |
| two motors, to M8 | 3.2 / 3.0 | 224 | 38 | 8.4, 10.3, 28 | 4.3, 4.3 | 24, 2 |
| four in line | 4.4 / 4.2 | 290 | 38 | 3.7, 8.5, 9.7 | 1.1, 4.3 | 48, 4 |
| four, boxes beside | 4.9 / 4.7 | 136 | 110 | 4.7, 6.1, 15 | 2.1, 2.1 | 48, 4 |
| four, boxes behind | 4.8 / 4.6 | 230 | 76 | 4.7, 6.1, 15 | 2.1, 2.1 | 48, 4 |

- The boxes drive one wheel by spur gears, 3 : 1 in place of the first stage's 6 : 1: every later stage sees what it sees with two motors, so four motors at full current cannot break them. Four in line have to be held to half the torque in the top gear. Cooling (econ, rough): 5.2 W a motor with air all round a box, 3.8 with half its rim covered, 3.4 for an inner motor in line: M8 x 30 about every 71 to 97 s for ever; a hot gear case is not counted.
- Boxes BESIDE: 38 % easier to swing than four in line, three times harder to jerk round by the screw, but 221 wide. The slides must sit on top (60 and 120 degrees), the boxes cover 30 and 150. Boxes BEHIND gain little.
- Robot weights: solenoids and coupling ASSUMED 0.5 kg. NONE can hang on the arms compared in assembly_orchestrator, which are sized for 0.5 kg at the hand: there the motors must stay in the base and drive by cord, or the arm be bigger.
- Not done: housing, noise of the spur gears (econ expects more than from planetary ones), cooling of boxes. econ checked the spur teeth in steel: margins of 15 and more.
- econ's caution: if only three of the last stage's four planets share the load, its margin of 2.3 falls to about 1.7; the last sun floats on a loose toothed coupling.

### The screwdriver upright over a jig (`custom/open_driver_dock.py`)

Dustin 2027-01-01: for the robot probably the tool with two motors in line; where more force is needed no arm holds it: a jig aligns the work and the screwdriver goes straight down into a dock, moved by a lift under the plate at the top of the work space.
- Two upright posts on the jig, 16 mm, 120 mm apart, guide the tool and take its torque: 39 N m at the peak is 328 N and 73 MPa a post, 0.12 mm of give. The torque runs tool - posts - jig - work - screw and back, so plate, gantry and bench see none of it IF the work is held in the jig and the tool hangs free by about 2 mm and 2 degrees.
- It finds the posts from 2 mm and 2 degrees off (4 mm at a post; the points catch 7). How well the plate really finds its place is NOT known.
- RUN IN MUJOCO (`custom/driver_post_entry.py`, 3 kg tool, friction 0.2, hanging at 1 N/mm and 2 N m/rad, both ASSUMED): it finds its posts from 7 mm off, not from 8; turned by 4 degrees with 2 mm; leaning by 3 degrees with 2 mm, pressed with the whole 50 N. 2 mm, 2 degrees turned and 1 leaning at once go in by the tool's weight alone.
  IT MUST HANG LOOSE: at 20 N/mm the same errors jam it. Once in, of 39 N m about 0.003 reach the lift. Posts and bushings are rigid there and nothing is worn or dirty.
- The lift: one of our motors, 6 : 1, for 80 N. A Tr8x2 thread may run down without power (holds only from friction 0.09); Tr8x1.5 from 0.064. A brake or lock all the same where people reach in.
- Height: M8 x 30 needs 424 mm from the top of the work to the plate. A screw every 26 s (M5 x 20), 28 (M6 x 25), 46 (M8 x 30) with the way down and up, without bringing the screw.
- Only upright screws: others need the work turned (`shelving` turning cradle). Not done: how the screw gets there, a sensor for "in the dock", bending of plate and bars, clamps that hold the work against 39 N m.

### A flat head for screws no straight screwdriver reaches (`custom/offset_head.py`, `custom/offset_head_cad.py`, 2027-01-02)

Three spur gears side by side, one to one and the same way round: the screwdriver stands 50 beside the screw, the head is 19 high and 25.25 wide at the screw, 0.305 kg with bit, bar and stop. Made for 12 screws of Bill the Bootstrap Mill (4 M6 in a pocket 29 wide, 8 M4 inside the sensor mounts).
- At the 10 N m of an M6 the weakest part, the middle gear's bronze bush, bears 1.6 times what it gets, the teeth 2.2 (gear steel 600 MPa, bronze 40 MPa ASSUMED). NOT for M8: the screwdriver must be held to 10 N m while the head is on, its full torque of 39 would break it; how, below.
- THE SCREW COMES IN ON THE BIT, no feeder in the pocket: a cup of thin spring steel (`cup`, 20 fingers, 0.28 wall) holds its head, 3.2 times the weight of an M6 x 40 and 13 times an M4 x 16 at the loosest. It turns freely on the bit's neck: fixed to it, it would turn the screw along and the bit would not find its recess. Press in the tray: 10 N, IF the tray's seat grips at least as well as the bit's end (up to 1.4 times more slippery is allowed; line it with rubber). A level M6 x 40 hangs 0.9 at its tip: aim half of that high, then 0.66 off is still caught (M4 x 16: 0.4). One bit with cup for M6, one for M4.
- THE STOP (`stop`): the press on the bit acts 50 beside the screwdriver and wants to tip the head. A round plate on the head meets a ring at the front of the screwdriver's case; three leaf hooks snap into the ring's groove, two pins set the angle in steps of 15 degrees and take what the gears lose. Holds 50 N of press 1.5 times, 55 N on and up to 79 off: the lift's 80 is just enough, a rack must hold the head.
- IT CANNOT BE BROKEN BY THE SCREWDRIVER'S TORQUE (`custom/offset_head_guard.py`): the head's two pins push a loose plate in the nose ring back by 3.5, and rods on it keep the third sliding ring out of the case. That shuts the lowest gear (39 N m) without electricity; what is left peaks at 10.1 N m at full current, which the head bears 1.6 times. A head put on with that gear in does not go home.
  Three yes/no steel sensors on the plate: two say "no head", one "head home", any other reading is a fault and nothing turns; no one or two broken sensors hide a head. At the rack the reading must change each time.
  THE LOCK DOES NOT HOLD THE SPEED: rotors at full speed would put 22 to 24 N m on it as the screw seats (17 with the magnetic clutch, below). The firmware must slow to 570 a minute of the motor (M6) for the last half turn: 5 s, 11.6 N m at most, 1.4 times to spare. M6 gets 8.5 N m for sure, not the full 10; M4 2.2 of 3.
  Open: the firmware itself (its rule, run on a model: below). The clutch is no longer in the rods' way: it sits before the gears. An M4 bit breaks in the M6's gear: only the head's place in the rack, next point, tells which it is.
- ITS PLACE AND THE SCREWS' (`custom/offset_head_rest.py`): a fork whose two tines stand in grooves of the head's plate, left and right of the screwdriver's axis: pressing on (55 N) and pulling off (79 N) tip nothing. Out of it with a level move of some 24 mm. The grooves of the M6 and the M4 head lie 1 mm apart in height: 0.7 of steel stops a head from going into the other's place, so the place tells which head it is.
  The tray: screws head up on soft rings, 13 apart for M6, 10 for M4. The cup's fingers flare out at their ends and find a screw from 0.83 off; without the flare it was 0.15.
- BETTER THAN A TRAY: A RAIL THAT FILLS ITSELF (`custom/screw_rail.py`): screws hang by their heads in a slot sloping down by 30 degrees, a rocker with two pins lets one at a time slide to a stop, where it stands upright and alone for the cup. Run in MuJoCo with M6 x 40 and M4 x 16 at friction 0.1, 0.2 and 0.3: every one of 30 arrived, upright, within 1.5 s, under 0.6 from where the cup aims, which leaves the arm some 0.5. Without the gate the cup would land on the next head; without a strip over the heads small screws jumped out on a steeper, slippery rail.
  Open: getting loose screws onto the rail the right way up, the rocker's drive, dirt and burrs. At the stop the seat is steel: it holds the screw while the bit seeks only if the bit's end is no more than 1.4 times rougher.
- CUP AND HOOKS LAST WITHOUT END by textbook figures for hardened strip of 1700 MPa (`lasts`: cup 1.47 for M6, 1.24 for M4, hooks 1.16 times), all ASSUMED, none tested; the first shapes, fewer fingers and shorter hooks, stood at 0.96 to 1.08.
- `offset_head_cad.py` draws 26 parts in FreeCAD (FCStd and STEP), with the bit for M6 or M4: each one sound solid, none cuts another; 0.306 kg with the stop, and 0.147 for ring, loose plate and cover on the screwdriver; the ring takes the place of its case's front wall. The press on the bit goes into the one-piece body, the lid only holds the lower journals.
- TIGHT: 0.3 between head and the sensor mount's wall. The arm must place it that well, or the wall guides it.
- Not done: changing bits by itself (one head each for M6 and M4 instead), a hopper before the rail, grease, wear, making the thin case (1 mm walls, ASSUMED milled or printed in steel). Nothing built.

### How the screw seats, the clutch, the firmware (`custom/open_driver_seat.py`, `open_driver_coupling.py`, `open_driver_firmware.py`, `driver_seat.h`, 2027-01-02)

- THE CLUTCH IS MAGNETIC: two discs of ferrite magnets, 34 across, 6.8 long together, 27 g, between the motor and the first sun. Above 0.12 to 0.165 N m (60 and 10 degrees) the magnets slip and the rotors are cut off. Before the gears it needs a three-hundredth of what it would behind them. The formula agrees with a field solved on a grid within 10 percent; the share lost at the ends (0.8) is ASSUMED, no measured coupling compared.
  In econ's drawn gearbox: there is room; the motor's shaft end (5 across, 14 long in place of 7) runs on through disc 2 into the first sun, which needs no bearing of its own; a greased washer of 0.8 between the discs takes their pull of 22 N, and its friction damps their swinging. The gears begin 7.1 further forward, the third sliding ring's face stands at 83.1; the lock's rods are 32 long behind the nose ring. Disc 1 sits on a flat of the shaft, close fitting; gears off, it slides off.
- THE CONTROL IS TOLD ONLY THE ROTOR DISC'S 15 DEGREE STEPS, no speed, no current, no screw length: an observer makes speed and load of them. As the load rises it slows down, and stops tight. On the model, joints from stiff (20 degrees from loose to tight) to soft (90): M4 2.6 to 2.7 N m, M6 10.2 to 10.6, M8 27.5 to 30.1 (asked: 3, 10, 25). Running in: 1200, 3000, 3000 a minute of the motor.
- HOT: at full work without end the front cap stands some 50 degrees over the room (econ). At 80 the magnets hold a tenth less: with a sensor on the cap the control asks 0.90 of the torque (`command_most`, the magnets taken as 10 warmer than the sensor, ASSUMED) and nothing slips. The sensor's hole is drawn in the cap's rim, at the wires (econ). Without it, 2 of 36 runs slipped at the very end.
- IF THE CONTROL RUNS AWAY at full speed and torque, M6 sees 17 N m instead of 22, M4 5.1 instead of 9.6: teeth and bit of the flat head hold (M4's bit by 3 percent, in a cold tool), its middle bush is at its limit. M8 in the lowest gear: the coupling helps little, 58 N m would pass.
- Faults it finds: nothing holds (slipping magnets, bit out), never tight (stripped thread), too long, a broken disc sensor or a missed step. After "nothing holds": come to rest, drive once more; a screw that was all but tight then ends tight at once.
- THE FIRMWARE: `driver_seat.h`, whole numbers of 32 bit, 64 bytes of memory or so, no hardware inside; compiled here and run on the same model it ends every screw as the Python does, torque within 10 percent, overflow trapped. Never run on a chip; the board around it (pins, PWM, current, temperature, orders) is not written.
- Open: torque against current, springiness of gears, grease and wear of the washer. Nothing built.

### The screwdriver that tilts to level (`custom/open_driver_tilt.py`, 2027-01-02)

- A post from the gantry's lift ends in a fork; the tool (2.8 kg, 218 long with the magnetic clutch) hangs in it at its balance point, which lies at the motor block's front cap. So one of our 0.7 motors through 96 : 1 tilts it in half a second, flat head and all, 1.9 times to spare; then a pin holds it, down or level.
- On Bill the Bootstrap Mill it reaches EVERY level screw a straight tool can: 130 of 142, each when its turn comes, with bits of 10 to 50 mm; 10 of them need the work raised by up to 21 mm off the bench. The other 12 are the flat head's.
- LEVEL, NO POSTS TAKE THE TORQUE: 10 N m of an M6 and the press of 50 N put 27 N m on the gantry at the top of a post of 500 mm. Post and gantry together give little: `assembly_orchestrator` `ao_bridge_stiff.py`.
- Open: turning the post to the four sides and its lock, wires over two joints, stub shafts in econ's front cap. Nothing built.

### Big bolts from the gantry, 2 to 8 motors (`custom/open_driver_big.py`)

Dustin 2027-01-01: a moving robot arm takes two motors at most (`choose(carrier='arm')`), more hangs from the gantry; straight down also with 4, 6 and 8 motors for bolts of high tension.
- MOTORS GIVE SPEED, THE HEAD GIVES TORQUE. First gears of 6, 3, 2, 1.5 to 1 for 2, 4, 6, 8 motors, so the switched gearbox stays the same part. Behind it none to three heavy planetary stages of 4 : 1, always working: 32, 125, 491, 1926 N m sure.

| class 8.8 | N m | heavy stages | square mm | 2, 4, 6, 8 motors, s |
|---|---|---|---|---|
| M10 | 48 | 1 | 10 | 30, 15, 11, 9 |
| M12 | 83 | 1 | 12.5 | 97, 49, 33, 25 |
| M16 | 200 | 2 | 20 | 137, 69, 46, 35 |
| M20 | 390 | 2 | 20 | 444, 222, 148, 111 |
| M24 | 675 | 3 | 25 | 547, 274, 183, 137 |
| M30 | 1350 | 3 | 40 | 1892, 946, 631, 473 |

- Seconds for a bolt screwed in three times its thickness at 15 % of the torque, ASSUMED; running the nut down first with a light tool saves most of it. Weights with 0, 1, 2, 3 heavy stages, gears alone: two motors 3.0, 3.8, 6.6, 18.2 kg, each pair of motors more about 1.7.
- Examples (`EXAMPLES`): car wheel nut 205 N m, truck wheel nut 645, M30 class 10.9 1900, helicopter mast nut up to about 6800 (fourth heavy stage, some 46 kg of gears). None needs 16 motors; 16 only make it quicker.
- Torque says little about a bolt's tension, most of it goes into friction; the largest bolts are pulled by hydraulic tensioners instead. The first heavy stage is reckoned by econ (77 across, 39 long, 0.75 kg, margin 2.5), close to the cube root; its square must be 12.5 mm, its sun and planets hardened. Posts stand 300 apart here, not the 120 of the M8 dock. Not done: the two larger stages (cube roots only), planet pins, cases, bearings, what holds work and nut against the torque.
