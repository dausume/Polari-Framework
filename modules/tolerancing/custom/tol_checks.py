"""
@module tolerancing.custom.tol_checks

Read-only analyses over the tolerancing rows (arc gdt). Verdicts are derived, never stored. Metric only.

  tol_limits(nominal_mm, tolerance_class)        the two limits of an ISO class (IS 919-1 tables)
  tol_fit_check(fit | hole_class, shaft_class, nominal_mm)   clearance range, kind, verdict against the intent
  tol_frame_check(frame)                         one feature control frame: well formed, datums resolve, virtual size
  tol_bonus(frame, actual_mm)                    the zone allowed at a measured size (MMC / LMC)
  tol_stack_check(stack)                         a chain from a datum: worst case and RSS against its requirement
  tol_sources()                                  the free standards every rule is cited to
  tol_formula_crosscheck()                       Annex A formulae against the published tables (agreement count)

Rows: the live table when the manager holds the class (an emptied table stays empty); the seed rows only with no
manager or no table for the class.
"""
from polariNoCode.analysis_calls import read_only

from tolerancing.custom import gdt_rules as R
from tolerancing.custom import iso286, iso286_data as T
from tolerancing.objects.tol._shared import CHARACTERISTICS, FIT_INTENTS, loads


def _g(r, k, d=''):
    return r.get(k, d) if isinstance(r, dict) else getattr(r, k, d)


def _rows(manager, cls):
    tables = getattr(manager, 'objectTables', None) if manager is not None else None
    if tables is not None and cls in tables:
        return list((tables.get(cls) or {}).values())
    from tolerancing import tolerancing_seed as s
    return s.TABLES.get(cls, [])


def _row(manager, cls, name):
    return next((r for r in _rows(manager, cls) if _g(r, 'name') == name), None) if name else None


def _size(manager, ref):
    row = _row(manager, 'TolSizeTolerance', ref)
    if row is None:
        return dict(ok=False, verdict='unknown', why='no TolSizeTolerance %r' % ref)
    return R.size_limits(_g(row, 'nominal_mm'), _g(row, 'tolerance_class'), _g(row, 'upper_dev_um'),
                         _g(row, 'lower_dev_um'), _g(row, 'kind'))


@read_only
def tol_limits(manager=None, nominal_mm=None, tolerance_class=''):
    r = R.size_limits(nominal_mm, tolerance_class)
    return dict(r, units='mm')


@read_only
def tol_fit_check(manager=None, fit='', hole_class='', shaft_class='', nominal_mm=None, intent=''):
    if fit:
        row = _row(manager, 'TolFit', fit)
        if row is None:
            return dict(ok=False, verdict='refused', why='no TolFit %r' % fit)
        hole, shaft = _size(manager, _g(row, 'hole_ref')), _size(manager, _g(row, 'shaft_ref'))
        intent = _g(row, 'intent')
        need = (R.num(_g(row, 'min_clearance_mm')), R.num(_g(row, 'max_clearance_mm')))
    else:
        hole, shaft = R.size_limits(nominal_mm, hole_class, kind='hole'), R.size_limits(nominal_mm, shaft_class, kind='shaft')
        need = (None, None)
    if intent not in FIT_INTENTS:
        return dict(ok=False, verdict='refused', why='intent must be one of %s' % (FIT_INTENTS,))
    f = R.fit(hole, shaft)
    if not f['ok']:
        return dict(f, units='mm', hole=hole, shaft=shaft)
    why = []
    if intent and f['kind'] != intent:
        why.append('intended %s, the limits give %s' % (intent, f['kind']))
    if need[0] is not None and f['min_clearance_mm'] < need[0]:
        why.append('smallest clearance %.4f mm below the required %.4f mm' % (f['min_clearance_mm'], need[0]))
    if need[1] is not None and f['max_clearance_mm'] > need[1]:
        why.append('largest clearance %.4f mm above the allowed %.4f mm' % (f['max_clearance_mm'], need[1]))
    verdict = 'fails' if why else ('passes' if intent or any(x is not None for x in need) else 'unknown')
    if verdict == 'unknown':
        why.append('no intent or clearance requirement to check against')
    return dict(f, verdict=verdict, why='; '.join(why), units='mm', hole=hole, shaft=shaft)


def _frame(manager, frame):
    row = _row(manager, 'TolFeatureControl', frame)
    if row is None:
        return None, dict(ok=False, verdict='refused', why='no TolFeatureControl %r' % frame)
    return row, None


@read_only
def tol_frame_check(manager=None, frame=''):
    row, err = _frame(manager, frame)
    if err:
        return err
    datums = loads(_g(row, 'datum_refs_json'), [])
    ch, mod = _g(row, 'characteristic'), _g(row, 'material_modifier')
    problems = R.frame_problems(ch, _g(row, 'zone_mm'), _g(row, 'zone_shape'), mod, datums)
    missing = [d for d in datums if _row(manager, 'TolDatum', d) is None]
    if missing:
        problems.append('datum rows missing: %s' % ', '.join(missing))
    meta = CHARACTERISTICS.get(ch, ('', '', '', ''))
    out = dict(ok=True, frame=frame, characteristic=ch, group=meta[0], symbol=meta[2], zone_mm=R.num(_g(row, 'zone_mm')),
               zone_shape=_g(row, 'zone_shape'), modifier=mod, datums=[_g(_row(manager, 'TolDatum', d), 'letter') or d
                                                                         for d in datums],
               basis='IS 8000-1:1985 Table 1 and %s' % meta[3], units='mm')
    if mod:
        vs = R.virtual_size(_size(manager, _g(row, 'size_ref')), _g(row, 'zone_mm'), mod)
        out['virtual'] = vs
        if not vs['ok']:
            problems.append('virtual size unknown: %s' % vs['why'])
    unknown = [p for p in problems if p.startswith(('no tolerance zone', 'virtual size unknown'))]
    out.update(verdict='fails' if len(problems) > len(unknown) else 'unknown' if unknown else 'passes',
               problems=problems)
    return out


