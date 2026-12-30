# Ornament (arc orn)

A small catalogue of open ornaments for themed shelves, and engravings of our own parts (Dustin, 2026-12-30).

- **Origins first.** Every pattern names its `OrnamentSource`: the old work or natural fact, maker, date, holder, page, licence and the licence's own words. Without an
  open licence and a page that was read, the pattern is refused.
- **Drawings are ours**, made from circles, polygons, spirals and waves (`custom/motifs.py`) after the source. Drawn on request, never kept.
- **The catalogue** (`ornament_catalogue.json`): 56 ornaments in 20 themes, each after a source read on its holder's page. Five are pictures: small line images
  (`pictures/`) made from the source's own open image, refused if changed, and never smoothed or thickened: too small for the tool, the answer says which size would do. Two follow share-alike sources and say so. `care` says what to mind.
- **Parts on request.** `orn-part-grey` / `orn-part-svg` take any generator that answers with a solid (screw, nut, bit, a jig's piece) and turn it into an engraving: from
  the side, along its axis, at a slant, or cut open. No library of part pictures. Several views, or several parts, side by side: `view="side, above, cut"`, `also=[...]`, at one scale
  unless `same_scale=no`.
- **Only for drawers of parts**: exact figures by default; `[from, to]` is a range (the dimensions' names on the drawing, their ranges beside it); a list of names is a set (one typical part and what is in it).
  Names, not letters (Thread Length, Pitch, Wrench Size); inches first, then mm, where a part is sold in inches.
  Every figure is compared with the solid first. Casual shelves take themes, never these (Dustin, 2026-12-30).
- **Putting it on a part** is `mathshapes.custom.surface_relief` (isle): depth, places to keep free, printing direction, and the notice of credits.

Rows: `OrnamentLicence`, `OrnamentSource`, `OrnamentTheme`, `OrnamentPattern`. Analyses: `orn-catalogue`, `orn-design-grey`, `orn-design-svg`, `orn-theme-shelf`, `orn-part-grey`,
`orn-part-svg` (run as `orn-run-*`).
