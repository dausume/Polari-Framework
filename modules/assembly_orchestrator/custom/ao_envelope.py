"""
@module assembly_orchestrator.custom.ao_envelope

What a set of NAMED TASKS asks of each joint at worst, as one row: the figures a drive plan is sized for.

A drive plan is only as good as the task it was sized for (the physics side's seven-joint plan for "every joint to
1.3 rad/s in 1.5 s" fell short on the driver/dock task, whose third joint must reach 1.33 rad/s in 0.75 s). So the
orchestration states, over ALL the tasks it intends to run, per joint:

    speed_rad_s           the fastest the SETPOINT asks (the plan's own moves; a joint catching up turns a little faster)
    reach_s               in how long that speed is reached from rest, in the move that asks the most speeding-up
    mean_accel_rad_s2     that move's speed over its reach time (what "to X rad/s in T s" means)
    peak_accel_rad_s2     the most the setpoint's profile asks at any instant
    travel_rad            the longest single move
    hold_nm               the most it must hold standing still, with what the arm then carries (the paper's `stands`)

each with the task and step it comes from. Everything is read off the plans on paper: no world, no clock.

A move as a straight ramp ('line') asks its speed in no time at all: its speeding-up is not finite on paper, so such a
move is NAMED (`steps_in_speed`) and left out of the acceleration figures; a plan meant for a real drive is 'smooth'.
A joint whose holding torque the paper could not state (no twin figure) is named too, never given 0.

    envelope({task: dict(steps=[...], start_pose={device: pose}, stands=screen's `stands` or None)}) -> dict

start_pose is where each device's SETPOINT stands when the task begins (a move starts from the setpoint; the joint itself
may sag a little off it under load).

The profile figures: 'smooth' is 3 f^2 - 2 f^3 over the move's time T for a travel d: its fastest speed is 1.5 d / T,
reached at T / 2, and its greatest acceleration is 6 d / T^2 (at the start and, braking, at the end).
"""
from assembly_orchestrator.custom import ao_plan as PL

MOVES = ('move_to', 'path')
PEAK_SPEED = dict(line=1.0, smooth=1.5)         # the same figures as controlspace ArmScene.PEAK (a selftest holds them equal)
PEAK_ACCEL = dict(smooth=6.0)                   # x d / T^2; a straight ramp has none that is finite


def moves(steps, start_pose):
    """The moves of a plan, one row a joint and stretch: [dict(device, step, joint, travel_rad, seconds, profile,
    speed_rad_s, reach_s, mean_accel_rad_s2, peak_accel_rad_s2)]; reach and accelerations are None for a straight
    ramp. A device whose own steps the plan does not put in one order has no known start for each move: named in the
    second value."""
    steps = PL.plan(steps)
    before = PL.before(steps)
    rows, unknown = [], []
    for d in sorted({s['device'] for s in steps if s['kind'] in MOVES}):
        mine = [s for s in steps if s['device'] == d]
        if d not in start_pose:
            raise ValueError("envelope: where device '%s' stands at the start is not stated" % d)
        loose = [(a['name'], b['name']) for a, b in zip(mine, mine[1:]) if a['name'] not in before[b['name']]]
        if loose:
            unknown.append("device '%s': the plan does not put '%s' before '%s', so where each move starts from is not known"
                           % (d, loose[0][0], loose[0][1]))
            continue
        pose = dict(start_pose[d])
        for s in mine:
            if s['kind'] not in MOVES:
                continue
            g = s['goal']
            way = [pose] + ([g['pose']] if s['kind'] == 'move_to' else list(g['poses']))
            prof, T = g['profile'], g['seconds'] / float(len(way) - 1)          # every stretch takes the same share of the time
            if prof not in PEAK_SPEED:
                raise ValueError("envelope: step '%s' has profile %r; known: %s" % (s['name'], prof, ', '.join(sorted(PEAK_SPEED))))
            for a, b in zip(way, way[1:]):
                for j in a:
                    dq = abs(b[j] - a[j])
                    if dq == 0:
                        continue
                    v = dq / T * PEAK_SPEED[prof]
                    smooth = prof in PEAK_ACCEL
                    rows.append(dict(device=d, step=s['name'], joint=j, travel_rad=dq, seconds=T, profile=prof, speed_rad_s=v,
                                     reach_s=T / 2.0 if smooth else None, mean_accel_rad_s2=v / (T / 2.0) if smooth else None,
                                     peak_accel_rad_s2=PEAK_ACCEL[prof] * dq / T ** 2 if smooth else None))
            pose = dict(way[-1])
    return rows, unknown


