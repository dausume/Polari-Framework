"""
@module mech_fasteners.custom.screw_clock

Stopping a printed screw at a chosen turn, and using lying screws across weak layers (Dustin 2026-12-30: "use key slots in the head
of the screws and small keyholes just nearby the screw for us to use peg inserts as a way of ensuring the anisotropic alignment of
our screws being exactly where we want them to be, so we can use the anisotropic properties of our screws strategically and
reliably").

A lying screw has its strands along its axis and its layers across one direction of its section. Turned about its axis:
  a pull, or a bend, runs along the strands at every turn: the turn is worth nothing there
  a side push is stronger in the plane of the layers than across them: there the turn is worth something
The peg sits in a round hole half in the head's rim and half in the part, so it needs only half its width beside the head. It is
sheared along its length when the screw tries to turn.
"""
import math

import numpy as np

from mech_fasteners.custom import layer_angle as L, printed_screw as P
from mech_fasteners.custom.fasteners import _f, _g, _j, _rows, _solid, _yes, settings
from mech_fasteners.custom.print_layout import grain, limits
from mech_fasteners.custom.printed_screws import COARSE, judge, rule as _rule


def turned(T, turn_deg, pattern):
    """(side push strength, pull strength) of a lying screw whose layers' plane is turn_deg away from the push, MPa of mean shear and
    of pull"""
    a = math.radians(turn_deg)
    c, s = math.cos(a), math.sin(a)
    push, pull = np.array([[0, c, s], [c, 0, 0], [s, 0, 0]]), np.diag([1.0, 0, 0])
    strands = (0.0,) if pattern == 'along' else (45.0, -45.0)
    return tuple(1.0 / max(L.share(q, (0, 0, 1), x, T) for x in strands) for q in (push, pull))


def _size(d_mm, pitch_mm):
    d = _f(d_mm)
    if d is None:
        return None, None, 'd_mm not stated: which thread size?'
    p = _f(pitch_mm) or COARSE.get(d)
    return d, p, None if p else 'no coarse pitch held for M%g: state pitch_mm' % d


