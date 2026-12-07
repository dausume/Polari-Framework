# Isolated screw STEP defect and equivalent-geometry repair

Run custom/freecad/screw_step_probe.py with CX035_SCREW_STEP_OUT set. The default
input is the archived pre-fix GUI-prepared fixture, preserving the failing native
screw construction even after the canonical fixture is regenerated.

Nine cases test local/world placement, refinement and writer precisions. Imported
shape validity fails throughout; Shape.fix at 1e-7/1e-6/1e-5 mm does not repair it.
The invalid face is the rounded head torus. The old -180..0-degree meridian has
native volume 257.818689100494 mm³ but imports as 241.743999540297 mm³.

Changing the meridian to -90..90 degrees preserves native volume and yields zero
Boolean symmetric-difference volume against the old native exterior. STEP import
is valid and differs by 5.30325e-8 mm³. The 0..180-degree alternative also imports
validly but changes the exterior by 2.58170 mm³; it was rejected. This distinguishes
geometry-preserving repair from merely finding a valid but different solid.

native_screws.py now uses the outer meridian half. No catalogue dimension or row
changed. mfx1.py requires valid imported STEP solids and per-part volume error
below 0.1%; aggregate volume cannot hide invalid or distorted small components.
The canonical mfx-1 fixture was rebuilt twice with clean profiles; STEP and
COMPARE bytes repeat after the existing timestamp-only normalization.
