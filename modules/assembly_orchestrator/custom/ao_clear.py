"""
@module assembly_orchestrator.custom.ao_clear

Several arms in ONE space, on paper: which steps of a plan could bring two devices closer than a stated clearance.

It does not trust times. On paper a plan's times are lower bounds (dwells and seating times are often not stated),
so "these two moves do not overlap" cannot be read off a schedule. What CAN be known is what the plan itself orders:

  a step comes after another (its `after`, followed through)            -> the earlier one is over first
  two steps hold the same shared place (ao_plan `takes` / `frees`)      -> they are never under way together

Everything the plan does not order may happen at the same time, and is compared: each device is a handful of SPHERES
or CAPSULES (a sphere drawn along a straight line: a link is long and thin, and a sphere round it is mostly air) that
the caller's own function gives for a pose (elbow, wrist, tool, what it carries), a move sweeps them along its
joint-space line (sampled), and a device that is not moving STANDS where its last step left it until its next step
starts, which counts as much as a move (an arm parked in the way is in the way).

    may_meet(steps, reach, start_pose, clearance_m, samples, lever_m, stray_rad) -> dict(ok, may_meet [...], not_checked [...])

Classical and conservative: spheres over-cover the arm, and a pair the plan does not order is taken as concurrent. A
finding says "these two could meet", not "they will"; the cure is an `after`, a shared place, or another pose. What
it cannot check it names (`not_checked`): a device whose steps the plan does not put in one order has no known
start pose for each step; a device of the plan with no spheres stated; a step of a kind not known to leave the arm
where it stands. Pure geometry and bookkeeping: no clock, no devices, no physics.

What makes "ok" hold BETWEEN the sampled poses and off the plan's line (an independent review built moves that passed
through a standing arm between two samples):
  - `lever_m` {device: {joint: m per rad}}: the most any sphere centre or capsule end moves per radian of THAT joint
    (for a turning joint: the farthest such a point can be from its axis; a wrist joint's is small, the first joint's is the
    arm's reach). Between two neighbouring samples a centre then moves at most the sum over the joints of lever x the
    joint's step, so every point of its way is within HALF of that of one of the two samples: each sampled sphere of
    a move is grown by that half. Few samples give false alarms, never a false ok.
  - `stray_rad` {device: {joint: rad}}: how far each joint may be from the plan's line (lag, overshoot; the arm's
    following-error guard is what holds a joint to it). Every sphere of the device, moving or standing, is grown by
    the sum over the joints of lever x stray.
  - A lever may be stated PER SHAPE: `lever_m[device][joint]` as a list, one figure a shape in the order the reach
    gives them (the count of shapes must then not change with the pose), 0 for a shape that joint does not move: a
    shape is moved only by the joints between it and the base, and an upper-arm shape charged with the wrist's and
    the tool's reach is grown for nothing. On a real two-arm cell this is what decides whether the check is usable:
    the two shoulders stand close and move least.
What stays the caller's to make true: that the spheres cover the arm and what it carries, and that lever_m and
stray_rad are no smaller than the arm's.
"""
from assembly_orchestrator.custom import ao_plan as PL

MOVES = ('move_to', 'path')
STANDS = ('take', 'put_down', 'top_on', 'top_off', 'finish', 'work', 'wait')      # the kinds known to leave the arm where it stands


def _lerp(a, b, f):
    return {j: a[j] + (b[j] - a[j]) * f for j in a}


def _seg(shape):
    """A shape is a SPHERE ((x, y, z), r) or a CAPSULE (((x, y, z), (x, y, z)), r): everything within r of a point, or
    of the straight line between two points. -> (end a, end b, r); a sphere is a line of no length."""
    c, r = shape
    if len(c) == 2 and hasattr(c[0], '__len__'):
        return tuple(c[0]), tuple(c[1]), r
    c = tuple(c)
    return c, c, r


