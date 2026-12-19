"""
@module tolerancing.custom.iso492_data

Radial rolling bearings, tolerances: the Normal and class 6 tables of IS 5692:1988 ("in full conformity with
ISO 492-1986"), read off the free copy (TolSource tolsrc:is-5692-1988, clause 4.1.1 Tables 1-2 p.3-4 and 4.1.2
Tables 3-4 p.5) and restated as numbers. Diameters in millimetres, every tolerance in micrometres. None = the table
prints a dash (no value established; never guessed). Classes 5, 4 and 2, tapered bores and tapered roller bearings
(out of the standard's scope, clause 1.3) are not restated.

The first row of each table includes its lower diameter (the * of the tables); every other row is over / including.
The high deviation of the mean bore (delta_dmp), mean outside diameter (delta_Dmp) and ring width is 0 in every row.
"""
from tolerancing.custom import tol_tables as _T


def __getattr__(name):
    """every table of this standard is a TolStandardTable row with its entries (toltab:iso492:<NAME>), read through
    tol_tables: this module holds no number"""
    if name.isupper():
        return _T.constant('iso492', name)
    raise AttributeError(name)
