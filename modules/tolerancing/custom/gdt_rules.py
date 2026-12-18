"""
@module tolerancing.custom.gdt_rules

The pure rules of Polari GD&T, metric (mm), no rows: a toleranced size's limits, a fit's clearance range, a feature
control frame's validity, the maximum material principle's virtual size and bonus, and a stack's worst case / RSS.
Each returns its basis; anything not given makes the answer 'unknown' with the reason, never a pass.

Sources (free, TolSource rows): IS 919-1:1993 (= ISO 286-1:1988) sizes and fits; IS 8000-1:1985 (= ISO 1101:1983)
characteristics, Table 1; IS 8000-2:1992 (= ISO 2692:1988) maximum material principle, clauses 3.4 to 3.8 and 4.
"""
import math

from tolerancing.custom import iso286
from tolerancing.objects.tol._shared import CHARACTERISTICS, MATERIAL_MODIFIABLE

MM_PER_UM = 0.001


def num(x):
    """finite float or None ('' / None / bool / text -> None)."""
    if x is None or x == '' or isinstance(x, bool):
        return None
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


LIMITS = ('', 'min', 'max')  #: '' = two-sided; 'min' = a least size only; 'max' = a greatest size only


def size_limits(nominal_mm, tolerance_class='', upper_dev_um='', lower_dev_um='', kind='', limit=''):
    """-> {ok, max_mm, min_mm, mms_mm, lms_mm, basis, one_sided} or {ok False, verdict 'unknown'|'refused', why}.

    limit 'min' / 'max' is a one-sided size, said out loud: only a least (or only a greatest) size is set and the other
    side is open (None). A row that gives one deviation without saying so stays unknown: a blank is never read as
    'no limit on that side'."""
    n = num(nominal_mm)
    if n is None or n <= 0:
        return dict(ok=False, verdict='refused', why='nominal size must be a positive number of mm')
    limit = (limit or '').strip().lower()
    if limit not in LIMITS:
        return dict(ok=False, verdict='refused', why="limit must be '' (two-sided), 'min' or 'max', not %r" % limit)
    if tolerance_class:
        if limit:
            return dict(ok=False, verdict='refused', why='a tolerance class sets both limits; a one-sided size '
                                                         'states its one deviation instead')
        r = iso286.limits(n, tolerance_class)
        if not r['ok']:
            return dict(ok=False, verdict='refused', why=r['why'])
        kind = kind or r['kind']
        hi, lo, basis = r['max_mm'], r['min_mm'], '%s %s' % (tolerance_class, r['basis'])
    elif limit:
        up, low = num(upper_dev_um), num(lower_dev_um)
        given, other = (low, up) if limit == 'min' else (up, low)
        if given is None:
            return dict(ok=False, verdict='unknown', why='a one-sided %s size needs its %s deviation' % (
                limit, 'lower' if limit == 'min' else 'upper'))
        if other is not None:
            return dict(ok=False, verdict='refused', why='a one-sided %s size sets no %s deviation, but one is given' % (
                limit, 'upper' if limit == 'min' else 'lower'))
        v = n + given * MM_PER_UM
        hi, lo = (None, v) if limit == 'min' else (v, None)
        basis = 'stated %s size, one-sided: no %s size is set' % (
            'least' if limit == 'min' else 'greatest', 'greatest' if limit == 'min' else 'least')
    else:
        up, low = num(upper_dev_um), num(lower_dev_um)
        if up is None and low is None:
            return dict(ok=False, verdict='unknown', why='no tolerance class and no upper / lower deviation given')
        if up is None or low is None:
            return dict(ok=False, verdict='unknown', why='only the %s deviation is given; if no %s size is set, say '
                        "limit='%s' (a one-sided size)" % ('lower' if up is None else 'upper',
                                                          'greatest' if up is None else 'least',
                                                          'min' if up is None else 'max'))
        if up < low:
            return dict(ok=False, verdict='refused', why='upper deviation below lower deviation')
        hi, lo, basis = n + up * MM_PER_UM, n + low * MM_PER_UM, 'stated deviations'
    out = dict(ok=True, nominal_mm=n, max_mm=hi, min_mm=lo, basis=basis, one_sided=limit)
    if kind not in ('hole', 'shaft'):
        return dict(out, mms_mm=None, lms_mm=None, kind=kind or 'other')
    # IS 8000-2 3.2 / 3.6: maximum material = the most material (smallest hole, largest shaft)
    mms, lms = (lo, hi) if kind == 'hole' else (hi, lo)
    return dict(out, mms_mm=mms, lms_mm=lms, kind=kind)


