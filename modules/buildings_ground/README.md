# buildings_ground

The ground under a building: how much a soil can bear under a shallow foundation (arc bld, slice bld-7).

One source, read from the user's saved copy: U.S. Army Corps of Engineers, **EM 1110-1-1905, "Bearing Capacity of
Soils", 30 October 1992** ("Approved for public release; distribution is unlimited"). Its formulae are written out in
`custom/em1905.py`. There is no outside engine.

## Why no engine

geolysis 0.24.1 (MIT) was tried first. It reproduces the manual's clay example (7.98 against 8 ksf) but gives 6.54 ksf
where the manual's Vesic method gives 5.86 for a rectangular footing under an inclined load, 12 percent on the unsafe
side. Its "Vesic" load-inclination factors are the ones the manual prints for Meyerhof, it takes one unit weight where
the manual takes two (above and below the base), and it treats the water table differently. An engine that cannot
reproduce the published example is not built on.

## What is held

| | |
|---|---|
| `BuildingSource` | the manual, with its file hash and what was and was not read |
| `GroundProof` | 6 worked examples of paragraph 4-5, with the printed answer and 63 printed intermediate numbers |
| analysis `bld-ground-proofs` | runs every proof and checks the manual's factor table (312 cells) against its formulae |
| analysis `bld-ground-bearing-capacity` | Equation 4-1 for one footing, by each method |
| solutions `bld-ground-run-proofs`, `bld-ground-run-bearing-capacity` | the way to ask over the API |

No soil of any site is held. The examples are the manual's and say nothing about any building of ours.

## The proofs

| example | method | printed | computed |
|---|---|---|---|
| a. wall footing on clay | Terzaghi | 8 ksf | 7.980 |
| b. rectangle, inclined load, water table | Meyerhof | 5.25 ksf | 5.261 |
| b. | Hansen | 4.69 ksf | 4.684 |
| b. | Vesic | 5.86 ksf | 5.858 |
| c. rectangle, eccentric load, ground slope, tilted base | Hansen | 2.54 ksf | 2.555 |
| c. | Vesic | 2.94 ksf | 2.956 |

The manual carries two or three figures through each step, so its printed answers are not the exact values of its own
formulae. Declared tolerance: 1 percent on the answer, 2 percent on a printed intermediate number. Largest differences
found: 0.6 percent and 1.6 percent. Nothing is answered while any proof fails.

Two places where the manual disagrees with itself, kept and said:

- Table 4-4 prints Hansen's N-gamma at 48 degrees as 368.88; its own formula, with the same table's N-q, gives 368.67.
- Example c takes the depth of the failure zone as 3.00 x 1.73 = 5.2 ft, the figure for 30 degrees, although its soil
  is at 26 degrees (Equation 1-4 gives 4.80 ft). That step is not compared.

## What an answer is, and is not

Inputs are in kPa, m, kN/m3, kN and degrees. Required: `phi_deg`, `cohesion_kPa`, `width_m`, `depth_m`,
`unit_weight_above_kN_m3`, `unit_weight_below_kN_m3`. A required input that is missing is asked for by name and the
verdict is `unknown`: a soil is never assumed.

An answer gives the ultimate bearing capacity by each method that covers the case, each factor on the way, the net
capacity and the range across methods. It also lists `unproved`: parts of the formulae it used that no worked example
exercises (cohesion together with friction, a strip footing with friction, a base deeper than it is wide, water above
the base, base adhesion).

Refused by name, never guessed: Hansen and Vesic at phi = 0 (the manual prints those cohesion factors in a form it does
not say how to combine), Meyerhof between 0 and 10 degrees (an interpolation the manual does not show), an inclined load
together with a moment, Terzaghi at an angle its table does not list, a water table in a soil with cohesion.

**Not judged:** no factor of safety is applied and no allowable pressure is given (the manual's Table 1-2 is not read);
settlement, which the manual says controls in most cases, frost depth, expansive or collapsible soil, layered soil and
neighbouring footings. This is not a foundation design.

## Selftest

```
PYTHONPATH=<framework>:<framework>/modules python3 modules/buildings_ground/buildings_ground_selftest.py
```
