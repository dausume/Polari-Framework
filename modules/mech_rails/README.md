# Mechanical Rails and Linear Guides (`mech_rails`)

Cited open standards for linear guides (arc **mrl**; suite `AI-Notes/plans/MECH_BELTS_RAILS_PLAN.md`), in the same
pull as `mech_belts`.

## Rows

`MechRailReference`: one size, rule table or open generator, with the full cited row in `data_json` and per-value
evidence. The families are:
- miniature profile rails MGN / MGW 5-15 (HIWIN MG), with dimensions, C, C0, moments and standard lengths;
- standard profile rails HGH / HGW 15-65 (HIWIN 2023), with the edition kept on each row;
- preload and accuracy classes, and the interchange map (HIWIN = THK HSR = Ewellix LLTH = Thomson 511, rail and
  carriage swapped together);
- life equations and factors (THK);
- LM / LME ball bushings with fits, and SK / SCS / SBR supports;
- V-slot and T-slot extrusion profiles, V-wheels and spacers;
- crossed-roller slides (THK VR);
- open generators with their licences (NopSCADlib GPL-3.0, bd_warehouse Apache-2.0, BOSL2 BSD-2, OpenBuilds
  CC BY-SA 4.0 ...).

## Analyses (read-only; solutions `mrl-run-*`)

- **`mrl-life`:** L = (C / (fW P))^3 x 50 km for balls ((10/3), 100 km for rollers), the static safety C0 / P, and
  hours against the one-week continuous bar. A blank fW is 1.0 and flagged.
- **`mrl-rail-length`:** hole count and end distance E for a rail length, with E_min <= E <= P / 2 (HIWIN MG). E_min is
  third-party evidence and is flagged.

## Not here yet

- mech's MGN7 / LM / V-wheel catalogue rows stay in mech until aliases exist.
- Carriage and bushing geometry generators, and fit checks against arms and gantries, are mrl-2.

Page: `/display/mech-rails`. Selftest: `PYTHONPATH=.:modules python3 -m mech_rails.mech_rails_selftest`.
