"""
@module mech_fasteners.custom.screw_suggest

Which way a screw's grain should run and what shape it should have, for any material described by its strength in each direction
(MechMaterialGrain) and any load at any angle. Nothing here knows a material by name: a print, a wood and a metal go through the same
rule (layer_angle), and a metal comes out with nothing to gain.

The screw's axis leans `lean` from the material's strong direction 1 towards its weakest, 3; its sideways load points `turn` away
from the plane 1-2. Stresses: pull over the core, bending on its edge, and four thirds of the mean shear at its middle; the thread's
root multiplies pull and bending. MODEL, NOT MEASURED.
"""
import math

import numpy as np

from mech_fasteners.custom import layer_angle as L, printed_screw as P
from mech_fasteners.custom.fasteners import _f, _g, _j, _rows, _yes, row
from mech_fasteners.custom.printed_screws import COARSE, rule as _rule

KINDS = ('headed', 'stud', 'pin')
LEANS = (0, 15, 30, 45, 60, 75, 90)
TURNS = (0, 15, 30, 45, 60, 75, 90)


def material(manager, g, K, years):
    """(strengths for this load's time, {margin, notch, what is not known}, why not)"""
    n = (_f(_g(g, 'notch_along')), _f(_g(g, 'notch_across')))
    if not _j(_g(g, 'strengths_json')):
        from mech_fasteners.custom.print_layout import limits
        T, how, why = limits(manager, K, '', years > 0, years or K['years'], K['warmest_c'])
        return T, dict(margin=K['margin_long'] if years > 0 else K['margin_short'], notch=(K['notch_lying'], K['notch_standing']), how=how), why
    T = {k: float(v) for k, v in _j(_g(g, 'strengths_json')).items()}
    if years > 0:
        s = _f(_g(g, 'long_share'))
        if s is None:
            return None, None, 'how much of its strength %s keeps for years is not known: ask for a short load (years 0)' % _g(g, 'display_name')
        T = {k: v * s for k, v in T.items()}
    return T, dict(margin=K['margin_long'] if years > 0 else K['margin_short'], notch=n, how=_g(g, 'long_basis', '') if years > 0 else ''), None


def used(T, W, notch, area, d, pull, push, bend, lean, turn, printed):
    """share of the strength (1 = breaks) at the worst of the core's middle and its edge"""
    def at(a_deg):
        a, f = math.radians(a_deg), math.radians(turn)
        u = np.array([math.cos(a), 0.0, math.sin(a)])
        w = math.cos(f) * np.array([0.0, 1.0, 0.0]) + math.sin(f) * np.array([-math.sin(a), 0.0, math.cos(a)])
        k = notch[0] + (notch[1] - notch[0]) * math.sin(a) ** 2
        s, t, b = k * pull / area, 4.0 / 3.0 * push / area, k * 32.0 * bend / (math.pi * d ** 3)
        uu = np.outer(u, u)
        return max(L.share(s * uu + t * (np.outer(u, w) + np.outer(w, u)), (0, 0, 1), 0.0, T, W), L.share((s + b) * uu, (0, 0, 1), 0.0, T, W))
    x = float(at(lean))
    return max(x, float(at(90))) if printed and 45 <= lean < 90 else x             # a tilted printed thread was never tested: no better than standing


def one(manager, g, K, kind, load, angle, lever, years, sizes, can_turn):
    T, how, why = material(manager, g, K, years)
    if why:
        return None, why
    W, m, printed = L.hill(T), how['margin'], _g(g, 'shaping') == 'printed'
    notch = (1.0, 1.0) if kind == 'pin' else how['notch']
    a = math.radians(angle)
    pull, push = abs(load * math.cos(a)), abs(load * math.sin(a))
    if kind == 'pin' and pull > 0.02 * load:
        return None, 'a pin holds sideways only; this load pulls %.3g N along it' % pull
    if None in notch:
        return None, 'what a thread costs %s is not stated' % _g(g, 'display_name')
    side = push > 1e-9 * load
    tries = []
    for d in sizes:
        core = d if kind == 'pin' else P.thread_dims(d, COARSE[d], K['gap_mm'] if printed else 0.0)['root']
        A = math.pi / 4.0 * core ** 2
        table = {}
        for lean in LEANS:
            each = {t: used(T, W, notch, A, core, pull, push, push * lever, lean, t, printed) * m for t in (TURNS if side else (0,))}
            t = min(each, key=each.get)
            table[lean] = dict(lean_deg=lean, best_turn_deg=t if side else None, best=each[t], worst=max(each.values()))
        key = 'best' if can_turn else 'worst'
        lean = min(table, key=lambda x: (round(table[x][key], 9), x))
        if table[0][key] < K['angle_gain_worth'] * table[lean][key]:
            lean = 0
        tries.append(dict(size_mm=d, lean_deg=lean, best_turn_deg=table[lean]['best_turn_deg'], used=table[lean][key], by_lean=list(table.values())))
    ok = next((t for t in tries if t['used'] <= K['use_at_most']), None)
    pick = ok or tries[-1]
    at = {r['lean_deg']: r for r in pick['by_lean']}
    pure = [1.0 / float(L.pull_strength(T, x, 'layers')) * (notch[0] + (notch[1] - notch[0]) * math.sin(math.radians(x)) ** 2) for x in LEANS]
    turn = [1.0 / float(L.share(np.array([[0, math.cos(f), math.sin(f)], [math.cos(f), 0, 0], [math.sin(f), 0, 0]]), (0, 0, 1), 0.0, T, W))
            for f in map(math.radians, TURNS)]
    measures = dict(grain_pull=max(pure) / min(pure), grain_turn=max(turn) / min(turn), side_share=push / (pull + push), shaping=_g(g, 'shaping'),
                    kind=kind, best_lean_deg=pick['lean_deg'], nut_can_turn=bool(can_turn), for_years=years > 0, sizes_enough=ok is not None)
    return dict(grain=_g(g, 'name'), what=_g(g, 'display_name'), size_mm=pick['size_mm'], enough=ok is not None, lean_deg=pick['lean_deg'],
                turn_deg=pick['best_turn_deg'] if can_turn else None, used=pick['used'], room_to=K['use_at_most'],
                other_angles={x: at[x]['best' if can_turn else 'worst'] / pick['used'] for x in LEANS}, sizes=[
                    {k: t[k] for k in ('size_mm', 'lean_deg', 'used')} for t in tries], pull_n=pull, push_n=push, measures=measures,
                borrowed=_j(_g(g, 'borrowed_json')) or [], margin=m, how=how.get('how')), None


