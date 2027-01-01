# Product safety (`product_safety`)

Rule (Dustin 2027-01-01): a finished product carries no cancer risk and no breathing risk. Breathing risks while making it are allowed only where automation keeps people away.

**Kind:** polari-app · **agent tier:** member · **requires:** nothing (names things of `supplychain`)

- `HazardAgent`: a substance in a form, with its IARC group as printed in the list named. Group 3 is "not classifiable", not "safe".
- `ProductHazard`: an agent a product could hold as designed now, how it is held, how it could get out, and the change that removes it.
- `MakingHazard`: an agent set free in a process, the control, and what hands still do.

Questions: `product-safety-screen` (change / factory only / lock and test / seal and test / passes), `product-safety-missing` (nobody has looked: not a pass), `making-hazards`.

Limits: a first screen from hazard classes and judgement. No release test has been done, so nothing counts as proven. Skin allergy, fire, food contact and end of life are not covered. Not medical or legal advice.

```
PYTHONPATH=.:modules python3 -m product_safety.product_safety_selftest   # from polari-framework/
```
