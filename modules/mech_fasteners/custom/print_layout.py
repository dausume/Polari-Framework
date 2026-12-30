"""
@module mech_fasteners.custom.print_layout

Which way to lay a printed part, its strands and its threaded holes, from rows (layer_angle does the mechanics).
"""
import math
import json

from mech_fasteners.custom import layer_angle as L, printed_screw as P
from mech_fasteners.custom.fasteners import _f, _g, _j, _rows, _yes, row
from mech_fasteners.custom.printed_screws import COARSE, rule as _rule, steady_stress

KEYS = {'along': 'pull_along_strands', 'across': 'pull_across_strands', 'layers': 'pull_standing', 'shear_in': 'shear_in_layer',
        'shear_between': 'shear_between_layers'}
FACES = {'+x': (1, 0, 0), '-x': (-1, 0, 0), '+y': (0, 1, 0), '-y': (0, -1, 0), '+z': (0, 0, 1), '-z': (0, 0, -1)}


def grain(manager, plastic=''):
    """the five direction strengths of a product. Only a product tested in every direction has them; another takes that one's,
    lowered so that its strength across the layers is its own (or, unnamed or untested, the lowest of any product)"""
    rows = _rows(manager, 'MechPrintedPlastic')
    full = next((r for r in rows if all(_j(_g(r, 'strengths_json')).get(k) for k in KEYS.values())), None)
    if full is None:
        return None, None, 'no plastic is held with its strength in every direction'
    T = {k: float(_j(_g(full, 'strengths_json'))[v]) for k, v in KEYS.items()}
    if plastic == _g(full, 'name'):
        return T, dict(whose=plastic, scaled_by=1.0), None
    own = next((r for r in rows if _g(r, 'name') == plastic), None) if plastic else None
    mine = _j(_g(own, 'strengths_json')).get('pull_standing') if own is not None else None
    if mine is None:
        mine, who = min((float(_j(_g(r, 'strengths_json'))['pull_standing']), _g(r, 'name')) for r in rows
                        if _j(_g(r, 'strengths_json')).get('pull_standing'))
        note = 'borrowed: the lowest strength across layers held is %s\'s' % who
    else:
        note = 'its own strength across the layers'
    k = min(1.0, float(mine) / T['layers'])
    out = {a: v * k for a, v in T.items()}
    # shear between layers: its own test, else the lowest anybody measured (a fitted figure is no test)
    sh = _j(_g(own, 'strengths_json')).get('shear_between_layers') if own is not None else None
    low = [(float(_j(_g(r, 'strengths_json'))['shear_between_layers']), _g(r, 'name')) for r in rows if _j(_g(r, 'strengths_json')).get('shear_between_layers')]
    shear, whose = (float(sh), plastic) if sh is not None else min(low)
    out['shear_between'] = shear if sh is not None else min(shear, out['shear_between'])
    return out, dict(whose=_g(full, 'name'), scaled_by=k, why=note, shear_between_layers_from=whose), None


def limits(manager, K, plastic, steady, years, warm):
    T, who, why = grain(manager, plastic)
    if why:
        return None, None, why
    if not steady:
        return T, dict(grain=who, margin=K['margin_short'], load='short'), None
    s = steady_stress(manager, years, warm, plastic)
    if s['stress_mpa'] is None:
        return None, None, s['why']
    a = K['grain_steady']
    U, k = L.steady(T, min(1.0, s['stress_mpa'] / T['along']), (a['along_h'] / a['at_45_h']) ** (1.0 / s['power']))
    return U, dict(grain=who, margin=K['margin_long'], load='steady for %g years at up to %g C' % (years, warm), steady=s,
                   grain_counts_more_by=k), None


