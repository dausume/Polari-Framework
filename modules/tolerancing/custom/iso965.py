"""
@module tolerancing.custom.iso965

ISO general purpose metric screw threads (M): designation, limits of the pitch and crest diameters, the engagement
group, the recommended classes and the thread fit, from the published tables of IS 14962-1:2001 (= ISO 965-1:1998)
(custom/iso965_data). The formulae of its clause 13 run only as a cross-check (`formula_crosscheck`): the standard
says its values are based on experience and the rounding was not always followed, so the tables are what is used.

Limits are given in whole micrometres (3 decimals of mm), as IS 14962-2 and IS 4218-3 print them.

Refused with the reason, never guessed: a pitch or grade the tables print as a dash, a diameter outside 0.99..355 mm,
a pitch not listed for the diameter range, positions other than G H (internal) / e f g h (external), Tr / UNC / other
thread systems.
"""
import math
import re

from tolerancing.custom import iso965_data as T

C1, C2, C3 = 0.649519, 1.082532, 1.226869     # IS 4218-1 Table 1: H*3/4*... -> d2, d1, d3 offsets per unit pitch
_DES = re.compile(r'^\s*M\s*(\d+(?:[.,]\d+)?)\s*(?:[xX×]\s*(\d+(?:[.,]\d+)?))?\s*'
                  r'(?:-\s*([0-9A-Za-z/]+?))?\s*(?:-\s*([SNL]))?\s*(?:-\s*LH)?\s*$')
_CLS = re.compile(r'^(\d)([A-Za-z])(?:(\d)([A-Za-z]))?$')


def _f(text):
    return float(str(text).replace(',', '.'))


def _key(d, table):
    """the table key equal to d (float keys), or None."""
    return next((k for k in table if abs(k - d) < 1e-9), None)


def _range(d):
    return next((i for i, (lo, hi) in enumerate(T.RANGES) if lo < d <= hi + 1e-9), None)


def parse(designation):
    """'M10', 'M10x1.25', 'M10x1,25-6H', 'M6-6H/6g', 'M20x2-5g6g-L' ->
    {ok, d, pitch, coarse, classes: [..], group} or {ok False, why}."""
    m = _DES.match(designation or '')
    if not m:
        return dict(ok=False, why='not an ISO metric M designation (M<d>[x<P>][-<class>][-S|N|L]): %r' % designation)
    d = _f(m.group(1))
    k = _key(d, T.COARSE_PITCH)
    if m.group(2):
        p = _f(m.group(2))
        coarse = k is not None and abs(T.COARSE_PITCH[k] - p) < 1e-9
    else:
        if k is None:
            return dict(ok=False, why='M%g has no coarse pitch in the ISO 261 series: give the pitch (M<d>x<P>)' % d)
        p, coarse = T.COARSE_PITCH[k], True
    classes = [c for c in (m.group(3) or '').split('/') if c]
    return dict(ok=True, d=d, pitch=p, coarse=bool(coarse), classes=classes, group=m.group(4) or '')


def default_class(d, pitch, internal):
    """IS 14962-1 clause 5.2: no class designated = medium: 5H / 6h up to M1.4, 6H / 6g above; grade 4 only at
    P = 0.2 for internal threads (its NOTE)."""
    if internal:
        return '4H' if abs(pitch - 0.2) < 1e-9 else ('5H' if d <= 1.4 + 1e-9 else '6H')
    return '6h' if d <= 1.4 + 1e-9 else '6g'


def _split(cls):
    m = _CLS.match(cls or '')
    if not m:
        return None
    pg, pos, cg, cpos = int(m.group(1)), m.group(2), m.group(3), m.group(4)
    if cpos is not None and cpos != pos:
        return None
    return pg, pos, int(cg) if cg else pg


def _fd(pos, pitch):
    row = T.FUNDAMENTAL[_key(pitch, T.FUNDAMENTAL)]
    if pos in ('H', 'h'):
        return 0
    return {'G': row[0], 'e': row[1], 'f': row[2], 'g': row[3]}.get(pos)


