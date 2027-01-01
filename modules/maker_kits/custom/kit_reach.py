"""
@module maker_kits.custom.kit_reach

CAN THE ARM REALLY SERVE THIS BENCH? (Dustin 2026-12-31: arms ride purpose-made gantries; the gantry locks, then the arm works, never both.) kit-storage-search asks here for the benches it likes best.

  judge(unit, arm poses, carriage, ...)  every drawer: can it be pulled open, and everything in it that an arm is to take be lifted out upright, each step from a place where the carriage of a KitArmCarriage row can be locked

A drawer counts as served when all of that holds; the carriage may lock anew between two steps (locks: how many places were enough, not the fewest there may be). Left to a person or a hoist, and named: what is heavier than the arm lifts and
what no way of keeping makes reachable. The numbers of the arm's shape are the row KitStorageKnobs 'poses:<build>'; an arm without such a row is not judged. World as in arm_poses: y = 0 at the front edge of the top, x from the bench's left end.
"""
import json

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


def judge(u, P, car, lifts_kg, weigh, no_way=(), behind=None):
    import numpy as np
    from maker_kits.custom import arm_poses as AP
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
    column = np.array([0, 0, 1.0] if car['runs'] == 'up' else [1.0, 0, 0])
    jobs = []
    for c, col in enumerate(u['drawers']):
        x, z = L * (c + 0.5) / n, lift + gap
        for i, d in enumerate(col):
            want, left, full = asks(d, lifts_kg, weigh, no_way)
            # the search lays a drawer with its long side along x; a deep narrow one is turned
            want = [((a[1], a[0]) if W < D else (a[0], a[1])) + tuple(a[2:]) for a in want]
            jobs.append(dict(x_mm=x, wide_mm=W, deep_mm=D, front_y=-behind, floor_z=z, rim_z=z + d['high'], lies=full and [(b, a, b1, a1, h) if W < D else (a, b, a1, b1, h) for a, b, a1, b1, h in full], trays=want, solid=solid, where=(c + 1, i + 1), left=left, holds=d['needs']))
            z += d['high'] + gap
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
