"""
@module shelving.custom.arm_mounts

WHERE THE ARMS OF A BENCH ARE MOUNTED, as something to search (Dustin 2026-12-31: a gantry above or below bench height, the arm hanging from it or standing on it, several gantries, or on a wall: whatever suits the
assembly in question; and nothing but the arm itself enters the airspace above the work area).

THE WORK SPACE IS A BOX: its bottom is the bench's top, its sides stand on the edges of the work area. JIGS are bolted to the bottom and to the sides. Arms stand outside the sides. Its top, if anything is configured
there, is a PLATE ON AN XY GANTRY, which may or may not turn; arms may hang from the plate, and a hoist (Dustin 2026-12-31).

  build(order)   every combination of mounts that the configuration allows, mixed as it may be: several rails, walls, posts -> dict(front, tried, good, refused {mount: why}, clash, not_checked). No single winner: front
                 holds those that no other beats in all of reach, reach by two arms at once, what they lift, weight, number of arms and walls needed; the caller's scenario picks.
      order dict(work_mm [wide, deep], levels_mm [heights over the top at which a hand must work, pointing straight down], air_mm (how high the work space is: the airspace kept free; None = without end, then nothing goes over it),
        arm (bench_frame.ARMS), shoulders_mm [heights over the top to try], allow {place: [kinds]}: THE CONFIGURATION: what may be mounted where, place
        one of y-, y+, x-, x+, top; what is not named is not allowed (a wall only where there is one), mounts_most (so many mounts together at most), on_rail_most (so many arms on one rail or plate at most), jigs [{name, on (bottom or a side), box_mm [[x0, x1], [y0, y1], [z0, z1]],
        works_mm [[x, y, z], ...] (where a hand must get to, pointing straight down)}]: an arrangement must reach them all, side_mm (how thick the panel is that a jig on a side is bolted to), plate dict(arms_apart_mm
        (between two arms on it), lift_kg (what its hoist lifts, 0 = none)) or None, off_mm (the shoulder stands so far outside the
        work area), offset_mm (between a rail's middle and the shoulder of the arm that hangs from it or stands on it), carriage_mm (along the rail), gap_mm (between the two bars of a rail), span_mm (between the
        posts or legs that hold a rail), nearest_mm, hold_mm, across_mm, shift_mm (as arm_post), load_factor, bench_mm (the top over the floor), door_mm [wide, high] (what a person reaches in through, from the front))

  KINDS  post      an upright beside the bench, fixed: arm_post
         wall      the same place on a wall; what its bolts are pulled with is told, whether the wall holds them is not known
         hanging   a rail over the shoulder, the arm under it          standing  a rail under the shoulder, the arm on it: above or below the top, as offset_mm says
         plate     the XY gantry over the top of the work space, fixed way round           turning plate  the same, its plate turns
         The plates go at the place 'top' and nowhere else. Several mounts may share a side, as long as nothing of theirs meets.
  Sides: y- is the front, where the person stands; y+ the rear; x-, x+ the ends.

A RAIL here is two plywood bars one above the other, `gap` apart, that take the arm's tilting as a pair of forces; each is bent by it between its supports. Over the top it needs posts, judged as arm_post judges them, one
of them taking everything when the carriage stands beside it; below the top the frame's legs hold it. Which guide runs on those bars, and what it bears, is mech_rails' matter.
PLAN A WORKS ON ONE SIDE of its rail only (one_side): beside the bench it faces the work.
REACH: the OpenArm's links (upper 220, fore 216, hand 212 mm to the tips of our narrow tray fingers; wrist 45 degrees each way: econ 2026-12-31 from the maker's v2.urdf), hand straight down. The maker's arm and plan B7 are taken to turn freely
about the upright through their shoulder (of B7 a sampling showed at least 52 % of the circle within 5 degrees of straight down, 81 within 10); plan A works in a plane only, see PLANE. Known for the OpenArms only. Doorway: assembly_orchestrator.ao_gantries. mm, N, MPa, kg; pure.
"""
import itertools
import json
import math

