# Shop profiles (`shopprofiles`)

OPTIONAL sample data for mech's manufacturing feasibility (DATA_MODEL_ALIGNMENT_PLAN §1a, slice **dma-6**,
EMBEDDED_PLAN_SET_REVIEW_R1 R-9 / R-10). It says who can use which tool: a few people's access profiles and the
Nova Labs makerspace fleet. Every row is one of mech's classes, named by `pkg.mod:Class` and resolved at seed time;
the module owns no classes and imports nothing from mech or voron. Removing it breaks nothing in mech or voron:
`mech-part-feasibility-for-profile` simply has no sample profiles to run against.

**Kind:** polari-app (sample data) · **agent tier:** member · **requires:** mech

## What it seeds (`shopprofiles_seed.py`, `SHOPPROFILES_SEED_PAIRS`)

- **AccessProfile** (3): `dustin` (an SV08 kit and a Voron 0.2 kit, both `in-parts`; Nova Labs FDM 101 only),
  `starter-voron-0.2` (template: one built Voron 0.2), `makerspace-member` (template: no sign-off yet).
- **ManufacturingCapability** (8) + **ManufacturingLimit** (40): the Nova Labs printers (Prusa MINI / MK3S / MK4S /
  CORE One / XL, the resin printers), each limit cited to the maker page read 2026-11-28 or marked uncited (`knob`,
  `is_prior`). The Voron and SV08 capabilities are seeded by `voron`, not here.
- **ToolAccess** (19): how each profile reaches each machine (owned or shared-access, with the sign-off it needs;
  the three makerspace class requirements are `SIGNOFF_CLASSES`).

Seeds are upserted by name. They land at boot with mech's classes (the pairs sit in the boot seed list, gated on
`POLARI_MODULES` naming `shopprofiles` when that knob is set).

## Selftest

```
pol modules selftest shopprofiles        # in the running backend
PYTHONPATH=.:modules python3 -m shopprofiles.shopprofiles_selftest   # on the host, from polari-framework/
```

The selftest runs the real seeds (voron's capabilities + this fleet + these profiles) through mech's
`mech-part-feasibility-for-profile`, with the hand arithmetic in its docstring.

Conformance: `pol modules conform shopprofiles`
