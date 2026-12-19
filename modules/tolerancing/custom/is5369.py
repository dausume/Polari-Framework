"""
@module tolerancing.custom.is5369

Plain washer tolerances by IS 5369:1975 (General requirements for plain washers and lock washers; TolSource
tolsrc:is-5369-1975), precision grade, Tables 1-2, restated as numbers (mm; tolerance zones by ISO 286 letters).
IS 2016:1967 Amendment 4 points its washers' d, D and thickness tolerances here.

mech's washers are ISO 7089 / ISO 7093-1 (product grade A); their own tolerance reference (ISO 4759-3) is not in
the free set. IS 5369 precision grade is used as the free stand-in for grade A and every answer says so (a
substitute, never presented as the ISO product standard).

  washer(d1, d2, h, grade='precision')   hole d1, outside d2 and thickness limits
"""
from tolerancing.custom import iso286

from tolerancing.custom import tol_tables as T

ZONES = 'toltab:is5369:zones'           #: Table 1: hole and outside diameter -> ISO 286 zone, by diameter
THICKNESS = 'toltab:is5369:thickness'   #: Table 2: +/- s, parallelism, flatness, by thickness


def washer(d1, d2=None, h=None, grade='precision'):
    if grade != 'precision':
        return dict(ok=False, verdict='refused', why='only the precision grade (Tables 1-2) is restated')
    head = T.table(ZONES) or {}
    out = dict(ok=True, grade=grade, basis='IS 5369:1975 Tables 1-2 (precision washers)', source=head.get('source', ''),
               units='mm')
    z = (T.band(ZONES, 'd1', float(d1)) or {}).get('zone')
    if z is None:
        return dict(ok=False, verdict='refused', why='hole %r mm outside Table 1' % d1)
    lim = iso286.limits(float(d1), z)
    out['d1'] = dict(zone=z, min_mm=round(lim['min_mm'], 6), max_mm=round(lim['max_mm'], 6))
    if d2:
        z2 = (T.band(ZONES, 'd2', float(d2)) or {}).get('zone')
        if z2:
            l2 = iso286.limits(float(d2), z2)
            out['d2'] = dict(zone=z2, min_mm=round(l2['min_mm'], 6), max_mm=round(l2['max_mm'], 6))
    if h:
        t = T.band(THICKNESS, 'h', float(h))
        if t:
            out['h'] = dict(plus_minus_mm=t['plus_minus'], min_mm=round(float(h) - t['plus_minus'], 6),
                            max_mm=round(float(h) + t['plus_minus'], 6), parallelism_mm=t['parallelism'],
                            flatness_mm=t['flatness'])
    return out
