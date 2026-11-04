# Pinned Fasteners metric M5 internal-thread counterpart

Run `FreeCADCmd custom/freecad/mathshapes_iso_thread.py`; set
`CX035_ISO_THREAD_OUT` to choose an output directory. The script verifies all
installed Fasteners source hashes at commit
`fddd07af422b7d3a69098b32333711c5eeae184c`, then builds its actual `ScrewTap`
proxy, M5, threaded, right-handed, length 40 mm. SOURCE.json records provenance.
The saved model retains that workbench object and an editable minor-bore cylinder
and Boolean cut. The exported solid is the extra groove removed beyond the bore,
not the complete hole volume.

Measured groove volume is 107.903981 mm³. The workbench's minor-bore cylinder
uses D1 = 5 − 1.25×sqrt(3)/2×0.8 mm. A mid-length section measures minor diameter
4.133973 mm and maximum diameter 5.057803 mm. A line through the flank gives
47 interior pitch intervals of 0.799998818–0.799998836 mm. The rounded cutter
tip deliberately extends beyond nominal diameter in the pinned implementation;
these are implementation measurements, not gauge certification.

The MathShapes seed is a rectangular band, not these sloping/rounded flanks.
Its native rectangular sweep removes 124.262936 mm³. Its grid samples at
N=48/64/80 remove 111.111111/132.812500/135.000000 mm³, respectively: errors
2.9722%/23.0840%/25.1112% against this workbench groove. All exceed the handoff's
2% tolerance. Both field shape and coarse whole-parent sampling contribute;
increasing these particular grid sizes does not show monotonic convergence.

Saved-model reopening preserves volume. STEP reimport is valid but differs by
0.011944 mm³ (0.011069%). The probe records a separate 0.1% round-trip volume
check as a verification knob; this is not exact volume equality and does not
relax the 2% field comparison. Two isolated user-profile builds produce identical
STEP and COMPARE bytes, normalizing only the STEP FILE_NAME timestamp.

No MathShapes seed or catalogue dimensions were changed to force agreement.
GUI acceptance remains outstanding. The combined handoff F report is in
`../mathshapes/COMPARE.json`.
