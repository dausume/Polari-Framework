"""
@module tolerancing.custom.iso2903_data

ISO metric trapezoidal screw threads (Tr), tolerances: IS 7008-4:1999 (identical with ISO 2903:1993) Tables 1-10,
read off the free copy (TolSource tolsrc:is-7008-4-1999); crest clearance a_c from IS 7008-1:1999 (identical with
ISO 2901:1993) Table 2 (TolSource tolsrc:is-7008-1-1999). Deviations and tolerances in micrometres, sizes in mm.
Pitch-dependent tables cover every pitch 1.5 .. 44; diameter-dependent tables (5, 6, 7, 2) are restated for
5.6 < d <= 45 mm (Tr8 .. Tr44), the hobby lead screw range; larger diameters are refused, not guessed.
"""
from tolerancing.custom import tol_tables as _T


def __getattr__(name):
    """every table of this standard is a TolStandardTable row with its entries (toltab:iso2903:<NAME>), read through
    tol_tables: this module holds no number"""
    if name.isupper():
        return _T.constant('iso2903', name)
    raise AttributeError(name)