def _sub(a, b):
    return None if a is None or b is None else round(a - b, 6)


def _open_sides(*sizes):
    return ', '.join('the %s has no %s size' % (x.get('kind') or 'size', 'greatest' if x.get('max_mm') is None else
                                                 'least') for x in sizes if x.get('one_sided'))


def fit(hole, shaft):
    """hole / shaft: size_limits results. Clearance = hole - shaft; negative = interference (IS 919-1 4.9-4.11).
    A one-sided size leaves one end of the clearance open (None); the kind is given only when the known end decides it."""
    if not (hole.get('ok') and shaft.get('ok')):
        return dict(ok=False, verdict='unknown', why='; '.join(x.get('why', '') for x in (hole, shaft) if not x.get('ok')))
    cmax, cmin = _sub(hole['max_mm'], shaft['min_mm']), _sub(hole['min_mm'], shaft['max_mm'])
    if cmin is not None and cmin >= 0:
        kind = 'clearance'
    elif cmax is not None and cmax <= 0:
        kind = 'interference'
    elif cmin is not None and cmax is not None:
        kind = 'transition'
    else:
        return dict(ok=False, verdict='unknown', max_clearance_mm=cmax, min_clearance_mm=cmin,
                    why='the fit kind needs the open end: %s' % _open_sides(hole, shaft))
    out = dict(ok=True, max_clearance_mm=cmax, min_clearance_mm=cmin, kind=kind,
               basis='IS 919-1:1993 clauses 4.9-4.11: clearance = hole size - shaft size')
    if cmax is None or cmin is None:
        out['open'] = '%s clearance is open: %s' % ('largest' if cmax is None else 'smallest', _open_sides(hole, shaft))
    return out


def frame_problems(characteristic, zone_mm, zone_shape, modifier, datums):
    """-> list of reasons the feature control frame is malformed ([] = well formed)."""
    out = []
    meta = CHARACTERISTICS.get(characteristic)
    if meta is None:
        return ['unknown characteristic %r (IS 8000-1 Table 1 has 14)' % characteristic]
    z = num(zone_mm)
    if z is None:
        out.append('no tolerance zone given')
    elif z <= 0:
        out.append('the zone must be positive mm')
    if meta[1] == 'related' and not datums:
        out.append('%s is a related-feature tolerance: it needs a datum (IS 8000-1 Table 1)' % characteristic)
    if meta[1] == 'single' and datums:
        out.append('%s is a single-feature tolerance: it takes no datum (IS 8000-1 Table 1)' % characteristic)
    if modifier and characteristic not in MATERIAL_MODIFIABLE:
        out.append('%s cannot carry %s: the maximum material principle applies to axes and median planes only '
                   '(IS 8000-2 clause 4)' % (characteristic, modifier))
    if zone_shape == 'diameter' and meta[0] in ('form',) and characteristic != 'straightness':
        out.append('a diameter zone only applies to an axis (straightness of an axis, orientation, position, coaxiality)')
    return out


