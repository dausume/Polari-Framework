"""
@module tolerancing.custom.iso2768_data

General tolerances (features without an individual tolerance): IS 2102-1:1993 (= ISO 2768-1:1989) Tables 1-3 and
IS 2102-2:1993 (= ISO 2768-2:1989) Tables 1-4, read off the free copies (TolSource tolsrc:is-2102-1-1993 /
tolsrc:is-2102-2-1993) and restated as numbers. Millimetres; angles in minutes of arc. None = the table prints a
dash. They apply only when a drawing or specification refers to ISO 2768 (IS 2102-1 clause 2): here, a
TolGeneralTolerance row that declares the class.
"""
from tolerancing.custom import tol_tables as _T


def __getattr__(name):
    """every table of this standard is a TolStandardTable row with its entries (toltab:iso2768:<NAME>), read through
    tol_tables: this module holds no number"""
    if name.isupper():
        return _T.constant('iso2768', name)
    raise AttributeError(name)
