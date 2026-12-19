"""
@module tolerancing.custom.iso492

Radial rolling bearing tolerances by IS 5692:1988 (= ISO 492-1986), Normal and class 6. Metric only: d, D in mm,
deviations in micrometres.

  inner(d, cls, diameter_series)   bore: mean bore limits (delta_dmp), V_dmp, K_ia, width deviation; V_dp if the
                                   diameter series is given (it is a column choice, never guessed)
  outer(D, cls, diameter_series, capped)
  bearing_fit(d, shaft_class, D, housing_class, cls)
                                   the ring on its shaft and in its housing (ISO 286 classes): clearance / transition /
                                   interference on the mean diameters

Normal is the widest class of the standard; a bearing sold with no class stated is checked to Normal and the answer
says that this is the assumption (class 6 lies inside Normal in every row: checked in the selftest).
A bearing's bore is NOT an ISO 286 H7 hole: its mean bore runs 0 / -8 um for 0.6 < d <= 18, below the nominal.
"""
from tolerancing.custom import gdt_rules as R
from tolerancing.custom import iso286
from tolerancing.custom import iso492_data as T


def _row(table, x):
    for i, r in enumerate(table):
        lo, hi = r[0], r[1]
        if (lo <= x if i == 0 else lo < x) and x <= hi:
            return r
    return None


def _cls(cls):
    c = str(cls or 'Normal').strip()
    c = {'normal': 'Normal', 'p0': 'Normal', '0': 'Normal', 'p6': '6'}.get(c.lower(), c)
    return c if c in T.CLASSES else None


def _series_col(series):
    s = str(series or '').strip()
    return T.SERIES_COLUMN.get(s[:1]) if s else None


def inner(d, cls='Normal', diameter_series=''):
    c, d = _cls(cls), R.num(d)
    if c is None:
        return dict(ok=False, verdict='refused', why='class %r: Normal and 6 are restated (5, 4, 2 are not)' % cls)
    r = _row(T.INNER[c], d) if d is not None else None
    if r is None:
        return dict(ok=False, verdict='refused', why='bore d = %r mm is outside the class %s table' % (d, c))
    col = _series_col(diameter_series)
    vdp = r[3 + col] if col is not None else None
    low = r[2]
    return dict(ok=True, ring='inner', d=d, tolerance_class=c,
                mean_bore_max_mm=d, mean_bore_min_mm=round(d + low / 1000.0, 6),
                deviations_um=dict(delta_dmp_high=0, delta_dmp_low=low, V_dmp_max=r[6], K_ia_max=r[7],
                                   delta_Bs_high=0, delta_Bs_low=r[8], delta_Bs_low_modified=r[9], V_Bs_max=r[10],
                                   V_dp_max=vdp),
                V_dp_note='' if col is not None else 'V_dp depends on the diameter series (7-9 / 0-1 / 2-4): %s um; '
                'give the series to pick one' % '/'.join('-' if v is None else str(v) for v in r[3:6]),
                basis=T.CITE[c], source=T.SOURCE)


def ring_width(width, d, cls='Normal'):
    """limits of a single ring width B (inner) or C (outer) of a radial bearing with bore d: 0 / delta_Bs low, the row
    chosen by the bore. The outer ring's delta_Cs is identical to delta_Bs of the inner ring of the same bearing
    (Tables 2 and 4), so both rings are answered from the bore. Not the modified (paired / stack-mounted) limit."""
    r, w = inner(d, cls), R.num(width)
    if not r['ok']:
        return r
    low = r['deviations_um']['delta_Bs_low']
    if w is None or w <= 0 or low is None:
        return dict(ok=False, verdict='unknown', why='no ring width, or the table prints no width deviation here')
    return dict(ok=True, tolerance_class='%s 0/%d um' % (r['tolerance_class'], low), max_mm=w,
                min_mm=round(w + low / 1000.0, 6), V_Bs_max_um=r['deviations_um']['V_Bs_max'], source=T.SOURCE,
                basis='single ring width deviation 0 / %d um for bore %g mm, tolerance class %s (assumed: the row '
                      'names no class), %s; the outer ring width takes the same deviation as the inner ring of the '
                      'same bearing' % (low, r['d'], r['tolerance_class'], r['basis']))


