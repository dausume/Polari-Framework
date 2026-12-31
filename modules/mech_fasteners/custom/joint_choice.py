"""
@module mech_fasteners.custom.joint_choice

Which screw, thread and nut a joint needs, in every material held. For each size and kind of thread four things are checked, each as a
share of what its material carries in that direction (margin included):
  core    the screw's core, as screw_suggest (pull, push, bending, the grain along the axis)
  thread  the screw's own thread shears off over the nut's height
  nut     the nut's thread shears off; the nut lies flat (its axis across the layers, or across the grain)
  seat    the part under the head: the pull over the ring between hole and head, against the part's weakest pull strength (low side)
The nut is made as high as its load asks, between a least and a most. MODEL, NOT MEASURED. mm, N, MPa.
"""
import math

import numpy as np

from mech_fasteners.custom import layer_angle as L, printed_screw as P
from mech_fasteners.custom.fasteners import _f, _g, _j, _rows, _yes, row
from mech_fasteners.custom.printed_screws import COARSE, rule as _rule
from mech_fasteners.custom.screw_suggest import TURNS, material, used


def along_axis_shear(T, W, lean):
    """the least shear, MPa, on any side of a round hole or screw whose axis leans `lean` from direction 1 towards 3"""
    a, out = math.radians(lean), []
    u = np.array([math.cos(a), 0.0, math.sin(a)])
    for f in map(math.radians, TURNS):
        w = math.cos(f) * np.array([0.0, 1.0, 0.0]) + math.sin(f) * np.array([-math.sin(a), 0.0, math.cos(a)])
        out.append(1.0 / float(L.share(np.outer(u, w) + np.outer(w, u), (0, 0, 1), 0.0, T, W)))
    return min(out)


def tried(K, S, N, seat, d, kind, pull, push, lever):
    """one size with one thread: its shares, and the height of nut"""
    p = COARSE[d] * float(_g(kind, 'pitch_of_coarse'))
    t = P.thread_dims(d, p, K['gap_mm'] if S['printed'] or N['printed'] else 0.0)
    A = math.pi / 4.0 * t['root'] ** 2
    out = dict(size_mm=d, pitch_mm=p, thread=_g(kind, 'name'))
    sh = {}
    if t['root'] < 0.5 * d:
        return dict(out, why='the thread leaves less than half the size as core')
    sh['core'] = S['m'] * max(used(S['T'], S['W'], S['notch'], A, t['root'], pull, push, push * lever, 0, f, S['printed']) for f in
                              (TURNS if push else (0,)))
    one = P.strip_areas(t, 1.0)
    per = {'thread': S['m'] * pull / (one['screw'] * S['strip']), 'nut': N['m'] * pull / (one['nut'] * N['strip'])}
    most, least = K['nut_most_of_size'] * d, K['nut_least_of_size'] * d
    h = min(most, max(least, max(per.values()) / K['use_at_most']))
    sh.update({k: v / h for k, v in per.items()})
    if seat is not None:
        ring = math.pi / 4.0 * ((K['head_of_size'] * d) ** 2 - (d + K['gap_mm']) ** 2)
        sh['seat'] = seat['m'] * pull / (ring * seat['T']['layers'])
    worst = max(sh, key=sh.get)
    return dict(out, core_mm=t['root'], nut_height_mm=math.ceil(h * 10 - 1e-9) / 10.0, used=float(sh[worst]), gives_way_first=worst,
                shares={k: float(v) for k, v in sh.items()})


def ready(manager, g, K, years):
    T, how, why = material(manager, g, K, years)
    if why:
        return None, why
    W = L.hill(T)
    return dict(T=T, W=W, m=how['margin'], notch=how['notch'], printed=_g(g, 'shaping') == 'printed', strip=None, g=g), None


