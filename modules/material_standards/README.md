# material_standards (arc msd)

Standards and regulations that limit which materials may be used where, kept as rows so part design can check against
them (Dustin 2026-12-10: "a materials use standards dedicated module ... something we interrelate when designing our
parts. We will need cited years for when the standards came from and a source for those standards").

- `MaterialUseStandard`: the document (NSF/ANSI 51, 21 CFR 177.2470, ISO 21469, ASTM A276 ...).
- `MaterialUseStandardEdition`: one dated edition. It holds the year, its status on the date checked, the source URL
  that states them, and how much of that edition was read.
- `MaterialUseContext`: where a material sits (food zone, splash zone, non-food zone, incidental food contact, sealed
  enclosure). A context implies broader ones, so a food zone is also food contact.
- `MaterialUseRequirement`: one checkable demand of an edition in a context: an element minimum, a property or use
  limit, a declaration, a list, a process step or a wording judgement. Its wording comes from the edition that was
  read; `confirm_in_ref` names the current edition to confirm it against.
- `MaterialUseEvidence`: a supplier declaration, test report or registration that satisfies a declaration requirement.
- `MaterialUseAssignment`: a part (any row) + its material + context + use conditions. This is the link to part design.
- `custom/standards_check.py`: read-only analyses `msd-check-material`, `msd-candidates` and `msd-check-assignment`
  (solutions `msd-run-*`). Verdicts are derived, never stored.

Composition limits read the `massFraction` values on core materials, with the direction set to the element symbol
(materialsScience vocabulary, section `composition`).

NOT LEGAL ADVICE: "meets" means the seeded rows agree, not that a part is certified. "no-requirements" is not permission.

Plan: suite `AI-Notes/plans/MATERIAL_USE_STANDARDS_PLAN.md`.
