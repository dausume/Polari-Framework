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


def size_limits(nominal_mm, tolerance_class='', upper_dev_um='', lower_dev_um='', kind=''):
    """-> {ok, max_mm, min_mm, mms_mm, lms_mm, basis} or {ok False, verdict 'unknown'|'refused', why}."""
    n = num(nominal_mm)
    if n is None or n <= 0:
        return dict(ok=False, verdict='refused', why='nominal size must be a positive number of mm')
    if tolerance_class:
        r = iso286.limits(n, tolerance_class)
        if not r['ok']:
            return dict(ok=False, verdict='refused', why=r['why'])
        kind = kind or r['kind']
        hi, lo, basis = r['max_mm'], r['min_mm'], '%s %s' % (tolerance_class, r['basis'])
    else:
        up, low = num(upper_dev_um), num(lower_dev_um)
        if up is None or low is None:
            return dict(ok=False, verdict='unknown', why='no tolerance class and no upper / lower deviation given')
        if up < low:
            return dict(ok=False, verdict='refused', why='upper deviation below lower deviation')
        hi, lo, basis = n + up * MM_PER_UM, n + low * MM_PER_UM, 'stated deviations'
    if kind not in ('hole', 'shaft'):
        return dict(ok=True, nominal_mm=n, max_mm=hi, min_mm=lo, mms_mm=None, lms_mm=None, kind=kind or 'other',
                    basis=basis)
    # IS 8000-2 3.2 / 3.6: maximum material = the most material (smallest hole, largest shaft)
    mms, lms = (lo, hi) if kind == 'hole' else (hi, lo)
    return dict(ok=True, nominal_mm=n, max_mm=hi, min_mm=lo, mms_mm=mms, lms_mm=lms, kind=kind, basis=basis)


def fit(hole, shaft):
    """hole / shaft: size_limits results. Clearance = hole - shaft; negative = interference (IS 919-1 4.9-4.11)."""
    if not (hole.get('ok') and shaft.get('ok')):
        return dict(ok=False, verdict='unknown', why='; '.join(x.get('why', '') for x in (hole, shaft) if not x.get('ok')))
    cmax, cmin = hole['max_mm'] - shaft['min_mm'], hole['min_mm'] - shaft['max_mm']
    kind = 'clearance' if cmin >= 0 else 'interference' if cmax <= 0 else 'transition'
    return dict(ok=True, max_clearance_mm=round(cmax, 6), min_clearance_mm=round(cmin, 6), kind=kind,
                basis='IS 919-1:1993 clauses 4.9-4.11: clearance = hole size - shaft size')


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
    return dict(ok=True, virtual_size_mm=round(base + sign * z, 6), modifier=modifier or 'MMC',
                basis='IS 8000-2:1992 clauses 3.7, 3.8')


def bonus(size, zone_mm, actual_mm, modifier='MMC'):
    """the geometrical tolerance allowed at an actual size: the zone plus the departure from MMS (MMC) or LMS (LMC);
    an actual size outside the limits is a size failure, not a bonus (IS 8000-2 clause 4)."""
    z, a = num(zone_mm), num(actual_mm)
    if not size.get('ok') or z is None or a is None or size.get('kind') not in ('hole', 'shaft'):
        return dict(ok=False, verdict='unknown', why='needs a hole / shaft size, a zone and the actual size')
    if not size['min_mm'] - 1e-9 <= a <= size['max_mm'] + 1e-9:
        return dict(ok=True, verdict='fails', why='actual size %.4f mm outside %.4f..%.4f mm' % (a, size['min_mm'], size['max_mm']))
    ref = size['lms_mm'] if modifier == 'LMC' else size['mms_mm']
    extra = abs(a - ref)
    return dict(ok=True, verdict='passes', allowed_zone_mm=round(z + extra, 6), bonus_mm=round(extra, 6),
                basis='IS 8000-2:1992 clause 4')


def stack(links):
    """links: [{'sign': +1|-1, 'nominal_mm', 'plus_mm', 'minus_mm'}] -> closing nominal, worst case and RSS.
    RSS assumes independent, centred, symmetric spreads (each link's half range as its 3-sigma); stated as such."""
    nom, hi, lo, rss = 0.0, 0.0, 0.0, 0.0
    for l in links:
        s, n, p, m = l['sign'], l['nominal_mm'], l['plus_mm'], l['minus_mm']
        nom += s * n
        hi += p if s > 0 else m
        lo += m if s > 0 else p
        rss += ((p + m) / 2.0) ** 2
    half = math.sqrt(rss)
    mid = nom + (hi - lo) / 2.0
    return dict(nominal_mm=round(nom, 6), worst_max_mm=round(nom + hi, 6), worst_min_mm=round(nom - lo, 6),
                rss_max_mm=round(mid + half, 6), rss_min_mm=round(mid - half, 6),
                rss_basis='root-sum-square of the half ranges about the mean; independent centred symmetric spreads '
                          '(a statistical assumption, not a standard rule)')
