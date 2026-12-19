"""
@module tolerancing.custom.tol_general_checks

Read-only analyses of gdt-7 (metric only):

  tol_general_tolerance(designation, nominal_mm, kind, length_mm)   ISO 2768 lookups (linear, broken edge, angular,
                                                                    straightness .. runout)
  tol_trapezoid_limits(designation, kind, starts, engagement_mm)    Tr limits (IS 7008-4 = ISO 2903)
  tol_washer_limits(d1, d2, h)                                      IS 5369 precision washer limits
  tol_bearing_series(d, D)                                          the ISO 15 diameter series of a bearing
  tol_constraint_coverage()                                         over mech's features: how many are constrained,
                                                                    by what, and every reason the rest are not
"""
import re

from polariNoCode.analysis_calls import read_only

from tolerancing.custom import gdt_rules as R
from tolerancing.custom.tol_tables import bound as _bound
from tolerancing.custom import iso15, iso2768, iso2903, is5369


@read_only
@_bound
def tol_general_tolerance(manager=None, designation='m', nominal_mm=None, kind='linear', length_mm=None):
    p = iso2768.parse(designation)
    if p is None:
        return dict(ok=False, verdict='refused', why="not an ISO 2768 designation (e.g. 'm', 'mK', 'mK-E')")
    lin, geo, env = p
    n, L = R.num(nominal_mm), R.num(length_mm)
    if kind == 'linear':
        return iso2768.linear(n, lin) if n is not None else dict(ok=False, verdict='unknown', why='give nominal_mm')
    if kind == 'broken-edge':
        return iso2768.broken_edge(n, lin) if n is not None else dict(ok=False, verdict='unknown', why='give nominal_mm')
    if kind == 'angular':
        return iso2768.angular(L, lin) if L is not None else dict(ok=False, verdict='unknown',
                                                                   why='give length_mm (the shorter side)')
    if not geo:
        return dict(ok=False, verdict='refused', why='%r has no ISO 2768-2 class (H, K, L)' % designation)
    return iso2768.geometric(kind, L if L is not None else 0, geo)


@read_only
@_bound
def tol_trapezoid_limits(manager=None, designation='', kind='', starts=None, engagement_mm=None):
    internal = {'internal': True, 'external': False}.get(kind)
    return iso2903.limits(designation, internal, int(R.num(starts) or 1) if starts else None, R.num(engagement_mm))


@read_only
@_bound
def tol_washer_limits(manager=None, d1=None, d2=None, h=None):
    if R.num(d1) is None:
        return dict(ok=False, verdict='unknown', why='give the hole d1 (mm)')
    return is5369.washer(R.num(d1), R.num(d2), R.num(h))


@read_only
@_bound
def tol_bearing_series(manager=None, d=None, D=None):
    s = iso15.diameter_series(d, D)
    return dict(ok=True, d=R.num(d), D=R.num(D), diameter_series=s, iso15_pair=bool(s), basis=iso15.CITE,
                why='' if s else 'no ISO 15 table pairs this bore with this outside diameter')


def _reason(why):
    w = re.sub(r'\d+(\.\d+)?', '#', why or '')
    for key, label in (('names the fit it is for', 'keyed to its mate, own class not stated'),
                       ('clearance hole', 'clearance hole, own class not stated'),
                       ('IS # (= ISO #)', 'clearance hole, own class not stated'),
                       ('not an ISO metric', 'not a metric thread'),
                       ('no drawn diameter', 'no drawn diameter'),
                       ('no tolerance class stated', 'no class stated anywhere')):
        if key in w:
            return label
    return w[:80]


@read_only
@_bound
def tol_constraint_coverage(manager=None):
    from tolerancing.custom.tol_feature_checks import tol_feature_limits
    r = tol_feature_limits(manager, limit=100000)
    if not r.get('ok'):
        return r
    by_source, open_reasons, fails = {}, {}, []
    for x in r['results']:
        if x['verdict'] in ('passes', 'fails'):
            k = x['source'] or '-'
            by_source[k] = by_source.get(k, 0) + 1
            if x['verdict'] == 'fails':
                fails.append(dict(feature=x['feature'], why=x['why']))
        else:
            k = '%s: %s' % (x['verdict'], _reason(x['why']))
            open_reasons[k] = open_reasons.get(k, 0) + 1
    done = sum(by_source.values())
    return dict(ok=True, features=r['features'], constrained=done, open=r['features'] - done,
                constrained_by=dict(sorted(by_source.items(), key=lambda kv: -kv[1])),
                open_by_reason=dict(sorted(open_reasons.items(), key=lambda kv: -kv[1])), fails=fails,
                rows_from=r['rows_from'],
                note='constrained = limits from a row, a standard, a family class, a substitute or a declared '
                     'general tolerance; fails are constrained too (the limits say it does not work)')
