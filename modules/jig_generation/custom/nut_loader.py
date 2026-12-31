"""
@module jig_generation.custom.nut_loader

Putting nuts into side slots, by hand and by an arm in the same way (isle, 2026-12-30: 24 nuts for a small shelf).

  tray    square pockets in rows, each with room beside it for the fingers: every nut stands at a known place, half proud
  guide   a plate on the part's face, held against two of its edges, with a chute over every slot: a wide mouth catches the nut, the chute sets it straight
  stick   pushes the nut home; its shoulder comes to rest on the guide, so every nut ends at the same depth
  rib     one small rib in each slot, on the wall away from the screw's head: the nut squeezes it flat, is held by it while the part is carried, and is
          pressed onto the wall it will be tightened against. It stands sideways to the printer's layers, so its size does not depend on them

Square nuts: a hexagon one lies in its slot corner first and is longer that way. Solids for the CAD worker, mm; the guide's z = 0 is the part's face. MODEL, NOT MEASURED.
"""
import json
import math

from polariNoCode.analysis_calls import read_only

VERSION = 'jgn-nut-1'
LOADER = dict(nut_mm=10.0, nut_high_mm=7.5, slot_mm=[10.3, 7.8], print_error_mm=0.1, rib_proud_mm=0.6, rib_wide_mm=0.6, rib_long_mm=2.0, friction=0.3, relaxes_to=0.5, chute_play_mm=0.25, straight_mm=11.0, mouth_deep_mm=3.0, catch_mm=3.0, step_mm=0.6, lowered_mm=4.5,
              # isle's MuJoCo runs, 11 straight, 3 x 3 mouth, friction 0.3: lowered by the tips until 4.5 mm in, never dropped. A 6 mm
              # deep mouth was worse: the nut was let go while it still hung in the mouth, and fell over
              seen=dict(off_mm=2.0, and_lean_or_turn_deg=5.0, off_alone_mm=2.8),
              plate_mm=4.0, fence_mm=5.0, fence_down_mm=8.0, fence_play_mm=0.2, stick_play_mm=0.4, stick_head_mm=[24.0, 14.0, 22.0], pocket_play_mm=0.6, pocket_deep_mm=4.5, finger_mm=6.0, finger_air_mm=2.0, finger_wide_mm=14.0, floor_mm=3.0)


def _num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _list(v):
    return json.loads(v) if isinstance(v, str) and v.strip() else v or []


def knobs(manager):
    for r in (((getattr(manager, 'objectTables', None) or {}).get('JigKnobSet') or {}).values() if manager else []):
        g = (lambda k, r=r: r.get(k) if isinstance(r, dict) else getattr(r, k, None))
        if g('name') == 'knobs:NUT-LOADER@' + VERSION:
            return dict(LOADER, **json.loads(g('knobs_json') or '{}'))
    return dict(LOADER)


def _box(x0, x1, y0, y1, z0, z1):
    return dict(kind='box', origin=[round(v, 5) for v in (x0, y0, z0)], size=[round(v, 5) for v in (x1 - x0, y1 - y0, z1 - z0)])


def _mid(x, y, a, b, z0, z1):
    return _box(x - a / 2.0, x + a / 2.0, y - b / 2.0, y + b / 2.0, z0, z1)


def _fuse(q):
    out = q[0]
    for s in q[1:]:
        out = dict(kind='fuse', base=out, tool=s)
    return out


def _cut(a, *b):
    return dict(kind='cut', base=a, tool=_fuse(list(b)))


def ribs(k, press_mpa):
    """push to seat a nut past the rib, and what holds it after: least and most over the printing error of nut and slot. A rib squeezed by e is flat over 2 e; the nut
    rubs on it and on the wall across"""
    a, L, mu = k['slot_mm'][1], k['rib_long_mm'], k['friction']
    out = []
    for err in (-2 * k['print_error_mm'], 0.0, 2 * k['print_error_mm']):
        e = max(0.0, k['nut_high_mm'] - (a - k['rib_proud_mm']) + err)
        n = press_mpa * min(2 * e, k['rib_wide_mm']) * L
        out.append(dict(squeezed_mm=e, push_n=2 * mu * n, holds_n=2 * mu * n * k['relaxes_to']))
    return out


