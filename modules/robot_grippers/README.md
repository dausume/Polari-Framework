# Robot grippers (`robot_grippers`)

Hands and fingers for robot arms, what holds which part, and what can be swapped where (Dustin 2027-01-01). Made for the larger aim: a search over sets of arms on benches for the best way to build sub-assemblies. So every variant is kept and
answers in the same form: how many times over it holds, how well it places, what happens without power, or why not.

NOTHING HERE IS BUILT. Frictions, vacuum and magnet figures are ASSUMED. The finger mount `rg-finger-mount-1` and the coupling `rg-wrist-coupling-1` are names for parts that are not designed yet.

| Row | What it holds |
|---|---|
| `GripperHand` | what moves the fingers: force, opening, where its motor sits (`in-hand`, `in-arm`, `none`), its finger mount or its one fixed finger |
| `GripperFinger` | one variant of what touches the part: pads, vee, tips, hook, inside, suction, magnet, with its sizes |
| `ArmHandSeat` | what the end of one arm takes: dedicated to one hand, and why, or a coupling for every hand that has the same |

Three kinds of arm follow from it:
- **hand fixed, fingers swapped**: plan A with our own gripper. Its motor sits behind the elbow and drives through the wrist, so the hand stays on; only fingers change.
- **nothing swapped**: an arm given to one job, such as suction.
- **whole hands swapped**: an arm with a coupling. A hand whose motor sits in another arm does not fit it.

A hand with a closed motor is kept to compare and never chosen.

| Analysis | Answers |
|---|---|
| `gripper-swaps` | per arm: which hands and fingers it can take, and why not the others |
| `gripper-parts` | per part: what holds it, on which arm, best first |
| `gripper-bench` | a set of arms and a parts list: how to outfit each arm so that most parts need no change, what then needs one, what nobody can hold |

First results, 25 parts of our plan A arm and 8 kinds of parts of the printed shelf (`custom/example_parts.py`), safety 2:
- Lying flat, 14 of 33 are too wide for a hand that opens 66 mm. Standing in a rack, fingers take all but the shelf's drawer.
- One plan A: 14 of the arm's 25 parts without a change, 3 after one. Two: 17 without any. Two and a suction arm: 23.
- Two hands opening 125 mm and a suction arm hold all 33 without a change. So a wider opening is worth more than more kinds of fingers.

THE VORON 0.2, 169 kinds of parts by sub-assembly (`custom/kit_parts.py` over econ's list and outlines in maker_kits, which comes with release 112; run 2027-01-01, safety 2). Kinds held without a change / after one / by nobody, lying as they rest:

| | one plan A | two | two and suction | two opening 125 and suction |
|---|---|---|---|---|
| all | 124 / 23 / 22 | 147 / 0 / 22 | 157 / 0 / 12 | 162 / 0 / 7 |

- Two arms, one with soft pads and one with thin tips or a V, do every frame, idler, X axis and skirt part without a change. Panels need the suction arm, or a rack: standing in racks two arms hold 161.
- What nobody holds even then is small and odd: hotend, latch, shuttle, drive gear, idler gear, needle bearing of the toolhead, and a grub screw. They ask for fingers shaped to them, or a tray that holds them upright.
- This is HOLDING only: no reach, no motion, no putting together.

Not here: marks left on parts, parts that bend, neighbours in the way (shelving `part_trays`), putting a part down in a tight place, seconds a change takes, weight of the heads at the end of an arm, arms reaching each other's parts (assembly_orchestrator).

```
PYTHONPATH=.:modules python3 -m robot_grippers.gripper_fingers_selftest    # from polari-framework/
PYTHONPATH=.:modules python3 -m robot_grippers.robot_grippers_selftest
```
