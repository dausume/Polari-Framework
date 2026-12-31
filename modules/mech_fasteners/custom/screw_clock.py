"""
@module mech_fasteners.custom.screw_clock

Setting a printed screw's axis before it is secured, and using lying screws across weak layers (Dustin 2026-12-30: "use key slots in the head
of the screws and small keyholes just nearby the screw for us to use peg inserts as a way of ensuring the anisotropic alignment of
our screws being exactly where we want them to be, so we can use the anisotropic properties of our screws strategically and
reliably").

A lying screw has its strands along its axis and its layers across one direction of its section. Turned about its axis:
  a pull, or a bend, runs along the strands at every turn: the turn is worth nothing there
  a side push is stronger in the plane of the layers than across them: there the turn is worth something
Two slots in the head's rim, opposite each other in the plane of the layers, mark the strong direction. The screw is put in, its slots
turned to two holes in the part, two pegs pushed in, and then the NUT is tightened: the screw does not turn while it is secured, so
the pegs set its axis to within their play, whatever the thread does. Each peg sits half in the rim and half in the part, so it needs
only half its width beside the head; it is sheared along its length by what the nut drags round.
Where the nut cannot be turned (a threaded wall, a nut in a closed slot) the screw itself must stop at the slots, and its height
decides: that case is worked out beside it.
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


def screw_clocking(manager=None, d_mm='', pitch_mm='', side_n='', slots='', pattern='', steady='', plastic='', file='', detail='', length_mm='',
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
    full = next(r for r in _rows(manager, 'MechPrintedPlastic') if _j(_g(r, 'strengths_json')).get('shear_in_layer'))
    q_ = _j(_g(full, 'strengths_json'))
    one = q_['shear_in_layer'] / q_['shear_between_layers'] - 1.0
    slots = int(_f(slots) or K['rim_slots'])
    if slots < 1:
        return dict(ok=False, refusal='a head needs at least one slot')
    play = math.degrees(math.asin(min(1.0, K['peg_play_mm'] / s['head_d'])))        # half the play each side, at the rim
    kept = lambda a: turned(T, min(90.0, a), pattern)[0] / turned(T, 0.0, pattern)[0]  # noqa: E731
    off = K['height_error_mm'] / p * 360.0
    step = 360.0 / slots
    A = math.pi / 4.0 * P.thread_dims(d, p, s['gap'])['root'] ** 2
    m = how['margin']
    pd, deep = K['peg_of_size'] * d, K['peg_depth_of_head'] * s['head_h']
    crush = next((float(_j(_g(r, 'strengths_json'))['crush_flat']) for r in _rows(manager, 'MechPrintedPlastic')
                  if _j(_g(r, 'strengths_json')).get('crush_flat')), None)
    R = s['head_d'] / 2.0
    ways = {'the pegs shear along their length': slots * pd * deep * S['shear_between'] * R * 1e-3}
    if crush is not None:
        ways['the slots\' sides crush'] = slots * pd / 2.0 * deep * crush * R * 1e-3
    peg, gives = min((v, k) for k, v in ways.items())
    wall = R - pd / 2.0 - s['recess']['s'] / P.SQ3
    out = dict(ok=True, size='M%gx%g' % (d, p), pattern=pattern, load=how['load'], turns=rows,
               turn_is_worth=dict(side_push=best / worst - 1.0, side_push_one_product=one, pull=0.0, what='gain of the best turn over the '
                                  'worst. side_push sets the lowest shear between layers anybody tested against another product\'s shear in '
                                  'the layer: the most it may be; side_push_one_product takes both from the one product they were fitted '
                                  'for: the least. No plastic has both tested'),
               nut_tightened=dict(how='set the screw, push the pegs in, tighten the nut', axis_off_by_at_most_deg=play,
                                  keeps_of_side_strength=kept(play), needs='a nut that can be reached and turned'),
               screw_tightened=dict(how='the nut cannot turn: the screw must come to rest just where its slots meet the holes',
                                    comes_round_every_deg=step, that_is_mm_of_height=step / 360.0 * p, height_error_is_deg=off,
                                    what='start the thread so that it seats at the slots; it will still stop up to this far off, so the '
                                         'pegs go in only after turning back that much (loose by up to %.2g mm) or on' % (off / 360.0 * p)),
               pegs=dict(count=slots, d_mm=pd, depth_mm=deep, hold_nm=peg, give_way=gives, screw_breaks_at_nm=scr['breaking_torque_nm'],
                         allowed_torque_nm=scr['allowed_torque_nm'], stronger_than_the_screw=scr['breaking_torque_nm'] is not None
                         and peg > scr['breaking_torque_nm'], room_beside_the_head_mm=pd / 2.0, wall_to_recess_mm=wall,
                         place='opposite each other, on the line the side push acts along; the slots lie in the plane of the layers',
                         stay='the pegs stay in and keep the screw from turning back; the nut needs its own stop'),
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
