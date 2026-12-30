"""
@module mech_fasteners.custom.stud_pin

Studs and plain pins, drawn and rated for any material held (Dustin 2026-12-30: the kinds of screws, bolts and nuts each case needs).

  stud   threaded from both ends, plain or threaded between; a nut on each end, no head. Printed lying it takes the same bed flat as a screw
  pin    no thread: it only holds things from sliding. Both ends pointed so that they find their hole; an optional head stops it

What they carry comes from screw_suggest, the one rule for every material; nothing is rated here. mm, N.
"""
import math

import numpy as np

from mech_fasteners.custom import printed_screw as P, screw_solid as W
from mech_fasteners.custom.fasteners import _f, _g, _solid, _yes, prop, row, settings
from mech_fasteners.custom.printed_screws import COARSE, rule as _rule
from mech_fasteners.custom.ring_solid import ring


def stud_rings(d, pitch, length, low, high, flat, n, per_pitch):
    """a stud standing on z = 0, threaded over `low` from the bottom and `high` from the top"""
    if low + high >= length - 1e-9:
        rings = W.thread_rings(d, pitch, 0.0, length, per_pitch, n, chamfer1=True, chamfer0=True)
    else:
        a = W.thread_rings(d, pitch, 0.0, low, per_pitch, n, chamfer1=False, chamfer0=True)
        b = W.thread_rings(d, pitch, length - high, length, per_pitch, n, chamfer1=True, chamfer0=False)
        rings = a + [ring(d / 2.0, low, n), ring(d / 2.0, length - high, n)] + b
    return [W.flat_cut(q, flat) for q in rings] if flat else rings


def pin_rings(d, length, tip, head_d, head_h, flat, n):
    """a pin whose working length stands on z = 0, its head (if any) below"""
    r, out = d / 2.0, []
    if head_d:
        c = min(0.1 * d, head_h / 3.0)
        out += [ring(head_d / 2.0 - c, -head_h, n), ring(head_d / 2.0, -head_h + c, n), ring(head_d / 2.0, 0.0, n), ring(r, 0.0, n)]
    else:
        out += [ring(r - tip, 0.0, n), ring(r, 1.5 * tip, n)]
    out += [ring(r, length - 1.5 * tip, n), ring(r - tip, length, n)]
    return [W.flat_cut(q, flat) for q in out] if flat else out


def _made(manager, grain):
    """(the grain row, density's material, condition, printed or not, why not)"""
    g = row(manager, 'MechMaterialGrain', grain or 'mgr-pla-printed')
    if g is None:
        return None, '', '', False, 'no MechMaterialGrain %r' % grain
    return g, _g(g, 'material_ref', ''), _g(g, 'material_condition', '') or '', _g(g, 'shaping') == 'printed', None


def _rated(manager, kind, d, grain, load, angle, years):
    from mech_fasteners.custom.screw_suggest import screw_suggest
    if load in (None, ''):
        return None
    r = screw_suggest(manager, grain=grain, kind=kind, load_n=load, load_angle_deg=angle if angle not in (None, '') else (90 if kind == 'pin' else 0), years=years or 0, sizes=[d])
    return dict(ok=False, why=r['refusal']) if not r.get('ok') else dict(ok=r['enough'], used=r['used'], room_to=r['room_to'], load_n=r['load_n'], load_angle_deg=r['load_angle_deg'], years=r['years'],
                                                                       suggested=[x['geometry'] for x in r['suggested']])


def _flat(K, bed_flat, printed, r, root):
    """distance of the bed flat from the axis, or None"""
    if not (_yes(bed_flat, bool(K['bed_flat']) and printed)):
        return None
    return r - K['bed_flat_of_depth'] * (r - root)


