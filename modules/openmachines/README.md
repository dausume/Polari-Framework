# Open machine designs (`openmachines`)

OPTIONAL rows for mech's manufacturing feasibility and the catalogue of open designs (arc **ose**, slices **ose-1** and **ose-4**; suite
`AI-Notes/plans/OSE_MACHINES_SURVEY.md`). Open machine designs that pass the source licence rule (commercial use and
derivatives allowed), as rows of mech's `ManufacturingCapability` and `ManufacturingLimit` classes, referenced by name
(`pkg.mod:Class`, the same pattern as `shopprofiles`), plus (ose-4) the module's own catalogue classes. It imports
nothing from mech. Removing it breaks nothing.

**Kind:** polari-app (sample data) · **agent tier:** member · **requires:** mech

## What it seeds (`openmachines_seed.py`, `OPENMACHINES_SEED_PAIRS`)

**ManufacturingCapability (19).** `is_prior` is set on every capability. Each one's notes give the source page, the
date read (2026-12-11), the status as the page states it, and the licence.

- **Open Source Ecology** (CC BY-SA 4.0):
  - Induction Furnace (research).
  - Welder-driven arc furnace (research).
  - **Aluminum Extractor** (see the warning below).
  - Press Forge and Rod and Wire Mill (research).
  - CEB Press v17.08 (product release).
  - Ironworker.
  - D3D CNC Circuit Mill.
  - CNC Torch Table (rebooting).
  - Four D3D printers.
- **Precious Plastic** (CC BY-SA 4.0): Sheetpress Pro, Extrusion Pro and Basic, Injection Basic.
- **Farm Hack** (CC BY 4.0): BioBeast hydraulic briquetter, and the hop oast / tray drier.

**ManufacturingLimit (37).**
- 36 are cited. Each limit's source is `URL (read 2026-12-11): quote`.
- One is derived: the BioBeast press force, π·2.5²·3000 psi = 262.0 kN (26.7 tf), with the arithmetic in its notes.
- Figures keep the units the page prints.
- D3D bed sizes are `bed_x` / `bed_y`, never `build_*`, because a bed is not a print envelope.
- Machines whose pages state no numbers have **no limits**, so mech-capability-coverage names them as gaps. They are
  the arc furnace, Press Forge, Rod and Wire Mill, Ironworker (its force figures conflict) and Torch Table.

## Every OSE project as rows (ose-4)

Three classes of this module (`objects/open_design/`):

- **OpenDesignProject**: one per OSE project as OSE presents it.
  - The 50 GVCS machines, with the chart category and the stage the GVCS chart's colour key states (Planning,
    Design, Prototype, Almost done, Full Release).
  - Their documented versions and modules (`parent`), the housing projects, the part libraries.
  - `status_stated` quotes the page's own words. Nothing in these rows is our assessment.
  - A machine that makes things has a mech ManufacturingCapability (`capability_ref`), whose `tool_ref` names the
    project row back. ose-1's capabilities now point at their projects; ose-4 adds a capability for every other OSE
    project that makes things.
- **OpenDesignSpec**: one per figure a page states (engine hp, block size, mass, cost), in the units the page
  prints, with the page URL, the date read and the **exact quote**. The build tool rejects any figure whose quote is
  not an exact substring of the saved page text, or whose number is not printed in the quote. Capability figures
  that were achieved or are in a released design also become ManufacturingLimit rows; targets never do.
- **OpenDesignFile**: one per reference CAD file of the store (D-ose-2: OSE's FreeCAD and CAD files used directly as
  reference geometry with the source recorded). A pointer: origin (repo + commit, or wiki file page), sha1, size,
  the path inside the store, and the FreeCAD 1.1.4 measurements (opens, objects failing recompute, top-level
  solids, invalid shapes, bounding box) or the STL triangle count. The bytes are never committed; the store's
  location is a deployment setting.

The rows are generated from the store and the saved pages (`custom/ose_projects.json`, `custom/ose_files.json`), never
hand-edited. Pages were read 2026-12-15 (MediaWiki revision ids recorded), without the wiki API.

## Aluminum Extractor: taken in with a warning (D-ose-3)

Dustin ruled on 2026-12-11 (relayed by econ-core): take it for now, flagged as **not an ideal solution, and it
carries risks**. Its byproducts **fail byproduct closure** (D-mfr-9):
- **Hydrogen fluoride and fluoride.** ATSDR: "Fluorine cannot be destroyed in the environment; it can only change
  its form", and fluorides "accumulate in plants and animals".
- **PFCs (CF₄ / C₂F₆), inferred** from the Hall-type carbon-electrode cell. EPA gives CF₄ "a lifetime of 50,000 years".

The capability's label and notes, and each of its limits, carry the warning. No emission tolerance is seeded. When
econ's mfr-4 lands, its process row carries "fails closure: accepted with warning".

## Engineered items (ose-2)

`openmachines_items.py` seeds rows of engineered_items' classes by name (only when that module is enabled):
three facet templates and 12 link rules. `eit-build-items` then builds one item per machine, version, module and
building (132):

- **at-open-machine** (GVCS machines and their versions; a version is a child item of its family):
  - `mechanical/open-design`: the project row;
  - `stated-specs`: the OpenDesignSpec rows;
  - `reference-files`: the OpenDesignFile rows;
  - `part-library`: optional;
  - `assembly/modules`: optional;
  - `manufacturing/capability` and `limits`: through the class-qualified tool_ref;
  - `material/refinement`: econ's RefinementImplementation rows that name the capability.
