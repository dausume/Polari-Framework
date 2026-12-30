"""
@module assembly_orchestrator.custom.ao_clear

Several arms in ONE space, on paper: which steps of a plan could bring two devices closer than a stated clearance.

It does not trust times. On paper a plan's times are lower bounds (dwells and seating times are often not stated),
so "these two moves do not overlap" cannot be read off a schedule. What CAN be known is what the plan itself orders:

  a step comes after another (its `after`, followed through)            -> the earlier one is over first
  two steps hold the same shared place (ao_plan `takes` / `frees`)      -> they are never under way together

Everything the plan does not order may happen at the same time, and is compared: each device is a handful of SPHERES
that the caller's own function gives for a pose (elbow, wrist, tool, what it carries), a move sweeps them along its
joint-space line (sampled), and a device that is not moving STANDS where its last step left it until its next step
starts, which counts as much as a move (an arm parked in the way is in the way).

    may_meet(steps, reach, start_pose, clearance_m, samples) -> dict(ok, may_meet [...], not_checked [...])

Classical and conservative: spheres over-cover the arm, and a pair the plan does not order is taken as concurrent. A
finding says "these two could meet", not "they will"; the cure is an `after`, a shared place, or another pose. What
it cannot check it names (`not_checked`): a device whose steps the plan does not put in one order has no known
start pose for each step. Pure geometry and bookkeeping: no clock, no devices, no physics.
"""
from assembly_orchestrator.custom import ao_plan as PL

MOVES = ('move_to', 'path')


def _lerp(a, b, f):
    return {j: a[j] + (b[j] - a[j]) * f for j in a}


def _gap(sa, sb):
    """The least distance between the surfaces of two sets of spheres [((x, y, z), r)]."""
    best = None
    for (p, r) in sa:
        for (q, t) in sb:
            d = ((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 + (p[2] - q[2]) ** 2) ** 0.5 - r - t
            if best is None or d < best:
                best = d
    return best


def may_meet(steps, reach, start_pose, clearance_m, samples):
    """steps: the plan (ao_plan.plan's shape; device steps of kind move_to / path move the arm, every other kind leaves
    it where it stands). reach: {device: fn(pose) -> [((x, y, z) m, radius m), ...]} in ONE frame for all devices; a
    device left out is not in this space and is not compared. start_pose: {device: pose} where each stands when the
    plan starts. clearance_m: the least distance to keep between any two devices' spheres. samples: how many poses a
    move is looked at between its ends (2 or more; more is finer).
    -> dict(ok: nothing could meet and everything was checked,
            may_meet: [dict(a, b: (device, step or '(at the start)', 'moving' | 'standing'), gap_m, clearance_m)],
            not_checked: [why a device could not be checked])"""
    if clearance_m is None or not clearance_m >= 0:
        raise ValueError('may_meet: state clearance_m (0 or more)')
    if not isinstance(samples, int) or samples < 2:
        raise ValueError('may_meet: state samples (a whole number, 2 or more)')
    steps = PL.plan(steps)
    before = PL.before(steps)
    not_checked, occ = [], []          # occ: dict(device, step, what, spheres, during {places}, name_for_order, next)
    for d in sorted(reach):
        if d not in start_pose:
            raise ValueError("may_meet: where device '%s' stands at the start is not stated" % d)
        mine = [s for s in steps if s['device'] == d]
        loose = [(a['name'], b['name']) for a, b in zip(mine, mine[1:]) if a['name'] not in before[b['name']]]
        if loose:
            not_checked.append("device '%s': the plan does not put '%s' before '%s', so where each step starts from is not known"
                               % (d, loose[0][0], loose[0][1]))
            continue
        pose, held = dict(start_pose[d]), set()
        first = mine[0]['name'] if mine else None
        occ.append(dict(device=d, step='(at the start)', what='standing', spheres=list(reach[d](pose)), places=set(), me=None, nxt=first))
        for i, s in enumerate(mine):
            held |= set(s['takes'])
            nxt = mine[i + 1]['name'] if i + 1 < len(mine) else None
            if s['kind'] in MOVES:
                way = [pose] + ([s['goal']['pose']] if s['kind'] == 'move_to' else list(s['goal']['poses']))
                swept = []
                for a, b in zip(way, way[1:]):
                    for k in range(samples + 1):
                        swept += list(reach[d](_lerp(a, b, k / float(samples))))
                occ.append(dict(device=d, step=s['name'], what='moving', spheres=swept, places=set(held), me=s['name'], nxt=None))
                pose = dict(way[-1])
            held -= set(s['frees'])
            occ.append(dict(device=d, step=s['name'], what='standing', spheres=list(reach[d](pose)), places=set(held), me=s['name'], nxt=nxt))

    def apart_in_time(x, y):
        """True when the plan itself says x's and y's occupancies are never at the same time."""
        if x['places'] & y['places']:
            return True
        # x is over before y begins: a move is over when its step is done; a stand is over when the device's next step starts,
        # which the plan only shows when y comes after that next step
        def over_before(p, q):
            if q['me'] is None:                                 # q stands from the very start: nothing is over before it
                return False
            if p['what'] == 'moving':
                return p['me'] in before[q['me']]
            return p['nxt'] is not None and p['nxt'] in before[q['me']]
        return over_before(x, y) or over_before(y, x)

    found = []
    for i, x in enumerate(occ):
        for y in occ[i + 1:]:
            if x['device'] == y['device'] or apart_in_time(x, y):
                continue
            g = _gap(x['spheres'], y['spheres'])
            if g is not None and g < clearance_m:
                found.append(dict(a=(x['device'], x['step'], x['what']), b=(y['device'], y['step'], y['what']), gap_m=g, clearance_m=clearance_m))
    return dict(ok=not found and not not_checked, may_meet=found, not_checked=not_checked)
