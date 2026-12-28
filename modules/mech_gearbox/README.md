# Mechanical gearboxes (`mech_gearbox`)

Gearboxes as rows, checked and sized natively, and a CAD-style gear generator (arc mdg, MECHANICAL_DRIVE_GENERATOR_PLAN.md).

**Kind:** polari-app · **requires:** gears, mathshapes · **page:** `/display/mech-gears`

## What it does

- **Gear generator** (`custom/gear_generator.py`): one involute gear, a pair in mesh, or a planetary stage, from teeth, module, pressure angle and profile shift. Each is written as a `MechanicalGearDrawing` row: the drawing (SVG, 1 unit = 1 mm), the dimension table (diameters, pitches, tooth thickness, span measurement, centre distance, working pressure angle, contact ratio), the outline as DXF polylines, and the same gears as math-shape parameter sets.
- **Check** (`custom/gearbox.py`, analysis `mech-gearbox-check`): a `MechanicalGearboxDefinition` at an input torque and speed: tooth bending margins, contact pressure, sliding efficiency (an upper bound), estimated diameter, length, mass and inertia at the input.
- **Size** (analysis `mech-gearbox-size`): every planetary gearbox a `MechanicalGearboxSpace` can make for a ratio and a load, in one or two stages, each kept with its status and reason; the smallest are checked in full.

The tooth maths is not here: tooth counts and build rules, placement and tip clearance, and tooth strength come from `gears`; the tooth shape from the gear math object in `mathshapes`. `gears/custom/pygears_bridge.py` runs pygears (GPL-3.0-or-later) as a second implementation for the centre distance of shifted pairs.

Shift sign: positive = thicker tooth, for sun, planet and ring alike.

Not modelled: backlash, bearings and pins, carrier strength, planet load sharing, a pitting limit, lubrication regime, helical teeth. Sizes and masses are estimates from the space row's stated rules.

## Selftest

```
PYTHONPATH=.:modules:polariApiServer python3 modules/mech_gearbox/mech_gearbox_selftest.py
```

## Tooth generators

How a tooth is generated is a row (`MechanicalGearToothGenerator`), named by the generator forms, the check and the sizing search as `tooth_generator`:

- `mgt-involute-clear` (default): the gear math object. Refuses a gear that would be undercut and names the shift that clears it.
- `mgt-involute-rack-cut`: the tooth a rack leaves, undercut drawn and its cost stated (involute lost, neck thickness, contact ratio lost). External gears; the ring stays with the default one and is shortened to the planet's form radius. Equal to the measured YHorizon-JM2 teeth on the involute within 0.004 mm, and to pygears for a sharp cutter.
- `mgt-cycloidal`: not built.

A new way of cutting a tooth is a new row naming three functions: one that draws a gear, one that gives tooth thickness against radius for the strength check, one that checks a planetary stage runs together.
