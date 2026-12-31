"""
@module mech_fasteners.custom.printed_screws

Printed screws from rows: which plastic product, which figures are its own and which are borrowed, the steady stress its tests
allow for years, and the answer in the terms a design needs (printed_screw does the mechanics).
"""
import json
import math

from mech_fasteners.custom import printed_screw as P
from mech_fasteners.custom.fasteners import _f, _g, _j, _rows, _solid, _yes, row, settings

COARSE = {5.0: 0.8, 6.0: 1.0, 8.0: 1.25, 10.0: 1.5, 12.0: 1.75, 16.0: 2.0}           # ISO coarse pitches, as the catalogue screws' rows
HOURS = 8766.0


def rule(manager, name=''):
    R = row(manager, 'MechPrintedScrewRule', name) if name else next(
        (r for r in _rows(manager, 'MechPrintedScrewRule') if _g(r, 'is_default')), None)
    if R is None:
        return None, 'no MechPrintedScrewRule %r' % (name or 'marked as default')
    return dict({k: v['default'] for k, v in _j(_g(R, 'parameters_json')).items()}, name=_g(R, 'name')), None


def strengths(manager, plastic, way):
    """{figure: (MPa, whose, borrowed)} for a product: its own where it has them, else the lowest any product shows"""
    rows = _rows(manager, 'MechPrintedPlastic')
    own = next((r for r in rows if _g(r, 'name') == plastic), None) if plastic else None
    want = {'pull': 'pull_flat' if way == 'lying' else 'pull_standing', 'shear_axis': 'shear_between_layers',
            'shear_twist': 'shear_between_layers', 'crush': 'crush_flat'}
    out = {}
    for k, key in want.items():
        v = _j(_g(own, 'strengths_json')).get(key) if own is not None else None
        if v is not None:
            out[k] = (float(v), _g(own, 'name'), False)
            continue
        held = [(float(_j(_g(r, 'strengths_json'))[key]), _g(r, 'name')) for r in rows if _j(_g(r, 'strengths_json')).get(key) is not None]
        out[k] = min(held) + (True,) if held else (None, '', True)
    return out


def steady_stress(manager, years, warmest_c, plastic=''):
    """the stress along the layers that breaks the plastic only after so many years, from the tests to breaking: a power law
    through the two lowest stresses (time = t1 x (s1 / s) ^ n); the other law of the same tests, straight in log time, is given
    beside it. How far the time is stretched past the longest test is said"""
    rows = _rows(manager, 'MechPrintedPlastic')
    pts = lambda r: sorted((c['stress_mpa'], c['hours'], c['temperature_c']) for c in _j(_g(r, 'creep_json')) or []  # noqa: E731
                           if c.get('direction') == 'along')
    own = next((r for r in rows if _g(r, 'name') == plastic and len(pts(r)) >= 2), None) if plastic else None
    r = own or next((x for x in rows if len(pts(x)) >= 2), None)
    if r is None:
        return dict(stress_mpa=None, why='no test to breaking under steady load is held')
    q = pts(r)
    if warmest_c > max(c for _s, _h, c in q) + 1e-9:
        return dict(stress_mpa=None, why='tests were made at %g C; at %g C the plastic gives way sooner, and nothing held says how '
                                         'much' % (max(c for _s, _h, c in q), warmest_c))
    (s1, t1, _a), (s2, t2, _b) = q[0], q[1]
    n = math.log(t1 / t2) / math.log(s2 / s1)
    H = years * HOURS
    x, y = [s for s, _h, _c in q], [math.log(h) for _s, h, _c in q]
    mx, my = sum(x) / len(x), sum(y) / len(y)
    b = sum((i - mx) * (j - my) for i, j in zip(x, y)) / sum((i - mx) ** 2 for i in x)
    other = (math.log(H) - (my - b * mx)) / b if len(x) > 2 else None
    return dict(stress_mpa=s1 * (t1 / H) ** (1.0 / n), power=n, longest_test_h=max(h for _s, h, _c in q), stretched=H / t1,
                whose=_g(r, 'name'), borrowed=own is None, source=_g(r, 'source'),
                other_law_mpa=None if other is None else max(0.0, other),
                caution='%.0f times longer than the longest test, one piece per stress; the other law of the same tests gives %s'
                        % (H / t1, 'nothing left' if other is not None and other <= 0 else '%.2g MPa' % other if other is not None else
                           'no figure'))


