# Microfactory configuration: plan (mfc)

Asked by Dustin, 2026-12-23. A shelf that assembles sub-assemblies, and the equipment around it. This plan covers
the first solving runs only: **forces, one action at a time**. Motion planning, control and training come later.

## What a configuration holds

One `MicrofactoryConfiguration` per shelf. It holds a list of each kind of element, each with N ≥ 0:

| Element | What it is | Moves | Locks |
|---|---|---|---|
| **External arm gantry** | A track outside the shelf rim, carrying one arm. Several independent tracks. | the carriage, along its track, only while the arm is at rest | the carriage locks to the track whenever the arm is active, so the arm's base is fixed while it works |
| **Arm** | One arm on one external gantry | its joints, only while locked | at rest it parks in a fixed pocket on its carriage |
| **Top gantry** | One XY-movable frame above the shelf, with a rotating plate carrying a sub-gantry | X, Y, plate rotation | locks before any hoist takes load |
| **Hoist** | Mounted on the top gantry or its sub-gantry; z only | z | locks under load (past what motor torque alone can hold) |
| **Jig** | A precise fixture, screwed into the shelf floor as an assembly step and removed afterwards. It may carry a bottom lift (hydraulic or similar). | the lift's z | the floor screws |
| **Part bin** | Mounted outside the arm gantries | none | – |
| **Layer transfer** | EITHER a part elevator between shelf layers, OR a hand-off: the shelf goes to full at-rest (everything locked, power off), with the arms parked so a person can reach in and lift the sub-assembly out | elevator z | at rest |

The top gantry doubles as the **motor test bench**: our electric motors in different configurations (ganged, geared,
on a hoist or on a sub-gantry axis), each configuration a recorded run.

## Regions bound to an action

Each element offers a region where it can act:
- **Sphere of actuation** (an arm): the poses it reaches from its locked base. The arm reach check (03f92add) already
  computes this per base position.
- **Region of hoisting** (a hoist): the column its hook covers as the top gantry moves, and the force it can hold.
- **Jig positioning** (a jig): its floor position, the faces it locates, and its lift's stroke and force.

**One action is feasible** when the set of elements whose regions cover it can, between them, carry its loads.
Several hoists, jigs and arms may overlap on one action, and the solver splits the load among them.

## Forces first: the solver we already have

- `mech/custom/reactions.py` (cft-4) solves rigid-body equilibrium.
- `shared_reactions.py` (cft-8) shares a statically indeterminate load among supports by stiffness.

An action becomes a free body: the part, or the sub-assembly being moved, under gravity plus the action's own load
(an insertion force from `contact_forces`, for example). Each element covering it becomes a support with its own
stiffness. The solver returns each support's share, and each share is checked against what that element can deliver.

**Splitting** a force across several locations is an optimisation over which elements take part and where they
attach. The objective is the smallest worst-case utilisation (a share divided by its capacity), not the cheapest
set: longevity first (see `longevity-and-reliability-first`).

## The motor: a real, solved, open SRM, ganged with room for faults

The motor is the campaign's own open design `exp:srm-6-4-pilot`: an axial 6/4 SRM, FEM-solved, with drive, thermal
and timing simulation (`motors/README_design_campaigns.md`). Its evidence is simulated; a dynamometer run is what
would make it measured. The refined finalist carries 0.0196 N·m continuous at 3000 rpm (worst corner) in a 97 mm
case.

That torque is tiny, so feasibility is a power-and-reduction question:
- an actuator is N motors ganged through a reduction (belt `mech_belts`, screw `mech_screw`, gears `gears`);
- the output force is computed from each motor's solved torque-speed curve at its operating speed, times the ratio
  and the cited efficiency of the reduction;
- **fault margin**: with k motors failed, the remaining N − k must still meet the load, times a factor. Both k and
  the factor are open decisions (below).

A hoist's lock holds a static load without motor torque. A jig's lift is hydraulic, using the existing
`openmachines_hydraulics` (OSE cylinder and Power Cube, cited equations).

## Which sub-assemblies a shelf serves

A shelf is built for a family of similar sub-assemblies, not all of them. A shelf row keeps the sub-assemblies it
is proven "likely" to work for: every action of that sub-assembly solved as feasible, with the solved runs kept.
Infeasible runs are kept as successful runs too (`design-failures-are-successful-runs`); they mark where the
family ends. The largest assemblies stay with people working with jigs, or go to future non-shelf arrays.

## Slices

