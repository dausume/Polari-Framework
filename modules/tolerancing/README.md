# tolerancing — Polari GD&T (arc gdt)

Dimensions and tolerances as rows, **metric only** (sizes and zones in mm, ISO deviations in µm), with read-only
checks. Built so assemblies, motors and engines can say *how much* a part may vary and whether parts still fit.

## Rows

| Class | One row is |
|---|---|
| `TolSource` | a free published standard a rule is cited to (URL, sha256, size, the paid standard it is identical with — named only) |
| `TolSizeTolerance` | a toleranced size: nominal mm + an ISO class (`H7`, `g6`) or stated deviations in µm; `limit` `min` / `max` for a one-sided size (gdt-8) |
| `TolDatum` | a datum letter on a part and the feature it is taken from |
| `TolFeatureControl` | a feature control frame: one of the 14 characteristics, its zone, MMC / LMC, its datums |
| `TolFit` | a hole and a shaft that mate, and the intended fit |
| `TolStack` | a dimension chain from a datum, with the requirement on the closing dimension |
| `TolProcessCapability` | what a process / machine can hold (a knob until measured; never applied automatically) |
| `TolGeneralTolerance` | what a part's drawing says in its title block for every dimension without its own tolerance: an ISO 2768 class (`m`, `mK`) or the process that makes it (`process:fdm-print`); a declaration, never inferred |
| `TolThreadTolerance` | an ISO metric screw thread of a feature: `M10x1.25-6g`, `M6-6H`, or just `M8` (no class = medium 6H / 6g, as IS 14962-1 clause 5.2 says), internal or external, the engagement length when known |

## Analyses (each with a `gdt-run-*` solution)

`gdt-limits`, `gdt-fit-check`, `gdt-frame-check`, `gdt-bonus`, `gdt-stack-check`, `gdt-sources`,
`gdt-formula-crosscheck`; threads (gdt-2) `gdt-thread-limits`, `gdt-thread-fit`, `gdt-thread-crosscheck`; mech's
features (gdt-3) `gdt-feature-limits`, `gdt-feature-fit`; clearance holes and bearings (gdt-5, gdt-6)
`gdt-clearance-hole`, `gdt-bearing-limits`, `gdt-bearing-fit`, `gdt-hole-bearing-crosscheck`; what was left open
(gdt-7) `gdt-general-tolerance`, `gdt-trapezoid-limits`, `gdt-washer-limits`, `gdt-bearing-series`,
`gdt-constraint-coverage`. A missing tolerance, zone or requirement gives **unknown**,
never a pass.

- One-sided sizes (gdt-8): a `TolSizeTolerance` with `limit='min'` and only `lower_dev_um` sets a least size and no
  greatest size (lumber's standard minimum dressed sizes); `limit='max'` the other way round. The open side is `None`
  everywhere downstream: a fit gives the clearance end it can and names the open one (its kind only when the known end
  decides it), a stack's worst case is open on the side the link feeds, a requirement that meets an open end is
  **unknown**, and RSS refuses a one-sided link. One deviation with no `limit` stays unknown: a blank is never read as
  "no limit". A class with a `limit` is refused (a class sets both).
- A `TolFit` whose refs name two `TolThreadTolerance` rows is checked on the pitch diameter (the flank clearance).
- A `TolStack` link may name a `capability_ref` instead of a +/-: the tolerance then comes from a measured / cited
  `TolProcessCapability`, else mech's `ManufacturingLimit` `dimensional_tol_mm`; a knob or undetermined basis makes the
  stack unknown. motors' `motors-axf-gap-stack` (gdt-4) holds those links to each manufacturing level and turns the
  stack's gap range into a holding torque band (seed stack `axf-v1909-n50-2ph:gap-pair`).

## A definition paired with its GD&T (gdt-9)

Dustin 2026-12-18: what is stored for a part is its math definition paired with its GD&T; CAD files are regenerated
from the pair. Two checks say how far a part is paired:

- `gdt-dimension-limits` (feature, variant or family): every drawn linear dimension in a feature's dims (a slot width,
  a grid pitch, a counterbore depth) with the limits the part's **declared** general tolerance gives it. A thread's or
  bore's own diameter stays with `gdt-feature-limits`. A numeric dims key that is not classified as a length is
  **unknown**, not guessed; with no `TolGeneralTolerance` row every dimension is **unknown**.
