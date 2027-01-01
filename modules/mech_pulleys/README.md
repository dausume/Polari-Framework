# mech_pulleys

Cord and pulley systems that carry a drive's motion to a joint further along an arm (arc mpl, 2026-12-28).

## What it holds

| Row class | What one row is |
|---|---|
| `MechArmDefinition` | the skeleton of an arm: joints (axis, limits, stated effort and speed), links (mass, centre of mass), tip, which way is down |
| `MechArmSampling` | one way of choosing poses through all the joint ranges (a function + knobs) |
| `MechArmSampleSet` | the summary of one sampling of one arm: per joint, the range of the torque weight puts on it and the worst pose |
| `MechPulleyRouting` | one rule for leading two cords from drums at the base to a joint (a function + knobs, limits, tensioner) |
| `MechPulleySystem` | one cord drive laid out: every drum, idler, eyelet and pulley with the link it is fixed to, and what the check at every pose found |

A new arm, sampling or routing rule is a new row, not a code branch.

## Analyses

- `mech-arm-samples` (`mech-run-arm-samples`): an arm at poses through all its joint ranges; the weight torque on every joint.
- `mech-pulley-route` (`mech-run-pulley-route`): lay a cord drive out for one joint and check it at every sampled pose.

## The model

- **Poses**: 512 low-discrepancy poses inside the ranges plus every combination of joint limits (128 for seven joints).
- **Weight torque**: statics, each link's mass at its centre of mass plus a load at the tip.
- **Taut path** (`custom/cord_path.py`): the cord runs straight between pulleys and meets each tangentially; wrap,
  fleet angle and length follow. A pulley the straight cord would miss is reported as left.
- **Check** (`custom/pulley_system.py`): at every pose the path is followed from the middle pose; the lever of each
  cord on each joint is d(length)/d(angle). A pose is valid when no cord leaves a pulley, wraps and fleet angles are
  inside the limits and the two cords' slack is inside the tensioner's travel.
- **Routing rule `mpr-full-turn`**: through a twist joint the cords pass close to the axis through eyelets; at a bend
  each cord goes a whole turn round its own idler on the joint's axis, one each way round.

## What the checks found on OpenArm 2.0 (the model's own numbers, not measurements)

