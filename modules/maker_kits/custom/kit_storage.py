"""
@module maker_kits.custom.kit_storage

From ANY parts list and a spec to the drawers that hold it (Dustin, 2026-12-30: "make arbitrary kits or part storage drawers to very specific specs something we can parameter
search"; "over a certain size when kits no longer make sense we should instead switch to dedicated shelving where the top of the shelving is the assembly space for it").

  storage_search(...)   analysis kit-storage-search

Every kind of part gets a cell of its own, sized from the parts' outer boxes, and every cell gets a place on a drawer's floor: nothing overlaps, nothing is a fill guess, except that
small parts are poured into their cell (knob loose_fill). Then a unit is worked out for each inside size, number of columns, sharing and material; what breaks a hard limit is
refused with its reason, the rest is ranked by sheet cost.

PART KITS (Dustin, 2026-12-30: "for sub-sections of parts we still put some of them in kits and those small part kits stay in one of the shelves so we can more easily access
things"): where the list says to which section a part belongs, the small parts, bodies and boards of one section for ONE product lie in a tray that is lifted out whole; panels and bars
stay in drawers of their own. arrangement: 'part kits' | 'by need' (one kind of place a drawer) | 'mixed' (tightest); 'auto' = part kits where sections are stated.

A STORE FOR SEVERAL PRODUCTS (Dustin, 2026-12-30: "nesting of maker kits basically, but ... more dynamic ways like having part-stocks for different products with optimized storage but
also optimally organized so it is easily retrieved for robotic or human assembly"): products_json names several lists, each with its number. Parts of the same name and size are one
stock, whatever product they go to; part kits belong to their product. What a build costs in handling is COUNTED, not timed: drawers opened and trays lifted for one product, section by
section in the order the list states. rank: 'cost' or 'retrieval' (fewest drawers opened, then cost). Each tray's weight is held against the hands and arms in kit_handlers.

SET OUT FOR A ROBOT: robot_ready says for how many of the products the part kits are posed trays from shelving (analysis shelving-part-trays, by name): every part in its own place with a grip. They
take about three times the floor and the plastic of poured ones, so only as many as an arm works from; the rest stay poured stock that a person sets out again. One when an arm is asked for, else none.

KEPT WITHIN REACH (Dustin, 2026-12-31: access by hand and by gripper is a requirement): access = hand | gripper | both lays the larger parts the way, of the five shelving works out, that leaves every part in reach
and stacks lowest (kit_ways); what no way makes reachable is named in access.no_way. Without it they are piled as tight as they go and nobody asks how they are got hold of.

AN ARM THAT FETCHES (Dustin, 2026-12-31: arms ride gantries that lock, then the arm works): carriage = a KitArmCarriage row. The best benches are then judged by the arm's real poses from the places that row can be
locked at (kit_reach), and the first one served whole is taken, else the one served most; reach says every drawer that is missed.

Two forms: a KIT is carried, so its whole weight must stay under the NIOSH lifting limit for its own depth and its longest side under a knob; a BENCH stands, its top is where the thing
is put together. 'auto' takes the kit when one passes, else the bench, and says why.

Two steps where the shelving module is there: the quick panel model here ranks every size, then shelving's own cabinet builder (analysis shelving-cabinet-build, by name) judges the best
in turn, each cabinet with the height and load of every drawer, and those that fit are ranked again by the whole sheets they take. The builder has the last word; built_by says who had it.

A BENCH WITH ARMS (Dustin, 2026-12-31: a bench used for assembly also bears robot arms and gantries; "the more genuine open source solution is what we want to be using primarily"). arms says how
many stand on the top, arm which: without a word it is our own OpenArm with our own drives, the published one with bought motors only when named. Where shelving's bench frame is there (analysis
shelving-bench-frame, by name) it carries the top and holds the cabinets; the bars counted are those our laser cuts, because no metal saw is held. An arm that presses against something beside the
bench can push the bench over: that is worked out here, and said as a fastening to the floor.

MODEL, nothing built or loaded yet. Panels are strips and beams by hand formulas; joints are not checked (not_checked says so in every answer).
"""
import json
import math
import re
from collections import Counter

from maker_kits.custom import kit_ways as W_
from polariNoCode.analysis_calls import call_analysis, read_only

VERSION = 'kst-4'
NEEDS = ('heavy', 'flat', 'long', 'body', 'board', 'small')
LOOSE = ('heavy', 'flat', 'long')                                       # these lie in drawers of their own, never in a lift-out part kit
KNOBS = dict(
    hand_finger_mm=20.0, pile_mm=100.0, reach_heights_mm=list(range(20, 281, 10)), hand_half_mm=35.0, tips_free_mm=20.0, back_strip_mm=28.0, moved_first_most=0, reach_try=3, tray_parts_share=0.75, gap_mm=1.0, cell_wall_mm=2.0, loose_fill=0.35, small_cell_least_mm=20.0, heights_mm=[25, 35, 50, 70, 100, 140, 160], drawer_kg_most=12.0,
    inside_from_mm=200, inside_to_mm=560, inside_step_mm=20, columns=[1, 2, 3], drawer_pitch_extra_mm=12.0, column_wall_mm=18.0, side_wall_mm=12.0, back_mm=6.0, slab_mm=12.0,
    load_factor=2.0, heavy_from_g=1000.0, posed_deep_mm=[320, 300, 280, 260, 240], posed_heights_mm=[50, 70, 100], posed_wide_from_mm=360, posed_carry_kg=5.0, posed_printer='voron-2.4-350-fdm', jaw=dict(opens_mm=66.0, wide_mm=12.0, thick_mm=5.0, deep_mm=25.0), boxes=[1, 2, 3], cabinets=[], cradle_bay_mm=0.0, cradle_wide_mm=330.0, cradle_deep_mm=485.0, cradle_strip_mm=80.0, cradle_kg=7.7, build_try=80, build_want=8, waste_in_price=1.3, frame_bar_mm=48.0, cabinet_play_mm=4.0, press_n=1000.0, push_n=200.0, sway_mm=3.0, top_sag_mm=2.0, arm_nearest_mm=330.0, arm_place_mm=1.0, arm_shoulder_mm=400.0, hold_down_margin=1.5, stock_if_sections=0, tray_most_mm=[240.0, 200.0], tray_wall_mm=1.6, tray_floor_mm=1.6, tray_step_mm=20.0, tray_usd_kg=20.0, sag_share=1 / 150.0, tip_margin=2.5, foot_most_mm=60.0,
    kit_longest_mm=600.0, lift_from_mm=400.0, lift_by_mm=600.0, coupling=0.95,
    bench_height_mm=900.0, bench_plinth_mm=60.0, bench_round_mm=[300.0, 200.0], bench_work_kg=100.0, bench_work_spot_mm=100.0, bench_sag_mm=2.0, bench_top_layer_mm=6.0, bench_leg_mm=36.0)
#: the reason or source of every knob that is not plain geometry
KNOB_BASIS = dict(
    hand_finger_mm='ASSUMED: air a finger wants beside a part (isle 2026-12-31); measure hands to replace it', pile_mm='chosen: how high parts lie on each other where the way of keeping them allows it',
    reach_heights_mm='chosen: finer steps and taller drawers, only when access is asked: a wide panel is gripped standing on its edge (the Voron 0.2 has panels of 212), and a wall much higher than its parts keeps the hand out',
    hand_half_mm='half of the gripper\'s links and pivots, ESTIMATED 30, and 5 of air (arm_pose_knobs hand_r_mm, air_mm)', tips_free_mm='our tray tips go 25 deep between things (jgn-tray-tips, pocket_deep_mm), less 5 of air', back_strip_mm='left empty at the back of a drawer where parts are small: with a part\'s own gap it makes the 35 a hand needs before the closed fronts',
    tray_parts_share='chosen: with a carriage, parts in a printed tray weigh at most this share of what the arm lifts, the rest is for the tray itself',
    reach_try='chosen: how many of the best benches are judged by the arm\'s poses; it stops at the first that is served whole',
    moved_first_most='chosen: how many other parts may lie on a part that is fetched; only used when access is asked',
    jaw='narrow tips of our own on the OpenArm hand: analysis jgn-tray-tips; designed, not made; the maker\'s fingers are some 55 mm wide', heavy_from_g='chosen: from 1 kg a part lies in a drawer of its kind, low down', posed_deep_mm='drawer depths posed trays are worked out for', posed_printer='Dustin 2026-12-31: the Voron 2.4 of 350 first',
    cradle_bay_mm='0 = no cradle; cradle=yes takes cradle_wide_mm; isle\'s cradle for the Voron 0.2 is 290 across (shelving-turning-cradle, 2026-12-31)', cradle_deep_mm='isle: 400 to 445 are needed, 485 leaves room for a hand', cradle_strip_mm='chosen: top left before and behind the opening; isle found strips of 90 to give 0.08 mm', cradle_kg='isle, estimated: cradle 3.2 and the printer at its heaviest turn 4.5',
    build_try='how many of the best sizes the cabinet builder judges at most', build_want='how many that fit are enough', waste_in_price='the sheet price held includes 30 % waste; taken out where whole sheets are counted',
    arm_shoulder_mm='height of the arm\'s shoulder over the top, where a stuck arm pushes: 300 for flat work, 400 for a standing Voron 0.2 (reach worked out 2026-12-31)',
    arm_place_mm='chosen; only judged for a machine whose work stands beside the bench, ours works on the top it stands on',
    press_n='Dustin 2026-12-31', push_n='Dustin 2026-12-31', sway_mm='Dustin 2026-12-31', arm_nearest_mm='nearest thing beside the bench an arm in the middle of a 665 deep top can press on', hold_down_margin='chosen: against tipping by a push',
    boxes='a kit may be carried in so many equal boxes', cabinets='how many equal cabinets a bench may stand on; empty = as many as it takes. Until 2026-12-31 at most 4 were tried: that belonged to the small-shelf material study and is no limit of a bench (Dustin)', stock_if_sections='small parts used in at least so many sections of a product lie in common stock, not in the part kits; 0 = never',
    tray_most_mm='outside size printed in one piece on a 250 x 220 bed', tray_usd_kg='assumed filament price, as in print planning',
    loose_fill='ASSUMED: share of a cell filled by the outer boxes of parts poured in; count and pour one kind to replace it', load_factor='chosen: floors carry twice the listed weight',
    sag_share='chosen: 1/150 of the span, wood counted at half its stiffness for years', tip_margin='Dustin 2026-12-30: "Margin of 2.5 should be plenty", every drawer full and right out',
    drawer_kg_most='chosen: what one hand pulls with ease', kit_longest_mm='chosen', lift_from_mm='chosen: hands at 400 mm when lifting starts', lift_by_mm='chosen: up onto a table',
    coupling='NIOSH 94-110 coupling multiplier, fair grip', bench_height_mm='chosen: standing work; set it to the person or robot', bench_round_mm='ASSUMED room beside and before / behind the product for hands and tools',
    bench_work_kg='ASSUMED: a person leaning on the top, on one spot', heights_mm='chosen: few heights, so that drawers are alike')


