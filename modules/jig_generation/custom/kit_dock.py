"""
@module jig_generation.custom.kit_dock

Between a printer, a kit and an assembly (isle, 2026-12-30, on Dustin's two orchestrators): one builds complete kits from the printer's plates, one builds the thing from a kit
that is put down roughly in its place.

  part release   what it takes to get a printed part off its plate, by tilting it or by pushing it, against what an arm can give
  kit dock       four corner pieces with cone-topped posts: a kit set down a little off slides home by its own weight. One put down more roughly on the table is
                 pushed home against two stops. Buttons that swing over its foot keep it from tipping while a bin is pulled
  screw tray     screws standing, heads up, each kept from turning by its own flat, with room for the arm's finger tips

Solids for the CAD worker, mm. MODEL, NOT MEASURED but for the glass-bed tests named.
"""
import json
import math

from polariNoCode.analysis_calls import read_only

VERSION = 'jgn-kit-1'
KIT = dict(cube_mm=20.0, cube_least_n=15.88, cube_most_n=50.59, cube_source='Spitaels et al., ESAFORM 2024, Mat. Res. Proc. 41, 90-99, doi 10.21741/9781644903131-10, CC BY 3.0: PLA cubes 20 mm wide on a glass bed kept at 60 C, pushed on a whole face',
           arm_push_n=20.0, post_mm=20.0, post_tip_mm=4.0, post_straight_mm=8.0, post_cone_mm=8.0, play_mm=0.5, frame_t_mm=5.0, stop_high_mm=12.0, stop_t_mm=8.0, print_most_mm=[116.0, 116.0, 115.0], friction=0.3, foot_mm=6.0, button_mm=[36.0, 12.0, 6.0], pull_most_n=22.2,
           screw_play_mm=0.3, finger_mm=6.0, finger_air_mm=2.0, finger_wide_mm=14.0, floor_mm=2.0, head_seat_mm=1.5)


def _num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def knobs(manager):
    for r in (((getattr(manager, 'objectTables', None) or {}).get('JigKnobSet') or {}).values() if manager else []):
        g = (lambda k, r=r: r.get(k) if isinstance(r, dict) else getattr(r, k, None))
        if g('name') == 'knobs:KIT@' + VERSION:
            return dict(KIT, **json.loads(g('knobs_json') or '{}'))
    return dict(KIT)


def _box(x0, x1, y0, y1, z0, z1):
    return dict(kind='box', origin=[round(v, 5) for v in (x0, y0, z0)], size=[round(v, 5) for v in (x1 - x0, y1 - y0, z1 - z0)])


def _cyl(r, z0, h, x=0.0, y=0.0):
    return dict(kind='cylinder', r=round(r, 5), h=round(h, 5), origin=[round(x, 5), round(y, 5), round(z0, 5)])


def _fuse(q):
    out = q[0]
    for s in q[1:]:
        out = dict(kind='fuse', base=out, tool=s)
    return out


def _cut(a, *b):
    return dict(kind='cut', base=a, tool=_fuse(list(b)))


@read_only
def part_release(manager=None, foot_a_mm='', foot_b_mm='', high_mm='', arm_n=''):
    """analysis jgn-part-release"""
    k = knobs(manager)
    a, b, h = _num(foot_a_mm), _num(foot_b_mm), _num(high_mm)
    if not a or not b or not h or min(a, b, h) <= 0:
        return dict(ok=False, error='state foot_a_mm, foot_b_mm (what of the part touches the plate) and high_mm')
    F, c = _num(arm_n) or k['arm_push_n'], k['cube_mm']
    lo, hi = (v * c / 2.0 / (c ** 3 / 6.0) for v in (k['cube_least_n'], k['cube_most_n']))     # pull at the cube's edge, MPa: the push acts at half its height
    slim, long = min(a, b), max(a, b)
    W = long * slim ** 2 / 6.0
    tilt = [lo * W / h, hi * W / h]
    push = [v * a * b / c ** 2 for v in (k['cube_least_n'], k['cube_most_n'])]
    if tilt[1] <= F:
        way, why = 'tilt', 'pushed at its top across its narrow side it comes off even from a hot plate'
    elif tilt[0] <= F:
        way, why = 'tilt, perhaps', 'at the low end of what was measured it tilts off a hot plate, at the high end not'
    else:
        way, why = 'the plate must let go', 'far beyond the arm on a hot plate: only a plate that has let go by itself, or a person who bends it, frees this part; the arm just picks it up'
    return dict(ok=True, way=way, why=why, arm_n=F, tilt_at_the_top_n=tilt, push_low_n=push, edge_pull_mpa=[lo, hi], hot_share_the_arm_can_beat=min(1.0, max(F / tilt[1], F / push[1])), source=k['cube_source'],
                unknown='how much of this is left on a cooled, coated steel plate: no open figure was found; the arm tries once with its %g N and else waits' % F,
                patents='releasing parts by bending or heating a plate by machine has patents in force: not offered here before each has been looked at; letting a plate cool is free',
                basis='MODEL: the glass-bed cubes\' edge pull carried over to another foot and height; pushing carried over by area')


