"""
@module shelving.custom.turning_cradle

A CRADLE THAT TURNS A HALF-MADE MACHINE OVER. In a Voron 0.2 no part is too heavy for our arm, the machine itself is, and it is turned over three times while it is built (econ 2026-12-31, from the maker's manual). A hoist
lifts but does not turn. So the machine is held at both sides on one axis near its middles of weight and an arm turns it with a push:

  uprights   two, of plywood, bolted to the jig table, one on each side of the machine
  trunnions  a plate on each of the machine's free sides, screwed into the slots of its uprights, with a hub that turns in a plain bearing; the bearing is open above, a cap closes it, so that the machine is let in from above
  drag       a spring presses a felt or wooden ring on one trunnion, harder than the machine can ever pull round by itself: so it stays wherever it is let go, with no power and nobody holding it
  index pin  drops into a hole at each place where work is done; it takes what the arm pushes while it works, the drag does not have to

  axis(stages)   the place for the axis at which the hardest of all stages pulls round least (least greatest of weight x distance) -> dict(back_mm, up_mm, nm: greatest, each)
  build(order)   -> dict(ok, why, axis, drag_nm, push_n, ...)
      order dict(stages [{name, kg, middle_mm [back, up] (from the frame's middle), stops_deg}], axis_mm or None (find it), swing_mm (radius swept about that axis), across_mm (between the frame's side faces), gap_mm (frame to
      upright), over_mm (air under the swing), drag_over (how many times the pull the drag is, at least 1.2), drag_part (how far the drag may wander: 0.3 = 30 %), lever_mm (from the axis to where the arm pushes), arm_push_n (what
      an arm may push while it turns), jam_n and jam_mm (the hardest push while the machine is locked, and how far from the axis), pin_mm, pin_r_mm, trunnion_mm (journal), board_mm (width of an upright), screws_mm
      [[back, up], ...] (the screws of ONE side, from the axis: they must lie on the frame's bars, so a plate reaches out to them), slip_n (what one screw's nut holds in the slot against slipping), slip_basis, sunk_axis_mm (let into a bench top, the axis stays at least so far over it, or the work faces are lost in the hole), factor)
mm, N, N m, kg; pure. Untested.
"""
import json
import math

from polariNoCode.analysis_calls import read_only
from shelving.custom import bench_frame as F
from shelving.custom import plywood_cabinet as PC

G = 9.80665
STEEL_PIN = 0.577 * 0.75 * 640.0
NOT_CHECKED = ('that the frame bears being held at its two sides only', 'wires and hoses that hang out while it turns', 'the drag as really made: it wanders with damp and wear; measure it', 'how the arm finds its hold to push, and pulls the pin',
               'putting the machine in and taking it out: 6 kg at the end, for the hoist or a person', 'the reach: the machine stands higher in the cradle than on the table')


def axis(stages):
    """by walking downhill from the middle: the greatest of weight x distance has one lowest place"""
    pull = lambda b, u: max(s['kg'] * G * math.hypot(s['middle_mm'][0] - b, s['middle_mm'][1] - u) for s in stages) * 1e-3
    b, u = (sum(s['middle_mm'][i] for s in stages) / len(stages) for i in (0, 1))
    step = 64.0
    while step > 1e-4:
        best = min(((pull(b + i * step, u + j * step), b + i * step, u + j * step) for i in (-1, 0, 1) for j in (-1, 0, 1)), key=lambda q: q[0])
        if best[0] < pull(b, u) - 1e-12:
            b, u = best[1:]
        else:
            step /= 2.0
    return at(stages, b, u)


def at(stages, b, u):
    each = {s['name']: s['kg'] * G * math.hypot(s['middle_mm'][0] - b, s['middle_mm'][1] - u) * 1e-3 for s in stages}
    return dict(back_mm=b, up_mm=u, nm=max(each.values()), each=each)