def _seg_dist(p1, q1, p2, q2):
    """The least distance between two straight lines of finite length (each may have no length). The textbook closest-
    points-of-two-segments method (clamp the parameter of one, then of the other)."""
    d1 = [q1[k] - p1[k] for k in range(3)]
    d2 = [q2[k] - p2[k] for k in range(3)]
    r = [p1[k] - p2[k] for k in range(3)]
    dot = lambda u, v: u[0] * v[0] + u[1] * v[1] + u[2] * v[2]
    a, e, f = dot(d1, d1), dot(d2, d2), dot(d2, r)
    tiny = 1e-18
    if a <= tiny and e <= tiny:
        s_, t_ = 0.0, 0.0
    elif a <= tiny:
        s_, t_ = 0.0, min(max(f / e, 0.0), 1.0)
    else:
        c = dot(d1, r)
        if e <= tiny:
            s_, t_ = min(max(-c / a, 0.0), 1.0), 0.0
        else:
            b = dot(d1, d2)
            den = a * e - b * b
            # all but parallel (to the lines' own lengths, not to a fixed size): any point of the first will do to start from
            s_ = min(max((b * f - c * e) / den, 0.0), 1.0) if den > 1e-12 * a * e else 0.0
            t_ = (b * s_ + f) / e
            if t_ < 0.0:
                s_, t_ = min(max(-c / a, 0.0), 1.0), 0.0
            elif t_ > 1.0:
                s_, t_ = min(max((b - c) / a, 0.0), 1.0), 1.0
            else:
                s_ = min(max((b * t_ - c) / a, 0.0), 1.0)     # the nearest point of the first to that point of the second: never farther
                t_ = min(max((b * s_ + f) / e, 0.0), 1.0)
    # a line shorter than a nanometre was taken as its first end: take its length off, so the answer is never above the true one
    return sum((p1[k] + d1[k] * s_ - p2[k] - d2[k] * t_) ** 2 for k in range(3)) ** 0.5 - (a ** 0.5 if a <= tiny else 0.0) - (e ** 0.5 if e <= tiny else 0.0)


def _gap(sa, sb):
    """The least distance between the surfaces of two sets of shapes (spheres and capsules, see _seg)."""
    best = None
    sb = [_seg(y) for y in sb]
    for x in sa:
        p1, q1, r1 = _seg(x)
        for p2, q2, r2 in sb:
            if p1 is q1 and p2 is q2:                           # two spheres: the plain distance of the centres
                d = ((p1[0] - p2[0]) ** 2 + (p1[1] - p2[1]) ** 2 + (p1[2] - p2[2]) ** 2) ** 0.5 - r1 - r2
            else:
                d = _seg_dist(p1, q1, p2, q2) - r1 - r2
            if d != d:                                          # not a number: nothing is known of this pair, so it is as close as can be
                return float('-inf')
            if best is None or d < best:
                best = d
    return best


def _num(x):
    try:
        return x is not None and not isinstance(x, bool) and x == x and abs(x) < float('inf')
    except TypeError:
        return False


def _finite(what, pose):
    for j, v in pose.items():
        if not _num(v):
            raise ValueError("may_meet: %s: joint '%s' is %r, not a finite number" % (what, j, v))


def _lever_ok(v):
    num = lambda x: x is not None and not isinstance(x, bool) and isinstance(x, (int, float)) and x == x and x < float('inf')
    if isinstance(v, (list, tuple)):
        return len(v) > 0 and all(num(x) and x >= 0 for x in v)
    return num(v) and v > 0


