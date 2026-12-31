"""
@module shelving.custom.arm_post

THE POST AN ARM HANGS FROM, held by the bench's FRAME. An OpenArm does not stand on a foot: it hangs from the side of a post, its shoulder some 300 to 500 mm over the top (697 in the maker's model; econ
2026-12-31, from openarm_description v2.0). So high up it would tear bolts out of a top (bench_top.tilts). Here the post goes down through a hole in the top and is held twice: at the rear bar under the top and at the
rear bar under the cabinets, right beside a leg, so that the leg takes what it hands over and no bar is bent in its middle.

  build(order, bars)   the lightest post that will do -> dict(fits, why_not, best, others, ruled_out, not_checked)
      order dict(arm (bench_frame.ARMS), shoulder_mm (over the top), nearest_mm (the nearest thing it could press on, from the shoulder), hold_mm (between the two bars that hold it), across_mm (between the leg beside
      it and the one across the bench), shift_mm (how far its hand may move from the post's bending alone when it stretches out with its load), load_factor)

The post is taken as a beam on its two holds with its upper end free. Checked: bending, short loads with the short factor and what always hangs there with the lasting one; the hand's movement; the wood where it is
held; what the leg beside it gets on top (leg_n, for bench_frame's order). mm, N, MPa, kg; pure. Nothing built or tried.
"""
import json
import math

from polariNoCode.analysis_calls import read_only
from shelving.custom import bench_frame as F
from shelving.custom import bench_top as T
from shelving.custom import plywood_cabinet as PC

BARS = ('40x40-4-s10',) + tuple('plywood-%d' % n for n in range(8, 21, 2))


def judge(o, name):
    a, s = F.ARMS[o['arm']], F.bar(name)
    up, hold, f = o['shoulder_mm'], o['hold_mm'], o['load_factor']
    ask = T.tilts(dict(arm=o['arm'], bolts_mm=1.0, shoulder_mm=up, nearest_mm=o['nearest_mm']))['moment_nmm']
    hangs = (a['moving_kg'] / 2.0 + a['held_kg']) * F.G * a['reach_mm']          # at the shoulder and all the way down: a weight held out sideways
    push = max(a['jam_n'] * a['reach_mm'] / o['nearest_mm'], 2.0 * a['jolt_n'])
    mpa, stays = f * ask / s['z'], f * hangs / s['z']
    # what hangs bends it: the shoulder goes sideways and turns; stretched out, the hand goes along with both
    ei = s['e'] * s['i']
    side, turn = hangs * up * (2.0 * hold + 3.0 * up) / (6.0 * ei), hangs * (hold + 3.0 * up) / (3.0 * ei)
    shift = math.hypot(side, turn * a['reach_mm'])
    upper, lower = f * (ask / hold + push), f * ask / hold
    b = s['size']
    dent = upper / (b * F.bar('plywood-8')['size'])                              # against a frame bar, or a block glued to it, of 48 mm
    long_ = up + hold + b
    why = [w for w, bad in (('bears %.1f MPa, %.1f allowed' % (mpa, s['allow'] * s['short']), mpa > s['allow'] * s['short']), ('bears %.1f MPa for years, %.1f allowed' % (stays, s['allow']), stays > s['allow']),
                            ('the hand moves %.1f mm when it stretches out, %.1f allowed' % (shift, o['shift_mm']), shift > o['shift_mm']),
                            ('presses %.1f MPa into its hold, %.1f allowed' % (dent, T.PRESS_FLAT * T.SHORT), dent > T.PRESS_FLAT * T.SHORT)) if bad]
    count, sheets = F.strips([('post', 1, long_)], s) if s['kind'] == 'plywood' else (0, 0)
    bed = PC.KNOBS['bed_mm'][0] * PC.KNOBS['bed_mm'][1] * 1e-6
    return dict(bar=name, kind=s['kind'], size_mm=b, long_mm=long_, kg=long_ * s['kg_m'] * 1e-3, strips=count, sheets_used={'%g' % PC.KNOBS['stock']['thick'][0]: dict(count=sheets, m2=sheets * bed)} if sheets else {},
                moment_nmm=ask, mpa=mpa, allow=s['allow'] * s['short'], stays_mpa=stays, shift_mm=shift, upper_n=upper, lower_n=lower, dent_mpa=dent, leg_n=ask / o['across_mm'], why=why)


def build(order, bars=BARS):
    need = {'arm', 'shoulder_mm', 'nearest_mm', 'hold_mm', 'across_mm', 'shift_mm', 'load_factor'}
    if set(order) != need or order['arm'] not in F.ARMS or min(order[k] for k in need - {'arm'}) <= 0 or order['load_factor'] < 1:
        raise ValueError('arm_post: an order states %s; arm is one of %s' % (', '.join(sorted(need)), ', '.join(F.ARMS)))
    rows = [judge(order, n) for n in bars]
    good = sorted((r for r in rows if not r['why']), key=lambda r: r['kg'])
    kinds = {}
    for r in good:
        kinds.setdefault(r['kind'], r)
    front = list(kinds.values())
    return dict(fits=bool(good), best=front[0] if good else None, others=front[1:], ruled_out=[r for r in rows if r['why']], why_not='' if good else '; '.join(rows[-1]['why']),
                not_checked=['how the arm is fastened to the post, and the post in its two holds: blocks and bolts are not drawn', 'the turning of the post about its own length', 'how far the frame itself gives under the arm (bench_frame says it for a push at the top)',
                             'the hole it leaves in the top', 'the rear of a cabinet beside it: the post takes its size from that bay'])


@read_only
def post_build(manager=None, order_json=''):
    """the analysis shelving-arm-post: an order as build() takes it, as JSON"""
    try:
        return dict(build(json.loads(order_json) if isinstance(order_json, str) else order_json), ok=True)
    except (TypeError, KeyError, ValueError) as exc:
        return dict(ok=False, error='the order is not right: %s' % exc)
