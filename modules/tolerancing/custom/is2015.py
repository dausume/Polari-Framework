"""
@module tolerancing.custom.is2015

arc gdt-17: an ESTIMATE of what a machine-tool T-nut may stray by, from IS 2015:1977 "Specification for T-nuts"
(first revision, with Amendment No. 1), Table 1, read from the page.

Why only an estimate:
  - mech's T-nut family names DIN 508, which is not held and not open;
  - IS 2015 is an Indian national standard for the same kind of part (T-nuts for the T-slots of IS 2013), not a copy
    of DIN 508 and not identical with an ISO standard.
So a result here has verdict 'estimate', never 'passes', and a part is not paired by it.

A tolerance is given only where the drawn size equals the size Table 1 prints for that slot: a tolerance band is not
moved onto a different nominal. Entered: slots 5 to 22 mm (width a, width across s, head height k). Not entered:
slots 28 mm and above, the chamfer n and the height h (Table 1 gives them no tolerance), the symmetry z.
"""
from tolerancing.custom.estimate_basis import based_on

SOURCE = 'tolsrc:is-2015-1977'
TITLE = 'IS 2015:1977, Specification for T-nuts (first revision)'
WHY_ESTIMATE = ('the part family names DIN 508, which is not held',
                'IS 2015 is an Indian national standard for the same kind of part, not a copy of DIN 508 and not '
                'identical with an ISO standard')
REPLACE_WITH = "the tolerance of the standard the part is bought to, the maker's stated tolerance, or a measurement"
#: Table 1: slot size -> (a upper, a lower, s, s upper, s lower, k, k upper, k lower); a is the slot size itself.
#: The table's footnote: the tolerance on a corresponds to a13, rounded to the nearest decimal place.
TABLE = {
    5: (-0.3, -0.5, 9, 0, -0.5, 2.5, 0, -0.3), 6: (-0.3, -0.5, 10, 0, -0.5, 4, 0, -0.5),
    8: (-0.3, -0.5, 13, 0, -0.5, 6, 0, -0.5), 10: (-0.3, -0.5, 15, 0, -0.5, 6, 0, -0.5),
    12: (-0.3, -0.6, 18, 0, -0.5, 7, 0, -0.5), 14: (-0.3, -0.6, 22, 0, -0.5, 8, 0, -0.5),
    18: (-0.3, -0.6, 28, 0, -0.5, 10, 0, -0.5), 22: (-0.3, -0.6, 35, 0, -0.5, 14, 0, -0.5),
}
#: family -> {its dims key: (the Table 1 column it is, index of that column's nominal or None for a)}
FAMILIES = {'din508': {'slot_a': ('a', None, 0), 'e': ('s', 2, 3), 'k': ('k', 5, 6)}}


def limit(family, key, nominal, slot):
    """estimated limits of one T-nut dimension -> dict(ok, min_mm, max_mm, basis, based_on) or ok False + why"""
    col = FAMILIES.get(family, {}).get(key)
    if col is None:
        return dict(ok=False, verdict='unknown', why='%r of family %r is given no tolerance by %s' % (key, family, TITLE))
    row = TABLE.get(slot)
    if row is None:
        return dict(ok=False, verdict='unknown', why='slot size %r mm is not a row entered from %s Table 1' % (slot, TITLE))
    name, i_nom, i_up = col
    printed = slot if i_nom is None else row[i_nom]
    if float(nominal) != float(printed):
        return dict(ok=False, verdict='unknown',
                    why='%s Table 1 prints %s = %g mm for a %g mm slot and this row draws %g mm: a tolerance is not '
                        'moved onto a different size' % (TITLE, name, printed, slot, nominal))
    up, lo = row[i_up], row[i_up + 1]
    where = 'Table 1, T-slot size %g mm, dimension %s %g mm: %+g / %+g mm' % (slot, name, printed, up, lo)
    b = based_on(TITLE, where, SOURCE, ('the drawn size equals the size Table 1 prints for this slot',),
                 WHY_ESTIMATE, REPLACE_WITH)
    return dict(ok=True, verdict='estimate', tolerance_class='%+g / %+g' % (up, lo), min_mm=round(nominal + lo, 6),
                max_mm=round(nominal + up, 6), basis=b['statement'], based_on=b)
