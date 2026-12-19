"""
@module tolerancing.custom.tol_feature_checks

mech's features read their tolerances (arc gdt, gdt-3). A MechFeature is one place on a part where something lands
(a thread, a bore, a shaft); its `key` is a COMPATIBILITY key - what the mate must match ('M5x0.8', 'bore-8H7') - not
the feature's own size class. So a feature's own limits come, in this order, from:

  1. a TolThreadTolerance / TolSizeTolerance row whose feature_ref names the feature          source 'row'
  2. its own dims_json 'tolerance' (a class such as H7) with dims 'd'                          source 'dims'
  2a. a ring of a radial rolling bearing (its part family: category 'bearing', standard ISO 15): the bore and
     outside diameter by IS 5692:1988 (= ISO 492), Normal class unless the variant states one   source 'standard'
     - a bearing ring is not an ISO 286 class; a dims 'tolerance' on one is reported as a conflict, not used
  3. an ISO metric thread key ('M5x0.8') with no class: medium 6H / 6g, because IS 14962-1
     clause 5.2 says no designated class MEANS that                                          source 'standard'
and otherwise 'unknown' with the reason. A bore or shaft keyed 'bore-8H7' only names the fit it is for: mech's motor
plates key their pilot bore 'bore-22H7' and draw it 22.2 mm (a 0.2 mm printed clearance knob), so a key is never read
as the feature's own class; a drawn d that differs from the keyed size is said. A bore keyed by a screw ('M5x0.8', a
clearance hole) is placed against the IS 1821 (= ISO 273) series and the bolt's room is stated at the drawn size;
its own limits stay unknown (the standard's H12 / H13 / H14 are informative) - and a drawn hole smaller than the
largest bolt fails. A washer's hole is set by its own product standard (ISO 7089 / 7093, not in the free set), which
is said. Tr / Unified threads are other standards (refused).

  tol_feature_limits(feature | variant)   each feature's limits and where they came from
  tol_feature_fit(feature_a, feature_b)   two mating features: the fit (threads on the pitch diameter)

Rows: the live MechFeature table when the manager holds it, else mech's catalog seed; neither -> unknown.
"""
import re

from polariNoCode.analysis_calls import read_only

from tolerancing.custom import gdt_rules as R
from tolerancing.custom.tol_tables import bound as _bound
from tolerancing.custom import iso15, iso273, iso492, iso965
from tolerancing.custom import tol_feature_rules as FR
from tolerancing.custom.tol_checks import _g, _rows
from tolerancing.objects.tol._shared import loads

_BORE_KEY = re.compile(r'^bore-(\d+(?:\.\d+)?)([A-Za-z]{1,2}\d{1,2})$')
_M_KEY = re.compile(r'^M\d+(?:\.\d+)?x\d+(?:\.\d+)?$')
INTERNAL_ROLES = ('female', 'socket')
LIMIT = 200


def _features(manager):
    tables = getattr(manager, 'objectTables', None) if manager is not None else None
    if tables is not None and 'MechFeature' in tables:
        return list((tables.get('MechFeature') or {}).values()), 'MechFeature table'
    try:
        from mech.mech_catalog_seed import SEED_FEATURES
    except ImportError:
        return [], 'no MechFeature rows (mech is not loaded)'
    return list(SEED_FEATURES), 'mech catalog seed'


def _families(manager):
    """variant name -> its part family row (live tables first, else mech's catalog seed)."""
    tables = getattr(manager, 'objectTables', None) if manager is not None else None
    if tables is not None and 'MechPartVariant' in tables and 'MechPartFamily' in tables:
        variants = list((tables.get('MechPartVariant') or {}).values())
        families = list((tables.get('MechPartFamily') or {}).values())
    else:
        try:
            from mech.mech_catalog_seed import SEED_PART_FAMILIES as families, SEED_PART_VARIANTS as variants
        except ImportError:
            return {}
    fam = {_g(f, 'name'): f for f in families}
    return {_g(v, 'name'): (v, fam.get(_g(v, 'family_ref'))) for v in variants}


