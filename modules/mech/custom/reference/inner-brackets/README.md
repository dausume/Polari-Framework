# Native inner-bracket bodies, CX-035

Run `CX035_BRACKET_OUT=/output/path FreeCADCmd custom/freecad/bracket_probe.py`
from modules/mech with the pinned FreeCAD 1.1.4 runtime. The probe reads the
vendored NopSCADlib tuples and tap radii at commit
`00ec2898c0a2cdebd446f0175671b633d5ae7d5f`; hashes are in REFERENCE.json.

Both bodies use fully constrained, spreadsheet-driven Sketcher cross sections,
native extrusions, cylindrical pilot cuts and boolean unions. They need no custom
document proxy. The stepped/chamfered T sections and placement transforms follow
the pinned geometry source; the nut table's second tab width equals its stem
width for these two supported sizes. GPL-3.0-or-later attribution and full licence
are preserved with the upstream source and helper.

The 20-series body has envelope 25×26×10 mm, volume 1610.2819316056582 mm³;
the 40-series body has envelope 31×38×18.6 mm, volume 6228.340780556084 mm³.
The 3.3/5-mm tap pilots remove exactly pi*r²*thickness from each leg, within
1e-7 mm³. Independent source-derived hole-axis probes have zero residual material.
Increasing size_x by 2 mm increases the corresponding envelope dimension by 2 mm.
Both models restore and reopen with their original volumes. Clean-profile STEP
and COMPARE bytes match, with only the STEP timestamp normalized.

These are pre-tap bodies: no helical internal threads or grub screws are included.
The native bodies are now used in mfx-1; its legacy fastening layout still fails.
Desk integration remains outstanding. This
does not claim independent OpenSCAD/workbench volume equivalence or GUI review.
The earlier flat-L fixture and its clearance control remain historical comparison
evidence until the coordinated catalogue/fixture correction is implemented.


Catalogue integration checkpoint: the importer now exposes female thread holes
with the source-derived entry frames and pilot diameters. Regenerate their
named-analysis snapshot from the framework root:

```
PYTHONPATH=.:modules python3 -m mech.custom.freecad.export_fixture_rows modules/mech/custom/reference/inner-brackets/CATALOGUE.json --inner-brackets
```

The probe checks that each catalogue hole cylinder coincides in full volume
with exactly one independently source-derived pilot cylinder and leaves zero
material. CATALOGUE.json also records the four fastening-mode conflicts in the
still-legacy mfx-1 fixture. Analysis `ok` means execution succeeded; acceptance
requires inspecting `conflict_count`, which is four here. Correcting the fixture fastening layout and geometrically verifying grub
seating/contact remain outstanding. Direct-grub fit checks now use each leg's explicit fastener_feature
mapping, reject wrong thread keys/head styles, and evaluate engagement in the
bracket material. Engagement is bounded by min(screw length, threaded depth);
this is not a claim that the screw actually seats at that depth.
