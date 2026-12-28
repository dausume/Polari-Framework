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

## Doors

`robot-mounts-check` (one mount; with the unit's torque and speed at its shaft, those at the axis),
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
