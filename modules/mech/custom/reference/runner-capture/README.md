# Native T-slot runner capture prototype

Run `FreeCADCmd custom/freecad/runner_capture_probe.py`; optionally set
`CX035_RUNNER_OUT`. `native_runner.py` supplies the editable Part feature tree
for later desk integration. No catalogue row is added by this probe.

The rail uses the existing E2020 source dimensions, with its +Y slot opening
along local +Z. The rider comprises an 8×1-mm head under the slot lip, a 5-mm
stem through the 6-mm opening, and a 14×2.5-mm outer shoe. Clearance is 0.5 mm
between head/lip and shoe/profile, and on each stem side. Rider length 133 mm
comes from the desk's default drawer depth: 3×42 + 2×3 + 2×0.5. Other rider
dimensions and clearance are explicit unvalidated design knobs.

| Check | Measured gap mm | Overlap mm³ |
|---|---:|---:|
| Travel 0 / 125 / 250 mm | 0.5 each | 0 each |
| Outward by 1 mm, closed | 0 | 133 |
| Inward by 1 mm, closed | 0 | 532 |
| Sideways by 1 mm, closed | 0 | 133 |
| Outward by 1 mm at travel 250 mm | 0 | 50 |
| Clearance edited to 0.25 mm | 0.25 | 0 |

Both native parts are valid single solids. Rider volume is 7714 mm³; changing
clearance to 0.25 produces 7547.75 mm³. Restoring the spreadsheet recovers the
baseline, as does saved-model reopening. STEP reimports as two valid solids;
two isolated profile runs produce identical STEP and COMPARE bytes.

This verifies clearance and collision for these displacement controls. At
250 mm travel only 50 mm of rider length remains in the 300-mm rail. That is
geometric engagement, not a capacity rating. Axial end stops, drawer/rail
fastenings, friction, deformation, wear and the UHMWPE manufacturing process
remain unresolved. The desk still uses its old envelope until integration;
no fabrication or GUI acceptance is implied.
