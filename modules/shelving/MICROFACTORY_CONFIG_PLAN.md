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
| mfc-3 | One action as a free body; the elements whose regions cover it as supports; solved by reactions/shared_reactions; utilisation per element | selftest: a two-hoist share equals the lever rule |
| mfc-4 | Splitting: choose elements and attachment points to minimise the worst utilisation | selftest: a symmetric case splits evenly |
| mfc-5 | Shelf plan run: every action of the shelf assembly, one at a time; per-action feasibility; the shelf's "likely" sub-assembly list | the run kept, failures included |
| mfc-6 | At-rest and lock states as preconditions of an action (carriage locked, hoist locked, shelf at rest for hand-off) | selftest |
| mfc-arms | Every open handler arm modelled for the optimiser: a registry of each arm's open MJCF/URDF (licence, explicitly named arm joints, its tool point), all run through the same reach check and a joint-torque force check | each arm loads; reach and force per arm |
| mfc-7 | Configurable, simulated gantries: top-mount (XY, rotating plate, z-hoists) and side-mount (the external arm tracks). Built on mech's gantry_check / drivetrain_check (axes, motor through reducers), forces first, then MuJoCo with prismatic joints for replay | selftest: a configured gantry solves; a MuJoCo gantry moves to its commanded pose |
| later | Gantry and elevator structure from shelving and mech_rails; motion; MuJoCo replay of a solved action; the top-gantry motor bench runs | – |

## Open decisions (Dustin)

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
