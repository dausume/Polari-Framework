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

from tolerancing.custom import tol_tables as T

TABLE = 'toltab:is2015:tnut'                 #: slot size -> the sizes and deviations Table 1 prints
FAMILY_TABLE = 'toltab:is2015:family-columns'  #: family -> which Table 1 column each of its dims keys is


def family_keys(family):
    """the dims keys of `family` that IS 2015 Table 1 gives a tolerance for (empty: none entered)"""
    return tuple(((T.value(FAMILY_TABLE, family) or {}).get('dims') or {}))


def limit(family, key, nominal, slot):
    """estimated limits of one T-nut dimension -> dict(ok, min_mm, max_mm, basis, based_on) or ok False + why"""
    head = T.table(TABLE) or {}
    TITLE, SOURCE = head.get('standard', 'IS 2015'), head.get('source', '')
    fam = T.value(FAMILY_TABLE, family) or {}
    col = (fam.get('dims') or {}).get(key)
    if col is None:
        return dict(ok=False, verdict='unknown', why='%r of family %r is given no tolerance by %s' % (key, family, TITLE))
    try:
        row = T.value(TABLE, '%g' % float(slot))
    except (TypeError, ValueError):
        row = None
    if row is None:
        return dict(ok=False, verdict='unknown', why='slot size %r mm is not a row entered from %s Table 1' % (slot, TITLE))
    name = col['column']
    printed = slot if col.get('nominal') is None else row[col['nominal']]
    if float(nominal) != float(printed):
        return dict(ok=False, verdict='unknown',
                    why='%s Table 1 prints %s = %g mm for a %g mm slot and this row draws %g mm: a tolerance is not '
                        'moved onto a different size' % (TITLE, name, printed, slot, nominal))
    up, lo = row[name + '_upper'], row[name + '_lower']
    where = 'Table 1, T-slot size %g mm, dimension %s %g mm: %+g / %+g mm' % (slot, name, printed, up, lo)
    b = based_on(TITLE, where, SOURCE, ('the drawn size equals the size Table 1 prints for this slot',),
                 tuple(fam.get('why_estimate') or ()), fam.get('replace_with', ''))
    return dict(ok=True, verdict='estimate', tolerance_class='%+g / %+g' % (up, lo), min_mm=round(nominal + lo, 6),
                max_mm=round(nominal + up, 6), basis=b['statement'], based_on=b)