| Slice | Content | Check |
|---|---|---|
| mfc-0 | Sample assemblies per rating class: OSE modules with cited masses (our own where they exist) | every mass quoted with its source; a class with no sample says so |
| mfc-1 | Row classes: `MicrofactoryConfiguration` and its elements, each with a pose, a region and a capacity whose basis is named; an unknown stays unknown | selftest: rows, regions, nothing defaulted |
| mfc-2 | Ganged-SRM actuator: N motors × solved curve × reduction (ratio, cited efficiency), with k-fault margin | selftest against a hand calculation; refuses without a solved curve |
| mfc-3 | One action as a free body; the elements whose regions cover it as supports; utilisation per element. Built as `microfactory_action` (own equilibrium equations until mfc-1 rows let reactions/shared_reactions take over). See "One action as a free body" below | `shelving.microfactory_action_selftest` (a two-hoist share equals the lever rule) |
| mfc-4 | Splitting: choose elements and attachment points to minimise the worst utilisation. Built in `microfactory_action.solve` (linear program); attachment points are still inputs | selftest: the min-worst command equalises the two worst supports by hand |
| mfc-5 | Shelf plan run: every action of the shelf assembly, one at a time; per-action feasibility; the shelf's "likely" sub-assembly list | the run kept, failures included |
| mfc-6 | At-rest and lock states as preconditions of an action (carriage locked, hoist locked, shelf at rest for hand-off) | selftest |
| mfc-arms | Every open handler arm modelled for the optimiser: a registry of each arm's open MJCF/URDF (licence, explicitly named arm joints, its tool point), all run through the same reach check and a joint-torque force check | each arm loads; reach and force per arm |
| mfc-7 | Configurable, simulated gantries: top-mount (XY, rotating plate, z-hoists) and side-mount (the external arm tracks). Built on mech's gantry_check / drivetrain_check (axes, motor through reducers), forces first, then MuJoCo with prismatic joints for replay | selftest: a configured gantry solves; a MuJoCo gantry moves to its commanded pose |
| mfc-rd | Remote-drive arms: open equivalents of the reference arms whose motors sit off the arm (base or shelf frame) and drive the joints through cables, tendons or Bowden sheaths. See "Remote-drive arms" below | per slice rd-0..rd-5 |
| mfc-tool | Powered tools at jigs as three capabilities: carry (arm), hold (jig dock), press (standard motorised vice). See "Tools at jigs" below | `shelving.microfactory_tool_press_selftest` |
| mfc-lift | The jig's bottom lift: a hydraulic slave ram under the platform, fed by a master ram on the standard drive unit; seal friction from the Parker O-Ring Handbook. See "Jig lift" below | `shelving.microfactory_jig_lift_selftest` |
| mfc-agent | Agents that actually do the actions in simulation: PyTorch policies driving the registry arms (and the shelf's hoists, lifts and vices) in MuJoCo worlds built from our own meshes, first basic skills, then per-scenario actions and whole assembly steps. See "Agents" below | per slice ag-0..ag-5 |
| later | Gantry and elevator structure from shelving and mech_rails; motion; MuJoCo replay of a solved action; the top-gantry motor bench runs | – |

## Agents (mfc-agent)

**D-mfc-11 (Dustin 2026-12-23): forces-only results are a BASELINE, not a solution.** They show roughly how to
approach an action and which elements are worth trying. A class or a sub-assembly counts as solved only when agents
in simulation:
- grab the parts we need exactly as they are (the same meshes our code generates);
- position them;
- execute the actions simulated before, for a complete assembly or at least whole assembly steps.

The order: first agents that do basic actions, then per-scenario actions and agentic capabilities.

What exists to build on:
- MuJoCo worlds as rows (mj-11), built from our own meshes;
- the live route `multibody_live` start/step/stop (mj-12), the stepping loop an agent needs;
- recordings and replay (mj-12);
- the arm registry and its reach / torque checks (mfc-arms);
- the forces baselines of this plan;
- the PyTorch worker `polari-torch-tools` (CPU wheel, engines ladder).

| Slice | Content | Check |
|---|---|---|
| ag-0 | Task environment: one action from the shelf plan as a MuJoCo world (arm from the registry, the part's own mesh, jig, optional hoist / lift / vice as actuators), with observation and action spaces, a reset from the forces baseline's pose, and a success predicate (the part's pose within the assembly's tolerance; nothing over a rating) | an environment resets, steps and scores deterministically |
| ag-1 | Scripted expert for the basic skills (reach, grasp, lift, transport, place, insert, release) from the reach IK and simple controllers: proves each task can be done, and records demonstrations | each skill succeeds on the 1 kg benchmark set, recorded |
| ag-2 | PyTorch policies for the basic skills: behaviour cloning from ag-1, then reinforcement learning (PPO) to fine-tune. Randomised over the cited ranges only (friction, mass, pose noise); an uncited range stays fixed and is named | success rate per skill against held-out seeds, kept with failures |
| ag-3 | Per-scenario actions: skills chained per assembly step of the shelf plan; mfc-5's shelf run becomes agent runs | each step of one sub-assembly done end to end |
| ag-4 | After-the-fact real-life check (standing ruling "check after the fact if something done by mujoco would have lead to failure in real life"): every episode replayed through the force checks (joint torques against ratings, hoist / lift / vice capacity, contact forces against part and fastener limits) | an episode that passes in MuJoCo but breaks a real limit is flagged |
| ag-5 | Toward real hardware: sim-to-real gaps listed per skill (sensing, latency, motor tier A vs B) | later |

The rating classes are run in the same order (D-mfc-5): the agent work starts on the 1 kg benchmark, whose forces
baseline exists.

**Training is deferred (Dustin 2026-12-23).** For now: plan the approach and set up the data structures training
will need, including the curriculum and the split into small agents, of which only a little is loaded at a time.
Built: `shelving/custom/agent_curriculum.py`, selftest `shelving.agent_curriculum_selftest` (15 checks, host). This
is a temporary home: the structures become row classes of their own module once its placement is decided. A new
module touches the server's registration, so that is an open question.

*Two levels (Dustin 2026-12-23):* tool-specific behaviour and tool orchestration are different things.
- **Tool agents** each actuate one tool:
  - arm: reach, grasp, lift, transport, place, insert, release, dock;
  - **gantry**: traverse, lock, unlock, index the plate, relocate. This covers the top XY gantry with its rotating
    plate and sub-gantry, and the arm tracks an arm locks to.
  - hoist: attach, haul in, pay out, hold, detach;
  - jig lift: raise, lower, hold height;
  - vice: seat, clamp, feed, unclamp.
- **Orchestration agents** command several tools' agents for one action and actuate nothing themselves:
  - sequence a step;
  - hand off between tools;
  - share a load, using `microfactory_action`'s split;
  - change a tool head;
  - clear a path between carriages.
- An orchestration stage needs an earlier stage of every tool it commands, at no harder difficulty.

*Open base models to fine-tune* (read 2026-12-23 from GitHub's licence API and the Hugging Face model cards; the
table `BASE_MODELS` keeps each source). Usable needs open code, open weights and open base models underneath.

| Model | Framework | Size | Code / weights | Verdict |
|---|---|---|---|---|
| SmolVLA | PyTorch (LeRobot) | 450 M | Apache-2.0 / Apache-2.0; base SmolVLM2-500M Apache-2.0 | usable |
| RDT-170M, RDT-1B | PyTorch | 170 M, 1 B | MIT / MIT | usable; its base encoders not yet checked |
| ACT, Diffusion Policy | PyTorch (LeRobot) | small | MIT, Apache-2.0 / Apache-2.0 | usable as architectures; their checkpoints are for other robots |
| HPT | PyTorch | 3.1 M – 226.8 M | MIT / none stated | unclear: the cards declare no licence |
| Octo, CrossFormer | JAX / TensorFlow | – | MIT / MIT | open, but not PyTorch |
| OpenVLA 7B | PyTorch | 7.5 B | MIT / MIT on a Llama-2 base | unclear |
| π0, π0.5 (openpi) | JAX first | 3.5 B | Apache-2.0 / Gemma terms | excluded |
| GR00T N1.5 | PyTorch | 2.7 B | Apache-2.0 / NVIDIA non-commercial | excluded |

How each kind of agent starts:
- **Arm tool agents**: SmolVLA as the pretrained base, or ACT / Diffusion Policy trained small from our own
  demonstrations (ag-1). SmolVLA needs camera images, and the simulator has no offscreen camera yet (open since
  mj-12).
- **Gantry, hoist, jig-lift and vice agents**: no open pretrained policy for these was found. They have few axes,
  so each starts as a classical controller (planned trajectory, force and rating limits) behind the same agent
  contract. A small learned policy is added only where control alone falls short, such as hoist sway or
  coordinated moves.
  - HPT's layout fits our small-agents plan: a small stem and head per embodiment on a shared trunk. Its code is
    MIT, but its weights carry no stated licence, so only its design can be used until that is cleared.
- **Orchestration agents**: symbolic first, then small learned policies over the tool agents.

*Where training can run (feasibility, 2026-12-23):*
- **Local devices:** none has a usable GPU on record.
  - isle-core: Intel UHD 630 integrated graphics, 6 cores, 7.7 GB, and the 2 CPU / 2 GB container cap.
  - pol-core: an HP ProDesk with no GPU, recorded in the suite's 3D-backends evaluation. It is the production
    swarm, and heavy jobs stay off it.
  - The device inventory shows 4–6 cores and 8–16 GB per box.
- **What CPUs alone can do** (MuJoCo itself runs on the CPU):
  - classical tool controllers (gantry, hoist, lift, vice), which need no training;
  - scripted demonstrations;
  - small state-based policies (simulator state in, no camera), such as behaviour cloning of an MLP or a few-million-
    parameter ACT / HPT-small;
  - modest PPO runs.
- **What CPUs cannot reasonably do:** fine-tuning vision bases such as SmolVLA (450 M) or RDT-170M.
- **Featherless AI:**
  - Its serverless product is inference only (text and some vision-language, TTS and OCR), so it cannot train.
  - Its GPU Cloud (beta) rents AMD MI325X GPUs with PyTorch on ROCm, which runs "if nothing in it depends on
    CUDA-only code".
  - Run Jobs cost from $2.29 per GPU-hour and stop at 24 hours, so checkpoints go to a network volume; instances
    cost from $2.99 per GPU-hour. Both headline rates are at EIGHT GPUs: one GPU is $2.59 (Run Job) and $3.29
    (instance), beta prices as of 2026-11-22 (same page, read again 2026-12-23).
  - Unknown: CPU cores per node (MuJoCo needs them); whether LeRobot / SmolVLA run under ROCm (a smoke test would
    tell); the energy source.
  - Sending data and code there is an external service, so it needs Dustin's approval each time.
- **Budget rule (Dustin 2026-12-23):** only fixed, budgetable cost:
  - a monthly subscription or flat monthly price; or
  - prepaid credit, provided we set the exact amount, with no automatic top-up and no overdraft.
  - Nothing billed by usage that can fluctuate unexpectedly.
- **Options that fit the rule** (read 2026-12-23 from the providers' own pages):
  - **Featherless GPU Cloud, prepaid credit.**
    - AMD MI325X with ROCm PyTorch, Run Jobs from $2.29 per GPU-hour.
    - "There is no commitment, and credit is prepaid." A Run Job sets aside credit for its full time limit before it
      starts.
    - Answered 2026-12-23 (docs.cloud.featherless.ai/account/billing): auto top-up exists but is off until an owner
      switches it on. At zero, running instances stop (container disks erased) and Run Jobs fail; network volumes
      keep billing and CAN take the balance below zero, so volumes are deleted when the work is done.
    - Its own console, credit ($10 to $10,000) and scoped API keys, separate from the serverless account.
    - Its only monthly GPU offer is a custom-quoted reservation for inference, not training.
    - Energy source not stated.
  - **Hetzner GEX45, flat monthly** (HEL1 Helsinki):
    - NVIDIA RTX PRO 4000 Blackwell SFF, 24 GB; Intel i5-13500 (20 threads, enough for MuJoCo); 64 GB RAM.
    - €214.00 per month plus a €209.00 one-time setup fee, excl. VAT.
    - No minimum term, cancellable immediately.
    - Traffic unlimited, except for the optional 10G uplink (€1 per TB over 20 TB).
    - CUDA, so there is no ROCm question.
    - Hetzner states its Finnish park has run on renewable electricity since its 2018 build, with a hydropower
      guarantee of origin for 2025–2026, and a PUE of 1.10–1.16 across its sites.
    - Its page also lists an hourly rate (€0.3429), so the server is ordered on the monthly price.
  - Hetzner GEX131 (RTX PRO 6000 Blackwell, 96 GB) at €1,499 per month: more than needed now.
  - A GPU bought for our own machine: a one-time cost run on our own electricity. Not yet priced, and the current
    boxes are small-form-factor.
- **D-mfc-12 (Dustin 2026-12-23, tentative: "it seems likely"):** training goes on Featherless GPU Cloud,
  PREPAID, by the GPU-hour (the instance rate he named: $2.99 at eight GPUs, $3.29 for one). Recommended within
  that: develop and smoke-test on an instance, stopped whenever idle; run the real training as Run Jobs ($2.59 for
  one GPU), which stop billing when the command exits, so a forgotten machine cannot spend the credit. Budget per
  purchase = GPU-hours planned x rate + volume GB x $0.30/month; credit bought is that amount.
- **D-mfc-13 (Dustin 2026-12-23): training data goes through Hugging Face as the transit ("A2"), never a
  Featherless network volume.** One repo per run (`<ns>/transit-<run>`): the isle stages in/ (code, data, resume
  checkpoint); the Run Job (no `--volume`; its container disk is erased when it ends) uploads each finished
  checkpoint with a sha256 manifest as it is written, and status.json at exit or on SIGTERM; pol-core pulls out/
  to its 2 TB store and verifies every file. The repo is KEPT afterwards ("leaving the repo is fine"); delete is
  opt-in and refused unless every check passes. Built: `shelving/custom/agent_transit.py`,
  `shelving/custom/remote/hf_transit_job.py`, selftest 14/14.
  - Cost where it sits (huggingface.co/docs/hub/storage-limits, read 2026-12-23): a free account has
    "Best-effort" public storage and 100 GB private; pay-as-you-go private storage ($18/TB/month) is listed only
    above the PRO / Team / Enterprise allowances. History counts toward usage. Not stated: what a free account
    sees at its limit. Public storage beyond "the first few gigabytes" is asked to be "genuine value to other
    users".
  - Redistribution (Dustin 2026-12-23: "a way to store and redistribute those as models"): `publish_policy`
    republishes a pulled, manifest-verified checkpoint as its own public model repo `<ns>/polari-<skill>-v<n>`
    (a version is never overwritten) with a model card: licence, base model, curriculum stage, evaluation ("not
    evaluated yet" until measured), training runs, sha256 of every file. Refused: no or non-open licence; a base
    not cleared as usable (pi0 / GR00T excluded, OpenVLA / HPT unclear). Licence: apache-2.0 (Dustin 2026-12-23), matching the SmolVLA base.
- **Proposed order:**
  1. Local CPU first: tool controllers, demonstrations, small state-based policies.
  2. For the vision-based arm agents, either:
     - one month of Hetzner GEX45, which is fixed, CUDA, renewable and holds SmolVLA; or
     - a set amount of Featherless prepaid credit for short bursts, after a ROCm smoke test.

*Small agents, loaded one at a time:*
- **skill agents**: one small, goal-conditioned policy per basic skill (reach, grasp, lift, transport, place,
  insert, release, dock, hand-off), in task space (tool-point motion and gripper), so one skill serves every arm;
- **embodiment adapters**: per arm, task space to joints, analytic (reach IK or a controller) and not learned;
- **state encoders** per part family: at first the simulator's own state, so none is needed yet;
- **sequencer**: an assembly step's skill order, from the shelf plan, symbolic at first;
- **shield**: the force checks, online and after the fact; never learned.

A scenario's *loadout* is the skills its steps use. Only the active step's agent and the next one (prefetch) are
loaded, so the peak memory is the largest adjacent pair, not the sum. An unknown policy size leaves the peak
unknown.

*Curriculum*: a graph of stages, each one skill on one task family at one difficulty.
- Difficulty axes, easiest first:
  - mass class, in the rating-class order of D-mfc-5;
  - part family: box, cylinder, plate, then our own meshes;
  - clearance: loose, sliding, close;
  - start pose: fixed, perturbed;
  - assists: with lift assists, then arm only.
- Rules, checked by `check_curriculum`:
  - no cycles, and every prerequisite exists;
  - every skill has the skill it presupposes earlier, at no harder difficulty;
  - mass classes go up one class at a time.
- A stage opens when its prerequisites are promoted. The promotion threshold is an open decision; until it is
  set, promotion is unknown.

*Data structures* (future rows):
- skill contract: observation, action and goal fields with units and frames;
- policy artifact: skill, integer version, status (planned, scripted, behaviour-cloned, reinforced, retired),
  parameters, bytes, file and licence;
- curriculum stage;
- task environment (ag-0): world, arm, the parts' own meshes, jig, actuators, reset source and randomised ranges.
  A range with no source stays fixed and is named.
- episode: kept whatever its outcome, with its recording and the after-the-fact check.

Open decisions:
- the module's placement;
- the promotion threshold;
- training compute;
- the RL code;
- grippers;
- HPT's weights licence (ask its authors?);
- an offscreen camera in the simulator, for vision-based bases such as SmolVLA.

**Open:**
- where training runs: isle-core containers are capped at 2 CPU / 2 GB, and the torch worker is CPU only;
- the RL code: our own PyTorch PPO, or an open library (licence to read first);
- grippers: which registry arms carry a gripper in their model, and grasp contact parameters from the material model.

## One action as a free body (mfc-3, mfc-4)

Code: `shelving/custom/microfactory_action.py`, selftest `shelving.microfactory_action_selftest` (15 checks, host).
`reactions` and `shared_reactions` need MechAssembly rows, which the shelf elements do not have yet (mfc-1). Until
then this module writes the same six equilibrium equations for the action's body. A linear program chooses the split
with the smallest worst utilisation, which is mfc-4.

**Supports:**
- a hoist pulls up;
- a lift pushes up;
- an arm applies a force and a moment at its tool point, with joint torques tau = tau0 + Jpᵀ F + Jrᵀ M checked
  against its cited ratings.

**Uniqueness:**
- Screw-fed hoists and lifts and servo arms are position controlled. A redundant split among them follows their
  stiffness, which is unknown, so it is reported as `indeterminate` with ok None.
- A split is unique when the position-controlled supports are determinate and every other support is force
  controlled with a stated tolerance. The tolerance's worst case is carried into every share.
- Directions held by no support are reported: one lift under a part balances it, but the part would tip.

**1 kg benchmark** (a point mass at the tool point; every reached pose of the six arms; MuJoCo Jacobians in the
capped container):

| Arm | Rating kind | A: arm alone, poses ok | worst utilisation (min / median / max) |
|---|---|---|---|
| SO-ARM-102 | stated | 42/42 | 0.43 / 0.46 / 0.88 |
| OpenArm | continuous | 71/71 | 0.38 / 0.59 / 0.98 |
| OpenManipulator-X | stall | 93/96 | 0.43 / 0.64 / 1.19 |
| PAROL6 | upper bound | 86/98 | 0.53 / 0.65 / 1.08 |
| SO-101 | stall | 0/44 | 1.08 / 1.78 / 3.44 |
| Koch v1.1 | stall | 0/24 | 2.42 / 2.45 / 2.66 |

**C: arm plus a force-controlled jig lift fails at every pose.**
- The setup: 3 motors, slave 2-111, master 2-006, and a 4.64 kg platform. That platform mass is a design choice
  at the low end of the window, not a design.
- The lift's force tolerance is at least 235 N, because the master's break-out friction is multiplied by the
  12.3× area ratio. The best pair of all 88 × 88 is still ±20.96 N, above the 12.26 N factored load.
- So at 1 kg an O-ring lift cannot share the load with an arm under force control.

**What that leaves at 1 kg:**
- the arm carries the part alone (four arms pass), or
- the lift carries it alone, position controlled, while the arm releases as in D-mfc-8. The jig's locating faces
  then hold the free directions (their capacity is not yet modelled).
- Sharing between the two needs a stiffness model (`shared_reactions`, after mfc-1) or lower-friction seals
  (not read).

## Jig lift (mfc-lift)

Code: `shelving/custom/microfactory_jig_lift.py`, selftest `shelving.microfactory_jig_lift_selftest` (17 checks,
host only, among them Parker's own worked example).

**Layout (most adaptive first).** A slave ram (plunger cylinder, one rod-gland O-ring) under the jig's platform,
single acting, lowered by the platform's weight. A master ram of the same kind is pushed by the standard SRM drive
unit through a self-locking lead screw. The one drive unit thus serves vices, lifts and gantries, and the area ratio
of the two rams is the reduction. Areas and forces use OSE's equations (`openmachines_hydraulics`). With power off,
the self-locking screw holds the pressure. No cited O-ring leakage rate exists here, so how long it holds is unknown.

**Seal friction**, Parker O-Ring Handbook ORD 5700 (2007), Section V:
- running friction F = fc·L + fh·A (§5.11.2), with L and A per size from Table 5-4 (copied as printed);
- break-out at most 3 × running, for 70 durometer on an 8 µin surface (§5.11.1);
- fc at the gland's maximum squeeze (Design Chart 5-2-a);
- Figures 5-9 and 5-10 are images. They were read by pixel from a 400 dpi render, calibrated on the gridlines,
  with the read tolerance added:
  - fc slopes: 0.0665, 0.1220 and 0.160 lb/in per % for 70, 80 and 90 Shore A. For 70 Shore A the text's
    example (0.7 at 10 %) is larger than the reading, so 0.070 is used.
  - fh from 11.3 psi at 27 psi to 70.7 psi at 2898 psi.
  - The model reproduces the worked example (2-214, 1500 psi: 23.65 lb) to within 3 %, on the high side.
- The friction holds only inside the curves' basis: chrome surface, MIL-H-5606 oil, room temperature, and speed
  over 1 ft/min. Slower feeds are refused, not extrapolated.
- Only 70 Shore A has a stated break-out ratio.

**1 kg class** (solved SRM curve; Tr8x1.5, POM nut, self-locking; 88 gland sizes paired as slave × master):
- 2 motors: no pair works. 3 motors: 27 pairs work.
- **Seal friction dominates.** At 1 kg the slave's break-out seal friction (20–46 N) is above the factored load
  (12.3 N).
- Least energy: slave 2-009, master 2-006, 0.70 J per mm of lift at 24.7 mm/s, for 0.012 J of useful work.
- Platform: its mass is unknown (no design yet). The design window is 3 motors, slave 2-111 (11.08 mm ram) and
  master 2-006:
  - the lift raises 1 kg plus a platform of at most 9.40 kg;
  - the empty platform lowers itself against the slave's break-out friction above 4.64 kg.
  - Below 4.64 kg it needs a return spring or a double-acting ram, neither modelled yet.
- Stroke: no sourced value, so time and energy are given per mm.

**Open:**
- platform design and mass;
- jig stroke;
- O-ring static leakage (holding time);
- guide bushing friction under an off-axis load;
- fluid stiffness;
- seals other than O-rings (lip seals, ISO 7986 / ISO 10100 friction tests, not read);
- heavier classes stay electric (D-mfc-10): the Power Cube only where the electric route is shown unsolvable.

## Tools at jigs (mfc-tool)

**D-mfc-7, RULED (Dustin, 2026-12-23).** A drill or driver used at a jig is three capabilities, checked separately:

1. **Carry (the arm).** The arm brings the tool (benchmark: a 0.31 kg compact driver) to the jig's dock and holds it
   there. Check: reach plus the tool's holding torques within the arm's cited joint ratings. The arm carries no
   process force.
2. **Hold (the jig).** The tool head snaps into the jig's dock, which fixes its position and takes the tool's
   reaction torque and the press force's reaction. Requirement: the tool's maximum torque x 1.25.
3. **Press (a standard vice).** A motorised vice wraps the tool head and the dock and presses them together with the
   process force, once both are in position. A series of standard vices covers the force range. Each is a ganged
   open-SRM lead screw (the mfc-2 hoist actuator), self-locking, rated with one motor failed and x 1.25.

While the vice presses, the arm must not fight it: it either releases the tool (the tool stays in the vice) or goes
compliant. Which of the two is open.

**D-mfc-8, RULED (Dustin, 2026-12-23): jig-side vices, light locking heads, bit switching by head rack.** The
standard vice belongs to the jig side, not to a second arm and not to the tool. The arm carries a light head (driver,
bit, depth stop, locking nose) and seats it in the jig's dock. The vice takes it, and the arm lets go during the press,
so the "release or go compliant" question is settled as release. Bits are switched by swapping whole heads from a rack
on a kinematic coupling (balls on grooves, as Jubilee does; CC BY 4.0). One head with a ball-lock bit holder is the
alternative. Prior art: positive feed drills whose nose locks onto the drill template (US 4,128,361; US 4,668,134;
US 4,850,755), clamp-up robot drill heads (US 4,613,262; US 5,848,859; US 6,514,018), and depth-stop cages
(US 5,096,342). All of these patents have expired.

**D-mfc-9, RULED (Dustin, 2026-12-23): every vice drive is kept as an option, chosen per scenario.** Turning the
vice screw takes little torque: 80 N x 1.25 on Tr8x1.5 with a POM nut is about 0.12 N m at the input,
T = F L / (2 pi eta). Every vice has one standard input: a hex or spline socket with a chamfered lead-in and a
spring-loaded plunger, aligned by the head's kinematic seat in the dock. The motor counts turns and reads current, so
it can tell when the coupling has engaged. The options, in the order they are tried (`DRIVE_ORDER`):
(4) **spring**: wound once, the spring supplies the feed and the depth stop ends it. It is preloaded so the force at
the end of the stroke is still enough, and the start force must stay within the vice and dock ratings. If it works
it is the best. **Winding:** the vice's self-locking screw compresses the spring against the feed carriage, and a
driver head seated on the vice's standard input turns that screw, the way it drives a screw. The screw holds the wind.
The arm only seats the head, because winding takes more turns than a wrist joint can travel. **Over-wind and excess
(Dustin, 2026-12-23):** the spring may be wound past the minimum as margin. A preloaded slip or breakaway limiter
between the spring and the carriage caps what reaches the tool and the dock, and turns the excess into heat
(`dissipated_j`), so over-wind above the limit is margin, not extra force. A hydraulic check (dashpot) can meter the
feed speed, as the hydraulic checks of air feed drills do (US 2,953,122; US 2,825,427; US 2,852,965).
(1) **head**: the head's own motor drives the vice input through a fixed ratio (positive feed), and feed per turn is
lead / ratio.
(2) **gantry**: a shared drive unit on the top gantry couples to the input.
(3) **vice motors**: motors in every vice. The least efficient option, a last resort.
**Built first (Dustin, 2026-12-23: the most adaptive and generalizable option first): the standard drive unit.** It is
one ganged-SRM unit with the standard output (`unit_curve`, `drive_unit`, `unit_feed`). The same unit counts as
'gantry' when the top gantry holds it and 'vice_motors' when it is fixed to a jig. Motor current sets its force
anywhere up to its rating, and the force holds over any stroke. On the solved curve with Tr8x1.5/POM, direct drive and
one motor failed: 3 motors give up to 33 N, 4 up to 49 N, 6 up to 82 N. Six motors at 80 N over 10 mm feed at
25 mm/s, take 0.40 s and use at most 10.1 J, against 0.8 J of useful work. A spring does not do better: it stores
energy over its whole preload, not only the stroke, through the same 20 %-efficient screw, and its limiter wastes
the over-wind. A reduction stage would raise force and efficiency once its efficiency is cited.
`choose_drive` takes the first option that passes and keeps every option's result, failures included. A spring rate
or gear efficiency with no source stays unknown.

Code: `shelving/custom/microfactory_tool_press.py`, with `carry`, `dock_requirements`, `vice`, `vice_series` and
`press`. A process force with no source stays unknown and is not guessed.

**First results (2026-12-23).**

- *Carry.* Sweeping the 0.31 kg tool over every pose each arm reached: SO-101 cannot hold it at some poses. The others
  can wherever they reach.
- *Hold.* The Bosch GO (5 N m) needs a dock good for 6.25 N m, and the Makita DF001D (9 N m) one good for 11.25 N m.
  Both torques are third-party figures (Lectura Specs). Every arm resists only 0.5-4.1 N m about the tool axis, so the
  dock must carry the reaction.
- *Press.* With direct drive on the solved open SRM (worst condition 0.0247 N m at 1000 rpm), Tr8x1.5 with a POM nut
  gives 20.6 N per motor (screw efficiency 0.20). Four motors are rated for 49 N; six for 82 N, which covers the
  67-80 N people apply when screwing at maximum torque (Hickok et al., HFES 2014). That figure is a human comparison,
  not a measured requirement. A drilling feed force for our bits and materials has no source yet, so it is unknown.
- A reduction stage between motor and screw would cut the motor count, once its efficiency is cited. Self-locking
  itself costs efficiency, since a self-locking screw stays below 50 %.

## Remote-drive arms (mfc-rd)

**D-mfc-6, RULED (Dustin, 2026-12-23).** The current open arms stay as they are, each with its exact sources
(`materialsScience/arm_models.py`). Alongside them we develop external drives and pulley or tendon systems, to build
realistic, fully open equivalents from abundant materials. The reason is that our motors (ganged open SRM) are heavy, so
they belong off the arm, and their force has to be carried to the joints.

### Prior art (each entry says only what its source says; a licence not checked is marked so)

| Work | What it shows | Source | Use to us |
|---|---|---|---|
| Townsend, Eberman, Salisbury, DiPietro: "Compact cable transmission with cable differential" | pretensioned cable on smooth flange-less pulleys forms a differential; long, narrow links for whole-arm manipulation | US 4,903,536 (appl. 07/184,273); same title US 5,046,375 (MIT, granted 1991-09-10) and US 5,207,114 | the basis of cable-and-cylinder joints (WAM). The family was filed 1988-1991; confirm its terms have ended before relying on that |
| MIT AI Lab report, April 1988: "The Effect of Transmission Design on Force-Controlled Manipulator Performance" | a 1-DOF testbed for Coulomb friction effects, and a cable-driven 4-DOF whole-arm manipulator | dspace.mit.edu/handle/1721.1/6835 (AITR-1054) | design method for stiffness and friction in cable joints |
| Nguyen, Chow, Dhyan, Zhang, Han, Wong, *Robotics* 2024, 13, 128 | UR5-scale 6-DOF arm; the three wrist DOF are cable-driven with their motors moved to the shoulder base; wrist 0.8 kg; 5 kg payload target; a cable tightener that reduces stress at the locking end; cable durability test | mdpi.com/2218-6581/13/9/128 (open access) | closest match to our case: heavy motors moved off the wrist. Cable material and pulley sizes still to be read from its §2.2, 2.3, 4.1 |
| Luo et al., D3-Arm (arXiv 2502.12963, 2025) | fully decoupled cable-driven arm with all electrical parts at the base; 1.29 mm mean positioning error; 2.0 kg payload | arxiv.org/abs/2502.12963 | all-motors-at-base layout; licence of any files not checked |
| Kim, IROS 2015, "Design of low inertia manipulator with high stiffness and strength using tension amplifying mechanisms" (LIMS) | cable-driven manipulator; a tension-amplification mechanism keeps stiffness and strength; 1-DOF and 3-DOF joints combined into a 7-DOF arm | doi 10.1109/IROS.2015.7354208 | a way around the low stiffness of plain cable joints |
| Hirose and Ma, ICRA 1991 (coupled tendon drive); Endo, Horigome, Takata, IEEE RA-L 2019 (Super Dragon) | coupled tendons share the gravity torque across wires; a 10 m arm for 10 kg at the tip, synthetic-fibre tendons plus a thick weight-compensation tendon. A later terminal fixing holds 91.3 % of rope breaking force; static friction 0.0438 for a UHPE-sleeved rope against 0.237 for stainless wire rope | Tokyo Tech repository (t2r2.star.titech.ac.jp) copies | gravity sharing, so the base motors carry less; rope end fixing is its own design problem |
| REWW-ARM, "Remote Wire Drive" | a base motor unit drives a distal mechanism through a wire transmission | arXiv 2512.06192 | remote drive over a distance |
| igus robolink | joints driven by antagonistic cable pairs through separable Bowden cables; drives in a separate module; igus states 3800 N Dyneema drive rope | igus documentation; Fraunhofer IFF ALEXA | product, not open: prior art only. The 3800 N figure is a vendor statement |
| Hangprinter | open cable-driven parallel robot (spools, ODrive), redundantly actuated | hangprinter.org/FAQ: repo GPLv2, auto-calibration MIT | open spool and line handling; also relevant to mfc-7 gantries |
| New Dexterity Open Bimanual Manipulation System; GummiArm; jshet/Capstan-Drive | Bowden-driven elbow with the motor away from the joint; a 3D-printable tendon arm; a capstan reducer test stand | github.com/newdexterity/Open-Biomanual-Manipulation-System, github.com/GummiArmCE, github.com/jshet/Capstan-Drive | open starting points; **licences not checked** |

### Theory we need (and where it comes from)

- **Capstan and sheath friction.** Euler-Eytelwein (T_out = T_in e^(-mu theta)) is the nominal model. Coulomb, Dahl
  and LuGre models, and distributed models for any curvature and pretension, are in the tendon-sheath literature
  (Palli, Borghesan, Melchiorri, *Tendon-based transmission systems for robotic devices*, 2012; arXiv 1807.03731).
  mu comes from the material model's pair data via interaction(), never a side file.
- **Stiffness.** Cable stretch (EA/L), sheath compression and pretension set the joint stiffness. LIMS-style tension
  amplification is a known way to raise it.
- **Rope life.** Bending fatigue over sheaves is governed by D/d and by tension (Feyrer, *Wire Ropes*, 2007,
  regression models with per-construction coefficients, still to be read). Crosby's table gives relative bending life 1.0
  at D/d 12, 2.1 at 16 and 10 at 30. Rope safety coefficients already in `microfactory_rating` apply: EU 2006/42
  rope 5, textile 7; OSHA rope at 20 % of breaking strength.

### Materials (abundance is the aim; only what the sources say)

- **Steel wire rope.** No measurable creep in the Tokyo Tech test. It is the abundant default for tendons and hoists.
- **UHMWPE (Dyneema-class) rope.** 1/5 to 1/8 the density of stainless wire rope, and better repeated-bending
  durability in some conditions. It creeps under persisting load, and heat degrades it. Polymer feedstock, so it is
  not our abundant baseline. Keep it as a comparison.
- **Aluminium.** Pure aluminium wire breaks after relatively few cycles in bending-fatigue tests; 6000-series alloys
  do better (US 10,902,966). In ACSR, steel carries the load and aluminium the current. So aluminium is not a
  tension-member candidate here.
- **Kapton (polyimide film).** No source found for it as a tension member. Its possible role as a sheath liner or
  insulation is **unknown** until a source is read.

### Slices

| Slice | Content | Check |
|---|---|---|
| rd-0 | This prior-art table as data: each work with its source, licence (checked or not) and what it is used for | every row cites; unchecked licences flagged |
| rd-1 | Cable/capstan joint model: pretension, Euler-Eytelwein loss over the wrap and the routing, EA/L stiffness, efficiency. mu from interaction() | selftest against a hand calculation |
| rd-2 | Tendon-sheath (Bowden) model: Coulomb first, distributed later, with the sheath's total bend angle | selftest: straight sheath loses nothing; loss grows with bend angle |
| rd-3 | Rope life and safety: standards coefficients (done in mfc-1), D/d and Feyrer once its coefficients are read | refuses a rope with an unread coefficient |
| rd-4 | A remote-drive equivalent of a reference arm: the same kinematics as an existing entry (its files unchanged), joints driven from base-mounted SRM gangs through MuJoCo tendons and pulleys | the equivalent reaches what the reference reaches; joint torques fit the ganged SRM with k = 1 |
| rd-5 | Replay review: the simplified cable model against a detailed one on demand (the simplified-models rule) | the review run is kept |

## Open decisions (Dustin)

- **D-mfc-10 (ruled, Dustin 2026-12-23):** push the electrical route (ganged SRM drive units) as far as it goes for
  every class. The OSE Power Cube is a last resort, used only where a scenario cannot be solved electrically, and
  that failure is kept as a run that shows it.
  Why (Dustin): Polari's goal is a fully closed-loop, eco-friendly economy. Even a renewable biofuel, such as the
  Power Cube's engine burns, still produces combustion emissions. Electric only is the route to net-negative
  manufacturing, so the vast majority of the work should run on electricity.

- **D-mfc-1, RULED (Dustin, 2026-12-23): load factors.** Every load is checked against all of the standards
  below at once, each with its own margin, failures included. Directive 2006/42/EC Annex I governs by default: static
  1.25 (1.5 if hand-operated), dynamic 1.1, rope 5, chain 4, textile accessory 7. The OSHA 1910.179 rules apply
  alongside: rope 20 % of its breaking strength, and a self-setting holding brake of 125 % of the full-load torque,
  or 100 % each when there are two. A belt as the lifting member has no coefficient in these texts, so it is a named
  gap. Each ganged motor actuator survives one motor failure (k = 1). That is our own declared choice: the remaining
  motors must still meet the load × 1.25. Code: `shelving/custom/microfactory_rating.py`.
- **D-mfc-5, RULED (Dustin, 2026-12-23): lowest class first.** Ratings are solved from the lowest class up, and a
  class is unlocked only when every lower class is solved. Each class has a benchmark sample: the class's full mass
  as a rigid point load, standing for its OSE sample, with geometry and insertion force unknown. Start at 1 kg.
- **D-mfc-2, RULED (Dustin, 2026-12-23): rating classes.** Equipment is rated for parts or sub-assemblies of up to
  **1, 5, 10, 25, 50, 75 and 100 kg** (100 kg at most) moved as one piece. These classes are the general design
  basis for future parts. Every element's capacity, and each configuration's, is reported as the highest class
  it is proven to handle. Sample assemblies for each class come from our own assemblies where they exist, otherwise
  from OSE machines' modules with a stated (cited) mass. openmachines stores no masses yet, so finding them is
  mfc-0.
- **D-mfc-3, RULED (Dustin, 2026-12-23): array-level classes 150, 200 and 300 kg**, to see how far the limits go.
  Above 100 kg is too dangerous on a shelving unit, and making a shelf stable enough for it would make shelves too
  expensive. So 100 kg and below is shelf work, and 150 to 300 kg belongs to non-shelf assembly arrays only.
- **D-mfc-4, RULED (Dustin, 2026-12-23): array goal classes 500, 1,000 and 1,500 kg.** These set a higher boundary
  goal: a full tractor assembled by automation. It is not realistic in the short term. The basis is a bracket of the
  latest stable LifeTrac (v20.12, the last one built), since its own pages state no mass. Cited figures: 136-272 kg
  per track unit, 181 kg per Power Cube, and OSE's 800-1,200 kg design estimate for the unbuilt v2025. Together they
  give about 1,000 kg, give or take a few hundred (`openmachines_rating_samples.LIFETRAC_BRACKET`).
