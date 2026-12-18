"""
@module tolerancing.tolerancing_gdt9_seed

arc gdt, gdt-9: definitions paired with their GD&T (Dustin 2026-12-18). Rows only; the checks are in
custom/tol_pairing_checks.

- General tolerances for the parts WE print: the Gridfinity bins, baseplates and lids are Polari-made FDM prints of
  the cited Gridfinity constants, so each holds what the print process holds. This is our own declaration (basis
  'declared'): the cited source gives nominal constants; no tolerance from it is held here.
- The inner bracket as the datum pattern: its two legs are the datums, and its two threaded holes carry a position
  frame to the leg each sits in. No zone is stated: no drawing or source for one is held, and a zone is never
  derived from a general tolerance. The frames therefore check 'unknown' until a zone is declared or cited.
Bought parts (extrusions, brackets, T-nuts) get no general tolerance row: none is cited.
"""
PROV9 = 'gdt-9'
_P = dict(is_prior=True, provenance_id=PROV9)


def _printed(family, what):
    return dict(name='polari:%s:print' % family, display_name='%s hold what the FDM print holds' % what,
                scope='family', scope_ref=family, iso2768='', capability_ref='process:fdm-print',
                source_ref='mech family standard "Gridfinity (gridfinity-rebuilt-openscad 910e22d, MIT)"; Polari '
                           'decision gdt-9: these parts are FDM printed',
                basis='declared',
                notes='Our declaration for a part we print: every drawn dimension without its own tolerance is held '
                      'to the cited FDM capability (mech ManufacturingLimit dimensional_tol_mm, high end). The '
                      'Gridfinity constants are nominal; no tolerance is taken from that source. A resin or moulded '
                      'part would declare its own row.', **_P)


SEED_GDT9_GENERAL = [_printed('gridfinity-bin', 'Gridfinity bins'),
                     _printed('gridfinity-baseplate', 'Gridfinity baseplates'),
                     _printed('gridfinity-lid', 'Gridfinity lids')]

_B = 'bracket-inner-20'
_NOTE = 'datum pattern for a two-leg bracket (gdt-9); a bought part: no drawing held'
SEED_GDT9_DATUMS = [
    dict(name='%s:datum-A' % _B, display_name='A - the median plane of leg 0 (the leg that rides the first slot)',
         letter='A', part_ref=_B, feature_ref='%s:leg:0' % _B, datum_kind='median-plane', notes=_NOTE, **_P),
    dict(name='%s:datum-B' % _B, display_name='B - the median plane of leg 1 (the leg that rides the second slot)',
         letter='B', part_ref=_B, feature_ref='%s:leg:1' % _B, datum_kind='median-plane', notes=_NOTE, **_P),
]
SEED_GDT9_FRAMES = [
    dict(name='%s:hole-%d-position' % (_B, i), display_name='hole %d: position to %s (zone not stated)' % (i, d),
         feature_ref='%s:hole:%d' % (_B, i), characteristic='position', zone_mm='', zone_shape='diameter',
         material_modifier='', datum_refs_json='["%s:datum-%s"]' % (_B, d), size_ref='', source_ref='',
         notes='the grub-screw thread must sit on the leg it clamps; the zone is not stated anywhere held, so this '
               'frame is unknown until a drawing or a design decision gives one', **_P)
    for i, d in ((0, 'A'), (1, 'B'))]