def stud(manager=None, d_mm='', length_mm='', thread_low_mm='', thread_high_mm='', pitch_mm='', bed_flat='', grain='', load_n='', load_angle_deg='', years='', file='', form='', detail='', rule='', **_):
    """analysis mech-stud"""
    K, why = _rule(manager, rule)
    g, ref, cond, printed, why2 = _made(manager, grain)
    G, why3 = settings(manager, '', detail)
    if why or why2 or why3:
        return dict(ok=False, refusal=why or why2 or why3)
    d, L = _f(d_mm), _f(length_mm)
    p = _f(pitch_mm) or COARSE.get(d)
    if not d or not L or not p:
        return dict(ok=False, refusal='state d_mm and length_mm (and pitch_mm for a size with no coarse pitch held)')
    gap = K['gap_mm'] if printed else 0.0
    lo, hi = _f(thread_low_mm) or min(L / 2.0, 2.0 * d), _f(thread_high_mm) or min(L / 2.0, 2.0 * d)
    if lo < 0.5 * d or hi < 0.5 * d or lo + hi > L + 1e-9:
        return dict(ok=False, refusal='threads of %.3g and %.3g mm on a stud of %.3g: each at least half its size, together no longer than it' % (lo, hi, L))
    t = P.thread_dims(d, p, gap)
    flat = _flat(K, bed_flat, printed, t['d'] / 2.0, t['root'] / 2.0)
    out = _solid(stud_rings(t['d'], p, L, lo, hi, flat, G['points_round'], G['rings_per_pitch']), 'stud-M%gx%g' % (d, L), 'stud', manager, ref, cond, G,
                 ['one flat along it, to lie on the bed without supports'] if flat else [], _yes(file, False), form=form or 'glb')
    if not out.get('ok'):
        return out
    return dict(out, size='M%gx%g' % (d, p), d_mm=d, length_mm=L, thread_low_mm=lo, thread_high_mm=hi, plain_mm=L - lo - hi, core_mm=t['root'], bed_flat_from_axis_mm=flat, grain=_g(g, 'name'),
                carries=_rated(manager, 'stud', d, _g(g, 'name'), load_n, load_angle_deg, years), nuts=2, nut='mech-printed-nut or any M%g nut' % d,
                use='where no head fits or both sides must come apart; nothing to turn it by, so set one nut first')


def pin(manager=None, d_mm='', length_mm='', head_d_mm='', head_h_mm='', fit_gap_mm='', bed_flat='', grain='', load_n='', years='', file='', form='', detail='', rule='', **_):
    """analysis mech-pin"""
    K, why = _rule(manager, rule)
    g, ref, cond, printed, why2 = _made(manager, grain)
    G, why3 = settings(manager, '', detail)
    if why or why2 or why3:
        return dict(ok=False, refusal=why or why2 or why3)
    d, L, hd = _f(d_mm), _f(length_mm), _f(head_d_mm)
    if not d or not L:
        return dict(ok=False, refusal='state d_mm (the hole it goes in) and length_mm')
    gap = _f(fit_gap_mm) if fit_gap_mm not in (None, '') else (K['pin_gap_mm'] if printed else K['pin_gap_cut_mm'])
    hh = (_f(head_h_mm) or 0.4 * d) if hd else 0.0
    real, tip = d - gap, K['pin_tip_of_size'] * d / 2.0
    if real <= 0 or L < 4.0 * tip or (hd and hd <= real):
        return dict(ok=False, refusal='a pin of %.3g x %.3g mm with a gap of %.3g%s cannot be made' % (d, L, gap, ' and a head of %.3g' % hd if hd else ''))
    r = real / 2.0
    flat = _flat(K, bed_flat, printed, r, 0.86 * r)
    out = _solid(pin_rings(real, L, tip, hd, hh, flat, G['points_round']), 'pin-%gx%g' % (d, L), 'pin', manager, ref, cond, G,
                 ['one flat along it, to lie on the bed without supports'] if flat else [], _yes(file, False), form=form or 'glb')
    if not out.get('ok'):
        return out
    return dict(out, size='%g x %g' % (d, L), hole_mm=d, made_mm=real, length_mm=L, point_mm=tip, bed_flat_from_axis_mm=flat, grain=_g(g, 'name'), carries=_rated(manager, 'pin', d, _g(g, 'name'), load_n, '', years),
                put_in_by='jgn-pin-inserter, by hand or by a robot', use='takes the sideways load so that the screws need not; holds nothing along itself')
