"""
@module robot_mounts.custom.wire_route

rm-wire-1: a WIRE ROUTE on an assembly. Dustin 2026-12-29: the wire is usually laid round the ASSEMBLY, "since the
wire is usually something that is a part of the assembly and must be held in its proper place indefinitely".

So a route is not a path in the air: it is a list of POINTS ON THE ASSEMBLY, in the assembly's own frame, each saying
what is there for the wire:

  terminal   an end of the wire is fixed here (the first and the last point of a route)
  holder     a part of the assembly holds the wire here (a clip, a channel, a tie point: named by `holder_ref`; its
             mechanical design is the physics side's, here it is only named)
  bend       the wire only changes direction here, round a stated radius; nothing holds it

and the route is FINISHED only when the wire is held for good: both ends at terminals, every holder holding with no
power and no tool, and no stretch between two holding points longer than the stated longest unheld span.

  check(...)        the route against the wire's figures: its length, each bend against the wire's least bend radius,
                    each unheld stretch against the stated span; ok True / False / None (a figure not stated)
  tool_points(...)  the route as the tool point's path in the arm's frame, the assembly standing at a stated pose and
                    the tool a stated standoff off its surface (materialsScience.arm_path follows it)
  lay_steps(...)    the lay as tool_task steps: one path per stretch between holding points, a stop at each
  plan_steps(...)   the lay as steps of the orchestrator's plan, for a finished route only

Nothing has a default: the longest unheld span and the standoff are the caller's, with where they came from.
"""
import math

KINDS = ('terminal', 'holder', 'bend')


def _vec(what, v):
    if not isinstance(v, (list, tuple)) or len(v) != 3 or not all(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) for x in v):
        raise ValueError('%s: three finite numbers, metres' % what)
    return [float(x) for x in v]


def _sub(a, b):
    return [a[i] - b[i] for i in range(3)]


def _norm(a):
    return math.sqrt(sum(x * x for x in a))


def point(name, kind, at_m, holder_ref='', holds_without_power='', bend_radius_m='not stated', outward=None):
    """One point of a route. bend_radius_m: the radius the wire turns round here (a number, or 'not stated').
    outward: the unit direction off the assembly's surface here (the side the tool comes from); needed for tool_points."""
    if kind not in KINDS:
        raise ValueError("point '%s': kind one of %s" % (name, ', '.join(KINDS)))
    if kind == 'holder' and not holder_ref:
        raise ValueError("point '%s': a holder names the part that holds the wire (holder_ref)" % name)
    if kind != 'bend' and holds_without_power not in ('yes', 'no'):
        raise ValueError("point '%s': state holds_without_power yes or no (does it keep the wire with no power and no tool)" % name)
    if not (bend_radius_m == 'not stated' or (isinstance(bend_radius_m, (int, float)) and not isinstance(bend_radius_m, bool) and bend_radius_m > 0)):
        raise ValueError("point '%s': bend_radius_m a number above 0, or 'not stated'" % name)
    out = None
    if outward is not None:
        out = _vec("point '%s' outward" % name, outward)
        n = _norm(out)
        if n < 1e-9:
            raise ValueError("point '%s': outward has no direction" % name)
        out = [x / n for x in out]
    return dict(name=name, kind=kind, at_m=_vec("point '%s' at_m" % name, at_m), holder_ref=holder_ref or None,
                holds_without_power=None if kind == 'bend' else holds_without_power == 'yes', bend_radius_m=bend_radius_m, outward=out)


