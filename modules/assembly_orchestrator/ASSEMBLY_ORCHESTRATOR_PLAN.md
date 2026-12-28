# Assembly Orchestrator: plan (ao)

Asked by Dustin, 2026-12-24: "a framework for designing Assembly Orchestrators, starting from solving the generic
design for arms and gantries and their sphere and such approximations to establish feasibility of any Assembly
Orchestration in terms of forces and tools, and then defining the composite multimodal components for creating the
overall Assembly Orchestrator AI. This may need to be its own module that interacts with other new sub-modules."

An **Assembly Orchestrator** is the thing that gets one assembly built on one configuration of equipment: it decides
which element does which action with which tool, proves that the forces and tools allow it, and then drives the
device agents that do it. This module is the framework for designing one. The microfactory shelf
(`shelving/MICROFACTORY_CONFIG_PLAN.md`) is its first user, not its only one.

## Two halves

1. **Feasibility** (no AI): can this configuration build this assembly at all, in forces and tools? A ladder of
   models, cheapest first, each rung replayed by the next.
2. **The composite AI**: the perception, twin, device-agent, orchestrator and safety parts, as contracts, so each
   can be built, trained and swapped on its own.

The first half bounds the second: an agent is only ever asked to do an action the ladder has passed, and the same
force checks run again on what the agent actually did.

## Half 1: the feasibility ladder

| Level | Model | Can prove | Cost | Code |
|---|---|---|---|---|
| 0 | Regions (shell, box, column) and force bounds from cited ratings; tools by capability | **infeasible** only | microseconds, host | `ao_regions` (ao-1, built) |
| 1 | Arm IK at each point and joint torques from the Jacobians; the six-equation split among supports | feasible in statics, per pose | seconds, MuJoCo container for arms | `materialsScience/arm_reach`, `shelving/microfactory_action` (exist) |
| 2 | Dynamics: the action replayed in a MuJoCo world built from our own meshes, by a scripted controller | feasible in motion, contacts and clearances | minutes | mj-11 / mj-12 worlds; ag-0, ag-1 (planned) |
| 3 | Agents: learned or classical device agents doing it from the twin's state | done, with a success rate | training | half 2 |

Rules of the ladder:
- **A lower level only rejects.** Level 0 says `infeasible` (proven by a necessary condition), `candidate` (must be
  replayed) or unknown. It never accepts on its own (`simplified-models-need-review`).
- **Every candidate names its replay**, and the replay can be run on demand (`level1_plan`).
- **Unknown stays unknown.** A missing mass, rating, reach or friction gives no verdict; it is never 0.
- **Failures are kept** (`design-failures-are-successful-runs`): a sequence's result holds every action's result.
- **The smallest worst utilisation wins**, not the cheapest set (`longevity-and-reliability-first`).

### The generic element (level 0)

Every piece of equipment is an element with a region, a force bound and the tools it carries or holds:

| Element | Region | Force bound | Basis it needs |
|---|---|---|---|
| Arm (locked on its carriage) | spherical shell about the shoulder: outer reach, inner radius, cut below its mount plane | shoulder pitch rating / horizontal distance to the load (own weight ignored: optimistic for links extending toward the load, so a refusal is real there; a folded-back arm goes to level 1) | reach from `arm_reach` or the maker; rating from `arm_models.RATINGS` |
| Gantry | box: the tool point's travel per axis | the z axis force from `mech_drivetrain.drivetrain_check` | a gantry and drivetrain row |
| Hoist | column: the gantry's XY travel by the rope's z range | its capacity | `microfactory_hoist` |
| Jig lift | column over its footprint, by its stroke | its capacity | `microfactory_jig_lift` |
| Jig, vice | a fixed box | none travelling; a vice's press force as a tool | `microfactory_tool_press` |

An **action** is the points its tool point must reach, the moved body's mass and centre of mass, an extra downward
load (an insertion force), and the tools it needs. **Tools** are matched by capability: a gripper by stroke and by
grip force for the friction it has (2 jaws: 2 mu F >= W x factor; mu must come from `materialsScience`
`interaction()`, never a side file), a driver by torque, a press by force. All loads carry the governing static
factor 1.25 (D-mfc-1).

