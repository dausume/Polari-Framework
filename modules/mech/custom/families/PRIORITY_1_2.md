# Fastener and extrusion math definitions

These adapters expose configurable schemas and actual existing MathShape,
AnchoredOffset and MatrixEquation rows. They do not add a kernel or thread solver.

`fasteners.definitions()` and `extrusions.definitions()` return family IDs,
parameter JSON schemas and defaults. `build(family_id, parameters)` returns a
`polari.family-math-definition.v1` package containing generator entrypoint/version,
parameters and units, coverage, verified source references, `math_bundle`, native
route information and explicit qualification limits. Unknown parameters, units,
unsupported pitches/sizes and nonfinite dimensions are refused. Lengths are mm;
shape coordinates remain cm. The final `field_ref` identifies the composed shape:
the enclosing blank is never the finished part or a valid replacement for it.

| Family | Existing generator | Coverage |
|---|---|---|
| `metric-thread-segment` | `metric_basic.shape_rows` | M2/M3 basic threaded region only; no screw head, drive or unthreaded shaft |
| `polygon-nut-basic` | `nut_field.nut_rows` | M2/M3 sharp polygon nut and basic internal thread; dimensions from pinned ISO4032/ISO4035/DIN562 tables where size exists |
| `iut-insert-basic` | `heat_insert_field.heat_insert_rows` | M3 source-defined unknurled insert envelope and basic internal thread |
| `button-screw-basic-study` | `partial_screw_field.screw_rows` | M3x30/35 whole-part mathematical study with simplified cylindrical head/socket |
| `nop-makerbeam-xl` | `makerbeam_field.field_rows` | Whole pinned NopSCADlib uniform profile at configurable length; no machining |

The thread segment supports RH/LH and explicit internal/external gender. Internal
segments require an outer test-envelope radius. No fit class is supplied. Nut
polygon phase changes the polygon orientation, not the independently defined
thread phase. LH is a mathematical alternative, not evidence that the source
standard specifies an LH product. The insert and partial screw studies currently
support RH only. M3x35 is an engineering study, not a standard length claim.

The workbench sources are pinned to
`fddd07af422b7d3a69098b32333711c5eeae184c`. The five source files missing from the
existing retained subset have been added byte-for-byte with original headers;
`FAMILY-SOURCE-ADDITIONS.json` records their hashes. Source tables supply dimensions,
not native geometry equivalence or manufacturing certification.

The NopSCADlib profile is pinned to
`00ec2898c0a2cdebd446f0175671b633d5ae7d5f`. Corner bore centers are ±5.175 mm,
whereas the actual imported Voron profile has ±5 mm centers and different contour
area. The wrapper refuses a Voron family alias. `extrusions.build_native` reuses
`native_extrusions.build` with the same verified profile tuple. No alternate
cross-section formulas are introduced.

Native routes are separate from these matrix-field packages. The currently
registered compact CAD worker supports primitive-only compact recipes, so these
families report `native_generation_supported: false` until an appropriate existing
engine adapter is connected. FreeCAD/FastenersWorkbench references do not mean
that the simplified math study is geometrically identical to that workbench.

Run `python -m mech.custom.families.priority_1_2_selftest` with framework/modules
on PYTHONPATH. It exercises fourteen parameter sets, actual Matrix/Python field
agreement, source dimensions, invalid inputs and pinned profile identity. Inside
FreeCAD, call `priority_1_2_native_selftest.run(output_dir, reference_root)` with a
read-only collaboration artifact root. That check compares native Nop regeneration
to retained same-profile STEP references at 80/100/200 mm and separately measures
the Voron mismatch. It also records concrete native-vs-math omitted-detail witnesses
for M2/M3 nuts, M3 insert and M3 button screw. Bounded field sampling is not a proof
of global field/BRep equivalence; failed comparisons remain failed.

No mass, constitutive material, texture, torque, strength, fit clearance, preload,
thermal insertion or manufacturing certification is inferred. Those bindings and
simulations are separate from geometry definitions.
