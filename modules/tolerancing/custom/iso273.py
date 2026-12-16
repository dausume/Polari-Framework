"""
@module tolerancing.custom.iso273

Clearance holes for bolts and screws by IS 1821:1987 (= ISO 273:1979). Metric only, sizes in mm.

  hole(d, series)            the d_h of a series, and its limits under the series' tolerance field (H12 / H13 / H14,
                             which the standard gives for information only - the answer says so)
  classify(d, hole_mm)       where a drawn hole sits against the three series
  bolt_clearance(thread, hole_mm | series)
                             the room a bolt has: hole against the bolt's major diameter limits (IS 14962-1, the
                             bolt's class or the medium 6g / 6h the standard means when none is written)

A hole that is not drawn to a series has no tolerance here: its clearance is stated at the drawn size, and says so.
"""
import re

from tolerancing.custom import iso286, iso965
from tolerancing.custom import iso273_data as T

_D = re.compile(r'^M(\d+(?:\.\d+)?)')


def _d(thread_or_d):
    if isinstance(thread_or_d, (int, float)):
        return float(thread_or_d)
    m = _D.match(str(thread_or_d or '').strip())
    if m:
        return float(m.group(1))
    try:
        return float(thread_or_d)
    except (TypeError, ValueError):
        return None


def row(d):
    """(fine, medium, coarse) for thread diameter d, or None (the table has no such d)."""
    if d is None:
        return None
    return next((v for k, v in T.CLEARANCE.items() if abs(k - d) < 1e-9), None)


def hole(thread_or_d, series='medium'):
    d = _d(thread_or_d)
    r = row(d)
    if r is None:
        return dict(ok=False, verdict='refused', why='IS 1821 / ISO 273 has no clearance hole for d = %r mm' % thread_or_d)
    if series not in T.SERIES:
        return dict(ok=False, verdict='refused', why='series must be fine, medium or coarse (got %r)' % series)
    dh = r[T.SERIES.index(series)]
    cls = T.TOLERANCE_FIELD[series]
    lim = iso286.limits(dh, cls)
    return dict(ok=True, d=d, series=series, d_h_mm=dh, series_mm=dict(zip(T.SERIES, r)), tolerance_class=cls,
                min_mm=lim['min_mm'], max_mm=lim['max_mm'], informative=True,
                basis='%s; tolerance field %s given by the standard for information only (%s)'
                      % (T.CITE, cls, lim['basis']), source=T.SOURCE)


def classify(thread_or_d, hole_mm):
    """-> {ok, d, hole_mm, series (exact match or ''), position: below-fine | fine..coarse | between | above-coarse}."""
    d, h = _d(thread_or_d), hole_mm
    r = row(d)
    if r is None:
        return dict(ok=False, verdict='refused', why='IS 1821 / ISO 273 has no clearance hole for d = %r mm' % thread_or_d)
    if h is None or h <= 0:
        return dict(ok=False, verdict='unknown', why='no drawn hole diameter')
    fine, medium, coarse = r
    exact = next((s for s, v in zip(T.SERIES, r) if abs(v - h) < 1e-9), '')
    if exact:
        pos = exact
    elif h < fine:
        pos = 'below-fine'
    elif h > coarse:
        pos = 'above-coarse'
    else:
        lo = max(s for s, v in zip(range(3), r) if v < h)
        pos = 'between-%s-%s' % (T.SERIES[lo], T.SERIES[lo + 1])
    return dict(ok=True, d=d, hole_mm=h, series=exact, position=pos, series_mm=dict(zip(T.SERIES, r)),
                basis=T.CITE, source=T.SOURCE)


def bolt_clearance(thread, hole_mm=None, series=''):
    """diametral room between the hole and the bolt's major diameter. A series gives the hole's informative limits;
    a bare drawn hole_mm is taken at its drawn size (no tolerance stated)."""
    th = iso965.limits(thread if str(thread).startswith('M') else 'M%g' % _d(thread), False)
    if not th['ok']:
        return dict(ok=False, verdict=th.get('verdict', 'refused'), why=th.get('why', ''))
    if series:
        h = hole(th['d'], series)
        if not h['ok']:
            return h
        hmin, hmax, hbasis = h['min_mm'], h['max_mm'], h['basis']
    else:
        if hole_mm is None or hole_mm <= 0:
            return dict(ok=False, verdict='unknown', why='no hole: give a series or a drawn hole diameter')
        hmin = hmax = float(hole_mm)
        hbasis = 'the drawn %g mm; the hole\'s own tolerance is not stated, so the room is at the drawn size' % hole_mm
    dmax, dmin = th['limits_mm']['d_max'], th['limits_mm']['d_min']
    cmin, cmax = round(hmin - dmax, 6), round(hmax - dmin, 6)
    cl = classify(th['d'], hmin if not series else hole(th['d'], series)['d_h_mm'])
    verdict = 'passes' if cmin >= 0 else 'fails'
    why = '' if cmin >= 0 else ('the largest %s bolt (d max %g mm) does not pass the smallest hole %g mm'
                                % (th['tolerance_class'], dmax, hmin))
    return dict(ok=True, verdict=verdict, why=why, thread='M%gx%g-%s' % (th['d'], th['pitch'], th['tolerance_class']),
                bolt_d_max_mm=dmax, bolt_d_min_mm=dmin, hole_min_mm=hmin, hole_max_mm=hmax,
                min_clearance_mm=cmin, max_clearance_mm=cmax, position=cl.get('position', ''), units='mm',
                basis='%s; bolt %s' % (hbasis, th['basis']))
