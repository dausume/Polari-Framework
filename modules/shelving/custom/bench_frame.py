"""
@module shelving.custom.bench_frame

THE FRAME OF A BENCH: slotted aluminium bars that carry the top and hold the drawer cabinets off the ground, so that the cabinets carry only themselves (econ's search 2026-12-31: cabinets are at most 590
high on our laser, a bench is 900). Dustin the same day: above a certain size "dedicated shelving where the top of the shelving is the assembly space".

  build(order, stock)    -> dict(fits, best, others, why_not, not_checked): bar and bracing chosen, the lightest first, then those with fewer parts
  order   dict(bays_mm [clear width between the legs, for each cabinet], deep_mm (of the frame, front to back), high_mm (upper side of the frame), lift_mm (upper side of the bars the cabinets stand on),
          cabinet_kg [each, full], top_kg (the top and what lies on it, spread), press_n (a press or a leaning person, anywhere on the top), push_n (sideways, at the top), sway_mm (allowed for that push),
          sag_mm (allowed of the top's bars), load_factor)

  FRAME   legs in pairs, front and rear, one pair more than there are cabinets; under each pair a rail along the ground; bars front and rear under the top and under the cabinets in every bay; bars front to
          back at the top and at the lift in every pair.
  BRACES  none, or two crossed steel wires in the back of one bay and in both outer sides, where nobody reaches in. Only the pulled one works.

Legs are taken as fixed to the top bars and free to turn at the ground: slotted joints yield, so this errs to the safe side only as far as the joints hold, which is a test still owed (sample-slip-t-slot).
Bars: mech.custom.families.extrusion_lattice, 6063-T5 as bar_unit holds it. mm, N, MPa, kg; pure. The loads are the caller's to state, none is assumed here.
"""
import json
import math

from polariNoCode.analysis_calls import read_only
from shelving.custom import bar_unit as B

G = 9.80665
#: bars by their preset name; use: share of the yield point; wire: steel, diameter, stress allowed (soft DC01's, as case_studies), stiffness
STOCK = dict(bars=('20x20-4', '30-4', '40x40-4-s10'), use=0.75, wire=2.0, wire_mpa=105.0, wire_e=210000.0, turn=1.0)
_SEC = {}


def bar(name):
    if name not in _SEC:
        from mech.custom.families import extrusion_lattice as X
        spec = X.presets()[name]['spec']
        s = X.build(X.FAMILY, spec, emit_equations=False)['section']
        _SEC[name] = dict(size=float(X.SYSTEMS[spec['system']]['pitch_mm']), area=float(s['area_mm2']), i=float(min(s['ixx_mm4'], s['iyy_mm4'])), z=float(min(s['wx_mm3'], s['wy_mm3'])))
    return _SEC[name]


def lengths(o, b):
    """-> [(what, how many, length)]"""
    n = len(o['bays_mm'])
    deep = o['deep_mm'] - 2 * b
    out = [('rail on the ground', n + 1, o['deep_mm']), ('leg', 2 * (n + 1), o['high_mm'] - 2 * b), ('side bar at the top', n + 1, o['deep_mm']), ('side bar under the cabinets', n + 1, deep)]
    for w in sorted(set(o['bays_mm'])):
        out += [(what, 2 * o['bays_mm'].count(w), float(w)) for what in ('front and rear bar at the top', 'front and rear bar under the cabinets')]
    return out


