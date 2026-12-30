# mech_fasteners

Screws and driver bits as rows, each linked to a material and a geometry, drawn on request (arc mfn, Dustin 2026-12-30:
"Screw and Bit rows should be able to be linked to materials and their defined geometries or parameters that can be passed
to a bit or screw generator that will render a geometry on request").

## Rows

- `MechDriveGeometry`: a hexagon, six-lobe or Phillips drive at one size. One row serves the screw's recess and the bit's tip.
  Phillips rows hold recess and driver separately, as NBS Handbook H28 tabulates them.
- `MechScrewBuild`: a catalogue screw (`MechPartVariant` of `mech`) in a material and a condition of it, with the recess when
  the catalogue row does not state one.
- `MechDriverBit`, `MechBitShank`: tip, neck and shank of a bit, in a material and condition.
- `MechFastenerGenerator`: how parts are drawn (fineness, gap, thread fade, which catalogue column is which dimension).
- Core materials contributed (`custom/hard_materials.py`): plain high-carbon steel W1, charcoal-carburized P1, silicon-
  manganese S4, silicon nitride, and the hardened state of 440C to compare with. **Hardness is a condition**: a figure asked
  without the condition is unknown.

## Analyses

- `mech-screw-render`, `mech-bit-render`: the part as one closed solid with volume, mass, turning inertia and a glTF file
  (`file.contentBase64`, metres). Any catalogue screw can be asked by name, in any material. Nothing drawn is kept.
- `mech-bit-torque`: the twist a tip carries at first yield and at full yield, in any list of materials.
- `mech-drive-match`: does a bit fit, hold and drive a screw at a torque; a Phillips tip is seated as deep as it wedges.

In `mech_axis_specs`: `mas-coupling-seat` takes a condition for balls and pins and judges each body by its own limit;
`mas-coupling-seat-materials` compares materials and sizes of one seat.

## How it is drawn

`custom/ring_solid.py`: every part is a stack of rings, each with one radius per angle, so the surface is closed by
construction (and checked). `custom/profiles.py` holds the drive sections, `custom/screw_solid.py` heads, thread and bits.

## Not modelled or not known

- Tolerances, root radius of the thread, fillets under the head, coating thickness.
- The dent limits of the plain steels are carried over by hardness from NASA's measurements on 440C (marked prior). Pressing
  a ball on a pin of our own replaces them.
- No strength figure for a bit tempered softer than its hardest state; no Pozidriv sizes (no open source found).
- A STEP file: the CAD worker (`mech`) still builds screws with a plain shank and no thread.