### Designing a configuration (level 0)

- **Where a carriage must lock**: an arm's shoulder moves on a line along its track, so the stretch of track from
  which a target is in reach is the root of a quadratic. `lock_stops` gives the fewest lock positions covering every
  target (exact with one interval per target; an upper bound when the inner radius splits intervals).
- **Clearance**: bodies as sets of spheres (every point of the body inside some sphere, so a gap found is
  conservative), swept along straight moves against obstacle spheres.
- Next (ao-3): the same for the top gantry's travel and plate, element counts, and a search over placements that
  minimises the worst utilisation over the whole sequence.

## Half 2: the composite AI

**The principle (Dustin 2026-12-23).** Facts that are native to simulation (an object's pose and identity, a ray
cast, a clearance, a look-ahead) are not lost on the real shelf: perception agents keep a live twin of the real
scene, real cameras are tied to cameras at the same pose in the twin, and every agent reads the twin in simulation
and in reality alike. So that information is not removed after training. It becomes an **estimate**, and the frame
is built around that:

- an object reaches an agent as an **object token**: id, part, position, rotation, covariance, age, confidence,
  source;
- a learned reader of tokens is trained against the perception stack's **measured error model** (position and
  rotation noise, delay, miss rate, mislabel rate), never a guessed one. `observe()` passes the simulator's exact
  state through it, scaled 0..1 as a curriculum axis from exact state to the measured error;
- a **divergence monitor** compares what the twin predicts each camera sees with what it sees, so a wrong twin is
  noticed;
- what vision cannot give (contact force, friction, seating) comes from joint torque, motor current or force
  sensing, or stays unknown;
- physics is **given, not relearned**: predicted joint torques, margins to rating, reach and travel, and time to
  contact are computed from the twin and fed in. A device agent may be classical (a controller), residual (a
  controller plus a learned correction) or learned, behind one contract.

**The twin is the observation (Dustin 2026-12-24).** The sim and the real scene are two parts of one way of
observing reality. A sim shape is assumed to match its real part **unless an event proves otherwise**, so agents
treat the twin as real: they know every face and every angle and can probe any shape, and the cameras do not need
to capture everything. The cameras' job is to catch events:

| Event | Meaning | Seen by |
|---|---|---|
| new object | something entered the scene that the twin does not hold | cameras |
| object update | a known object is not where, or not what, the twin says | cameras |
| camera moved | a real camera no longer matches its twin camera | cameras |
| force mismatch | a measured torque, current or force differs from the twin's prediction for the same motion (a slip, a jam, an unseated part, a wrong mass or friction) | the drive's own current / torque reading; a force sensor only where that is too coarse |

The last row is the same rule applied to what is not a shape. Force, friction and seating are predicted by the twin
like everything else; a camera cannot contradict them, so something that measures force has to. The motor drive
already measures current, so the default adds no sensor; a wrist or jaw force sensor is a suggestion for the
actions where current is too coarse (to be found per action, not assumed).

What an agent's error is under this rule: the misalignment that stays below the event threshold, and the time an
event takes to be noticed. That is what the measured error model holds, and what training scales toward.

**Cameras are pairs (Dustin 2026-12-24).** Every camera exists twice, in the real space and in the twin, and the
two must match; `ao_cameras` holds both poses and their difference (over tolerance = a `camera moved` event).
Three mounts:

| Mount | Good for | Limit |
|---|---|---|
| fixed, on the frame | a steady overview; a reference the others are checked against | fixed view, blocked by whatever stands in front |
| on a working arm (wrist) | a close view of that arm's own tool point | goes where the work goes: not counted on to watch anything else while its arm is busy |
| on a dedicated camera arm | can be sent to look at a place | one view at a time; it is another arm to place, power and keep clear |

Which mix is needed is computed, not assumed: list the **critical points** (where an event would matter: each jig,
bin, hand-off, path) with the views each needs, and `coverage` proves which are unwatched (view cone, range, line
of sight past obstacle spheres). `camera_arm_views` gives where a camera arm could stand to see a point, and
`cover_with` adds cameras until every point has its views. Seeing a place is necessary for catching an event there,
not sufficient, so coverage only proves a point unwatched.

