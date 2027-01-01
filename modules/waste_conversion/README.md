# Immediate waste conversion (`waste_conversion`)

Rule (Dustin 2027-01-01): a gas or by-product that could do harm outside is never vented. It is a material with a use, and the machine that uses it stands next to the one that makes it. Established names nearby: *waste valorization* (waste becomes a product), *industrial symbiosis* (one works feeds the next), *integrated carbon capture and utilization*.

**Kind:** polari-app · **agent tier:** member · **requires:** nothing (refers to things of `supplychain` and documents of `source_library` by name)

## Objects

- `WasteMaterial`: one waste in one range of concentration, as an open material; `harm_if_leaked`, `harmful`, `must_convert`, `leak_rule`.
- `WasteSource`: what gives it off; the amount follows from a balanced equation or stays unknown.
- `WasteConversion`: what it is turned into, `machines_json`, conditions, documents, and `leaves_json`: what the conversion gives off itself.

- `WasteComposite`: what the recovered carbon goes into: matrix, least clean carbon that will do, load, charge class, uses, machines, rank.
- `WasteCompositeSample`: 187 measured samples from papers and patents (`custom/composite_data/samples.json`). None held carbon from a waste gas line.

## Questions (read-only analyses)

- `waste-uses`: where one waste comes from and every use, best first.
- `waste-closure`: does every harmful waste end in a product? A way counts only when what it leaves is dealt with too, so going round in a circle is not an answer.
- `waste-plan`: kilograms from making something, and the most that can be made of it. Full conversion: upper limits, no yields.

- `composite-map`: which composites take this grade of carbon, from which waste, with measured spans.
- `composite-use`: how much of each the carbon from one job would fill.

## Limits

Concentration limits are ours. Conversions without a document are ideas. Nothing has been run or built. Nanotube growth from our gas, uptake of our geopolymer, and every gas washer are open. Laughing gas from compost has no conversion.

## Selftest

```
PYTHONPATH=.:modules python3 -m waste_conversion.waste_conversion_selftest   # from polari-framework/
```