def screw_clocking(manager=None, d_mm='', pitch_mm='', side_n='', pattern='', steady='', plastic='', file='', detail='', length_mm='',
                   rule='', **_):
    """analysis mech-screw-clocking"""
    K, why = _rule(manager, rule)
    if why:
        return dict(ok=False, refusal=why)
    d, p, why = _size(d_mm, pitch_mm)
    if why:
        return dict(ok=False, refusal=why)
    pattern = pattern or 'along'
    if pattern not in ('along', 'crossed'):
        return dict(ok=False, refusal='the strands of a screw run along it or crossed, not %r' % pattern)
    T, how, why = limits(manager, K, plastic, _yes(steady, True), K['years'], K['warmest_c'])
    S, _who, why2 = grain(manager, plastic)
    if why or why2:
        return dict(ok=False, refusal=why or why2)
    try:
        scr, s = judge(manager, K, d, p, 'lying', K['engaged_of_size'] * d, plastic, K['years'], K['warmest_c'], {})
    except ValueError as e:
        return dict(ok=False, refusal=str(e))
    rows = [dict(turn_deg=a, side_mpa=turned(T, a, pattern)[0], pull_mpa=turned(T, a, pattern)[1]) for a in range(0, 91, 15)]
    best, worst = max(r['side_mpa'] for r in rows), min(r['side_mpa'] for r in rows)
    slots, holes = int(K['rim_slots'].get('%g' % d) or max(4, int(d))), int(K['rim_holes'])
    step = 360.0 / slots / holes
    off = K['height_error_mm'] / p * 360.0
    miss = min(90.0, off + step / 2.0)
    loose = [turned(T, min(90.0, a), pattern)[0] for a in (0.0, miss)]
    A = math.pi / 4.0 * P.thread_dims(d, p, s['gap'])['root'] ** 2
    m = how['margin']
    pd, deep = K['peg_of_size'] * d, K['peg_depth_of_head'] * s['head_h']
    crush = next((float(_j(_g(r, 'strengths_json'))['crush_flat']) for r in _rows(manager, 'MechPrintedPlastic')
                  if _j(_g(r, 'strengths_json')).get('crush_flat')), None)
    R = s['head_d'] / 2.0
    ways = {'the peg shears along its length': pd * deep * S['shear_between'] * R * 1e-3}
    if crush is not None:
        ways['the slot\'s side crushes'] = pd / 2.0 * deep * crush * R * 1e-3
    peg, gives = min((v, k) for k, v in ways.items())
    wall = R - pd / 2.0 - s['recess']['s'] / P.SQ3
    out = dict(ok=True, size='M%gx%g' % (d, p), pattern=pattern, load=how['load'], turns=rows,
               turn_is_worth=dict(side_push=best / worst - 1.0, pull=0.0, what='gain of the best turn over the worst'),
               stops=dict(slots=slots, holes=holes, step_deg=step, off_by_height_deg=off, may_miss_by_deg=miss,
                          keeps_of_side_strength=loose[1] / loose[0], turn_per_0_1_mm_deg=36.0 / p),
               peg=dict(d_mm=pd, depth_mm=deep, holds_nm=peg, gives_way=gives, screw_breaks_at_nm=scr['breaking_torque_nm'],
                        allowed_torque_nm=scr['allowed_torque_nm'], stronger_than_the_screw=scr['breaking_torque_nm'] is not None
                        and peg > scr['breaking_torque_nm'], room_beside_the_head_mm=pd / 2.0, wall_to_recess_mm=wall,
                        lay='lying: its strands along it, though it is sheared, not pulled'),
               head_d_mm=s['head_d'], side_allowed_n=dict(best_turn=best * A / 1.33 / m, worst_turn=worst * A / 1.33 / m, basis='mean shear x '
                                                          '4 / 3 at the middle of the core, over the margin %g' % m), how=how, rule=K['name'],
               basis='MODEL: the Hill rule for the turn; the peg by shear and by crushing',
               not_modelled=['lying threads print worse on their underside than on their flanks', 'a gap that lets the parts slide before '
                             'the screw takes a side push: let pegs or shoulders take it'])
    F = _f(side_n)
    if F is not None:
        out.update(side_n=F, carries_side_at_any_turn=F <= out['side_allowed_n']['worst_turn'])
    if file and _yes(file):
        from mech_fasteners.custom import screw_solid as W
        G, why = settings(manager, '', detail)
        if why:
            return dict(ok=False, refusal=why)
        n = G['points_round'] if G['points_round'] % (2 * slots) == 0 else 48 * slots
        Ln = _f(length_mm) or (K['engaged_of_size'] + 1.0) * d
        q = dict(d=d - s['gap'] / 2.0, P=p, L=Ln, thread_length=Ln, fade_pitches=G['thread_fade_pitches'],
                 head=dict(form='cap', dk=s['head_d'], k=s['head_h'], chamfer=0.1 * d, slots=slots, slot_d=pd),
                 drive=dict(kind='hex', across_flats_mm=s['recess']['s'], end_cone_deg=None), drive_depth=s['recess']['depth'])
        try:
            solid = _solid(W.screw_rings(q, n, G['rings_per_pitch']), 'printed-M%gx%g-slotted' % (d, Ln), 'printed screw', manager, 'pla', '',
                           G, [], True)
        except ValueError as e:
            return dict(ok=False, refusal=str(e))
        if not solid.get('ok'):
            return solid
        out.update(file=solid['file'], mass_g=solid['mass_g'])
    return out


def grain_stitch(manager=None, d_mm='', pitch_mm='', area_mm2='', count='', steady='', plastic='', rule='', **_):
    """analysis mech-grain-stitch: screws printed lying, across the layers of a part"""
    K, why = _rule(manager, rule)
    if why:
        return dict(ok=False, refusal=why)
    d, p, why = _size(d_mm, pitch_mm)
    if why:
        return dict(ok=False, refusal=why)
    A, n = _f(area_mm2), int(_f(count) or 1)
    if A is None:
        return dict(ok=False, refusal='area_mm2 not stated: how big is the section that would part between layers?')
    st = _yes(steady, True)
    T, how, why = limits(manager, K, plastic, st, K['years'], K['warmest_c'])
    if why:
        return dict(ok=False, refusal=why)
    t = P.thread_dims(d, p, K['gap_mm'])
    hole, core = math.pi / 4.0 * t['nut_major'] ** 2, math.pi / 4.0 * t['root'] ** 2
    if n * hole >= A:
        return dict(ok=False, refusal='%d holes of %.3g mm2 leave nothing of a section of %.4g mm2' % (n, hole, A))
    m = how['margin']
    bare = A * T['layers'] / m
    screws = n * core * T['along'] / K['notch_lying'] / m
    rest = (A - n * hole) * T['layers'] / m
    one = core * T['along'] / K['notch_lying'] / (hole * T['layers'])
    return dict(ok=True, section_mm2=A, screws=n, bare_n=bare, screws_alone_n=screws, together_at_most_n=screws + rest, gain_at_most=(screws + rest) / bare,
                one_screw_for_the_plastic_it_removes=one, pays=one > 1.0, how=how, rule=K['name'],
                basis='MODEL: the screw\'s core along its strands, over its notch, against the layers its hole removes. together_at_most: '
                      'as if both took their full share at once; screws_alone is what is left when the layers have parted',
                notes='A plain peg holds sideways only; to hold layers together it must be threaded, headed or glued.')