def print_lay(manager=None, points='', faces='', pattern='', steady='', tilt='', hours_a_day='', plastic='',
              years='', warmest_c='', rule='', **_):
    """analysis mech-print-lay"""
    K, why = _rule(manager, rule)
    if why:
        return dict(ok=False, refusal=why)
    try:
        Q = _j(points) if isinstance(points, str) else points
        A = (_j(faces) if isinstance(faces, str) and faces.strip().startswith('[') else [x.strip() for x in str(faces or '').split(',') if x.strip()])
    except ValueError as e:
        return dict(ok=False, refusal='not JSON: %s' % e)
    if not isinstance(Q, list) or not Q:
        return dict(ok=False, refusal='points not stated: [{point, xx, yy, zz, xy, yz, zx}] in MPa, in the part\'s own frame')
    bad = [x for x in A if x not in FACES]
    if bad:
        return dict(ok=False, refusal='%s: not one of %s' % (bad, sorted(FACES)))
    if pattern and pattern not in L.PATTERNS:
        return dict(ok=False, refusal='no strand pattern %r (%s)' % (pattern, ', '.join(L.PATTERNS)))
    st = _yes(steady, True)
    day = 24.0 if hours_a_day in (None, '') else _f(hours_a_day)
    if not 0 < day <= 24:
        return dict(ok=False, refusal='hours_a_day is between 0 and 24, not %g' % day)
    T, how, why = limits(manager, K, plastic, st, (_f(years) or K['years']) * day / 24.0, _f(warmest_c) if warmest_c not in (None, '') else K['warmest_c'])
    if why:
        return dict(ok=False, refusal=why)
    S = [L.signs(q) for q in Q]
    names = [q.get('point') or 'point %d' % (i + 1) for i, q in enumerate(Q)]
    m = how['margin']

    def judged(up, pat):
        u, k, per, a = L.best_strands(S, up, pat, T)
        return dict(pattern=pat, strands_deg=a, used=u * m, holds=u * m <= 1.0, has_room=u * m <= K['use_at_most'],
                    more_load_it_takes=1.0 / (u * m) if u else None, worst=names[k], points={n: p * m for n, p in zip(names, per)})
    pats = [pattern] if pattern else list(L.PATTERNS)
    out = []
    for f in dict.fromkeys(x[1] for x in (A or sorted(FACES))):                    # up and down are the same grain
        for p in pats:
            out.append(dict(build=f, **judged(FACES['+' + f], p)))
    out.sort(key=lambda r: r['used'])
    free = None
    if _yes(tilt, True):
        p = pattern or 'crossed'
        u, up = min(((L.best_strands(S, d, p, T)[0], d) for d in L.ups(15)), key=lambda x: x[0])
        flat = min((r['used'] for r in out if r['pattern'] == p), default=None)
        free = dict(pattern=p, build_direction=[round(x, 3) for x in up], used=u * m, best_face_used=flat,
                    gain=None if not flat else flat / (u * m) if u else None,
                    what='the best of all tilts in steps of 15 degrees; a tilted part stands on supports')
    return dict(ok=True, use_at_most=K['use_at_most'], best=out[0], worst=out[-1], ways=out, tilted=free, strengths_mpa=T, how=how, rule=K['name'],
                basis='MODEL: the Hill rule on the stresses given; used = share of the strength x the margin (1 = all of it). Held '
                      'against bars pulled at seven angles in two planes: 3 % off on average, 7 % at most',
                not_modelled=['stresses not given, and peaks at corners', 'which way needs supports (say which faces it can lie on)',
                              'the outline\'s own strands at an edge (pattern outline takes them as following the pull)',
                              'steady pressing: taken as pulling'])


def print_strategies(manager=None, acts_on='', plain_printer='', **_):
    """analysis mech-print-strategies. Dustin 2026-12-30: "we do not want to use any that are patented", "only open source or expired".
    """
    out, shut = [], []
    for r in _rows(manager, 'MechPrintStrategy'):
        g = _j(_g(r, 'gain_json'))
        if (acts_on and _g(r, 'acts_on') not in (acts_on, 'any')) or (_yes(plain_printer, False) and _g(r, 'plain_printer') != 'yes'):
            continue
        if _g(r, 'patent'):
            shut.append(dict(strategy=_g(r, 'name'), what=_g(r, 'display_name'), patent=_g(r, 'patent')))
            continue
        out.append(dict(strategy=_g(r, 'name'), what=_g(r, 'display_name'), change=g.get('change'), test=g.get('test'), costs=_g(r, 'costs'),
                        plain_printer=_g(r, 'plain_printer'), advice=_g(r, 'advice'), source=_g(r, 'source')))
    out.sort(key=lambda r: ('use try avoid'.split().index(r['advice'].split(':')[0].split()[0]), -(r['change'] or 0.0)))
    return dict(ok=True, strategies=out, not_used_patented=shut, patents='looked up for offset walls and plugs through layers only; the '
                'others are ordinary slicer and laying choices, for which no search was made', basis='each gain as its own paper measured it, on its own plastic and printer: gains do not add up or carry '
                                               'over; a test bar of the filament at hand settles it')