def _tol(table, grades, grade, *keys):
    t = table
    for k in keys:
        if t is None:
            return None
        kk = _key(k, t) if isinstance(t, dict) else k
        t = t.get(kk) if isinstance(t, dict) else (t[kk] if kk is not None and 0 <= kk < len(t) else None)
    if t is None or grade not in grades:
        return None
    return t[grades.index(grade)]


def engagement_group(d, pitch, length_mm):
    """IS 14962-1 Table 2: 'S' / 'N' / 'L' for an engagement length, or '' when the table has no row."""
    i = _range(d)
    row = T.ENGAGEMENT[i].get(_key(pitch, T.ENGAGEMENT[i])) if i is not None else None
    if row is None or length_mm is None:
        return ''
    return 'S' if length_mm <= row[0] else ('N' if length_mm <= row[1] else 'L')


def limits(designation, internal=None, engagement_mm=None):
    """-> {ok, kind, d, pitch, tolerance_class, limits {..} mm, deviations um, group, recommended, basis} or
    {ok False, verdict 'refused', why}. `internal` True / False when the designation carries no class (or one
    class of a fit pair); the case of the position letter decides otherwise."""
    p = parse(designation)
    if not p['ok']:
        return dict(ok=False, verdict='refused', why=p['why'])
    d, P = p['d'], p['pitch']
    if _key(P, T.FUNDAMENTAL) is None:
        return dict(ok=False, verdict='refused', why='pitch %g mm is not in IS 14962-1 Table 1' % P)
    ri = _range(d)
    if ri is None:
        return dict(ok=False, verdict='refused', why='M%g is outside the tables (over 0.99 up to 355 mm)' % d)
    cls_list = p['classes']
    if len(cls_list) > 1:
        if internal is None:
            return dict(ok=False, verdict='refused', why='a fit designation (%s): ask for one side, or use fit()'
                        % designation)
        cls = cls_list[0] if internal else cls_list[1]
    elif cls_list:
        cls = cls_list[0]
    else:
        if internal is None:
            return dict(ok=False, verdict='refused', why='no class designated and not said whether internal or external')
        cls = default_class(d, P, internal)
    sp = _split(cls)
    if sp is None:
        return dict(ok=False, verdict='refused', why='tolerance class %r is not <grade><position>[<grade><position>]'
                    % cls)
    pg, pos, cg = sp
    is_int = pos.isupper()
    if internal is not None and internal != is_int:
        return dict(ok=False, verdict='refused', why='class %s is for %s threads' % (cls, 'internal' if is_int else
                                                                                       'external'))
    if pos not in ('G', 'H', 'e', 'f', 'g', 'h'):
        return dict(ok=False, verdict='refused', why='tolerance position %r is not in IS 14962-1 Table 1 (G H e f g h)'
                    % pos)
    fd = _fd(pos, P)
    if fd is None:
        return dict(ok=False, verdict='refused', why='position %s has no value at P = %g mm (Table 1 dash)' % (pos, P))
    d2, d1, d3 = d - C1 * P, d - C2 * P, d - C3 * P
    group = p['group'] or (engagement_group(d, P, engagement_mm) if engagement_mm is not None else '') or 'N'
    if is_int:
        t2 = _tol(T.TD2, T.TD2_GRADES, pg, ri, P)
        t1 = _tol(T.TD1, T.TD1_GRADES, cg, P)
        if t2 is None or t1 is None:
            return dict(ok=False, verdict='refused', why='%s at M%gx%g: %s' % (
                cls, d, P, 'no TD2 grade %d for this diameter range and pitch (Table 5)' % pg if t2 is None
                else 'no TD1 grade %d at this pitch (Table 3)' % cg))
        lim = dict(D_min=d + fd / 1000.0, D2_max=d2 + (fd + t2) / 1000.0, D2_min=d2 + fd / 1000.0,
                   D1_max=d1 + (fd + t1) / 1000.0, D1_min=d1 + fd / 1000.0)
        dev = dict(EI=fd, TD2=t2, TD1=t1)
        basis = '%s, %s, %s' % (T.CITE['fundamental'], T.CITE['td2_int'], T.CITE['td1'])
    else:
        t2 = _tol(T.TD2_EXT, T.TD2_EXT_GRADES, pg, ri, P)
        td = _tol(T.TD, T.TD_GRADES, cg, P)
        if t2 is None or td is None:
            return dict(ok=False, verdict='refused', why='%s at M%gx%g: %s' % (
                cls, d, P, 'no Td2 grade %d for this diameter range and pitch (Table 6)' % pg if t2 is None
                else 'no Td grade %d at this pitch (Table 4: grades 4, 6, 8 only)' % cg))
        lim = dict(d_max=d + fd / 1000.0, d_min=d + (fd - td) / 1000.0, d2_max=d2 + fd / 1000.0,
                   d2_min=d2 + (fd - t2) / 1000.0, d3_max=d3 + fd / 1000.0)
        dev = dict(es=fd, Td2=t2, Td=td)
        basis = '%s, %s, %s' % (T.CITE['fundamental'], T.CITE['td2_ext'], T.CITE['td'])
    rec = T.RECOMMENDED.get((cls, group))
    return dict(ok=True, kind='internal' if is_int else 'external', d=d, pitch=P, coarse=p['coarse'],
                tolerance_class=cls, class_designated=bool(cls_list), group=group,
                limits_mm={k: round(v, 3) for k, v in lim.items()}, deviations_um=dev,
                basic_mm=dict(d2=round(d2, 3), d1=round(d1, 3), d3=round(d3, 3)),
                recommended=(dict(quality=rec[0], choice=rec[1]) if rec else None),
                basis=basis + ('' if cls_list else '; ' + T.CITE['default_class']) + '; basic profile ' +
                T.CITE['profile'])


