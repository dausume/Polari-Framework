"""
@module maker_kits.custom.kit_reach

CAN THE ARM REALLY SERVE THIS BENCH? (Dustin 2026-12-31: arms ride purpose-made gantries; the gantry locks, then the arm works, never both.) kit-storage-search asks here for the benches it likes best.

  rounds(unit, arm poses, carriage, judged, ...)  the same bench from EVERY lock place: the fewest stops a drawer, closing it again, where each thing is put down, and the time
  judge(unit, arm poses, carriage, ...)  every drawer: can it be pulled open, and everything in it that an arm is to take be lifted out upright, each step from a place where the carriage of a KitArmCarriage row can be locked

A drawer counts as served when all of that holds; the carriage may lock anew between two steps (locks: how many places were enough, not the fewest there may be). Left to a person or a hoist, and named: what is heavier than the arm lifts and
what no way of keeping makes reachable. The numbers of the arm's shape are the row KitStorageKnobs 'poses:<build>'; an arm without such a row is not judged. World as in arm_poses: y = 0 at the front edge of the top and out of it, z up, so x runs from the bench's RIGHT end as one stands before it (until 2027-01-01 drawers were laid out from the left along x: a mirrored bench).
"""
import json
import math

NOT_CHECKED = ['the arm\'s strength in these poses, and the pull of a drawer on its runners: judged apart (mech_axis_specs, plan SHARED_SUBASSEMBLY)', 'the height of a drawer over the floor: the cabinet\'s height shared out evenly, good to a few mm',
               'a gantry crossing what stands before the bench, a person too']


def poses_of(manager, arm, rows, knobs):
    """the sampled arm of a KitBenchArm row, or (None, why not). rows(class) -> live rows; knobs: {name: dict} of KitStorageKnobs"""
    get = lambda r, k: r.get(k) if isinstance(r, dict) else getattr(r, k, None)
    k = knobs.get('poses:' + (arm.get('build_ref') or ''))
    if k is None:
        return None, 'the shape of this arm\'s drives and hand is not held (no row poses:%s)' % arm.get('build_ref')
    b = next((r for r in rows('MechArmBuild') if get(r, 'name') == arm['build_ref']), None)
    a = b and next((r for r in rows('MechArmDefinition') if get(r, 'name') == get(b, 'arm_ref')), None)
    if not a:
        return None, 'the arm\'s joints are not here (rows MechArmBuild, MechArmDefinition of mech_pulleys)'
    try:
        from maker_kits.custom import arm_poses as AP
        return AP.Poses(dict(joints_json=get(a, 'joints_json')), tuple(json.loads(get(b, 'fixed_joints_json') or '[]')), k), ''
    except ImportError as e:
        return None, 'numpy and scipy are needed: %s' % e


def asks(d, lifts_kg, weigh, no_way):
    """what an arm is to take out of one drawer of the search: ([(x, y, tip from the floor, tip when it is clear)] or [(x, y)] for trays, [left to others], boxes of what lies in it (x0, y0, x1, y1, top), [(along, across, kg, name)] the room each thing taken stands in)"""
    out, left, feet = [], [], []
    if d.get('grabs'):
        room = {(c[0] + c[2] / 2.0, c[1] + c[3] / 2.0): (c[2], c[3]) for c in d['cells']}
        for x, y, up, h, part in d['grabs']:
            if part in no_way or weigh.get(part, 0.0) > lifts_kg * 1000.0:
                left.append(part)
                continue
            dip = min(10.0, h / 2.0)
            out.append((x, y, up - dip, d['high'] + h - dip + 5.0))
            feet.append((*room[x, y], weigh.get(part, 0.0) / 1000.0, part))
        tops = {}
        for x, y, up, _, _ in d['grabs']:
            tops[x, y] = max(tops.get((x, y), 0.0), up)
        return out, left, [(c[0], c[1], c[0] + c[2], c[1] + c[3], tops[c[0] + c[2] / 2.0, c[1] + c[3] / 2.0]) for c in d['cells']], feet
    for c in d['cells']:
        names = [a for a, _ in c[4]]
        # a tray is lifted whole; what is poured straight into a drawer is taken piece by piece
        if (c[5] > lifts_kg if d['needs'] == ['part kits'] else max(weigh.get(a, 0.0) for a in names) > lifts_kg * 1000.0):
            left += names
        else:
            out.append((c[0] + c[2] / 2.0, c[1] + c[3] / 2.0))
            feet.append((c[2], c[3], c[5], names[0]))
    return out, left, None, feet


