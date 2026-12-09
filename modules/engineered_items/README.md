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
