# Drawer fixture travel interference, CX-035

`FreeCADCmd custom/freecad/mfx3_fit_probe.py` reopens the saved fixture and uses
native Assembly Motion (`100*time`, 0..2.5 s, 0.1 s interval). It checks all ten
part pairs at 26 positions from 0 to 250 mm. The pre-motion frame is excluded.
`CX035_MFX3_MODEL` and `CX035_MFX3_FIT_OUT` override the input and output paths.
The source model is not changed.

Three pairs of native solids overlap at every sampled position:

| Pair | At 0 mm, overlap mm³ | At 250 mm, overlap mm³ |
|---|---:|---:|
| Baseplate / cabinet | 108.167713 | 108.167713 |
| Baseplate / drawer box | 98.655000 | 98.655000 |
| Cabinet / drawer box | 5685.561439 | 1259.938007 |

Two further overlapping pairs include the right slide envelope. Those remain
explicitly separated from the native-solid evidence because envelopes do not
describe bearing raceways. The five other pairs have zero measured overlap.
Every sample and distance is in `samples.csv`; summaries use a 1e-7 mm³ threshold.
Two isolated user-profile runs reproduce both CSV and COMPARE bytes exactly.

The current named Polari assembly fit analysis reports zero conflicts. It does
not test these native solids. This is a divergence in the present fixture, not
a claim that the catalogue slide itself is defective. The seed has blank mate
features, while the drawer's width/height and coordinate convention remain
explicit generator derivations/knobs. Its baseplate is not seated in the shell.
Physical cassette design requires consistent local part frames and resolved
mounts, as described in findings D-astra-5; no placements are silently changed.

These are discrete measurements, not a continuous swept-volume proof. They do
not establish GUI acceptance, FreeCAD remaining DOF, mounting strength or a
fabrication-ready drawer.
