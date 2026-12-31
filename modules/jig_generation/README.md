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
  - Stiffness: the clamp bar and the leaf are treated as simply supported beams under the fold's line load, using
    5qL⁴/(384EI) with E from the core material row. Sag limits are a stated knob set (FOLD-STIFFNESS), so editing a
    limit does not change the design hash. The check reports the I each part needs, in the jig material and in steel.
    - Plywood fails by far for 1.5 mm steel: the clamp bar sags 17 mm against a 0.1 mm limit.
    - Leaf twist under a single central lever is unknown, because plywood's shear modulus is not held.
  - Mounting: each clamp or bolt must hold F = M / (n·d) to stop the base tipping. For 1.5 mm steel, 300 mm wide, on
    the default 80 mm base, that is about 950 N per clamp.
- `jgn-work-support`: a generated work support (assembly stand, sawhorse pair or roller stand) sized to carry a fold
  jig. It has bolt holes under the jig's land holes and its mass from volume × core density. The tipping check covers
  the person's lever force through the whole swing, about the far foot edge. A motor on the jig's hinge reacts inside
  the jig, so the machine version only adds weight.
  - For 1.5 mm steel, 300 mm wide, on a plywood stand 800 mm high: the worst lever angle is about 67°, where tipping is
    208 N·m against 21.6 N·m of restoring weight. That fails: bolt the stand to the floor or ballast it with about 63 kg.
  - Not covered: racking of the legs (no brace designed), leg buckling, top deflection, sliding.
- `jgn-thread-gauge`: a centre gauge with a pitch comb (`prism` spec), made from mech_screw's thread-form rows. It sets
  and checks the single-point tool for ELS threading.
  - Tr8x8 is makeable, but its verdict is unknown because the D-msr-3 form factors are unverified.
  - ISO metric gauges fail: their P/8 crest flat is too fine to make, so use a bought leaf.
  - Ball-groove threads get no comb, because the groove form is not held.
- `jgn-ball-nut-arbor`: a tube that holds the balls in a ball nut while it moves on or off the screw. Its OD is the
  screw root diameter less clearance, and its length is the nut length plus margins.
  - There is no design without a root diameter, which is not held for any shaft row (D-msr-2 gap).
- `jgn-fasten-station`, `jgn-fasten-jig`, `jgn-pin-inserter` (`custom/fasten_station.py`): one two-lug socket at every screw of a jig, for hand and
  robot alike. A guide bush goes in by hand; a dock with a catching cone is added to the same socket for a robot; an inserter for two
  pegs or one pin fits either. Tightening turns the lock further shut; the stop fixes the angle; a peg with a loop locks it for undoing.
  - The dock's cone runs down to the bore (isle's MuJoCo runs: a shorter one leaves a flat ring the nose lands on). Good for 3 mm of miss and 2 degrees
    of lean with a 10 N push on an arm giving 2 N/mm. Not for 3 degrees, 3.5 mm, or 5 N with any lean. Anything not simulated does not pass.
  - `fence=own-edge` keeps clear of a wider part below; a middle part goes on first, while a side is free. No jig locates in a screw's hole.
  - `jgn-drill-sleeve`: the same nose riding on the bit of any hand drill. The bit slides out of the screw 1 mm before it is home, so the
    drill never tightens a printed screw; the last turn is by hand. With a test plan: does the dock help a hand?
  - Screws closer than 22.9 mm (M6) go to a second plate. Every part is checked on real solids in `fasten_station_selftest`.
- `jgn-grip-tips`, `jgn-driver-head` (`custom/arm_tools.py`): what an arm needs to build a shelf. Finger tips for a jaw that swings on two pivots, toed in and
  padded, that also hold a part by two sunk holes; a screwdriver head whose motor's current is its clutch. The jaw's figures are its maker's.
- `jgn-nut-loader` (`custom/nut_loader.py`): square nuts into side slots by tray, guide, stick and one rib a slot. `jgn-part-release`, `jgn-kit-dock`, `jgn-screw-tray`
  (`custom/kit_dock.py`): between printer, kit and assembly: whether an arm can take a part off its plate, a dock in which a roughly placed kit slides home, screws standing ready.
- `jgn-knob-parity`: proves step 1 of the migration (below).

## Migration from mech's assembly_jigs (keep-old-code rule)

1. **Done.** Rows are seeded from the code, and their hashes equal the code's.
2. **Done.** `assembly_jigs.use_rows(manager)` loads the live JigKnobSet / JigStrategy rows into its dicts and
   REGISTRY. Any set or key with no row keeps the code value. `build_geometry` calls it, and the proof session's cache
   key now includes the jig settings in effect, so a row edit gives a new session.
3. **Done, on the small two-level shelf** (`jig_generation_migration_selftest`, 12/12):
   - identical jig bodies, pins and saddle candidates (12 jigs, 40 pins, 20 saddle groups);
   - identical 174-step solid-jig session with 32 jig fits;
   - identical saddle choices and tool bodies.

   The full r13 shelf has not been rerun.
4. Only then move the code here.

## Not built yet

These strategies are seeded as rows but have no generator:

- seam roll pass set
- screw C-frame clinch
- tab locator
- merge compression
- unit placement
- anti-backlash nut preload fixture
- whirling ring

The existing bench jigs have no machine route yet.