def rows_held(manager, cls):
    """the rows of a class as dicts by name, its *_json fields opened: the live ones, else the seeds"""
    rows = _rows(manager, cls)
    if not rows:
        from maker_kits import maker_kits_storage_seed as S
        rows = S.ROWS[cls]
    out = {}
    for r in rows:
        d = dict(r) if isinstance(r, dict) else {x: getattr(r, x) for x in vars(r)}
        out[d['name']] = {(x[:-5] if x.endswith('_json') else x): (json.loads(v) if x.endswith('_json') else v) for x, v in d.items() if not x.startswith('_')}
    return out


def machines(arm, n, k):
    """The arms as the bench frame wants them; the lasting push taken at the nearest thing beside the bench."""
    a = k['arms'][arm]
    near = max(a['reach_mm'] / min(k['arm_nearest_mm'], a['reach_mm']), 1.0)
    return [dict({x: a[x] for x in ('kg', 'moving_kg', 'reach_mm', 'held_kg', 'jolt_n')}, name='%s %d' % (arm, i + 1), jam_n=round(a['jam_n'] * near, 1), shares_top=True) for i in range(n)]


def held_down(weight_kg, deep_mm, high_mm, push_n, k, jam_n=0.0):
    """Whether a push at the top, and with it a stuck arm pressing at its shoulder's height, tips the bench over its long edge, its drawers EMPTY, and what a fastening at the far edge must hold (N). Sliding: the grip the
    floor would need."""
    stay, turn, all_n = weight_kg * 9.81 * deep_mm / 2.0, push_n * high_mm + jam_n * (high_mm + k['arm_shoulder_mm']), push_n + jam_n
    return dict(push_n=round(all_n), margin=round(stay / turn, 2) if turn else None, fasten=stay < k['hold_down_margin'] * turn, pull_n=round(max(k['hold_down_margin'] * turn - stay, 0.0) / deep_mm), floor_grip_needed=round(all_n / (weight_kg * 9.81), 2))


def _num(x, d=None):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return d
    return v if math.isfinite(v) else d


def _load(x, d):
    if x in (None, ''):
        return d
    return json.loads(x) if isinstance(x, str) else x


def _rows(manager, cls):
    return list(((getattr(manager, 'objectTables', None) or {}).get(cls) or {}).values()) if manager else []


def _g(r, k):
    return r.get(k) if isinstance(r, dict) else getattr(r, k, None)


def need_of(p):
    """What a part asks of its place. A list may say it itself."""
    if p.get('need') not in NEEDS and (_num(p.get('g')) or 0) >= KNOBS['heavy_from_g']:
        return 'heavy'
    if p.get('need') in NEEDS:
        return p['need']
    a, b, c = sorted(p['size_mm'], reverse=True)
    return 'flat' if c <= 6.5 and b >= 60 and a >= 100 else 'long' if a >= 75 and b <= 43 and a >= 2.2 * b else 'small' if a <= 45 and a * b * c < 8000 else 'body'


def clean(parts, kits):
    """[{name, size, g, n, need}] or the list of what is missing. A size or weight not stated is refused, never guessed."""
    out, bad = [], []
    for i, p in enumerate(parts):
        s = p.get('size_mm') or []
        n, g = _num(p.get('count'), 0), _num(p.get('g'))
        if len(s) != 3 or any(not _num(x) or _num(x) <= 0 for x in s):
            bad.append('%s: size_mm' % (p.get('name') or i))
        elif g is None or g < 0:
            bad.append('%s: g (weight of one)' % (p.get('name') or i))
        elif n != int(n) or n < 1:
            bad.append('%s: count' % (p.get('name') or i))
        else:
            out.append(dict(name=p.get('name') or 'part %d' % (i + 1), size=sorted((float(x) for x in s), reverse=True), g=g, n=int(n) * kits, need=need_of(p), sections=p.get('sections') or {}, screw=p.get('screw'), shape=p.get('shape')))
    return out, bad