@read_only
def tol_bonus(manager=None, frame='', actual_mm=None):
    row, err = _frame(manager, frame)
    if err:
        return err
    mod = _g(row, 'material_modifier')
    if not mod:
        return dict(ok=True, verdict='passes', allowed_zone_mm=R.num(_g(row, 'zone_mm')), bonus_mm=0.0,
                    why='no MMC / LMC on this frame: the zone does not grow with size', units='mm')
    return dict(R.bonus(_size(manager, _g(row, 'size_ref')), _g(row, 'zone_mm'), actual_mm, mod), units='mm')


def _link(manager, link):
    s = 1 if link.get('sign', 1) >= 0 else -1
    if link.get('size_ref'):
        z = _size(manager, link['size_ref'])
        if not z['ok']:
            return None, 'link %s: %s' % (link.get('ref') or link['size_ref'], z['why'])
        mid = (z['max_mm'] + z['min_mm']) / 2.0
        h = (z['max_mm'] - z['min_mm']) / 2.0
        return dict(sign=s, nominal_mm=mid, plus_mm=h, minus_mm=h), None
    n, p, m = R.num(link.get('nominal_mm')), R.num(link.get('plus_mm')), R.num(link.get('minus_mm'))
    if n is None or p is None or m is None or p < 0 or m < 0:
        return None, 'link %s: needs nominal_mm and non-negative plus_mm / minus_mm' % (link.get('ref') or '?')
    return dict(sign=s, nominal_mm=n, plus_mm=p, minus_mm=m), None


@read_only
def tol_stack_check(manager=None, stack=''):
    row = _row(manager, 'TolStack', stack)
    if row is None:
        return dict(ok=False, verdict='refused', why='no TolStack %r' % stack)
    links, why = [], []
    for l in loads(_g(row, 'links_json'), []):
        v, err = _link(manager, l if isinstance(l, dict) else {})
        (why.append(err) if err else links.append(v))
    if why or not links:
        return dict(ok=False, verdict='unknown', why='; '.join(why) or 'no links', units='mm')
    r = R.stack(links)
    method = _g(row, 'method') or 'worst-case'
    lo, hi = (r['rss_min_mm'], r['rss_max_mm']) if method == 'rss' else (r['worst_min_mm'], r['worst_max_mm'])
    rmin, rmax = R.num(_g(row, 'requirement_min_mm')), R.num(_g(row, 'requirement_max_mm'))
    fails = [x for x in (('below the minimum %.4f mm' % rmin) if rmin is not None and lo < rmin else '',
                         ('above the maximum %.4f mm' % rmax) if rmax is not None and hi > rmax else '') if x]
    verdict = 'fails' if fails else 'passes' if (rmin is not None or rmax is not None) else 'unknown'
    return dict(ok=True, verdict=verdict, method=method, closing_min_mm=lo, closing_max_mm=hi,
                why='; '.join(fails) or ('' if verdict == 'passes' else 'no requirement on the closing dimension'),
                from_datum=_g(row, 'from_datum_ref'), units='mm', **r)


@read_only
def tol_sources(manager=None):
    return dict(ok=True, sources=[{k: _g(r, k) for k in ('name', 'designation', 'title', 'identical_with', 'superseded_by',
                                                          'url', 'sha256', 'access_note')}
                                  for r in _rows(manager, 'TolSource')])


@read_only
def tol_formula_crosscheck(manager=None):
    """IS 919-1 Annex A formulae vs its Table 1 / Table 2 (up to 500 mm). The tables are definitive (Annex A.1);
    a disagreement is reported, never 'fixed'."""
    it_rows, fd_rows = [], []
    for top in T.MAIN_STEPS[:13]:
        for g in range(5, 19):
            f, t = iso286.it_formula(top, g), iso286.standard_tolerance(top, g)
            if t is not None and f is not None:
                it_rows.append((top, g, f, t))
        for letter in ('d', 'e', 'f', 'g', 'h', 'k', 'm', 'n'):
            f = iso286.shaft_formula(letter, top, 6)
            t = T.SHAFT_MAIN[letter][T.MAIN_STEPS.index(top)]
            fd_rows.append((top, letter, f, t))
    it_off = [r for r in it_rows if abs(r[2] - r[3]) > 1e-9]
    fd_off = [r for r in fd_rows if r[2] is None or abs(r[2] - r[3]) > 1e-9]
    return dict(ok=True, it_checked=len(it_rows), it_agree=len(it_rows) - len(it_off),
                it_disagree=[dict(upper_mm=a, grade=b, formula_um=c, table_um=d) for a, b, c, d in it_off],
                deviation_checked=len(fd_rows), deviation_agree=len(fd_rows) - len(fd_off),
                deviation_disagree=[dict(upper_mm=a, letter=b, formula_um=c, table_um=d) for a, b, c, d in fd_off],
                basis=T.CITE['formula'] + ' against ' + T.CITE['it'] + ' and ' + T.CITE['shaft'])
