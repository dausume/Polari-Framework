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

## Lift routes per scenario (mas-6 / mas-10)

Dustin 2026-12-12: "devise multiple routes so we can leverage them appropriately per scenario they are suited to".

**`MechLiftRoute`** is one complete strategy: lift, hold, normal lowering (powered or speed-controlled, D-mas-13),
passive speed limiter (D-mas-14) and catch absorber (D-mas-15), with a suited envelope (D-mas-16, a judgement). The
seeded routes are:
- screw jack;
- 2:1 belt with a counterweight, pin lock and shorted-winding brake;
- 4:1 block and tackle on a self-locking worm winch;
- scissor platform driven by a screw;
- lever / cam short lift;
- 1:1 belt with an eddy brake and pawl;
- hydraulic (deferred).

**`mas-route-plan`** (spec, continuous shaft power) writes one **`MechRouteFit`** per route and ranks the suited ones
by the least power that meets the duty. It derives:
- chain efficiency: screws and worms from their thread and dry pair friction; sheave passes q^n;
- work and time up and down: a counterweight cancels the shared weight, and a self-locking screw must be driven down;
- stroke time against the duty budget, and the power the duty needs;
- holding with no power;
- limiter damping and catch energy at the limited speed.

| Scenario | 10 W | 40 W |
|---|---|---|
| fast picker 3 kg, 20/min | belt + counterweight, belt + eddy | same |
| bin lift 25 kg, 6/min | none (~11 W needed) | belt 2:1 + counterweight |
| crate store 80 kg to 2 m | none | 4:1 tackle on a worm |
| shelf unit 300 kg, 30 mm | lever jack, scissor, tackle (~0.5 W) | same |

## Locks, second slice (mas-7b)

Every lock kind is now derived:
- **Hook:** Winkler-Bach curved beam plus bar bearing.
- **Spring-applied brake:** n mu F R / r at the load radius.
- **Wedge / cam grip:** self-tightening margin mu / tan(angle), and contact crush n mu sigma A.
- **Self-locking screw:** nut and screw thread strip.
- **Catch:** with a catch stiffness, the peak force w + sqrt(w^2 + 2 k E) is derived against the weakest strength.
  The contact energy comes from the passive speed limiter when one is fitted.

The 6 x 5 mm steel hook holds statically (x3.6) but fails the catch (1.71 < 2). A plywood-lined brake holds 660 N.

## Passive speed limiters (mas-10)

**`MechSpeedLimiter`** with **`mas-limiter-check`**. Two kinds:
- **Shorted motor windings**, from the MotorCatalogEntry's R, L, current and holding torque. The braking torque peaks
  at R / (p L) and then falls, so a load near the peak runs away. The check requires a margin of SF on that peak.
- **Eddy disc**, from the magnet row's B_r and the disc row's conductivity. The linear law is used only below half
  the critical pole speed.

Examples:
- LDO 42STH48 shorted: 3:1 fails (1.29 from the peak); 6:1 holds the 12 kg net fall to 1.7 mm/s.
- Hexaferrite on aluminium: direct on the pulley it fails (1.17 m/s); 4:1 stepped up it gives 73 mm/s.

## Sideways transfer and lift-lock-transfer (mas-9 / mas-8)

- **`MechRollingPair`** holds rolling resistance from open sources only: Wikipedia, CC BY-SA. A pair without an open
  value stays unknown and gets a pull test (D-mas-18).
- **`MechTransferRoute`** covers steel wheels on a track, ball carriages, pneumatic or PU casters and UHMWPE skids.
  **`mas-transfer-plan`** ranks them by power.
- **`MechLiftSequence`** with **`mas-sequence-check`** runs lift + lock + limiter + transfer on one shaft power. It
  enforces lock-before-transfer (D-mas-17) and writes the steps.
- Example: the 300 kg shelf is lifted 30 mm by the lever jack, held on four 8 mm pins and rolled on steel wheels
  (7 N), with every part derived-ok. On UHMWPE skids it needs 588 N to break away and fails at 10 W.

## Drive sizing and distributed drives (mas-11, D-mas-19)

Dustin 2026-12-12: "we can try and use multiple lightweight motors and force amplifiers in parallel ... we can
distribute the load if possible".

**`mas-drive-size`** (spec, route, motors, max_ganged, units) tries every catalogue motor that has a pull-out curve, x
motors ganged on one shaft x distributed lift units x gear ratio. It writes ranked **`MechDriveOption`** rows:
- **Torque:** the needed torque includes acceleration and the counterweight's inertia, and for a self-locking screw
  the torque to drive it down.
