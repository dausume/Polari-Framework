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


## E2020 hammer-nut and washer controls

The cited M4 hammer nut is 5.5 mm long and 4.5 mm high, with a 3.25-mm tab.
Its source-defined opposite stem corner reliefs are modeled, including the
1/128-mm CSG epsilon from pinned `global_defs.scad`; `fillet.scad` is retained
verbatim with its Git blob verified. This nut clears the E2020 profile.

| E2020 hardware choice | Raw overlapping pairs (of 36) |
|---|---:|
| Sliding nut, unmodified ISO7089 washer | 4 |
| Hammer nut, unmodified ISO7089 washer | 2 (washer/screw only) |
| Hammer nut, washer bore machined to 4.5 mm | 0 |

The last washer is an explicit prototype modification, not an ISO7089 default
or a catalogue correction. The 4.5-mm bore is a machining knob corresponding
to the existing ISO273 medium-clearance value for M4. Saved-model spreadsheet
editing back to 4.3 mm restores the interference; restoring 4.5 mm clears it.
Nominal zero overlap does not prove preload, capacity, manufacturing tolerances
or insertion access. The current desk has not been replaced by this candidate.

Reproduce with `CX035_CORNER_NUT=M4_hammer_nut` and optionally
`CX035_WASHER_RELIEF=4.5`, in addition to the output/profile variables above.
Both new cases preserve saved volumes, import nine valid STEP solids, and
repeat STEP/COMPARE exactly with isolated user profiles.

### Catalogue feature frames

`CATALOGUE_INPUT.json` now supplies named-analysis rows for both angle brackets,
M4 hammer nuts, M4x8 cap screws and M4 washers. The importer retains the source
capsule diameters (4.4/8.4 mm), 3 mm centre travel, and entry frames through the
X/Y flanges. It no longer substitutes nominal screw diameter plus 0.5 mm.

`feature-frames/COMPARE.json` tests both brackets against solids built separately
from pinned source tuples: 12 undersized probes clear, all 12 oversized controls
intersect, and extended probes along the old hole:0 axis hit gussets. Corrected
extended probes clear. These checks establish geometry, not strength or assembly
insertion access. The saved native document reopens with both bracket solids.

Reproduce the snapshot from framework with
`PYTHONPATH=.:modules python3 -m mech.custom.freecad.export_fixture_rows modules/mech/custom/reference/corner-hardware/CATALOGUE_INPUT.json --corner-hardware`,
then run `CX035_CORNER_FEATURE_OUT=<output> FreeCADCmd custom/freecad/corner_feature_probe.py`
from `modules/mech`. The output directory may be temporary for repeat comparison.
