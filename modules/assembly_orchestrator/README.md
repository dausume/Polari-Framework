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