from assembly_orchestrator.custom import ao_gantries as D
from polariNoCode.analysis_calls import read_only
from shelving.custom import arm_post as A
from shelving.custom import bench_frame as F
from shelving.custom import bench_top as T
from shelving.custom import plywood_cabinet as PC

KINDS = ('post', 'wall', 'hanging', 'standing')
PLATES = ('plate', 'turning plate')
RAILED = ('hanging', 'standing') + PLATES
PLACES = D.SIDES + ('top',)
TRIES_MOST = 300000
LINKS = {n: dict(upper=220.0, fore=216.0, hand=212.0, wrist=45.0) for n in ('openarm-v2', 'openarm-own-a', 'openarm-own-b7')}
#: arms that, the hand pointing straight down, work in ONE upright plane only, square to their first joint's axis (joints 1, 4 and 6 of plan A turn about parallel axes: econ 2026-12-31). On a rail that axis lies along
#: the rail, which then gives the missing direction; under a plate it lies along the bench, unless the plate turns
PLANE = ('openarm-own-a',)
STEP = 25.0
RAILS = tuple('plywood-%d' % n for n in range(4, 21, 2))
NOT_CHECKED = ('whether B7 or the maker\'s arm gets at all of its circle, mounted this way round', 'plan A cannot turn its jaws about the upright on a rail: every piece must lie the same way round to it', 'an arm striking its own post or rail, the other arm, or the work', 'the guide on the rail, its '
               'carriage and the lock', 'the stand that raises an arm from its rail to its shoulder height: its weight and stiffness', 'drawers of the cabinets below, which a low rail in front bars', 'cables', 'how a rail is fastened to its posts or the frame', 'how far a rail itself lets the hand move', 'several arms on one rail count once in two_arms', 'a hand that must come at a jig from the side, or reach round one', 'what bolts a jig (ao_surfaces.layout and bolt_loads say it)', 'how the plate turns, its lock and its drive', 'lifts_kg: the hoist of a plate, or one arm in its worst pose, or two sharing a piece evenly where both get at it; the grip on it is not looked at')


def hand_down(arm, drop):
    """how far sideways from the shoulder the hand gets, pointing straight down, its tip `drop` below the shoulder -> (nearest, farthest) or None"""
    k = LINKS[arm]
    d, out = drop - k['hand'], []
    for i in range(181):
        w = math.radians(-k['wrist'] + i * k['wrist'] / 90.0)
        up = d - k['fore'] * math.cos(w)
        if abs(up) <= k['upper']:
            x = math.sqrt(k['upper'] ** 2 - up ** 2)
            out += [k['fore'] * math.sin(w) + x, k['fore'] * math.sin(w) - x]
    if not out:
        return None
    near = 0.0 if min(out) <= 0.0 <= max(out) else min(abs(v) for v in out)
    return near, max(abs(v) for v in out)


#: the elbow closes ONE way only, degrees (joint 4's limits in the maker's v2.urdf: 0 to 2.4435 rad)
BEND = 140.0


def one_side(arm, drop):
    """for an arm of PLANE: from where to where its hand gets sideways of the shoulder, pointing straight down, counted toward the ONE side its elbow lets it work on (below 0: past the shoulder to the other) -> or None.
    The upper arm leans that way, the forearm folds back under it; an arm turned round on its rail works on the other side instead, never on both"""
    k = LINKS[arm]
    d, out = drop - k['hand'], []
    for i in range(361):
        w = math.radians(-k['wrist'] + i * k['wrist'] / 180.0)
        c = (d - k['fore'] * math.cos(w)) / k['upper']
        for a in (math.acos(c), -math.acos(c)) if abs(c) <= 1.0 else ():
            if -1e-9 <= a - w <= math.radians(BEND):
                out.append(k['upper'] * math.sin(a) + k['fore'] * math.sin(w))
    return (min(out), max(out)) if out else None


def reach(o, kind, drop):
    """what gets() wants to know of the arm: (nearest, farthest), for an arm in a plane its one side"""
    if o['arm'] not in PLANE:
        return hand_down(o['arm'], drop)
    r = one_side(o['arm'], drop)
    return (max(0.0, r[0]), r[1]) if r and kind == 'turning plate' else r


