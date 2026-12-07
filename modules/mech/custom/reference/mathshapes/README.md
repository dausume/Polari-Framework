# Handoff F: MathShapes comparisons

`COMPARE.json` combines both required probes, with verified hashes linking the
underlying measurements. Regenerate using system Python:

```
python3 modules/mech/custom/freecad/mathshapes_comparison.py
```

The planar pad uses the handoff's explicit side-2-cm override and thickness
0.5 cm. Native pad delta is 2000 mm³ and matches the sampled delta; total solid
volume differs by about 0.244% because the parent cylinder is sampled in Polari.
The editable pad model and reproduction evidence remain in `../mathshapes-pad`.

The thread report distinguishes the actual rectangular MathShapes seed field
(`../mathshapes-thread`) from the actual pinned Fasteners metric cutter
(`../mathshapes-iso-thread`). Minor diameter and pitch pass the existing probe
tolerances; the workbench cutter's rounded tip exceeds nominal major diameter.
All three field volume samples differ from the workbench beyond 2%; the report
names the profile and discretization reasons. It does not relabel the seed as
ISO geometry or change its numbers to manufacture a passing comparison.

Native GUI counterpart commands and forced headless regeneration are now
verified in ../mathshapes-gui. The aggregate checks their reference/artifact and
external screenshot hashes, matching engine versions, and measured volume pairs.
The ambiguous gui_verified boolean is replaced by scoped gui_evidence fields.
Raw STEP byte equality remains false; the thread field divergence is unchanged.
The aggregator supplies no new geometric measurements itself.
