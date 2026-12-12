# Mechanical Belts, Pulleys and Chains (`mech_belts`)

Cited open standards for power-transmission belts, pulleys, sprockets and hubs (arc **mbl**; suite
`AI-Notes/plans/MECH_BELTS_RAILS_PLAN.md`). Dustin, 2026-12-12: "Should we perhaps have something dedicated to belts
and pulleys ... it may be worthwhile to look for more broad open standards of those while we are at this and try to
pull more of those in all at once."

## Rows

`MechBeltReference`: one size, profile, rule table or open generator. It holds:
- the family and ident (e.g. htd / 5M);
- the full cited row in `data_json`;
- per-value evidence (V maker / standard page, I third party, D derived, A assumption) and the source.

The families are:
- timing belts: trapezoidal inch (ISO 5296 MXL to XXH) and metric (DIN 7721 T, AT);
- curvilinear timing belts: HTD (ISO 13050 H), S, R and GT (ISO 13050 G, inferred);
- V-belt grooves (classical, SP, 3V / 5V / 8V) and poly-V (ISO 9982);
- flat belts;
- roller chain (ISO 606 / ANSI) and the sprocket rule;
- keys (DIN 6885) and flanged-bearing idlers;
- open pulley generators with their licences.

Rows are code-owned (`custom/belt_tables.py`, copied from the research note's seed blocks) and converge from code.
Tables marked OCR? in the note need a digit check before they are trusted as exact. Trade names (GT, HTD, PowerGrip)
are aliases only.

## Analyses (read-only; solutions `mbl-run-*`)

- **`mbl-pulley`:** pitch and outside diameter of a pulley (PD = z p / pi, OD = PD - 2 PLD) or sprocket
  (PD = p / sin(180 / z)), against the stated minimum teeth (unknown if none is stated).
- **`mbl-drive-check`:** open two-pulley drive. It gives the pitch length, belt teeth, wrap, teeth in mesh, and checks
  each idler against the cited idler rules (inside toothed, inside flat / smooth on the tooth side, backside).

## Not here yet

- mech's GT2 belt rows and belt-drive analyses stay in mech until a tested replacement and aliases exist.
- Power and tension rating, chain length, and the pulley tooth geometry generator are not built yet.

Page: `/display/mech-belts`. Selftest: `PYTHONPATH=.:modules python3 -m mech_belts.mech_belts_selftest`.
