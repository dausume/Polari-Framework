"""
@module tolerancing.custom.tol_feature_rules

The gdt-7 rules that close what the standards alone left open for mech's features (tol_feature_checks.resolve
calls them in order; each returns a result dict or None to pass on):

  tapped_hole        a bore whose dims carry 'tap' is a tap drill: after tapping it is that M thread (6H, IS 14962-1
                     clause 5.2), and the drill must lie within the thread's D1 limits (a tap does not cut the minor
                     diameter) - a drill above D1 max leaves a shallower thread than 6H allows: fails
  trapezoidal        a Tr thread (IS 7008-4 = ISO 2903), starts from the variant; no class = the recommended 7H / 7e
  washer             ISO 7089 / 7093 washers: IS 5369 precision grade as the free stand-in for product grade A
  family_class       a family whose standard reads 'ISO 286 <class>' (mech's rods: h6) gives its shafts that class
  general            a TolGeneralTolerance row for the variant or family: ISO 2768 linear class, or the process
                     capability (measured / cited) of the process that makes it
"""
import re

from tolerancing.custom import gdt_rules as R
from tolerancing.custom import iso273, iso965, iso2768, iso2903, is5369
from tolerancing.custom.tol_checks import _g, _rows, capability_tolerance
from tolerancing.objects.tol._shared import loads

_FAMILY_CLASS = re.compile(r'^ISO 286 ([A-Za-z]{1,2}\d{1,2})$')
WASHER_STANDARDS = ('ISO 7089', 'ISO 7093-1', 'ISO 7093')


def _size(d, lo, hi, kind, basis):
    hole = kind == 'bore'
    return dict(ok=True, nominal_mm=d, max_mm=round(hi, 6), min_mm=round(lo, 6), kind='hole' if hole else 'shaft',
                mms_mm=round(lo if hole else hi, 6), lms_mm=round(hi if hole else lo, 6), basis=basis)


def tapped_hole(out, kind, dims):
    tap = R.num(dims.get('tap')) if isinstance(dims, dict) else None
    d = R.num(dims.get('d')) if isinstance(dims, dict) else None
    if kind != 'bore' or tap is None or d is None:
        return None
    th = iso965.limits('M%g' % tap, True)
    if not th['ok']:
        return dict(out, source='', verdict='unknown', why='tap M%g: %s' % (tap, th.get('why', '')))
    lo, hi = th['limits_mm']['D1_min'], th['limits_mm']['D1_max']
    des = 'M%gx%g-%s' % (th['d'], th['pitch'], th['tolerance_class'])
    if d > hi + 1e-9:
        return dict(out, source='standard', thread=th, verdict='fails',
                    why='tap drill %g mm for %s is above D1 max %g mm: the tapped thread would be shallower than %s '
                        'allows (a tap does not cut the minor diameter; IS 14962-1 Table 3 T_D1)' % (d, des, hi,
                                                                                                    th['tolerance_class']))
    if d < lo - 1e-9:
        return dict(out, source='standard', thread=th, verdict='fails',
                    why='tap drill %g mm for %s is below D1 min %g mm: the tap would have to cut the minor '
                        'diameter' % (d, des, lo))
    return dict(out, source='standard', thread=th, verdict='passes',
                why='tap drill for %s: %g mm lies within D1 %g .. %g mm; once tapped the feature is that thread (no '
                    'class stated: 6H by IS 14962-1 clause 5.2)' % (des, d, lo, hi))


def trapezoidal(out, key, role, variant, internal_roles):
    if not str(key or '').startswith('Tr'):
        return None
    vd = loads(_g(variant, 'dims_json'), {}) if variant is not None else {}
    starts = int(vd.get('starts') or 1) if isinstance(vd, dict) else 1
    pitch = R.num(vd.get('pitch')) if isinstance(vd, dict) else None
    m = re.match(r'^Tr(\d+(?:\.\d+)?)x', key)
    des = 'Tr%sx%g(P%g)' % (m.group(1), (pitch or 0) * starts, pitch) if m and pitch else key
    r = iso2903.limits(des, role in internal_roles, starts)
    if not r['ok']:
        return dict(out, source='', verdict=r['verdict'], why=r['why'])
    return dict(out, source='standard', trapezoid=r, verdict='passes',
                why='%s%s' % (r['basis'], '; ' + r['assumed'] if r['assumed'] else ''))