def leaning(manager, K, plastic, lean_deg, T):
    """strength along a screw whose axis stands lean_deg up from the bed, and its notch: the rule at that angle with the strands lying
    the worst way (short lines round a small section), the notch between its lying and standing values. Never taken as better than
    standing from 45 degrees on: no open test of a tilted printed thread was found, and the one study that has any warns of them"""
    from mech_fasteners.custom import layer_angle as L
    import numpy as np
    a = math.radians(lean_deg)
    ax = np.array([math.cos(a), 0.0, math.sin(a)])
    pull = min(1.0 / L.share(np.outer(ax, ax), (0, 0, 1), s, T) for s in range(0, 180, 15))
    notch = K['notch_lying'] + (K['notch_standing'] - K['notch_lying']) * math.sin(a) ** 2
    if lean_deg >= 45.0 and pull / notch > T['layers'] / K['notch_standing']:
        pull, notch = T['layers'], K['notch_standing']
    return pull, notch


def _screw(K, d, pitch, way, say):
    s = {k: K[k] if say.get(k) in (None, '') else float(say[k]) for k in ('walls', 'infill')}
    gap = K['gap_mm'] if say.get('gap_mm') in (None, '') else float(say['gap_mm'])
    rec = _f(say.get('recess_mm')) or K['recess_of_size'] * d
    return dict(d=d, pitch=pitch, gap=gap, way=way, walls=s['walls'], line_mm=K['line_mm'], infill=s['infill'],
                infill_share=K['infill_share'], head_d=max(K['head_of_size'] * d, rec * 2 / math.sqrt(3) + 4 * K['line_mm']),
                head_h=K['head_height_of_size'] * d, hole_d=d + gap,
                recess=dict(kind='hex', s=rec, depth=K['recess_depth_of_size'] * d))


def judge(manager, K, d, pitch, way, engaged, plastic, years, warm, say):
    got = strengths(manager, plastic, way)
    steady = steady_stress(manager, years, warm, plastic)
    s = _screw(K, d, pitch, way, say)
    m = {k: v[0] for k, v in got.items()}
    m.update(notch=K['notch_' + way], mu=K['friction'])
    lean = say.get('lean_deg')
    if lean is not None:
        from mech_fasteners.custom.print_layout import grain
        T, _who, why = grain(manager, plastic)
        if why:
            raise ValueError(why)
        m['pull'], m['notch'] = leaning(manager, K, plastic, lean, T)
    flat = strengths(manager, steady.get('whose') or '', 'lying')['pull'][0]
    m['long_share'] = None if steady['stress_mpa'] is None or not flat else min(1.0, steady['stress_mpa'] / flat)
    r = P.holds(s, m, engaged)
    if (lean is not None or way == 'standing') and steady['stress_mpa'] is not None:  # the grain counts for more under steady load
        from mech_fasteners.custom import layer_angle as L
        from mech_fasteners.custom.print_layout import grain
        T, _who, why = grain(manager, plastic)
        if why:
            raise ValueError(why)
        a = K['grain_steady']
        U, _k = L.steady(T, min(1.0, steady['stress_mpa'] / T['along']), (a['along_h'] / a['at_45_h']) ** (1.0 / steady['power']))
        q, w = leaning(manager, K, plastic, 90.0 if lean is None else lean, U)
        r['long_n'] = r['core']['area'] * q / w
    least = P.least_engagement(s, m)
    div = lambda v, by: None if v is None else v / by  # noqa: E731
    seen = [t for t in _rows(manager, 'MechPrintedScrewTest') if abs((_f(_g(t, 'd_mm')) or 0) - d) < 1e-6 and _g(t, 'way') == way
            and abs((_f(_g(t, 'pitch_mm')) or 0) - pitch) < 1e-6 and _g(t, 'plastic_ref') and _g(t, 'plastic_ref') == plastic]
    test = {_g(t, 'loaded_by'): min(_j(_g(t, 'results_json'))) for t in seen if _j(_g(t, 'results_json'))}
    F, T = test.get('pull', r['short_n']), test.get('twist', r['breaking_torque_nm'])
    ms, ml = K['margin_short'], K['margin_long']
    return dict(size='M%gx%g' % (d, pitch), way=way, plastic=plastic or 'the lowest held', allowed_torque_nm=div(T, ms),
                breaking_torque_nm=T, torque_limited_by='tested' if 'twist' in test else r['torque_limited_by'],
                allowed_pull_minutes_n=div(F, ms), breaking_pull_n=F, gives_way='tested' if 'pull' in test else r['gives_way'],
                allowed_pull_years_n=div(r['long_n'], ml), years=years, engaged_mm=engaged, least_engaged_mm=None if least is None else
                least['mm'], recess=dict(s['recess'], bit='mdg-hex-%g' % s['recess']['s']), head_d_mm=s['head_d'], head_h_mm=s['head_h'],
                hole_d_mm=s['hole_d'], clamp_counted_n=0.0, forces=r['forces'], twists=r['twists'], not_stated=r['not_stated'],
                figures={k: dict(mpa=v[0], whose=v[1], borrowed=v[2]) for k, v in got.items()}, steady=steady, section=r['core']), s