def print_angle_curve(manager=None, plastic='', steady='', years='', warmest_c='', rule='', **_):
    """analysis mech-print-angle-curve"""
    K, why = _rule(manager, rule)
    if why:
        return dict(ok=False, refusal=why)
    st = _yes(steady, False)
    T, how, why = limits(manager, K, plastic, st, _f(years) or K['years'], _f(warmest_c) if warmest_c not in (None, '') else K['warmest_c'])
    if why:
        return dict(ok=False, refusal=why)
    rows = [dict(angle_deg=a, turned_across_layers_mpa=L.pull_strength(T, a, 'layers'), turned_in_layer_mpa=L.pull_strength(T, a, 'strands'),
                 crossed_strands_mpa=min(L.pull_strength(T, a, 'strands'), L.pull_strength(T, 90 - a, 'strands'))) for a in range(0, 91, 15)]
    tests = [dict(plastic=_g(r, 'name'), source=_g(r, 'source'), **_j(_g(r, 'angles_json'))) for r in _rows(manager, 'MechPrintedPlastic')
             if _j(_g(r, 'angles_json'))]
    return dict(ok=True, rows=rows, strengths_mpa=T, how=how, measured=tests, basis='MODEL: the Hill rule; before any margin')


def printed_nut(manager=None, d_mm='', pitch_mm='', outer_mm='', height_mm='', gap_mm='', plastic='', file='', form='', detail='',
                shape='', rule='', **_):
    """analysis mech-printed-nut: a printed nut, or a printed thread in a wall, both ways through the layers, against the screw that goes in"""
    from mech_fasteners.custom.printed_screws import judge
    K, why = _rule(manager, rule)
    if why:
        return dict(ok=False, refusal=why)
    d = _f(d_mm)
    if d is None:
        return dict(ok=False, refusal='d_mm not stated: which thread size?')
    p = _f(pitch_mm) or COARSE.get(d)
    if p is None:
        return dict(ok=False, refusal='no coarse pitch held for M%g: state pitch_mm' % d)
    T, who, why = grain(manager, plastic)
    if why:
        return dict(ok=False, refusal=why)
    s, h = _f(outer_mm) or K['nut_flats_of_size'] * d, _f(height_mm) or K['nut_height_of_size'] * d
    gap = _f(gap_mm) if gap_mm not in (None, '') else K['gap_mm']
    shape = shape or 'hex'
    if shape not in ('hex', 'square'):
        return dict(ok=False, refusal='a nut is hex or square, not %r' % shape)
    try:
        t = P.thread_dims(d, p, gap)
        ways = {r: L.threaded_hole(t, h, s, T, r) for r in ('through', 'along')}
        scr, _s = judge(manager, K, d, p, 'lying', h, plastic, K['years'], K['warmest_c'], dict(gap_mm=gap))
    except ValueError as e:
        return dict(ok=False, refusal=str(e))
    m = K['margin_short']
    crush = next((float(_j(_g(r, 'strengths_json'))['crush_flat']) for r in _rows(manager, 'MechPrintedPlastic')
                  if _j(_g(r, 'strengths_json')).get('crush_flat')), None)
    turn = None if crush is None else crush * h * s * s / 4.0 * 1e-3 / m
    drawn = {}
    if file and _yes(file):
        from mech_fasteners.custom import screw_solid as W
        from mech_fasteners.custom.fasteners import _solid, settings
        G, why = settings(manager, '', detail)
        if why or form not in ('', None, 'glb', 'stl'):
            return dict(ok=False, refusal=why or 'a file is glb or stl, not %r' % form)
        solid = _solid(W.nut_rings(d, p, gap, s, h, G['points_round'], G['rings_per_pitch'], shape), 'printed-nut-M%g-%gx%g%s' % (d, s, h, '-square' if shape == 'square' else ''), 'printed nut',
                       manager, 'pla', '', G, [], True, through=True, form=form or 'glb')
        if not solid.get('ok'):
            return solid
        drawn = dict(file=solid['file'], mass_g=solid['mass_g'], volume_mm3=solid['volume_mm3'])
    return dict(ok=True, **drawn, size='M%gx%g' % (d, p), across_flats_mm=s, shape=shape, across_corners_mm=s * (math.sqrt(2.0) if shape == 'square' else 2 / P.SQ3), height_mm=h, hole_minor_mm=t['nut_minor'],
                wall_mm=ways['through']['wall_mm'], ways=ways, screw_breaks_at_n=scr['breaking_pull_n'],
                stronger_than_its_screw={r: w['breaking_pull_n'] > scr['breaking_pull_n'] for r, w in ways.items()},
                slot_keeps_it_from_turning_nm=turn, lay='through', lay_why='flat on the bed: its outline strands run round the hole, and it '
                'needs no support; the other way holds too where the wall is as thick', grain=who, rule=K['name'],
                basis='MODEL: thread shear and a thick ring opened by the thread\'s wedge; slot: the flats of the nut crush, over the margin')