def envelope(tasks):
    """tasks: {task name: dict(steps=the plan, start_pose={device: pose}, stands=ao_tools.screen(...)['stands'] of that
    plan (with its standing check), or None when the holding torques are not known)}.
    -> dict(joints {device: {joint: dict(speed_rad_s, speed_from, reach_s, mean_accel_rad_s2, accel_from,
                                         peak_accel_rad_s2, travel_rad, travel_from, hold_nm, hold_from)}},
            steps_in_speed [(task, step)], not_stated [...])
    Each *_from is (task, step). A figure no task gives is None, and why is in not_stated."""
    if not tasks:
        raise ValueError('envelope: at least one task')
    out, ramps, unknown = {}, [], []

    def row(d, j):
        return out.setdefault(d, {}).setdefault(j, dict(speed_rad_s=None, speed_from=None, reach_s=None, mean_accel_rad_s2=None,
                                                         accel_from=None, peak_accel_rad_s2=None, travel_rad=None, travel_from=None,
                                                         hold_nm=None, hold_from=None))

    for name in sorted(tasks):
        t = tasks[name]
        for k in ('steps', 'start_pose', 'stands'):
            if k not in t:
                raise ValueError("envelope: task '%s' states no %s (stands may be None: not known)" % (name, k))
        for d, pose in t['start_pose'].items():
            for j in pose:
                row(d, j)
        rows, unk = moves(t['steps'], t['start_pose'])
        unknown += ["task '%s': %s" % (name, u) for u in unk]
        for r in rows:
            e = row(r['device'], r['joint'])
            if e['speed_rad_s'] is None or r['speed_rad_s'] > e['speed_rad_s']:
                e['speed_rad_s'], e['speed_from'] = r['speed_rad_s'], (name, r['step'])
            if e['travel_rad'] is None or r['travel_rad'] > e['travel_rad']:
                e['travel_rad'], e['travel_from'] = r['travel_rad'], (name, r['step'])
            if r['mean_accel_rad_s2'] is None:
                if (name, r['step']) not in ramps:
                    ramps.append((name, r['step']))
                continue
            if e['mean_accel_rad_s2'] is None or r['mean_accel_rad_s2'] > e['mean_accel_rad_s2']:
                e['mean_accel_rad_s2'], e['reach_s'], e['accel_from'] = r['mean_accel_rad_s2'], r['reach_s'], (name, r['step'])
            if e['peak_accel_rad_s2'] is None or r['peak_accel_rad_s2'] > e['peak_accel_rad_s2']:
                e['peak_accel_rad_s2'] = r['peak_accel_rad_s2']
        if t['stands'] is None:
            unknown.append("task '%s': what each joint holds standing still is not known (no standing check in its screen)" % name)
            continue
        for step, by_dev in sorted(t['stands'].items()):
            for d, by_joint in by_dev.items():
                for j, nm in by_joint.items():
                    e = row(d, j)
                    if nm is None or nm != nm:
                        unknown.append("task '%s', step '%s': what joint '%s' of '%s' holds is not stated" % (name, step, j, d))
                        continue
                    if e['hold_nm'] is None or abs(nm) > e['hold_nm']:
                        e['hold_nm'], e['hold_from'] = abs(nm), (name, step)
    for d in sorted(out):
        for j in sorted(out[d]):
            if out[d][j]['speed_rad_s'] is None:
                unknown.append("joint '%s' of '%s' turns in no task: no speed is asked of it" % (j, d))
            if out[d][j]['hold_nm'] is None and not any("'%s' of '%s' holds" % (j, d) in u for u in unknown):
                unknown.append("joint '%s' of '%s': no task states what it holds standing still" % (j, d))
    return dict(joints=out, steps_in_speed=ramps, not_stated=unknown)
