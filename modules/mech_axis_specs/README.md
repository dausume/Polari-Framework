# Mechanical Axis Specs (`mech_axis_specs`)

Abstract axis schematics, sized from the loads they must carry (arc **mas**; suite
`AI-Notes/plans/MECH_AXIS_SPECS_PLAN.md`). Dustin, 2026-12-12: "define abstract schematics of linear rails and pulleys
and belts meant to move particular things with particular ranges of forces, and we match to models or geometries
likely to match it or can be proven to work".

## Rows

- **`MechMotionSpec`**: what one linear axis must move, as ranges:
  - mass, process force, cross force and guide friction;
  - incline and centre-of-mass offsets;
  - travel, peak speed and acceleration;
  - duty, and a life of at least one week (shorter is refused).
- **`MechAxisConcept`**: an abstract axis for a spec, with no part chosen:
  - the guide kind and count (profile rail or round rod with bushings) and their spacings;
  - a belt drive in the open-ends-clamped layout (drive pulley and idler, wrap angles);
  - the pretension factor and the static safety factor.
- **`MechConceptElement`**: one element (belt, drive pulley, idler, guide) and its load envelope, derived by `mas-derive`.
- **`MechCandidateMatch`**: one open candidate row against one element. Each carries:
  - its status, which is the worst of its checks: fails, unknown, derived-ok or proven;
  - the geometry, each capacity check with its margin, the gaps, and the proof test that would prove it.

## How the loads are derived

Every formula is an `EquationDefinition` row (`eq-mech-axis-*`, `eq-mech-belt-*`, `eq-mech-pulley-*`, `eq-mech-guide-*`,
`eq-mech-bearing-basic-life`), evaluated by the no-code executor. The code keeps only policy: it tries every corner of
the spec's ranges, refuses what it can't handle, and says what was not given.

- **Drive force:** F_e = m (a + g sin) + u mu (m g cos + N) + F, at every corner.
- **Belt:** pretension T0 = k F / 2, tight side T1 = T0 + F / 2, slack side T2 = T0 - F / 2.
- **Drive pulley:** hub load from T1 and T2 at its wrap, and torque F D / 2.
- **Idler:** sees the return strand on both sides, which reaches T1 when the force reverses.
- **Guide:**
  - load across the guide m g cos + N;
  - pitch, roll and yaw moments from the centre-of-mass offsets;
  - each moment turns into block loads when there is a spacing to make a couple; otherwise it stays on the block.
- **Life:** strokes and travel over the life.

## What can be proven today (open data only, D-mbl-6)

- **Idlers on open-rated bearings (F623, F624, F625, bd_warehouse ratings):** static C0 / hub load against the safety
  factor, and basic life L10 = (C / P)^3 against the revolutions over the life. Both are real pass / fail results.
- **Belts, pulleys and rails:** the needed tension, torque, tooth load, block load and moments are derived. Their
  capacity is unknown because no open source states it. Each gets a proof test: a static overload at the safety
  factor, and a continuous run of at least one week at the spec's worst corner.

## Locks (mas-7)

Dustin 2026-12-12: lift slowly with mechanical advantage, then "locking mechanisms allow them to hold it and use less
expensive systems to move it horizontally".

- **`MechLockKind`**: pin into an index hole, pawl and ratchet, self-locking screw or worm (derived); hook,
  spring-applied brake, wedge or cam (derivation owed).
- **`MechLockDesign`**: one lock for one spec: geometry, load-bearing and seat materials (MechMaterialOption), and
  whether it is spring-engaged.
- **`mas-lock-check`** checks the lock against the largest m g sin(incline) + process force:
  - **strength:** pin shear (yield / sqrt 3), seat bearing, pin bending, tooth bending and shear, pivot shear;
  - **self-locking margin:** mu' / tan(lead angle), using the dry friction of the material pair;
  - **fail-safe (D-mas-10):** a lock that does not hold by itself must be spring-engaged, or it fails;
  - **one-week hold:** derived-ok for ductile metals; unknown for polymers, wood and elastomers until creep data is
    held;
  - **catching a falling load:** the drop energy over one engagement pitch, proven by a drop test.
- **Material values:** textbook-prior yields are used, but named as gaps with a coupon test.

Example locks for the 25 kg lift (hold 245 N):

| Lock | Result | What holds it back |
|---|---|---|
| Two 6 mm steel pins | margin 98 | the drop test (4.9 J) |
| Printed PLA ratchet | margin 2.2 | creep |
| TR8x8 lead screw | **fails** to self-lock (1.25) | |
| TR8x2 lead screw | self-locks dry (5.0) | thread strength still owed |

## Next (plan)

- **mas-2:** our own capacity math, so more candidates can reach derived-ok:
  - belt tension member and tooth shear from material rows;
  - belt minimum bend diameter;
  - ball-guide static and dynamic ratings from contact mechanics on our own geometry.
- **mas-3:** proof-test result rows; a passed test makes a candidate proven.
- **mas-4:** turn a matched concept into a MechGantryDefinition, a MechAxisDriveTrain (motor and reducer) and its
  mechanical schematic.

Page: `/display/mech-axis-specs`. Selftest: `PYTHONPATH=.:modules python3 -m mech_axis_specs.mech_axis_specs_selftest`.
