"""
@module tolerancing.custom.is6477

arc gdt-15: an ESTIMATE of what an extruded aluminium hollow section may stray by, from IS 6477:1983 "Dimensions for
wrought aluminium and aluminium alloys, extruded hollow sections", Tables 1 and 2, read from the page.

Why only an estimate:
  - mech's T-slot extrusion family names no standard, and makers quote European ones (not held, not open);
  - IS 6477 is an Indian national standard, not identical with any ISO standard;
  - its clause 3.1.1 says the tolerances are for 'the average shape' and that wider ones may be needed for some.
So a result here has verdict 'estimate', never 'passes', and a part is not paired by it.

Clause 3.1.6 limits where the tables apply at all: the wall must be at least 1.5 mm, and at least 1/24 of the overall
width for heat-treatable alloys (1/32 for the others). The alloy is not held, so the stricter 1/24 is used. Outside
that, the answer is unknown - no number.

Entered: Table 1 (overall dimensions) whole; Table 2 (mean wall thickness) for walls over 1 to 6 mm and overall
dimensions over 10 to 100 mm. Not entered: length, straightness, flatness, twist, angle (Tables 3 to 7). Slot
openings and depths are not covered by this standard at all.
"""
from tolerancing.custom import tol_tables as _T


def __getattr__(name):
    """every table of this standard is a TolStandardTable row with its entries (toltab:is6477:<NAME>), read through
    tol_tables: this module holds no number"""
    if name.isupper():
        return _T.constant('is6477', name)
    raise AttributeError(name)

import math

from tolerancing.custom.estimate_basis import based_on

CITE = 'IS 6477:1983'
SOURCE = 'tolsrc:is-6477-1983'

TITLE = 'IS 6477:1983, Dimensions for wrought aluminium and aluminium alloys, extruded hollow sections'
WHY_ESTIMATE = ('the part names no standard, and its makers quote European ones that are not held',
                'IS 6477 is an Indian national standard, not identical with an ISO standard',
                'its clause 3.1.1 says the tolerances are for the average shape and wider ones may be needed')
REPLACE_WITH = "the maker's stated tolerance for this profile, or a measurement of bought stock"
_ALLOY = 'a heat-treatable alloy (the alloy is not held), so clause 3.1.6 needs a wall of 1/24 of the overall width'


def _basis(where, extra=()):
    return based_on(TITLE, where, SOURCE, (_ALLOY,) + tuple(extra), WHY_ESTIMATE, REPLACE_WITH)


def _unknown(why):
    return dict(ok=False, verdict='unknown', why=why)


def applies(wall, width, height):
    """clause 3.1.6 -> (True, '') or (False, why)"""
    MIN_WALL_MM, WALL_WIDTH_RATIO = _T.constant('is6477', 'MIN_WALL_MM'), _T.constant('is6477', 'WALL_WIDTH_RATIO')
    if not (wall and width and height):
        return False, 'the section wall or its overall width / height is not read'
    need = max(MIN_WALL_MM, WALL_WIDTH_RATIO * max(width, height))
    if wall < need:
        return False, ('%s clause 3.1.6: its tolerances apply only where the wall is at least 1.5 mm and 1/24 of the '
                       'overall width; this section has a %g mm wall and needs %.2f mm' % (CITE, wall, need))
    return True, ''


def overall(nominal, wall, width, height):
    """+/- on an overall dimension (Table 1). The centre value is used: it is the wider one and includes concavity
    and convexity (clause 3.1.7); the corner value is reported beside it."""
    OVERALL = _T.constant('is6477', 'OVERALL')
    ok, why = applies(wall, width, height)
    if not ok:
        return _unknown(why)
    row = next((r for r in OVERALL if r[0] < nominal <= r[1]), None)
    if row is None:
        return _unknown('%g mm is outside Table 1 of %s (over 10 to 250 mm)' % (nominal, CITE))
    t = row[3]
    return dict(ok=True, verdict='estimate', plus_minus_mm=t, at_corners_mm=row[2], min_mm=round(nominal - t, 6),
                max_mm=round(nominal + t, 6), source=SOURCE,
                based_on=_basis('Table 1 (tolerances on overall dimensions), over %g up to and including %g mm, the '
                                'value measured at the centres of the section' % (row[0], row[1]),
                                ('the centre value is used, the wider of the two (it includes concavity and '
                                 'convexity, clause 3.1.7)',)),
                basis='ESTIMATE: %s Table 1, over %g to %g mm: +/- %g at the centres of the section (+/- %g at the '
                      'corners). An Indian national standard for the average hollow shape; the part names no standard'
                      % (CITE, row[0], row[1], t, row[2]))


def wall_thickness(nominal, width, height):
    """+/- on the mean wall thickness (Table 2), by the circumscribing circle of the section."""
    WALL, WALL_COLS = _T.constant('is6477', 'WALL'), _T.constant('is6477', 'WALL_COLS')
    ok, why = applies(nominal, width, height)
    if not ok:
        return _unknown(why)
    ccd = math.hypot(width, height)
    row = next((r for r in WALL if r[0] < nominal <= r[1]), None)
    col = next((i for i, c in enumerate(WALL_COLS) if c[0] < ccd <= c[1]), None)
    t = row[2][col] if row is not None and col is not None else None
    if t is None:
        return _unknown('a %g mm wall on a %.1f mm circumscribing circle is outside the entered part of Table 2 of %s'
                        % (nominal, ccd, CITE))
    return dict(ok=True, verdict='estimate', plus_minus_mm=t, min_mm=round(nominal - t, 6),
                max_mm=round(nominal + t, 6), source=SOURCE,
                based_on=_basis('Table 2 (tolerances on mean wall thickness), wall over %g up to and including %g mm, '
                                'overall dimension or circumscribing circle over %g up to and including %g mm'
                                % (row[0], row[1], WALL_COLS[col][0], WALL_COLS[col][1]),
                                ('the circumscribing circle is the diagonal of the W x H rectangle (%.1f mm)' % ccd,
                                 'the drawn wall is taken as the mean wall thickness')),
                basis='ESTIMATE: %s Table 2, mean wall over %g to %g mm, circumscribing circle %.1f mm (over %g to '
                      '%g): +/- %g. An Indian national standard for the average hollow shape; the part names no '
                      'standard' % (CITE, row[0], row[1], ccd, WALL_COLS[col][0], WALL_COLS[col][1], t))


