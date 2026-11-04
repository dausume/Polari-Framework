# CX-035 six-row comparison matrix

Each fixture directory contains a COMPARE.json with DOF, fit, motion, mass, BOM
and geometry rows. Every row has FreeCAD/Polari values, tolerance, verdict,
reason and evidence paths relative to `custom/reference`. Evidence hashes and
current seed hashes are included. These matrices aggregate the measured fixture
COMPARE files; they do not replace those underlying measurements.

Regenerate from the framework root:

```
PYTHONPATH=.:modules python3 -m mech.custom.freecad.comparison_matrix
```

| Row | mfx-1 | mfx-2 | mfx-3 |
|---|---|---|---|
| DOF | unverified | unverified | unverified |
| Fit | diverges | diverges | diverges |
| Motion | no case | no case | 3 formulas match over 16 frames each |
| Mass | no load counterpart | no load counterpart | different scope |
| BOM | matches | matches | matches |
| Geometry | screw/bin/extrusion volumes pass; detail differences recorded | same shared three-variant evidence | same shared three-variant evidence |

Static fixtures have no declared motion or load counterpart; those rows explain
their `no-freecad-form` verdict. The mfx-3 force cases also carry that verdict
because FreeCAD Motion supplies prescribed position, not the corresponding force
dynamics. Missing required solved-rank DOF evidence remains `unverified`, not a pass.

The mfx-3 mass row compares the measured 0.22043232-kg PLA shell against the
2.64-kg loaded resultant, explicitly separating its 1.2-kg box/front/baseplate
knob. These are different scopes; replacing the aggregate with shell mass would
discard other components. Fit overlaps include nominal thread representations
and simplified slide envelopes, so raw overlap counts are not all classified as
physical collisions.

The mfx-3 fit row now includes `mfx-3/fit`: three native-solid pairs overlap
through all 26 sampled travel positions from 0 to 250 mm, independently of the
slide-envelope overlaps. Polari's named row fit analysis reports zero conflicts.
This establishes a discrepancy in the underdefined fixture, not slide defects.

Current geometry dimensions are preserved. The mfx-1 feature rows now add cited
mate-axis constraints; its historical measured input remains unchanged. Its
current named fit analysis reports four profile mismatches in addition to four
fastening-mode conflicts. The full geometry-and-feature equality flag is therefore
false for mfx-1; mfx-2/3 feature rows still match their measured inputs.
Full variant metadata differs for mfx-1/3 because the extrusion source_profile
selector was added; the exact changed fields are listed without overwriting the
historical inputs. Two matrix generations produce identical bytes. Acceptance remains incomplete: there is no
solved-rank FreeCAD DOF report, fixture fits are unresolved, and GUI-saved STEP comparison remains unavailable. The independent BIM extrusion
comparison now passes the 1% volume gate (0.4453% error); omitted corner fillets
account for its entire volume difference. All three selected variant volume
checks pass, with detail differences kept explicit.