**The observational vector field (Dustin 2026-12-24).** The open space (the air) carries, at every point, one
vector per camera that observes it: the direction to that camera and the image resolution there. Cameras modulate
the field (cone, range, resolution), and **known objects act on it too**: every body the twin holds, the arms' own
links and the carried part included, blocks lines of sight and removes vectors from the air behind it. Observation
quality is then an equation evaluated at reference locations on parts and along actions (`ao_obsfield`):

| Id | Equation | Meaning |
|---|---|---|
| obs-info | M(p) = sum_i rho_i^2 (I - v_i v_i^T), rho_i = pixels_i / (2 d_i tan(half angle_i)) | a camera measures a displacement only across its line of sight; M adds up what all of them measure |
| obs-detect | delta(u) = k / sqrt(u^T M u) | the smallest displacement along u that moves an image by k pixels |
| obs-worst | delta = k / sqrt(lambda_min(M)) | the worst direction; one camera alone gives infinity along its line of sight (no depth) |
| obs-surface | q(n) = max_i rho_i max(0, n . v_i) | resolution on a surface with normal n, with foreshortening |

- k is what the detector needs to notice a shift, in pixels: a measured property of the detector (unknown until
  measured, and then requirements cannot be judged).
- A reference location states what it needs (a detectable displacement, a surface resolution) or nothing. **Some
  coverage and resolution gaps are acceptable**: a reference may carry the reason its gap is accepted, and is then
  listed as an accepted gap, apart from the real ones.
- Over an action (`over_action`) the field is evaluated at every frame, since the arm and the part shadow it as
  they move; a location is judged by its worst frame, every frame kept.
- **Every result carries the equations that judged it, as text.** The AI is given the same record: which
  observational equation evaluated a part, the value, and the blind direction, so it can weigh an event, or the
  chance of having missed one, on that basis instead of on an opaque score.
- This also gives the event thresholds a physical floor: nothing smaller than delta can be an event at that place.

**Sim vs real baked into the objects (Dustin 2026-12-24).** A scene is not two worlds that happen to share ids.
Every observed thing (a body, a camera, a load) is ONE object with two sides (`ao_paired`):
- **sim**: what the twin holds. Agents read this side and only this side (`agent_view` has no real value in it);
- **real**: what reality holds. Only sensors act on it (`sensor_side`);
- and the object itself carries how the two relate: its tolerance, when the sides were last confirmed to agree, and
  the event that last proved them apart. `check` compares the sides and raises the events from the objects;
  `correct` brings the twin to reality for one object after an event.

Who plays real is a property of the **space**, not of the objects:

| real_source | Real side | Faults |
|---|---|---|
| simreal | a simulation plays reality; known exactly | injected with `set_real`, so runs are scored against the truth |
| hardware | the real shelf; unknown until a sensor measures it (never assumed equal, never 0) | refused: reality is measured, not set |

The same objects, agents and code run under both. Absence is a value: an object present on one side only is a new
object or a removed one. A difference with no tolerance is unjudged, never silently equal. The twin is never
corrected toward a real side that has not been measured.

*As rows (ao-7, proposed, not built):* today a simulation row holds one state (`MultibodyBodySimState`: a run, a
body, a step, a pose). The paired form keeps that row for each side and adds one row that binds them, so no
existing row changes:

| Row | Holds |
|---|---|
| `SimRealSpace` | the scene; `real_source` (simreal / hardware); the sim run and the real run (a second simulation run under simreal; the sensor log under hardware) |
| `SimRealPair` | one per object: kind, the sim-side and real-side state refs, tolerance with its basis, confirmed at, last event ref |
| `SimRealEvent` | kind, subject pair, time, evidence, magnitude, the response taken |

Open: whether this pairing belongs in `materialsScience` beside the simulation rows, so every simulation can have a
real side, or stays in this module.

**The simReal space, also called realitySim (Dustin 2026-12-24).** For training and testing, a second simulated space plays reality.
Agents read only the twin; cameras and drive readings come out of simReal. The two start identical, then
**purposeful faults** are applied to simReal alone: an object added, moved, removed or swapped for another part, a
camera knocked, a load scaled (a wrong mass, friction or fit). What was injected is the ground truth, so a run is
scored (`ao_simreal.score`):
- **caught**, with the delay from fault to report, and whether the response was at least the expected one (stop
  for a new object or a force mismatch, rescan for an object update or a moved camera);