def virtual_size(size, zone_mm, modifier='MMC'):
    """IS 8000-2 3.7 / 3.8: the virtual size is the collective effect of the maximum material size and the geometrical
    tolerance: shaft MMS + t, hole MMS - t (with LMC the least material size, the other way round)."""
    z = num(zone_mm)
    if not size.get('ok') or size.get('kind') not in ('hole', 'shaft') or z is None:
        return dict(ok=False, verdict='unknown', why=size.get('why') or 'needs a hole / shaft size and a zone')
    sign = 1 if size['kind'] == 'shaft' else -1
    if modifier == 'LMC':
        sign = -sign
        base = size['lms_mm']
    else:
        base = size['mms_mm']
    if base is None:
        return dict(ok=False, verdict='unknown', why='the %s size is open on that side: %s' % (
            'least material' if modifier == 'LMC' else 'maximum material', _open_sides(size)))
    return dict(ok=True, virtual_size_mm=round(base + sign * z, 6), modifier=modifier or 'MMC',
                basis='IS 8000-2:1992 clauses 3.7, 3.8')


def bonus(size, zone_mm, actual_mm, modifier='MMC'):
    """the geometrical tolerance allowed at an actual size: the zone plus the departure from MMS (MMC) or LMS (LMC);
    an actual size outside the limits is a size failure, not a bonus (IS 8000-2 clause 4)."""
    z, a = num(zone_mm), num(actual_mm)
    if not size.get('ok') or z is None or a is None or size.get('kind') not in ('hole', 'shaft'):
        return dict(ok=False, verdict='unknown', why='needs a hole / shaft size, a zone and the actual size')
    lo, hi = size['min_mm'], size['max_mm']
    if (lo is not None and a < lo - 1e-9) or (hi is not None and a > hi + 1e-9):
        return dict(ok=True, verdict='fails', why='actual size %.4f mm outside %s..%s mm' % (
            a, 'open' if lo is None else '%.4f' % lo, 'open' if hi is None else '%.4f' % hi))
    ref = size['lms_mm'] if modifier == 'LMC' else size['mms_mm']
    if ref is None:
        return dict(ok=False, verdict='unknown', why='the bonus is counted from a size that is open: %s' % _open_sides(size))
    extra = abs(a - ref)
    return dict(ok=True, verdict='passes', allowed_zone_mm=round(z + extra, 6), bonus_mm=round(extra, 6),
                basis='IS 8000-2:1992 clause 4')


def stack(links):
    """links: [{'sign': +1|-1, 'nominal_mm', 'plus_mm', 'minus_mm'}] -> closing nominal, worst case and RSS.
    RSS assumes independent, centred, symmetric spreads (each link's half range as its 3-sigma); stated as such.
    plus_mm / minus_mm None = that side of a one-sided link is open: the worst case is open on the side it feeds, and
    RSS is refused (a spread with no end has no half range)."""
    nom, hi, lo, rss = 0.0, 0.0, 0.0, 0.0
    for l in links:
        s, n, p, m = l['sign'], l['nominal_mm'], l['plus_mm'], l['minus_mm']
        nom += s * n
        up, down = (p, m) if s > 0 else (m, p)
        hi = None if hi is None or up is None else hi + up
        lo = None if lo is None or down is None else lo + down
        rss = None if rss is None or p is None or m is None else rss + ((p + m) / 2.0) ** 2
    out = dict(nominal_mm=round(nom, 6), worst_max_mm=None if hi is None else round(nom + hi, 6),
               worst_min_mm=None if lo is None else round(nom - lo, 6))
    if rss is None:
        return dict(out, rss_max_mm=None, rss_min_mm=None,
                    rss_basis='refused: a one-sided link has no half range, so root-sum-square does not apply')
    half = math.sqrt(rss)
    mid = nom + (hi - lo) / 2.0
    return dict(out, rss_max_mm=round(mid + half, 6), rss_min_mm=round(mid - half, 6),
                rss_basis='root-sum-square of the half ranges about the mean; independent centred symmetric spreads '
                          '(a statistical assumption, not a standard rule)')