def wants_flat(K, asked, way):
    """(whether a screw gets a bed flat, why not): what is asked, else the rule's setting for screws that lie on the bed"""
    if asked in (None, ''):
        return bool(K['bed_flat']) and way == 'lying', None
    if _yes(asked) and way != 'lying':
        return None, 'a bed flat is for a screw printed lying, not a %s one' % way
    return _yes(asked), None


def put_flat(manager, K, out, s, depth=None):
    """one flat along head and thread, `depth` of the thread's depth deep (blank = the rule's): writes it, the recess that still fits
    beside it and the torque into an answer; returns why it cannot be, or None"""
    d, p = s['d'], s['pitch']
    k = K['bed_flat_of_depth'] if depth is None else depth
    if not 0 < k <= 1:
        return 'a bed flat takes off more than none and at most all of the thread\'s depth (0 to 1), not %g' % k
    t, r = P.thread_dims(d, p, s['gap']), (d - s['gap'] / 2.0) / 2.0
    far = r - k * (r - t['root'] / 2.0)
    widest = min(s['recess']['s'], 2.0 * (far - K['recess_wall_lines'] * K['line_mm']))
    bits = [_f(_j(_g(x, 'dims_json')).get('across_flats_mm')) for x in _rows(manager, 'MechDriveGeometry') if _g(x, 'kind') == 'hex']
    fits = [b for b in bits if b <= widest + 1e-9]
    if not fits:
        return 'no hexagon bit held is small enough for a recess of %.3g mm' % widest
    s['recess'] = dict(s['recess'], s=max(fits), depth=0.7 * s['head_h'])
    crush, core = out['figures']['crush']['mpa'], out['breaking_torque_nm']
    # the wall between the recess and the flat is a line or two thick and would bend first: only five sides are counted
    rec = None if crush is None else 5.0 / 6.0 * crush * s['recess']['s'] ** 2 * s['recess']['depth'] / 4.0 * 1e-3
    out.update(bed_flat=dict(from_axis_mm=far, depth_share=k, width_mm=2 * math.sqrt(r ** 2 - far ** 2), core_cut=far < t['root'] / 2.0 - 1e-9,
                             wall_to_recess_mm=far - s['recess']['s'] / 2.0, sides_counted=5, recess_breaks_at_nm=rec,
                             thread_lost_share=math.acos(far / r) / math.pi, what='one flat along head and thread: the screw lies on the bed by '
                             'itself, no supports; its core is whole, only thread crests on that side go. The flat also shows where the layers '
                             'lie'),
               allowed_torque_nm=None if rec is None or core is None else min(rec, core) / K['margin_short'],
               recess=dict(s['recess'], bit='mdg-hex-%g' % s['recess']['s']))
    return None


WHY = dict(
    basis='MODEL (printed_screw), below the weakest piece of the published M12 test both ways; allowed = breaking over the rule\'s '
          'margins; a test of the same size, way and plastic goes before the model',
    clamp='clamp force is never counted: a printed M12 joint went from 686 N to 584 in four swings between 10 and 40 C (Eraliev 2022, '
          'CC BY), and steady stress creeps. Let parts bear on each other; the screw keeps them together',
    not_modelled=['the direction of steady load across layers was never tested: the same share of the short strength is taken',
                  'damp, sunlight, age (PLA gets stiffer and more brittle)', 'a bent or side-loaded screw', 'the nut splitting its wall',
                  'how well the thread is printed'])


