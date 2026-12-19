"""
@module tolerancing.custom.tol_thread_checks

Read-only analyses for ISO metric screw threads (arc gdt, gdt-2), metric only:

  tol_thread_limits(designation | thread, kind, engagement_mm)   pitch and crest diameter limits (IS 14962-1)
  tol_thread_fit(designation 'M6-6H/6g' | internal, external)    the flank clearance on the pitch diameter
  tol_thread_crosscheck()                                         the clause 13 formulae and the printed ISO 965-2
                                                                  limits against the tables (agreement counts)
A TolFit whose refs name TolThreadTolerance rows is checked here too (tol_fit_check hands it over).
"""
from tolerancing.custom.tol_tables import bound as _bound
from polariNoCode.analysis_calls import read_only

from tolerancing.custom import iso965, iso965_data as T
from tolerancing.custom import gdt_rules as R
from tolerancing.custom.tol_checks import _g, _row


def _kind(kind):
    return {'internal': True, 'external': False}.get(kind)


def row_limits(row):
    """a TolThreadTolerance row -> iso965.limits."""
    return iso965.limits(_g(row, 'designation'), _kind(_g(row, 'kind')), R.num(_g(row, 'engagement_mm')))


@read_only
@_bound
def tol_thread_limits(manager=None, designation='', kind='', engagement_mm=None, thread=''):
    if thread:
        row = _row(manager, 'TolThreadTolerance', thread)
        if row is None:
            return dict(ok=False, verdict='refused', why='no TolThreadTolerance %r' % thread)
        return dict(row_limits(row), thread=thread, feature=_g(row, 'feature_ref'), units='mm')
    return dict(iso965.limits(designation, _kind(kind), R.num(engagement_mm)), units='mm')


def fit_rows(manager, fit_row):
    """a TolFit whose hole_ref / shaft_ref are TolThreadTolerance rows (internal / external)."""
    a = _row(manager, 'TolThreadTolerance', _g(fit_row, 'hole_ref'))
    b = _row(manager, 'TolThreadTolerance', _g(fit_row, 'shaft_ref'))
    if a is None or b is None:
        return dict(ok=False, verdict='unknown', why='a thread fit needs both refs as TolThreadTolerance rows')
    eng = R.num(_g(a, 'engagement_mm'))
    if eng is None:
        eng = R.num(_g(b, 'engagement_mm'))
    out = iso965.fit(_g(a, 'designation'), _g(b, 'designation'), eng)
    need = (R.num(_g(fit_row, 'min_clearance_mm')), R.num(_g(fit_row, 'max_clearance_mm')))
    intent = _g(fit_row, 'intent')
    if out.get('ok') and out.get('verdict') == 'passes':
        why = []
        if intent and out['kind'] != intent:
            why.append('intended %s, the limits give %s' % (intent, out['kind']))
        if need[0] is not None and out['min_clearance_mm'] < need[0]:
            why.append('smallest flank clearance %.4f mm below the required %.4f mm' % (out['min_clearance_mm'], need[0]))
        if need[1] is not None and out['max_clearance_mm'] > need[1]:
            why.append('largest flank clearance %.4f mm above the allowed %.4f mm' % (out['max_clearance_mm'], need[1]))
        if why:
            out = dict(out, verdict='fails', why='; '.join(why))
    return dict(out, fit=_g(fit_row, 'name'), units='mm')


@read_only
@_bound
def tol_thread_fit(manager=None, designation='', internal='', external='', engagement_mm=None):
    if internal or external:
        return dict(iso965.fit(internal, external, R.num(engagement_mm)), units='mm')
    return dict(iso965.fit(designation, '', R.num(engagement_mm)), units='mm')


@read_only
@_bound
def tol_thread_crosscheck(manager=None):
    """clause 13 formulae vs Tables 1, 3-6; and the printed ISO 965-2 coarse limits vs what the tables compute."""
    fv = iso965.formula_values()
    off = [x for x in fv if abs(x[2] - x[3]) > 1e-9]
    printed, bad = 0, []
    for internal, table, keys in ((True, T.ISO965_2_INTERNAL, ('D2_max', 'D2_min', 'D1_max', 'D1_min')),
                                  (False, T.ISO965_2_EXTERNAL, ('d_max', 'd_min', 'd2_max', 'd2_min'))):
        for d, want in table.items():
            r = iso965.limits('M%g' % d, internal)
            got = tuple(r.get('limits_mm', {}).get(k) for k in keys)
            printed += 1
            if not r['ok'] or any(g is None or abs(g - w) > 0.0006 for g, w in zip(got, want)):
                bad.append(dict(thread='M%g' % d, internal=internal, computed=got, printed=want))
    return dict(ok=True, formula_checked=len(fv), formula_agree=len(fv) - len(off),
                formula_disagree=[dict(what=a, at=b, formula_um=c, table_um=d) for a, b, c, d in off],
                printed_checked=printed, printed_agree=printed - len(bad), printed_disagree=bad,
                basis='%s against %s; %s (to its 3 printed decimals)' % (T.CITE['formula'], T.CITE['td2_int'],
                                                                         T.CITE['limits']))
