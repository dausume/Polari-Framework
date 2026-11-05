# Native GUI export after screw STEP correction

Rebuilt canonical mfx-1 with the equivalent-geometry torus correction, then used
native_gui.prepare and the actual Std_Export/STEP settings workflow for all three
fixtures. All exports are valid, with 11/2/5 solids and aggregate relative volume
error below 2e-14 against current headless exports. No invalid joint objects.
Screenshots remain outside Git at ~/collab/mech-freecad/shots/gui-step-fixed/.

Exact GUI/headless STEP bytes still differ even after timestamp normalization:
GUI uses the colored assembly exporter while current headless scripts flatten
finished shapes through Part.export. This remaining serialization gate is not
waived by the now-valid matching geometry. Earlier failing baseline and repaired
pre-fix directories intentionally retain their historical evidence.
