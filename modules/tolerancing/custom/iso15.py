"""
@module tolerancing.custom.iso15

Radial bearing boundary dimensions: the bore / outside diameter pairs of IS 5669:1987 (identical with ISO 15-1981)
Tables 1-4 and 6-8 (diameter series 7, 8, 9, 0, 2, 3, 4), read off the free copy (TolSource tolsrc:is-5669-1987)
up to a 130 mm bore (series 7 ends at 10 mm in its table). Series 1 (Table 5) starts at large bores and is not
restated. Millimetres.

  diameter_series(d, D)   -> '7' | '8' | '9' | '0' | '2' | '3' | '4', or '' when (d, D) is not an ISO 15 pair
                             (e.g. the 5 x 9 miniature MR95) - its V_dp then stays unknown, never guessed
"""
from tolerancing.custom import tol_tables as _T


def __getattr__(name):
    """every table of this standard is a TolStandardTable row with its entries (toltab:iso15:<NAME>), read through
    tol_tables: this module holds no number"""
    if name.isupper():
        return _T.constant('iso15', name)
    raise AttributeError(name)


SOURCE = 'tolsrc:is-5669-1987'
CITE = 'IS 5669:1987 (= ISO 15-1981) Tables 1-4, 6-8 (pp.3-15)'


def diameter_series(d, D):
    """the ISO 15 diameter series whose table pairs bore d with outside diameter D; '' when none does."""
    ORDER, SERIES = _T.constant('iso15', 'ORDER'), _T.constant('iso15', 'SERIES')
    try:
        d, D = float(d), float(D)
    except (TypeError, ValueError):
        return ''
    for s in ORDER:
        hit = next((v for k, v in SERIES[s].items() if abs(k - d) < 1e-9), None)
        if hit is not None and abs(hit - D) < 1e-9:
            return s
    return ''