def may_meet(steps, reach, start_pose, clearance_m, samples, lever_m, stray_rad):
    """steps: the plan (ao_plan.plan's shape; device steps of kind move_to / path move the arm, the kinds of STANDS
    leave it where it stands, any other kind is not checked). reach: {device: fn(pose) -> [((x, y, z) m, radius m)
    or (((x, y, z), (x, y, z)) m, radius m), ...]} (spheres and capsules) in ONE frame for all devices; a device that is NOT in this space is stated as None; a device of the plan
    that is left out is named as not checked. start_pose: {device: pose} where each stands when the plan starts.
    clearance_m: the least distance to keep between any two devices' spheres. samples: how many poses a move is
    looked at between its ends (2 or more; more is finer, fewer is more cautious). lever_m, stray_rad: see the module's
    text; stated for every device that has spheres.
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
    for d in sorted({s['device'] for s in steps} - set(reach)):
        not_checked.append("device '%s' has steps in the plan and no spheres stated (reach; None says it is not in this space)" % d)
    grow = {}
    for d in sorted(d_ for d_, fn in reach.items() if fn is not None):
        if d not in start_pose:
            raise ValueError("may_meet: where device '%s' stands at the start is not stated" % d)
        _finite("device '%s' at the start" % d, start_pose[d])
        for s in steps:
            if s['device'] == d and s['kind'] in MOVES:
                for p in ([s['goal']['pose']] if s['kind'] == 'move_to' else s['goal']['poses']):
                    _finite("step '%s'" % s['name'], p)
                    if set(p) != set(start_pose[d]):
                        raise ValueError("may_meet: step '%s' states joints %s; device '%s' has %s" % (s['name'], sorted(p), d, sorted(start_pose[d])))
        if not isinstance(lever_m, dict) or not isinstance(lever_m.get(d), dict) or set(lever_m[d]) != set(start_pose[d]) \
                or any(not _lever_ok(v) for v in lever_m[d].values()):
            raise ValueError("may_meet: state lever_m for every joint of device '%s' (above 0: the most a sphere centre moves per radian "
                             "of that joint; or a list, one figure a shape in the reach's order, 0 for a shape that joint does not move)" % d)
        if not isinstance(stray_rad, dict) or not isinstance(stray_rad.get(d), dict) or set(stray_rad[d]) != set(start_pose[d]) \
                or any(v is None or not v >= 0 for v in stray_rad[d].values()):
            raise ValueError("may_meet: state stray_rad for every joint of device '%s' (0 or more: how far it may be from the plan's line)" % d)
        n_shapes = len(list(reach[d](dict(start_pose[d]))))
        if any(isinstance(v, (list, tuple)) and len(v) != n_shapes for v in lever_m[d].values()):
            raise ValueError("may_meet: device '%s' has %d shapes; a lever_m list must have one figure for each" % (d, n_shapes))
        lev = {j: (list(v) if isinstance(v, (list, tuple)) else [v] * n_shapes) for j, v in lever_m[d].items()}
        # per shape: how far it may be off the plan's line, and how far it moves for a change dq of the joints
        reach_of = lambda dq, lev=lev, n=n_shapes: [sum(lev[j][i] * abs(dq[j]) for j in dq) for i in range(n)]
        grow[d] = reach_of(stray_rad[d])

        def fat(spheres, more, d=d, n=n_shapes):
            spheres = list(spheres)
            if len(spheres) != n:
                raise ValueError("may_meet: device '%s' gave %d shapes at the start and %d at another pose; the count must not change"
                                 % (d, n, len(spheres)))
            for p, r in spheres:
                a_, b_, _r = _seg((p, r))
                if any(not _num(v) for v in tuple(a_) + tuple(b_)) or not _num(r) or r < 0:
                    raise ValueError("may_meet: device '%s' gave a shape that is not finite numbers with a radius of 0 or more: %r" % (d, (p, r)))
            return [(p, r + m) for (p, r), m in zip(spheres, more)]
        mine = [s for s in steps if s['device'] == d]
        odd = [s for s in mine if s['kind'] not in MOVES + STANDS]
        if odd:
            not_checked.append("device '%s': step '%s' is of kind '%s', which is not known to leave the arm where it stands"
                               % (d, odd[0]['name'], odd[0]['kind']))
            continue
        if not list(reach[d](dict(start_pose[d]))):
            not_checked.append("device '%s': its reach gives no spheres" % d)
            continue
        loose = [(a['name'], b['name']) for a, b in zip(mine, mine[1:]) if a['name'] not in before[b['name']]]
        if loose:
            not_checked.append("device '%s': the plan does not put '%s' before '%s', so where each step starts from is not known"
                               % (d, loose[0][0], loose[0][1]))
            continue
        pose, held = dict(start_pose[d]), set()
        first = mine[0]['name'] if mine else None
        occ.append(dict(device=d, step='(at the start)', what='standing', spheres=fat(reach[d](pose), grow[d]), places=set(), me=None, nxt=first))
        for i, s in enumerate(mine):
            held |= set(s['takes'])
            nxt = mine[i + 1]['name'] if i + 1 < len(mine) else None
            if s['kind'] in MOVES:
                way = [pose] + ([s['goal']['pose']] if s['kind'] == 'move_to' else list(s['goal']['poses']))
                swept = []
                for a, b in zip(way, way[1:]):
                    between = reach_of({j: 0.5 * (b[j] - a[j]) / samples for j in a})      # see the module's text
                    more = [g + m for g, m in zip(grow[d], between)]
                    for k in range(samples + 1):
                        swept += fat(reach[d](_lerp(a, b, k / float(samples))), more)
                occ.append(dict(device=d, step=s['name'], what='moving', spheres=swept, places=set(held), me=s['name'], nxt=None))
                pose = dict(way[-1])
            held -= set(s['frees'])
            occ.append(dict(device=d, step=s['name'], what='standing', spheres=fat(reach[d](pose), grow[d]), places=set(held), me=s['name'], nxt=nxt))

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
