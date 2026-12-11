# jig_generation (arc jgn)

Jigs are temporary tool parts generated from math definitions. They become MathShape rows that the FreeCAD interpreter
builds, and each design is named by a hash of its generator version, knobs and geometry.

- Design: suite `AI-Notes/plans/MODULAR_SHEET_JOINING_SURVEY.md` §4b.
- Rulings:
  - D-plw-12: every jig has a hand route AND a machine route.
  - D-plw-14: own jigs, built on the existing generators.
  - D-msj-6 / D-msj-7: the module split and the open seam and clinch tooling.
  - D-msr-4: the thread-making tooling.

## Rows

| Row | What it holds |
|---|---|
| `JigFamily` | One job: load nuts, hold nuts while fastening, fold, close a seam, clinch, locate tabs, press a merge stack, place a unit, make or fit a thread. |
| `JigStrategy` | One way to do that job: datums, when it applies, proof checklist, physics covered and not covered, generator, build status, hand and machine routes, basis. The 7 existing strategies keep their `assembly_jigs.REGISTRY` entry in `registry_json`. |
| `JigKnobSet` | Versioned stated knobs: JIG, FENCE, PIN, SADDLE and PEG @asm-jig-1 (from the code), and FOLD-LEAF @jgn-fold-1 (own). |
| `JigWorkSupport` / `JigMountInterface` | Workholding, grouped with the jigs (Dustin, 2026-12-10). Supports are benches, sawhorses, assembly stands and roller stands; mounts are a clamp on a land, a bolt pattern, dog holes or T-track. Every jig declares how it is held. The fold jig's base runs past the leaf as two clamp lands, each with a bolt hole for a stand. Clamp, bolt and support ratings count only from that part's own data, so with none the mount verdict is unknown. |
| `JigDesign` / `JigVariant` | A generated design and its hand or machine drive. These are written by generator runs; the read-only analyses return the same dicts without storing them. |

## Read-only analyses

Each runs as a solution named `jgn-run-*`.

- `jgn-coverage`: lists every family's strategies. Any missing hand route, machine route or generator is a named gap.
- `jgn-fold-clamp-leaf`: the fold jig for one fold line.
  - Parts: base plate, clamp bar whose nose sets the inside radius, hinged leaf, and a lever for the hand variant.
  - The hand variant's force and the machine variant's torque come from the origami plastic-hinge rows.
  - Jig stiffness is not checked yet; this is a named gap.
  - Mounting: each clamp or bolt must hold F = M / (n·d) to stop the base tipping. For 1.5 mm steel, 300 mm wide, on
    the default 80 mm base, that is about 950 N per clamp.
- `jgn-knob-parity`: proves step 1 of the migration (below).

## Migration from mech's assembly_jigs (keep-old-code rule)

1. **Done.** Rows are seeded from the code, and their hashes equal the code's.
2. `assembly_jigs` reads the rows via `jig_checks.knob_set` / `registry`, keeping its in-code values as fallback.
3. Prove identical hashes and steps on the shelf assembly video build.
4. Only then move the code here.

## Not built yet

These strategies are seeded as rows but have no generator:

- seam roll pass set
- screw C-frame clinch
- tab locator
- merge compression
- unit placement
- anti-backlash nut preload fixture
- ball-nut loading arbor
- ELS single-point threading
- whirling ring
- the three work supports: sawhorse, assembly stand, roller stand

The existing bench jigs have no machine route yet.
