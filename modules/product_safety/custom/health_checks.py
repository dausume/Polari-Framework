"""
@module product_safety.custom.health_checks

Read-only questions about the health of materials: the sheet of one material, and what is still unknown or unconfirmed.
"""
from polariNoCode.analysis_calls import read_only

from product_safety.custom.safety_checks import _rows
from product_safety.objects.safety._shared import LEVELS, ROUTES, size_class


def _sheet(f, risks):
    by = {r.route: r for r in risks if r.form_ref == f.name}
    routes = {t: dict(level=by[t].level, standing=by[t].standing, why=by[t].why, source=by[t].source, confirmedBy=by[t].confirmed_by,
                      airLimit=None if by[t].air_limit in (None, '') else float(by[t].air_limit), unit=by[t].air_limit_unit,
                      limitNote=by[t].air_limit_note, limitStanding=by[t].air_limit_standing) if t in by else dict(level='unknown', standing='not rated') for t in ROUTES}
    known = [r['level'] for r in routes.values() if r['level'] != 'unknown']
    return dict(material=f.material_ref, form=f.form, title=f.title, finestUm=None if f.finest_um in (None, '') else float(f.finest_um),
                inAir=size_class(f.finest_um) if f.form in ('powder', 'beads') else 'not a powder', dustWhenWorn=f.dust_when_worn,
                worst=max(known, key=LEVELS.index) if known else 'unknown', routes=routes,
                unknown=[t for t, r in routes.items() if r['level'] == 'unknown'])


@read_only
def material_health(manager, material='', route='', level='', **_):
    """analysis material-health: the sheet of one material ('' = all), or all materials at a level by a route"""
    risks = _rows(manager, 'MaterialRisk')
    out = {f.name: _sheet(f, risks) for f in _rows(manager, 'MaterialForm') if not material or f.material_ref == material}
    if material and not out:
        return {'ok': True, 'material': material, 'note': 'not rated: nobody has looked, which is not safe'}
    if route:
        if route not in ROUTES:
            return {'ok': False, 'error': "route '%s' is not one of %s" % (route, ', '.join(ROUTES))}
        out = {n: s for n, s in out.items() if not level or s['routes'][route]['level'] == level}
    return {'ok': True, 'materials': out, 'count': len(out)}


@read_only
def health_gaps(manager, **_):
    """analysis material-health-gaps: how well the ratings stand, and which high or moderate ones only rest on judgment"""
    risks = _rows(manager, 'MaterialRisk')
    forms = _rows(manager, 'MaterialForm')
    return {'ok': True, 'ratings': len(risks), 'byStanding': {s: sum(r.standing == s for r in risks) for s in
                                                              ('sourced', 'expected', 'judged', 'confirmed')},
            'notRated': sum(len(_sheet(f, risks)['unknown']) for f in forms),
            'toConfirm': [r.name for r in risks if r.standing in ('expected', 'judged') and r.level in ('moderate', 'high')]}


@read_only
def health_guidance(manager, **_):
    """analysis health-guidance: what the published ratings mean for building the economy. One material can stand under several:
    closed machines = high by breathing, cancer or for the unborn child in a form that gets into the air; care in making = the
    same in a solid, where cutting, burning or wear sets it free; hands off = high on skin or eyes; keep from fire = high by
    fire; catch the dust = powder with a moderate breathing rating; not enough known = breathing or cancer without a rating;
    ordinary care = none of these."""
    risks, out = _rows(manager, 'MaterialRisk'), {}
    for f in _rows(manager, 'MaterialForm'):
        r = {t: x['level'] for t, x in _sheet(f, risks)['routes'].items()}
        air = 'high' in (r['breathing'], r['cancer'], r['reproduction'])
        ways = [w for w, on in (
            ('closed machines', air and f.form not in ('solid', 'beads')), ('care in making', air and f.form in ('solid', 'beads')),
            ('hands off', 'high' in (r['skin'], r['eyes'])), ('keep from fire', r['fire'] == 'high'),
            ('catch the dust', f.form == 'powder' and r['breathing'] == 'moderate'),
            ('not enough known', not air and 'unknown' in (r['breathing'], r['cancer']))) if on] or ['ordinary care']
        for w in ways:
            out.setdefault(w, []).append(f.name)
    return {'ok': True, 'guidance': {k: sorted(v) for k, v in out.items()}, 'count': {k: len(v) for k, v in out.items()},
            'basis': 'published ratings and confirmed judgment; no trials of our own'}