def printed_screw(manager=None, d_mm='', pitch_mm='', length_mm='', engaged_mm='', recess_mm='', pull_n='', lean_deg='', bed_flat='', flat_depth='', file='', form='', detail='',
                  plastic='', way='', walls='', infill='', gap_mm='', years='', warmest_c='', rule='', **_):
    """analysis mech-printed-screw"""
    K, why = globals()['rule'](manager, rule)
    if why:
        return dict(ok=False, refusal=why)
    d = _f(d_mm)
    if d is None:
        return dict(ok=False, refusal='d_mm not stated: which thread size?')
    p = _f(pitch_mm) or COARSE.get(d)
    if p is None:
        return dict(ok=False, refusal='no coarse pitch held for M%g: state pitch_mm' % d)
    way, plastic = way or K['way'], plastic or K['plastic']
    if form not in ('', None, 'glb', 'stl'):
        return dict(ok=False, refusal='a file is glb or stl, not %r' % form)
    if way not in P.WAYS:
        return dict(ok=False, refusal='a screw is printed %s, not %r' % (' or '.join(P.WAYS), way))
    if plastic and row(manager, 'MechPrintedPlastic', plastic) is None:
        return dict(ok=False, refusal='no MechPrintedPlastic %r' % plastic)
    Y, W = _f(years) or K['years'], _f(warmest_c) if warmest_c not in (None, '') else K['warmest_c']
    E = _f(engaged_mm) or K['engaged_of_size'] * d
    lean = _f(lean_deg)
    if lean is not None:
        if not 0 <= lean <= 90:
            return dict(ok=False, refusal='lean_deg is the angle between the screw and the bed, 0 to 90, not %g' % lean)
        way = 'standing' if lean == 90 else 'lying'
        lean = None if lean in (0, 90) else lean
    try:
        out, s = judge(manager, K, d, p, way, E, plastic, Y, W, dict(
            walls=walls, infill=infill, gap_mm=gap_mm, recess_mm=recess_mm, lean_deg=lean))
    except ValueError as e:
        return dict(ok=False, refusal=str(e))
    if lean is not None:
        out.update(way='tilted', lean_deg=lean, tilt='MODEL ONLY: no open test of a tilted printed thread was found; from 45 degrees up it is '
                                                     'taken as no better than standing')
    flat, why = wants_flat(K, bed_flat, way if lean is None else 'tilted')
    if not why and flat:
        why = put_flat(manager, K, out, s, _f(flat_depth))
    if why:
        return dict(ok=False, refusal=why)
    F = _f(pull_n)
    if F is not None:
        a = out['allowed_pull_years_n']
        out.update(pull_n=F, carries_it=None if a is None else a >= F)
    if file and _yes(file):
        from mech_fasteners.custom import screw_solid as W_
        G, why = settings(manager, '', detail)
        if why:
            return dict(ok=False, refusal=why)
        L = _f(length_mm) or E + d
        q = dict(d=d - s['gap'] / 2.0, P=p, L=L, thread_length=L, fade_pitches=G['thread_fade_pitches'],
                 head=dict(form='cap', dk=s['head_d'], k=s['head_h'], chamfer=0.1 * d),
                 drive=dict(kind='hex', across_flats_mm=s['recess']['s'], end_cone_deg=None), drive_depth=s['recess']['depth'],
                 flat=(out.get('bed_flat') or {}).get('from_axis_mm'))
        try:
            solid = _solid(W_.screw_rings(q, G['points_round'], G['rings_per_pitch']), 'printed-M%gx%g-%s' % (d, L, 'bed-flat' if out.get('bed_flat') else way), 'printed screw',
                           manager, 'pla', '', G, [], True, form=form or 'glb')
        except ValueError as e:
            return dict(ok=False, refusal=str(e))
        if not solid.get('ok'):
            return solid
        out.update(file=solid['file'], mass_g=solid['mass_g'], volume_mm3=solid['volume_mm3'])
    return dict(ok=True, rule=K['name'], **out, **WHY, tests_wanted=K['tests_wanted'])


def printed_screw_table(manager=None, sizes='', ways='', bed_flat='', flat_depth='', plastic='', walls='', infill='', gap_mm='', years='', warmest_c='', rule='', **_):
    """analysis mech-printed-screw-table"""
    K, why = globals()['rule'](manager, rule)
    if why:
        return dict(ok=False, refusal=why)
    S = _j(sizes) or [[6.0, 1.0], [8.0, 1.25], [10.0, 1.5]]
    plastic = plastic or K['plastic']
    if plastic and row(manager, 'MechPrintedPlastic', plastic) is None:
        return dict(ok=False, refusal='no MechPrintedPlastic %r' % plastic)
    Y, W = _f(years) or K['years'], _f(warmest_c) if warmest_c not in (None, '') else K['warmest_c']
    out = []
    try:
        for d, p in S:
            for w in _j(ways) or list(P.WAYS):
                r, s_ = judge(manager, K, float(d), float(p), w, K['engaged_of_size'] * d, plastic, Y, W,
                              dict(walls=walls, infill=infill, gap_mm=gap_mm))
                flat, why = wants_flat(K, bed_flat if w == 'lying' else '', w)
                why = why or (put_flat(manager, K, r, s_, _f(flat_depth)) if flat else None)
                if why:
                    return dict(ok=False, refusal=why)
                r['bed_flat'] = r.get('bed_flat')
                out.append({k: r[k] for k in ('size', 'way', 'allowed_torque_nm', 'allowed_pull_minutes_n', 'allowed_pull_years_n',
                                              'engaged_mm', 'least_engaged_mm', 'recess', 'head_d_mm', 'head_h_mm', 'hole_d_mm', 'gives_way', 'bed_flat')})
    except ValueError as e:
        return dict(ok=False, refusal=str(e))
    return dict(ok=True, rule=K['name'], plastic=plastic or 'the lowest held', rows=out, figures=r['figures'], steady=r['steady'], **WHY,
                tests_wanted=K['tests_wanted'])