def cells(p, H, long_, short, k):
    """The cells one kind needs in a drawer H high inside: [(length, width, pieces)], or None when it cannot go in at all."""
    a, b, c = (x + k['gap_mm'] for x in p['size'])
    w = k['cell_wall_mm']
    if p['need'] == 'small':
        if c > H or a + w > long_ or b + w > short:
            return None
        most = long_ * short
        area = max(p['n'] * a * b * c / k['loose_fill'] / H, a * b)
        m = math.ceil(area / most)
        length = max(a, k['small_cell_least_mm'], math.sqrt(area / m))
        width = max(b, k['small_cell_least_mm'], area / m / length)
        if length + w > long_ or width + w > short:
            return None
        share = [p['n'] // m + (i < p['n'] % m) for i in range(m)]
        return [(length + w, width + w, s) for s in share]
    best = None
    for up, q, r in ((c, a, b), (b, a, c), (a, b, c)):                                # lying, on edge, upright
        nz = int(H // up)
        if nz < 1:
            continue
        cols = math.ceil(p['n'] / nz)
        for nx in range(1, cols + 1):
            for x, y in ((q, r), (r, q)):
                if nx * x + w > long_:
                    continue
                ny_room = int((short - w) // y)
                if ny_room < 1:
                    continue
                ny = min(math.ceil(cols / nx), ny_room)
                m = math.ceil(cols / (nx * ny))
                L, W = nx * x + w, ny * y + w
                left, got = p['n'], []
                for _ in range(m):
                    t = min(left, nx * ny * nz)
                    got.append((L, W, t))
                    left -= t
                key = (m * L * W, abs(L - W))
                if best is None or key < best[0]:
                    best = (key, got)
            if nx * min(q, r) > long_:
                break
    return best[1] if best else None


def piles(flats, H, long_, short, k):
    """Flat parts lie on each other, largest below: [(l, w, kg, [(name, pieces), ...])], or None."""
    out = []
    for p in sorted(flats, key=lambda p: -p['size'][0] * p['size'][1]):
        a, b, c = (x + k['gap_mm'] for x in p['size'])
        w = k['cell_wall_mm']
        if a + w > long_ or b + w > short or c > H:
            return None
        left = p['n']
        for u in out:
            if left and u['l'] >= a and u['w'] >= b and u['room'] >= c:
                t = min(left, int(u['room'] // c))
                u['room'] -= t * c
                u['kg'] += t * p['g'] / 1000.0
                u['in'].append((p['name'], t))
                left -= t
        while left:
            t = min(left, int(H // c))
            out.append(dict(l=a, w=b, room=H - t * c, kg=t * p['g'] / 1000.0, **{'in': [(p['name'], t)]}))
            left -= t
    return [(u['l'] + k['cell_wall_mm'], u['w'] + k['cell_wall_mm'], u['kg'], u['in']) for u in out]


def rects_of(parts, H, long_, short, k):
    """Every cell a set of parts needs at one height, or None."""
    out = piles([p for p in parts if p['need'] == 'flat'], H, long_, short, k)
    if out is None:
        return None
    for p in parts:
        if p['need'] != 'flat':
            c = cells(p, H, long_, short, k)
            if c is None:
                return None
            out += [(l, w, n * p['g'] / 1000.0, [(p['name'], n)]) for l, w, n in c]
    return out


def posed(manager, pr, parts, n, short, H, k, memo, made):
    """The same trays for n products, every part in a place of its own, by shelving: dict(rects [(l, w, kg, tag, tray, no)], usd for the n, orders), or None when a section does not fit this height."""
    secs = [x for x in pr['order'] if any(p['sections'].get(x) for p in parts)]
    key = (pr['name'], short, H, made)
    if key not in memo:
        orders = [dict(drawer_mm=[k['posed_wide_from_mm'], short, H], jaw=k['jaw'], carry_kg=k['posed_carry_kg'],
                       parts=[dict({'name': p['name'], 'size_mm': p['size'], 'g': p['g'], 'count': p['sections'][x], 'need': p['need'], 'screw': p.get('screw')}, **({'shape': p['shape']} if p.get('shape') and not p.get('screw') else {}))
                              for p in parts if p['sections'].get(x)]) for x in secs]
        a = call_analysis(manager, 'shelving-part-trays', dict(order_json=json.dumps(orders), printer_name=k['posed_printer'], made=made))
        if not a.get('ok'):
            raise ValueError('shelving-part-trays: %s' % a.get('error'))
        memo[key] = (a if a['fits'] else None, orders)
    a, orders = memo[key]
    if a is None:
        return None
    out = []
    for sec, b in zip(secs, a['orders']):
        for i, t in enumerate(b['trays']):
            name = '%s: %s posed%s' % (pr['name'], sec, ' %d of %d' % (i + 1, len(b['trays'])) if len(b['trays']) > 1 else '')
            L, W, high = t['outer_mm']
            tray = dict(name=name, product=pr['name'], section=sec, how_many=n, posed=True, made=made, size_mm=[round(L, 1), round(W, 1), round(high, 1)], parts_kg=round(t['full_kg'] - t['kg'], 3), tray_kg=round(t['kg'], 3), pieces=len(t['places']) + sum(c['count'] for c in t['cells']),
                        gripped=sum(bool(x['grip']) for x in t['places']), by_hand=sorted({x['part'] for x in t['places'] if not x['grip']} | {c['part'] for c in t['cells']}), places=t['places'],
                        cells=[dict(holds=[dict(part=x['part'], pieces=1)]) for x in t['places']] + [dict(holds=[dict(part=c['part'], pieces=c['count'])]) for c in t['cells']])
            l, w = max(L, W), min(L, W)
            out += [(l + k['gap_mm'], w + k['gap_mm'], t['full_kg'], [('%s #%d' % (name, j + 1), 1)], tray, j) for j in range(n)]
    usd = n * (sheets_usd(a['sheets_used'], k) if made == 'laser' else sum(t['kg'] for b in a['orders'] for t in b['trays']) * k['tray_usd_kg'])
    return dict(rects=out, usd=usd, orders=orders)


def sheets_usd(used, k):
    """whole sheets of plywood, the waste taken out of the price"""
    return sum(float(t) * x['m2'] for t, x in used.items()) * k['materials']['plywood']['usd_m2_mm'] / k['waste_in_price']


def trays(parts, kits, H, k, product='', first=0):
    """The lift-out trays for one drawer height: per section and product, the smallest printable tray that takes its parts, or several. [(l, w, kg, tag, tray)] or None."""
    out, inner = [], H - k['tray_floor_mm']
    w2, st = 2 * k['tray_wall_mm'], k['tray_step_mm']
    ML, MW = (x - w2 for x in k['tray_most_mm'])
    for sec in sorted({s for p in parts for s in p['sections']}):
        mine = [dict(p, n=p['sections'][sec]) for p in parts if p['sections'].get(sec)]
        most = rects_of(mine, inner, ML, MW, k) if inner > 5 else None
        if most is None:
            return None
        carry = min(k['drawer_kg_most'], k.get('tray_parts_kg') or 1e9)                     # an arm that fetches lifts less than a hand
        fl = place(most, ML, MW, carry)
        best = [(ML, MW, f) for f in fl]
        if len(fl) == 1:
            sizes = sorted(((l * st - w2, w * st - w2) for l in range(3, int((ML + w2) // st) + 1) for w in range(2, int((MW + w2) // st) + 1) if l >= w), key=lambda x: x[0] * x[1])
            need = sum(q[0] * q[1] for q in most)
            for l, w in sizes:
                if l * w >= need:
                    c = rects_of(mine, inner, l, w, k)
                    f = place(c, l, w, carry) if c else None
                    if f and len(f) == 1:
                        best = [(l, w, f[0])]
                        break
        for i, (l, w, f) in enumerate(best):
            L, W = l + w2, w + w2
            own = (L * W * k['tray_floor_mm'] + 2 * (L + W) * k['tray_wall_mm'] * inner * 0.6 + sum(2 * (c[2] + c[3]) for c in f['put']) / 2.0 * k['cell_wall_mm'] / 2.0 * inner * 0.6) * 1.24e-6
            name = '%s: %s%s' % (product or 'part kit', sec, ' %d of %d' % (i + 1, len(best)) if len(best) > 1 else '')
            t = dict(name=name, product=product, section=sec, how_many=kits, size_mm=[round(L, 1), round(W, 1), H], parts_kg=round(f['kg'], 3), tray_kg=round(own, 3), pieces=sum(n for c in f['put'] for _, n in c[4]),
                     cells=[dict(holds=[dict(part=a, pieces=n) for a, n in c[4]], at_mm=[round(c[0], 1), round(c[1], 1)], size_mm=[round(c[2], 1), round(c[3], 1)]) for c in f['put']])
            out += [(L + k['gap_mm'], W + k['gap_mm'], f['kg'] + own, [('%s #%d' % (name, first + j + 1), 1)], t, first + j) for j in range(kits)]
    return out


def place(rects, long_, short, kg_most, in_order=False):
    """Put [(l, w, kg, tag)] on as few floors as it takes: largest first, best short side, maximal free rectangles. Each put is (x, y, l, w, tag, kg)."""
    floors = []
    for l, w, kg, tag in (rects if in_order else sorted(rects, key=lambda r: -r[0] * r[1])):
        spot = None
        for f in floors:
            if f['kg'] + kg > kg_most and f['put']:
                continue
            for x, y, fl, fw in f['free']:
                for a, b in ((l, w), (w, l)):
                    if a <= fl + 1e-9 and b <= fw + 1e-9:
                        s = (min(fl - a, fw - b), max(fl - a, fw - b))
                        if spot is None or s < spot[0]:
                            spot = (s, f, x, y, a, b)
            if spot:
                break
        if spot is None:
            f = dict(free=[(0.0, 0.0, long_, short)], put=[], kg=0.0)
            floors.append(f)
            a, b = (l, w) if l <= long_ and w <= short else (w, l)
            if a > long_ + 1e-9 or b > short + 1e-9:
                return None
            spot = (None, f, 0.0, 0.0, a, b)
        _, f, x, y, a, b = spot
        f['put'].append((x, y, a, b, tag, kg))
        f['kg'] += kg
        free = []
        for fx, fy, fl, fw in f['free']:
            if x >= fx + fl or x + a <= fx or y >= fy + fw or y + b <= fy:
                free.append((fx, fy, fl, fw))
                continue
            if x > fx:
                free.append((fx, fy, x - fx, fw))
            if x + a < fx + fl:
                free.append((x + a, fy, fx + fl - x - a, fw))
            if y > fy:
                free.append((fx, fy, fl, y - fy))
            if y + b < fy + fw:
                free.append((fx, y + b, fl, fy + fw - y - b))
        free = [r for r in set(free) if r[2] > 5 and r[3] > 5]
        f['free'] = [r for r in free if not any(o != r and o[0] <= r[0] and o[1] <= r[1] and o[0] + o[2] >= r[0] + r[2] and o[1] + o[3] >= r[1] + r[3] for o in free)]
    return floors


def fill(parts, long_, short, k, tray=None, together=False):
    """The drawers that hold these parts (or trays, by height) at one inside size: the height that stacks lowest. (drawers, why not)"""
    best = None
    for H in sorted(k['heights_mm'] if tray is None else tray):
        if tray is not None:                                                            # together: the trays of one product next to each other
            rects = [q[:4] for q in sorted(tray[H] or [], key=lambda q: ((q[4]['product'], q[5]) if together else (), -q[0] * q[1]))]
        else:
            rects = rects_of(parts, H, long_, short, k)
        f = place(rects, long_, short, k['drawer_kg_most'], tray is not None) if rects else None
        if f is not None:
            t = len(f) * (H + k['drawer_pitch_extra_mm'])
            if best is None or t < best[0]:
                best = (t, H, f)
    if best is None:
        return None, 'a part does not go into %g x %g mm at any height allowed' % (long_, short)
    need = {p['name']: p['need'] for p in parts}
    return [dict(high=best[1], kg=f['kg'], cells=f['put'], heaviest=max(f['put'], key=lambda c: c[5]), needs=['part kits'] if tray is not None else sorted({need[a] for c in f['put'] for a, _ in c[4]})) for f in best[2]], ''


def floor_of(d, W, D, m, k):
    """The thinnest floor held that carries the drawer: spread load over the short side, the heaviest cell in the middle, front and back walls as beams."""
    S, L = min(W, D), max(W, D)
    E = m['e_mpa'] * m['years']
    q = d['kg'] * k['load_factor'] * 9.81 / (W * D)
    # the heaviest cell in the middle; the width of floor that helps it: IS 456:2000 cl. 24.3.2.1 (load on a slab held on two sides), used for sheet here
    P = d['heaviest'][5] * k['load_factor'] * 9.81
    strip = min(min(d['heaviest'][2:4]) + 0.6 * S, L)
    tw, hw = m['wall_mm'], d['high']
    wall_s = q * W * D / 2.0 * W / 8.0 * 6.0 / (tw * hw ** 2)
    why = ''
    for t in m['floors_mm']:
        s = max(q * S * S / 8.0 * 6.0 / t ** 2, P * S / 4.0 * 6.0 / (strip * t * t))
        sag = max(5 * q * S ** 4 / (384 * E * t ** 3 / 12.0), P * S ** 3 / (48 * E * strip * t ** 3 / 12.0))
        if s <= m['plan_mpa'] and sag <= S * k['sag_share'] and wall_s <= m['plan_mpa']:
            return dict(t=t, stress_share=round(max(s, wall_s) / m['plan_mpa'], 3), sag_mm=round(sag, 2))
        why = 'floor %g mm: %.0f %% of the planning stress, sags %.1f mm of %.1f allowed' % (t, 100 * max(s, wall_s) / m['plan_mpa'], sag, S * k['sag_share'])
    return dict(t=None, why=why)


def lift_limit(depth_mm, k):
    """What one person may lift now and then, kg: revised NIOSH lifting equation, Applications Manual 94-110 (US Government), no twist, seldom."""
    H = max(20.0 + depth_mm / 20.0, 25.0)
    V, D = k['lift_from_mm'] / 10.0, max(k['lift_by_mm'] / 10.0, 25.0)
    return 0.0 if H > 63 else 23.0 * (25.0 / H) * (1 - 0.003 * abs(V - 75.0)) * (0.82 + 4.5 / D) * k['coupling']


def unit(drawers, W, D, cols, name, m, k, form, product, cabs=1):
    """One unit from drawers: every figure, and why it is refused; stage: how far down the checks it came (6 = the last)."""
    why, usd, own, short = [], 0.0, 0.0, None
    for d in drawers:
        f = floor_of(d, W, D, m, k)
        if f['t'] is None:
            return dict(ok=False, stage=1, why=[f['why']])
        d['floor'] = f
        if max(W, D) > max(m['blank_mm']) or min(W, D) > min(m['blank_mm']):
            return dict(ok=False, stage=2, why=['a floor of %g x %g is larger than the blank our tool takes (%s)' % (W, D, m['blank_mm'])])
        fl, wl = W * D * 1e-6, 2 * (W + D) * d['high'] * 1e-6
        usd += (fl * f['t'] + wl * m['wall_mm']) * m['usd_m2_mm']
        d['own_kg'] = (fl * f['t'] + wl * m['wall_mm']) * 1e-3 * m['rho']
    if len(drawers) < cols * cabs:
        return dict(ok=False, stage=0, why=['fewer drawers than columns'])
    col = [[] for _ in range(cols * cabs)]
    for d in sorted(drawers, key=lambda d: -d['kg']):                                  # heaviest first: they come to lie lowest
        min(col, key=lambda c: sum(x['high'] + k['drawer_pitch_extra_mm'] for x in c)).append(d)
    high = max(sum(d['high'] + k['drawer_pitch_extra_mm'] for d in c) for c in col)
    b = m.get('body')
    if b:
        most = (b['wide_mm'] - b['one_mm'] - (cols - 1) * b['more_mm']) / cols
        if W > most:
            return dict(ok=False, stage=3, why=['base and top in one piece allow %d mm inside a column on our laser' % most])
        if D > b['deep_mm']:
            return dict(ok=False, stage=4, why=['base and top in one piece allow %d mm of depth on our laser' % b['deep_mm']])
        if high + k['slab_mm'] > b['side_mm']:
            return dict(ok=False, stage=5, short_mm=round(high + k['slab_mm'] - b['side_mm'], 1), inside_mm=[W, D], columns=cols, cabinets=cabs, n_drawers=len(drawers), why=['a side in one piece allows %d mm of height on our laser' % b['side_mm']])
    tw = {'plywood': 1.0}.get(name, None)
    side, mid, slab, back = ((k['side_wall_mm'], k['column_wall_mm'], k['slab_mm'], k['back_mm']) if tw else (m['wall_mm'],) * 4)
    wide, deep, tall = cols * W + 2 * side + (cols - 1) * mid + 4 * cols, D + back + 6, high + 2 * slab
    vol = (2 * side + (cols - 1) * mid) * high * deep + 2 * slab * wide * deep + back * wide * tall
    vol *= cabs
    usd += vol * 1e-6 * m['usd_m2_mm']
    body = vol * 1e-9 * m['rho']
    load, own = sum(d['kg'] for d in drawers), sum(d['own_kg'] for d in drawers)
    top = None
    if form == 'bench':
        sx, sy = k['bench_round_mm']
        tx, ty = max(product['size_mm'][0] + 2 * sx, cabs * wide + (2 * k['bench_leg_mm'] if cabs == 1 else 0)), max(product['size_mm'][1] + 2 * sy, deep + 20)
        room = k['bench_height_mm'] - k['bench_plinth_mm'] - tall
        gap = tx - wide - k['bench_leg_mm'] if cabs == 1 else (tx - cabs * wide) / (cabs - 1)   # to a leg panel, or between cabinets
        span = max(gap, wide / cols)
        P = (k['bench_work_kg'] + (product.get('kg') or 0.0)) * 9.81
        wm = k['materials']['plywood']
        t = 0.0
        while t < 60:
            t += k['bench_top_layer_mm']
            strip = min(k['bench_work_spot_mm'] + 2 * t, ty)
            s, sag = P * span / 4 * 6 / (strip * t * t), P * span ** 3 / (48 * wm['e_mpa'] * strip * t ** 3 / 12)
            if s <= wm['plan_mpa'] and sag <= k['bench_sag_mm']:
                break
        else:
            why.append('no top up to 60 mm carries the work over %d mm' % span)
        if room < t:
            short = round(t - room, 1)
            why.append('the drawers are %d mm too tall to lie under a top at %g mm' % (t - room, k['bench_height_mm']))
        leg = k['bench_leg_mm'] * ty * (k['bench_height_mm'] - t) if cabs == 1 else 0.0
        rails = (2 * cabs + (1 if cabs == 1 else 0)) * k['bench_leg_mm'] * k['bench_plinth_mm'] * ty       # two under each cabinet, one under the leg panel
        add = tx * ty * t + leg + rails
        usd += add * 1e-6 * wm['usd_m2_mm']
        topkg = add * 1e-9 * wm['rho']
        top = dict(size_mm=[round(tx), round(ty), t], work_height_mm=k['bench_height_mm'], span_mm=round(span), product_kg=product.get('kg') or 0.0, usd=round(add * 1e-6 * wm['usd_m2_mm'], 1), knee_room_mm=round(max(gap, 0)), kg=round(topkg, 1), knob_work_kg=k['bench_work_kg'])
        alone = (body + topkg) * (D + back + 6) / 2.0 / max((load + own) * D / 2.0, 1e-9)      # on the cabinets' own depth, every drawer out
        top.update(rails_mm=[k['bench_leg_mm'], k['bench_plinth_mm'], round(ty)], margin_without_rails=round(alone, 2))
        half, still, wide, deep, tall = ty / 2.0, body + topkg, tx, ty, k['bench_height_mm']
    else:
        half, still = deep / 2.0, body
    # every drawer full and right out: its middle stands half its depth before the front
    front, foot = (deep - (D + back + 6)) / 2.0 if form == 'bench' else 0.0, 0.0
    while foot <= 1000 and still * (half + foot) < k['tip_margin'] * (load + own) * max(D / 2.0 - front - foot, 0.0):
        foot += 2
    total = body + own + load
    limit = lift_limit(deep, k)
    if form == 'kit':
        if total > limit:
            why.append('%.1f kg in one piece, a person may lift %.1f at this depth' % (total, limit))
        if max(wide, deep, tall) > k['kit_longest_mm']:
            why.append('%d mm long, a kit is held to %g' % (max(wide, deep, tall), k['kit_longest_mm']))
    fixed = foot > k['foot_most_mm']
    stands = ('opened one drawer at a time' if form == 'kit' else 'fixed to a wall or one drawer at a time') + ': a foot of %d mm would be needed' % foot if fixed else 'by itself with feet %d mm out' % foot if foot else 'by itself'
    if top:
        stands += ', but only on base rails as long as the top is deep (%d mm), fastened to the cabinets: on the cabinets alone it %s (%.2f with every drawer out)' % (ty, 'falls over' if alone < 1 else 'misses %g' % k['tip_margin'] if alone < k['tip_margin'] else 'stands too', alone)
    if b and form == 'kit' and foot and not fixed and D + foot > b['deep_mm']:
        why.append('base and top in one piece allow %d mm of depth and foot on our laser' % b['deep_mm'])
    return dict(ok=not why, why=why, stage=6, short_mm=short, form=form, material=name, inside_mm=[W, D], columns=cols, cabinets=cabs, outer_mm=[round(wide), round(deep), round(tall)], drawers=[[dict(d) for d in c] for c in col], n_drawers=len(drawers),
                sheet_usd=round(usd, 1), empty_kg=round(body + own + (top or {}).get('kg', 0.0), 1), load_kg=round(load, 2), total_kg=round(total + (top or {}).get('kg', 0.0), 1), lift_limit_kg=round(limit, 1) if form == 'kit' else None,
                foot_mm=foot, stands=stands, top=top,
                room_litre=round(wide * deep * tall * 1e-6, 1))


def orders(u, k):
    """What the cabinet builder is asked for one unit: an order for each cabinet, its columns from the bottom up."""
    c = u['columns']
    cols = [[dict(high_mm=d['high'], kg=round(d['kg'], 3), heaviest=dict(kg=round(d['heaviest'][5], 3), size_mm=[round(x, 1) for x in d['heaviest'][2:4]])) for d in col] for col in u['drawers']]
    return [dict(inside_mm=u['inside_mm'], columns=cols[i * c:(i + 1) * c], load_factor=k['load_factor'], tip_margin=k['tip_margin'], open_rule='all', form=u['form']) for i in range(u['cabinets'])]


def built(manager, g, k, memo, arms=(), framed=False, top_built=False, level=False):
    """One ranked choice judged by the cabinet builder: (the choice with real pieces and sheets, '') or (None, why not)."""
    def ask(o):
        key = json.dumps(o, sort_keys=True)
        if key not in memo:
            memo[key] = call_analysis(manager, 'shelving-cabinet-build', dict(order_json=key, builder=g['material'] + '-cabinet'))
        return memo[key]
    def frame(o):
        key = 'frame' + json.dumps(o, sort_keys=True)
        if key not in memo:
            memo[key] = call_analysis(manager, 'shelving-bench-frame', dict(order_json=json.dumps(o)))
        return memo[key]
    price, units, usd = k['materials'][g['material']]['usd_m2_mm'] / k['waste_in_price'], [], 0.0
    for u in g['boxes']:
        got, rule = [], 'all'
        for o in orders(u, k):
            a = ask(o)
            if a.get('ok') and not a['fits'] and u['form'] == 'kit':
                b = ask(dict(o, open_rule='one'))
                a, rule = (b, 'one') if b.get('ok') and b['fits'] else (a, rule)
            if not a.get('ok'):
                raise ValueError('shelving-cabinet-build: %s' % a.get('error'))
            if not a['fits']:
                return None, a['why_not'][0]
            got.append(a)
        sheets = sum(float(t) * x['m2'] for a in got for t, x in a['sheets_used'].items()) * price
        empty, load = sum(a['empty_kg'] for a in got), u['load_kg']
        wide, deep, tall = got[0]['outer_mm'][0], max(a['outer_mm'][1] for a in got), max(a['outer_mm'][2] for a in got)
        v = dict(u, empty_kg=round(empty, 1), cabinets_built=[dict(outer_mm=[round(x, 1) for x in a['outer_mm']], foot_mm=a['foot_mm'], tail_mm=a['tail_mm'], margins=a['margins'], sheets_used=a['sheets_used'], floors=a['floors'], blanks=a['blanks']) for a in got],
                 builder_not_checked=sorted({x for a in got for x in a['not_checked']}))
        if u['form'] == 'kit':
            total, limit = empty + load, lift_limit(deep, k)
            if total > limit:
                return None, '%.1f kg in one piece, a person may lift %.1f at this depth' % (total, limit)
            if max(wide, deep, tall) > k['kit_longest_mm']:
                return None, '%d mm long, a kit is held to %g' % (max(wide, deep, tall), k['kit_longest_mm'])
            m = min(a['margins']['all_out' if rule == 'all' else 'one_out'] for a in got)
            v.update(outer_mm=[round(wide), round(deep), round(tall)], total_kg=round(total, 1), lift_limit_kg=round(limit, 1), foot_mm=max(a['foot_mm'] for a in got), open_rule=rule, foot_ok=rule == 'all',
                     stands='by itself with every drawer out (%.1f)' % m if rule == 'all' else 'only when opened one drawer at a time (%.1f)' % m)
        else:
            t, n = dict(u['top']), len(got)
            if tall + t['size_mm'][2] > k['bench_height_mm'] - k['bench_plinth_mm']:
                g['short_mm'] = round(tall + t['size_mm'][2] - (k['bench_height_mm'] - k['bench_plinth_mm']), 1)
                return None, 'the cabinets are too tall to lie under a top at %g mm' % k['bench_height_mm']
            tx, ty = max(t['size_mm'][0], round(n * wide)), t['size_mm'][1]
            t['usd'], t['kg'], t['size_mm'] = t['usd'] * tx / t['size_mm'][0], round(t['kg'] * tx / t['size_mm'][0], 1), [tx, ty, t['size_mm'][2]]
            fr, fr_kg = None, 0.0
            # a cradle that turns the half-made product stands in a bay of its own: no cabinet, the top open over it
            well, mid = k['cradle_bay_mm'], (n + 1) // 2
            room = well + k['frame_bar_mm'] if well else 0.0
            if well and not framed:
                return None, 'a cradle stands in a bay of the frame: no frame builder here'
            if framed:
                # the frame carries the top and holds the cabinets close under its top bars; the bars' height comes with the answer, so it is asked again when it differs
                bar, tb, topkg = k['frame_bar_mm'], k['frame_bar_mm'], tx * ty * t['size_mm'][2] * 1e-9 * k['materials']['plywood']['rho']
                topped = None
                for _ in range(4):
                    tx = max(tx, round(n * (wide + k['cabinet_play_mm']) + (n + 1) * bar + room))
                    bay = round((tx - (n + 1) * bar - room) / n, 1)
                    bays = [bay] * mid + ([well] if well else []) + [bay] * (n - mid)
                    hole = dict(x_mm=round(mid * (bay + bar) + bar, 1), y_mm=round((ty - k['cradle_deep_mm']) / 2.0, 1), wide_mm=well, deep_mm=k['cradle_deep_mm'], over_mm=round(max((ty - k['cradle_deep_mm']) / 2.0 - bar, 0.0), 1),
                                across_n=round(k['push_n'] + max([x['jam_n'] for x in arms] or [0.0]), 1)) if well else None
                    if hole and hole['y_mm'] < k['cradle_strip_mm']:
                        return None, 'a top %g deep leaves no strip of %g mm before and behind the cradle' % (ty, k['cradle_strip_mm'])
                    if top_built:                                                          # the top itself, by shelving: its layers for this bay
                        o = dict(wide_mm=float(tx), deep_mm=float(ty), bay_mm=max(bays), span_mm=round(ty - 2 * bar, 1), press_n=k['press_n'], patch_mm=k['bench_work_spot_mm'], top_kg=round((u['top'].get('product_kg') or 0.0), 1), sag_mm=k['bench_sag_mm'], load_factor=k['load_factor'], grid_mm=0, **(dict(opening=hole) if hole else {}))
                        key = 'top' + json.dumps(o, sort_keys=True)
                        if key not in memo:
                            memo[key] = call_analysis(manager, 'shelving-bench-top', dict(order_json=json.dumps(o)))
                        topped = memo[key]
                        if topped.get('error') or topped.get('ok') is False:
                            raise ValueError('shelving-bench-top: %s' % topped.get('error'))
                        if not topped['fits']:
                            return None, 'the top: %s' % (topped['why_not'] if isinstance(topped['why_not'], str) else '; '.join(topped['why_not']))
                        t['size_mm'], topkg = [tx, ty, topped['thick_mm']], topped['kg']
                    high = k['bench_height_mm'] - t['size_mm'][2]
                    lift = high - tb - k['cabinet_play_mm'] - tall
                    if lift < bar:
                        g['short_mm'] = round(bar - lift, 1)
                        return None, 'the cabinets are too tall for a frame under a top at %g mm' % k['bench_height_mm']
                    held = [round(x['empty_kg'] + sum(d['kg'] for c in u['drawers'][i * u['columns']:(i + 1) * u['columns']] for d in c), 1) for i, x in enumerate(got)]
                    last = dict(bays_mm=bays, deep_mm=ty, high_mm=round(high, 1), lift_mm=round(lift, 1), cabinet_kg=held[:mid] + ([k['cradle_kg']] if well else []) + held[mid:],
                                   top_kg=round(topkg, 1), press_n=k['press_n'], push_n=k['push_n'], sway_mm=k['sway_mm'], sag_mm=k['top_sag_mm'], load_factor=k['load_factor'], machines=list(arms), place_mm=k['arm_place_mm'], hz_least=None)
                    a = frame(last)
                    if not a.get('ok'):                                             # an order it cannot read is our fault, not a bench that does not fit
                        raise ValueError('shelving-bench-frame: %s' % a.get('error'))
                    fr = next((x for x in [a.get('best')] + list(a.get('others') or []) if x and x.get('sheets_used')), None)      # laser-cut bars only
                    if fr is None:
                        return None, 'no frame of laser-cut bars carries this bench'
                    if abs((fr.get('top_bar_high_mm') or bar) - tb) < 0.5:
                        break
                    tb = fr['top_bar_high_mm']
                fr_kg, f_usd = fr['kg'], sum(float(h) * x['m2'] for h, x in fr['sheets_used'].items()) * price
                t.update(usd=round(sum(float(h) * x['m2'] for h, x in topped['sheets_used'].items()) * price, 1) if topped else round(tx * ty * t['size_mm'][2] * 1e-6 * k['materials']['plywood']['usd_m2_mm'], 1), layers=topped['layers'] if topped else None, kg=round(topkg, 1), size_mm=[tx, ty, t['size_mm'][2]], knee_room_mm=0, frame=dict({x: fr.get(x) for x in ('kind', 'kg', 'bar_m', 'top_bar_high_mm', 'sway_mm', 'sheets_used')}, usd=round(f_usd, 1), lift_mm=round(lift), not_checked=a.get('not_checked') or []))
                t.pop('rails_mm', None)
                sheets += f_usd
                if hole:
                    t['cradle'] = dict(bay=mid + 1, opening=hole, judged=(topped or {}).get('opening') or 'NOT judged: this top builder knows no opening', left_out='the cradle itself, its board and the blocks under it: not in the price')
            D, back = u['inside_mm'][1], (ty - deep) / 2.0
            out = [(d['kg'] + d['own_kg']) for c in u['drawers'] for d in c]
            # how far the cabinets stand behind the top's front edge, on rails as deep as the top: as little as keeps the margin, so that an open drawer lies clear of the top
            def over(set_back, kgs):
                arm = D / 2.0 - set_back
                return None if arm <= 0 else ((empty - sum(d['own_kg'] for c in u['drawers'] for d in c)) * (deep / 2.0 + set_back) + (t['kg'] + fr_kg) * ty / 2.0) / (sum(kgs) * arm)
            sb = 0.0
            while sb < back and over(sb, out) is not None and over(sb, out) < k['tip_margin']:
                sb = min(sb + 5.0, back)
            sb = 0.0 if level else sb
            m = over(sb, out)
            ok = m is None or m >= k['tip_margin']
            # level with the top's front edge: what the floor fastening must hold when every drawer is out
            held_n = 0.0
            if level and fr and not ok:
                held_n = round((k['tip_margin'] * sum(out) * (D / 2.0 - sb) - m * sum(out) * (D / 2.0 - sb)) * 9.81 / ty)
                ok = True
            t.pop('margin_without_rails', None)
            all_kg = empty + load + t['kg'] + fr_kg + sum(x['kg'] for x in arms) + (k['cradle_kg'] if well else 0.0)
            jam = max([x['jam_n'] for x in arms] or [0.0])
            if fr:
                pull = held_down(all_kg - load, ty, k['bench_height_mm'], k['push_n'], k, jam)['pull_n']
                pull = max(pull, held_n)
                if pull:
                    b_ = frame(dict(last, anchor_n=float(pull)))
                    if not b_.get('ok'):
                        raise ValueError('shelving-bench-frame: %s' % b_.get('error'))
                    f2 = next((x for x in [b_.get('best')] + list(b_.get('others') or []) if x and x.get('sheets_used') and x.get('top_bar_high_mm') == fr.get('top_bar_high_mm')), None)
                    if f2 is None:
                        return None, 'no frame of laser-cut bars takes the floor anchors (%d N)' % pull
                    t['frame'].update(kg=f2['kg'], anchors=f2.get('anchors'), anchor_pull_n=pull)
            t.update(riser_mm=0 if fr else round(k['bench_height_mm'] - k['bench_plinth_mm'] - t['size_mm'][2] - tall), cabinet_behind_edge_mm=round(sb), drawer_clear_mm=round(D - sb), margin_all_out=None if m is None else round(m, 2), margin_one_out=None if over(sb, out[:1]) is None else round(over(sb, [max(out)]), 2),
                     clear_if_one_at_a_time_mm=round(D) if (over(0.0, [max(out)]) or 99) >= k['tip_margin'] else None)
            v.update(outer_mm=[tx, ty, round(k['bench_height_mm'])], total_kg=round(all_kg, 1), empty_kg=round(empty + t['kg'] + fr_kg, 1), arms=[x['name'] for x in arms],
                     pushed=dict(by_a_person=held_down(all_kg - load, ty, k['bench_height_mm'], k['push_n'], k), with_an_arm_stuck=held_down(all_kg - load, ty, k['bench_height_mm'], k['push_n'], k, jam) if arms else None), top=t, foot_mm=0.0, foot_ok=ok,
                     stands=('in its frame, %d mm deep' % ty if fr else 'only on base rails as deep as the top (%d mm), fastened to the cabinets' % ty) + ('' if ok else ', and held down') + (', fastened to the floor' if held_down(all_kg - load, ty, k['bench_height_mm'], k['push_n'], k, jam)['fasten'] or held_n else ''))
            sheets += t['usd']
        v['sheet_usd'] = round(sheets, 1)
        v['room_litre'] = round(v['outer_mm'][0] * v['outer_mm'][1] * v['outer_mm'][2] * 1e-6, 1)
        units.append(v)
        usd += sheets
    return dict(g, boxes=units, sheet_usd=round(usd + g.get('combs_usd', 0.0), 1), quick_usd=g['sheet_usd'], room_litre=round(sum(v['room_litre'] for v in units), 1), foot_ok=all(v['foot_ok'] for v in units)), ''


def _short(u):
    v = {a: b for a, b in u.items() if a != 'drawers'}
    v['drawers'] = [[dict(kept=d.get('way', ''), high_mm=d['high'], kg=round(d['kg'], 2), holds=d['needs'], kinds=len({a for c in d['cells'] for a, _ in c[4]}), pieces=sum(n for c in d['cells'] for _, n in c[4]), floor_mm=d['floor']['t'], floor_sag_mm=d['floor']['sag_mm'],
                          cells=[dict(holds=[dict(part=a, pieces=n) for a, n in c[4]], at_mm=[round(c[0], 1), round(c[1], 1)], size_mm=[round(c[2], 1), round(c[3], 1)]) for c in d['cells']]) for d in c_] for c_ in u['drawers']]
    return v


def _knob_rows(manager):
    """the rows KitStorageKnobs by name, as dicts; the seeds where there are none"""
    rows = {_g(r, 'name'): dict(knobs_json=_g(r, 'knobs_json')) for r in _rows(manager, 'KitStorageKnobs')}
    if not any(n.startswith('poses:') for n in rows):
        from maker_kits import maker_kits_seed as S
        rows.update({r['name']: r for r in S.SEED_KIT_STORAGE_KNOBS if r['name'].startswith('poses:')})
    return rows


def _knobs(manager, given):
    k = dict(KNOBS)
    for r in _rows(manager, 'KitStorageKnobs'):
        if _g(r, 'name') == 'knobs:' + VERSION:
            k.update(_load(_g(r, 'knobs_json'), {}))
    unknown = sorted(set(given) - set(k))
    k.update(given)
    return k, unknown


def in_boxes(drawers, n):
    """The drawers shared out to n boxes, heaviest first to the lightest box."""
    out = [[] for _ in range(n)]
    for d in sorted(drawers, key=lambda d: -d['kg']):
        min(out, key=lambda b: sum(x['kg'] for x in b)).append(d)
    return out


def handling(drawers, products):
    """For ONE piece of each product, section by section: drawers opened (one left open while the next section needs it too) and trays lifted. Mean and worst over the pieces."""
    where = {}
    for i, d in enumerate(drawers):
        for c in d['cells']:
            for a, _ in c[4]:
                where.setdefault(a, []).append(i)
    out = {}
    for pr in products:
        opens, lifts = [], 0
        for j in range(pr['kits']):
            seen, now, lifts = 0, set(), 0
            for sec in pr['order']:
                want, tr = set(), [a for a in where if a.startswith('%s: %s' % (pr['name'], sec)) and a.endswith('#%d' % (j + 1)) and a[len(pr['name']) + 2 + len(sec)] == ' ']
                for a in tr:
                    want.add(where[a][0])
                lifts += len(tr)
                for p in pr['rows']:
                    if p['name'] in where and (p['sections'].get(sec) or not p['sections'] and sec == pr['order'][0]):
                        want.add(next((i for i in where[p['name']] if i in now | want), where[p['name']][0]))
                seen += len(want - now)
                now = want
            opens.append(seen)
        out[pr['name']] = dict(drawers_opened=round(sum(opens) / len(opens), 1), worst=max(opens), trays_lifted=lifts)
    return out


def who_lifts(kg):
    """Hands and arms held in kit_handlers whose stated payload is enough. Weight only: grip and reach are not checked."""
    from maker_kits.custom.kit_handlers import HANDLERS
    return [h['label'] for h in HANDLERS if _num(h.get('payload_g'), -1) >= kg * 1000.0]


def screws_alike(prods):
    """Screws of one thread and length that differ only in the head, across products: not the same part, but one kind could serve all if the heads have room. A hint for whoever chooses the parts."""
    seen = {}
    for pr in prods:
        for p in pr['rows']:
            if p.get('screw'):
                s = p['screw']
                seen.setdefault((s['shank_mm'], s['long_mm']), []).append(dict(product=pr['name'], name=p['name'], head_mm=s['head_mm'], head_high_mm=round(p['size'][0] - s['long_mm'], 1), pieces=p['n']))
    return [dict(thread_mm=a, long_mm=b, kinds=v) for (a, b), v in sorted(seen.items()) if len({x['product'] for x in v}) > 1]


def _products(manager, parts_list, parts, product, kits, products):
    """[{name, kits, parts, product, order}] or the error."""
    held = {_g(r, 'name'): r for r in _rows(manager, 'KitPartsList')}
    asked = products if products is not None else [dict(parts_list=parts_list, parts=parts, product=product, kits=kits)]
    out = []
    for i, a in enumerate(asked):
        row, got = held.get(a.get('parts_list')), a.get('parts')
        if got is None and row is None:
            return None, 'product %d: state parts, or parts_list: one of %s' % (i + 1, sorted(held))
        n = _num(a.get('kits'), 1 if a.get('kits') in (None, '') else None)
        if n is None or n < 1 or n != int(n):
            return None, 'kits is a whole number from 1'
        prod = a.get('product') or (json.loads(_g(row, 'product_json') or '{}') if row is not None else {})
        got = got if got is not None else json.loads(_g(row, 'parts_json'))
        order = a.get('order') or (json.loads(_g(row, 'order_json') or '[]') if row is not None else [])
        looks = a.get('shapes') or (json.loads(_g(row, 'shapes_json') or '{}') if row is not None else {})
        looks = {(x['name'],) + tuple(x['size_mm']): {y: x[y] for y in ('high_mm', 'outline_mm', 'grips')} for x in looks.get('shapes') or []}
        rows, bad = clean([dict(p, shape=p.get('shape') or looks.get((p.get('name'),) + tuple(p.get('size_mm') or ()))) for p in got], int(n))
        if bad or not rows:
            return None, 'parts not usable: %s' % (bad or 'none given')
        secs = sorted({s for p in rows for s in p['sections']})
        out.append(dict(name=a.get('name') or (prod or {}).get('name') or a.get('parts_list') or 'product %d' % (i + 1), kits=int(n), rows=rows, product=prod, order=[s for s in order if s in secs] + [s for s in secs if s not in order] or ['all']))
    if len({p['name'] for p in out}) < len(out):
        return None, 'two products bear one name'
    return out, ''


def drawers_reached(u, arm, n, k):
    """How many drawer fronts lie within an arm's length, AT BEST: the straight line from the shoulder over the middle of the top's depth to the top edge of a closed drawer's front, the arms spread evenly along the bench. A drawer
    beyond that line cannot be reached; one within it is NOT shown to be: the edge of the top, the joints' ends, the hand's direction and the pull are not checked. on_a_rail: the arm stands right before each drawer."""
    L, deep, thick = u['outer_mm'][0], u['outer_mm'][1], u['top']['size_mm'][2]
    cols, reach = u['drawers'], arm['reach_mm']
    at = [L * (i + 0.5) / n for i in range(n)]
    all_, fixed, rail = 0, 0, 0
    for i, col in enumerate(cols):
        x, below = L * (i + 0.5) / len(cols), thick
        for d in reversed(col):                                                          # from the top down
            all_ += 1
            down = k['arm_shoulder_mm'] + below
            rail += math.hypot(deep / 2.0, down) <= reach
            fixed += math.sqrt((deep / 2.0) ** 2 + down ** 2 + min(abs(x - a) for a in at) ** 2) <= reach
            below += d['high'] + k['drawer_pitch_extra_mm']
    return dict(drawers=all_, at_best=fixed, at_best_on_a_rail=rail, bench_long_mm=L, reach_mm=reach, shoulder_over_top_mm=k['arm_shoulder_mm'], note='an upper bound: a straight line, no obstacles')


def _no_numbers(why):
    return re.sub(r'\d+(\.\d+)?', 'N', why)[:120]


def what_decided(f, no_drawers, no_unit, near_unit, got, n_try, no_build, near_build, judge, k):
    """Why a form gave nothing. An option passes three gates: its parts go into drawers, the quick model takes the unit, the builder takes it. What decided is what stopped those that came FURTHEST; what
    stopped the others earlier says nothing about it.
    at_the_end_of_knobs: more cabinets than the knob allows were never tried, so the limit is one we chose. left_untried: options that passed the quick model and were never shown to the builder, so that 'none' is then not
    proven. proven: neither of the two; it speaks of the sizes, heights and columns tried, no others."""
    left = 0
    if got:
        gate, why, near = 'the cabinet builder' if judge else 'the quick model', no_build, near_build
        left = sum(1 for g in got if g['material'] == 'plywood') - n_try
        if not n_try:
            why = Counter({'no size in plywood passes the quick model, and only plywood is built': 1})
    elif no_unit:
        gate, why, near = 'the quick model', no_unit[max(no_unit)], near_unit.get(max(no_unit))
    else:
        gate, why, near = 'the parts in drawers', no_drawers, None
    # a limit of ours, not of the thing: the nearest miss, or every option the builder was shown, already uses the most cabinets the knob lets it try
    most = near['cabinets'] if near else min([g['boxes'][0]['cabinets'] for g in got] or [0])
    ours = ['cabinets'] if f == 'bench' and k['cabinets'] and most >= max(k['cabinets']) else []
    small = k['materials']['plywood']['blank_mm'] if gate != 'the parts in drawers' and 'plywood' in k['materials'] else None
    return dict(form=f, gate=gate, holds_only_for='our laser\'s bed of %g x %g mm and bases and sides without joints: jointed ones were not tried' % tuple(small) if small else '', at_the_end_of_knobs=ours, reasons=dict(why.most_common(5)), of=sum(why.values()), nearest=near, left_untried=left, proven=not left and not ours)


def nearer(old, u, why, short):
    """The option that missed by least: only those that missed by height alone are compared, by the mm they are too tall."""
    if short is None or (old and old['too_tall_mm'] <= short):
        return old
    return dict(too_tall_mm=short, inside_mm=u['inside_mm'], columns=u['columns'], cabinets=u['cabinets'], drawers=u['n_drawers'], why=why)


#: what happens on top of the store, and how what was taken out comes to where it is put together (Dustin 2027-01-01: either way is fine, but the data says which)
TOP_USES = ('workspace', 'storage only')
HANDOVERS = ('the gantry sets trays on the top', 'on the same top', 'a person carries it', 'a machine carries it')


def place_of_work(form, top_use, handover, assembly_ref, reach=None, place=None, top_mm=None, product=None):
    """where the product is put together, said plainly; what nobody stated stays 'not settled'"""
    onto = ((reach or {}).get('rounds') or {}).get('on_the_top')
    use = top_use or ('workspace' if form == 'bench' else 'storage only')
    out = dict(top_use=use, top_use_by='stated' if top_use else 'default: a bench is sized with its top as the workspace, a box has none', handover=handover or ('the gantry sets trays on the top' if onto else 'not settled'), assembly_ref=assembly_ref or '',
               assembly_note='' if assembly_ref else 'nothing held takes what this store hands out as its input and builds from it')
    at = ((reach or {}).get('rounds') or {}).get('top_reach')
    if use == 'workspace' and at is not None:
        out['fetching_arm_on_top'] = at
    if onto:
        out['brought_by_gantry'] = onto
    if use == 'workspace' and place and top_mm:
        from maker_kits.custom.kit_reach import place_on
        x, y, w, d = place_on(place, top_mm)
        beside, behind, size = [round(top_mm[0] - w - place['from_end_mm'], 1), top_mm[1]], [top_mm[0], round(top_mm[1] - d - y, 1)], sorted((product or {}).get('size_mm', [])[:2])
        out['tray_place'] = dict(name=place['name'], on_the_top_mm=[round(x, 1), y, w, d], measured='from the left end, back from the front edge, along, across; one tray at a time', set_by=place['set_by'], left_beside_mm=beside, left_behind_mm=behind,
                                 product_finds_room=any(size[0] <= min(r) and size[1] <= max(r) for r in (beside, behind)) if len(size) == 2 else None)
    return out


@read_only
def storage_search(manager=None, parts_list='', parts_json='', kits='', form='', product_json='', materials_json='', knobs_json='', arrangement='', products_json='', rank='', arms='', arm='', robot_ready='', trays_made='', cradle='', access='', carriage='', tray_place='', top_use='', handover='', assembly_ref=''):
    """analysis kit-storage-search"""
    try:
        parts, product, several = _load(parts_json, None), _load(product_json, None), _load(products_json, None)
        mats, given = _load(materials_json, None), _load(knobs_json, {})
    except ValueError as e:
        return dict(ok=False, error='not JSON: %s' % e)
    form, rank, arrangement = form or 'auto', rank or 'cost', arrangement or 'auto'
    for v, may, what in ((form, ('auto', 'kit', 'bench'), 'form'), (rank, ('cost', 'retrieval'), 'rank'), (arrangement, ('auto', 'part kits', 'by need', 'mixed'), 'arrangement'), (top_use, ('',) + TOP_USES, 'top_use'), (handover, ('',) + HANDOVERS, 'handover')):
        if v not in may:
            return dict(ok=False, error='%s is one of %s' % (what, ', '.join(x for x in may if x)))
    k, unknown = _knobs(manager, given)
    if unknown:
        return dict(ok=False, error='no such knob: %s' % unknown)
    # what the shop holds and which arms there are: rows, KitSheetMaterial and KitBenchArm
    k['materials'], k['arms'] = rows_held(manager, 'KitSheetMaterial'), rows_held(manager, 'KitBenchArm')
    held_places = rows_held(manager, 'KitTrayPlace')
    if tray_place and tray_place not in held_places:
        return dict(ok=False, error='tray_place is one of %s, or left out' % ', '.join(sorted(held_places)))
    place = None if top_use == 'storage only' else held_places[tray_place] if tray_place else next((p for p in held_places.values() if p['is_default']), None)
    car = None
    if carriage:
        cars = rows_held(manager, 'KitArmCarriage')
        if carriage not in cars:
            return dict(ok=False, error='carriage is one of %s, or left out' % ', '.join(sorted(cars)))
        if not _num(arms, 0):
            return dict(ok=False, error='a carriage carries an arm: state arms')
        car, access = cars[carriage], access or 'gripper'
        lifts = k['arms'].get(arm, {}).get('lifts_kg') or 0.0 if arm else next(a for a in k['arms'].values() if a['is_default'])['lifts_kg']
        k['posed_carry_kg'], k['tray_parts_kg'] = min(k['posed_carry_kg'], lifts), lifts * k['tray_parts_share']      # trays are split to what the arm lifts, tray and all
        if access == 'hand':
            return dict(ok=False, error='an arm on a carriage takes parts with its gripper: access is gripper or both')
    if access and access not in W_.WHO:
        return dict(ok=False, error='access is one of %s, or left out' % ', '.join(W_.WHO))
    if access and arrangement == 'mixed':
        return dict(ok=False, error='parts are kept within reach kind by kind: arrangement mixed does not go with access')
    if access and not any(_g(r, 'name') == W_.LAYOUT for r in _rows(manager, 'AnalysisDefinition')):
        return dict(ok=False, error='access needs the analysis %s, which is not here' % W_.LAYOUT)
    mats = mats or list(k['materials'])
    if [x for x in mats if x not in k['materials']]:
        return dict(ok=False, error='materials held: %s' % sorted(k['materials']))
    if str(cradle or '').strip().lower() in ('yes', 'true', '1'):
        k['cradle_bay_mm'] = k['cradle_bay_mm'] or k['cradle_wide_mm']
        if form == 'kit':
            return dict(ok=False, error='a cradle stands in a bench, not in a carried kit')
        form = 'bench'
    n_arms, arm = _num(arms, 0 if arms in (None, '') else None), arm or next(n for n, a in k['arms'].items() if a['is_default'])
    if n_arms is None or n_arms < 0 or n_arms != int(n_arms):
        return dict(ok=False, error='arms is a whole number from 0')
    if arm not in k['arms']:
        return dict(ok=False, error='arm is one of %s' % sorted(k['arms']))
    if n_arms:
        if form == 'kit':
            return dict(ok=False, error='arms stand on a bench, not on a carried kit')
        form = 'bench'
    on_top = machines(arm, int(n_arms), k)
    ready = _num(robot_ready, (1 if n_arms else 0) if robot_ready in (None, '') else None)
    if ready is None or ready < 0 or ready != int(ready):
        return dict(ok=False, error='robot_ready is a whole number from 0')
    made = trays_made or 'laser'
    if made not in ('laser', 'printed'):
        return dict(ok=False, error='trays_made is laser or printed')
    can_pose = any(_g(r, 'name') == 'shelving-part-trays' for r in _rows(manager, 'AnalysisDefinition'))
    ready = int(ready) if can_pose else 0
    prods, err = _products(manager, parts_list, parts, product, kits, several)
    if err:
        return dict(ok=False, error=err)
    boxes_ = [p['product']['size_mm'] for p in prods if len((p['product'] or {}).get('size_mm') or []) == 3]
    if form != 'kit' and not boxes_:
        if form == 'bench':
            return dict(ok=False, error='a bench needs product_json: {"size_mm": [wide, deep, high]} of what is put together on it')
        form = 'kit'
    largest = dict(size_mm=[max(b[i] for b in boxes_) for i in range(3)] if boxes_ else [0, 0, 0], kg=max(sum(p['g'] * p['n'] for p in pr['rows']) / pr['kits'] / 1000.0 for pr in prods))
    # what lies in part kits, what in common stock
    def kitted(p):
        return p['need'] not in LOOSE and not (p['need'] == 'small' and k['stock_if_sections'] and len(p['sections']) >= k['stock_if_sections'])
    short_of = [p['name'] for pr in prods for p in pr['rows'] if kitted(p) and sum(p['sections'].values()) * pr['kits'] != p['n']]
    some = any(kitted(p) for pr in prods for p in pr['rows'])
    if arrangement == 'part kits' and (short_of or not some):
        return dict(ok=False, error='part kits need the section of every small part; not stated or not adding up for %s' % (short_of[:8] or 'any'))
    if arrangement == 'auto':
        arrangement = 'by need' if short_of or not some else 'part kits'
    tray = None
    ready = ready if arrangement == 'part kits' else 0
    if arrangement == 'part kits':
        tray = {}
        for H in k['heights_mm']:
            t = [trays([p for p in pr['rows'] if kitted(p)], pr['kits'] - min(ready, pr['kits']), H, k, pr['name'], min(ready, pr['kits'])) for pr in prods]
            tray[H] = None if any(x is None for x in t) else [q for x in t for q in x]
        if all(v is None for v in tray.values()):
            return dict(ok=False, error='no tray up to %s mm takes the parts of a section' % k['tray_most_mm'])
    posing, cost_at = {}, {}

    def trays_for(short):
        """poured trays at every height; with robot_ready the posed ones join them at the lowest height that takes them all"""
        if not ready:
            return tray, ''
        if short not in [float(x) for x in k['posed_deep_mm']]:
            return None, 'no posed trays worked out for drawers %d mm deep' % short
        for H in k['posed_heights_mm']:
            t = [posed(manager, pr, [p for p in pr['rows'] if kitted(p)], min(ready, pr['kits']), short, H, k, posing, made) for pr in prods if any(kitted(p) for p in pr['rows'])]
            if tray.get(H) is not None and not any(x is None for x in t):
                cost_at[short] = (sum(x['usd'] for x in t), [o for x, pr in zip(t, prods) for o in x['orders'] * min(ready, pr['kits'])])
                return {H: [q for x in t for q in x['rects']] + tray[H]}, ''
        return None, 'the posed trays of a section are too high for every drawer height tried'
    # one stock for parts of the same name and size
    stock = {}
    for pr in prods:
        for p in pr['rows']:
            key = (p['name'],) + tuple(round(x) for x in p['size'])
            if tray is not None and kitted(p):
                continue
            if key in stock:
                stock[key]['n'] += p['n']
                stock[key]['for'].append(pr['name'])
            else:
                stock[key] = dict(p, **{'for': [pr['name']]})
    rows = list(stock.values())
    sizes = list(range(int(k['inside_from_mm']), int(k['inside_to_mm']) + 1, int(k['inside_step_mm'])))
    groups = {x: [p for p in rows if p['need'] == x] for x in NEEDS}
    used_at, laid, combs_at, no_way = {}, {}, {}, set()
    if access:                                                                          # the larger parts, each need by itself, at every inside size at once
        pairs = sorted({(float(max(a, b)), float(min(a, b))) for a in sizes for b in sizes if not (ready and tray is not None) or (max(a, b) >= k['posed_wide_from_mm'] and min(a, b) in k['posed_deep_mm'])})
        try:
            for x in NEEDS:
                if groups[x] and x != 'small':
                    got_, none_ = W_.lay(manager, groups[x], pairs, W_.WHO[access], k)
                    laid[x] = {(a, b, False): v for (a, b), v in got_.items()}
                    no_way.update(none_)
                    # drawers that go in with their long side, where a cabinet can be that deep
                    deep_ = [q for q in pairs if q[0] > q[1] and any(not k['materials'][m].get('body') or q[0] <= k['materials'][m]['body']['deep_mm'] for m in mats)]
                    if 'jaw' in W_.WHO[access] and deep_:
                        laid[x].update({(a, b, True): v for (a, b), v in W_.lay(manager, groups[x], deep_, W_.WHO[access], k, True)[0].items()})
        except ValueError as e:
            return dict(ok=False, error=str(e))
    held, forms, refused, tried, nearest = {}, {}, Counter(), 0, None
    judge = 'plywood' in mats and any(_g(r, 'name') == 'shelving-cabinet-build' for r in _rows(manager, 'AnalysisDefinition'))
    top_built = judge and any(_g(r, 'name') == 'shelving-bench-top' for r in _rows(manager, 'AnalysisDefinition'))
    framed = judge and any(_g(r, 'name') == 'shelving-bench-frame' for r in _rows(manager, 'AnalysisDefinition'))
    real, judged, memo, decided = {}, {}, {}, []
    for f in (['kit', 'bench'] if form == 'auto' else [form]):
        got = []
        no_drawers, no_unit, near_unit, near_build = Counter(), {}, {}, None
        for W in sizes:
            for D in sizes:
                for together in ((False, True) if tray is not None else (False,)):
                    key = (max(W, D), min(W, D), together, W < D and access in ('gripper', 'both'))
                    if key not in held:
                        ds, no = [], ''
                        lots = [(rows, None)] if arrangement == 'mixed' else [(groups[x], None) for x in NEEDS if groups[x]] + ([([], tray)] if tray is not None else [])
                        mine, no = (trays_for(key[1]) if key[0] >= k['posed_wide_from_mm'] or not ready else (None, 'posed trays need drawers from %d mm wide' % k['posed_wide_from_mm'])) if tray is not None else (None, '')
                        if no:
                            held[key] = (None, no, None)
                            lots = []
                        lots = [(lot, mine if t is not None else None) for lot, t in lots]
                        for lot, t in lots:
                            m2 = 0.0
                            if t is None and laid and lot[0]['need'] in laid:
                                d, no, m2 = laid[lot[0]['need']].get((float(key[0]), float(key[1]), key[3]), (None, 'no cabinet of ours is %d deep' % key[0], 0.0))
                                d = d and [dict(q) for q in d]
                            else:
                                d, no = fill(lot, float(key[0]), float(key[1]), k, t, together)
                            combs_at[key] = combs_at.get(key, 0.0) + m2
                            if d is None:
                                break
                            ds += d
                        held[key] = (None, no, None) if no else (ds, '', handling(ds, prods))
                        used_at[key] = mine
                    ds, no, hand = held[key]
                    if ds is None:
                        tried += 1
                        refused[no.split(' into ')[0]] += 1
                        no_drawers[no.split(' into ')[0]] += 1
                        continue
                    for name in mats:
                        for c in k['columns']:
                            enough = None
                            for b in (k['boxes'] if f == 'kit' else k['cabinets'] or range(1, len(ds) // c + 1)):
                                if len(ds) < b * c:
                                    continue
                                if f == 'bench' and not k['cabinets'] and enough is not None and b > enough + 1:
                                    break                                       # one more than it takes was tried too: further ones only add sheets
                                tried += 1
                                us = [unit([dict(d) for d in x], float(W), float(D), int(c), name, k['materials'][name], k, f, largest) for x in in_boxes(ds, int(b))] if f == 'kit' else \
                                    [unit([dict(d) for d in ds], float(W), float(D), int(c), name, k['materials'][name], k, f, largest, int(b))]
                                bad = next((u for u in us if not u['ok']), None)
                                if bad is None:
                                    enough = b if enough is None else enough
                                    combs = combs_at.get(key, 0.0) * W_.COMB_MM * k['materials']['plywood']['usd_m2_mm']
                                    got.append(dict(material=name, combs_usd=round(combs, 1), trays_usd=round(cost_at.get(min(float(W), float(D)), (0.0,))[0], 1), boxes=us, sheet_usd=round(sum(u['sheet_usd'] for u in us) + combs, 1), room_litre=round(sum(u['room_litre'] for u in us), 1), foot_mm=max(u['foot_mm'] for u in us), handling=hand,
                                                    opened=sum(h['drawers_opened'] * pr['kits'] for h, pr in zip(hand.values(), prods))))
                                else:
                                    refused[re.sub(r'\d+(\.\d+)?', 'N', bad['why'][0])[:90]] += 1
                                    no_unit.setdefault(bad['stage'], Counter())[' AND '.join(_no_numbers(x) for x in bad['why'])] += 1
                                    if len(bad['why']) == 1:
                                        near_unit[bad['stage']] = nearer(near_unit.get(bad['stage']), bad, bad['why'][0], bad.get('short_mm'))
                                    if f == 'bench' and 1 <= bad.get('stage', 0) <= 4:
                                        break                                       # a floor, a width or a depth: more cabinets change none of them
                                    if f == 'kit' and bad.get('total_kg') and (nearest is None or max(u.get('total_kg', 1e9) for u in us) < nearest['heaviest_box_kg']):
                                        nearest = dict(boxes=int(b), heaviest_box_kg=max(u.get('total_kg', 1e9) for u in us), why=bad['why'])
        got.sort(key=lambda u: (u['foot_mm'] > k['foot_most_mm'],) + ((u['opened'], u['sheet_usd'] + u['trays_usd']) if rank == 'retrieval' else (u['sheet_usd'] + u['trays_usd'], u['opened'])) + (u['room_litre'],))
        forms[f] = got
        real[f], n_try, no = [], 0, Counter()
        if judge:
            for g in (g for g in got if g['material'] == 'plywood'):
                if n_try >= k['build_try'] or len(real[f]) >= k['build_want']:
                    break
                n_try += 1
                try:
                    b, why = built(manager, g, k, memo, on_top, framed, top_built, bool(car and car['cabinets_level']))
                except ValueError as e:
                    return dict(ok=False, error=str(e))
                if b:
                    real[f].append(b)
                else:
                    no[why] += 1
                    near_build = nearer(near_build, g['boxes'][0], why, g.pop('short_mm', None))
            real[f].sort(key=lambda u: (not u['foot_ok'],) + ((u['opened'], u['sheet_usd'] + u['trays_usd']) if rank == 'retrieval' else (u['sheet_usd'] + u['trays_usd'], u['opened'])))
            judged[f] = dict(tried=n_try, fit=len(real[f]), refused=dict(no.most_common(5)))
        if not (real[f] if judge else got):
            decided.append(what_decided(f, no_drawers, no_unit, near_unit, got, n_try, no, near_build, judge, k))
        if form == 'auto' and (real[f] if judge else got):
            break
    pool = real if judge else forms
    chosen = next((f for f in pool if pool[f]), None)
    best = pool[chosen][0] if chosen else None
    reach = None
    if best and car:
        from maker_kits.custom import kit_reach as KR
        P_, why = (None, 'only a bench the cabinet builder has judged has places for its drawers') if not judge else KR.poses_of(manager, k['arms'][arm], lambda c: _rows(manager, c), {n: json.loads(r['knobs_json']) for n, r in _knob_rows(manager).items()})
        if P_ is None:
            reach = dict(judged=False, why_not=why)
        else:
            weigh, tried_ = {p['name']: p['g'] for pr in prods for p in pr['rows']}, []
            for g in pool[chosen][:int(k['reach_try'])]:
                tried_.append((KR.judge(g['boxes'][0], P_, car, k['arms'][arm]['lifts_kg'], weigh, no_way), g))
                if tried_[-1][0]['served'] == tried_[-1][0]['drawers']:
                    break
            reach, best = max(tried_, key=lambda q: (q[0]['served'] / q[0]['drawers'], q[0]['taken'] / max(q[0]['asked'], 1)))          # the first of equals: the cheapest
            reach = dict(reach, judged=True, benches_judged=[dict(sheet_usd=g['sheet_usd'], outer_mm=g['boxes'][0]['outer_mm'], served='%d of %d' % (q['served'], q['drawers'])) for q, g in tried_])
            if reach['taken']:
                reach['rounds'] = KR.rounds(best['boxes'][0], P_, car, reach, k['arms'][arm]['lifts_kg'], weigh, KR.speeds_of(lambda c: _rows(manager, c), car), no_way, place=place)
    used = []
    if best and tray is not None:
        H = next(d['high'] for u in best['boxes'] for c in u['drawers'] for d in c if d['needs'] == ['part kits'])
        at = best['boxes'][0]['inside_mm']
        seen = set()
        for q in next(v for a, v in used_at.items() if a[0] == max(at) and a[1] == min(at) and v)[H]:
            if q[4]['name'] not in seen:
                seen.add(q[4]['name'])
                used.append(dict(q[4], lifted_by=who_lifts(q[4]['parts_kg'] + q[4]['tray_kg'])))
    w = Counter()
    for pr in prods:
        for p in pr['rows']:
            w[p['need']] += p['g'] * p['n'] / 1000.0
    def brief(g):
        return dict(sheet_usd=g['sheet_usd'], boxes=len(g['boxes']), outer_mm=g['boxes'][0]['outer_mm'], inside_mm=g['boxes'][0]['inside_mm'], columns=g['boxes'][0]['columns'], cabinets=g['boxes'][0]['cabinets'], total_kg=round(sum(u['total_kg'] for u in g['boxes']), 1), stands=g['boxes'][0]['stands'], handling=g['handling'])
    # what the trays cost: the poured ones are printed; the posed ones as made, their sheets counted once more for all sets together as one lot
    kg = round(sum(t['tray_kg'] * t['how_many'] for t in used if t.get('made') != 'laser'), 2)
    laser = 0.0
    if any(t.get('made') == 'laser' for t in used):
        a = call_analysis(manager, 'shelving-part-trays', dict(order_json=json.dumps(cost_at[min(best['boxes'][0]['inside_mm'])][1]), printer_name=k['posed_printer'], made='laser'))
        laser = sheets_usd(a['sheets_used'], k)
    trays_usd = round(kg * k['tray_usd_kg'] + laser, 1)
    return dict(ok=True, version=VERSION, verdict='found' if best else 'none', products=[dict(name=p['name'], kits=p['kits'], sections=p['order']) for p in prods], pieces=sum(p['n'] for pr in prods for p in pr['rows']), parts_kg=round(sum(w.values()), 2),
                kg_by_need={a: round(b, 2) for a, b in w.items()}, shared_stock=sorted(p['name'] for p in rows if len(p['for']) > 1), screws_alike=screws_alike(prods), form=chosen, arrangement=arrangement, rank=rank, robot_ready=dict(products=ready, pieces=sum(t['pieces'] for t in used if t.get('posed')), gripped=sum(t['gripped'] for t in used if t.get('posed')), by_hand=sorted({x for t in used if t.get('posed') for x in t['by_hand']})) if ready else None,
                why_this_form=('a person can carry each box' if chosen == 'kit' else 'no kit passes, so it becomes a bench with the drawers under its top' if form == 'auto' and chosen else ''), nearest_kit=nearest if chosen != 'kit' else None,
                best=dict(brief(best), material=best['material'], units=[_short(u) for u in best['boxes']]) if best else None,
                best_by_material={m: brief(next(u for u in forms[chosen] if u['material'] == m)) for m in mats if chosen and any(u['material'] == m for u in forms[chosen])},
                built_by='shelving-cabinet-build, plywood-cabinet' if judge else 'the quick panel model only', judged=judged, arm=dict({x: v for x, v in k['arms'][arm].items() if x not in ('not_yet', 'is_default', 'is_prior', 'provenance_id', 'notes', 'id', 'manager', 'branch', 'inTree') or (x == 'not_yet' and v)}, name=arm, how_many=int(n_arms), too_heavy=sorted(({'part': p['name'], 'g': p['g']} for p in rows if p['g'] > k['arms'][arm]['lifts_kg'] * 1000), key=lambda q: -q['g']), borne_by='the frame' if framed else 'NOT CHECKED: no bench frame analysis here', reaches=drawers_reached(best['boxes'][0], k['arms'][arm], int(n_arms), k) if best else None) if n_arms else None, best_quick_usd=(best or {}).get('quick_usd'),
                easiest=brief(min(pool[chosen], key=lambda u: (u['foot_mm'] > k['foot_most_mm'], u['opened'], u['sheet_usd']))) if chosen else None,
                reach=reach, work=place_of_work(chosen, top_use, handover, assembly_ref, reach, place, best['boxes'][0]['top']['size_mm'] if best and chosen == 'bench' else None, product), access=dict(asked=access, no_way=sorted(no_way), moved_first_most=k['moved_first_most'], combs_usd=(best or {}).get('combs_usd'), kept={h['part']: d.get('way') for u in (best or {}).get('boxes', []) for c in u['drawers'] for d in c if d.get('way') for q in d['cells'] for h in [dict(part=a) for a, _ in q[4]]},
                            not_judged='small parts poured together, trays; the arm\'s reach and load; the combs\' strength and fastening; whether a part bears standing on its edge') if access else None,
                part_kits=used, tray_print_kg=kg, tray_usd=trays_usd, trays_made=made if ready else None, total_usd=round(best['sheet_usd'] + trays_usd, 1) if best else None, tried=tried, passed=sum(len(v) for v in forms.values()), refused=dict(refused.most_common(8)), decided=decided, knobs={x: v for x, v in k.items() if x not in ('materials', 'arms')}, knob_basis=KNOB_BASIS,
                material_basis={m: k['materials'][m]['basis'] for m in mats},
                not_checked=['the strength of any joint', 'how a drawer slides and stops', 'the top and the leg panel of a bench: larger than the blank, so in layers with staggered joints, not designed', 'what stands between the cabinets and the top (riser_mm): not designed, not in the cost', 'how the base rails are fastened to the cabinets, and the cabinets as legs of the top', 'weights and sizes marked assumed in the parts list', 'cables, tools and packaging not in the list',
                             'how a hand or gripper gets hold of a tray, and its reach but for an upper bound (arm.reaches)', 'time to fetch: openings are counted, not timed', 'making time', 'nothing built or loaded yet'] + (['where the arms are mounted and what holds them (shelving-arm-mounts, shelving-arm-post): not joined to this search yet; the frame takes a stuck arm at the height of the top only', 'a moving arm that hits something', 'gantries: no weighed one is held', 'what the floor holds an anchor with'] if n_arms else []))
