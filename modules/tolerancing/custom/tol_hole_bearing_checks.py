"""
@module tolerancing.custom.tol_hole_bearing_checks

Read-only analyses for clearance holes (IS 1821 = ISO 273) and radial bearing rings (IS 5692 = ISO 492), arc gdt
(gdt-5, gdt-6), metric only:

  tol_clearance_hole(thread, series | hole_mm)        the hole of a series (informative limits) or where a drawn hole
                                                      sits, and the room the bolt has
  tol_bearing_limits(d | D, tolerance_class, diameter_series, capped)
  tol_bearing_fit(d, shaft_class, D, housing_class, tolerance_class)
  tol_hole_bearing_crosscheck()                       mech's ISO 273 table against the standard; class 6 inside
                                                      Normal; mech's bearing rings whose dims carry an ISO 286 class;
                                                      mech's clearance holes below the fine series
"""
from tolerancing.custom.tol_tables import bound as _bound
from polariNoCode.analysis_calls import read_only

from tolerancing.custom import gdt_rules as R
from tolerancing.custom import iso273, iso492
from tolerancing.custom import iso273_data as H
from tolerancing.custom import iso492_data as B


@read_only
@_bound
def tol_clearance_hole(manager=None, thread='', series='', hole_mm=None):
    h = R.num(hole_mm)
    if not thread:
        return dict(ok=False, verdict='refused', why="give a thread, e.g. 'M5' or 'M5x0.8-6g'")
    if h is not None:
        cl = iso273.classify(thread, h)
        if not cl['ok']:
            return cl
        return dict(ok=True, units='mm', hole=cl, bolt=iso273.bolt_clearance(thread, h))
    hole = iso273.hole(thread, series or 'medium')
    if not hole['ok']:
        return hole
    return dict(ok=True, units='mm', hole=hole, bolt=iso273.bolt_clearance(thread, series=hole['series']))


@read_only
@_bound
def tol_bearing_limits(manager=None, d=None, D=None, tolerance_class='Normal', diameter_series='', capped=False):
    out = dict(ok=True, units='mm (deviations um)')
    if R.num(d) is not None:
        out['inner'] = iso492.inner(d, tolerance_class, diameter_series)
    if R.num(D) is not None:
        out['outer'] = iso492.outer(D, tolerance_class, diameter_series, capped in (True, 'true', '1', 1))
    if len(out) == 2:
        return dict(ok=False, verdict='unknown', why='give the bore d and / or the outside diameter D (mm)')
    bad = [r for r in (out.get('inner'), out.get('outer')) if r is not None and not r['ok']]
    return bad[0] if bad else out


@read_only
@_bound
def tol_bearing_fit(manager=None, d=None, shaft_class='', D=None, housing_class='', tolerance_class='Normal'):
    return iso492.bearing_fit(R.num(d), shaft_class, R.num(D), housing_class, tolerance_class)


def mech_iso273_agreement():
    """mech's fit_checks ISO_273_CLEARANCE rows against the standard's table."""
    try:
        from mech.custom.fit_checks import ISO_273_CLEARANCE
    except ImportError:
        return dict(ok=False, verdict='unknown', why='mech is not loaded')
    agree, differ = [], []
    for d, row in sorted(ISO_273_CLEARANCE.items()):
        std = iso273.row(d)
        (agree if std is not None and all(abs(a - b) < 1e-9 for a, b in zip(row, std)) else differ).append(
            dict(d=d, mech=list(row), standard=list(std) if std else None))
    missing = [d for d in H.CLEARANCE if all(abs(d - k) > 1e-9 for k in ISO_273_CLEARANCE)]
    return dict(ok=True, rows=len(ISO_273_CLEARANCE), agree=len(agree), differ=differ,
                standard_rows_mech_lacks=sorted(missing), basis=H.CITE)


def class6_inside_normal():
    """every class 6 value is no wider than Normal's in the same row and column (transcription check)."""
    bad = []
    for name, table in (('inner', B.INNER), ('outer', B.OUTER)):
        normal = {(r[0], r[1]): r for r in table['Normal']}
        for r in table['6']:
            n = normal.get((r[0], r[1]))
            if n is None:
                bad.append('%s %s-%s: no Normal row' % (name, r[0], r[1]))
                continue
            for i, (a, b) in enumerate(zip(r[2:], n[2:]), 2):
                if a is None or b is None:
                    continue
                if abs(a) > abs(b):
                    bad.append('%s %s-%s column %d: class 6 %s wider than Normal %s' % (name, r[0], r[1], i, a, b))
    rows = len(B.INNER['6']) + len(B.OUTER['6'])
    return dict(ok=not bad, rows=rows, problems=bad)


@read_only
@_bound
def tol_hole_bearing_crosscheck(manager=None):
    from tolerancing.custom.tol_feature_checks import tol_feature_limits
    feats = tol_feature_limits(manager, limit=100000)
    conflicts, below_fine = [], []
    for r in feats.get('results', []) if feats.get('ok') else []:
        if r.get('conflict'):
            conflicts.append(r['feature'])
        ch = r.get('clearance_hole') or {}
        if ch.get('position') == 'below-fine':
            below_fine.append(dict(feature=r['feature'], key=r['key'], d_mm=r['d_mm'],
                                   fine_mm=ch['series_mm']['fine'],
                                   bolt_room_min_mm=(r.get('bolt_room') or {}).get('min_clearance_mm')))
    return dict(ok=True, mech_iso273=mech_iso273_agreement(), class6_inside_normal=class6_inside_normal(),
                bearing_rings_with_an_iso286_class=dict(count=len(conflicts), features=conflicts),
                clearance_holes_below_fine=sorted(below_fine, key=lambda x: (x['bolt_room_min_mm'] is None,
                                                                             x['bolt_room_min_mm'])),
                rows_from=feats.get('rows_from', ''))