def _is_radial_bearing(family):
    return family is not None and _g(family, 'category') == 'bearing' and _g(family, 'standard') == 'ISO 15'


def _bearing(out, kind, d, variant, dims_cls):
    vd = loads(_g(variant, 'dims_json'), {}) if variant is not None else {}
    stated = vd.get('tolerance_class') if isinstance(vd, dict) else None
    c = stated or 'Normal'
    series = iso15.diameter_series(vd.get('id'), vd.get('od')) if isinstance(vd, dict) else ''
    r = iso492.inner(d, c, series) if kind == 'bore' else iso492.outer(d, c, series)
    if not r['ok']:
        return dict(out, source='', verdict=r['verdict'], why=r['why'])
    lo = r.get('mean_bore_min_mm', r.get('mean_od_min_mm'))
    hi = r.get('mean_bore_max_mm', r.get('mean_od_max_mm'))
    why = '%s ring of a radial bearing: %s class %s%s' % (
        'inner' if kind == 'bore' else 'outer', r['basis'], c,
        '' if stated else ' (no class stated by the variant: Normal, the widest class, is assumed)')
    why += ('; ISO 15 diameter series %s (%s) picks V_dp' % (series, iso15.CITE) if series else
            '; %s x %s is not an ISO 15 boundary pair (IS 5669), so V_dp stays unknown' % (vd.get('id'), vd.get('od')))
    res = dict(out, source='standard', bearing=r, verdict='passes', why=why,
               size=dict(ok=True, nominal_mm=d, max_mm=hi, min_mm=lo, kind='hole' if kind == 'bore' else 'shaft',
                         mms_mm=lo if kind == 'bore' else hi, lms_mm=hi if kind == 'bore' else lo, basis=r['basis']))
    if dims_cls:
        h = R.size_limits(d, dims_cls, kind='hole' if kind == 'bore' else 'shaft')
        res['conflict'] = ('mech\'s dims say %s (%s .. %s mm); a bearing ring is held to IS 5692 (%s .. %s mm), '
                           'not an ISO 286 class - the dims class is not used'
                           % (dims_cls, h.get('min_mm'), h.get('max_mm'), lo, hi))
    return res


def _clearance_hole(out, key, d, family):
    washer = family is not None and _g(family, 'category') == 'fastener'
    cl = iso273.classify(key, d) if d is not None and d > 0 else None
    if cl is None or not cl['ok']:
        return dict(out, source='', verdict='unknown',
                    why='a clearance hole for %s: %s' % (key, 'no drawn diameter' if cl is None else cl['why']))
    room = iso273.bolt_clearance(key, d)
    where = ('IS 1821 (= ISO 273) %s series' % cl['series']) if cl['series'] else (
        'IS 1821 (= ISO 273): %s (fine %g / medium %g / coarse %g)' % (
            cl['position'], cl['series_mm']['fine'], cl['series_mm']['medium'], cl['series_mm']['coarse']))
    if room['ok'] and room['verdict'] == 'fails':
        return dict(out, source='standard', verdict='fails', clearance_hole=cl, bolt_room=room,
                    why='%s; %s' % (where, room['why']))
    own = ('a washer\'s hole is set by its product standard (%s, not in the free set)' % _g(family, 'standard')
           if washer else 'its own size class is not stated (the series tolerance fields are informative)')
    return dict(out, source='', verdict='unknown', clearance_hole=cl, bolt_room=room,
                why='%s; bolt room at the drawn size %g .. %g mm; %s' % (
                    where, room.get('min_clearance_mm'), room.get('max_clearance_mm'), own))


def _by_feature(manager, cls, name):
    return next((r for r in _rows(manager, cls) if _g(r, 'feature_ref') == name), None)


