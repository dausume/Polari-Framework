# material_origami (arc mor)

Cut-and-fold sheets, metal and plywood: how a fold line is prepared, what each material allows, and how folded units
join into larger shapes. The design is in suite `AI-Notes/plans/MODULAR_SHEET_JOINING_SURVEY.md` §4a. Rulings are
D-plw-11..15 (plywood plan §7.6) and D-msj-1..7 (joining survey §5).

**Rows**
- `OrigamiLinePattern`: plain, slot row, stepped slit, smile slit, groove, or kerf hinge. Rules are stated in
  multiples of t, and each row carries its basis.
- `OrigamiFoldCapability`: one number per row: the minimum inside radius in multiples of t, the flow stress, or
  whether slots are allowed. Each row is per material, temper and thickness.
- `OrigamiJointType`: seams, tabs, clinch, rivet, plywood TIE and finger joints. Each has geometry rules, the
  materials and thicknesses it allows, sealing, and its basis. Hand and machine routes are named per joint; jigs are
  not designed yet.
- `OrigamiJointCapability`: one strength number per row. The checks read the low value.
- `OrigamiSheet` and `OrigamiFoldLine`: a blank and its folds. The FOLD v1.2 frame goes in `fold_json`.
- Equation rows `eq-origami-*`: the plastic-hinge fold model (moment, torque, hand force, thickest hand-foldable
  sheet).

**Read-only analyses** (solutions `mor-run-*`)
- `mor-fold-check` and `mor-fold-line-check`: check the line basis, the pattern rules, the minimum radius, whether
  slots are allowed, and the hand force against 200 N.
- `mor-joint-options`: lists usable joints, fold-formed first. Joint strength must be at least 2× the demand.
- `mor-basis-register`: lists every basis.

**Basis rule**
- Allowed bases: open licences that permit commercial use and derivatives, expired patents, and cited public domain
  or prior art.
- A patent counts as expired once its full-term date has passed, even if it lapsed early for unpaid fees (D-msj-1).
- Abandoned applications are excluded, because they can be revived. Excluded rows stay in the table so a check can
  say why it refuses them.
- `uspto_confirmed` is False until the one-time USPTO check is done.

**Data honesty**
- Missing data gives `unknown`, never a pass.
- A thickness between two table rows takes the worse neighbour.
- A thickness outside the table gives `unknown`.

**mor-2 (2026-12-11): units, assemblies, wood damping** (`custom/assembly_checks.py`)

Background is suite `AI-Notes/plans/ORIGAMI_PLYWOOD_DAMPING_RESEARCH.md`.

- `OrigamiUnit`: one folded building block. It holds its sheets (their fold lines are its folds), the fold order,
  its ports, and a role: structure, damper or crush-fuse.
- `OrigamiAssembly`: units joined into a graph. It carries the datum kind (grid / self-locating / chain), the allowed
  error, the closure member, the intended mobility, and the service wood moisture and temperature.
- `OrigamiJointInstance`: one joint between unit A and unit B ('datum' = the grid or frame). It records the joint
  type, where it sits on the load path, its attachment (bearing / friction-clamp / ...), fastener, isolation and
  position error.
- `OrigamiDampingElement`: a wood element damping one metal mode. It holds the placement, the strain-energy share
  (or the parallel stiffness), loss-factor bands with their sources and measured MC / temperature range, and the
  cyclic stress.
- Crush fuses are guards of kind `crush-fuse` in `mech_protection`. They point at an `OrigamiUnit` with role
  crush-fuse, and their check runs `mor-unit-check` on it.
- `line-kerf-dense-linear` + two fold-capability rows (3 / 4 mm birch plywood, R >= 50 mm; Grasos 2026, CC BY 4.0).
  A capability row that names a line pattern now holds only for that pattern.

**Analyses**
- `mor-unit-check`: every fold of the unit's sheets, through mor-1.
- `mor-assembly-check` checks four things:
  - mobility: Gruebler 3-D, M = 6(N - 1) - Σc. More DOF than intended fails; fewer is a needs-check.
  - error budget: grid or self-locating datum = the worst single joint; chain = worst case and RSS along the longest
    run. A loop needs a closure member.
  - wood-at-metal hard limits:
    - MC <= 15 % (FPL-GTR-220);
    - <= 80 C (Wood Handbook);
    - aluminium isolated from wood;
    - stainless fasteners;
    - attach by bearing, since a clamp's preload decays (Wakashima 2019);
    - wood clamped in series in the metal path is refused.
  - the units' folds.
- `mor-damping-check`:
  - series placement is refused;
  - η_mode = f η_wood + (1 - f) η_metal (modal strain energy);
  - the band must cover the service MC / temperature;
  - reversed-bending fatigue <= 28 % MOR (Table 5-17). Beyond 30e6 cycles is a needs-check.

**Not covered**
- joint damping;
- shear-layer elements without a stated strain-energy fraction (RKU / FE);
- per-instance joint strength;
- galvanic pairs between two metals.

**Data owed:** no folded-wood crush (for mech_protection crush fuses), hinge-fatigue or plywood loss-factor data is held. The research report lists the
tests.

**Not built yet**
- FOLD import and export.
- The fuse height go / no-go gauge (jig_generation, for mech_protection crush fuses).
- Unfolding through FreeCAD SheetMetal.
- Fold jigs, which belong to the separate `jig_generation` module (§4b).

**Folded panels (2026-12-30)**: `custom/folded_panel.like_solid` says how stiff thin plywood folded into a hollow panel would be beside a
solid board, and how much wood it takes (Dustin: thin plywood folded to act like thicker parts). It does not judge the corners, and no
load-bearing tight fold for plywood is held yet. `python3 -m material_origami.folded_panel_selftest`
