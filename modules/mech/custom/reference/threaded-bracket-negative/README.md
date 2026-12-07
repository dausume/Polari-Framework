# Actual threaded-bracket negative control

Run `CX035_THREADED_NEGATIVE_OUT=/output/path FreeCADCmd custom/freecad/threaded_bracket_negative.py`
from modules/mech. Uses the source-derived `bracket-inner-20` body and actual
pinned Fasteners WB ISO4026 screws from the grub-contact reference. INPUT records
real named `mech-pairing` analysis calls for M4×6 and M5×6 against `hole:0`.

Polari accepts the M4x0.7 thread identity and rejects M5x0.8. This is not an M4
assembly fit pass: its separate aluminium engagement knob still reports 4.7 mm
available versus 8 mm required.

FreeCAD produces valid solids for both sizes. Smooth nominal screw overlap
with the actual 3.3-mm pre-tap pilot is 18.725070313 mm³ for M4 and
51.912069707 mm³ for M5. Raw interference flags both; it does not distinguish
legitimate thread engagement from the wrong thread identity. The larger overlap
is measured, not treated as a FreeCAD semantic thread validator. Female helical
threads are absent from this representation.

The saved negative model retains M5 after reopening. STEP imports as five
individually valid solids. Two isolated-profile STEP and comparison reports
repeat exactly (only STEP FILE_NAME time normalized). This supplements the
historical clearance coupon with the actual cited bracket; it does not establish
GUI acceptance, preload, capacity or a repaired mfx-1 assembly.
