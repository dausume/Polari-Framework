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
The same holds for a PATH that bends or turns back at one of its poses: the arm scene smooths the path as a whole, so
at a pose inside it a joint's setpoint changes speed at once (out and back reverses it at the path's fastest moment).
A joint whose holding torque the paper could not state (no twin figure) is named too, never given 0.

    envelope({task: dict(steps=[...], start_pose={device: pose}, stands=screen's `stands` or None)}) -> dict
    short_of(envelope's joints of one device, {joint: the drive's stated figures}) -> where a drive plan is certainly short
    run_on(the same two) -> how far each joint runs on after a halt at its fastest, at the least

start_pose is where each device's SETPOINT stands when the task begins (a move starts from the setpoint; the joint itself
may sag a little off it under load).

The profile figures: 'smooth' is 3 f^2 - 2 f^3 over the move's time T for a travel d: its fastest speed is 1.5 d / T,
reached at T / 2, and its greatest acceleration is 6 d / T^2 (at the start and, braking, at the end).
"""
from assembly_orchestrator.custom import ao_clear as CL
from assembly_orchestrator.custom import ao_plan as PL

MOVES = ('move_to', 'path')
PEAK_SPEED = dict(line=1.0, smooth=1.5)         # the same figures as controlspace ArmScene.PEAK (a selftest holds them equal)
PATH_START_RAD = 1e-6                           # a path's first pose is where the arm is to within this: the arm scene's own figure (ArmScene.follow)
SAME_STEP_RAD = 1e-9                            # two stretches whose steps differ by less are one straight line (rounding only)
PEAK_ACCEL = dict(smooth=6.0)                   # x d / T^2; a straight ramp has none that is finite


def _num(x):
    try:
        return x is not None and not isinstance(x, bool) and x == x and abs(x) < float('inf')
    except TypeError:
        return False


def moves(steps, start_pose):
    """The moves of a plan, one row a joint and move: [dict(device, step, joint, travel_rad, seconds, profile,
    speed_rad_s, reach_s, mean_accel_rad_s2, peak_accel_rad_s2)]; reach and accelerations are None where the setpoint
    asks its speed in no time: a straight ramp, and a path that bends or turns back at one of its poses (the arm scene
    smooths the WHOLE path, so at a pose inside it the setpoint's speed changes at once).
    A path is counted as the arm scene runs it: its first pose is where the arm already is, every stretch takes the same
    share of the time, and the speed is the scene's own bound (ArmScene.speeds).
    -> (rows, why not: a device whose own steps the plan does not put in one order, or with a step of a kind that is not
    known to leave the arm where it stands, has no known start for the moves after it)."""
    steps = PL.plan(steps)
    before = PL.before(steps)
    rows, unknown = [], []
    for d in sorted({s['device'] for s in steps if s['kind'] in MOVES}):
        mine = [s for s in steps if s['device'] == d]
        if d not in start_pose:
            raise ValueError("envelope: where device '%s' stands at the start is not stated" % d)
        for j, v in start_pose[d].items():
            if not _num(v):
                raise ValueError("envelope: device '%s' at the start: joint '%s' is %r, not a finite number" % (d, j, v))
        loose = [(a['name'], b['name']) for a, b in zip(mine, mine[1:]) if a['name'] not in before[b['name']]]
        if loose:
            unknown.append("device '%s': the plan does not put '%s' before '%s', so where each move starts from is not known"
                           % (d, loose[0][0], loose[0][1]))
            continue
        pose = dict(start_pose[d])
        for s in mine:
            if s['kind'] not in MOVES + CL.STANDS:
                unknown.append("device '%s': step '%s' is of kind '%s', which is not known to leave the arm where it stands; it and the "
                               "moves after it are not in the row" % (d, s['name'], s['kind']))
                break
            if s['kind'] not in MOVES:
                continue
            g = s['goal']
            way = [pose, g['pose']] if s['kind'] == 'move_to' else list(g['poses'])
            for p in way:
                if set(p) != set(pose):
                    raise ValueError("envelope: step '%s' states joints %s; device '%s' has %s" % (s['name'], sorted(p), d, sorted(pose)))
                for j, v in p.items():
                    if not _num(v):
                        raise ValueError("envelope: step '%s': joint '%s' is %r, not a finite number" % (s['name'], j, v))
            if s['kind'] == 'path' and any(abs(way[0][j] - pose[j]) > PATH_START_RAD for j in pose):
                raise ValueError("envelope: path '%s' does not start where the arm stands by then (its first pose is the pose before it)" % s['name'])
            prof, n, T = g['profile'], len(way) - 1, float(g['seconds'])
            if prof not in PEAK_SPEED:
                raise ValueError("envelope: step '%s' has profile %r; known: %s" % (s['name'], prof, ', '.join(sorted(PEAK_SPEED))))
            for j in pose:
                dqs = [b[j] - a[j] for a, b in zip(way, way[1:])]
                far = max(abs(x) for x in dqs)
                if far == 0:
                    continue
                v = far * n / T * PEAK_SPEED[prof]                          # as ArmScene.speeds bounds it
                straight = max(dqs) - min(dqs) <= SAME_STEP_RAD            # the same step on every stretch: one line, no corner
                smooth = prof in PEAK_ACCEL and straight
                total = abs(sum(dqs))
                rows.append(dict(device=d, step=s['name'], joint=j, travel_rad=sum(abs(x) for x in dqs), seconds=T, profile=prof,
                                 speed_rad_s=v, reach_s=T / 2.0 if smooth else None, mean_accel_rad_s2=v / (T / 2.0) if smooth else None,
                                 peak_accel_rad_s2=PEAK_ACCEL[prof] * total / T ** 2 if smooth else None,
                                 why_no_accel=None if smooth else ('a straight ramp' if prof not in PEAK_ACCEL else 'the path bends at one of its poses')))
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
                if by_joint is None:
                    unknown.append("task '%s', step '%s': what the joints of '%s' hold is not stated" % (name, step, d))
                    continue
                for j in sorted(set(out.get(d, {})) - set(by_joint)):
                    unknown.append("task '%s', step '%s': what joint '%s' of '%s' holds is not stated" % (name, step, j, d))
                for j, nm in by_joint.items():
                    e = row(d, j)
                    if not _num(nm):
                        unknown.append("task '%s', step '%s': what joint '%s' of '%s' holds is not stated" % (name, step, j, d))
                        continue
                    if e['hold_nm'] is None or abs(nm) > e['hold_nm']:
                        e['hold_nm'], e['hold_from'] = abs(nm), (name, step)
    for d in sorted(out):
        for j in sorted(out[d]):
            if out[d][j]['speed_rad_s'] is None:
                unknown.append("joint '%s' of '%s' turns in no task: no speed is asked of it" % (j, d))
            if out[d][j]['hold_nm'] is None and not any("'%s' of '%s' holds" % (j, d) in u or "joints of '%s' hold" % d in u for u in unknown):
                unknown.append("joint '%s' of '%s': no task states what it holds standing still" % (j, d))
    return dict(joints=out, steps_in_speed=ramps, not_stated=unknown)


DRIVE_KEYS = ('speed_rad_s', 'hold_nm', 'peak_nm', 'inertia_kg_m2')


def short_of(joints, drives):
    """A stated drive plan against the row, on paper, before any simulation: where is it CERTAINLY short?
    joints: envelope(...)['joints'][device]. drives: {joint: dict(speed_rad_s: its speed limit, hold_nm: what it holds
    at rest, peak_nm, inertia_kg_m2: the drive's own inertia seen at the joint)}; a figure not stated is None.
    Three tests a joint, each a LOWER bound of what the tasks ask, so failing one is certain and passing all proves
    nothing (links, gravity while moving, friction and the loop's own push are all left out: the run decides):
        speed       the fastest setpoint speed against the speed limit
        hold        the most it holds standing still against the hold at rest
        own inertia the drive's own inertia x the setpoint's greatest speeding-up against the peak torque
    -> dict(short {joint: [why]}, not_refuted [joints], not_stated [what could not be tested and why])"""
    short, clear, unknown = {}, [], []
    for j in sorted(joints):
        e, dr = joints[j], drives.get(j)
        if dr is None:
            unknown.append("joint '%s': the plan states no drive for it" % j)
            continue
        if set(dr) != set(DRIVE_KEYS):
            raise ValueError("short_of: joint '%s' states %s, each of them (None: not stated) and nothing else" % (j, ', '.join(DRIVE_KEYS)))
        why, tested = [], 0
        for what, asked, got, unit in (('speed', e['speed_rad_s'], dr['speed_rad_s'], 'rad/s'), ('hold', e['hold_nm'], dr['hold_nm'], 'N m'),
                                       ('own inertia', None if e['peak_accel_rad_s2'] is None or dr['inertia_kg_m2'] is None
                                        else e['peak_accel_rad_s2'] * dr['inertia_kg_m2'], dr['peak_nm'], 'N m')):
            if asked is None or got is None:
                unknown.append("joint '%s', %s: %s" % (j, what, 'the tasks give no figure' if asked is None else 'the plan states none'))
                continue
            if not (_num(asked) and _num(got)):
                raise ValueError("short_of: joint '%s', %s: %r against %r is not two finite numbers" % (j, what, asked, got))
            tested += 1
            if asked > got:
                why.append('%s: the tasks ask %.4g %s, the drive gives %.4g' % (what, asked, unit, got))
        if why:
            short[j] = why
        elif tested:
            clear.append(j)
    return dict(short=short, not_refuted=clear, not_stated=unknown)


def run_on(joints, drives):
    """How far each joint runs on after a HALT at its fastest, at the least: the drive braking with its whole peak torque
    against its own inertia stops a speed v in v^2 x inertia / (2 x peak). Nothing stops it sooner: a halt puts the
    setpoint where the arm is, the joint is still turning, and the drive stands at its limit until it has stopped (seen
    on the MuJoCo arm: 0.16 rad at a third joint asked 1.33 rad/s with 7.9 kg m2 behind a 42.7 N m peak).
    A LOWER bound (the links' inertia is left out; gravity may help or hinder), so a clearance check that allows a
    joint less stray than this beside a moving arm allows too little.
    joints: envelope(...)['joints'][device]; drives: as short_of takes them.
    -> dict(run_on_rad {joint: rad}, not_stated [why a joint has no figure])"""
    out, unknown = {}, []
    for j in sorted(joints):
        dr = drives.get(j)
        if dr is None:
            unknown.append("joint '%s': the plan states no drive for it" % j)
            continue
        if set(dr) != set(DRIVE_KEYS):
            raise ValueError("run_on: joint '%s' states %s, each of them (None: not stated) and nothing else" % (j, ', '.join(DRIVE_KEYS)))
        v, J, pk = joints[j]['speed_rad_s'], dr['inertia_kg_m2'], dr['peak_nm']
        if v is None or J is None or pk is None:
            unknown.append("joint '%s': %s" % (j, 'no task turns it' if v is None else 'the plan states no inertia or no peak torque'))
            continue
        if not (_num(v) and _num(J) and _num(pk)) or J < 0 or not pk > 0:
            raise ValueError("run_on: joint '%s': speed %r, inertia %r, peak %r are not finite numbers with a peak above 0" % (j, v, J, pk))
        out[j] = v * v * J / (2.0 * pk)
    return dict(run_on_rad=out, not_stated=unknown)


def stray_short(stray_rad, run_on_rad):
    """Is the stray a clearance check allows each joint at least what the joint runs on after a halt? stray_rad: one
    device's {joint: rad} as ao_clear.may_meet takes it; run_on_rad: run_on(...)['run_on_rad'] for the same device.
    The run-on is a lower bound and the stray has more to cover (lag, the guard's limit), so this can only REFUTE a
    stray, never approve one. -> dict(short {joint: dict(stray_rad, run_on_rad)}, not_refuted [joints], not_stated
    [joints of the stray with no run-on figure: nothing is known of them])"""
    short, fine, unknown = {}, [], []
    for j in sorted(stray_rad):
        s = stray_rad[j]
        if not _num(s) or s < 0:
            raise ValueError("stray_short: joint '%s': a stray of %r is not a finite number, 0 or more" % (j, s))
        r = run_on_rad.get(j)
        if r is None:
            unknown.append(j)
            continue
        if not _num(r) or r < 0:
            raise ValueError("stray_short: joint '%s': a run-on of %r is not a finite number, 0 or more" % (j, r))
        if s < r:
            short[j] = dict(stray_rad=s, run_on_rad=r)
        else:
            fine.append(j)
    return dict(short=short, not_refuted=fine, not_stated=unknown)
