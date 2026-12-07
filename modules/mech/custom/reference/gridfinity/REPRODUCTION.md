# CX-035 Gridfinity workbench measurements

The actual LGPL-2.1 Stu142 workbench is pinned to
`6caeb02812bf3b389110c205c6fd48638353e957` (reported version 0.12.4), running on
FreeCAD 1.1.4. SOURCE.json records the Git blob and SHA256 of all 34 installed
runtime source/icon/package/licence files. These were retrieved through the GitHub
connector, written with original bytes (including CRLF), and verified against
Git blob hashes. No workbench code was modified. Website media and development
files are not needed for this runtime install.

For another machine, clone that commit into
`<FreeCAD.getUserAppDataDir()>/Mod/Gridfinity`, and copy this SOURCE.json into its
root. On this install the user directory is `~/.local/share/FreeCAD/v1-1/`.
The generation script verifies every installed file in SOURCE before importing
it. From the framework root:

```sh
CX035_GRIDFINITY_OUT=/tmp/gridfinity-reference \
  ~/opt/freecad/bin/freecadcmd -u /tmp/gf-user.cfg -s /tmp/gf-system.cfg \
  modules/mech/custom/freecad/gridfinity_workbench.py
```

Use new config paths for a clean-profile run. INPUT.json contains constants read
by `mech.custom.catalog_import.gridfinity_constants()` from the pinned
Gridfinity-rebuilt source, plus that importer's hash. The reference contains the
three requested bins, two plain baseplates, a magnetic baseplate for contrast,
and a bin with catalogue wall/magnet/screw settings applied to the workbench.
The script asserts valid single solids, saves and restores the workbench proxies,
reimports STEP, and measures dimensions, properties and volumes. Only STEP's
FILE_NAME timestamp is normalized; FCStd byte equality is not claimed.

The nominal bin height (`TotalHeight`, 21/42 mm) is not its bounding-box height
(25/46 mm): the workbench's stacking lip projects 4 mm above nominal top z=0.
The plain baseplate uses its own mating profile, 0.7 + 1.8 + 1.75 = 4.25 mm.
The magnetic version adds material and is 7.05 mm thick. The 3×2 plain plate is
126×84×4.25 mm; adding that variant requires selecting this generator/profile,
not treating 4.25 mm as a universal Gridfinity thickness.

The generator has no lid class or command at this commit. The catalogue's
hand-derived lid therefore remains unverified. No catalogue numbers were changed:
the workbench's 1-mm wall and 6.2-mm magnet default differ from the correctly
imported Gridfinity-rebuilt values. The native mfx-2 probe now includes the
sharp catalogue lip (4.4 mm rise) and has volume 55364.574476782545 mm³ versus
55842.30776417622 mm³ for the workbench. Its 0.856% volume difference passes
C's 1% volume-only tolerance. Full shape equivalence remains open: the workbench
lip rises 4.0 mm, and the native catalogue lip omits its 0.6-mm finishing fillet.
No catalogue dimension was changed merely to match this different generator.
GUI equivalence remains unverified while the desktop is locked.

The isolation measurement toggles only the actual workbench lip. Without it,
volume is 52307.04427430077 mm³ versus the native body 52116.41825002987 mm³,
a 0.364% difference. The lip adds 3535.26348987545 mm³ in the workbench and
3248.156226752675 mm³ in the native catalogue-profile body. Native overall
height is 46.4 mm, while the workbench is 46 mm; both use nominal HeightUnits=6.


The catalogue-configured bin uses all 16 screw pockets at the catalogue
7-mm depth (the workbench default is 6 mm). The corrected native mfx-2 bin
includes all 16 magnet and 16 counterbore pockets; its checks prove each tool
intersects uncut material and leaves zero residual material after subtraction.
Socket axes point outward, so cylindrical depth runs in the opposite direction.
