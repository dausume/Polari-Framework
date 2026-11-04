# Angle-bracket hardware candidate

This is the cited `E20_corner_bracket`, a separate part from the hidden
`E20_inner_corner_bracket`. The source-defined angle body has two 2-mm flanges,
3-mm triangular side gussets and two elongated holes (radius 2.2 mm, centres
±1.5 mm along each slot). The native tree preserves those solids and source
coordinates. Its helper builds fixed-size catalogue components, not the desk's
completed spreadsheet-driven hardware selector.

Each reference has two native profiles, one bracket, two source-derived M4
sliding T-nuts, two actual Fasteners WB ISO4762 M4×8 screws and two ISO7089 M4
washers. Source placement rules are retained with the selected profile's lip
thickness. Nine individual solids are valid; all 36 pairs are measured.

| Profile control | T-nut/profile overlap per side mm³ | Washer/screw overlap per side mm³ |
|---|---:|---:|
| E2020, requested desk profile | 5.168888861 | 0.001428901 |
| E2020t, bracket source default | 0 | 0.001428901 |

All other pairs have overlap below 1e-7 mm³. These data do not accept either
assembly for fabrication. The E2020 interference survives selecting the separate
angle bracket: its specified sliding T-nut still differs in fit across profiles.
The tiny overlap at the WB washer and rounded screw neck is recorded without
relaxing the tolerance or silently enlarging the washer bore. Threads are cosmetic;
preload, load capacity, tolerance stack and assembly/insertion procedure remain
unverified. No desk members or catalogue rows have been replaced.

Run `CX035_CORNER_PROFILE=E2020 CX035_CORNER_HARDWARE_OUT=/output/path FreeCADCmd custom/freecad/corner_hardware_probe.py`
from modules/mech; set the profile to `E2020t` for the control. Each saved native
model reopens with unchanged volumes. STEP imports as nine valid solids. Two
isolated-profile builds of each case produce identical STEP/COMPARE bytes,
normalizing only STEP FILE_NAME time. SOURCE pins the upstream geometry, GPL
licence, right-triangle definition and its verified Git blob hash.
