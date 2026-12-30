# mech_fasteners

Screws and driver bits as rows, each linked to a material and a geometry, drawn on request (arc mfn, Dustin 2026-12-30:
"Screw and Bit rows should be able to be linked to materials and their defined geometries or parameters that can be passed
to a bit or screw generator that will render a geometry on request").

## Rows

- `MechDriveGeometry`: a hexagon, six-lobe or Phillips drive at one size. One row serves the screw's recess and the bit's tip.
  Phillips rows hold recess and driver separately, as NBS Handbook H28 tabulates them.
- `MechScrewBuild`: a catalogue screw (`MechPartVariant` of `mech`) in a material and a condition of it, with the recess when
  the catalogue row does not state one.
- `MechToolBit`: a tip (a drive, or a `MechCutterGeometry`: end mill, drill), an optional neck, and a shank, in a material and
  condition. Its held size is at will (`shank_size_mm`); where nothing is said it is the 1/4 inch screwdriver hexagon.
- `MechBitShank`: the standard sizes and what each is used for: hexagons 4 mm to 1/2 inch, round 6 mm to 1/2 inch, round with a
  flat for a set screw, round with a parallel key, square drives 1/4 to 1 inch.
- `MechBitHolder`: the devices that hold bits, by how they grip: **form** (hexagon and square sockets, ring, magnet or ball),
  **friction** (three-jaw chuck tightened with a key, collets), **set-screw**, **key**. What each takes, how deep, what closes it.
- `MechFastenerGenerator`: how parts are drawn (fineness, gap, thread fade, which catalogue column is which dimension).
- Core materials contributed (`custom/hard_materials.py`): plain high-carbon steel W1, charcoal-carburized P1, silicon-
  manganese S4, silicon nitride, and the hardened state of 440C to compare with. **Hardness is a condition**: a figure asked
  without the condition is unknown.

## Analyses

- `mech-screw-render`, `mech-bit-render`: the part as one closed solid with volume, mass, turning inertia and a glTF file
  (`file.contentBase64`, metres). Any catalogue screw can be asked by name, in any material. Nothing drawn is kept.
- `mech-bit-render` also makes a bit on the spot (`drive_ref` or `cutter_ref`, `shank_ref`, `shank_size_mm`, material ...), can keep
  it (`save_as`), and always answers with **what it can do** (`can`: torque per part and the weakest) and **what holds it**
  (`held_by`: fits or why not, grip torque and pull, how far it sticks out, side force and bending, what it is good for, and
  whether the bit or the grip sets that).
- `mech-bit-holder-check`: the same for a stated torque and side force: secure, not secure, or unknown. A friction grip too weak
  or unknown says the radial force it would need.
- `mech-bit-size-for`: from a torque (and side force with reach) to the standard shank, the exact least size, the drive tip, the
  material and the holders that keep it. The usual size is taken when it is enough.
- `mech-bit-torque`: the twist a tip carries at first yield and at full yield, in any list of materials.
- `mech-drive-match`: does a bit fit, hold and drive a screw at a torque; a Phillips tip is seated as deep as it wedges.

In `mech_axis_specs`: `mas-coupling-seat` takes a condition for balls and pins and judges each body by its own limit;
`mas-coupling-seat-materials` compares materials and sizes of one seat.

## Printed in plastic (mfn-3)

- `MechPrintedPlastic`: a product as one source measured it, by direction; a product nobody measured is an empty row, and a
  calculation for it borrows the lowest figure held and says so. `MechPrintedScrewTest`: screws somebody broke.
  `MechPrintedScrewRule`: margins, gap, notch, long time, and the test pieces wanted.
- `mech-printed-screw`, `mech-printed-screw-table`: allowed torque, pull for minutes and for years, engagement, recess. Clamp force
  is never counted. `mech-printed-nut`: a printed nut or threaded wall, through the layers or along them.
  **Bed flat**, a setting: one flat along head and thread lets a headed screw print lying with no supports. On by the rule
  (`bed_flat`, `bed_flat_of_depth`), per screw by `bed_flat` = yes / no and `flat_depth`; on a catalogue screw by `bed_flat_mm`
  (`mech-screw-render`, `MechScrewBuild`).
- `mech-screw-suggest`: for ANY material (`MechMaterialGrain`: strengths by direction; prints, woods, bamboo, metals) and any load angle,
  the way the grain should run, the smallest size with room, what other angles cost, and the geometry suggested (`MechScrewAdvice`
  rows, which test measures such as how much the grain matters, never a material's name), with inputs for the generator.
- `mech-joint-fasteners`: for a joint (`MechJointCase`), the size, thread (`MechThreadKind`) and nut height each material needs, and what
  gives way first: core, screw thread, nut thread or the seat under the head.
- `mech-stud`, `mech-pin`: studs and plain or headed pins, drawn, weighed and judged in any material held. `mech-holder`: the devices that hold bits, as solids for the CAD
  worker (sockets, ball lock, collet with nut and seat, set-screw holder, keyed hub); a bought chuck is refused: its inside is not open.
- `mech-slot-joint` (`MechSlotProfile`): a screw in a slotted post: a bar nut in the slot, a thread in the end, or a stud right through. A printed slot holds a few newtons
  for ten years, a printed end 19 N (its layers part), a through stud 29 N since the post is only pressed: rest weight on solid material.
- `mech-print-lay`: from the stresses at a part's critical points, the best way to lay it and its strands (along, crossed as slicers
  do, following the outline), and what tilting would add. `mech-print-angle-curve`: strength against angle beside measured bars.
- `mech-screw-clocking`: two slots in the head's rim, in the plane of its layers, set the screw's axis: turn it to two holes in the
  part, push two pegs in, then tighten the nut. What the axis is worth, how exactly it is set, what the pegs hold; and what happens
  where only the screw can be turned. `mech-grain-stitch`: lying screws across a part's weak layers.

`MechPrintStrategy` / `mech-print-strategies`: ways of using or getting round the grain. **Open or expired only** (Dustin 2026-12-30):
what a patent may stand on (offset walls, plugs through layers) is named with its patent and never offered.
A part should use at most 0.75 of its allowance (`use_at_most`), on top of the margin of 2: `has_room`.

The rule for the grain (Hill 1948) is 2.4 % off on average over 28 measured bars at seven angles (7 % too high at worst). The screw model
stays under the one open test of printed bolts (M12) both ways. **Steady load is the weak point**: one source, one piece per stress,
longest 723 h, stretched 121 times to reach 10 years; none above 30 C, none across the layers.

## How it is drawn

`custom/ring_solid.py`: every part is a stack of rings, each with one radius per angle, so the surface is closed by
construction (and checked). `custom/profiles.py` holds the sections and their strength, `custom/screw_solid.py`
heads and thread, `custom/bit_solid.py` bits, `custom/holding.py` capability, holders and sizing.

The twist model has an outside check: the proof torques of US specification A-A-3153A for hexagon bits of 1/16 to 1/2 inch all
come out at 993 to 1016 MPa of shear over the whole section.

## Not modelled or not known

- Tolerances, root radius of the thread, fillets under the head, coating thickness.
- The dent limits of the plain steels are carried over by hardness from NASA's measurements on 440C (marked prior). Pressing
  a ball on a pin of our own replaces them.
- Collets, the keyed chuck, the set-screw holders and the flats are **our own designs** (marked): no open source gives the
  dimensions, capacity or grip of commercial ones, and catalogues disagree. Friction 0.10 is a knob on the low side. The collet
  model gives a third to two thirds of the one published slip test (whose shaft size is not stated).
- Run-out of any holder; what pulls a bit out of a ring or magnet socket; what side force and shock do to a grip.
- Cutters are outlines: no rake, relief, chip load or cutting force. No Pozidriv sizes (no open source found).
- A STEP file: the CAD worker (`mech`) still builds screws with a plain shank and no thread.
