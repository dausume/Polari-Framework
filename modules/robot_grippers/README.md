# Robot grippers (`robot_grippers`)

Hands and fingers for robot arms, what holds which part, and what can be swapped where (Dustin 2027-01-01). Made for the larger aim: a search over sets of arms on benches for the best way to build sub-assemblies. So every variant is kept and
answers in the same form: how many times over it holds, how well it places, what happens without power, or why not.

NOTHING HERE IS BUILT. Frictions, vacuum and magnet figures are ASSUMED. The finger mount `rg-finger-mount-1` and the coupling `rg-wrist-coupling-1` are names for parts that are not designed yet.

| Row | What it holds |
|---|---|
| `GripperHand` | what moves the fingers: force, opening, where its motor sits (`in-hand`, `in-arm`, `none`), its finger mount or its one fixed finger |
| `GripperFinger` | one variant of what touches the part: pads, vee, tips, hook, inside, rib, square, suction, magnet, with its sizes |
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

OUR FINGERS SWING, so a pair of pads stands parallel at ONE width and serves about 40 mm to either side (econ 2027-01-01). Our hand opens 126 mm at 25 N a finger, but wide and narrow parts ask different fingers: hence pads for 20, 60 and 100 mm.

First results, 25 kinds of parts of our plan A arm and 8 of the printed shelf (`custom/example_parts.py`), safety 2:
- Lying flat, all are held, two wide plates by suction only; standing in a rack, fingers take all. A hand that opened only 66 mm would lose six.
- The arm's 25: one plan A holds 12 without a change, 11 after two changes, 2 never; two hold 21; two and a suction arm 23, the last 2 after one change.

## Square jaws for frame beams (Dustin 2027-01-01)

All tried in MuJoCo (`custom/beam_grip_run.py`) on the beams of the Voron 0.2 and the Milo V2.0, grooves measured on their CAD: lifted, then shaken at 3 m/s2. Friction ASSUMED: dry 0.3 (soft pads 0.6), oily 0.1. Nothing built.

| Jaw | Oily Milo beams of 0.55 to 1.19 kg | 2060 beam, how far off its middle (dry / oily) | Asks |
|---|---|---|---|
| hard pads | dropped or slid | 20 / not at all | nothing |
| soft pads | dropped or slid | 50 / not at all | nothing |
| rib in the groove | held | 140 / 130 mm | a free groove; one rib for 15 mm beams, one for 20 |
| lip under the beam | held | 30 / 20 mm | room below: two bars |
| closed square jaw | held | 150 / 120 mm | room below, and a jaw for each beam: one made for a width 10 mm off tipped it 6 degrees |

THE RIB IS THE ONE TO TAKE: as good as the closed jaw within one step, takes the beam flat off the table, and two pairs (`rib-20`, `rib-20-wide`) serve 20 mm grooves on beams up to 90 wide. The C-beam of 550 mm (1.19 kg) is held only within 20 to 30 mm of its middle, and it is the hoist's work, not the arm's.
In the arm studies of both machines none of these changes how many arms or changes of fingers are needed: there every part is dry and taken at its middle. They pay where that is not so.
Light beams (Voron, 2020) are held by every jaw at their middle, oily too. Not looked at: nuts already in the groove, burrs, the tolerance of real beams, fingers that bend, the twist of a screw being driven.

Whole assemblies by product and sub-assembly, with hoist, cradle, racks and screwdriver, are studied in `assembly_orchestrator` (`custom/ao_arm_studies.py`); machines' parts lists come in through `custom/kit_parts.py`.

Not here: marks left on parts, parts that bend, neighbours in the way (shelving `part_trays`), putting a part down in a tight place, seconds a change takes, weight of the heads at the end of an arm, arms reaching each other's parts (assembly_orchestrator).

```
PYTHONPATH=.:modules python3 -m robot_grippers.gripper_fingers_selftest    # from polari-framework/
PYTHONPATH=.:modules python3 -m robot_grippers.robot_grippers_selftest
PYTHONPATH=.:modules python3 -m robot_grippers.beam_grip_run_selftest    # MuJoCo, a minute; skips itself without it
```