@read_only
def kit_dock(manager=None, long_mm='', wide_mm='', high_mm='', mass_kg='', pull_at_mm='', pull_n='', off_mm='', turned_deg=''):
    """analysis jgn-kit-dock"""
    k = knobs(manager)
    L, W, H, m = _num(long_mm), _num(wide_mm), _num(high_mm), _num(mass_kg)
    if not L or not W or not H or not m or min(L, W) < 3 * k['post_mm']:
        return dict(ok=False, error='state the kit\'s long_mm (x), wide_mm (y, the way its bins are pulled), high_mm and mass_kg; at least %.3g mm each way' % (3 * k['post_mm']))
    r, rt, p = k['post_mm'] / 2.0, k['post_tip_mm'] / 2.0, k['play_mm']
    st, co = k['post_straight_mm'], k['post_cone_mm']
    slope = math.degrees(math.atan2(co, r - rt))
    slides = math.tan(math.radians(slope)) > k['friction'] / (1.0 - 0.0)
    catch = (r - rt) + p
    table = []
    for t in (0.0, 1.0, 2.0, 3.0, 4.0, 5.0):
        s = math.sin(math.radians(t))
        table.append(dict(turned_deg=t, off_x_mm=max(0.0, catch - 0.35 * W * s), off_y_mm=max(0.0, catch - 0.35 * L * s)))
    posts = [(sx * 0.35 * L, sy * (W / 2.0 + p + r)) for sx in (-1, 1) for sy in (-1, 1)] + [(sx * (L / 2.0 + p + r), sy * 0.35 * W) for sx in (-1, 1) for sy in (-1, 1)]
    t_ = k['frame_t_mm']
    X, Y = L / 2.0 + p + 2 * r, W / 2.0 + p + 2 * r
    bw, bb, bt = k['button_mm']
    foot = k['foot_mm']
    # one corner piece, the one at +x +y; the others are it, turned or mirrored. z = 0 is where the posts begin to narrow; the kit stands on it at -st
    xi, yi = 0.35 * L - r - 3.0, 0.35 * W - r - 3.0
    one = dict(kind='screw-iso7046', d=2 * rt, L=co, dk=2 * r, dk_theo=2 * r, k=co)
    # the worker draws its cone at the origin only: a post is a part of its own, pressed into its piece by its peg
    post = _fuse([_cyl(r, -st, st), _cyl(r * 0.6, -st - t_, t_ + 0.01), one])
    mine = [(x, y) for x, y in posts if x > 0 and y > 0]
    corner = _cut(_box(xi, X, yi, Y, -st - t_, -st), *([_cyl(r * 0.6 + 0.1, -st - t_ - 1, t_ + 2, x, y) for x, y in mine] + [_cyl(2.6, -st - t_ - 1, t_ + 2, x, y) for x, y in ((X - 8.0, Y - 8.0), (xi + 10.0, yi + 10.0))]))
    size = [X - xi, Y - yi, t_]
    # the stops for a kit pushed home on the table: a strip with two screw holes, its lower edge cut free of dust
    sl = min(k['print_most_mm'][0] - 1.0, max(60.0, 0.45 * L))
    sh, sw = k['stop_high_mm'], k['stop_t_mm']
    stop = _cut(_fuse([_box(0.0, sl, 0.0, sw, 0.0, sh), _box(0.0, sl, 0.0, sw + 14.0, 0.0, 4.0)]), _box(-1.0, sl + 1.0, -1.0, 1.0, -1.0, 1.0), *[_cyl(2.6, -1.0, 6.0, x, sw + 7.0) for x in (10.0, sl - 10.0)])
    stand = _cut(_fuse([_cyl(7.0, 0.0, foot + 0.4), _box(-7.0, 7.0, -21.0, 0.0, 0.0, 4.0)]), _cyl(2.6, -1.0, foot + 3.0), _cyl(2.6, -1.0, 6.0, 0.0, -15.0))
    bx = [(sx * 0.18 * L, -(W / 2.0 + p + 8.0)) for sx in (-1, 1)]       # at the rear: pulling bins to the front lifts the kit's rear
    off, turn = _num(off_mm), _num(turned_deg)
    asked = None
    if off is not None:
        s_ = math.sin(math.radians(turn or 0.0))
        drops = off <= catch - 0.35 * max(L, W) * s_
        rub = k['friction'] * m * 9.81
        asked = dict(off_mm=off, turned_deg=turn or 0.0, way='drops home' if drops else 'push home', push_n=None if drops else rub, arm_can=drops or rub <= k['arm_push_n'],
                     free_table_mm=0.0 if drops else off + max(L, W) / 2.0 * s_ + 10.0,
                     how='' if drops else 'the kit stands on the table; the arm pushes it with closed tips, low down: first at the middle of its rear against the two stops in front, then at its far side against the stop at the side; then the buttons')
    button = _cut(_box(-bb / 2.0, bw - bb / 2.0, -bb / 2.0, bb / 2.0, 0.0, bt), _cyl(3.2, -1.0, bt + 2))
    P, at = _num(pull_n) or k['pull_most_n'], _num(pull_at_mm) or H
    tips = P * at
    stays = m * 9.81 * W / 2.0
    lift = max(0.0, (tips - stays) / W)
    return dict(ok=True, version=VERSION, catches=table, slope_deg=slope, slides_home=slides, play_mm=p, stands_mm=st, asked=asked, whole_mm=[2 * X, 2 * Y], corner_mm=size, one_print=all(a <= b for a, b in zip([max(size[0], size[1])] * 2, k['print_most_mm'])), posts_at_mm=[[round(a, 2), round(b, 2)] for a, b in posts], buttons_at_mm=[[round(a, 2), round(b, 2)] for a, b in bx],
                tipping=dict(pull_n=P, at_mm=at, tips_nmm=tips, weight_holds_nmm=stays, needs_buttons=tips * 1.5 > stays, button_holds_down_n=lift, pull_without_buttons_n=stays / 1.5 / at),
                kit_needs=dict(foot='a lip round its lower edge, %g high and at least 6 deep, plain and with a 1 mm chamfer below; nothing else sticks out below it' % foot, rear='the lip free for %g mm at each button' % bb),
                buttons=dict(count=2, move='swung over the lip by a push of a finger or a tip; an M5 screw is the pivot', shut='pointing at the kit'),
                parts=dict(corner=dict(spec=corner, quantity=4), post=dict(spec=post, quantity=8), stop=dict(spec=stop, quantity=3), button=dict(spec=button, quantity=2), stand=dict(spec=stand, quantity=2)),
                set_up='put the kit where it is to stand, lay the pieces against it with %.2g mm of card between, screw them to the table: so no frame larger than one print is needed' % p,
                routes=dict(hand='set the kit down between the posts, push the two buttons in', machine='the same: the arm lowers the kit, lets go, then pushes each button round with a closed tip'),
                not_modelled=['a kit whose mass lies far to one side may hang on one post: shake or press it down', 'the posts wear'])


