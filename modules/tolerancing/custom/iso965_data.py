"""
@module tolerancing.custom.iso965_data

ISO general purpose metric screw threads (M), tolerances: the published tables of IS 14962-1:2001 (identical to
ISO 965-1:1998), read off the free copy (TolSource tolsrc:is-14962-1-2001) and restated as numbers. All deviations
and tolerances in micrometres, sizes and pitches in millimetres. None = the table prints a dash (no value: the class
does not exist at that pitch / size, and is refused, never guessed).

Basic dimensions from the basic profile, IS 4218-1:2001 (= ISO 68-1:1998) Table 1 / IS 4218-3:1999 (= ISO 724:1993):
D2 = d2 = d - 0.649519 P,  D1 = d1 = d - 1.082532 P,  d3 = d - 1.226869 P.
Coarse pitches (ISO 261 series; the pitch may be omitted, IS 14962-1 clause 5.2): derived from IS 14962-2:2001
(= ISO 965-2:1998) Table 1, where D1 min = D - 1.082532 P for every coarse thread M1..M64 (checked in the selftest).
"""
from tolerancing.custom import tol_tables as _T


def __getattr__(name):
    """every table of this standard is a TolStandardTable row with its entries (toltab:iso965:<NAME>), read through
    tol_tables: this module holds no number"""
    if name.isupper():
        return _T.constant('iso965', name)
    raise AttributeError(name)
