"""
@module mech_pulleys.custom.rod_pair

A joint driven from a unit further up the same link by TWO PARALLEL RODS instead of a cord: equal cranks on two parallel axes, a rod on each side of the line between them, one pulls while the other pushes.
Good for a joint that turns less than about 60 degrees each way, as the OpenArm's wrist bend (45): no cord, no tension to keep, parts our own tools make. The oldest linkage there is; nothing patented.

  rod_pair(...)   analysis mech-rod-pair

Forces: with the cranks square to the line in the middle position, each rod bears T / (2 r cos a) at the angle a. Checked: buckling (Euler, both ends pinned), the rod's stress, the pins in single shear and their
pressure in the eye, the room beside the hub, and what play in the pins does at the finger tips. Every crank and rod size tried is ranked by the rods' weight and the play. MODEL, nothing made.
"""
import json
import math

from polariNoCode.analysis_calls import read_only
from mech_pulleys.custom.joint_seat import rule

VERSION = 'mrp-1'


def _num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


@read_only
def rod_pair(manager=None, torque_nm='', apart_mm='', angle_deg='', hub_mm='', room_mm='', reach_mm='', knobs=''):
    """analysis mech-rod-pair"""
    T, L, a, hub, room, reach = (_num(x) for x in (torque_nm, apart_mm, angle_deg, hub_mm, room_mm, reach_mm))
    if None in (T, L, a, hub, room, reach) or min(T, L, hub, room, reach) <= 0:
        return dict(ok=False, error='state torque_nm (the most the joint asks), apart_mm (between the two axes), angle_deg (to each side of the middle), hub_mm (across the hub the rods must pass), room_mm (how far from the axis '
                                    'anything may reach) and reach_mm (axis to finger tips)')
    if not 0 < a <= 75:
        return dict(ok=False, error='angle_deg over 75 comes too near to the dead point: take a cord, a belt or gears')
    try:
        given = json.loads(knobs) if isinstance(knobs, str) and knobs else (knobs or {})
    except ValueError as e:
        return dict(ok=False, error='knobs is JSON: %s' % e)
    k, basis = rule(manager, 'mech-rod-pair')
    if set(given) - set(k):
        return dict(ok=False, error='no such knob: %s' % sorted(set(given) - set(k)))
    k, c = dict(k, **given), math.cos(math.radians(a))
    good, why = [], {}
    for r in k['cranks_mm']:
        F = T * 1e3 / (2 * r * c)
        for d in k['rods_mm']:
            area, inertia = math.pi * d * d / 4, math.pi * d ** 4 / 64
            hold = math.pi ** 2 * k['e_mpa'] * inertia / L ** 2
            pin = next((p for p in k['pins_mm'] if F * k['margin'] / (math.pi * p * p / 4) <= k['pin_mpa'] and F / (p * k['eye_wide_mm']) <= k['press_mpa'] and F * k['margin'] * k['pin_lever_mm'] / (math.pi * p ** 3 / 32) <= k['pin_bends_mpa']), None)
            bad = [w for w, no in (('a rod buckles', hold < k['buckle_margin'] * F), ('a rod is overstressed', F * k['margin'] / area > k['rod_mpa']), ('no pin bears it', pin is None),
                                   ('the rod strikes the hub when turned', r * c - d / 2 < hub / 2 + k['air_mm']), ('the crank is too long for the room', pin is not None and r + pin / 2 + k['crank_wall_mm'] > room)) if no]
            if bad:
                for w in bad:
                    why[w] = why.get(w, 0) + 1
                continue
            slack = k['play_mm'] / (r * c)                                               # to each side: half the play in each of a rod's two eyes; the second rod has the same play and takes none away
            stretch = F * L / (area * k['e_mpa']) / (r * c)
            good.append(dict(crank_mm=r, rod_mm=d, pin_mm=pin, pin_bends_mpa=round(F * k['pin_lever_mm'] / (math.pi * pin ** 3 / 32)), rod_n=round(F), buckles_at_n=round(hold), out_to_mm=round(r + pin / 2 + k['crank_wall_mm'], 1), rods_g=round(2 * area * L * k['rho'] * 1e-6, 1),
                             tip_play_each_way_mm=round(slack * reach, 3), tip_give_mm=round(stretch * reach, 3)))
    good.sort(key=lambda g: (g['tip_play_each_way_mm'] + g['tip_give_mm'] + g['rods_g'] * 1e-3, g['crank_mm']))
    return dict(ok=True, version=VERSION, verdict='found' if good else 'none', best=good[0] if good else None, others=good[1:6], refused=why, tried=len(k['cranks_mm']) * len(k['rods_mm']), rule=k, rule_basis=basis,
                note='the two axes must be parallel and on one link; the turning is passed on one to one',
                not_checked=['wear of the eyes', 'a stop before the dead point: the joint needs its own stops', 'the cranks themselves and how they sit on their shafts', 'the two rods lie in planes side by side: the small twist this puts on the cranks'])