- Elbow bend (joint 4) and wrist bend (joint 6) cord drives are valid at all 640 poses; tensioner travel 2.4 / 2.8 mm.
- The drum follows the driven joint AND every bend the cords pass: its turns are more than the joint's own range.
- The cords load the bends they pass: tension difference x idler radius (the shoulder bend carries idler radius /
  joint pulley radius of the elbow's torque).
- Driven twist joints (3, 5, 7) are refused by this rule: the cords would have to turn round the arm's axis.

## Added 2026-12-29 (mpl-2)

- `mpr-quarter-turn-twist`: a driven twist joint; the default routing row follows the kind of the driven joint.
- `mech-pulley-search`: every combination of the routing row's candidate sizes, ranked.
- `mech-pulley-fit`: whether cord drives fit beside each other on the links they share (knobs `lane_offset_mm`,
  `pulley_width_mm`). A lane costs slack: both cords then sit off the twist axes on the same side.
- `mech-arm-sample-set-load`: a pose-and-torque set made elsewhere (isle's MuJoCo model) kept as a row, compared with
  the static model at its own poses, and taken by the cord analyses through `sample_set`.
- `mecharm-openarm-v2-with-hand`: the arm with the MuJoCo v2 model's hand as a point mass; with it the static model
  equals the MuJoCo statics to 0.01 N m on every joint.
- Joint 7 (a bend on joint 6's origin) has no layout yet.

## Left out, stated

Cord thickness, stiffness, stretch and strength (strength only from our own tension tests, D-mas-20); friction;
cords touching links or each other; the eyelets and the tensioner as parts; motion. Which way is down for the arm's
base is an assumption on the arm row. A simulation of the arm (isle's MuJoCo model) can supply the sample set in
place of the static one: same poses-and-torques shape, origin named on the `MechArmSampleSet` row.

## Sources

OpenArm 2.0 skeleton: enactic/openarm_description, Apache-2.0 (commit on the arm row).

Selftest: `PYTHONPATH=.:modules:polariApiServer python3 modules/mech_pulleys/mech_pulleys_selftest.py`

## mpl-3 / mpl-4: the drive bay

`MechDriveBayLayout` rows hold layout rules (`layout_ref`, knobs); `mech-drive-bay` places the units of an arm by
one and checks the result (room on the gantry, the disc the riding units sweep, clashes, cords against units and
shafts, what the riding units add to the joint carrying them), with a three-view drawing; `save_as` keeps it as a
`MechDriveBay` row. Rule `mdb-shoulder-direct`: first joint's unit(s) on the gantry beside the axis (`count` 1 or 2),
second joint's drive as two balanced halves riding on the first link, cord drives across the arm behind the joint,
each one unit or a pair either side of its drums (`count` 2 with `shaft_d_mm`), one drive behind another by its own
`drum_setback_mm`. A paired unit is one part used twice, turned end for end. MODEL: frames, bearings, the final
gear pair of the first joint and torque sharing between paired units are not designed.

## mpl-5: ways of varying an arm, whole arrangements

`MechArmVariationAxis` rows name each coherent way of varying an arm (where a joint's drive sits, units per joint,
motors per unit, shared boxes, drum ratio, payload, arm size, motor and supply) with what it drags along: the
analyses to run again, in order. `mech-arm-arrangement-loads` takes one arrangement of a whole arm, folds the units
that ride on the arm into the links carrying them, samples the arm bare and with them and gives per joint what the
units add (`carried_nm`, for the motors solve's `carried_loads`); `save_as` keeps it as a `MechArmDriveArrangement`
row. Solve an arrangement from the far end of the arm to the base. STATICS.

## mpl-6 / mpl-7: electricity per arm, wire kinds, a wire fed along the arm

`mech-arm-supply` (rule rows `MechArmSupplyRule`) counts what one arm draws: drive units between the least and the
most they take continuously, the attachment as its robot_mounts row states it, and the HARNESS (the supply pairs
along the arm to whatever rides on it). `MechWireKind` rows describe wire as a machine handles it. Routing row
`mpr-feed-through` and `mech-wire-feed-route` lead ONE wire from the gantry (where its spool, feed and take-up
rest) over idlers and through eyelets to a guide at the end of the arm, and check it at every pose: on its idlers,
the change of length in the arm (the take-up's job), every bend against the wire. The tools at the end (guide,
cutter, stripper) are composed attachments, robot_mounts' rows.

## mpl-8: what the wire meets on its way, and the gantry side

- `wire_feed.check` also returns `sliding` (how far the wire turns round eyelet lips; end pull = entry pull x
  e^(friction x turning); the friction figure is a wire kind's `friction_on_guide`, unknown until tested) and `twist`
  (how far the twist joints passed turn the wire's end against its gantry end; `for_heads.needs_swivel`).
- `MechWireStation` rows are what sits on the gantry: a flanged spool, a dancer take-up, a pinch feed (proposed).
  `mech-wire-feed-gantry` sizes them for a saved feed and writes `gantry_json` on it.
- Wire kinds carry sourced bend radii (public-domain NASA standards, each with its condition: bent once, not flexed).
- The arm lays the wire wherever it reaches (bobbin, jig, assembly, board to board), not only in circles.

## mpl-9: a joint's duty from a task

`MechArmTask` rows say what the arm is asked to do (payload, what is fitted at its end, joint speed, time to reach
it). `mech-arm-task-duty` samples the arm with whatever rides on it and gives every joint a rated point (the most
weight puts on it at any pose) and a peak point (that plus a point-mass inertia floor brought to speed).
`duty_for_solve[joint]` goes to `motors-own-drive-unit-solve` as `duty`, in place of the fitted actuator's rating.
The speeds and times are the movement side's to give; the seeded ones are provisional.

## mpl-10: a whole arm's drives planned for a task (2026-12-30)

`mech-arm-drive-plan` (rule row `MechArmDrivePlanRule`, `mdpr-own-srm-fewest-motors`) takes an arm, a task
(`MechArmTask`) and which joints are driven how (`on-base`, `on-joint`, `by-cord`), and picks every joint's drive
unit from the far end to the base: the fewest motors that keep the rule's margin at rest, at the rated point and at
the peak. A unit already picked is weighed for the joints before it. Each planned joint becomes a
`MechArmJointDrive` row in the shape agreed with the movement side (torques at the joint, reduction as two whole
numbers, speed limit, inertia at the joint, mass and mass centre, supply); what nothing gives is null with its
reason in `not_stated_json`, never zero.

What the plan counts that a single unit solve did not:
- **the unit's own inertia.** Through a reduction of hundreds to one the rotors outweigh the arm; the torque to
  speed them up is added to the peak and the unit solved again until the two agree (`own_inertia_rounds`).
- **slow tasks.** The reduction is capped at what the gear space's teeth make and stepped down until a set is strong
  enough; below the slowest simulated speed a motor answers what it holds at rest at the worst rotor angle.
- **kept motor runs** (`motor_runs`): a motor simulated once (alone, end of a gang, middle of a gang) answers every
  later solve; refused unless design, supply and design changes are the same.
- **rotor stagger** (`gang_rotor_stagger`): `alike` or `spread` over one stroke; spread holds more at rest.

Tasks measured on the MuJoCo model by the movement side are rows (`mat-openarm-driver-dock-*`,
`mat-openarm-long-reach-*`), each joint with its own speed. Joints with no drive request (3, 5, 7 of the OpenArm
sample) are named as not driven, not guessed.

Three more analyses stand on the plan's rows, for the movement side to call:
- `mech-arm-drive-envelope`: what a joint's unit can do before gears are looked for (top speed against speeding-up
  per motor count); seconds to run, from kept motor runs.
- `mech-arm-joint-move-time`: the least time one planned drive takes over an angle against a load.
- `mech-arm-plan-step-check`: a movement plan's steps against the planned drives (can hold, can move in time,
  least time); joints with no drive or a missing figure are named, never passed.
  Each step also gives the copper heat of standing still at its end, taken with the torque held.
  A joint whose step states `peak_speed_rad_s` also gets the angle it runs on after a halt in mid-move.

A plan is only as good as the task row it is sized for. A task row may give each joint its own speed
(`joint_speeds_rad_s`) and its own time to reach it (`joint_reach_times_s`); `mat-openarm-named-tasks` is derived
from the measured task rows as the worst of them per joint. The rule's `loop_peak_factor` multiplies the peak of a
move for what a position loop asks above the move followed exactly (measured on the movement side's model,
provisional: it moves with the loop tuning).

All seven OpenArm joints map to a drive request (the elbow requests stand for joints 3 and 4, the wrist requests
for 5, 6 and 7); no cord route is laid out for the roll joints, so those are planned on-joint.

## The suite of open arms (mpl-11)

There is no single arm: "a suite of 'fully open source arms' that we can test composing with orchestrators to make it
compatible with as many different assembly and/or sub-assembly processes as possible" (Dustin 2026-12-30).

- `MechArmBuild`: an arm skeleton with one set of joint drives, the joints it holds rigid, its purpose, and how open each of its
  parts is. A build is fully open only when every part is. Five open arms are held (`mech_pulleys_arms_seed`, read from the
  makers' own model files); OpenArm also with three sets of our own drives.
- `mech-arm-suite`: every build side by side: the load it holds at every pose, the joint that limits it, its tool point's
  reach (a bound), the drives it carries, the parts not open.
- `mech-arm-suite-match`: builds against process steps, keyed by `RoutingOperation` name. The joint figures of a step per arm
  come from the movement side; a step without them is an open question, never a pass. Choosing the arm is the orchestrator's.

A maker's model file gives one torque limit and does not say whether it can be held; it is taken as held, the high side. So the
maker's own stated payload stands beside it and **the smaller of the two counts** (`load_to_count_on_kg`); a step is passed for
such an arm only with a `load_kg` its maker states it carries.
Placeholder limits (1000 N m, 10 N m on every joint) are not taken: those arms have no load figure.

## Our drives on the OpenArm (arc oaf, 2026-12-31)

- `MechArmJointFace`: how the maker's arm takes hold of its drive at a joint: screw circles, size, reach beyond, measured in the maker's CAD (CERN-OHL-S-2.0).
- `mech-joint-seat` (`custom/joint_seat.py`): the output end of one of our units there. The flange copies the maker's circle; on it friction alone does not hold our torque, so three dowel pins take the turning and the screws only
  the tilt. Spindle, two bearings (static load estimated by Stribeck's rule), what it adds in length. Plan A holds on the maker's circles, B7 does not at joints 1, 2 and 4.
- `mech-joint-end` (`custom/joint_end.py`, rows `MechArmJointEnd`): the same end drawn: flange, spindle and planet carrier in one piece, rear plate, housing with the unit's front plate, spacers, pins; and what the WHOLE unit
  weighs. The drive rows' `mass_kg` holds magnetic parts, copper and gears only, about 1 kg less.
- `mech-rod-pair` (`custom/rod_pair.py`): a joint driven from further up its link by two parallel rods, for joints that turn less than about 60 degrees each way. Used for the wrist bend in place of a cord.
- Layout without long cords, build `arm-openarm-a-rods`: joint 1's drive behind the mounting plate, joint 2's on the shoulder, joint 4's at the elbow, joint 6's on the back of the forearm.

Computed only. Bearings' life, housings, cables and collisions of the whole arm are not checked.