def jobs_of(u, car, lifts_kg, weigh, no_way=(), behind=None):
    """-> (one job of arm_poses.serve a drawer, every place along, every height, cabinets behind the edge)"""
    t, (W, D), n = u['top'], u['inside_mm'], len(u['drawers'])
    L, deep, thick = t['size_mm']
    top = t['work_height_mm']
    behind = t.get('cabinet_behind_edge_mm', 0.0) if behind is None else behind
    tall = max(c['outer_mm'][2] for c in u['cabinets_built'])
    lift = (t.get('frame') or {}).get('lift_mm') or 60.0
    gap = max((tall - max(sum(d['high'] for d in c) for c in u['drawers'])) / (max(len(c) for c in u['drawers']) + 1.0), 4.0)
    far = 1e4
    solid = [((-far, -deep, top - thick), (far, 0.0, top)), ((-far, -deep, 0.0), (far, -behind, top - thick))]
    if car.get('beam'):                                                                             # the gantry's own beam over the arm
        (y0, y1), (z0, z1) = car['beam']
        solid.append(((-far, y0, z0), (far, y1, z1)))
    heights = [h + (top if car['heights_from'] == 'top' else 0.0) for h in car['heights_mm']]
    step = car['along_step_mm']
    every = [L / 2.0] if not step else [i * step for i in range(int(-car['over_end_mm'] // step), int((L + car['over_end_mm']) // step) + 1) if -car['over_end_mm'] <= i * step <= L + car['over_end_mm']]
    jobs = []
    for c, col in enumerate(u['drawers']):
        x, z = L - L * (c + 0.5) / n, lift + gap                                                        # columns count from the left, x from the right
        for i, d in enumerate(col):
            want, left, full, feet = asks(d, lifts_kg, weigh, no_way)
            # the search lays a drawer with its long side along x; a deep narrow one is turned
            want = [((a[1], a[0]) if W < D else (a[0], a[1])) + tuple(a[2:]) for a in want]
            want = [(W - a[0],) + tuple(a[1:]) for a in want]                                        # from the left as seen from the front -> along x
            jobs.append(dict(x_mm=x, wide_mm=W, deep_mm=D, front_y=-behind, floor_z=z, rim_z=z + d['high'], lies=full and [(W - b1, a, W - b, a1, h) if W < D else (W - a1, b, W - a, b1, h) for a, b, a1, b1, h in full], trays=want, solid=solid, column=car.get('column'), where=(c + 1, i + 1), left=left, holds=d['needs'], feet=[((b, a) if W < D else (a, b)) + (kg, what, '%d.%d' % (c + 1, i + 1)) for a, b, kg, what in feet]))
            z += d['high'] + gap
    return jobs, every, heights, behind


def judge(u, P, car, lifts_kg, weigh, no_way=(), behind=None):
    import numpy as np
    from maker_kits.custom import arm_poses as AP
    jobs, every, heights, behind = jobs_of(u, car, lifts_kg, weigh, no_way, behind)
    column = np.array([0, 0, 1.0] if car['runs'] == 'up' else [1.0, 0, 0])
    best = None
    for stand, turn in car['mountings']:
        stand = np.asarray(stand, float)
        T, seen, got = AP.turns(stand)[int(turn)], {}, []
        for j in jobs:
            m = len(j['trays'])
            near = sorted((x for x in every if abs(x - j['x_mm']) <= P.reach), key=lambda x: abs(x - j['x_mm']))
            key = json.dumps([[round(j['floor_z']), round(j['rim_z']), bool(j['lies']), [[round(v, 1) for v in q] + [round(v) for v in f[:2]] for q, f in zip(j['trays'], j['feet'])]], sorted(round(x - j['x_mm']) for x in near)])
            if key not in seen:
                need, used = set(range(m)) | {'pull'}, []
                # the places over the drawer first; heights from the one nearest to a comfortable reach over its rim
                for h in sorted(heights, key=lambda h: abs(h - j['rim_z'] - 450.0)):
                    for x in near:
                        idx = [i for i in range(m) if i in need]
                        r = AP.serve(P, np.array([x, car['before_edge_mm'], h]), T, dict(j, trays=[j['trays'][i] for i in idx], feet=[j['feet'][i] for i in idx], pull='pull' in need), stand, column)
                        new = {i for i, ok in zip(idx, r['trays']) if ok} | ({'pull'} if r['opens'] else set())
                        if new:
                            need -= new
                            used.append((round(x - j['x_mm'], 1), h))
                        if not need:
                            break
                    if not need:
                        break
                seen[key] = (need, used)
            need, used = seen[key]
            got.append(dict(column=j['where'][0], drawer=j['where'][1], holds=j['holds'], opens='pull' not in need, asked=m, taken=m - len(need - {'pull'}), served=not need, missed_at_mm=[[round(v, 1) for v in j['trays'][i]] for i in sorted(q for q in need if q != 'pull')], locks=len(used), places=[[round(j['x_mm'] + a, 1), h] for a, h in used], left_to_others=sorted(set(j['left']))))
        score = (sum(g['served'] for g in got), sum(g['taken'] for g in got), sum(g['opens'] for g in got))
        if best is None or score > best[0]:
            best = (score, got, [stand.tolist(), int(turn)])
        if score[0] == len(got):
            break
    got = best[1]
    at = [p for g in got for p in g['places']]
    return dict(carriage=car['name'], drawers=len(got), served=best[0][0], opened=best[0][2], asked=sum(g['asked'] for g in got), taken=best[0][1], locks_most=max(g['locks'] for g in got), locks_mean=round(sum(g['locks'] for g in got) / len(got), 1), mounting=best[2], cabinets_behind_edge_mm=behind,
                along_mm=[min(p[0] for p in at), max(p[0] for p in at)] if at else None, up_mm=[min(p[1] for p in at), max(p[1] for p in at)] if at else None, missed=[g for g in got if not g['served']], left_to_others=sorted({x for g in got for x in g['left_to_others']}), each=got, not_checked=AP.NOT_CHECKED + NOT_CHECKED)


def fewest(can, most=200000):
    """can: {place: bits of what it does} -> (the smallest set of places that together do all that any of them does, True when proven smallest)"""
    whole = 0
    for b in can.values():
        whole |= b
    if not whole:
        return [], True
    first = {}
    for p, b in can.items():
        first.setdefault(b, p)
    sets = []
    for b in sorted(first, key=lambda b: -bin(b).count('1')):
        if b and not any(b | o == o for o in sets):
            sets.append(b)
    left, quick = whole, []
    while left:
        b = max(sets, key=lambda b: bin(b & left).count('1'))
        quick.append(b)
        left &= ~b
    steps = [0]

    def go(left, n):
        if not left:
            return []
        steps[0] += 1
        if n == 0 or steps[0] > most or max(bin(b & left).count('1') for b in sets) * n < bin(left).count('1'):
            return None
        rare = min((i for i in range(left.bit_length()) if left >> i & 1), key=lambda i: sum(b >> i & 1 for b in sets))
        for b in sorted((b for b in sets if b >> rare & 1), key=lambda b: -bin(b & left).count('1')):
            q = go(left & ~b, n - 1)
            if q is not None:
                return [b] + q
        return None
    for n in range(1, len(quick)):
        q = go(whole, n)
        if q is not None:
            return [first[b] for b in q], steps[0] <= most
    return [first[b] for b in quick], steps[0] <= most


def moving_s(mm, speed, accel):
    """from rest to rest over mm, at most speed (mm/s) and accel (m/s2)"""
    a, d = accel * 1000.0, abs(mm)
    return 2.0 * math.sqrt(d / a) if d * a < speed * speed else d / speed + speed / a


def place_on(place, top_mm):
    """a KitTrayPlace on a top of this size -> (from its left end, back from its front edge, along, across), mm"""
    w, d = place['tray_size_mm'][:2]
    return (top_mm[0] - place['from_end_mm'] - w if place['end'] == 'right' else place['from_end_mm']), place['behind_edge_mm'], w, d


def speeds_of(rows, car):
    """how fast the carriage runs, from the MechMotionSpec rows it names: dict(along, up) of (mm/s, m/s2), or None"""
    get = lambda r, k: r.get(k) if isinstance(r, dict) else getattr(r, k, None)
    held = {get(r, 'name'): (get(r, 'speed_max_mm_s'), get(r, 'accel_max_m_s2')) for r in rows('MechMotionSpec')}
    got = [held.get(car.get(x) or '') for x in ('along_spec_ref', 'lift_spec_ref')]
    return dict(zip(('along', 'up'), got)) if all(g and g[0] and g[1] for g in got) else None


def folds(P, T, stand, base_z, y0, tray, high_mm, slide_mm, beam=None):
    """a pose of the whole arm that keeps clear of the riding tray, what stands in it, its way in over the top, the column and the beam, the plate standing at height base_z -> joint angles, or None. Of those, the one that sticks out least"""
    import numpy as np
    from maker_kits.custom import arm_poses as AP
    some = np.arange(0, len(P.q), 11)                                                                # one pose in eleven is plenty to find a good one
    k, pts, best = P.k, P.pts[some] - P.origin, None
    (a, b, c), (w, d, _) = tray['at_mm'], tray['size_mm']
    x = sorted((stand[0] * a, stand[0] * (a + w)))
    lane = (np.array([x[0], b + d - slide_mm - d, c - 30.0]), np.array([x[1], b + d, c + high_mm]))
    for q1 in np.arange(P.joints[0]['lower_rad'], P.joints[0]['upper_rad'], math.radians(10)):
        p = np.einsum('ij,nkj->nki', T @ AP._rot(P.axis, np.array([q1]))[0], pts) + T @ P.origin
        r = P.rad + k['air_mm']
        bad = ((p @ stand < r) & (np.abs(p[..., 1]) < k['column_half_mm'] + r)).any(1) | AP.in_box(p, r, *lane).any(1) | ((p[..., 2] - r).min(1) < c)
        if beam:
            bad |= AP.in_box(p + np.array([0.0, y0, base_z]), r, (-1e4, beam[0][0], beam[1][0]), (1e4, beam[0][1], beam[1][1])).any(1)
        if (~bad).any():
            out = np.abs(p).max(1).sum(1)
            i = np.nonzero(~bad)[0][np.argmin(out[~bad])]
            if best is None or out[i] < best[0]:
                best = (out[i], [float(q1)] + [float(v) for v in P.q[some[i]]])
    return best and best[1]


class Riding:
    """What stands in the riding tray: each thing on a spot the arm can set it down on, clear of what stands there, and no neighbour so high that the hand would strike it (access rule of the drawers: nothing within hand_mm rises more than free_mm over the tips)."""

    def __init__(self, tray, hand_mm=35.0, free_mm=20.0):
        self.size, self.most, self.hand, self.free, self.held, self.kg = tray['size_mm'][:2], tray.get('most_kg') or 1e9, hand_mm, free_mm, [], 0.0

    def copy(self):
        o = Riding.__new__(Riding)
        o.__dict__.update(self.__dict__, held=list(self.held))
        return o

    def put(self, foot, grip, spots):
        """foot (along, across, kg, name), grip: the tips over its foot, spots: [(along, across)] the tips can come down on -> the spot, or None"""
        a, b, kg = foot[0] / 2.0, foot[1] / 2.0, foot[2]
        if self.kg + kg > self.most:
            return None
        for x, y in spots:
            if x < a or y < b or x + a > self.size[0] or y + b > self.size[1]:
                continue
            if any(abs(x - q[0]) < a + q[2] and abs(y - q[1]) < b + q[3] for q in self.held):
                continue
            if any(q[4] > grip + self.free and math.hypot(max(abs(x - q[0]) - q[2], 0.0), max(abs(y - q[1]) - q[3], 0.0)) < self.hand for q in self.held):
                continue
            self.held.append((x, y, a, b, grip + 10.0, foot[3], foot[4] if len(foot) > 4 else ''))
            self.kg += kg
            return x, y
        return None


def rounds(u, P, car, judged, lifts_kg, weigh, speeds=None, no_way=(), keep_moves=False, place=None):
    """Every drawer of a judged bench emptied once, from the FEWEST lock places there are. A round: lock where the drawer can be pulled, pull it, take and put down, lock anew as often as needed, back to where it can be pushed shut.
    A thing is put down in the tray that rides with the arm (tray of the carriage), or else on the top; what cannot be put down from where it was taken costs a trip of the carriage there and back.
    speeds: dict(along=(mm/s, m/s2), up=(mm/s, m/s2)) or None: then stops are counted and not timed. keep_moves: each drawer also says every move in order (moves). place: the KitTrayPlace of the bench a carriage that can do so sets its trays on."""
    import numpy as np
    from maker_kits.custom import arm_poses as AP
    k, (stand, turn) = P.k, judged['mounting']
    stand, tray, y0 = np.asarray(stand, float), car.get('tray') or None, car['before_edge_mm']
    T, column = AP.turns(stand)[int(turn)], np.array([0, 0, 1.0] if car['runs'] == 'up' else [1.0, 0, 0])
    jobs, every, heights, _ = jobs_of(u, car, lifts_kg, weigh, no_way, judged['cabinets_behind_edge_mm'])
    top, spots, seen = u['top']['work_height_mm'], {}, {}

    def riding(base, high=True):
        """the tray as a thing to keep clear of: one low block as high as its walls, or only its floor when a thing is put into it. What already stands in it is not seen"""
        if not tray:
            return []
        (a, b, c), (w, d, h) = tray['at_mm'], tray['size_mm']
        x = sorted((base[0] + stand[0] * a, base[0] + stand[0] * (a + w)))
        # the post it hangs from, at the plate's outer edge, and the rail its fork slides on, beside the tray
        post = sorted((base[0] - stand[0] * 10.0, base[0] + stand[0] * 6.0))
        rail = sorted((base[0] - stand[0] * 10.0, base[0] + stand[0] * (a - 2.0)))
        return [((x[0], base[1] + b, base[2] + c - 10.0), (x[1], base[1] + b + d, base[2] + c + (h if high else 0.0))), ((post[0], base[1] + 105.0, base[2] + c), (post[1], base[1] + 145.0, base[2])), ((rail[0], base[1] + 105.0, base[2] + c - 15.0), (rail[1], base[1] + b + d, base[2] + c + 23.0))]

    def reached(j, h, grip, where):
        """where the tips can come straight down and up again with a thing held `grip` over its foot. where: tray -> [(along, across)] in the riding tray; top -> places on the top"""
        key = (where, h if where == 'top' else 0, round(grip), round(j['rim_z']) if where == 'top' else 0)
        if key not in spots:
            base = np.array([j['x_mm'], y0, h])
            if where == 'tray':
                (a, b, c), (w, d, rim) = tray['at_mm'], tray['size_mm']
                names = [(x * 12.5, y * 12.5) for y in range(1, int(d / 12.5)) for x in range(1, int(w / 12.5))]
                at, z, up = [(stand[0] * (a + x), b + y) for x, y in names], h + c, rim + 10.0
            else:
                names = at = [(dx, -y - y0) for dx in range(-500, 501, 50) for y in (60, 110, 160)]
                z, up = top, 30.0
            # serve() counts from a drawer's left and back
            ask = [(dx + j['wide_mm'] / 2.0, j['front_y'] + j['deep_mm'] - (y0 + dy), z + grip - j['floor_z'], z + grip + up - j['floor_z']) for dx, dy in at]
            ok = AP.serve(P, base, T, dict(j, trays=ask, feet=None, column=None, lies=None, pull=False, solid=j['solid'] + (riding(base, False) if where == 'tray' else [])), stand, column)['trays']
            spots[key] = [q for q, v in zip(names, ok) if v]
        return spots[key]
    far = lambda p, q: 0.0 if p is None or q is None else sum(moving_s(a - b, *s) for a, b, s in zip(p, q, (speeds['along'], speeds['up']))) if speeds else abs(p[0] - q[0]) + abs(p[1] - q[1])
    room = Riding(tray, k.get('hand_half_mm', 35.0), k.get('tips_free_mm', 20.0)) if tray else None
    bay = tray and (tray.get('stand') or place and tray.get('deliver'))
    fulls, level = [], 0
    # the stand for trays: past that end of the bench the plate faces; its tray then lies over a shelf
    bay_x = (max(every) if stand[0] > 0 else min(every)) if bay else None

    drop = tray.get('deliver') if tray and place else None
    if drop:
        drop = dict(drop, **{x: place[x] for x in ('from_end_mm', 'behind_edge_mm', 'feet_mm')})
        if list(place['tray_size_mm']) != list(tray['size_mm']):
            raise ValueError('the tray of %s does not fit the place %s' % (car['name'], place['name']))
    on_top, spare, folded = [None], [1], None
    if drop:
        L_, D_ = u['top']['size_mm'][:2]
        w_, d_ = tray['size_mm'][:2]
        # the one place on the top where a tray is set; from_end: how far from that end of the bench the plate faces
        left, _, along, _ = place_on(place, u['top']['size_mm'])
        sx = L_ - left - along                                                                      # as x runs
        over = lambda x_left: x_left - tray['at_mm'][0] if stand[0] > 0 else x_left + w_ + tray['at_mm'][0]
        spot_x, park_x = over(sx), over(L_ + drop['park_beyond_end_mm'] if stand[0] > 0 else -drop['park_beyond_end_mm'] - w_)
        level_of = lambda z: z + drop['feet_mm'] - tray['at_mm'][2]
        slide_mm = y0 + tray['at_mm'][1] + d_ + drop['behind_edge_mm']
        folded = folds(P, T, stand, base_z=level_of(top) + drop['lift_off_mm'], y0=y0, tray=tray, high_mm=drop['things_high_mm'], slide_mm=slide_mm, beam=car.get('beam'))

        def put_or_take(steps, x, z, put):
            """[x, height, how far the fork is slid in]: one tray set down or picked up. The fork slides only while the carriage stands locked"""
            low, high = level_of(z), level_of(z) + drop['lift_off_mm']
            a, b = (high, low) if put else (low, high)
            steps += [[x, a, 0.0], [x, a, slide_mm], [x, b, slide_mm], [x, b, 0.0]]

    def deliver(do, last_one=False):
        """a full tray onto the one place on the top; the emptied one that stands there is fetched first"""
        nonlocal room
        steps, shelf = [], drop['park_levels_mm']
        if on_top[0]:
            put_or_take(steps, park_x, shelf[0], True)
            put_or_take(steps, spot_x, top, False)
            put_or_take(steps, park_x, shelf[1], True)
            put_or_take(steps, park_x, shelf[0], False)
        put_or_take(steps, spot_x, top, True)
        if not last_one:
            put_or_take(steps, park_x, shelf[1], False)
        on_top[0] = True
        full_one()
        do.append(dict(do='deliver', steps=steps, things=len(room.held), kg=round(room.kg, 3)))
        room = Riding(tray, room.hand, room.free)
        return steps[-1][0], steps[-1][1]

    def full_one():
        w, d = tray['size_mm'][:2]
        # seen from the front of the bench: left is the high end of x, front is away from the bench
        fulls.append(dict(things=len(room.held), kg=round(room.kg, 3), floor_used=round(sum(4 * q[2] * q[3] for q in room.held) / (w * d), 2),
                          contents=[dict(thing=q[5], from_drawer=q[6], from_left_mm=round(float(w - q[0] if stand[0] > 0 else q[0]), 1), from_front_mm=round(float(d - q[1]), 1), room_mm=[round(float(2 * q[2]), 1), round(float(2 * q[3]), 1)], grip_over_floor_mm=round(float(q[4] - 10.0), 1)) for q in room.held]))

    def change(do, here):
        """the full tray onto one shelf of the stand, an empty one from the other: the gantry does it, the arm keeps still -> where the carriage is then"""
        nonlocal room, level
        if drop:
            return deliver(do)
        a, b = (bay['levels_mm'][level] - tray['at_mm'][2], bay['levels_mm'][1 - level] - tray['at_mm'][2])
        off, out_ = bay['lift_off_mm'], float(bay['out_mm'] * stand[0])
        do.append(dict(do='swap', way=[[bay_x, a + off], [bay_x, a], [bay_x - out_, a], [bay_x - out_, b], [bay_x, b], [bay_x, b + off]], things=len(room.held), kg=round(room.kg, 3)))
        full_one()
        room, level = Riding(tray, room.hand, room.free), 1 - level
        return bay_x, b + off
    out, last, proven, moves_of = [], None, True, []
    for j, g in zip(jobs, judged['each']):
        m = len(j['trays'])
        near = sorted((x for x in every if abs(x - j['x_mm']) <= P.reach), key=lambda x: abs(x - j['x_mm']))
        key = json.dumps([[round(j['floor_z']), round(j['rim_z']), bool(j['lies']), [[round(v, 1) for v in q] + [round(v) for v in f[:2]] for q, f in zip(j['trays'], j['feet'])]], sorted(round(x - j['x_mm']) for x in near)])
        if key not in seen:
            can = {}
            for h in sorted(heights, key=lambda h: abs(h - j['rim_z'] - 450.0)):
                for x in near:
                    base = np.array([x, y0, h])
                    r = AP.serve(P, base, T, dict(j, solid=j['solid'] + riding(base)), stand, column)
                    b = sum(1 << i for i, ok in enumerate(r['trays']) if ok) | (1 << m if r['opens'] else 0)
                    if b:
                        can[round(x - j['x_mm'], 1), h] = b
                if (1 << m + 1) - 1 in can.values():
                    break                                                                            # one place does it all: no other height can do better
            seen[key] = (can, *fewest(can))
        can, few, sure = seen[key]
        proven &= sure
        whole = 0
        for b in can.values():
            whole |= b
        full = lambda p: (p[0] + j['x_mm'], p[1])
        # as few places, but the nearest of them: each swapped for any other that leaves nothing undone
        few = list(few)
        for i in range(len(few)):
            rest = 0
            for q in few[:i] + few[i + 1:]:
                rest |= can[q]
            by = few[i - 1] if i else None
            few[i] = min((p for p, b in can.items() if b | rest == whole), key=lambda p: far(full(by), full(p)) if by else far(last, full(p)))
        pull = next((p for p in few if can[p] >> m & 1), None)
        few.sort(key=lambda p: (p != pull, far(full(pull), full(p)) if pull else 0.0))
        stops, todo, took, do, here = [full(p) for p in few], whole & ~(1 << m), [], [], last
        mine = []
        for p in few:
            got = [i for i in range(m) if (can[p] & todo) >> i & 1]
            todo &= ~can[p]
            took.append(len(got))
            things = []
            for i in got:
                q = j['trays'][i]
                things.append((i, (q[3] - j['rim_z'] + j['floor_z'] - 5.0) if len(q) > 2 else j['rim_z'] - j['floor_z'] - k['grip_below_rim_mm']))
            # low things first, so that no hand has to go down beside a high one; of equals the widest first
            mine.append(sorted(things, key=lambda t: (round(t[1] / 20.0), -j['feet'][t[0]][0] * j['feet'][t[0]][1])))

        def all_in(r):
            return all(r.put(j['feet'][i], grip, reached(j, p[1], grip, 'tray')) is not None for p, things in zip(few, mine) for i, grip in things)
        ahead = next(((p, t) for p, things in zip(few, mine) for t in things), None)
        fits = lambda r: ahead is None or r.put(j['feet'][ahead[1][0]], ahead[1][1], reached(j, ahead[0][1], ahead[1][1], 'tray')) is not None
        if bay and room.held and not all_in(room.copy()) and (all_in(Riding(tray, room.hand, room.free)) or not fits(room.copy()) and fits(Riding(tray, room.hand, room.free))):
            here = change(do, here)                                                                  # better before the drawer is open than in the middle
        nowhere = trips = 0

        def go(to):
            nonlocal here
            if here != to:
                do.append(dict(do='go', to=list(to)))
                here = to
        for p, at_, things in zip(few, stops, mine):
            go(at_)
            if p == pull:
                do.append(dict(do='pull'))
            for i, grip in things:
                spot = room.put(j['feet'][i], grip, reached(j, p[1], grip, 'tray')) if tray else None
                if spot is None and bay and room.held and Riding(tray, room.hand, room.free).put(j['feet'][i], grip, reached(j, p[1], grip, 'tray')):
                    if pull:                                                                         # never away from an open drawer: the column would pass through it
                        go(stops[0])
                        do.append(dict(do='push'))
                    here = change(do, here)
                    if pull:
                        go(stops[0])
                        do.append(dict(do='pull'))
                    go(at_)
                    spot = room.put(j['feet'][i], grip, reached(j, p[1], grip, 'tray'))
                act = dict(do='take', thing=i, what=j['feet'][i][3], grip_mm=round(grip, 1))
                if spot is not None:
                    act.update(into='tray', spot=list(spot))
                elif reached(j, p[1], grip, 'top'):
                    act.update(into='top')
                else:
                    to = [h for h in heights if reached(j, h, grip, 'top')]
                    act.update(into='top' if to else 'nowhere')
                    if to:
                        trips += 1
                        do.append(act)
                        go((at_[0], min(to, key=lambda h: abs(h - p[1]))))
                        do.append(dict(do='set down'))
                        go(at_)
                        continue
                    nowhere += 1
                do.append(act)
        if pull:
            go(stops[0])
            do.append(dict(do='push'))
        if drop and room.held and j is jobs[-1]:
            here = deliver(do, True)
        # the gantry's own way: every stop is a lock, and the arm folds before each
        locks, way, at_, slides, fork = 0, 0.0, last, 0, 0.0
        for a in do:
            for q in ([a['to']] if a['do'] == 'go' else a.get('way', ())):
                way, at_ = way + far(at_, q), q
            locks += a['do'] == 'go'
            for x, h, slid in a.get('steps', ()):
                way, moved = way + far(at_, (x, h)), at_ is not None and (x, h) != tuple(at_)
                slides += slid != fork
                locks += moved
                at_, fork = (x, h), slid
        swaps = sum(a['do'] in ('swap', 'deliver') for a in do)
        d = dict(column=g['column'], drawer=g['drawer'], grips=sum(took), places=[[round(a, 1), b] for a, b in stops], grips_at_each=took, closes=pull is not None, locks=locks, tray_changes=swaps, trips_to_put_down=trips, no_place_to_put=nowhere)
        if speeds:
            d['gantry_s'] = round(way + locks * car.get('lock_s', 1.0) + (sum(a['do'] == 'go' for a in do) + swaps) * k['fold_s'] + (slides * moving_s(slide_mm, drop['slide_mm_s'], drop['slide_m_s2']) if drop else 0.0), 1)
            d['arm_s'] = round(d['grips'] * k['grip_s'] + sum(a['do'] in ('pull', 'push') for a in do) * k['pull_s'], 1)
        out.append(d)
        moves_of.append(do)
        if keep_moves:
            d['moves'] = do
        last = here
    n = len(out)
    r = dict(put_down='in a tray that rides with the arm and is set on the top' if drop else 'in a tray that rides with the arm' if tray else 'on the top', places_mean=round(sum(len(d['places']) for d in out) / n, 2), places_most=max(len(d['places']) for d in out), proven_fewest=proven, locks_all=sum(d['locks'] for d in out), trips_to_put_down=sum(d['trips_to_put_down'] for d in out),
             no_place_to_put=sum(d['no_place_to_put'] for d in out), grips=sum(d['grips'] for d in out), drawers_whole=sum(d['closes'] and d['grips'] == g['asked'] for d, g in zip(out, judged['each'])), each=out,
             not_checked=['the way from the drawer to the tray, pose to pose', 'which way round a thing comes to stand in the riding tray: the arm has no last wrist joint', 'how long the gantry shakes after it has stopped', 'combs or nests that keep high things standing in the riding tray',
                          'the stand for trays: who takes a full one away and puts an empty one there before the next comes, its strength, and whether the forks find the tray'])
    if drop:
        r['on_the_top'] = dict(
                               lift_to_mm=level_of(top) + drop['lift_off_mm'], fork_slides_mm=slide_mm, arm_folds_clear=folded is not None, stays_on_the_lift=level_of(top) + drop['lift_off_mm'] <= car.get('lift_top_mm', 0.0), delivered=sum(a['do'] == 'deliver' for m_ in moves_of for a in m_),
                               needs='whoever builds on the top has emptied the tray before the next one comes')
    # could this arm also work on the top? where its hand comes straight down there with a thing 60 high, all drawers shut
    L, deep = u['top']['size_mm'][:2]
    grid = [(x, y) for y in range(30, int(deep), 50) for x in range(-500, 501, 50)]
    r['top_reach'] = []
    for h in heights:
        ok = AP.serve(P, np.array([0.0, y0, h]), T, dict(jobs[0], x_mm=0.0, wide_mm=0.0, deep_mm=0.0, front_y=0.0, lies=None, feet=None, column=None, pull=False, trays=[(x, y, top + 60.0 - jobs[0]['floor_z'], top + 90.0 - jobs[0]['floor_z']) for x, y in grid]), stand, column)['trays']
        r['top_reach'].append(dict(height_mm=h, back_from_edge_mm=max((q[1] for q, v in zip(grid, ok) if v), default=0), spots=sum(ok), of=len(grid)))
    if tray:
        if room.held:
            full_one()
        r.update(trayfuls=len(fulls), tray_changes=sum(d['tray_changes'] for d in out), trayful_kg_most=max((f['kg'] for f in fulls), default=0.0), trayful_things_mean=round(sum(f['things'] for f in fulls) / max(len(fulls), 1), 1), each_trayful=fulls,
                 tray_rule='each thing set down where the arm reaches, in the room it has in its drawer, next to nothing 20 mm higher than the tips; filled drawer after drawer, not the best packing there is' + ('' if drop else '. Changing the last tray is not counted'))
    if speeds:
        r.update(gantry_min=round(sum(d['gantry_s'] for d in out) / 60.0, 1), arm_min=round(sum(d['arm_s'] for d in out) / 60.0, 1), times_are='ESTIMATE: speeds of the gantry from its rows, lock and arm times chosen (KitArmCarriage, KitStorageKnobs)')
    return r