def resolve(manager, f, fams=None):
    """one MechFeature -> {feature, kind, role, key, d_mm, source, verdict, limits | why, thread designation}."""
    name, kind, role, key = _g(f, 'name'), _g(f, 'kind'), _g(f, 'role'), _g(f, 'key')
    dims = loads(_g(f, 'dims_json'), {})
    d = R.num(dims.get('d')) if isinstance(dims, dict) else None
    out = dict(feature=name, kind=kind, role=role, key=key, d_mm=d, units='mm')
    th = _by_feature(manager, 'TolThreadTolerance', name)
    if th is not None:
        r = iso965.limits(_g(th, 'designation'), _g(th, 'kind') == 'internal', R.num(_g(th, 'engagement_mm')))
        return dict(out, source='row', row=_g(th, 'name'), thread=r, verdict='passes' if r['ok'] else r['verdict'],
                    why=r.get('why', ''))
    sz = _by_feature(manager, 'TolSizeTolerance', name)
    if sz is not None:
        r = R.size_limits(_g(sz, 'nominal_mm'), _g(sz, 'tolerance_class'), _g(sz, 'upper_dev_um'),
                          _g(sz, 'lower_dev_um'), _g(sz, 'kind'), _g(sz, 'limit'))
        verdict, why = ('passes', '') if r['ok'] else (r['verdict'], r['why'])
        if r['ok'] and d is not None and abs(r['nominal_mm'] - d) > 1e-6:
            verdict, why = 'fails', 'the row\'s nominal %g mm is not the feature\'s d %g mm' % (r['nominal_mm'], d)
        return dict(out, source='row', row=_g(sz, 'name'), size=r, verdict=verdict, why=why)
    fams = _families(manager) if fams is None else fams
    variant, family = fams.get(_g(f, 'variant_ref'), (None, None))
    if kind in ('bore', 'shaft') and _is_radial_bearing(family) and d is not None:
        return _bearing(out, kind, d, variant, dims.get('tolerance') if isinstance(dims, dict) else None)
    if kind == 'thread':
        tr = FR.trapezoidal(out, key, role, variant, INTERNAL_ROLES)
        if tr is not None:
            return tr
        if not _M_KEY.match(key or ''):
            return dict(out, source='', verdict='refused',
                        why='%r is not an ISO metric thread; Unified inch threads: FED-STD-H28/2B is public but its '
                            'limits defer to ASME B1.1 (paid), so they are not restated' % key)
        r = iso965.limits(key, role in INTERNAL_ROLES)
        return dict(out, source='standard', thread=r, verdict='passes' if r['ok'] else r['verdict'],
                    why=r.get('why', '') or 'no class stated: %s %s by IS 14962-1 clause 5.2' % (
                        r.get('tolerance_class', ''), 'internal' if role in INTERNAL_ROLES else 'external'))
    if kind not in ('bore', 'shaft'):
        return dict(out, source='', verdict='unknown', why='a %s feature has no size tolerance in this module' % kind)
    for rule in (FR.tapped_hole(out, kind, dims), FR.washer(out, kind, dims, family)):
        if rule is not None:
            return rule
    size_kind = 'hole' if kind == 'bore' else 'shaft'
    cls = dims.get('tolerance') if isinstance(dims, dict) else None
    if cls and d is not None:
        r = R.size_limits(d, cls, kind=size_kind)
        return dict(out, source='dims', size=r, verdict='passes' if r['ok'] else r['verdict'], why=r.get('why', ''))
    if d is None and isinstance(dims, dict) and dims.get('d1') is not None:
        d = R.num(dims.get('d1'))
        out['d_mm'] = d
    m = _BORE_KEY.match(key or '')
    for rule in (FR.family_class(out, kind, d, family),
                 FR.general(out, manager, kind, d, FR.general_row(manager, variant, family))):
        if rule is not None:
            if m:
                rule['mates_with'] = '%s %s' % (m.group(1), m.group(2))
            return rule
    if m:
        drawn = ''
        if d is not None and abs(float(m.group(1)) - d) > 1e-6:
            drawn = '; drawn d = %g mm, %+.3g mm from the %s mm it is keyed for' % (d, d - float(m.group(1)), m.group(1))
        return dict(out, source='', verdict='unknown', mates_with='%s %s' % (m.group(1), m.group(2)),
                    why='the key %s names the fit it is for (what the mate must match), not this %s\'s own class; '
                        'its own class is not stated%s' % (key, kind, drawn))
    if _M_KEY.match(key or ''):
        return _clearance_hole(out, key, d, family)
    return dict(out, source='', verdict='unknown', why='no tolerance class stated (dims, key or a tolerancing row)')


