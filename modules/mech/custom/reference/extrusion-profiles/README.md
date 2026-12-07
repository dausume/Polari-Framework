# Distinct E2020t catalogue profile

The generated catalogue now includes `extrusion-2020t-L300` and
`extrusion-2020t-L500`, directly from the pinned NopSCADlib E2020t tuple.
E2020 remains a separate source profile. Extrusion variants now carry a
`source_profile` axis so equal cell topology and rounded slot keys do not hide
the distinction. Existing variant names and dimensions are preserved; existing extrusion
variants gain only that axis value. The later assembly-fit correction adds
profile requirements to inner-bracket features as described below.

| Dimension mm | E2020 | E2020t |
|---|---:|---:|
| Slot opening | 6 | 6.2 |
| Internal channel width | 12 | 11 |
| Lip thickness | 2 | 1.8 |
| Spar thickness | 2 | 1.5 |
| Central square | 8 | 7.8 |
| Central bore diameter | 4.2 | 5 |
| Face recess width × depth | none | 7.2 × 0.5 |

Regenerate the named-analysis snapshot from the framework root:

```
PYTHONPATH=.:modules python3 -m mech.custom.freecad.export_fixture_rows modules/mech/custom/reference/extrusion-profiles/CATALOGUE.json --extrusion-profiles
```

This is catalogue availability, not desk substitution or physical fit approval.
The shared `slot-B6/20` lookup remains coarse. Assembly fit checks separately
enforce the inner bracket feature's cited `mate_axes.source_profile` requirement
(E2020t for the 20-series bracket, E4040t for the 40-series bracket). Missing
identity produces an unassessed warning; a different identity fails that source
requirement. Matching identity alone does not prove geometric fit or capacity. The existing bracket-slot-fit
probe supplies native profile comparison evidence including E2020t face
recesses. The [native recess probe](native/README.md) verifies removed volume
and parameter edits. Independent workbench equivalence and selected desk
hardware still require verification before integration. No existing fixture or desk profile has been replaced.
