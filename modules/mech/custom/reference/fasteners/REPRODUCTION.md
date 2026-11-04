# CX-035 Fasteners workbench comparison

Actual FreeCAD Fasteners WB, commit
`fddd07af422b7d3a69098b32333711c5eeae184c`, the same source revision as the
catalogue CSVs. Installed in `<FreeCAD.getUserAppDataDir()>/Mod/Fasteners`.
On this machine that is `~/.local/share/FreeCAD/v1-1/Mod/Fasteners`.
SOURCE.json records 495 runtime Python, CSV, icon, UI, package and licence files.
Files were fetched through the GitHub connector and verified against Git blob
hashes with original line endings retained. No upstream code was modified.
The root licence is GPL-2.0; retain each source file's own licence header too.

For a new machine, clone that commit into the user profile and copy SOURCE.json
from this reference into the clone root. The script verifies all listed hashes
before importing the workbench. Run from the framework root:

```sh
CX035_FASTENERS_OUT=/tmp/fasteners-reference \
  ~/opt/freecad/bin/freecadcmd -u /tmp/fs-user.cfg -s /tmp/fs-system.cfg \
  modules/mech/custom/freecad/fasteners_workbench.py
```

Use fresh configuration paths for a clean-profile run. The script creates actual
`FSScrewObject` proxies, sets ISO4762/M4/10 with Thread off and on, saves/reopens,
and exports/reimports STEP. Both models are valid single solids. The input comes
from mfx-1's recorded Polari variant, and the comparison is against its recorded
native parameter-driven screw. The unthreaded volumes are 257.81868909865705 mm³
(workbench) and 263.3835152277397 mm³ (native probe); the native probe omits head
rounding, shank fillet and chamfers. Both use the catalogue 3.06-mm socket width.
The threaded workbench screw is 234.04911574913376 mm³. The native probe's
cosmetic-thread representation is not a modelled-thread equivalent.

`optimalBoundingBox()` measures the actual 7×7×14-mm envelope. Ordinary
`BoundBox` is conservative for the curved surfaces (head width about 7.5767 mm)
and must not be interpreted as a measured catalogue mismatch. The comparison
records both explicitly. This changes measurement interpretation, not catalogue
numbers: no imported row was corrected by this probe.

STEP normalizes only FILE_NAME's wall-clock timestamp. Rebuild equality is
recorded in REPRODUCTION.json; FCStd byte equality and GUI equivalence are not
claimed. C's 1% native-model volume gate remains open.