- **at-open-building:** open-design, stated-specs, and optional files and modules.
- **at-open-module:** open-design, with optional specs and files.

Required leaves that nothing fills read as `missing`. Today that is 101 `reference-files` (mostly Planning
machines, and versions whose CAD sits under the family) and 34 `stated-specs`.

## Wave 3 (2026-12-16)

- 28 more wiki pages read from Category:GVCS and its second page. New projects:
  - bandsaw, lathe, injection molder, roller table, LifeCat 1.0;
  - Ironworker 2 and 3, Power Cube VI, the loader-mounted cement mixer;
  - the CEB cylinder and power-electronics construction-set modules;
  - the fermentor and fluidized-bed reactor (research; goals only).
- OSE's own software on GitHub, with each repository's licence: Iconic CAD (AGPL-3.0), Iconic Tutor (AGPL-3.0) and
  the OSE Library Workbench (no licence file, so D-ose-1).
- Capability rule tightened: an off-chart project needs a figure of a built or designed machine. Goals alone give
  no capability.
- The pages first set aside are now projects too (Dustin 2026-12-16: "the tools ... skipped over from OSE need to be
  brought in as well"):
  - AR4 Robot Arm, as `other:ar4-robot-arm`: an outside product, kept for reference only;
  - the flash steam generator and Electronic Valve Engine (steam-engine modules), the geothermal pump, the
    electromagnetic plasma distillery, and Microhouse 2.
  - Hooi Riek is the Dutch page of the Hay Rake; that row says so.
  - Commercial reference units appear only under `benchmark_*` keys, and those never make a capability.
  - The cellulose acetate, PLA and polyethylene-from-ethanol pages are process pages. They are references in the
    suite's GAS_HANDLING_PLAN, not machines.
- Outside open hydrogen and gas projects (publisher `other`, 28 rows, `custom/other_projects.json`):
  - each carries its own licence with quoted evidence;
  - without a licence, or with an unverified one, the row is "reference only";
  - no figures (their pages are not saved here).

## Wave 4: the whole wiki (2026-12-16)

Dustin, 2026-12-16: "do not disregard machines not in the original catalogue ... make sure you pull every machine".

- Every page in the wiki's machine, energy, agriculture, habitat, industry, materials and transport categories was
  crawled to a fixed point: 1934 pages not yet read.
- Each page was triaged into machine / version / module / outside machine / process / topic, with a gas flag.
- Machine pages, and borderline topic pages, were read whole. Figures went through the same exact-quote check;
  numbers given only as words ("four inch") were dropped.
- Result: 565 projects (440 OSE, 125 outside) and 1525 figures. That includes 80 projects that make, convert, store
  or burn a gas or fuel, each with "Gas handling: relevant" in its notes. These feed the suite's GAS_HANDLING_PLAN.
- Concept-stage machines are in. Their goals stay `target` and never make a capability.
- Outside designs that OSE pages document (`other:<slug>`) are reference only. They have no figures, except the AR4
  arm from wave 3.
- Corrections to the extractors' output are written out, each with its reason, in the ose-tools `wave4_fix.py`. For
  example: an outside EDM's speed is not an OSE figure, and contributor estimates count as goals.
- 24 new ose-4 capabilities. The sawmill, filament maker and drill press capabilities now sit on their documented
  versions, the family rule.

## Gas streams (arc gas, D-gas-1)

Dustin ruled D-gas-1 on 2026-12-16 (suite GAS_HANDLING_PLAN):
- econ builds the gas materials and processes;
- openmachines builds the machines and their capabilities;
- the two meet by name (plan §4.3).

- `OpenDesignGasRole` (`custom/gas_roles.json`, provenance gas-1):
  - one row per gas or fuel stream a page states: what the machine does with it (produce, condition, convert,
    split, store, use), which way it runs, the gas name and the feed;
  - `process_hint`: the econ physics it belongs to (gasification, water-electrolysis, pressure-swing-adsorption,
    ...);
  - the exact quote, and a composition only when that quote states it. No typical compositions.
- 204 streams on 80 projects. Built by ose-tools `merge_gas.py`, which checks every quote against the saved page.
  `gas_curation.json` drops 8 streams, each with its reason:
  - streams of commercial units a page quotes (the Mainspring linear generator, an ozonator);
  - gas streams only inferred from the word "gasifier";
  - the goals-only fluidized-bed reactor.
- **Capabilities.** A machine whose page gives no other making process gets one from a product stream it puts out,
  built or designed (process = the physics hint).
  - From a gas stream: the acetylene generator, agricultural CO2 generator and hydrogen filling station.
  - The gasifier burner and the biodigester were kept out as "a refinement route, not a part-making capability".
    D-gas-1 makes producing a gas a capability, so both now carry one. The old reasons are kept under
    `superseded` in ose-tools `curation.json`.
  - The nickel-iron battery states hydrogen from water, but the GVCS chart places it at Planning, so it gets none.
  - econ's RefinementImplementation rows name these `ose-<slug>` capabilities, as in ose-3.
- **What never counts:**
  - emissions: flue gas, water vapour, the CO a stove burns down;
  - goals;
  - outside designs. These stay reference only and get no capability at all.
- **On the items:** each item shows its streams as an optional `material / gas-streams` facet (link rule
  `eit-rule:open:gas-streams`).

## Machine priority (arc mpm, mpm-1)

Dustin chose "Bootstrapping" on 2026-12-16 (D-mpm-1): the machines that make the parts of other machines come
first. Plan: suite `AI-Notes/plans/MACHINE_PRIORITY_AND_MODULAR_SHAPES_PLAN.md`.

- `MachinePriorityWeights` (one row, `mpw:bootstrap-first`) is the policy:
  - component weights: bootstrap 0.5, maturity 0.2, documentation 0.2, shared 0.1;
  - the tiers of part-making processes: 1 = makes machine parts (cut, drill, punch, weld, print, cast, forge,
    PCB); 0.5 = makes their feedstock (filament, shredded plastic, extracted aluminium);
  - the score of each GVCS stage.

  These are knobs; edit the row to re-rank.
- `MachinePriority`: one row per OSE machine or version (346), with score, rank and each component's inputs and
  reason.
  - Bootstrap comes from a capability, or from the page's stated purpose. A welder at GVCS Planning is still for
    making parts; its maturity is scored separately.
  - Documentation is stated figures plus CAD files in the store.
  - Shared is min(1, module groups / 3), from mpm-2.
- Today's top: torch table, 3D printer, circuit mill, induction furnace, drill press, ironworker.

## Shared module groups (arc mpm, mpm-2)

Dustin chose hydraulics / Power Cube as the first group (D-mpm-2). Grouping machines by the modules they are built
from is what lets each module be stored once, as one parametric shape, and reused.

- `MachineModuleUse` holds 125 quoted facts on 83 machines, for example "powered by a Power Cube" or "built from
  hydraulic cylinders".
  - Each quote is exact text from the machine's own wiki page. Navigation boxes do not count.
  - A variant or quantity is only ever the quote's own words.
  - A use that is ambiguous or only mentioned has status `mentioned`.
  - Tools outside the repo: `~/mech-app/ose-tools/merge_modules.py`, `module_curation.json` (drops and variant
    fixes, each with a reason) and `mpm2/` (brief, agent output).
- `MachineModuleGroup` has one row per module.
  - Members are machines with an achieved, design or target use. Counts are derived, never typed in.
  - The module's own project is set where OSE documents the module, for example `ose:power-cube`.
  - Power Cube 24 (+12 mentioned), hydraulic motor 17, pump 15, cylinder 14, Quick Attach 9, Universal Axis 5.
- These groups feed MachinePriority's `shared` component.

## Parts stored once (arc mpm, mpm-3)

Machine BOMs are broken into three kinds of row. Each stock section and each distinct part is stored once, so
machines that share stock or parts share rows.

- `MachineStockSection`: geometry only. Its name is a hash of the family and the section numbers in mm.
  - Example: the 2"×2"×1/4" angle is one row, used by both LifeTrac v25 and Power Cube VII.
  - `mech_family_ref` is set where mech already has a generator: rectangular-tube and solid-round-rod.
  - The other families are proposed to the mech owners: angle-section, plate, flat-bar, round-tube,
    expanded-metal-sheet and rebar.
- `MachinePart`: a stock section plus material plus the cut (length, outline, holes); or a printed body; or a
  purchased part by its spec text. Its name is a hash of those, so identical parts collapse to one row.
- `MachinePartUse`: one BOM line of one machine, with the line itself kept as the quote.
- Sources so far:
  - LifeTrac v25's generated `bom.csv` (OSE LifeTrac repo, pinned commit), on `ose:tractor` where its CAD
    files already sit;
  - the wiki's `File:Power_Cube_VII_BOM.pdf` (CC BY-SA 4.0), on `ose:power-cube-vii`;
  - **since mpm-6:** the CEB Press v17.08 BOM, on `ose:ceb-press-v17.08`. This is the Google Sheet that the
    wiki page *CEB Press v17.08* (revision 255957) links under "BOM". The CSV was fetched 2026-12-17 (sha1
    8fd16b260e). v17.08 is OSE's stable version: "Version 17.08 is our most current model"; "In 2021, we are
    still building CEB Press v17.08".

  - **since mpm-7:** the CEB press v2509P, the most recent version, on `ose:ceb-press` (where the CEB-Press repo's
    CAD already sits). Source: OpenSourceEcology/CEB-Press `v2509P/`, commit 329a1f9a0a (2025-11), parametric
    OpenSCAD.

  - **since mpm-7:** LifeTrac 6, LifeTrac's stable version ("In active use."), on `ose:lifetrac-6`. Its page says
    "FOR BOM SEE LifeTrac 6 Parts Order". That page's Order sheet is deleted (HTTP 410). The sheet it links
    "Using BOM Template" is the structural steel order (items 1-11), CSV fetched 2026-12-17, sha1 bd04b091d1.

  - **since mpm-8:** Power Cube v17.11, the most recent complete Power Cube with a BOM, on `ose:power-cube-v17.11`.
    v19.02's page has only a CAD file. v18.01 is the auxiliary cube fed from v17.11's tank. Source: the sheet
    the v17.11 page embeds under "BOM" (revision 175501), CSV fetched 2026-12-17, sha1 e6061fc6fc.

  - **since mpm-9:** the 3D printer by the version rule, and the Universal Axis as one module:
    - D3D Pro v20.07, the stable release ("Stable Release Version - D3D Pro v20.07", *3D Printer Genealogy*), on
      `ose:d3d-pro-v20.07`. Source: the sheet *D3D Pro v20.07 BOM* embeds (revision 255090), CSV sha1 76a554555a.
    - D3D Pro v23.12, the most recent D3D Pro (the genealogy lists it first, "Based on D3D Pro v20.07"), on the new
      project `ose:d3d-pro-v23.12`. Source: the sheet *D3D Pro v23.12 BOM* links, CSV sha1 6b67622e85, metric.
    - The Universal Axis (8 mm), ONE axis, on `ose:universal-axis`. Source: the *D3D Mega v23.05* BOM sheet
      (revision 289536, sha1 0fceb94344), whose axes row says "There are 11 axes: 8 z axis, 2 y axis, 1 x axis".

  - **since mpm-10:** the Bobcat-standard Quick Attach V3, male side, on `ose:quick-attach-plate`, from its CAD; **since mpm-11** its
    female side too.

  Together: 415 lines become 395 parts and 40 stock sections. The 1/2" plate row is used by five projects, the
  1/8" plate row by both CEB presses and both D3Ds. The tool is `~/mech-app/ose-tools/bom_parts.py`.
- **Which versions get a BOM (Dustin 2026-12-16):** only a machine's most recent and its most stable version
  (both if they differ), not every version. Every version is still a project row.
  - An earlier pass used the 2011 Manual Version BOM. It was taken out because it is neither version.
  - The most recent CEB press, v2509P, is read from its OpenSCAD (mpm-7, below).
- **CEB press v2509P (mpm-7), from OpenSCAD:**
  - Each CNC part is a `difference()` whose first solid is its blank. Its size comes from evaluating `vars.scad`,
    plain arithmetic (`~/mech-app/ose-tools/ceb2509/scadvars.py`). All 178 variables evaluate.
  - Units are inches (repo README: "The thickness (in inches)"), mm = in × 25.4.
  - A blank size is stated only where that first solid is a single `cube()`. f4 and a6 are unions and get no
    outline size. Tabs and holes stay in the SCAD.
  - Quantity: the assembly model's placements (`~ASSEMBLY.scad` → Dp / Fp / Ap) where the part is placed; else the
    export cut lists (`xport-*.scad`); else the CNC layout (`~CNCLAYOUT.scad`). The sources disagree (the
    model places f2 and f9 four times each, the export lists twice, the layout once), so each quote carries all
    three counts.
    - The hopper (h1, h2, h7, h8) is not in the assembly: its count is the CNC layout's.
    - d10, d11 and a6 come from the export lists; f13 only from the CNC layout.
  - The main cylinder: bore 5", stroke 16", rod OD 2.5", from its named variables.
  - The model has no bolts, hoses or fittings; those stay unstated for this version.
  - 34 plates in 1/2" and 1/8": the same two stock rows v17.08 uses (1/2" is also LifeTrac's).
- **D3D Pro v20.07 and v23.12, and the Universal Axis (mpm-9):**
  - Standard bought parts are matched by **designation** (type and size): an M3 x 25 socket head cap screw, a
    6 x 12 x 4 mm flanged bearing, a GT2 20-tooth pulley with 5 mm bore, an M6 x 10 set screw. One part row then
    serves v20.07, v23.12 and the axis. Finish and material words ("zinc plated", "SS", "Stainless") stay in the
    label and the "also:" notes; they are not part of the identity. A line no pattern matches keeps its printed
    text as its spec (v20.07's bare "m6x25" is not called a cap screw).
  - Motors are matched only where the printed spec is the same: v20.07's "72 oz in" NEMA 17 and v23.12's
    "0.5Newton-Meter" NEMA 17 stay two rows.
  - v23.12's linear bearings are 3D printed (plastic LM8UU); v20.07's are bought. They are different parts.
  - Skipped as not parts of the machine: tools (v20.07's TOOLS section, v23.12's hex keys and screwdrivers), the
    cardboard box, the filament for printing the parts, stickers; v20.07's "0.5" heat shrink (no unit) and its
    single "complete set of 3D Printed Parts" line.
  - Lengths: v20.07's "19' total" of 8 mm rod and "15'6\"" of belt are metres bought; v23.12 prints each rod
    length in mm (Rod540x8 x 8, Rod600x8 x 2, ...), so its rods get mech recipes.
  - The Universal Axis, per axis: only the Mega rows the sheet ties to its axes (rods, motor, bearings, pulley,
    flanged bearings, M3 x 25 motor screws, M6 x 10 rod set screws, motor side, idler side, carriage closure). Each
    is the sheet total / 11, and the division must be exact; the 46 linear bearings are "11 axes and 2 more for
    autoparallel", so 4 per axis. Carriages differ by axis (bed clamp, Y, X), so they are not per-axis parts.
  - What a single axis does not print stays open: the rod length is "the machine's axis length" (no mm, no
    recipe). The belt is printed as a formula, "2x + 5” per axis", which is the equation row
    `eq-om-ua-belt-length` (2x + 127 mm). The sheet does not say what x is, and neither does the row.
  - Four more machines are named Universal Axis users, each by its page quote: D3D Pro v23.12, D3D Universal
    v20.07, D3D v20.04.27 ("Uses 8 mm Universal Axis") and the CNC circuit mill ("built in 2018 with the
    Universal Axis"). The group has 9 users.
- **CAD bodies linked to parts (mpm-12):** `MachinePart.geometry_id` = `odf:<sha1[:16]>[#object]`, the `OpenDesignFile`
  row that holds the body. A link needs proof in the source, never a name that looks alike.
  - D3D Pro v23.12: its CAD page links the repo AlexandriaLittle/D3D-Pro-v23.12 (commit 880a93480e, GPL). The assembly
    there labels its parts with the BOM's own names, and for all 17 printed parts the number of labels equals the BOM
    count. 15 are linked: 10 to their own part file, 5 to the body inside the assembly file.
  - Not linked: **CarriageSide**. The BOM's one line, 5, is four different bodies (X, Y1, Y2, and Z twice), so it is really
    four parts. **Spoolholder** is in the assembly as a mesh, not a solid.
  - The axis motor side, idler side and carriage closure are the same body in v23.12, in the files the *D3D Mega v23.05
    3D CAD* page lists, and in the Mega axis assemblies (X and single Z checked). So they are now one part row each,
    used by both `ose:universal-axis` and `ose:d3d-pro-v23.12`.
  - How "same" is tested: solids, faces, volume and area, plus a fingerprint of the vertices that changes sign for a
    mirror image. Volume and area alone are not enough: the left and right rebar connectors agree on both.
  - The *Universal Axis v20.07* "Simplified" files are not linked: nothing read ties them to a BOM line.
  - The Quick Attach parts are linked to the bodies they were read from (the female end plates excepted: the file has
    them only fused).
  - Boxes in the notes are as the body sits in the CAD, not a minimum print box.
- **Quick Attach V3, male side (mpm-10), from CAD:** OSE moved to the Bobcat standard plate (*QA Plate*: "Deprecated")
  and prints no BOM for it, so the source is the saved model `File:Bobcat_QA_v3.fcstd` (sha1 d8f088d2b8; *Bobcat Standard
  Quick Attach*, "Male: File:Bobcat QA v3.fcstd - by Roberto Log"), read with FreeCAD 1.1.4 (`~/mech-app/ose-tools/qa/`).
  - Quantities: the model shows two final "MQA" solids. They are the same body, 533.4 mm apart, so one attach is two
    modules. Each component was checked to lie wholly inside the final solid. 12 rows, basis `model`.
  - Cut parts: the attach plate (6.35 mm, 241.3 mm wide), hand lever and arm connectors (12.7 mm plate; 4 connectors),
    a 50.8 x 9.525 mm tube, two pins in 28.575 mm round, Pivot 1 in 25.4 mm square. The model gives finished bodies, not
    the stock they are cut from; the sections are the bodies' own.
  - Seven objects no longer recompute in FreeCAD 1.1.4 (Sketch001, Sketch007, Fillet, Sketch015, Fusion002, Sketch020,
    Fillet002002). The shapes the author saved are complete, and only those are used; editing the model parametrically
    would need it repaired first.
  - Still open: the overall width (the module spacing is as placed; V2 says "Width spacing needs to be double
    checked"), material, welds, how the attach plate is formed and its flat pattern, the spring, threads, grades and
    nuts. Conforming to SAE J2513 is the page's claim, not checked.
  - Not used: the V2 drawing's numbers (text beside dimension lines, tied to no dimension) and LifeTrac v25's
    `BOBCAT_QA_*` values (rounded, no source). LifeTrac 6's "Bobcat quick attach geometry plate" stays its own part:
    nothing ties it to a body in this model.
- **Quick Attach, female side, and how the two sides fit (mpm-11):** `File:Bobcat-QA-female.FCStd`, current version of
  23 October 2017 (sha1 1c3da765c4, "by Josh Log"). One 9.525 mm plate bent twice, two 9.525 mm end plates.
  - Overall width: the upload comment says "Shortened to 42" to fit the MT" and the solid measures 1066.8 mm, exactly
    42". So this is the MicroTrac width (its page gives 41" for the v17.10 concept). The version before it, 12 October
    2017, is 1162.05 mm wide with the same slots.
  - The two CAD files mate at nominal: same 45 and 60 degree faces; seated mid-height the solids do not overlap, and
    both wedge pins pass through the inner slots. Play: 6.17 mm in height, 6.03 mm beside each pin. The male module
    spacing (533.4 mm) and the slot pitch (548.386 mm) differ by 14.986 mm, so the pins sit off-centre in the slots.
  - Tolerances: neither file states any. **Dustin declared ISO 2768-c (coarse) for this design on 2026-12-17 (mpm-13):** one
    `TolGeneralTolerance` row, scope `machine-project`; `openmachines_fits.py` puts its +/- on the mating dimensions
    (12 `TolSizeTolerance`, 6 `TolFit`, 3 `TolStack`) and each names that row. Bought bolts and pins do not get it.
    - The two sides go together in height: 2.17 to 10.17 mm of play (angles taken as exact).
    - Hand lever on its pivot boss (mpm-14): drawn 22.225 mm on both. Dustin chose a free-turning fit with the boss made
      smaller: H11/c11, so hole 22.225 to 22.355 mm, boss 21.985 to 22.115 mm, play 0.11 to 0.37 mm.
    - Side room for the lever (mpm-15): the CAD draws the boss step and the lever both 12.7 mm, so the lever could be up to
      1 mm too thick and get clamped by the bolt. Dustin made the step 14 mm (2026-12-17): 0.3 to 2.3 mm of side play.
      Kept in `DECLARED_SIZES` beside the drawn 12.7; the CAD file is not changed. Not checked: the shoulder bolt's length.
    - Still unknown: every other fit's intent (none is stated), the three fits with bought parts, and the side play at the
      wedge pins, because nothing says how the two modules are held 533.4 mm apart.
  - What-if only (selftest 30): with every drawn length at an ISO 2768 class, the worst case stays open at f, m and c; at
    v the height play closes up. That check moves the module spacing too, which class c itself does not.
  - The bend is drawn with a 1 mm inside radius on 9.525 mm plate. Treat it as a drawing value: the radius to
    bend with is not stated.
- **First real joints (join-5), `openmachines_joints.py`:** two `JoinRequirement` rows of composition, seeded only when
  composition is enabled. Only what a source states is filled in.
  - Quick Attach female side, end plate to bent plate: both 9.525 mm, from the CAD. No weld is drawn and nothing says how
    they are joined.
  - CEB press cylinder, rod to piston: the *CEB Cylinder* page says the cylinder has "no rod end" and "The Rod is welded
    to the Piston in my version", so there is no rod eye to join. Rod 63.5 mm (2.5 in). How the rod meets the piston is
    not stated.
  - Composition's `join-rank` recommends nothing for either and lists what is missing: material, fit-up, weld detail,
    duty, required life, governing standards, consequence of failure (and, for the rod, the joint form).
- **Seed Eco-Home 4 (mpm-16), the stable house:** the "Final" sheet that *Seed_Eco-Home_4_BOM* (revision 307303)
  links first. 367 lines, 330 different bought parts, each quoting its row.
  - **The counts are an order, not one house.** The sheet's Purpose column says "both houses", "for 3 houses",
    "150 R2000, 114 R1300" (R1300 is Seed 4 in Maysville, R2000 is Seed 5 in Savannah). So the basis is `order`, and
    each line keeps its Purpose note. Nothing is divided between houses.
  - **No unit is printed** for the counts (pieces, boxes, sheets, feet; 6220 for the PV panels may be watts), so the
    unit is `as printed`.
  - Left out: land, labour, carrying costs and travel (22 rows before the materials); 194 lines with no count; 6 with
    count 0; 5 whose count is not a plain number ("?", "12?", "696' needed"); 1 that names Savannah.
  - Lumber and sheet goods are kept by their printed nominal name ("2x6x9 precut studs", '7/16" OSB'). Actual sizes
    are not printed, so no wood stock family is made up. Link and note columns are not copied.
  - Not used: the "Master" sheet the same page links (fetched, a different tally), and the page's Drive folders.
  - **Seed Eco-Home 7** (the most recent by *Microhouse Genealogy*): its page marks the BOM at 0 % and
    *Seed_Eco-Home_7_BOM* (revision 316222) holds seven product links and no list. Nothing to bring in.
- **Power Cube v17.11 (mpm-8):**
  - 21 rows, per cube (the sheet states "# of Power Cube(s): 1"). Nearly all are bought parts: engine, pump,
    cooler, fittings, hoses, bolts. The frame steel is not on this sheet.
  - Hydraulic fluid and engine oil are fills, not parts, and are skipped by name.
  - The comment column is headed "Comments COPIED FROM PCv17.10", so its text is quoted but never read as a fact
    about v17.11 (e.g. "64 hp" beside a 16 hp engine).
  - Its expanded-steel guard (1/8" x 15" x 27") is the same PART row as Power Cube VII's, the first part (not only
    stock) shared between two versions of one module.
- **LifeTrac 6 (mpm-7), a steel order:**
  - Its quantities are for one order (48 bonding plates, 20 ten-foot 4x4 tubes); how many tractors one order
    builds is not printed. Each use says so (`quantity_basis` "order (machines per order not printed)").
  - Only the stock bonding plate's outline is printed (1/2"x8"x16"). The pivot plate is "nominal" and modified;
    the quick-attach and wheel plates are references to their DXF files (named on the page). No sizes are
    inferred.
  - The 10 ft 1/4"x4"x4" tube gets a mech recipe. Its stated hole pattern (1-1/8" every 4", first at 2") is in
    the cut, not the recipe.
  - Shared: the 1/2" plate row with LifeTrac v25 and both CEB versions.
- **CEB press v17.08 (mpm-6): what a row leaves open stays open:**
  - The tool checks each row holds the named part and that every inch value used is printed in that row.
  - Rows are quoted without the CONTACT INFO column (vendor e-mail addresses).
  - Gaps:
    - `1/4"x2" tube` doesn't say square or round, so it is family `section-as-printed`;
    - `1.5x2.5" DOM` doesn't say which number is ID, OD or wall: no mech family;
    - `1/2"x6"x10"` names no stock family;
    - the "4x8" sheet size has no unit, and the CNC-cut outlines are in the CAD, not the BOM;
    - the DOM and 1.5" shaft rows look swapped between their quantity and description columns. Both are kept as
      printed, with a note.
  - Quantities:
    - steel bought as a total length is a quantity in metres;
    - uncounted rows are one `lot`;
    - printed fractions of a pack are `pack`;
    - thread tape (neither quantity nor price) is skipped.
  - Shared with earlier machines: 1/4"x4" flat bar (Power Cube VII); 1/4" and 1/2" plate and 1.5" round rod
    (LifeTrac v25).
- Numbers come only from the BOM line. Where a BOM prints inches only, mm = in × 25.4 and the stock row says so.
  Power Cube steel lines print thickness first; each part's notes record that reading.
  Shipping lines and the shipping crate are skipped.
- **Since mpm-4:** each stock row names its mech family:
  - angle-section (new in mech);
  - plate and flat bar → drilled-plate;
  - round tube with a stated wall → annular-spacer;
  - rebar → solid-round-rod, at nominal diameter;
  - expanded metal → none.

  18 cut parts carry their blank's mech recipe and revision. Holes stay on the drawing, and each part's notes say
  how many. The recipes are built by the ose-tools BOM step (`attach_recipes`), so the seed still imports nothing
  from mech.
- Not yet: CAD bodies (FCStd) as part geometry; more BOMs. The version rule is met for the CEB press, LifeTrac,
  the Power Cube and the D3D Pro. The other multi-version machines (backhoe, sawmill, trencher, ironworker, torch
  table, filament maker) have no version named stable and no complete BOM for their newest version.

## Hydraulic modules as parameter spaces (arc mpm, mpm-4)

This covers the hydraulics / Power Cube group first (D-mpm-2). There is no default objective: each study names its
own (D-mpm-4). Everything is **metric** (mpm-4m): kW, rev/min, cm³/rev, bar, L/min, mm, mm², kN, N·m, mm/s.

- **Units:** every conversion factor derives in code from the exact definitions (1 in = 25.4 mm, 1 lb =
  0.45359237 kg, g_n = 9.80665 m/s², 1 US gal = 231 in³, 1 hp = 550 ft·lbf/s; NIST SP 811). `to_metric()` converts
  a value as a spec prints it.
- **Equations:** 10 `EquationDefinition` rows hold OSE's own formulas, restated in metric.
  - Pump flow, hydraulic power, shaft torque, motor torque / speed / power, and cylinder area / net area / force /
    speed.
  - Each row keeps OSE's imperial form (`ose_form`), its page and the exact quote: Hydraulic_Pump,
    Hydraulic_Hose_Sizing, Power_Cube_v17.10 and CEB Press Hydraulic Design.
  - The selftest proves each metric form equals OSE's form. The only differences come from OSE's rounded
    constants (1714 for 1714.29; 63025 for 63024.8), all under 0.02%.
  - 7 reproduce the worked example on their own page: OSE's imperial inputs are converted in and the metric result
    converted back. For example, 2300 psi on 19.6 in² gives 45,080 lbf (200.5 kN).
  - They are evaluated by the no-code executor (sympy). π is bound explicitly as `c`.
- **Archetypes:** 3 `PartArchetypeDefinition` rows (composition), seeded only when composition is enabled:
  `at-om-power-cube`, `at-om-hydraulic-cylinder` and `at-om-hydraulic-motor`.
  - Each lists its knobs and metric units, its equations, and the order its outputs are computed in
    (`openmachines_hydraulics.model`).
  - Each has checks. Example: the pump at relief pressure must not need more power than the engine has.
- **Stated values:** `MachineModuleParameter` holds 45 values from cited specs, converted to metric. Each row keeps
  the printed value and unit (`printed_value`, `printed_unit`).
  - Engine power 13.4–44.7 kW (18–60 hp, read as mechanical hp), pump 15.1–16.1 cm³/rev, relief 172–207 bar,
    motor 31–747 cm³/rev, bore 63.5–152.4 mm, rod 31.75–63.5 mm, stroke 203–914 mm.
  - Power Cube knobs come only from the Power Cube family. A tractor's total power is not one cube's.
  - At Power Cube VII's stated engine, pump and relief, the model gives 57.8 L/min, OSE's stated 15.2 GPM.
- **Studies:** `study_rows(slug, archetype, targets, ...)` builds one study's `ExperimentCampaign` / `Parameter` /
  `Target` rows (experiment_optimization, BayBE) on request, in metric. They are never seeded.
  - The targets must be named.
  - Bounds are the stated min..max, or are given with a basis. A knob OSE never states, such as shaft speed or
    volumetric efficiency, is refused rather than given an invented range.

## Compression and sharing report (arc mpm, mpm-5)

`MachineFootprint` rows are computed from the seeded rows by `openmachines_footprint`.

- **How bytes are measured:** the compact sorted JSON of each row as seeded. This is the same proxy for every row,
  so the ratios are fair; it is not a database page count. A part or stock shared by n machines counts 1/n toward
  each, so the machine rows add up to every row stored exactly once (selftest check 23).
- **Machines:**
  - LifeTrac v25: 60 BOM lines, 56 unique parts and 12 stock sections. It takes 68 KB as references, against 80 KB
    as one flat row per BOM line, and 1.88 MB of CAD in the store (63 scad and 19 dxf files): **28×**.
  - Power Cube VII: 80 lines and 80 parts, 64 KB against 66 KB flat. It has no CAD in the store.
  - CEB Press v17.08 (mpm-6): 57 rows and 57 parts, 58 KB against 60 KB flat; 4 of its 11 stock sections are
    rows Power Cube VII and LifeTrac already store.
  - CEB press v2509P (mpm-7): 35 rows, 38 KB against 47 KB flat. Its project holds the CEB-Press repo's 614 store
    files (60.5 MB), but those cover every version in the repo, so no ratio is claimed for v2509P alone.
  - Caveat: the references hold each part's blank, not its holes. The CAD also holds assemblies and 1.17 MB of DXF
    drawings.
  - D3D Pro v20.07 (mpm-9): 44 rows, 59 KB against 62 KB flat; v23.12: 83 rows, 87 KB against 90 KB flat.
- **Module groups:** the Universal Axis (mpm-9) is stored once as one axis (10 rows, 11 KB) plus its 9 use rows:
  15 KB, against 101 KB copied into its 9 users (**6.5×**, and more in practice, since a printer has 5 to 11 axes).
- **Module groups:** the Power Cube is stored once (its PC VII decomposition plus 25 use rows, 76 KB). Copying it
  into each of its 24 achieved / design / target users would take 1.54 MB: **20×**. A user's own variant adds
  knob values (`MachineModuleParameter`), not a copy.
- **Classes:** where each stored class's bytes go, field by field.
  - Citations (source and quote) are the largest share of every cited row.
  - Interning repeated source URLs as source rows was measured and is **not worth it**. It saves 5% on
    `OpenDesignSpec` (921 → 877 KB; 330 distinct URLs in 1,525 rows) and 17% on `MachinePartUse`. It makes
    `MachineModuleUse` larger (82 URLs in 125 rows).
- **What this says:** per-part de-duplication gains little while few machines are decomposed, because their parts
  rarely repeat across machines. The large factors come from structure: a machine is references rather than CAD,
  and a module is stored once and referenced. More decomposed machines that use the same modules raise both.

## Metric values for every spec (spec-metric)

Each `OpenDesignSpec` keeps its value and unit as the page prints them, which is the citation. Beside them it now
carries `metric_value`, `metric_low`, `metric_high`, `metric_unit` and `metric_basis`. These are derived at seed
time by `openmachines_units.with_metric`, never typed.

- **Factors:** every factor derives from exact definitions (NIST SP 811): the inch, pound, g_n, US gallon, mile,
  mechanical hp, BTU (IT), torr, conventional mmHg and short ton.
- **One metric unit per dimension:** mm (feet: m; miles: km), m², L (cubic inches: cm³; cubic feet / yards, board
  feet, cords: m³), kg (tons: t), N, N·m, bar, kW, kJ, °C, L/min, km/h, km/L.
- **`metric_basis`** says what was done:
  - `converted: <unit> x <factor> (<note>)`;
  - `metric as printed`;
  - `no unit system` (currency, counts, time, electrical, ratios, angles);
  - `no unit printed`;
  - `no number` (text specs);
  - `not converted: <why>`, with the metric fields left empty.
- **Readings that rest on OSE's own usage** are named in the basis:
  - tons are US short tons (OSE writes "120 ton (108 metric tons)");
  - gallons are US gallons (it computes with 231 in³/gal);
  - hp is mechanical hp;
  - °F values are absolute temperatures.
- **Pounds** follow the key: a force key gives N, any other key kg. A torque printed in pounds, such as "8000 lb of
  drive torque", is refused, because the lever arm is not stated.
- **Refused (7):** `°` (no scale), `PS` (psi typo or Pferdestärke?), `gmp` (likely gpm, not assumed), `lbs?`
  (marked uncertain on the page), `$55k`, and two torques in lb.
- **Result:** 1,525 specs with 269 printed spellings. 629 converted, 207 metric as printed, 409 with no unit
  system, 13 with no unit printed, 260 text, 7 refused.
- The hydraulics stated values (mpm-4m) are the same conversion. Selftest check 22 asserts they match.

## Category tree (mcat-1)

Dustin asked on 2026-12-16 to "sub-divide the openmachines into different categories". The tree lets a computer
holding many machine definitions browse, load or optimise one category or family at a time.

- `MachineCategory` has two levels.
  - Level 1 is OSE's own six GVCS categories (habitat, agriculture, industry, energy, materials, transportation),
    plus `unassigned`.
  - Level 2 is one machine family: a root project with its versions and modules.
- `MachineCategoryAssignment` has one row per project, with its basis and evidence. A family is placed by the first
  of these that exists:
  1. **GVCS chart:** 181 projects.
  2. **The pages' own wiki category tags:** 168. The tags were read from each page's category links into
     `custom/wiki_categories.json`. They map through two fixed tables in `openmachines_categories.py`: `WIKI_DOMAIN`
     for topic tags, and `WIKI_MACHINE` for tags naming a GVCS machine, which then use that machine's chart
     category. The most votes wins; a tie is reported, not broken.
  3. **Kind** `building` → habitat: 3.
  4. **A part-making process** → industry: 11.
  5. **Cited `related` projects that agree:** 46.
  6. **Otherwise `unassigned`:** 156, never guessed. These are 82 outside designs and 74 OSE pages: mostly part
     libraries, untagged pages, and 25 tied families.
- Today: energy 155, industry 88, habitat 78, agriculture 55, materials 21, transportation 12; 407 families.

## Refinement links (ose-3)

econ's materialsScience/refinement_processes_seed names three capabilities:

- ose-aluminum-extractor, with the warning;
- ose-induction-furnace;
- ose-welder-arc-furnace.

They reach the items above. Gasifier and biodigester links would need fuel-gas processes in materials science,
which has none yet. They are not invented here.

## Not yet

- The survey §5 reads:
  - the CEB cylinder bore (for its force);
  - Power Cube v15.6;
  - the other OSE repos.

## Selftest

```
pol modules selftest openmachines                                       # in the running backend
PYTHONPATH=.:modules python3 -m openmachines.openmachines_selftest      # on the host, from polari-framework/
```

The selftest checks:
- that every row matches mech's class signatures and vocabularies;
- sources and licences;
- that research machines with no numbers have no limits;
- the extractor warning;
- the BioBeast force, by hand;
- that no bed is recorded as an envelope;
- that the module imports nothing from mech.

Conformance: `pol modules conform openmachines`
