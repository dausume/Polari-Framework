# Derived shell-only load case

`MechLoadCase:mfx-3-shell-derived` retains the measured 3-mm PLA shell as a
separate derived load. Mass is `(90*45*300 − 84*42*294) * 1240 / 1e9` =
0.22043232 kg. Density remains the PLA textbook prior. The aggregate 1.2-kg
box/front/baseplate and 2.64-kg loaded cases are unchanged.

The shell is symmetric along width and depth. Subtracting the void's first
moment gives centroid height 13.747873633 mm. Load coordinates are x=-150 mm
(behind the front), y=0, z=that height. The native model uses +Z for depth,
+Y for height and X=Pitch/2 for the width centre; the probe explicitly maps
those axes before comparison.

Run `CX035_SHELL_LOAD_OUT=/output/path FreeCADCmd custom/freecad/shell_load_probe.py`
from modules/mech. It reads the saved mfx-3 solid and checks mass within 1e-12 kg
and centroid within 1e-7 mm. Both match; two isolated-profile reports repeat
exactly. INPUT is the actual seeded load case, pinned by the module selftest.
This does not establish physical fixture fit, measured density or GUI acceptance.