- **Speed:** the fastest safe speed is solved on the pull-out curve at SF 2. A screw is also capped at 80 % of its
  whirling speed, from its root diameter and its material's E and density.
- **Limiter:** a route that cannot hold itself uses the same motors shorted as its limiter, through the same ratio.
  Ganging raises the braking too, so the ratio falls.
- **Envelopes:** geometric height limits refuse an option. A judged mass or duty envelope (D-mas-16) is only noted.

**`mas-lift-capability`** (route, motor or points_json, ganged, ratios) asks the forward question: what can this
drive lift straight up on this route? Per torque point and belt reducer ratio it gives the lift force, the mass at
SF 2, the lift speed and the lift power.
- **Torque points:** a motor row's torque-speed curve, or `points_json` for a whole shaft (for example a simulated
  gang). Each point keeps its basis, so an intermittent rating is never read as a continuous one.
- **Routes:** any screw or pulley route. `mas-route-ball-screw-eddy` is a 16 x 10 ball screw; the belt routes lift
  directly. `lead_mm` and `pitch_radius_mm` override the route's values.
- **Kept unknown:** an untested belt, and a screw whose root diameter is not held (whirl speed). Screw buckling and
  nut load rating are not checked here.
- **Unpowered:** a ball screw and a belt back-drive. A reluctance motor gives no shorted-winding braking, so the
  route's lock and limiter must hold and slow the load.

**`MechScaleStudy`** with **`mas-scale-study`** sweeps a scenario over several masses. For each mass and route it
reports the fewest-motor, smallest-motor and fastest drive.

Example: 25 kg on one HT17-275 misses 6/min (63.7 mm/s). Two ganged meet it at 127 mm/s.

In the 5-100 kg study:

| Mass | Smallest motor that meets 6/min (counterweighted belt) |
|---|---|
| 5 kg | 0.02 N m motors |
| 100 kg | twelve 0.117 N m NEMA 11s (3 ganged x 4 units, 20:1) at 93 mm/s, about 31 kg per unit |

## Contact capacity of wheels and skids (mas-2a)

Each transfer route now has `wheels_json`, describing what carries the load. `mas-transfer-plan` checks that load
against the derived limits below:
- **Wheels:** Hertz line contact (or V-flank / point contact) up to first yield, from the material rows' E, Poisson
  ratio and yield. First yield is k sigma_y, with k = 1.67 for line contact and 1.60 for point contact. The check
  uses SF 2 and a 1.25 worst-wheel share on four wheels.
- **Skids:** mean pressure against yield.

Where no open data exists, capacity is **unknown** and the route is not ranked:
- ball carriages (hardened bearing steel has no open rating, D-mbl-6);
- tyres;
- PU treads.

Polymers carry a creep gap for the one-week hold. Rolling-contact fatigue is not derived; the check covers first
yield only.

Example: a 25 x 10 mm steel wheel on steel yields first at 2 746 N. Four such wheels carry about 448 kg at SF 2.

## Belts, ropes and cords (mas-2b, D-mas-20)

No open source gives the cords inside a timing belt or a rope's strength, so tension-member capacity comes only from
our own tests.

**`mas-member-check`** (spec, route, units) works out each strand's working tension: m (g + a) / falls, plus the
counterweight cord. It reads **`MechTensionTest`** rows:
- **Allowable** = min(lowest of >= 3 break samples / 5, a creep load held 168 h with the last day's elongation
  <= 10 % of the total).
- **No measured test:** the member is unknown, and a planned test row is written. Its targets are break >= 5 x
  working and creep at 1.25 x working for 168 h, and they only ever grow.

**Effects elsewhere:**
- Drive options on an untested member are `unknown`.
- Belt candidates in `mas-match` read the same tests.

Example: 25 kg on GT2x6 over a moving pulley gives 128.8 N per strand, so the test targets a 644 N break and a 161 N
one-week creep.

## Scissor lift (mas-12)

The scissor route's transmission is geometric: stages, arm length and angle range, pulled by a screw.

**How it's sized:**
- Platform height is n L sin t. The screw force n W / tan t peaks when the scissor is closed, and the platform speed
  n v / tan t changes with it.
- `mas-drive-size` steps through the angles the lift needs and solves the motor speed on the pull-out curve at
  each. It then integrates the stroke time.