- **missed**: it could have been observed and was not;
- **coverage gap**: nothing could have observed it (no camera saw the place, or that drive is not measured). Not a
  fault of the monitor: it is the evidence for more cameras or a camera arm;
- **below threshold**: correctly silent. This is the error an agent must tolerate;
- **false alarm**: reported with nothing behind it.
A reference monitor that reports every observable difference sets the ceiling a real monitor is compared with.
Built at the bookkeeping level (plain records, host); the same faults and scoring carry over when both spaces are
MuJoCo worlds (ao-4c).

| Part | Reads | Gives | May be |
|---|---|---|---|
| Camera registration | camera frames | each camera's pose in the twin | classical, residual, learned |
| 2D detector | camera frames | detections | learned |
| 3D pose | frames, camera poses, detections | object tokens | classical, residual, learned |
| World state (the twin) | object tokens, joint state | twin state | classical |
| Twin queries | twin state | ray casts, distances, clearance, look-ahead | classical |
| Divergence monitor | twin state, frames, camera poses, joint state | events | classical, learned |
| Physics features | twin state, joint state | torques, margins, time to contact | classical |
| Orchestrator | step plan, tokens, twin answers, divergence | skill commands | classical, residual, learned |
| Device agent (arm, gantry, hoist, lift, vice) | skill command, joint state, tokens, physics features | actuation | classical, residual, learned |
| Shield | actuation, joint state, force sensing, divergence | checked actuation | classical only |

`check_composition` refuses a wiring when: an input has no producer; there is no shield (the only way to hardware
is through it, and it is never learned); there is not exactly one orchestrator (it actuates nothing); tokens are
used with no divergence monitor; an element kind of the configuration has no device agent; the chain is over the
control period. It reports as **unproven** (ok None): a learned reader of tokens with no complete measured error
model, a learned part naming no model, an unmeasured latency.

**Control inputs are state objects (Dustin 2026-12-24).** A device agent does not emit raw actuator values: it
emits `ControlLoopState` commands (a setpoint, enable, a command number) for its device's control loops, in the
standard firmware object form, and a Control Space design (`controlspace/CONTROL_SPACE_PLAN.md`) turns each into
the actuator value at the control period. The same objects go to real firmware and to the simulated board.

How this meets what exists:
- skills, curriculum, loadout, policy artifacts: `shelving/custom/agent_curriculum.py`;
- open base models and where agents can be hosted, by the same categories: `appstore/custom/agent_hosting.py`;
- remote training and publishing policies: `shelving/custom/agent_transit.py`;
- the orchestration skills (sequence a step, hand off, share a load, change a tool, clear a path) are the
  orchestrator's skill commands.

## Module and sub-modules

`assembly_orchestrator` holds the framework: the ladder, the element and action vocabulary, the composite contracts.
It imports `shelving` (the force solver and ratings) and `appstore` (agent categories). Proposed sub-modules, each
built when its first slice is:

| Sub-module | Holds | First slice |
|---|---|---|
| `ao_twin` | the world state: object tokens over a MuJoCo world, queries, the divergence monitor | ao-4 |
| `ao_perception` | camera registration, detectors, 3D pose against our own meshes; the error-model measurements | ao-5 |
| `ao_agents` | device agents and the orchestrator; today's `agent_curriculum` and `agent_transit` would move here | ao-6 |

Not registered with the server yet: there are no row classes, only pure code and its selftest. Registration
(feature_imports, module_loading, polari-modules.json, app_taxonomy) comes with the first row class.

## Slices

