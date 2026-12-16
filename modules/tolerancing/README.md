# tolerancing — Polari GD&T (arc gdt)

Dimensions and tolerances as rows, **metric only** (sizes and zones in mm, ISO deviations in µm), with read-only
checks. Built so assemblies, motors and engines can say *how much* a part may vary and whether parts still fit.

## Rows

| Class | One row is |
|---|---|
| `TolSource` | a free published standard a rule is cited to (URL, sha256, size, the paid standard it is identical with — named only) |
| `TolSizeTolerance` | a toleranced size: nominal mm + an ISO class (`H7`, `g6`) or stated deviations in µm |
| `TolDatum` | a datum letter on a part and the feature it is taken from |
| `TolFeatureControl` | a feature control frame: one of the 14 characteristics, its zone, MMC / LMC, its datums |
| `TolFit` | a hole and a shaft that mate, and the intended fit |
| `TolStack` | a dimension chain from a datum, with the requirement on the closing dimension |
| `TolProcessCapability` | what a process / machine can hold (a knob until measured; never applied automatically) |
| `TolThreadTolerance` | an ISO metric screw thread of a feature: `M10x1.25-6g`, `M6-6H`, or just `M8` (no class = medium 6H / 6g, as IS 14962-1 clause 5.2 says), internal or external, the engagement length when known |

## Analyses (each with a `gdt-run-*` solution)

`gdt-limits`, `gdt-fit-check`, `gdt-frame-check`, `gdt-bonus`, `gdt-stack-check`, `gdt-sources`,
`gdt-formula-crosscheck`; threads (gdt-2) `gdt-thread-limits`, `gdt-thread-fit`, `gdt-thread-crosscheck`; mech's
features (gdt-3) `gdt-feature-limits`, `gdt-feature-fit`. A missing tolerance, zone or requirement gives **unknown**,
never a pass.

- A `TolFit` whose refs name two `TolThreadTolerance` rows is checked on the pitch diameter (the flank clearance).
- A `TolStack` link may name a `capability_ref` instead of a +/-: the tolerance then comes from a measured / cited
  `TolProcessCapability`, else mech's `ManufacturingLimit` `dimensional_tol_mm`; a knob or undetermined basis makes the
  stack unknown. motors' `motors-axf-gap-stack` (gdt-4) holds those links to each manufacturing level and turns the
  stack's gap range into a holding torque band (seed stack `axf-v1909-n50-2ph:gap-pair`).

## mech features (gdt-3)

A `MechFeature` key is a compatibility key (what the mate must match), not the feature's own class: mech's motor
plates key their pilot bore `bore-22H7` and draw it 22.2 mm (a 0.2 mm printed clearance knob). So a feature's limits
come from a tolerancing row naming it, its own `dims_json` `tolerance`, or, for an ISO metric thread key with no class,
the standard's 6H / 6g; otherwise unknown, with the reason. Rows: the live `MechFeature` table, else mech's catalog
seed. tolerancing does not require mech; without it the feature checks say unknown.

## Sources — free only

| Rule | Free source | Identical with (paid, not read) |
|---|---|---|
| IT grades, fundamental deviations, fits | IS 919-1:1993 | ISO 286-1:1988 |
| the 14 characteristics, which need a datum | IS 8000-1:1985 Table 1 | ISO 1101:1983 |
| maximum material principle, virtual size | IS 8000-2:1992 | ISO 2692:1988 |
| metric thread tolerances, engagement groups, recommended classes | IS 14962-1:2001 | ISO 965-1:1998 |
| printed limits of the M coarse series (the cross-check) | IS 14962-2:2001 | ISO 965-2:1998 |
| thread basic profile and basic dimensions | IS 4218-1:2001, IS 4218-3:1999 | ISO 68-1:1998, ISO 724:1993 |

The documents are Indian Standards posted for public access by Public.Resource.Org. They are read and cited (the
`TolSource` rows hold URL and sha256); no text or figure is copied into the repository — only the numbers, restated as
facts in `custom/iso286_data.py` with the table and page they come from. IS 919-1 Annex A says the tables are
definitive; the Annex A formulae are implemented only as a cross-check (`gdt-formula-crosscheck`), which reports
where the published values were adjusted from them.

## Limits of this version

- ISO classes up to 500 mm for the letters c d e f g h js k m n p r s (holes C .. S); IT grades up to 3 150 mm.
  j / J and the other letters are refused with the reason, not guessed.
- These are the older free editions (ISO 286-1:1988, ISO 1101:1983, ISO 2692:1988); additions of later editions
  (e.g. ISO 1101:2017 modifiers) are not supported.
- RSS stacks assume independent, centred, symmetric spreads — stated with every result.
- Threads: ISO general purpose metric M only, diameters over 0.99 up to 355 mm, the pitches the tables list for each
  range; positions G H / e f g h. Tr, Unified and pipe threads are refused. Thread tables are used as printed; the
  clause 13 formulae agree with 658 of 763 values (the standard says its rounding was not always followed) and all
  65 printed IS 14962-2 coarse limits agree with what the tables compute.
- Clearance holes (ISO 273) and rolling bearing ring tolerances (ISO 492) are not in the free set yet.

Run: `PYTHONPATH=.:modules python3 -m tolerancing.tolerancing_selftest` and `... -m tolerancing.tolerancing_thread_selftest`