def gets(o, kind, run, x, y, r):
    """does an arm on this mount get its hand over x, y? run: where its shoulder can be, r: reach()"""
    if o['arm'] in PLANE and kind != 'turning plate':
        if kind in ('post', 'wall'):
            return False                                            # a line, no area
        along = 1 if run[0] == run[2] else 0                        # the rail's way; under a plate along the bench
        p, u0, u1 = (x, y)[along], (run[0], run[1])[along], (run[2], run[3])[along]
        if not u0 - 1e-6 <= p <= u1 + 1e-6:
            return False
        q, c0, c1 = (x, y)[1 - along], (run[0], run[1])[1 - along], (run[2], run[3])[1 - along]
        toward = -1.0 if c0 == c1 and c0 > o['work_mm'][1 - along] / 2.0 else 1.0      # from a side it works inward; under a plate that does not turn, to the rear
        a, b = sorted(((q - c0) * toward, (q - c1) * toward))
        return b >= r[0] - 1e-9 and a <= r[1] + 1e-9
    near = math.hypot(x - min(max(x, run[0]), run[2]), y - min(max(y, run[1]), run[3]))
    far = math.hypot(max(abs(x - run[0]), abs(x - run[2])), max(abs(y - run[1]), abs(y - run[3])))
    return near <= r[1] and far >= r[0]                            # along the run the distance takes every value between the two


def _shoulders(o, kind, side):
    """the places the shoulder can take, (x0, y0, x1, y1): a point, or a run along a rail"""
    w, d, off, half = o['work_mm'][0], o['work_mm'][1], o['off_mm'], o['carriage_mm'] / 2.0
    if side == 'top':
        return half, half, w - half, d - half
    fixed = kind in ('post', 'wall')
    if side in ('y-', 'y+'):
        y = -off if side == 'y-' else d + off
        return (w / 2.0, y, w / 2.0, y) if fixed else (half, y, w - half, y)
    x = -off if side == 'x-' else w + off
    return (x, d / 2.0, x, d / 2.0) if fixed else (x, half, x, d - half)


def cover(o, kind, run, shoulder):
    """run: a point, a line along a side, or the whole field of a plate. The points of the work area this mount's arm gets at, for each level, as the bits of a number; and how many points there are"""
    w, d = o['work_mm']
    nx, ny = max(1, round(w / STEP)), max(1, round(d / STEP))
    pts = [((i + 0.5) * w / nx, (j + 0.5) * d / ny) for i in range(nx) for j in range(ny)]
    out = []
    for z in o['levels_mm']:
        r, bits = reach(o, kind, shoulder - z), 0
        for n, (x, y) in enumerate(pts) if r else ():
            if gets(o, kind, run, x, y, r):
                bits |= 1 << n
        out.append(bits)
    return out, len(pts)


