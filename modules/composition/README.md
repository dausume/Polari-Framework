# Composition (`composition`)

Part composition (PART_ARCHETYPES_PLAN.md): components/interfaces with DERIVED levels by separability, promotion as a recorded operation, EBOM/MBOM split, archetypes + design matrices, and the generic role engine (extracted from motors). Material/equation refs are DATA references, never imports.

**Kind:** polari-app · **agent tier:** member · **requires:** mathshapes, techtree

## Objects

`CompositionAPI`, `CompositionNode`, `ConstructionVariantDefinition`, `DesignMatrixDefinition`, `FailureModeDefinition`, `FunctionalPartDefinition`, `InterfaceDefinition`, `PartArchetypeDefinition`, `PartComponentDefinition`, `RoutingDefinition`, `RoutingOperation`

## Layout (the Standardized Polari App — see modules/README.md for what each entry means)

- **objects** — `objects/archetype/PartArchetypeDefinition.py`, `objects/archetype/_shared.py`, `objects/component/PartComponentDefinition.py`, `objects/design_matrix/DesignMatrixDefinition.py`, `objects/design_matrix/_shared.py`, `objects/failure_modes/FailureModeDefinition.py`, `objects/failure_modes/_shared.py`, `objects/functional/ConstructionVariantDefinition.py`, `objects/functional/FunctionalPartDefinition.py`, `objects/functional/_shared.py`, `objects/interface/InterfaceDefinition.py`, `objects/interface/_shared.py`, … (5 more)
- **basis** — `archetype_basis.py`, `component_basis.py`, `design_matrix_basis.py`, `failure_modes_basis.py`, `functional_basis.py`, `interface_basis.py`, `node_basis.py`, `routing_basis.py`
- **api** — `composition_api.py`
- **seed** — `composition_seed.py`
- **custom** — `custom/data_refs.py`, `custom/fill_models.py`, `custom/part_roles.py`, `custom/realization.py`, `custom/seed_upsert.py`
- **selftests** — `composition_selftest.py`

`polari-app.json` is the manifest the core reads; `objects/` holds one class per file; `custom/` holds code that fits no concept file.

## Joining (arc join, suite plan JOINING_AND_WELDING_PLAN.md)

An `InterfaceDefinition` says what holds two members (`retention_scheme`, now also `weld`, `friction-weld`, `braze`).
The joining rows say why: `JoinProcess`, `JoinCriterion` (one threshold from one standard), `JoinToolRequirement`,
`JoinSource`, `JoinDetailClass` (one fatigue class with its table), `JoinRequirement` (one real joint) and
`JoinEvaluation` (one run), `JoinProcessFact` (one quoted statement ranking uses). Analyses: `join-evaluate`,
`join-catalogue`, `join-life-options`, `join-rank`.

- **Run and design are separate.** `run_status` is completed / refused / error. Each criterion says meets / fails /
  unknown. A design that fails is a completed run.
- **Signed margins:** (limit - value) / limit. All criteria are computed, and the numbers are kept for fitting.
- **Standards side by side:** a 2 mm step in a 10 mm steel butt weld meets IS 9595 (2.5 mm) and fails NASA's
  MSFC-SPEC-3679 (1.5 mm). Only the sources a joint names as governing are summed.
- **Life (join-3):** steel arc welds, by the seven classes of IS 1024:1999. A joint states its weld details, its duty
  (stresses and counts, with a source) and its own required life. Life used up is the sum of n / N; 1 is the limit. A
  load carrying fillet is judged beside the weld and on its throat. `join-life-options` lists every way to make the
  same joint, longest life first, with what each demands (flush grinding, proof of no defects, ...).
- **Ranking (join-4):** `join-rank` orders every way to make one joint: life, then whether the hidden flaw can be
  found, then repair, then whether an OSE machine provides the tool, cost last (Dustin 2026-12-17). A later step only
  orders what the earlier ones left level, so cost cannot outrank life. Within a step: known good, unknown, known bad.
  Each place says which step decided it. Rank 1 is recommended only when its life is known to meet the need.
  - Flaw detection and repair come from `JoinProcessFact` rows, each with its clause and quote: an arc butt weld can be
    proved sound without destroying it (IS 1024 5.4 a); a bad arc weld is cut out and rewelded (IS 9595 32.2); a friction
    weld's kissing bond is not found by ultrasonics (IS 15728 E.1.7). Unknown: flaw detection in fillet welds and
    friction stir welds, and repair of a rotary friction weld.
  - A process that fails a fit-up or material limit is ruled out, with the change that would let it back in.
  - The result also lists what the joint has not stated (`missing`) and what each gap stops.
  - Not built: ruling a process out by shape or access. A rotary friction weld is still listed for two flat plates.
  - No cost is stored. A caller may pass costs; one without a unit and a source is not used.
- IS 1024 is written for bridges and dynamically loaded structures. It covers neither friction welds nor aluminium: those
  get no life, and are listed as having none. Three misprints in its tables are recorded on the class rows.
- **Covered:** fit-up and material limits for arc welds, rotary friction and friction stir; fatigue and fillet throat
  stress for steel arc welds; ranking. **Not yet:** strength of the joined parts, corrosion, bolts, brazing.
- MSFC-SPEC-3679 is written for aerospace hardware. IS 15728 Annex C lists pairs that can be friction welded and says
  nothing of weld quality; a pair it leaves blank is unknown.

## Selftest

```
pol modules selftest composition        # in the running backend
PYTHONPATH=.:modules python3 -m composition.composition_selftest   # on the host, from polari-framework/
PYTHONPATH=.:modules python3 -m composition.joining_selftest
PYTHONPATH=.:modules python3 -m composition.joining_fatigue_selftest
```

Conformance: `pol modules conform composition`

