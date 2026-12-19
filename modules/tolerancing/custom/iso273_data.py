"""
@module tolerancing.custom.iso273_data

Clearance holes for bolts and screws: the table of IS 1821:1987 (identical to ISO 273:1979), read off the free copy
(TolSource tolsrc:is-1821-1987, clause 2, p.3) and restated as numbers. Thread diameter d and hole d_h in millimetres.

The standard gives three series and, "for information only, for use where it is desirable to specify tolerances",
one tolerance field per series (fine H12, medium H13, coarse H14). Those fields are informative: a hole is held to
one only when its drawing or a tolerancing row says so.
"""
from tolerancing.custom import tol_tables as _T


def __getattr__(name):
    """every table of this standard is a TolStandardTable row with its entries (toltab:iso273:<NAME>), read through
    tol_tables: this module holds no number"""
    if name.isupper():
        return _T.constant('iso273', name)
    raise AttributeError(name)