- `gdt-definition-pairing` (variant or family): per variant, sized features, drawn dimensions, datums and feature
  control frames, and a status. `paired` needs limits on everything and every frame checking; a part with no frame
  is at most `partial`. A position zone is never derived from a general tolerance.

Seeded (`tolerancing_gdt9_seed`): the Gridfinity bins, baseplates and lids declare `process:fdm-print` (we print
them); `bracket-inner-20` carries datums A and B on its legs and a position frame on each threaded hole with no zone
stated, so those frames are unknown until a zone is declared or cited. Bought parts (extrusions, brackets, T-nuts)
get no general tolerance: none is cited.

## Position zones from the fit (gdt-10)

Dustin 2026-12-18: "work it out from the fit and then by testing it works in simulation we can ascertain it". A
position zone says how far a hole's centre may be off. It is not chosen here; it is what the fit leaves.

- `gdt-position-from-fit` (hole, mate, joint): budget = smallest hole - largest screw (IS 8000-2 virtual sizes). A
  **floating** joint (bolt and nut) gives each clearance hole its whole budget; a **fixed** joint (a screw held by a
  thread) shares one budget between the hole and the thread. The sum is derived; the split is a knob (equal by
  default). A hole with no limits of its own gives **unknown**. It also says whether the way the part is made can
  hold the zone: the hole's own +/- applied to both location coordinates needs a zone of 2 sqrt(2) t.
- `gdt-position-sim`: a seeded simulation of the joint as rigid circles in the plane, a pattern of screws at once. It
  must assemble every time inside the zones and fail some of the time at 1.5 x the zones, else the zone is not the
  edge. It also gives the fraction that fits when the part strays as far as its own tolerance allows. Simulated
  evidence, never measured; screw tilt, form error and thermal growth are not modelled.

Seeded (`tolerancing_gdt10_seed`, generated from the derivation): datums A (motor face) and B (pilot bore axis) and a
position frame on every motor hole of the printed NEMA motor plates. **Finding:** on most plates the derived zone
(0.11 to 0.16 mm) is smaller than the 0.57 mm the declared print tolerance (+/- 0.2 mm) could stray, so by worst case
those holes are too small for how they are made. The cited +/- 0.2 mm is a size tolerance used for position; a
measured position capability of the printer would replace it.

## An estimate of what a clearance hole should be drawn with (gdt-11)

Dustin 2026-12-18: leave the plate holes as drawn, "attempt to find specs for what drawn stuff like that should have
as tolerances and make a guess". `gdt-position-estimate` simulates the hole as drawn and as each IS 1821 (= ISO 273)
clearance series with its tolerance field (fine H12, medium H13, coarse H14; informative in the standard) against an
assumed hole-centre accuracy, and names the tightest series that fits in 99.9 % of assemblies. Its evidence is
`estimate` and its verdict is always `unknown`: it changes no drawn size and no check.

The assumed accuracy is the knob row `process:fdm-print:position`, +/- 0.1 mm per axis: a guess, because no openly
licensed measured hole-position capability for material extrusion was found (what was looked at is recorded in
`tolerancing_gdt11_seed`). With it the printed motor plates come out as: medium series for M2 to M5, where the plates
are drawn 0.2 mm smaller at their smallest. A coupon measured on the printer replaces the guess.

## Fastener product grades (gdt-13)

A screw's head and length are toleranced by its **product grade**, not by a general tolerance. `custom/iso4759` holds
what was read from IS 1367 (Part 2):2002 (= ISO 4759-1:2000) for grade A: head diameter h13, head height h13 up to M5
and h14 above, length js15. A family is graded only when its own product standard was read and assigns the grade:
so far `iso4762` (IS 2269:2006 = ISO 4762:2004, product grade A) and the length of `iso4026` set screws (IS 6094
(Part 1):2006 = ISO 4026:2003). The classes reproduce those standards' own d_k min, k min and l min / max (self-test).
Plain washers `iso7089` / `iso7093` take grade A from IS 15274:2003 (= ISO 4759-3:2000): outside diameter h14 / h15,
thickness +/- by band. Hexagon nuts `iso4032` / `iso4035` get the minimum bearing-face diameter d_w of their own
standards (IS 1364 Parts 3 and 4), preferred threads only; it is one-sided. The d_w mech holds is a drawing size from
the FreeCAD fasteners table and is above that minimum for 13 of 19 sizes (by up to 0.7 mm). At M16 that table
printed 22.4 mm, 0.1 mm below the minimum: mech's catalogue import now corrects it to 22.5 mm and the family and
source rows say so. The nut d_w feeds only the tightening-torque estimate (mean bearing diameter), not a pressure check.
The one bearing-pressure check (washer on the end plate, mech beam strategy S3) now uses the washer at least material
(largest hole H13 / H14, smallest outside diameter), about 14 % more pressure for M6 than as drawn. Not graded yet, so still unknown: button head and countersunk
screws (no identical open copy found; IS 6761:1994 follows DIN 7991, not ISO 10642).

