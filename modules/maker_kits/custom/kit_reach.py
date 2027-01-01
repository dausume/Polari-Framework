"""
@module maker_kits.custom.kit_reach

CAN THE ARM REALLY SERVE THIS BENCH? (Dustin 2026-12-31: arms ride purpose-made gantries; the gantry locks, then the arm works, never both.) kit-storage-search asks here for the benches it likes best.

  rounds(unit, arm poses, carriage, judged, ...)  the same bench from EVERY lock place: the fewest stops a drawer, closing it again, where each thing is put down, and the time
  judge(unit, arm poses, carriage, ...)  every drawer: can it be pulled open, and everything in it that an arm is to take be lifted out upright, each step from a place where the carriage of a KitArmCarriage row can be locked

A drawer counts as served when all of that holds; the carriage may lock anew between two steps (locks: how many places were enough, not the fewest there may be). Left to a person or a hoist, and named: what is heavier than the arm lifts and
what no way of keeping makes reachable. The numbers of the arm's shape are the row KitStorageKnobs 'poses:<build>'; an arm without such a row is not judged. World as in arm_poses: y = 0 at the front edge of the top, x from the bench's left end.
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
    """what an arm is to take out of one drawer of the search: ([(x, y, tip from the floor, tip when it is clear)] or [(x, y)] for trays, [left to others], boxes of what lies in it (x0, y0, x1, y1, top))"""
    out, left = [], []
    if d.get('grabs'):
        for x, y, up, h, part in d['grabs']:
            if part in no_way or weigh.get(part, 0.0) > lifts_kg * 1000.0:
                left.append(part)
                continue
            dip = min(10.0, h / 2.0)
            out.append((x, y, up - dip, d['high'] + h - dip + 5.0))
        tops = {}
        for x, y, up, _, _ in d['grabs']:
            tops[x, y] = max(tops.get((x, y), 0.0), up)
        return out, left, [(c[0], c[1], c[0] + c[2], c[1] + c[3], tops[c[0] + c[2] / 2.0, c[1] + c[3] / 2.0]) for c in d['cells']]
    for c in d['cells']:
        names = [a for a, _ in c[4]]
        # a tray is lifted whole; what is poured straight into a drawer is taken piece by piece
        if (c[5] > lifts_kg if d['needs'] == ['part kits'] else max(weigh.get(a, 0.0) for a in names) > lifts_kg * 1000.0):
            left += names
        else:
            out.append((c[0] + c[2] / 2.0, c[1] + c[3] / 2.0))
    return out, left, None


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
    heights = [h + (top if car['heights_from'] == 'top' else 0.0) for h in car['heights_mm']]
    step = car['along_step_mm']
    every = [L / 2.0] if not step else [i * step for i in range(int(-car['over_end_mm'] // step), int((L + car['over_end_mm']) // step) + 1) if -car['over_end_mm'] <= i * step <= L + car['over_end_mm']]
    jobs = []
    for c, col in enumerate(u['drawers']):
        x, z = L * (c + 0.5) / n, lift + gap
        for i, d in enumerate(col):
            want, left, full = asks(d, lifts_kg, weigh, no_way)
            # the search lays a drawer with its long side along x; a deep narrow one is turned
            want = [((a[1], a[0]) if W < D else (a[0], a[1])) + tuple(a[2:]) for a in want]
            jobs.append(dict(x_mm=x, wide_mm=W, deep_mm=D, front_y=-behind, floor_z=z, rim_z=z + d['high'], lies=full and [(b, a, b1, a1, h) if W < D else (a, b, a1, b1, h) for a, b, a1, b1, h in full], trays=want, solid=solid, where=(c + 1, i + 1), left=left, holds=d['needs'], lot=[(q[2] * q[3], q[5]) for q in d['cells'] if not {a for a, _ in q[4]} <= set(left)]))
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
            key = json.dumps([[round(j['floor_z']), round(j['rim_z']), bool(j['lies']), [[round(v, 1) for v in q] for q in j['trays']]], sorted(round(x - j['x_mm']) for x in near)])
            if key not in seen:
                need, used = set(range(m)) | {'pull'}, []
                # the places over the drawer first; heights from the one nearest to a comfortable reach over its rim
                for h in sorted(heights, key=lambda h: abs(h - j['rim_z'] - 450.0)):
                    for x in near:
                        idx = [i for i in range(m) if i in need]
                        r = AP.serve(P, np.array([x, car['before_edge_mm'], h]), T, dict(j, trays=[j['trays'][i] for i in idx], pull='pull' in need), stand, column)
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


def speeds_of(rows, car):
    """how fast the carriage runs, from the MechMotionSpec rows it names: dict(along, up) of (mm/s, m/s2), or None"""
    get = lambda r, k: r.get(k) if isinstance(r, dict) else getattr(r, k, None)
    held = {get(r, 'name'): (get(r, 'speed_max_mm_s'), get(r, 'accel_max_m_s2')) for r in rows('MechMotionSpec')}
    got = [held.get(car.get(x) or '') for x in ('along_spec_ref', 'lift_spec_ref')]
    return dict(zip(('along', 'up'), got)) if all(g and g[0] and g[1] for g in got) else None


def rounds(u, P, car, judged, lifts_kg, weigh, speeds=None, no_way=()):
    """Every drawer of a judged bench emptied once, from the FEWEST lock places there are. A round: lock where the drawer can be pulled, pull it, take and put down, lock anew as often as needed, back to where it can be pushed shut.
    A thing is put down in the tray that rides with the arm (tray of the carriage), or else on the top; what cannot be put down from where it was taken costs a trip of the carriage there and back.
    speeds: dict(along=(mm/s, m/s2), up=(mm/s, m/s2)) or None: then stops are counted and not timed."""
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
        return [((x[0], base[1] + b, base[2] + c - 10.0), (x[1], base[1] + b + d, base[2] + c + (h if high else 0.0)))]

    def puts(j, h, grip, where):
        """can the tips come straight down and up again with a thing held `grip` over its foot? where: tray | top"""
        key = (where, h if where == 'top' else 0, round(grip), round(j['rim_z']) if where == 'top' else 0)
        if key not in spots:
            base = np.array([j['x_mm'], y0, h])
            if where == 'tray':
                (a, b, c), (w, d, rim) = tray['at_mm'], tray['size_mm']
                at, z, up = [(stand[0] * (a + w * f), b + d * g) for f in (0.25, 0.5, 0.75) for g in (0.25, 0.5, 0.75)], h + c, rim + 10.0
            else:
                at, z, up = [(dx, -y - y0) for dx in range(-500, 501, 50) for y in (60, 110, 160)], top, 30.0
            # serve() counts from a drawer's left and back
            ask = [(dx + j['wide_mm'] / 2.0, j['front_y'] + j['deep_mm'] - (y0 + dy), z + grip - j['floor_z'], z + grip + up - j['floor_z']) for dx, dy in at]
            spots[key] = sum(AP.serve(P, base, T, dict(j, trays=ask, lies=None, pull=False, solid=j['solid'] + (riding(base, False) if where == 'tray' else [])), stand, column)['trays'])
        return spots[key]
    out, last, proven = [], None, True
    for j, g in zip(jobs, judged['each']):
        m = len(j['trays'])
        near = sorted((x for x in every if abs(x - j['x_mm']) <= P.reach), key=lambda x: abs(x - j['x_mm']))
        key = json.dumps([[round(j['floor_z']), round(j['rim_z']), bool(j['lies']), [[round(v, 1) for v in q] for q in j['trays']]], sorted(round(x - j['x_mm']) for x in near)])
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
        far = lambda p, q: 0.0 if p is None or q is None else sum(moving_s(a - b, *s) for a, b, s in zip(p, q, (speeds['along'], speeds['up']))) if speeds else abs(p[0] - q[0]) + abs(p[1] - q[1])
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
        stops, todo, nowhere, trips, took = [full(p) for p in few], whole & ~(1 << m), 0, [], []
        for p in few:
            mine = [i for i in range(m) if (can[p] & todo) >> i & 1]
            todo &= ~can[p]
            took.append(len(mine))
            for i in mine:
                q = j['trays'][i]
                grip = (q[3] - j['rim_z'] + j['floor_z'] - 5.0) if len(q) > 2 else j['rim_z'] - j['floor_z'] - k['grip_below_rim_mm']
                if tray and puts(j, p[1], grip, 'tray') or puts(j, p[1], grip, 'top'):
                    continue
                to = [h for h in heights if puts(j, h, grip, 'top')]
                if to:
                    trips.append((p, min(to, key=lambda h: abs(h - p[1]))))
                else:
                    nowhere += 1
        back = len(stops) > 1 and pull is not None
        way = ([] if last == stops[0] else [far(last, stops[0])]) + [far(a, b) for a, b in zip(stops, stops[1:])] + ([far(stops[-1], stops[0])] if back else []) if stops else []
        way += [far(full(p), (full(p)[0], h)) for p, h in trips for _ in (0, 1)]
        d = dict(column=g['column'], drawer=g['drawer'], grips=sum(took), places=[[round(a, 1), b] for a, b in stops], grips_at_each=took, closes=pull is not None, locks=len(way), trips_to_put_down=len(trips), no_place_to_put=nowhere)
        if speeds:
            d['gantry_s'] = round(sum(way) + len(way) * (car.get('lock_s', 1.0) + k['fold_s']), 1)
            d['arm_s'] = round(d['grips'] * k['grip_s'] + (2 * k['pull_s'] if pull is not None else 0.0), 1)
        out.append(d)
        last = (stops[0] if back else stops[-1]) if stops else last
    n = len(out)
    r = dict(put_down='in a tray that rides with the arm' if tray else 'on the top', places_mean=round(sum(len(d['places']) for d in out) / n, 2), places_most=max(len(d['places']) for d in out), proven_fewest=proven, locks_all=sum(d['locks'] for d in out), trips_to_put_down=sum(d['trips_to_put_down'] for d in out),
             no_place_to_put=sum(d['no_place_to_put'] for d in out), grips=sum(d['grips'] for d in out), drawers_whole=sum(d['closes'] and d['grips'] == g['asked'] for d, g in zip(out, judged['each'])), each=out,
             not_checked=['the way from the drawer to the tray, pose to pose', 'which thing stands where in the riding tray, whether all find room and the hand misses what stands there, and changing a full one', 'what the riding tray adds to the lift: its load is held by no row yet', 'how long the gantry shakes after it has stopped', 'the trays and combs the things are put into'])
    if tray:
        lot, (w, d, _) = [q for j in jobs for q in j['lot']], tray['size_mm']
        r.update(trayfuls_about=math.ceil(sum(q[0] for q in lot) / (w * d)), trayful_kg_mean=round(sum(q[1] for q in lot) / math.ceil(sum(q[0] for q in lot) / (w * d)), 2), trayfuls_are='ESTIMATE: the room the things take in their drawers, hand room and all, over the floor of the riding tray; packed closer it would be fewer, badly shaped more; changing a full tray is neither counted in the locks nor timed')
    if speeds:
        r.update(gantry_min=round(sum(d['gantry_s'] for d in out) / 60.0, 1), arm_min=round(sum(d['arm_s'] for d in out) / 60.0, 1), times_are='ESTIMATE: speeds of the gantry from its rows, lock and arm times chosen (KitArmCarriage, KitStorageKnobs)')
    return r
