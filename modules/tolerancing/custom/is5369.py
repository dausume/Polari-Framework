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

SOURCE = 'tolsrc:is-5369-1975'
CITE = 'IS 5369:1975 Tables 1-2 (precision washers)'

#: Table 1 (precision): reference dimension (over, up to) -> (d1 zone, d2 zone); '-' rows are not given
D1_ZONES = ((0, 10, 'H13'), (10, 180, 'H14'))
D2_ZONES = ((0, 50, 'h14'), (50, 250, 'h15'))
#: Table 2 (precision): thickness (over, up to) -> +/- s, parallelism t, flatness e
THICKNESS = ((0, 1, 0.1, 0.05, 0.1), (1, 2.5, 0.2, 0.1, 0.2), (2.5, 4, 0.3, 0.15, 0.3), (4, 6, 0.6, 0.2, 0.4),
             (6, 10, 1, 0.3, 0.6), (10, 18, 1.2, 0.4, 1))


def _zone(table, x):
    return next((z for lo, hi, z in table if lo < x <= hi), None)


def washer(d1, d2=None, h=None, grade='precision'):
    if grade != 'precision':
        return dict(ok=False, verdict='refused', why='only the precision grade (Tables 1-2) is restated')
    out = dict(ok=True, grade=grade, basis=CITE, source=SOURCE, units='mm')
    z = _zone(D1_ZONES, float(d1))
    if z is None:
        return dict(ok=False, verdict='refused', why='hole %r mm outside Table 1' % d1)
    lim = iso286.limits(float(d1), z)
    out['d1'] = dict(zone=z, min_mm=round(lim['min_mm'], 6), max_mm=round(lim['max_mm'], 6))
    if d2:
        z2 = _zone(D2_ZONES, float(d2))
        if z2:
            l2 = iso286.limits(float(d2), z2)
            out['d2'] = dict(zone=z2, min_mm=round(l2['min_mm'], 6), max_mm=round(l2['max_mm'], 6))
    if h:
        t = next((r for r in THICKNESS if r[0] < float(h) <= r[1]), None)
        if t:
            out['h'] = dict(plus_minus_mm=t[2], min_mm=round(float(h) - t[2], 6), max_mm=round(float(h) + t[2], 6),
                            parallelism_mm=t[3], flatness_mm=t[4])
    return out