def check(assembly_ref, wire, points, max_unheld_span_m, span_source):
    """wire: as tool_heads.wire_feed's ({'kind', 'diameter_m', 'least_bend_radius_m', ...}; a figure left out is not
    stated). max_unheld_span_m: the longest stretch of this wire that may hang between two holding points (None: not
    stated), span_source: where that came from.
    -> dict(assembly, ok, why [..], not_stated [..], length_m (the straight stretches added up: bends round a radius
            make it a little shorter), stretches [{from, to, length_m, ok}], bends [{at, angle_rad, radius_m, ok}],
            holders [names of the parts that hold it])"""
    if not assembly_ref:
        raise ValueError('check: name the assembly the wire is part of')
    if len(points) < 2:
        raise ValueError('check: a route has at least two points')
    if max_unheld_span_m is not None and (not max_unheld_span_m > 0 or not span_source):
        raise ValueError('check: max_unheld_span_m above 0 with its source, or None (not stated)')
    names = [p['name'] for p in points]
    if len(set(names)) != len(names):
        raise ValueError('check: point names are used once')
    why, unknown = [], []
    for end in (points[0], points[-1]):
        if end['kind'] != 'terminal':
            why.append("the wire's end at '%s' is not fixed: a route starts and ends at a terminal" % end['name'])
    for p in points[1:-1]:
        if p['kind'] == 'terminal':
            why.append("'%s' is a terminal in the middle of the route: an end of the wire belongs at an end" % p['name'])
    for p in points:
        if p['kind'] != 'bend' and not p['holds_without_power']:
            why.append("'%s' keeps the wire only while something acts on it: the wire has to stay in its place for good" % p['name'])
    seg = [_norm(_sub(b['at_m'], a['at_m'])) for a, b in zip(points, points[1:])]
    for (a, b), ln in zip(zip(points, points[1:]), seg):
        if ln < 1e-9:
            raise ValueError("check: '%s' and '%s' are at the same place" % (a['name'], b['name']))
    # bends: the wire's direction changes at every inner point
    least = wire.get('least_bend_radius_m')
    if least is None:
        unknown.append("the wire's least bend radius")
    bends = []
    for i in range(1, len(points) - 1):
        u, v = _sub(points[i]['at_m'], points[i - 1]['at_m']), _sub(points[i + 1]['at_m'], points[i]['at_m'])
        c = max(-1.0, min(1.0, sum(u[k] * v[k] for k in range(3)) / (_norm(u) * _norm(v))))
        ang = math.acos(c)
        if ang < 1e-6:
            continue
        r = points[i]['bend_radius_m']
        ok = None if (r == 'not stated' or least is None) else r >= least - 1e-12
        if r == 'not stated':
            unknown.append("the radius the wire turns round at '%s'" % points[i]['name'])
        elif ok is False:
            why.append("at '%s' the wire turns round %g m, tighter than its least bend radius %g m" % (points[i]['name'], r, least))
        bends.append(dict(at=points[i]['name'], angle_rad=ang, radius_m=r, ok=ok, index=i,
                          tangent_m=None if r == 'not stated' else r * math.tan(ang / 2.0)))
    # a bend of radius r through angle a takes r tan(a/2) of the straight run on EACH side of its point: two bends whose
    # arcs do not fit in the run between them cannot both be made at their stated radius (the wire kinks there)
    need = {b['index']: b['tangent_m'] for b in bends}
    for i, ln in enumerate(seg):
        a, b = need.get(i), need.get(i + 1)
        if (i in need and a is None) or (i + 1 in need and b is None):
            continue                                        # a radius not stated is already named above
        if (a or 0.0) + (b or 0.0) > ln + 1e-12:
            why.append("between '%s' and '%s' the run is %g m, and the bends at its ends need %g m of it to turn at their stated radius"
                       % (points[i]['name'], points[i + 1]['name'], ln, (a or 0.0) + (b or 0.0)))
    # unheld stretches: between one holding point and the next
    if max_unheld_span_m is None:
        unknown.append('the longest stretch this wire may hang unheld')
    stretches, start, run = [], 0, 0.0
    for i, ln in enumerate(seg):
        run += ln
        if points[i + 1]['kind'] != 'bend' or i + 1 == len(points) - 1:
            ok = None if max_unheld_span_m is None else run <= max_unheld_span_m + 1e-12
            if ok is False:
                why.append("between '%s' and '%s' the wire hangs %g m with nothing holding it; the longest allowed is %g m"
                           % (points[start]['name'], points[i + 1]['name'], run, max_unheld_span_m))
            stretches.append(dict(frm=points[start]['name'], to=points[i + 1]['name'], length_m=run, ok=ok, first=start, last=i + 1))
            start, run = i + 1, 0.0
    return dict(assembly=assembly_ref, ok=False if why else (None if unknown else True), why=why, not_stated=sorted(set(unknown)),
                length_m=sum(seg), stretches=stretches, bends=bends, holders=[p['holder_ref'] for p in points if p['kind'] == 'holder'],
                span_source=span_source, points=points)


def tool_points(points, rotation, origin_m, standoff_m):
    """The route in the arm's frame: p = rotation x (at + standoff x outward) + origin. rotation: 3 rows of 3 (the
    assembly's axes in the arm's frame), origin_m: where the assembly's origin stands. standoff_m: how far off the
    surface the tool point runs (stated; 0 is on the surface). -> [[x, y, z], ...]"""
    if standoff_m is None or standoff_m < 0:
        raise ValueError('tool_points: state the standoff (0 or above)')
    R = [_vec('rotation row', r) for r in rotation]
    for i in range(3):
        for j in range(3):
            d = sum(R[k][i] * R[k][j] for k in range(3))
            if abs(d - (1.0 if i == j else 0.0)) > 1e-6:
                raise ValueError('tool_points: rotation is not a rotation (its columns are not unit and square to each other)')
    o = _vec('origin_m', origin_m)
    out = []
    for p in points:
        if p['outward'] is None:
            raise ValueError("tool_points: point '%s' states no outward direction" % p['name'])
        q = [p['at_m'][k] + standoff_m * p['outward'][k] for k in range(3)]
        out.append([sum(R[i][k] * q[k] for k in range(3)) + o[i] for i in range(3)])
    return out