def make(r):
    """what to hand the generator for this answer, or why it cannot be drawn yet"""
    if r['measures']['kind'] != 'headed':
        return dict(analysis=None, why='only headed screws are drawn so far, not a %s' % r['measures']['kind'])
    if r['measures']['shaping'] != 'printed':
        return dict(analysis='mech-screw-render', inputs={}, why='pick a catalogue screw of M%g and the length wanted' % r['size_mm'])
    flat = r['lean_deg'] == 0
    return dict(analysis='mech-printed-screw', inputs=dict(dict(d_mm=r['size_mm'], bed_flat='yes' if flat else 'no'),
                                                           **({} if flat else dict(lean_deg=r['lean_deg']))),
                why='add length_mm and file=yes; the shape is the same for every printed plastic, that analysis\' strengths are PLA\'s')


def applies(when, measures):
    for k, want in when.items():
        v = measures.get(k)
        if v is None:
            return False
        if isinstance(want, list) and len(want) == 2 and all(x is None or (isinstance(x, (int, float)) and not isinstance(x, bool)) for x in want):
            if (want[0] is not None and v < want[0]) or (want[1] is not None and v > want[1]):
                return False
        elif isinstance(want, list):
            if v not in want:
                return False
        elif v != want:
            return False
    return True


def screw_suggest(manager=None, grain='', kind='', load_n='', load_angle_deg='', axis_from_vertical_deg='', lever_mm='', years='', nut_can_turn='',
                  sizes='', compare='', rule='', **_):
    """analysis mech-screw-suggest"""
    K, why = _rule(manager, rule)
    if why:
        return dict(ok=False, refusal=why)
    kind = kind or 'headed'
    if kind not in KINDS:
        return dict(ok=False, refusal='no screw of kind %r (%s)' % (kind, ', '.join(KINDS)))
    F, stand = _f(load_n), _f(axis_from_vertical_deg)
    angle = _f(load_angle_deg) if load_angle_deg not in (None, '') else stand
    if F is None or F <= 0:
        return dict(ok=False, refusal='load_n not stated: what must one screw carry?')
    if angle is None or not 0 <= angle <= 90:
        return dict(ok=False, refusal='state load_angle_deg, 0 (along the screw) to 90 (sideways), or how the screw stands to gravity '
                                      '(axis_from_vertical_deg) if the load is a weight')
    S = [float(x) for x in (_j(sizes) or [6, 8, 10, 12, 16])]
    odd = [x for x in S if x not in COARSE]
    if odd:
        return dict(ok=False, refusal='no thread held for %s' % ', '.join('M%g' % x for x in odd))
    G = _rows(manager, 'MechMaterialGrain')
    g = row(manager, 'MechMaterialGrain', grain) if grain else None
    if g is None and not (_yes(compare, False) and not grain):
        return dict(ok=False, refusal='no MechMaterialGrain %r: %s' % (grain, ', '.join(_g(x, 'name') for x in G)))
    Y, turnable = _f(years) or 0.0, _yes(nut_can_turn, False)
    ask = lambda x: one(manager, x, K, kind, F, angle, _f(lever_mm) or 0.0, Y, sorted(S), turnable)  # noqa: E731
    out = {}
    if g is not None:
        r, why = ask(g)
        if why:
            return dict(ok=False, refusal=why)
        r['measures']['axis_from_vertical_deg'] = stand
        tips = sorted((a for a in _rows(manager, 'MechScrewAdvice') if applies(_j(_g(a, 'when_json')), r['measures'])), key=lambda a: _g(a, 'order', 0))
        out = dict(r, make=make(r), suggested=[dict(geometry=_g(a, 'geometry'), how=_g(a, 'how'), because=_g(a, 'because'), advice=_g(a, 'name')) for a in tips])
    if _yes(compare, False):
        rows = []
        for x in G:
            r, why = ask(x)
            rows.append(dict(grain=_g(x, 'name'), why=why) if why else dict(grain=r['grain'], size_mm=r['size_mm'], enough=r['enough'], lean_deg=r[
                'lean_deg'], used=r['used'], grain_pull=r['measures']['grain_pull'], grain_turn=r['measures']['grain_turn']))
        out['compare'] = rows
    return dict(ok=True, load_n=F, load_angle_deg=angle, years=Y, kind=kind, rule=K['name'], **out,
                basis='MODEL: one rule for every material (Hill 1948 on its strengths by direction; for a metal it is von Mises), margin and room from '
                      'the rule row; advice follows from the measures, not from the material\'s name',
                not_modelled=['the part the screw goes through (mech-print-lay, mech-printed-nut)', 'thread shear and the drive (mech-printed-screw)',
                              'moisture, heat, repeated loads', 'wood: knots and grain that runs out of the side'])