## mech features (gdt-3)

A `MechFeature` key is a compatibility key (what the mate must match), not the feature's own class: mech's motor
plates key their pilot bore `bore-22H7` and draw it 22.2 mm (a 0.2 mm printed clearance knob). So a feature's limits
come from a tolerancing row naming it, its own `dims_json` `tolerance`, or, for an ISO metric thread key with no class,
the standard's 6H / 6g; otherwise unknown, with the reason.

- The rings of a radial rolling bearing (part family category `bearing`, standard ISO 15) are held to IS 5692
  (= ISO 492), Normal class unless the variant states one. A bearing bore is not an ISO 286 hole: a 608's mean bore
  is 7.992 .. 8.000 mm, so on an h6 shaft it is a transition fit, not the clearance an H7 bore would give. mech's
  bearing bores carry `tolerance: H7` in their dims; that is reported as a conflict and not used.
- A bore keyed by a screw (`M5x0.8`, a clearance hole) is placed against the IS 1821 (= ISO 273) fine / medium /
  coarse series and the bolt's room is given at the drawn size; a hole smaller than the largest bolt fails. Its own
  limits stay unknown (the standard gives H12 / H13 / H14 for information only). A washer's hole is set by its product
  standard (ISO 7089 / 7093, not in the free set).

gdt-7 closes most of the rest (`custom/tol_feature_rules.py`, in this order after a row naming the feature):

- a bore whose dims carry `tap` is a tap drill: once tapped it is that M thread (6H), and the drill must lie within
  the thread's D1 limits (a tap does not cut the minor diameter). mech's 4040 / 4080 extrusions drill 10.5 for M12,
  above D1 max 10.441: they fail (a shallower thread than 6H allows).
- Tr threads by IS 7008-4 (= ISO 2903), starts from the variant (Table 10 enlarges T_D2 / T_d2); no class = the
  medium / group N class clause 11 recommends (7H / 7e), said to be assumed.
