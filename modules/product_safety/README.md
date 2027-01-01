# Product safety (`product_safety`)

Rule (Dustin 2027-01-01): a finished product carries no cancer risk and no breathing risk. Breathing risks while making it are allowed only where automation keeps people away.

**Kind:** polari-app · **agent tier:** member · **requires:** nothing (names things of `supplychain`)

- `HazardAgent`: a substance in a form, with its IARC group as printed in the list named. Group 3 is "not classifiable", not "safe".
- `ProductHazard`: an agent a product could hold as designed now, how it is held, how it could get out, and the change that removes it.
- `MakingHazard`: an agent set free in a process, the control, and what hands still do.

- `MaterialForm`: one material in the form people meet it (block, powder, beads, liquid, gas), with grain size.
- `MaterialRisk`: one rating by one route (breathing, cancer, skin, eyes, swallowing, reproduction, fire, environment) with its standing: sourced, expected from prior data, judged, or confirmed by a named person. A legal air limit is kept apart and is not a safe level.

- `Protection`: a machine or method that keeps people safe from a group of dangers, by layer (avoid, enclose, catch, detect, stop, vent, neutralize, put out, wash, clean up); state `open` = a danger with no satisfying answer. Nothing is built.

Questions: `protection-coverage`, `protection-order`, `material-health`, `material-health-gaps`, `health-guidance`, `product-safety-screen` (change / factory only / lock and test / seal and test / passes), `product-safety-missing` (nobody has looked: not a pass), `making-hazards`.

Purpose: documented ratings as guidance for how the economy is built (Dustin 2027-01-01). **We run no medical trials**, on people or animals. "Seal and test" and "lock and test" mean measuring dust from a worn part, never its effect on anyone.

Limits: a first screen from hazard classes and judgement. No release test has been done, so nothing counts as proven. Skin allergy, fire, food contact and end of life are not covered. Not medical or legal advice.

```
PYTHONPATH=.:modules python3 -m product_safety.product_safety_selftest   # from polari-framework/
```