def fit(internal_designation, external_designation='', engagement_mm=None):
    """A thread fit on the pitch diameter (the flanks carry the load): clearance = D2 - d2. Either one fit
    designation ('M6-6H/6g') or two. Clause 12: finished parts should form H/g, H/h or G/h; up to M1.4 5H/6h, 4H/6h
    or finer."""
    if external_designation:
        a = limits(internal_designation, True, engagement_mm)
        b = limits(external_designation, False, engagement_mm)
    else:
        a = limits(internal_designation, True, engagement_mm)
        b = limits(internal_designation, False, engagement_mm)
    if not (a['ok'] and b['ok']):
        return dict(ok=False, verdict='refused' if 'refused' in (a.get('verdict'), b.get('verdict')) else 'unknown',
                    why='; '.join(x['why'] for x in (a, b) if not x['ok']), internal=a, external=b)
    if abs(a['d'] - b['d']) > 1e-9 or abs(a['pitch'] - b['pitch']) > 1e-9:
        return dict(ok=True, verdict='fails', why='M%gx%g does not mate with M%gx%g' % (a['d'], a['pitch'], b['d'],
                                                                                       b['pitch']),
                    internal=a, external=b)
    la, lb = a['limits_mm'], b['limits_mm']
    cmin, cmax = la['D2_min'] - lb['d2_max'], la['D2_max'] - lb['d2_min']
    pa, pb = a['tolerance_class'][-1], b['tolerance_class'][-1]
    preferred = (pa, pb) in (('H', 'g'), ('H', 'h'), ('G', 'h'))
    notes = []
    if not preferred:
        notes.append('%s/%s is not one of the fits H/g, H/h, G/h clause 12 prefers for sufficient overlap' % (pa, pb))
    if a['d'] <= 1.4 + 1e-9 and not (pb == 'h' and pa == 'H' and int(a['tolerance_class'][0]) <= 5
                                     and int(b['tolerance_class'][0]) <= 6):
        notes.append('up to M1.4 clause 12 says 5H/6h, 4H/6h or finer shall be chosen')
    return dict(ok=True, verdict='fails' if notes and a['d'] <= 1.4 + 1e-9 else 'passes',
                kind='clearance' if cmin >= 0 else ('interference' if cmax <= 0 else 'transition'),
                min_clearance_mm=round(cmin, 4), max_clearance_mm=round(cmax, 4), on='pitch diameter',
                preferred=preferred, notes=notes, internal=a, external=b,
                basis='clearance = D2 - d2 (%s); preferred fits %s' % (T.CITE['td2_int'], T.CITE['recommended']))


