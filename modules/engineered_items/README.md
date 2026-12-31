# engineered_items (arc eit)

One real thing - a bought motor, a board, a printed part, a filament, an assembly - named once (`EngineeredItem`),
with its discipline views as a tree of `EngineeredItemFacet` rows that POINT at the rows other modules hold
(MotorCatalogEntry, MechPartVariant, MechAssembly, PriceCitation, ...). Nothing is copied or moved.

- `EngineeredItemDiscipline` - the discipline tree and each facet's class-name prefix (FACET_PREFIX_AUDIT).
- `EngineeredItemFacetTemplate` - the facets an archetype should have; unfilled leaves stay `missing`.
- `EngineeredItemLinkRule` - how leaves are found, as data (root rows -> items; joins by field / JSON path).
- `custom/item_view.py` - `build_items`, `item_tree`, `facet`, `coverage`; analyses `eit-build-items`,
  `eit-item-tree`.

Plan: suite `AI-Notes/plans/ENGINEERED_ITEM_PLAN.md`.

## Tests of a product

Dustin, 2026-12-30: structural and performance tests are tracked for one particular product, by the metric they are about, and whether they measure a value or check a threshold.

- `EngineeredItemMetric`: what about the product, its unit, the limit it must keep (`least`, `most`) and who says so, and what a model predicts.
- `EngineeredItemTest`: `purpose` = `measure` or `threshold`; on the whole, a joint, a part or only a `sample` of the material; the steps, pieces, tools, dangers, and what it waits for.
- `EngineeredItemTestReading`: one figure from one piece of one built example. Never edited; a wrong one is followed by one that names it in `corrects`.
- `eit-product-tests`, `eit-test-card`: how each metric stands and one test ready to do. Verdicts are worked out, never typed; a prediction never counts as a test; a sample does not prove the product.