def washer(out, kind, dims, family):
    if kind != 'bore' or family is None or _g(family, 'standard') not in WASHER_STANDARDS:
        return None
    d1 = R.num(dims.get('d1')) if isinstance(dims, dict) else None
    if d1 is None:
        return None
    w = is5369.washer(d1, dims.get('d2'), dims.get('h'))
    if not w['ok']:
        return dict(out, source='', verdict=w['verdict'], why=w['why'])
    room = iso273.bolt_clearance(out['key'], w['d1']['min_mm'])
    why = ('%s, precision grade, as the free stand-in for %s product grade A (its own reference ISO 4759-3 is not in '
           'the free set): hole %s %g .. %g mm' % (w['basis'], _g(family, 'standard'), w['d1']['zone'],
                                                   w['d1']['min_mm'], w['d1']['max_mm']))
    if room.get('ok') and room['verdict'] == 'fails':
        return dict(out, source='substitute', washer=w, bolt_room=room, verdict='fails', why=why + '; ' + room['why'])
    return dict(out, source='substitute', washer=w, bolt_room=room, verdict='passes',
                size=_size(d1, w['d1']['min_mm'], w['d1']['max_mm'], 'bore', w['basis']),
                why=why + ('; bolt room %g .. %g mm' % (room['min_clearance_mm'], room['max_clearance_mm'])
                           if room.get('ok') else ''))


def family_class(out, kind, d, family):
    m = _FAMILY_CLASS.match(str(_g(family, 'standard') or '')) if family is not None else None
    if not m or d is None:
        return None
    cls = m.group(1)
    want = 'shaft' if kind == 'shaft' else 'hole'
    r = R.size_limits(d, cls, kind=want)
    if not r['ok'] or (cls[0].islower() != (want == 'shaft')):
        return None
    return dict(out, source='family', size=r, verdict='passes',
                why='the part family declares %s (mech: %s)' % (_g(family, 'standard'),
                                                                 (_g(family, 'notes') or '')[:120]))


def general_row(manager, variant, family):
    rows = _rows(manager, 'TolGeneralTolerance')
    vname = _g(variant, 'name') if variant is not None else None
    fname = _g(family, 'name') if family is not None else None
    return (next((r for r in rows if _g(r, 'scope') == 'variant' and _g(r, 'scope_ref') == vname), None)
            or next((r for r in rows if _g(r, 'scope') == 'family' and _g(r, 'scope_ref') == fname), None))


def general(out, manager, kind, d, row):
    if row is None or d is None or d <= 0:
        return None
    name = _g(row, 'name')
    if _g(row, 'capability_ref'):
        t, where = capability_tolerance(manager, _g(row, 'capability_ref'))
        if t is None:
            return dict(out, source='', verdict='unknown', general=name,
                        why='general tolerance %s: %s' % (name, where))
        basis = '%s holds +/- %g mm (%s), declared for this part by %s' % (_g(row, 'capability_ref'), t, where, name)
    else:
        p = iso2768.parse(_g(row, 'iso2768'))
        if p is None or not p[0]:
            return dict(out, source='', verdict='unknown', general=name,
                        why='general tolerance %s: %r has no ISO 2768-1 linear class' % (name, _g(row, 'iso2768')))
        r = iso2768.linear(d, p[0])
        if not r['ok']:
            return dict(out, source='', verdict=r['verdict'], general=name, why=r['why'])
        t, basis = r['plus_minus_mm'], 'ISO 2768-%s: %s, declared by %s' % (p[0], r['basis'], name)
    size = _size(d, d - t, d + t, kind, basis)
    res = dict(out, source='general', general=name, size=size, verdict='passes', why=basis)
    if kind == 'bore' and re.match(r'^M\d', out.get('key') or ''):
        room = iso273.bolt_clearance(out['key'], size['min_mm'])
        res['bolt_room'] = room
        if room.get('ok') and room['verdict'] == 'fails':
            res.update(verdict='fails', why='%s; at its smallest (%g mm) %s' % (basis, size['min_mm'], room['why']))
        elif room.get('ok'):
            res['why'] = '%s; bolt room at the smallest hole %g .. %g mm' % (basis, room['min_clearance_mm'],
                                                                            room['max_clearance_mm'])
    return res