def judge(o, name, braced, st):
    s, m = bar(name), B.MATERIALS['metal']
    b, e, f = s['size'], m['e'], o['load_factor']
    n = len(o['bays_mm'])
    wide, most = max(o['bays_mm']), max(o['cabinet_kg'])
    run = sum(o['bays_mm'])
    leg = o['high_mm'] - 2 * b
    cut = lengths(o, b)
    kg = sum(c * l for _, c, l in cut) * s['area'] * m['kg_m3'] * 1e-9
    allow = st['use'] * m['yield_mpa']
    # the top's bars: half the spread load of their bay on each, and the press on the middle of one
    q = o['top_kg'] * G / run / 2.0
    top_mpa = f * (q * wide ** 2 / 8.0 + o['press_n'] * wide / 4.0) / s['z']
    top_sag = (5 * q * wide ** 4 / 8.0 + o['press_n'] * wide ** 3) / (48.0 * e * s['i'])
    # the bars under the cabinets, each half of the heaviest
    c = most * G / 2.0 / wide
    lift_mpa = f * c * wide ** 2 / 8.0 / s['z']
    # a leg: its share of all that stands on it, the press beside it, and the bending of a push when nothing braces it
    down = f * ((sum(o['cabinet_kg']) + o['top_kg'] + kg) * G / (2 * n if n > 1 else 4) + o['press_n'])
    legs = 2 * (n + 1)
    each = 3 * e * s['i'] / leg ** 3
    out = {}
    for way, long_ in (('sideways', wide), ('front to back', o['deep_mm'] - 2 * b)):
        diag = math.hypot(leg, long_)
        cos = long_ / diag
        count = 1 if way == 'sideways' else 2                       # wires pulled at a time: one bay's back, both outer sides
        k_wire = count * st['wire_e'] * math.pi * st['wire'] ** 2 / 4.0 / diag * cos ** 2 if braced else 0.0
        k = legs * each + k_wire
        x = o['push_n'] / k
        out[way] = dict(sway=x, leg_mpa=f * each * x * leg / s['z'], wire_mpa=f * k_wire * x / count / cos / (math.pi * st['wire'] ** 2 / 4.0) if braced else 0.0)
    sway = max(v['sway'] for v in out.values())
    crush = down / s['area'] + max(v['leg_mpa'] for v in out.values())
    free = 1.0 if braced else 2.0                                   # held at its head by the braces, or not
    buckle = math.pi ** 2 * e * s['i'] / (free * leg) ** 2
    wire = max(v['wire_mpa'] for v in out.values())
    why = [w for w, bad in (('the bars under the top bear %.0f MPa, %.0f allowed' % (top_mpa, allow), top_mpa > allow), ('they sag %.1f mm, %.1f allowed' % (top_sag, o['sag_mm']), top_sag > o['sag_mm']),
                            ('the bars under the cabinets bear %.0f MPa, %.0f allowed' % (lift_mpa, allow), lift_mpa > allow), ('the top sways %.1f mm when pushed, %.1f allowed' % (sway, o['sway_mm']), sway > o['sway_mm']),
                            ('a leg bears %.0f MPa, %.0f allowed' % (crush, allow), crush > allow), ('a leg bears %.0f N and would buckle at %.0f' % (down, buckle), down > st['use'] * buckle),
                            ('a wire bears %.0f MPa, %.0f allowed' % (wire, st['wire_mpa']), wire > st['wire_mpa'])) if bad]
    return dict(bar=name, size_mm=b, braced=braced, kg=kg, parts=sum(c for _, c, _ in cut) + (6 if braced else 0), cut=cut, why=why, sway_mm=sway, sag_mm=top_sag, top_mpa=top_mpa, leg_n=down, wire_mpa=wire,
                cabinet_joint_n=f * most * G / 4.0, press_joint_n=f * (o['press_n'] + q * wide) / 2.0)


def build(order, st):
    need = {'bays_mm', 'deep_mm', 'high_mm', 'lift_mm', 'cabinet_kg', 'top_kg', 'press_n', 'push_n', 'sway_mm', 'sag_mm', 'load_factor'}
    if set(order) != need or not order['bays_mm'] or len(order['bays_mm']) != len(order['cabinet_kg']) or order['load_factor'] < 1 or min(order['bays_mm'] + [order['deep_mm'], order['high_mm'], order['sway_mm'], order['sag_mm']]) <= 0:
        raise ValueError('bench_frame: an order states %s; a load for each bay; sizes above 0; a factor of 1 or more' % ', '.join(sorted(need)))
    if not 0 < order['lift_mm'] < order['high_mm']:
        raise ValueError('bench_frame: the cabinets stand somewhere between the ground and the top')
    rows = [judge(order, n, w, st) for n in st['bars'] for w in (False, True)]
    good = sorted((r for r in rows if not r['why']), key=lambda r: (r['kg'], r['parts']))
    front = []
    for r in good:
        if not front or r['parts'] < front[-1]['parts']:
            front.append(r)
    return dict(fits=bool(front), best=front[0] if front else None, others=front[1:], ruled_out=[r for r in rows if r['why']], why_not='' if front else '; '.join(rows[-1]['why']),
                not_checked=['at what force a slotted joint slips: a cabinet asks %.0f N of each of its four, a press %.0f N' % ((front[0]['cabinet_joint_n'], front[0]['press_joint_n']) if front else (0, 0)),
                             'whether the bench tips with drawers out: the search does that with all its weights', 'the top itself', 'how cabinets are fastened to their bars', 'no metal saw is among our tools yet'])


@read_only
def frame_build(manager=None, order_json=''):
    """the analysis shelving-bench-frame: an order as build() takes it, as JSON"""
    try:
        return dict(build(json.loads(order_json) if isinstance(order_json, str) else order_json, STOCK), ok=True)
    except (TypeError, KeyError, ValueError) as exc:
        return dict(ok=False, error='the order is not right: %s' % exc)