@read_only
def screw_tray(manager=None, size_mm='', length_mm='', count='', columns=''):
    """analysis jgn-screw-tray"""
    from mech_fasteners.custom.printed_screws import printed_screw
    k = knobs(manager)
    d, Ls, n = _num(size_mm), _num(length_mm), int(_num(count) or 0)
    if not d or not Ls or n < 1:
        return dict(ok=False, error='state size_mm, length_mm and count of the screws')
    s = printed_screw(manager, d_mm=d, length_mm=Ls)
    if not s.get('ok'):
        return dict(ok=False, error=s.get('refusal'))
    c, D, hh = k['screw_play_mm'], s['head_d_mm'], s['head_h_mm']
    flat = (s.get('bed_flat') or {}).get('from_axis_mm')
    px, py = max(D, k['finger_wide_mm']) + 4.0, D + k['finger_mm'] + 2 * k['finger_air_mm']        # the fingers close along y: one finger and its air between two heads
    cols = int(_num(columns) or max(1, round(math.sqrt(n * py / px))))
    rows = int(math.ceil(n / cols))
    seat = k['head_seat_mm']
    T = k['floor_mm'] + Ls + seat
    spots = [((i % cols + 0.5) * px, (i // cols + 0.5) * py) for i in range(n)]
    tools = []
    for x, y in spots:
        tools.append(_cyl(d / 2.0 + c, k['floor_mm'], T, x, y))
        head = _cyl(D / 2.0 + c, T - seat, seat + 1.0, x, y)
        # the head's flat looks along x, where no finger comes; the seat keeps a wall there
        tools.append(_cut(head, _box(x + flat + c, x + D, y - D, y + D, T - seat - 1, T + 2)) if flat else head)
    tray = _cut(_box(0.2, cols * px - 0.2, 0.2, rows * py - 0.2, 0, T), *tools)
    return dict(ok=True, version=VERSION, screw=s['size'] + ' x %g' % Ls, count=n, columns=cols, rows=rows, pitch_mm=[px, py], tray_mm=[cols * px, rows * py, T], head_proud_mm=hh - seat, screws_at_mm=[[round(a, 2), round(b, 2)] for a, b in spots],
                flat_looks='+x' if flat else None, fingers_close_along='y', one_print=max(cols * px, rows * py) <= k['print_most_mm'][0], screw_g=s.get('mass_g'), parts=dict(tray=dict(spec=tray, quantity=1)),
                note='the seat keeps each screw from turning, so its recess and its flat are where the arm expects them. A bit alone does not carry a plastic screw: the tips bring it to its hole, the driver follows')