@read_only
@_bound
def tol_feature_limits(manager=None, feature='', variant='', limit=None):
    rows, where = _features(manager)
    if not rows:
        return dict(ok=False, verdict='unknown', why=where)
    pick = [f for f in rows if (not feature or _g(f, 'name') == feature) and (not variant or _g(f, 'variant_ref') == variant)
            and _g(f, 'kind') in ('thread', 'bore', 'shaft')]
    if feature and not pick:
        return dict(ok=False, verdict='refused', why='no thread / bore / shaft MechFeature %r' % feature)
    fams = _families(manager)
    out = [resolve(manager, f, fams) for f in pick]
    counts = {}
    for r in out:
        k = '%s:%s' % (r['verdict'], r['source'] or '-')
        counts[k] = counts.get(k, 0) + 1
    n = int(R.num(limit) or LIMIT)
    return dict(ok=True, rows_from=where, features=len(out), counts=counts, shown=min(n, len(out)), results=out[:n],
                basis='IS 919-1:1993 tables (sizes); IS 14962-1:2001 tables and clause 5.2 (threads); IS 5692:1988 '
                      '(bearing rings); IS 1821:1987 (clearance holes); IS 7008-4:1999 (Tr threads); IS 5369:1975 '
                      '(washers); IS 2102-1:1993 and declared process capabilities (general tolerances)')


@read_only
@_bound
def tol_feature_fit(manager=None, feature_a='', feature_b=''):
    rows, where = _features(manager)
    by = {_g(f, 'name'): f for f in rows}
    if feature_a not in by or feature_b not in by:
        return dict(ok=False, verdict='refused' if rows else 'unknown',
                    why='; '.join('no MechFeature %r' % x for x in (feature_a, feature_b) if x not in by) or where)
    fams = _families(manager)
    a, b = resolve(manager, by[feature_a], fams), resolve(manager, by[feature_b], fams)
    if a['kind'] == 'thread' and b['kind'] == 'thread':
        inner, outer = (a, b) if a['role'] in INTERNAL_ROLES else (b, a)
        if inner['role'] not in INTERNAL_ROLES or outer['role'] in INTERNAL_ROLES:
            return dict(ok=True, verdict='fails', why='a thread fit needs one internal and one external thread',
                        a=a, b=b)
        if not (inner.get('thread', {}).get('ok') and outer.get('thread', {}).get('ok')):
            return dict(ok=False, verdict='unknown', why='; '.join(x['why'] for x in (inner, outer) if x['why']),
                        a=a, b=b)
        ti, to = inner['thread'], outer['thread']
        des = lambda t: 'M%gx%g-%s' % (t['d'], t['pitch'], t['tolerance_class'])  # noqa: E731
        return dict(iso965.fit(des(ti), des(to)), a=a, b=b, units='mm')
    hole = next((x for x in (a, b) if x['kind'] == 'bore'), None)
    shaft = next((x for x in (a, b) if x['kind'] == 'shaft'), None)
    if hole is None or shaft is None:
        return dict(ok=False, verdict='refused', why='a size fit needs a bore and a shaft (or two threads)', a=a, b=b)
    hs, ss = hole.get('size') or {}, shaft.get('size') or {}
    if not (hs.get('ok') and ss.get('ok')):
        return dict(ok=False, verdict='unknown', why='; '.join('%s: %s' % (x['feature'], x['why']) for x in (hole, shaft)
                                                               if not (x.get('size') or {}).get('ok')), a=a, b=b)
    f = R.fit(hs, ss)
    return dict(f, verdict='passes' if f['ok'] else 'unknown', a=a, b=b, units='mm')