def outer(D, cls='Normal', diameter_series='', capped=False):
    c, D = _cls(cls), R.num(D)
    if c is None:
        return dict(ok=False, verdict='refused', why='class %r: Normal and 6 are restated (5, 4, 2 are not)' % cls)
    r = _row(T.OUTER[c], D) if D is not None else None
    if r is None:
        return dict(ok=False, verdict='refused', why='outside diameter D = %r mm is outside the class %s table' % (D, c))
    col = _series_col(diameter_series)
    if capped:
        vdp = r[6] if col is not None and (c == '6' or col == 2) else None
    else:
        vdp = r[3 + col] if col is not None else None
    low = r[2]
    return dict(ok=True, ring='outer', D=D, tolerance_class=c,
                mean_od_max_mm=D, mean_od_min_mm=round(D + low / 1000.0, 6),
                deviations_um=dict(delta_Dmp_high=0, delta_Dmp_low=low, V_Dmp_max=r[7], K_ea_max=r[8], V_Dp_max=vdp),
                V_Dp_note='' if col is not None else 'V_Dp depends on the diameter series; give it to pick one',
                width_note='delta_Cs / V_Cs = the inner ring\'s delta_Bs / V_Bs (Tables 2 and 4)',
                basis=T.CITE[c], source=T.SOURCE)


def _fit(hole_max, hole_min, shaft_max, shaft_min):
    cmax, cmin = round(hole_max - shaft_min, 6), round(hole_min - shaft_max, 6)
    kind = 'clearance' if cmin >= 0 else 'interference' if cmax <= 0 else 'transition'
    return dict(max_clearance_mm=cmax, min_clearance_mm=cmin, kind=kind)


def bearing_fit(d=None, shaft_class='', D=None, housing_class='', cls='Normal'):
    """inner ring (a hole: d .. d + delta_dmp low) on an ISO 286 shaft; outer ring (a shaft: D .. D + delta_Dmp low)
    in an ISO 286 housing. Negative clearance = interference. Mean diameters (delta_dmp / delta_Dmp)."""
    out = dict(ok=True, units='mm', tolerance_class=_cls(cls) or cls)
    if d is not None and shaft_class:
        ring, sh = inner(d, cls), iso286.limits(R.num(d), shaft_class)
        if not ring['ok']:
            return ring
        if not sh['ok'] or sh['kind'] != 'shaft':
            return dict(ok=False, verdict='refused', why=sh.get('why') or '%r is a hole class, not a shaft' % shaft_class)
        out['inner'] = dict(_fit(ring['mean_bore_max_mm'], ring['mean_bore_min_mm'], sh['max_mm'], sh['min_mm']),
                            bore_mm=[ring['mean_bore_min_mm'], ring['mean_bore_max_mm']],
                            shaft_mm=[sh['min_mm'], sh['max_mm']], shaft_class=shaft_class,
                            basis='%s; shaft %s %s' % (ring['basis'], shaft_class, sh['basis']))
    if D is not None and housing_class:
        ring, ho = outer(D, cls), iso286.limits(R.num(D), housing_class)
        if not ring['ok']:
            return ring
        if not ho['ok'] or ho['kind'] != 'hole':
            return dict(ok=False, verdict='refused', why=ho.get('why') or '%r is a shaft class, not a hole' % housing_class)
        out['outer'] = dict(_fit(ho['max_mm'], ho['min_mm'], ring['mean_od_max_mm'], ring['mean_od_min_mm']),
                            od_mm=[ring['mean_od_min_mm'], ring['mean_od_max_mm']],
                            housing_mm=[ho['min_mm'], ho['max_mm']], housing_class=housing_class,
                            basis='%s; housing %s %s' % (ring['basis'], housing_class, ho['basis']))
    if 'inner' not in out and 'outer' not in out:
        return dict(ok=False, verdict='unknown', why='give d and a shaft class, or D and a housing class')
    return out