- It checks the screw's root section in tension (SF 2) and refuses heights past the top angle.
- The route planner refuses lifts past the scissor's geometric reach.

**Pins and arms (mas-12b)** are checked by one-stage statics at the closed angle, shared by the side frames:
- centre pin W / tan t;
- bottom pivot sqrt((W / tan t)^2 + (W / 2)^2);
- arm moment W L cos t / 4;
- arm compression W cos t / tan t + W sin t / 2.

The checks are arm bending, pin double shear (0.577 sigma_y), pin bearing and Euler buckling of the arm about its
weak axis, all at SF 2.

Finding: the seeded 6 x 30 mm steel arms buckle at about 0.85 x the route's judged 500 kg when closed.

**Not checked yet:** sway, combined axial + bending, fatigue at the pin holes.

Example: 100 kg raised 150 mm on one 300 mm scissor pulls its TR8 screw with 5 675 N at 10 deg, above the root yield
load at SF 2. Two scissors (3 121 N each) pass, with one small NEMA 17 each.

**Sequences** now include the lift's tension members. So the 25 kg bin sequence is `unknown` until its GT2x6 belt and
counterweight cord are tested (D-mas-20).

## Next (plan)

- **mas-2:** our own capacity math, so more candidates can reach derived-ok:
  - belt tension member and tooth shear from material rows;
  - belt minimum bend diameter;
  - ball-guide static and dynamic ratings from contact mechanics on our own geometry.
- **mas-3:** proof-test result rows; a passed test makes a candidate proven.
- **mas-4:** turn a matched concept into a MechGantryDefinition, a MechAxisDriveTrain (motor and reducer) and its
  mechanical schematic.

Page: `/display/mech-axis-specs`. Selftest: `PYTHONPATH=.:modules python3 -m mech_axis_specs.mech_axis_specs_selftest`.

### Ball nut: the rating it needs (estimate)

A ball screw route (`transmission.nut = 'ball'`) states, per row, the basic dynamic axial load rating C_a the nut needs
to run `NUT_LIFE_HOURS` (168 h, one week, a knob) at that row's force and screw speed:
C_a = F x (revolutions / 1e6)^(1/3). Sources: IS 3824:2002 (= ISO 281:1990) clause 6.3.1 for the ball-contact life law
and IS 14872 (Part 1):2000 (= ISO 3408-1:1991) clause 4.3 for what C_a means on a ball screw. The ball screw life
method itself (ISO 3408-5) is not held, so this is an estimate, and the rating of any real nut stays unknown: compare
the number with a maker's stated C_a. 16 x 10 is a preferred diameter / lead pair in IS 14872 (Part 2):2000 Table 1.
Sliding lead screw nuts get no such number.
The result's `summary.estimates` carries what this estimate was based on (document, where, source, assumptions,
why_estimate, replace_with, statement: the same shape as tolerancing's `estimate_basis`), and the gang-lift report
prints the statement.

## Tool seat and lock (2026-12-30)

- `mas-coupling-seat` (`custom/coupling_seat.py`): a three-ball, three-groove seat under what it carries, swept
  over every direction the arm may hold it. Answers the six contact forces, the least preload that keeps every
  contact shut (what the lock must give) and the Hertz pressure at the heaviest contact (through
  `mech.custom.contact_forces`), each body against its own limit in the condition it is in: the pressure at which no
  dent was measured, else first yield. Frictionless; materials not stated leave the contact unknown.
- `mas-coupling-seat-materials`: the same seat over materials and ball and pin sizes; blank pairs = the hard bodies of
  `mech_fasteners` (hardened plain carbon steels, no chromium or molybdenum).
- `mas-coupling-ramp-lock`: a twist lock (wedge plate): its force from its torque, whether it stays shut without
  power, the torque to open it, its margin over the seat's preload. The friction is the caller's to state.

The coupling row itself (`RoboticToolCoupling`) belongs to the robot_mounts module; these analyses give the
figures its lock and seat fields need.

## A gantry an arm rides on (gan-2)

`MechGantryFrame` rows, judged by `mas-gantry-frame`: a column hung from a beam overhead or standing on floor rails. The gantry goes to a place and LOCKS before the arm moves (Dustin 2026-12-31), so the lift is sized for the arm alone
(`mas-spec-arm-lift`, a counterweight cancels nearly all of it) and the frame for the working arm: how far the hand gives way, and a stuck arm. Guides stay `unknown`: no open load rating is held.