def lay_steps(checked, stretch_poses, speed_m_s, dwell_s):
    """The lay as tool_task steps. stretch_poses: for each stretch of check()'s answer, the joint poses along it
    (arm_path.follow over that stretch's tool points). speed_m_s: the tool point's speed along the wire (the feed's
    speed is the physics side's; this is the arm's side of it). dwell_s: {'holder': s, 'terminal': s} how long seating
    the wire in one takes; a missing one is not stated and the task's time is then a lower bound.
    -> (steps, not_stated)"""
    if not speed_m_s > 0:
        raise ValueError('lay_steps: a speed above 0')
    if len(stretch_poses) != len(checked['stretches']):
        raise ValueError('lay_steps: one list of poses for each of the %d stretches' % len(checked['stretches']))
    kind = {p['name']: p['kind'] for p in checked['points']}
    steps, missing = [], []
    for st, poses in zip(checked['stretches'], stretch_poses):
        steps.append(('path', poses, st['length_m'] / speed_m_s, 'smooth'))
        k = kind[st['to']]
        if dwell_s.get(k) is None:
            missing.append('how long seating the wire in a %s takes' % k)
        else:
            steps.append(('wait', dwell_s[k]))
    return steps, sorted(set(missing))


def plan_steps(checked, stretch_poses, speed_m_s, profile, dwell_s, device, after=(), feed_speed_m_s=None):
    """The lay as steps of the symbolic orchestrator's plan (assembly_orchestrator ao_plan: 'path' and 'wait' steps),
    for a route that is FINISHED. A route that is not (check()'s ok False), or of which something is not stated (ok
    None), is refused: a wire laid along it would not be known to stay in its place.

    stretch_poses: as lay_steps. speed_m_s: the tool point's speed along the wire. profile: 'line' (an even speed
    along the wire) or 'smooth' (each stretch starts and ends at rest). dwell_s: {'holder': s, 'terminal': s}, a
    missing one is not stated (no wait step is made for it; it is named). device: the arm's name in the plan.
    after: the steps the first stretch comes after. feed_speed_m_s: the feed drive's speed if stated: an arm that
    would outrun the wire is refused.
    -> (steps, not_stated). Each stretch is one step named after its two holding points, in order, each after the one
    before; the arm must stand at the first pose when the first starts (a plan puts a move_to before it)."""
    if checked['ok'] is not True:
        raise ValueError("the route on '%s' is not finished, so it is not laid: %s" % (
            checked['assembly'], '; '.join(checked['why']) or 'not stated: ' + '; '.join(checked['not_stated'])))
    if profile not in ('line', 'smooth'):
        raise ValueError("plan_steps: profile 'line' or 'smooth'")
    if feed_speed_m_s is not None and speed_m_s * (1.5 if profile == 'smooth' else 1.0) > feed_speed_m_s * (1 + 1e-9):
        raise ValueError('the arm would outrun the wire: the tool point goes up to %g m/s along it and the feed gives %g m/s'
                         % (speed_m_s * (1.5 if profile == 'smooth' else 1.0), feed_speed_m_s))
    raw, missing = lay_steps(checked, stretch_poses, speed_m_s, dwell_s)
    if feed_speed_m_s is None:
        missing = sorted(set(missing) | {"the feed drive's speed (whether the wire keeps up with the arm)"})
    kind = {p['name']: p['kind'] for p in checked['points']}
    steps, prev, i = [], list(after), 0
    for st in checked['stretches']:
        r = raw[i]
        name = "lay '%s' to '%s'" % (st['frm'], st['to'])
        steps.append(dict(name=name, device=device, kind='path', goal=dict(poses=list(r[1]), seconds=r[2], profile=profile), after=prev))
        prev, i = [name], i + 1
        if i < len(raw) and raw[i][0] == 'wait':
            w = "seat the wire in %s '%s'" % (kind[st['to']], st['to'])
            steps.append(dict(name=w, device=device, kind='wait', goal=dict(seconds=raw[i][1]), after=prev))
            prev, i = [w], i + 1
    return steps, missing
