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

**Not built yet (mor-2)**
- `OrigamiUnit`, `OrigamiAssembly` and `OrigamiJointInstance`: the joined-unit graph, with Maxwell counts and the
  error budget.
- FOLD import and export.
- Unfolding through FreeCAD SheetMetal.
- Fold jigs, which belong to the separate `jig_generation` module (§4b).