- ISO 7089 / 7093 washers: IS 5369 precision grade, named as the free stand-in for product grade A.
- a family whose standard reads `ISO 286 <class>` (mech's rods: h6) gives that class.
- a `TolGeneralTolerance` row: ISO 2768 linear class, or the measured / cited capability of the process. Seeded for
  Polari's own printed NEMA motor plates (FDM, +/- 0.2 cited); no row is seeded for a maker's part.
- makers' drawings, read and cited (13 documents, sha256), give 29 size rows for 15 of the 37 surveyed motors' shafts
  and pilots (Oriental Motor, Nanotec, Anaheim Automation; inch drawings converted at 25.4 mm / in exactly).
- bearing rings get the ISO 15 diameter series (IS 5669) from bore and OD, which picks V_dp; a non-ISO-15 size
  (MR95, 5 x 9) keeps V_dp unknown.

`gdt-constraint-coverage` over mech's catalog: 662 of 833 thread / bore / shaft features constrained (527 by a
standard, 82 by the printed-plate general tolerance, 29 by makers' drawings, 12 washers by the IS 5369 stand-in, 8 by
the rods' family class, 4 by their dims); open: 88 maker clearance holes and 79 maker shafts / pilots / bores with no
class found (22 motors whose drawing was not read, the NEMA ICS 16 frame face, pulleys, couplings, LM bushings), and
4 Unified inch threads (FED-STD-H28/2B is public but defers its limits to ASME B1.1).
Rows: the live `MechFeature` table, else mech's catalog seed. tolerancing does not require mech; without it the
feature checks say unknown.

## Sources — free only

| Rule | Free source | Identical with (paid, not read) |
|---|---|---|
| IT grades, fundamental deviations, fits | IS 919-1:1993 | ISO 286-1:1988 |
| the 14 characteristics, which need a datum | IS 8000-1:1985 Table 1 | ISO 1101:1983 |
| maximum material principle, virtual size | IS 8000-2:1992 | ISO 2692:1988 |
| metric thread tolerances, engagement groups, recommended classes | IS 14962-1:2001 | ISO 965-1:1998 |
| printed limits of the M coarse series (the cross-check) | IS 14962-2:2001 | ISO 965-2:1998 |
| thread basic profile and basic dimensions | IS 4218-1:2001, IS 4218-3:1999 | ISO 68-1:1998, ISO 724:1993 |
| clearance holes for bolts and screws (fine / medium / coarse) | IS 1821:1987 | ISO 273:1979 |
| radial rolling bearing tolerances, Normal and class 6 | IS 5692:1988 | ISO 492-1986 (full conformity) |
| bearing boundary dimensions, diameter series | IS 5669:1987 | ISO 15-1981 |
| general tolerances, linear / angular and geometrical | IS 2102-1:1993, IS 2102-2:1993 | ISO 2768-1:1989, ISO 2768-2:1989 |
| trapezoidal threads: profile, tolerances | IS 7008-1:1999, IS 7008-4:1999 | ISO 2901:1993, ISO 2903:1993 |
| plain washer tolerances (stand-in for ISO 7089 / 7093 grade A) | IS 5369:1975 | — |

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
  range; positions G H / e f g h. Unified and pipe threads are refused. Thread tables are used as printed; the
  clause 13 formulae agree with 658 of 763 values (the standard says its rounding was not always followed) and all
  65 printed IS 14962-2 coarse limits agree with what the tables compute.
- Clearance holes: IS 1821 = ISO 273:1979, M1 .. M150. mech's own 9-row table (M2 .. M12) agrees with it
  (`gdt-hole-bearing-crosscheck`).
- Bearings: IS 5692:1988 = ISO 492-1986 (later editions are paid), Normal and class 6, radial bearings with
  cylindrical bores; classes 5 / 4 / 2, tapered bores, tapered roller and thrust bearings are not restated. V_dp
  takes the ISO 15 diameter series, derived from bore and OD (IS 5669, bores up to 130 mm; series 1 not restated).
- Trapezoidal: 5.6 < d <= 45 mm (Tr8 .. Tr44) for the diameter tables; classes c / e 7-9 and H 7-9.
- General tolerances apply only where a `TolGeneralTolerance` row declares them (IS 2102-1 clause 2).
- Washers use IS 5369 as a named stand-in; ISO 4759-3 (their own reference) is paid.
- Makers' drawings: only what was read is seeded; Lin, Applied Motion, Haydon Kerk, LDO, Trinamic, Moons and the
  rest of Oriental were not found as readable vector drawings this pass (Mouser bot checks were not bypassed).

Run: `PYTHONPATH=.:modules python3 -m tolerancing.tolerancing_selftest` , `... -m tolerancing.tolerancing_thread_selftest`
`... -m tolerancing.tolerancing_hole_bearing_selftest` and `... -m tolerancing.tolerancing_gdt7_selftest`

## gdt-14: DIN and ISO counterparts

`TolStandardRelation` rows say which DIN standard has which ISO / EN counterpart: 206 rows, generated once from
Wikipedia's "List of DIN standards" (revision 1374171552, CC BY-SA 4.0; cited on every row). Analysis
`gdt-standard-counterparts` looks a designation up from either side (`DIN 912` or `ISO 4762`), or lists the
counterparts of every mech part family.

The list is a secondary source. It names the replacement and the counterpart; it does not say the dimensions agree,
and for ten rows its own title says the DIN text is a *modified* version of the ISO one. So every row carries
interchange `unknown`, and no check carries a value across a pair: a tolerance read from a DIN-derived document does
not grade an ISO family. A row may be upgraded to `identical` or `differs` only by reading both texts.

Mech families with a listed counterpart: iso4762 (DIN 912), iso10642 (DIN 7991), iso4026 (DIN 913), iso4032 (DIN 934,
DIN 970), iso4035 (DIN 439, DIN 439-2), iso7089 (DIN 125), iso7093 (DIN 9021). None listed: iso7380-1, din508.

## gdt-16: bearing ring widths and cap-screw thread lengths

- A radial bearing's ring width (`bearing-ball`, both rings) takes the single width deviation of IS 5692:1988
  (= ISO 492-1986): 0 / -120 um for bores over 2.5 to 50 mm, 0 / -40 um to 2.5 mm. The row is chosen by the bore; the
  outer ring takes the same deviation as the inner ring of the same bearing. Tolerance class Normal is assumed, as
  for the diameters, and the answer says so. Example: a 608 is 6.88 .. 7.00 mm wide.
- A cap screw's thread length (`iso4762`) comes from IS 2269:2006 (= ISO 4762:2004) Table 1 and its footnote g.
  Lengths in the shaded area are threaded to the head within 3 P: thread L min - 3 P .. L max. Longer screws have a
  shank: l_g max = l - b and l_s min = l_g max - 5 P, so the full thread is at least L min - l_g max and the thread
  with its run-out at most L max - l_s min. The b +2P / 0 of ISO 4759-1 clause 3.1.4.5 applies only where the
  product standard gives no l_s and l_g, so it is not used here.
- A drawn value that lies outside its standard's limits gets the verdict **outside**: the row disagrees with the
  standard. This found eight cap-screw rows (M2.5x20 to M8x35) drawn with thread length b where the standard has them
  threaded to the head; mech's catalogue import now follows the standard and nothing is outside.

## gdt-17: machine-tool T-nuts, an estimate; end faces

mech's `din508` family names DIN 508, which is not held. `custom/is2015.py` gives an ESTIMATE of the nut's width a,
width across and head height from IS 2015:1977 (T-nuts for the T-slots of IS 2013) Table 1, read from the page. It is
a national standard for the same kind of part, not a copy of DIN 508, so the verdict is `estimate` with a `based_on`
statement. A tolerance is given only where the drawn size equals the size Table 1 prints for that slot: the 5 mm nut's
head height (drawn 3, printed 2.5) and the 16 mm slot (no such row) stay unknown. Slots 5 to 22 mm are entered.
Example: an 8 mm slot nut is 7.5 .. 7.7 mm wide.

An end face of a rod or lead screw repeats the diameter of its shaft or thread; the dimension report marks it `owned`
with `same_as` naming that feature, and does not ask for it twice.

## gdt-18: screws read from their own standard; coverage of a parts list

Two screw families are in mech's catalogue from the open text of their own product standards, so every drawn
dimension has limits: `iso4017` hexagon head screws (IS 1364 Part 2:2002 = ISO 4017:1999) and `iso7046-1`
cross-recess countersunk screws (IS 7485 Part 1:2005 = ISO 7046-1:1994). `iso4759.PRINTED` names which Table 1 columns
are the minimum and maximum of each drawn dimension (s, k, d_w; d_k, k); a limit the standard does not give stays
one-sided. Thread length comes from the standard's distance a between the head and the first full thread. They are the
open-covered stand-ins for button head (ISO 7380-1) and hex-socket countersunk (ISO 10642) screws, which stay unknown.

`custom/tol_coverage.py` turns the dimension report into an order of preference:

- `gdt-parts-coverage`: a parts list `{variant: count}` -> the share of its drawn dimensions that have limits, per
  part what is missing, and for a screw that is not fully covered the fully covered screws of the same thread and
  length with what differs (head form, drive, head height, head diameter). Example: 80 button head M5x12 with 80 thin
  nuts is 60 % covered; the same joint with cap, hex head or cross-recess countersunk screws is 100 %.
- `gdt-rank-approaches`: several approaches `{name: {variant: count}}` in order of coverage. Equal coverage shares a
  rank. Every approach stays in the answer; one with nothing in the catalogue is last and unranked.

- `gdt-assembly-coverage`: a stored assembly at three levels: the whole assembly, each sub-assembly unit of its
  assembly plan (the RoutingDefinition rows mech-assembly-steps writes) and each part, the lowest-covered first.

mech uses the same count: its frame and furniture builders return `tolerance_coverage` for the parts they placed, and
the bracket frame takes `screw_family` (`iso7380-1` default, `iso4762`, `iso4017`), each family its own assembly. For
one 30 mm test frame the button head version is 17 % covered and the cap screw version 46 %; what remains unknown
there is the printed bracket and beams, which declare no general tolerance. The hexagon head version is built but not
fastened: ISO 4017 has no M6 length in the 13 to 15 mm the joint needs. Both new screw families have B-rep builders in
mech's FreeCAD worker (`screw-iso4017`, `screw-iso7046`).

Which screw family a joint uses is a row, not code (gdt-18b): `MechFastenerPreference` (joint kind -> family, seeded
with one `default` row naming the button head screw), and each screw family row states its seat (`flat`,
`countersunk-90`) and which of its dimensions are the head envelope, height and drive size. mech's builders read both
through `mech.custom.fastener_choice`.

An estimate, an unknown and a drawn value outside its limits do not count as covered. The score orders approaches; it
does not pass or fail one. Strength and long-term checks still decide that. mech's assembly builders return
`instances_by_variant`, which is the parts list these analyses take.

## gdt-15: aluminium extrusions, an estimate

mech's T-slot extrusion family names no standard. `custom/is6477.py` gives an ESTIMATE of its outside width / height
and wall thickness from IS 6477:1983 (extruded aluminium hollow sections) Tables 1 and 2, read from the page. It is
an Indian national standard, not identical with an ISO one, and says itself it is for "the average shape". So the
dimension report gives these rows the verdict `estimate` (104 today), counted apart from `passes`, and an estimate
never makes a part `paired`.

Its clause 3.1.6 is applied first: the wall must be at least 1.5 mm and 1/24 of the overall width (the stricter,
heat-treatable figure; the alloy is not held). That excludes 1515 (1 mm wall) and 2060 / 2080 (2 mm wall on 60 / 80
mm): they stay unknown. Covered: 2020, 2040, 3030, 4040, 4080. Example: 2020 is 20 +/- 0.46 mm measured at the
centres (+/- 0.30 at the corners), wall 2 +/- 0.33. Slot openings, depths and lips are not covered by the standard and
stay unknown. Replace the estimate when a maker's stated tolerance or a measurement is held.

## Every estimate states what it was based on

Rule (Dustin, 2026-12-18): an estimate carries a statement of what it was based on. `custom/estimate_basis.py` gives
the one shape used everywhere, as `based_on` on the answer:

| key | meaning |
|---|---|
| `document` | what was read, or `no document: ...` for a plain guess |
| `where` | the table / clause / row that gave the number |
| `source` | the row that records it (`TolSource`, `TolProcessCapability`) or `''` |
| `assumptions` | what was assumed to use it |
| `why_estimate` | why it is not a limit (never empty) |
| `replace_with` | the evidence that would replace it |
| `statement` | all of it as one sentence |

Carried by: the extrusion estimate (gdt-15, each dimension row, and `estimates_based_on` on the report: each distinct
basis once with its dimension count) and the hole-position estimate (gdt-11). `estimate_basis.complete()` is run by
the self-tests on every estimate; a new estimate without a complete statement fails them.

## gdt-19: the standards' tables are rows

No check holds a standard's numbers in code. Every table is a `TolStandardTable` row with its `TolStandardTableEntry`
rows under it, cited to the place it was read, and the checks read them through `custom/tol_tables.py`.

- 93 tables, 881 entries. 17 are written for their use (product grades, the grade A dimension classes, ISO 4762 thread
  lengths, the limits ISO 4017 and ISO 7046-1 print, washer bands, nut bearing faces, the IS 2015 T-nut estimate,
  IS 5369 precision washers, bearing abutments, and the dimension report's own vocabulary: which dims keys are
  lengths, what the size rules own, which bearing families get a ring width). 76 are the base tables as printed, one entry per printed line (ISO 286,
  ISO 2768, ISO 273, ISO 2903, ISO 965, ISO 492, ISO 15, IS 6477); their values were copied by program from the data
  modules that held them and compared back cell by cell, types included, before those modules were emptied.
- An analysis answers from the rows of its own manager: an edited entry changes the answer; a table removed there gives
  `unknown` naming the table, never a built-in number. Only where a manager does not hold the two tables at all (a
  selftest's hand-built manager) do the seed rows answer.
- Still in code, by choice for now: the arithmetic, the words of the estimate statements (IS 6477, IS 2015 why-estimate
  text is a row). The as-printed tables keep the shape the checks index; giving each its own band-by-grade
  entries is a later step.

