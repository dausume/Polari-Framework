# Mechanical Belts, Pulleys and Chains (`mech_belts`)

Open-source sizes and rules for power-transmission belts, pulleys, sprockets and hubs (arc **mbl**; suite
`AI-Notes/plans/MECH_BELTS_RAILS_PLAN.md`).

**Open only (mbl-1b, D-mbl-6).** Every value comes from an open source or our own math. Dustin, 2026-12-12: "the whole
point of this project is an open source economy, we have to have primary open source options for everything" and
"remove the not open ones completely". Catalogue, distributor and no-licence data (Gates, BRECOflex, Optibelt,
the law.resource.org standard copies and others) was removed, not kept as reference.

## Rows

`MechBeltReference`: one profile, size, rule or open generator. It holds:
- the family and ident (e.g. curvilinear-h / H5M; trade names such as HTD 5M are aliases only);
- the full row in `data_json`;
- the evidence (I = read from an open source, D = derived by our math) and the source.

Sources:
- FreeCAD Gears `timinggear.py` (GPL-3.0, vendored in `custom/upstream/freecad-gears-1c27042`): G (GT) 1.5-8M and H
  (HTD) 3/5/8M pitch, pitch-line differential and rack geometry;
- NopSCADlib `belts.scad` / `pulleys.scad` (GPL-3.0-or-later, mech's vendored copy): T2.5 / T5 / GT belt strips,
  pulleys and idlers;
- Wikipedia "Roller chain" (CC BY-SA): ANSI chain sizes;
- bd_warehouse (Apache-2.0): keys and flanged-bearing idlers;
- open generators, each with its licence.

A row from before mbl-1b that had no open basis stays in an existing database as an emptied stub (family `removed`, no
values, no source), because seeding never deletes rows. The checks ignore stubs.

## Analyses (read-only; solutions `mbl-run-*`)

- **`mbl-pulley`:** pitch and outside diameter of a pulley (PD = z p / pi, OD = PD - 2 PLD) or a sprocket
  (PD = p / sin(180 / z)). The minimum teeth are unknown until an open rule is held.
- **`mbl-drive-check`:** an open two-pulley drive: pitch length, belt teeth, wrap and teeth in mesh. Idlers are checked
  against open idler rules; none is held yet, so idler verdicts are unknown.

## Owed (our own math, D-mbl-6)

- Minimum pulley and idler sizes from belt bending (tension member strain and fatigue), proven by test.
- Tooth shear and power ratings from material data, proven by test.
- V-belt and poly-V groove geometry from first principles.
- Tooth geometry of the expired HTD, curvilinear and tractrix patents, read from the patents and cited.

Page: `/display/mech-belts`. Selftest: `PYTHONPATH=.:modules python3 -m mech_belts.mech_belts_selftest`.