def joint_fasteners(manager=None, case='', load_n='', load_angle_deg='', years='', screws='', nuts='', threads='', sizes='', detail='', rule='', **_):
    """analysis mech-joint-fasteners"""
    K, why = _rule(manager, rule)
    if why:
        return dict(ok=False, refusal=why)
    c = row(manager, 'MechJointCase', case) if case else None
    if case and c is None:
        return dict(ok=False, refusal='no MechJointCase %r: %s' % (case, ', '.join(_g(x, 'name') for x in _rows(manager, 'MechJointCase'))))
    say = lambda v, k: _f(v) if v not in (None, '') else None if c is None else _f(_g(c, k))  # noqa: E731
    F, a, Y, lever = say(load_n, 'load_n'), say(load_angle_deg, 'load_angle_deg'), say(years, 'years'), say('', 'lever_mm') or 0.0
    if F is None or F <= 0 or a is None or Y is None:
        return dict(ok=False, refusal='state the load on one screw, its angle and how long it stays on (load_n, load_angle_deg, years), or a case')
    pull, push = abs(F * math.cos(math.radians(a))), abs(F * math.sin(math.radians(a)))
    pull, push = (0.0 if x < 1e-9 * F else x for x in (pull, push))
    G = {_g(x, 'name'): x for x in _rows(manager, 'MechMaterialGrain')}
    kinds = [x for x in _rows(manager, 'MechThreadKind') if not _j(threads) or _g(x, 'name') in _j(threads)]
    want, other = _j(screws) or list(G), _j(nuts) or None
    sz = [float(x) for x in (_j(sizes) or [6, 8, 10, 12, 16])]
    bad = [x for x in list(want) + list(other or []) if x not in G] + ['M%g' % x for x in sz if x not in COARSE]
    if bad or not kinds:
        return dict(ok=False, refusal='not held: %s' % (', '.join(bad) or threads))
    seat, seat_why = None, 'no part named under the head'
    under = (_j(_g(c, 'stack_json')) or [{}])[0].get('grain') if c is not None else None
    if under:
        seat, seat_why = ready(manager, G[under], K, Y)
    out = []
    for s in want:
        S, why = ready(manager, G[s], K, Y)
        for n in (other or [s]):
            line = dict(screw=s, nut=n)
            N, why2 = ready(manager, G[n], K, Y)
            if why or why2:
                out.append(dict(line, known=False, why=why or why2))
                continue
            S['strip'], N['strip'] = along_axis_shear(S['T'], S['W'], 0), along_axis_shear(N['T'], N['W'], 90)
            T = [tried(K, S, N, seat, d, k, pull, push, lever) for d in sorted(sz) for k in kinds]
            good = [t for t in T if 'used' in t and t['used'] <= K['use_at_most'] + 1e-9]
            if not good:
                b = min((t for t in T if 'used' in t), key=lambda t: t['used'])
                out.append(dict(line, known=True, enough=False, best=b))
                continue
            d = min(t['size_mm'] for t in good)
            mine = sorted((t for t in good if t['size_mm'] == d), key=lambda t: (t['pitch_mm'] != COARSE[d], t['used']))
            by = {t['thread']: round(t['used'], 4) for t in T if t['size_mm'] == d and 'used' in t}
            pick = mine[0]
            better = min(mine, key=lambda t: t['used'])
            if pick['used'] > K['angle_gain_worth'] * better['used']:
                pick = better
            out.append(dict(line, known=True, enough=True, pick=pick, threads_at_this_size=by, borrowed=bool(_j(_g(G[s], 'borrowed_json'))),
                            **(dict(tried=T) if _yes(detail, False) else {})))
    return dict(ok=True, case=_g(c, 'name') if c is not None else '', load_n=F, load_angle_deg=a, years=Y, room_to=K['use_at_most'], answers=out,
                seat=dict(grain=under, checked=seat is not None, why=seat_why), not_stated=_j(_g(c, 'not_stated_json')) if c is not None else [],
                rule=K['name'], basis='MODEL: Hill 1948 on strengths by direction for every material; even shear over the nut\'s height; a coarser '
                                      'thread is picked only where it gains enough (angle_gain_worth)',
                not_modelled=['the first turns of a thread carry more than the rest', 'the nut splitting (mech-printed-nut)', 'the drive and tightening '
                              '(mech-printed-screw)', 'warm rooms, damp wood'])
