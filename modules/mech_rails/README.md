# Mechanical Rails and Linear Guides (`mech_rails`)

Open-source sizes and rules for linear guides (arc **mrl**; suite `AI-Notes/plans/MECH_BELTS_RAILS_PLAN.md`).

**Open only (mrl-1b, D-mbl-6).** Dustin, 2026-12-12: "remove the not open ones completely". HIWIN, THK, Samick,
Ewellix, Misumi, Accuride and every other catalogue or retailer value was removed, not kept as reference.

## Rows

`MechRailReference`: one size, rule or open generator, with the full row in `data_json`, its evidence and its source:
- NopSCADlib `rails.scad` (GPL-3.0-or-later, mech's vendored copy): MGN5-15, SSR15, HGH15CA / HGH20CA rails (width,
  height, hole pitch, minimum end distance, bores) and their carriages;
- NopSCADlib `linear_bearings.scad`: LM3UU-LM16UU and the long versions;
- SK / SCS supports (NopSCADlib), V-slot and T-slot extrusions (NopSCADlib, ExtrusionWB LGPL-2.1, bd_warehouse
  Apache-2.0), V-wheels and spacers (openscad_vslot_wheels MIT, OpenBuilds CC BY-SA 4.0);
- open generators, each with its licence.

Brand names that remain appear only as compatibility notes, never as a value's source. A row from before mrl-1b that had
no open basis stays in an existing database as an emptied stub (family `removed`); the checks ignore stubs.

## Analyses (read-only; solutions `mrl-run-*`)

- **`mrl-rail-length`:** holes for a profile rail cut to a length: as many as fit with both ends at least E_min,
  centred (our rule on NopSCADlib data). No open upper limit on E or standard lengths is held.
- **`mrl-life`:** life ratio (C / (fW P))^p, with p = 3 for ball and 3.33 for roller elements (Wikipedia, CC BY-SA), the
  static safety C0 / P, and hours against the one-week continuous bar. No open load rating C is held for any guide
  yet, so life is unknown.

## Owed (our own math, D-mbl-6)

- Dynamic and static load ratings of ball guides and bushings, from published contact-mechanics theory (Hertz,
  Lundberg-Palmgren) applied to our own geometry, proven by test.
- The end-distance limit and the longest single rail, from our own rail and carriage math.

Page: `/display/mech-rails`. Selftest: `PYTHONPATH=.:modules python3 -m mech_rails.mech_rails_selftest`.
