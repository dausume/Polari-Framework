# buildings_structure

The sub-module of `buildings` that runs members of a building through a structural engine (arc bld, slice bld-6).

## What is here

| Row | What it is |
|---|---|
| `StructureProof` | A published beam case the engine must reproduce before any of its results is shown |
| `StructureMemberCase` | One bending member to run: a product, a material value or range, a span, a uniform load |

`custom/pynite_bridge.py` builds the engine's model from the rows. Two read-only analyses are seeded:
`bld-structure-engine-proofs` and `bld-structure-member-case`.

## The engine

Pynite (`PyNiteFEA`, MIT, github.com/JWock82/Pynite), pinned at 2.0.2. That is the newest release whose stated
requirements fit the image's numpy 2.1.3; from 2.1.0 on the package asks for numpy 2.4.0 or newer. 3.3.0 was tried
against numpy 2.1.3 and gave the same answers on a simple beam, but it is not what its own metadata allows, so it is
not used.

## Rules

- **Proved first.** No member result is returned unless the engine is present and reproduces every `StructureProof`
  in the running process. An absent engine, a failed proof or no proofs at all is a refusal that says which.
- **The proofs are published formulas.** Four loading figures of AWC Design Aid No. 6 (Figures 1, 15, 23, 29), 18
  formulas. The tolerance is the engine's arithmetic (1e-9), except where the source prints a rounded divisor (185,
  exactly 184.6), where it is that rounding.
- **A range is run at both ends.** When a material is a range (`wood-softwood`: all 47 softwoods of the Wood
  Handbook's Table 5-3a) the case is run at the lowest and the highest modulus, dry on the dry size and green on the
  green size.
- **No verdict without a design.** A span taken from a bought length is an upper bound, and a unit load shows
  stiffness per unit of load. Clear-wood strengths are shown for scale and never make a pass. The verdict stays
  `unknown` and lists what is missing.
- Units: N, mm, MPa.

## Not here yet

Columns and buckling, walls and frames, load combinations, code loads (snow, wind, floor), design values by grade,
and deflection limits. Each needs a source that has not been read.