| Slice | Content | Check |
|---|---|---|
| ao-1 | Level 0: regions, elements, force bounds, tools, actions, the sequence screen, the level-1 replay hand-off, lock stops, sphere clearance. **Built** | `assembly_orchestrator_selftest` (host) |
| ao-2 | Composite contracts, object tokens, the measured error model and `observe()`, `check_composition`. **Built** | same selftest |
| ao-3 | Elements from real rows: the six registry arms (derived reach sphere, cited ratings), a `mech` gantry and drivetrain, the hoist, lift and vice modules; the shelf plan's actions as `action` rows; placement search | the 1 kg benchmark screened at level 0 agrees with its level-1 result (no level-1 pass that level 0 refused) |
| ao-4a | Camera pairs (real and twin pose), mounts, coverage of critical points, camera-arm candidate views. **Built** (`ao_cameras`) | same selftest |
| ao-4b | simReal: faults injected into the space playing reality, ground truth, observability, scoring of a monitor and of the responses. **Built** (`ao_simreal`, bookkeeping level) | same selftest |
| ao-4d | The observational vector field: per-point camera vectors, known objects as occluders, the four equations, reference locations with needs and accepted gaps, evaluation over an action. **Built** (`ao_obsfield`) | same selftest |
| ao-4e | Sim vs real baked into the objects: one object, two sides, its own tolerance / confirmation / last event; the space says who plays real; agent view and sensor side; faults only under simreal; `split` to the scoring's two-world form. **Built** (`ao_paired`) | same selftest |
| ao-4c stage 1 | Two MuJoCo worlds in one engine, in lockstep: `World` control inputs / readings / set-state, `ao_bridge.Bridge` (same commands to both, paired space and events per tick, faults to real only, corrections to twin only). **Built** | `ao_bridge_selftest` 25/25, capped container |
| ao-4c | `ao_twin`: simReal and twin as two mj-11 worlds; object tokens; ray cast, distance, clearance and look-ahead queries; events from a rendered against an observed view | needs the offscreen camera (open since mj-12) |
| ao-5 | `ao_perception`: camera registration to the twin; the first measured error model (one camera, one known part) | a real measurement; hardware needed |
| ao-6a | The device side on the Control Space's loops (`ao_loops`): `actuation` = one number per loop over its stated range, `joint_state` = the loops' reports with their age, `checked_actuation` = the same or a stop of the whole device. `MoveAgent` (classical agent.device: joint-space moves by moving setpoints at a stated rate) and `shield` (classical: out of range, silent, in fault, or an event the stated policy answers with stop). **Built 2026-12-27** | `ao_loops_selftest` (host): a move and three stops, end to end to two simulated joints over the gateway and bus |
| ao-6b | The symbolic orchestrator (`ao_plan`, classical agent.orchestrator): a step plan (name, device, goal, after) handed to device agents one skill at a time; steps on different devices run together, one device one step at a time; what a stop does is stated (`halt_all` or `continue_independent`); the outcome keeps done / stopped with why / blocked by which step / halted. **Built 2026-12-27** | `ao_plan_selftest` (host): a four-step plan on two simulated joints, and one joint lost under each stop rule |
| ao-6 | `ao_agents`: device agents behind the contract (classical first), the symbolic orchestrator, `observe()` wired into training as the state-error curriculum axis | one shelf step done end to end in sim |
| ao-7 | Row classes, server registration, a page | – |

## Found by experiment, not decided (Dustin 2026-12-24)

"We will need to experiment with scenarios in realitySim to be able to determine something like that, guessing does
not make sense." These are outputs of `ao_simreal.experiment` (every camera set x threshold set x fault set, each
row kept), not choices made up front:
- the camera mix (fixed, on working arms, dedicated camera arms) and the views each critical point needs;
- the event thresholds (how far a shape or a force may be off before it counts), and with them the error an agent
  must tolerate;
- where motor current is too coarse and a force sensor is worth adding.
The bookkeeping level gives each camera mix's ceiling (what it could catch). Real answers need ao-4c: both spaces as
MuJoCo worlds with rendered cameras and a real monitor in the loop.

## Open decisions (Dustin)

- **Where the sim/real pairing lives as rows**: in `materialsScience` beside the simulation rows (every simulation
  can have a real side), or in this module only.
- **May a device agent query the twin's look-ahead itself**, or only the orchestrator? (more capable, slower step)
- **The control period** per device (the latency budget `check_composition` checks against).
- **Module placement** of `agent_curriculum` / `agent_transit`: move under `ao_agents`?
- **The arm bound for folded-back poses**: keep level 0 optimistic there and leave it to level 1, or add the arm's
  own weight from the model (needs link masses per arm).