def sample(k):
    """a small block with one slot, its rib and the screw's hole, to try nut, rib and screw on: the slot opens at y = 0, the screw's head is below"""
    s, h = k['slot_mm']
    r = k['rib_proud_mm']
    zb = 4.0
    block = _cut(_box(-12.0, 12.0, 0.0, 14.0, 0.0, zb + h + 4.0), _box(-s / 2, s / 2, -1.0, s, zb, zb + h), dict(kind='cylinder', r=3.3, h=zb + h + 6.0, origin=[0.0, 5.15, -1.0], axis=[0, 0, 1]))
    y0 = 2.5 - k['rib_long_mm'] / 2.0
    return dict(kind='fuse', base=block, tool=_box(-k['rib_wide_mm'] / 2, k['rib_wide_mm'] / 2, y0, y0 + k['rib_long_mm'], zb + h - r, zb + h + 0.5))


@read_only
def nut_loader(manager=None, places='', long_mm='', wide_mm='', count='', nut_g='', push_n='', mirror='', catch_mm=''):
    """analysis jgn-nut-loader"""
    from mech_fasteners.custom.fasteners import _g, _j, _rows
    k = knobs(manager)
    if _num(catch_mm) is not None:
        k['catch_mm'] = _num(catch_mm)
    try:
        P = [(float(a), float(b)) for a, b in _list(places)]
    except (TypeError, ValueError):
        P = []
    L, W = _num(long_mm), _num(wide_mm)
    if not P or not L or not W or any(not 0 < a < L or not 0 < b < W for a, b in P):
        return dict(ok=False, error='state places, a JSON list of [x, y] of the slots on the part\'s face (mm from its two fenced edges; the slot\'s width runs along x), and the face\'s long_mm (x) and wide_mm (y)')
    s, h = k['slot_mm']
    c, t = k['chute_play_mm'], k['straight_mm'] + k['mouth_deep_mm']
    cx, cy, m = s + 0.0 + c, h + c, k['catch_mm']
    ox, oy = cx + 2 * m + 2.4, cy + 2 * m + 2.4
    near = min([max(abs(a[0] - b[0]) / ox, abs(a[1] - b[1]) / oy) for i, a in enumerate(P) for b in P[i + 1:]] or [9.0])
    if near < (ox - 1.2) / ox - 1e-9:
        return dict(ok=False, error='two slots are too near for a chute each: they need %.3g mm along or %.3g across; a smaller mouth (catch_mm) needs less' % (ox - 1.2, oy - 1.2))
    crush = next((float(_j(_g(r, 'strengths_json'))['crush_flat']) for r in _rows(manager, 'MechPrintedPlastic') if _j(_g(r, 'strengths_json')).get('crush_flat')), None)
    if crush is None:
        return dict(ok=False, error='nothing states what a printed rib is pressed flat at')
    rb = ribs(k, crush)
    sg = -1.0 if str(mirror).strip().lower() in ('yes', 'true', '1') else 1.0
    g, f, p = k['fence_play_mm'], k['fence_mm'], k['plate_mm']
    x1, y1 = max(a for a, _b in P) + ox / 2.0 + 2.0, max(b for _a, b in P) + oy / 2.0 + 2.0
    flip = lambda q: dict(q, origin=[q['origin'][0], round(-q['origin'][1] - q['size'][1], 5) if sg < 0 else q['origin'][1], q['origin'][2]])  # noqa: E731
    solid = [_box(-g - f, x1, -g - f, y1, 0.0, p), _box(-g - f, -g, -g - f, y1, -k['fence_down_mm'], p), _box(-g - f, x1, -g - f, -g, -k['fence_down_mm'], p)] + [_mid(a, b, ox, oy, 0.0, t) for a, b in P]
    steps = max(1, int(math.ceil(k['mouth_deep_mm'] / k['step_mm'] - 1e-9)))
    tool = []
    for a, b in P:
        tool.append(_mid(a, b, cx, cy, -1.0, t + 1.0))
        for i in range(steps):
            e = 2 * m * (i + 1) / steps
            tool.append(_mid(a, b, cx + e, cy + e, t - (steps - i) * k['mouth_deep_mm'] / steps, t + 1.0))
    clear = [y for y in (max((b for _a, b in P if b < W / 2.0), default=0.0) + oy / 2 + 3, min((b for _a, b in P if b > W / 2.0), default=0.0) - oy / 2 - 3)]
    if clear[1] - clear[0] > 20 and x1 > 40:
        tool.append(_box(10.0, x1 - 10.0, clear[0], clear[1], -1.0, p + 1.0))
    guide = _cut(_fuse([flip(q) for q in solid]), *[flip(q) for q in tool])
    A, B, H = k['stick_head_mm']
    deep = t + (s - k['nut_mm']) / 2.0                                  # the nut ends as far inside the face as its slot is wider than it
    stick = _fuse([_mid(0, 0, s - k['stick_play_mm'], h - k['stick_play_mm'], -deep, 0.01), _mid(0, 0, A, B, 0.0, H)])
    n = int(_num(count) or len(P))
    px, py = k['finger_wide_mm'] + 4.0, k['nut_mm'] + k['finger_mm'] + 2 * k['finger_air_mm']        # the fingers close along y: one finger and its air between two nuts
    cols = max(1, min(n, int(math.ceil(math.sqrt(n * py / px)))))
    rows = int(math.ceil(n / cols))
    q = k['nut_mm'] + k['pocket_play_mm']
    spots = [((i % cols + 0.5) * px, (i // cols + 0.5) * py) for i in range(n)]
    v = k['nut_high_mm'] + k['pocket_play_mm']
    tray = _cut(_box(0.2, cols * px - 0.2, 0.2, rows * py - 0.2, 0, k['floor_mm'] + k['pocket_deep_mm']), *[_mid(a, b, v, q, k['floor_mm'], k['floor_mm'] + k['pocket_deep_mm'] + 1) for a, b in spots])
    G, F = _num(nut_g) or 0.9, _num(push_n) or 20.0
    checks = dict(push=dict(verdict='passes' if rb[-1]['push_n'] <= F else 'fails', most_n=rb[-1]['push_n'], given_n=F), stays=dict(verdict='passes' if rb[0]['holds_n'] >= 20 * G * 9.81e-3 else 'fails', least_n=rb[0]['holds_n'], nut_weighs_n=G * 9.81e-3,
                                                                                                                                             why='twenty times its weight, for jerks and knocks'),
                  catch=dict(verdict='passes' if k['lowered_mm'] - k['mouth_deep_mm'] >= 1.5 - 1e-9 else 'fails', nut_may_miss_by_mm=min(k['seen']['off_mm'], m), leaning_or_turned_deg=k['seen']['and_lean_or_turn_deg'], let_go_in_the_straight_part_mm=k['lowered_mm'] - k['mouth_deep_mm'], why='simulated by isle, the nut lowered 4.5 mm in; dropped it tips over'))
    return dict(ok=True, version=VERSION, nut=dict(shape='square', across_mm=k['nut_mm'], high_mm=k['nut_high_mm'], make='mech-printed-nut, shape=square'), slot=dict(mm=k['slot_mm'], ribs=1, rib_mm=dict(
        proud=k['rib_proud_mm'], wide=k['rib_wide_mm'], long=k['rib_long_mm']), where='on the wall away from the screw\'s head, in the middle of its width, 2.5 behind the face, running along the push', over_the_printing_error=rb), checks=checks,
                verdict='passes' if all(x['verdict'] == 'passes' for x in checks.values()) else 'fails', parts=dict(sample=dict(spec=sample(k), quantity=1), guide=dict(spec=guide, quantity=1), stick=dict(spec=stick, quantity=1), tray=dict(spec=tray, quantity=1)),
                guide=dict(high_mm=t, chutes=len(P), mirrored=sg < 0, locates=['two edges of the part, by fences %.3g deep' % k['fence_down_mm']]), stick=dict(foot_mm=deep, head_mm=[A, B, H], nut_ends_inside_mm=(s - k['nut_mm']) / 2.0),
                tray=dict(mm=[cols * px, rows * py, k['floor_mm'] + k['pocket_deep_mm']], nuts_at_mm=[[round(a, 2), round(b, 2)] for a, b in spots], nut_top_mm=k['floor_mm'] + k['nut_mm'], proud_mm=k['nut_mm'] - k['pocket_deep_mm'], fingers_close_along='y'),
                routes=dict(hand='guide on, a nut in every chute, push each home with the stick, guide off', machine='tips pinch a nut in the tray by its two sides and lower it until 4.5 mm of it are in the straight chute, only then let go; then take the stick by its head and push each home'),
                not_modelled=['how a rib that has been squeezed once holds a second nut', 'nuts standing askew in the mouth'])