# ---- clause 13 formulae: the cross-check only -------------------------------------------------------------------

R40 = (10.0, 10.6, 11.2, 11.8, 12.5, 13.2, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.2, 22.4, 23.6, 25.0, 26.5,
       28.0, 30.0, 31.5, 33.5, 35.5, 37.5, 40.0, 42.5, 45.0, 47.5, 50.0, 53.0, 56.0, 60.0, 63.0, 67.0, 71.0, 75.0,
       80.0, 85.0, 90.0, 95.0)


def r40(x):
    """nearest R40 preferred number (log distance), then the nearest whole micrometre (clause 13)."""
    if x <= 0:
        return x
    e = math.floor(math.log10(x)) - 1
    base = x / 10 ** e
    cands = list(R40) + [100.0]
    best = min(cands, key=lambda c: abs(math.log(c / base)))
    v = best * 10 ** e
    return float(math.floor(v + 0.5)) if v >= 10 else v


def formula_values():
    """[(what, key, formula um, table um)] for every value clause 13 has a formula for."""
    out = []
    for P in T.PITCHES:
        g, e, f, gg = T.FUNDAMENTAL[P]
        out.append(('EI_G', P, r40(15 + 11 * P), g))
        if e is not None:
            out.append(('es_e', P, -r40(50 + 11 * P), e))
        if f is not None:
            out.append(('es_f', P, -r40(30 + 11 * P), f))
        out.append(('es_g', P, -r40(15 + 11 * P), gg))
        td6 = 180 * P ** (2.0 / 3) - 3.15 / math.sqrt(P)
        for gr, k in zip(T.TD_GRADES, (0.63, 1.0, 1.6)):
            t = T.TD[P][T.TD_GRADES.index(gr)]
            if t is not None:
                out.append(('Td%d' % gr, P, r40(k * td6), t))
        td1 = 433 * P - 190 * P ** 1.22 if P <= 0.8 + 1e-9 else 230 * P ** 0.7
        for gr, k in zip(T.TD1_GRADES, (0.63, 0.8, 1.0, 1.25, 1.6)):
            t = T.TD1[P][T.TD1_GRADES.index(gr)]
            if t is not None:
                out.append(('TD1_%d' % gr, P, r40(k * td1), t))
    for i, (lo, hi) in enumerate(T.RANGES):
        dm = math.sqrt(lo * hi)
        for P, row in T.TD2_EXT[i].items():
            t6 = 90 * P ** 0.4 * dm ** 0.1
            for gr, k in zip(T.TD2_EXT_GRADES, (0.5, 0.63, 0.8, 1.0, 1.25, 1.6, 2.0)):
                t = row[T.TD2_EXT_GRADES.index(gr)]
                if t is not None:
                    out.append(('Td2_%d' % gr, (hi, P), r40(k * t6), t))
            for gr, k in zip(T.TD2_GRADES, (0.85, 1.06, 1.32, 1.7, 2.12)):
                t = T.TD2[i].get(P, (None,) * 5)[T.TD2_GRADES.index(gr)]
                if t is not None:
                    out.append(('TD2_%d' % gr, (hi, P), r40(k * t6), t))
    return out