def build(o):
    need = {'stages', 'axis_mm', 'swing_mm', 'across_mm', 'gap_mm', 'over_mm', 'drag_over', 'drag_part', 'lever_mm', 'arm_push_n', 'jam_n', 'jam_mm', 'pin_mm', 'pin_r_mm', 'trunnion_mm', 'board_mm', 'screws_mm',
            'slip_n', 'slip_basis', 'sunk_axis_mm', 'factor'}
    if set(o) != need or not o['stages'] or any(set(s) != {'name', 'kg', 'middle_mm', 'stops_deg'} or s['kg'] <= 0 for s in o['stages']) or not o['slip_basis'] or len(o['screws_mm']) < 2 or o['drag_over'] < 1.2 or not 0 <= o['drag_part'] < 1 or o['factor'] < 1:
        raise ValueError('turning_cradle: an order states %s; the drag at least 1.2 times the pull' % ', '.join(sorted(need)))
    f, a = o['factor'], at(o['stages'], *o['axis_mm']) if o['axis_mm'] else axis(o['stages'])
    kg = max(s['kg'] for s in o['stages'])
    drag = o['drag_over'] * a['nm'] / (1.0 - o['drag_part'])          # set so that on its weakest day it still holds
    hardest = drag * (1.0 + o['drag_part']) + a['nm']                # on its strongest day, uphill
    push = hardest * 1e3 / o['lever_mm']
    high = o['swing_mm'] + o['over_mm']
    locked = f * o['jam_n'] * o['jam_mm']                           # N mm on the pin, the drag's help left out
    pin = locked / o['pin_r_mm'] / (math.pi / 4.0 * o['pin_mm'] ** 2)
    radii = [math.hypot(*q) for q in o['screws_mm']]
    slot = locked * max(radii) / (2.0 * sum(r * r for r in radii)) + f * kg * G / 2.0 / len(radii)      # turning and weight on the farthest screw, both sides sharing
    bear = f * (kg * G / 2.0 + o['jam_n']) / (o['trunnion_mm'] * 12.0)
    # an upright: a board on edge, pushed at the axis along the axis (the weak way, all of the jam) and across
    why, board = [], None
    bends = min(F.IN_PLANE['pull'], F.IN_PLANE['press']) * F.SHORT / PC.SAFETY
    for n in range(2, 9):
        t = n * 6.0
        mpa = f * o['jam_n'] * high / (o['board_mm'] * (t - 6.0) ** 2 / 6.0) + f * o['jam_n'] * high / ((t - 6.0) * o['board_mm'] ** 2 / 6.0) if n > 1 else 1e9
        if mpa <= bends:
            board = dict(layers=n, thick_mm=t, mpa=mpa, allow=bends)
            break
    for w, bad in (('the arm must push with %.0f N, %.0f allowed: a longer lever, or an axis nearer the weight' % (push, o['arm_push_n']), push > o['arm_push_n']), ('the pin bears %.0f MPa, %.0f allowed' % (pin, STEEL_PIN), pin > STEEL_PIN),
                   ('a nut slips in its slot at %.0f N, %.0f asked' % (o['slip_n'], slot), slot > o['slip_n']), ('the bearing bears %.1f MPa of 7' % bear, bear > 7.0), ('no board up to 48 mm will do for the uprights', board is None),
                   ('the lever reaches beyond the swing', o['lever_mm'] > o['swing_mm'])):
        if bad:
            why.append(w)
    # its own weight: two uprights, a board under them as deep as the swing, 60 for trunnions, pin and screws of steel and aluminium
    t_ = (board or {}).get('thick_mm', 0.0)
    own = PC.DENSITY * 1e-9 * (2.0 * o['board_mm'] * t_ * (high + o['board_mm'] / 2.0) + (o['across_mm'] + 2.0 * (o['gap_mm'] + t_)) * 2.0 * o['swing_mm'] * 18.0) + 0.6
    stops = sorted({float(d) % 360.0 for s in o['stages'] for d in s['stops_deg']})
    wide = o['across_mm'] + 2.0 * (o['gap_mm'] + (board or {}).get('thick_mm', 0.0))
    return dict(ok=not why, why=why, own_kg=own, sink_most_mm=max(0.0, high - o['sunk_axis_mm']), axis=a, drag_nm=drag, hardest_nm=hardest, push_n=push, axis_over_table_mm=high, pin_mpa=pin, screw_n=slot, bearing_mpa=bear, board=board, stops_deg=stops, outer_mm=(wide, 2.0 * o['swing_mm'], high + o['board_mm'] / 2.0),
                room_mm=(wide, 2.0 * o['swing_mm'], high + o['swing_mm']), not_checked=list(NOT_CHECKED))


@read_only
def cradle_build(manager=None, order_json=''):
    """the analysis shelving-turning-cradle: an order as build() takes it, as JSON"""
    try:
        return dict(build(json.loads(order_json) if isinstance(order_json, str) else order_json), ok_order=True)
    except (TypeError, KeyError, ValueError) as exc:
        return dict(ok=False, ok_order=False, error='the order is not right: %s' % exc)
