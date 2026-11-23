# CX-035 inner-bracket source audit

Update: the catalogue correction and source-derived native body are now integrated
into mfx-1. The mismatch below describes the original implementation. The legacy
cap-screw/T-nut layout still fails four fastening-mode checks; see COMPARE.json.

Source: NopSCADlib commit `00ec2898c0a2cdebd446f0175671b633d5ae7d5f`.
The four geometry files are preserved under `custom/upstream/nopscadlib-00ec289/vitamins`,
with SHA256, source URLs and GPL-3.0-or-later licensing in the adjacent SOURCE.json
and COPYING. This is source inspection, not an executed OpenSCAD comparison.

`extrusion_brackets.scad` selects E20 dimensions [26,25,4.7], M4 sliding-nut
geometry, E2020t and screw offsets [7,6]. E40 selects [38,31,8.5], M6 sliding-nut
geometry, E4040t and offsets [13,10]. Those tuple values are correctly imported.

`extrusion_bracket.scad`, `extrusion_inner_corner_bracket`, constructs two
`extrusionSlidingNut` legs and two connecting blocks. The bottom and top leg
lengths are size.y−4 and size.x−10, respectively. Their cross sections come from
the nut tuple; the legs are rotated into perpendicular planes. `nut.scad`
defines the stepped/chamfered T cross sections. This is not the flat coplanar
L footprint currently constructed by `freecad/mfx1.py`.

The bracket source chooses `find_screw(hs_grub, nut_size(tnut))`. Its holes use
`screw_pilot_hole`, defined in `screw.scad` as the tap radius for machine screws.
The bracket's nut tuple supplies leg geometry; it does not add a separate T-nut
at each hole. The catalogue family note claiming a screw plus T-nut per leg and
its clearance-hole template therefore do not describe this upstream part.

The importer also uses screw_offset_a for both feature origins even though the
two source offsets differ. Merely replacing the second scalar with offset_b
would not correct the frames: source offsets are measured from leg ends, and
the source applies rotations and translations. Native and catalogue feature
frames must be derived together from those transforms.

Current mfx-1's 4.5-mm clearance holes are an added 0.5-mm knob. The M4/M5
negative test proves collision in that approximate local control only; it is
not validation of the upstream bracket's threaded holes. The eleven-instance
fixture BOM remains a match to its Polari rows, not to an upstream bracket
assembly. Existing source rows and fixtures require coordinated correction;
these findings do not silently change their identity or claim acceptance.

Next implementation: reproduce the source leg cross sections and transforms in
native features, derive matching row frames through catalog_import.py, distinguish
threaded holes from clearance bores, and update fixture fasteners/placements and
negative controls. Preserve a separate clearance control if needed by the handoff.
Desk hardware must use the corrected part rather than multiply the current proxy.
