"""
@module tolerancing.custom.iso286_data

The published numbers of the ISO system of limits and fits, as restated FACTS (micrometres), each table cited to the
free IS 919-1:1993 (identical to ISO 286-1:1988; TolSource 'tolsrc:is-919-1-1993'). IS 919-1 Annex A says the
tabulated values are definitive and the formulae only explain them, so these tables are what the checks use; the
formulae (iso286.it_formula / shaft_formula) are checked against them in the selftest.

A size step is 'above lower, up to and including upper' (IS 919-1 Table 4); a step is named by its upper edge.
Metric only: sizes in mm, deviations in micrometres.
"""
from tolerancing.custom import tol_tables as _T


def __getattr__(name):
    """every table of this standard is a TolStandardTable row with its entries (toltab:iso286:<NAME>), read through
    tol_tables: this module holds no number"""
    if name.isupper():
        return _T.constant('iso286', name)
    raise AttributeError(name)