def on_plate(o, run, shoulder, turns):
    """the points that TWO arms on one plate get at together: they hang arms_apart from one another; the plate stands as near over the point as it can (another place may do better: never too many points). An arm that
    turns freely: apart along the bench, or any way round when the plate turns. One that works in a plane: apart in that plane and facing each other, for side by side their planes never meet"""
    w, d = o['work_mm']
    nx, ny, s = max(1, round(w / STEP)), max(1, round(d / STEP)), o['plate']['arms_apart_mm'] / 2.0
    out = []
    for z in o['levels_mm']:
        r, bits = (one_side if o['arm'] in PLANE else hand_down)(o['arm'], shoulder - z), 0
        for n in range(nx * ny) if r else ():
            x, y = (n // ny + 0.5) * w / nx, (n % ny + 0.5) * d / ny
            ex, ey = x - min(max(x, run[0]), run[2]), y - min(max(y, run[1]), run[3])
            e = math.hypot(ex, ey)
            if o['arm'] in PLANE:
                if not turns and abs(ex) > 1e-6:
                    continue
                e = e if turns else ey                                # the two face each other, each works toward the other
                both = s + e, s - e
            else:
                both = (math.hypot(e, s),) * 2 if turns else (math.hypot(ex - s, ey), math.hypot(ex + s, ey))
            if r[0] <= min(both) and max(both) <= r[1]:
                bits |= 1 << n
        out.append(bits)
    return out


def _structure(o, kind, side, shoulder, arms):
    """what stands there besides the arm: boxes ((x0, x1), (y0, y1), (z0, z1)) with z over the top, thickness taken at the rail or post chosen; its weight, sheets and why it will not do"""
    f, w, d, off = o['load_factor'], o['work_mm'][0], o['work_mm'][1], o['off_mm']
    a = F.ARMS[o['arm']]
    why, kg, strips, parts, told = [], 0.0, [], [], {}
    rail_z = shoulder + {'hanging': 1, 'standing': -1}.get(kind, 0) * o['offset_mm']
    push = max(a['jam_n'] * a['reach_mm'] / o['nearest_mm'], 2.0 * a['jolt_n'])

    def post(high):
        got = A.build({'arm': o['arm'], 'shoulder_mm': high, **{k: o[k] for k in ('nearest_mm', 'hold_mm', 'across_mm', 'shift_mm', 'load_factor')}}, bars=A.BARS[1:])
        if not got['fits']:
            why.append('no post will do: %s' % got['why_not'])
        return got['best']

    def place(size, z0, z1, along=None):
        """a box outside the work area, its near face at off - half its size, never nearer than the edge"""
        lo = o['off_mm'] - size / 2.0
        run = along or (((w if side[0] == 'y' else d) - size) / 2.0, ((w if side[0] == 'y' else d) + size) / 2.0)
        if side == 'y-':
            return run, (-lo - size, -lo), (z0, z1)
        if side == 'y+':
            return run, (d + lo, d + lo + size), (z0, z1)
        return ((-lo - size, -lo) if side == 'x-' else (w + lo, w + lo + size)), run, (z0, z1)

    boxes = []
    if side == 'top':
        # two bars over the depth of the work, the plate running between them; they run on two bars each side, outside the work, on a post at each corner, none between (it would stand where a person reaches in). All of it above the work space
        m = T.tilts(dict(arm=o['arm'], bolts_mm=o['gap_mm'], shoulder_mm=o['offset_mm'], nearest_mm=o['nearest_mm']))
        n = arms * f * (m['side_n'] + push / 2.0)
        down = f * (arms * (a['kg'] + a['held_kg']) + o['plate']['lift_kg']) * F.G / 2.0
        z0, across = o['air_mm'], d + 2.0 * off
        bears = lambda s, long_: (n + down) * long_ / 4.0 / s['z'] <= s['allow'] * s['short'] and down * long_ / 4.0 / s['z'] <= s['allow']
        beam, rail = (next((s for s in (F.bar(b) for b in RAILS) if bears(s, l)), None) for l in (across, w))
        if beam is None or rail is None:
            why.append('no bars will do for the gantry: %.0f N across and %.0f down in their middle' % (n, down))
            return dict(boxes=boxes, kg=0.0, sheets=0, why=why, told=told)
        bb, rb = beam['size'], rail['size']
        z1 = z0 + rb + bb
        held = 2
        p = post(z0 + rb)
        kg = 2.0 * across * beam['kg_m'] * 1e-3 + 2.0 * w * rail['kg_m'] * 1e-3 + (2 * held * p['kg'] if p else 0.0)
        strips = [('plywood-%d' % beam['layers'], 2, across), ('plywood-%d' % rail['layers'], 2, float(w))] + ([(p['bar'], 2 * held, p['long_mm'])] if p else [])
        boxes += [((0.0, w), (-off - rb / 2.0, -off + rb / 2.0), (z0, z0 + rb)), ((0.0, w), (d + off - rb / 2.0, d + off + rb / 2.0), (z0, z0 + rb)), ((0.0, w), (-off, d + off), (z0 + rb, z1))]
        told.update(across_bar='plywood-%d' % beam['layers'], along_bar='plywood-%d' % rail['layers'], turns=kind == 'turning plate', down_n=2.0 * down)
        if p:
            q = p['size_mm']
            told.update(posts=2 * held, leg_n=p['leg_n'])
            at = [i * (w - q) / (held - 1) for i in range(held)]
            boxes += [((x, x + q), y, (-o['hold_mm'], z0)) for i, x in enumerate(at) for y in ((-off - q / 2.0, -off + q / 2.0), (d + off - q / 2.0, d + off + q / 2.0))]
    elif kind == 'post':
        p = post(shoulder)
        if p:
            boxes.append(place(p['size_mm'], -o['hold_mm'], shoulder + p['size_mm'] / 2.0))
            kg, strips = p['kg'], [(p['bar'], 1, p['long_mm'])]
            told['leg_n'] = p['leg_n']
    elif kind == 'wall':
        m = T.tilts(dict(arm=o['arm'], bolts_mm=o['gap_mm'], shoulder_mm=0.0, nearest_mm=o['nearest_mm']))
        told['wall_pull_n'] = f * (m['side_n'] + push)              # on the upper bolts, gap apart from the lower ones
    else:
        # the arm tilts its carriage about the rail's middle; the two bars share it as a pair of forces
        m = T.tilts(dict(arm=o['arm'], bolts_mm=o['gap_mm'], shoulder_mm=o['offset_mm'], nearest_mm=o['nearest_mm']))
        n = arms * f * (m['side_n'] + push / 2.0)                    # several arms on it: as if all tilted it at one place
        run = d if side[0] == 'x' else w
        down = arms * f * (a['kg'] + a['held_kg']) * F.G / 2.0
        good = next((s for s in (F.bar(b) for b in RAILS) if (n + down) * o['span_mm'] / 4.0 / s['z'] <= s['allow'] * s['short'] and down * o['span_mm'] / 4.0 / s['z'] <= s['allow']), None)
        if good is None:
            why.append('no rail will do: its bars get %.0f N in the middle of %.0f mm' % (n, o['span_mm']))
        else:
            b, half = good['size'], o['gap_mm'] / 2.0
            z0, z1 = rail_z - half - b / 2.0, rail_z + half + b / 2.0
            told.update(rail_z_mm=rail_z, rail_bar='plywood-%d' % good['layers'], rail_n=n)
            kg, strips = 2.0 * run * good['kg_m'] * 1e-3, [('plywood-%d' % good['layers'], 2, float(run))]
            boxes.append(place(b, z0, z1, (0.0, run)))
            if z1 > 0.0:                                             # over the top it needs posts, as high as the rail; the arm's own height comes on top of theirs
                held = math.ceil(run / o['span_mm'] - 1e-9) + 1
                p = post(max(shoulder, z1))                          # one arm at a time beside a post
                if p:
                    kg += held * p['kg']
                    strips.append((p['bar'], held, p['long_mm']))
                    told.update(posts=held, leg_n=p['leg_n'])
                    s = p['size_mm']
                    for i in range(held):
                        at = i * (run - s) / (held - 1)
                        q = place(s, -o['hold_mm'], z1, (at, at + s))
                        boxes.append(q)
    count = sheets = 0
    for bar, n_, long_ in strips:
        c, q = F.strips([('', n_, long_)], F.bar(bar))
        count, sheets = count + c, sheets + q
    return dict(boxes=boxes, kg=kg, sheets=sheets, why=why, told=told)


def intrudes(o, boxes):
    """how deep, mm, the structure stands in the airspace over the work area; 0 = not at all"""
    top = math.inf if o['air_mm'] is None else o['air_mm']
    lim, worst = ((0.0, o['work_mm'][0]), (0.0, o['work_mm'][1]), (0.0, top)), 0.0
    for b in boxes:
        in_ = [min(p[1], q[1]) - max(p[0], q[0]) for p, q in zip(b, lim)]
        if min(in_) > 1e-6:
            worst = max(worst, min(in_))
    return worst


def door(o, boxes, rails):
    """can a person reach the middle of the work from the front? the arms on rails move aside -> '' or why not"""
    w, d = o['work_mm']
    if o['door_mm'][0] > w:
        return 'the opening asked for, %.0f mm, is wider than the bench' % o['door_mm'][0]
    sp = D.space([0.0, 0.0, 0.0], [w, d, max(1.0, o['door_mm'][1])], -o['bench_mm'])
    way = D.doorway('front', 'y-', [(w - o['door_mm'][0]) / 2.0, (w + o['door_mm'][0]) / 2.0], [0.0, o['door_mm'][1]])
    got = D.opens(sp, [], [], way, {'middle of the work': [w / 2.0, d / 2.0, 0.0]}, {'part %d' % i: ([v[0] for v in b], [v[1] for v in b]) for i, b in enumerate(boxes)})
    if got['crossed_by']:
        return 'a rail or post stands in the opening a person reaches in through'
    if rails and (w - o['door_mm'][0]) / 2.0 < o['carriage_mm'] - 1e-6 and w - o['door_mm'][0] < o['carriage_mm']:
        return 'the arm in front cannot move clear of the opening'
    return '; '.join(r['why'] for r in got['reach'].values() if r['why'])


def _panels(o, on=('bottom',) + D.SIDES):
    """jigs and the panels that those on a side are bolted to: what stays where it is, (name, box). on: which to tell. (A person reaches in
    TO the jigs: only what is bolted to the front stands in their way)"""
    (w, d), t, out = o['work_mm'], o['side_mm'], []
    for g in (g for g in o['jigs'] if g['on'] in on):
        b = tuple(tuple(float(v) for v in x) for x in g['box_mm'])
        out.append(("jig '%s'" % g['name'], b))
        if g['on'] != 'bottom':
            back = {'x-': ((-t, 0.0), b[1]), 'x+': ((w, w + t), b[1]), 'y-': (b[0], (-t, 0.0)), 'y+': (b[0], (d, d + t))}[g['on']]
            out.append(("the panel of jig '%s'" % g['name'], back + ((0.0, b[2][1]),)))
    return out


def served(o, kind, run, shoulder):
    """for every jig which of its working points this mount's arm gets at -> {name: {index}}"""
    out = {}
    for g in o['jigs']:
        got = set()
        for i, (x, y, z) in enumerate(g['works_mm']):
            r = reach(o, kind, shoulder - z)
            if r and gets(o, kind, run, x, y, r):
                got.add(i)
        out[g['name']] = got
    return out


def mount(o, place, kind, shoulder, arms):
    """one mount, judged by itself"""
    if (place == 'top') != (kind in PLATES):
        raise ValueError('arm_mounts: the top of the work space takes a plate, and only the top does')
    p = _structure(o, kind, place, shoulder, arms)
    why, rail = list(p['why']), kind in RAILED
    deep = intrudes(o, p['boxes'])
    if deep:
        why.append('stands %.0f mm in the airspace over the work, where only the arm may be' % deep)
    shut = door(o, p['boxes'] + [b for _, b in _panels(o, ('y-',))], rail and place == 'y-') or ('a fixed arm in front stands in the way of a person' if place == 'y-' and not rail else '')
    if shut:
        why.append(shut)
    run = _shoulders(o, kind, place)
    if rail and arms * o['carriage_mm'] > max(run[2] - run[0], run[3] - run[1]) + o['carriage_mm'] + 1e-6:
        why.append('%d arms do not find room on the rail' % arms)
    bits, n = cover(o, kind, run, shoulder)
    two = on_plate(o, run, shoulder, kind == 'turning plate') if place == 'top' and arms > 1 else [0] * len(bits)
    if not any(bits):
        why.append('fixed there this arm works along one line only: it needs a rail or a plate that turns' if o['arm'] in PLANE and not rail else 'gets at nothing at any of the levels')
    # the room its arm's base takes: round the shoulder, along a rail all the way between its ends, down or up to the rail. Under a plate the arms are kept apart by the plan
    half, rail_z = o['carriage_mm'] / 2.0, p['told'].get('rail_z_mm', shoulder)
    along = 0 if place in ('y-', 'y+') else 1
    grow = [(0.0 if rail and k == along else half) for k in (0, 1)]
    keep = None if place == 'top' else ((run[0] - grow[0], run[2] + grow[0]), (run[1] - grow[1], run[3] + grow[1]), (min(rail_z, shoulder - half), max(rail_z, shoulder + half)))
    solid = p['boxes'] + ([keep] if keep else [])
    hits = sorted({n_ for n_, b in _panels(o) if any(_hit(b, q) for q in solid)})
    if hits:
        why.append('meets %s' % ', '.join(hits))
    return dict(place=place, kind=kind, shoulder_mm=shoulder, arms=arms, kg=p['kg'], sheets=p['sheets'], told=p['told'], boxes=p['boxes'], why=why, _bits=bits, _two=two, _n=n, _solid=solid, _jigs=served(o, kind, run, shoulder))


def _hit(a, b):
    return all(min(u[1], v[1]) - max(u[0], v[0]) > 1e-6 for u, v in zip(a, b))


def _meet(p, q):
    return any(_hit(a, b) for a in p['_solid'] for b in q['_solid'])


def build(order):
    o = order
    sizes = ('off_mm', 'offset_mm', 'carriage_mm', 'gap_mm', 'span_mm', 'nearest_mm', 'hold_mm', 'across_mm', 'shift_mm', 'bench_mm')
    need = {'work_mm', 'levels_mm', 'air_mm', 'arm', 'shoulders_mm', 'allow', 'mounts_most', 'on_rail_most', 'jigs', 'side_mm', 'plate', 'load_factor', 'door_mm', *sizes}
    if set(o) != need or o['arm'] not in LINKS or not o['levels_mm'] or not o['shoulders_mm']:
        raise ValueError('arm_mounts: an order states %s; arms whose links are held: %s' % (', '.join(sorted(need)), ', '.join(LINKS)))
    if not o['allow'] or set(o['allow']) - set(PLACES) or any(set(k) - set(PLATES if p == 'top' else KINDS) for p, k in o['allow'].items()):
        raise ValueError('arm_mounts: allow names sides %s, each with kinds of %s; and top with %s' % (', '.join(D.SIDES), ', '.join(KINDS), ' or '.join(PLATES)))
    if o['allow'].get('top') and (not o['air_mm'] or not o['plate'] or set(o['plate']) != {'arms_apart_mm', 'lift_kg'} or o['plate']['arms_apart_mm'] <= 0 or o['plate']['lift_kg'] < 0):
        raise ValueError('arm_mounts: a plate at the top needs air_mm, how high the work space is, and plate: arms_apart_mm, lift_kg')
    if any(set(g) != {'name', 'on', 'box_mm', 'works_mm'} or g['on'] not in ('bottom',) + tuple(D.SIDES) or not g['works_mm'] for g in o['jigs']) or len({g['name'] for g in o['jigs']}) != len(o['jigs']) or o['side_mm'] <= 0:
        raise ValueError('arm_mounts: a jig states name (each its own), on (bottom or a side), box_mm, works_mm; side_mm above 0')
    for g in o['jigs']:
        b, (w, d) = g['box_mm'], o['work_mm']
        if any(x[0] >= x[1] for x in b) or b[0][0] < 0 or b[0][1] > w or b[1][0] < 0 or b[1][1] > d or b[2][0] < 0 or (o['air_mm'] and b[2][1] > o['air_mm']):
            raise ValueError("arm_mounts: jig '%s' stands out of the work space" % g['name'])
        if abs({'bottom': b[2][0], 'x-': b[0][0], 'x+': w - b[0][1], 'y-': b[1][0], 'y+': d - b[1][1]}[g['on']]) > 1e-6:
            raise ValueError("arm_mounts: jig '%s' does not touch what it is bolted to" % g['name'])
    if min([*o['work_mm'], *o['door_mm'], *o['shoulders_mm']] + [o[k] for k in sizes]) <= 0 or min(o['levels_mm']) < 0 or o['load_factor'] < 1 or min(o['mounts_most'], o['on_rail_most']) < 1:
        raise ValueError('arm_mounts: sizes above 0, a factor of 1 or more, at least one mount and one arm on it')
    if o['carriage_mm'] >= min(o['work_mm']):
        raise ValueError('arm_mounts: a carriage longer than its rail')
    # under a plate the shoulder hangs where the plate puts it
    ones = [mount(o, p, k, float(h), n) for p in PLACES for k in dict.fromkeys(o['allow'].get(p, ())) for h in ([o['air_mm'] - o['offset_mm']] if p == 'top' else sorted(set(o['shoulders_mm'])))
            for n in range(1, (o['on_rail_most'] if k in RAILED else 1) + 1)]
    good = [m for m in ones if not m['why']]
    tries = sum(math.comb(len(good), c) for c in range(1, min(o['mounts_most'], len(good)) + 1))
    if tries > TRIES_MOST:
        raise ValueError('arm_mounts: %d combinations, more than %d: allow fewer kinds, heights or mounts' % (tries, TRIES_MOST))
    apart = {(i, j): not _meet(good[i], good[j]) for i in range(len(good)) for j in range(i + 1, len(good))}
    rows, clash, missed = [], 0, {}
    for c in range(1, min(o['mounts_most'], len(good)) + 1):
        for pick in itertools.combinations(range(len(good)), c):
            if not all(apart[q] for q in itertools.combinations(pick, 2)):
                clash += 1
                continue
            ms, share, two = [good[i] for i in pick], [], []
            short = [g['name'] for g in o['jigs'] if len(set().union(*(m['_jigs'][g['name']] for m in ms))) < len(g['works_mm'])]
            if short:
                for name in short:
                    missed[name] = missed.get(name, 0) + 1
                continue
            for level in range(len(o['levels_mm'])):
                once = twice = 0
                for m in ms:
                    twice |= once & m['_bits'][level] | m['_two'][level]
                    once |= m['_bits'][level]
                share.append(bin(once).count('1') / ms[0]['_n'])
                two.append(bin(twice).count('1') / ms[0]['_n'])
            own = F.ARMS[o['arm']].get('holds_kg') or 0.0            # in its worst pose; an arm for which that is not known lifts nothing here
            lifts = max([2.0 * own if min(two) > 0 else own] + [o['plate']['lift_kg'] for m in ms if m['place'] == 'top'])
            rows.append((min(share), min(two), sum(m['kg'] for m in ms), sum(m['arms'] for m in ms), frozenset(m['place'] for m in ms if m['kind'] == 'wall'), pick, share, two, lifts))
    rows = [q for q in rows if q[0] > 0.0]
    front = []
    for q in sorted(rows, key=lambda q: (-q[0], -q[1], -q[8], q[2], q[3], len(q[4]))):       # whoever beats q stands before it. A wall costs the bench nothing but must be there: p beats q only if it asks for no other wall
        if not any(p[0] >= q[0] and p[1] >= q[1] and p[8] >= q[8] and p[2] <= q[2] + 1e-9 and p[3] <= q[3] and p[4] <= q[4] for p in front):
            front.append(q)
    level = ['%g' % z for z in o['levels_mm']]
    out = [dict(cover_least=q[0], two_arms_least=q[1], lifts_kg=q[8], kg=q[2], arms=q[3], walls=sorted(q[4]), sheets=sum(good[i]['sheets'] for i in q[5]), cover=dict(zip(level, q[6])), two_arms=dict(zip(level, q[7])),
                mounts=[{k: v for k, v in good[i].items() if k[0] != '_' and k != 'why'} for i in q[5]]) for q in front]
    return dict(fits=bool(out), front=out, tried=tries, good=len(rows), clash=clash, jigs_missed=missed, arm_not_yet=F.ARMS[o['arm']].get('not_yet', ''), refused=[{k: m[k] for k in ('place', 'kind', 'shoulder_mm', 'arms', 'why')} for m in ones if m['why']], not_checked=list(NOT_CHECKED))


@read_only
def mounts_build(manager=None, order_json=''):
    """the analysis shelving-arm-mounts: an order as build() takes it, as JSON"""
    try:
        return dict(build(json.loads(order_json) if isinstance(order_json, str) else order_json), ok=True)
    except (TypeError, KeyError, ValueError) as exc:
        return dict(ok=False, error='the order is not right: %s' % exc)
