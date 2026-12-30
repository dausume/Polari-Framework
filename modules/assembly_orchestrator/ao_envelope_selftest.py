"""Selftest: assembly_orchestrator.custom.ao_envelope: what a set of named tasks asks of each joint at worst, as one
row for whoever sizes the drives. Host only, on the made-up two-joint cell (robot_mounts tool_scene_cases).

    PYTHONPATH=.:.. python3 -m assembly_orchestrator.ao_envelope_selftest
"""
import sys

from assembly_orchestrator.custom import ao_envelope as EN
from assembly_orchestrator.custom import ao_plan as PL
from assembly_orchestrator.custom import ao_tools as AT
from controlspace.custom import control_arm_scene as AS
from robot_mounts.custom import tool_scene as TS
from robot_mounts.custom import tool_scene_cases as C

ok = []


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print(('PASS ' if cond else 'FAIL ') + label + ('' if cond else '  -> %r' % (extra,)))


def bad(fn):
    try:
        fn()
    except ValueError as exc:
        return str(exc)
    return ''


ARGS = dict(dwell={}, settle_s=1.5, settled_rad=0.002, rest_s=0.05, stalled_rad_s=0.01)      # selftest choices, as ao_tools_selftest
mv = lambda name, where, after, s, prof='smooth': dict(name=name, device='arm', kind='move_to', after=after,
                                                       goal=dict(pose=C.POSE[where], seconds=s, profile=prof))


def hold_of(device, pose, kg):
    """The made-up cell's own rule (as ao_tools_selftest): a joint holds minus its load, the carried mass at its lever."""
    return {j: -(p['load'] - kg * C.G * p['lever']) for j, p in C.PHYS.items()}


BIG = {'arm': {j: 1e9 for j in C.PHYS}}             # selftest choice: a hold limit nothing reaches, so the screen only REPORTS what stands


def task(seed, steps):
    ts, _w, _d = C.cell(seed)
    ts.run(0.5)
    start = {j: ts.arm.loops[j].setpoint for j in ts.arm.joints}     # a move starts from where the SETPOINT stands, not from where the joint sags to
    S = AT.screen(lambda: PL.Orchestrator(steps, 'halt_all'), {'arm': TS.paper(ts)}, ARGS, standing=dict(hold_of=hold_of, limit=BIG))
    return dict(steps=steps, start_pose={'arm': start}, stands=S['stands']), S, start


# two named tasks: a quick short one and a slow long one (times are selftest choices)
QUICK = [mv('to rack', 'rack_g', [], 1.0), mv('to dock', 'dock', ['to rack'], 2.0)]
SLOW = [mv('to dock', 'dock', [], 4.0), dict(name='take nothing', device='arm', kind='wait', goal=dict(seconds=1.0), after=['to dock'])]
Tq, Sq, start = task(1, QUICK)
Ts, Ss, _ = task(2, SLOW)
E = EN.envelope({'quick': Tq, 'slow': Ts})
ja, jb = E['joints']['arm']['a'], E['joints']['arm']['b']
d_rack = {j: abs(C.POSE['rack_g'][j] - start[j]) for j in start}
d_dock = {j: abs(C.POSE['dock'][j] - C.POSE['rack_g'][j]) for j in start}
want_v = {j: max(1.5 * d_rack[j] / 1.0, 1.5 * d_dock[j] / 2.0, 1.5 * abs(C.POSE['dock'][j] - start[j]) / 4.0) for j in start}
want_a = {j: max(1.5 * d_rack[j] / 1.0 / 0.5, 1.5 * d_dock[j] / 2.0 / 1.0) for j in start}
holds = {j: max(abs(by['arm'][j]) for S_ in (Sq, Ss) for by in S_['stands'].values()) for j in start}
check('THE WORST CASE PER JOINT over two named tasks, as one row. Joint a: the setpoint asks at most %.3f rad/s (from %s), the '
      'most speeding-up is %.3f rad/s2 on average, that speed reached in %.2f s (from %s), %.3f rad/s2 at an instant, its longest '
      'move %.3f rad, and standing it holds at most %.2f N m (%s). Joint b: %.3f rad/s, %.3f rad/s2 in %.2f s, %.2f N m. Each is '
      'the largest over the tasks\' own moves and standstills, worked out here from the poses and times'
      % (ja['speed_rad_s'], ja['speed_from'], ja['mean_accel_rad_s2'], ja['reach_s'], ja['accel_from'], ja['peak_accel_rad_s2'],
         ja['travel_rad'], ja['hold_nm'], ja['hold_from'], jb['speed_rad_s'], jb['mean_accel_rad_s2'], jb['reach_s'], jb['hold_nm']),
      all(abs(E['joints']['arm'][j]['speed_rad_s'] - want_v[j]) < 1e-9 and abs(E['joints']['arm'][j]['mean_accel_rad_s2'] - want_a[j]) < 1e-9
          and abs(E['joints']['arm'][j]['hold_nm'] - holds[j]) < 1e-9 for j in start)
      and ja['speed_from'][0] in ('quick', 'slow') and not E['steps_in_speed'] and not E['not_stated'], (E, want_v, want_a, holds))

# the figures of the smooth profile are the arm scene's own, and are what a world would see of the setpoint
ts3, _w3, _d3 = C.cell(3)
ts3.run(0.5)
p0 = {j: ts3.arm.loops[j].setpoint for j in ts3.arm.joints}
ts3.move(C.POSE['dock'], 2.0, 'smooth')
seen, last, t_last = {j: 0.0 for j in p0}, {j: ts3.arm.loops[j].setpoint for j in p0}, ts3.arm.now()
acc, v_last = {j: 0.0 for j in p0}, {j: 0.0 for j in p0}
while ts3.arm.ramp is not None:
    ts3.step()
    dt = ts3.arm.now() - t_last
    for j in p0:
        v = (ts3.arm.loops[j].setpoint - last[j]) / dt
        seen[j], acc[j] = max(seen[j], abs(v)), max(acc[j], abs(v - v_last[j]) / dt)
        last[j], v_last[j] = ts3.arm.loops[j].setpoint, v
    t_last = ts3.arm.now()
R3, _u3 = EN.moves([mv('go', 'dock', [], 2.0)], {'arm': p0})
r3 = {r['joint']: r for r in R3}
check('the profile figures are the arm scene\'s own and match what its setpoint does in a world: a smooth 2 s move asks joint a '
      'for %.4f rad/s at most and %.3f rad/s2 at most on paper; stepping the scene, its setpoint was seen at %.4f rad/s and %.3f '
      'rad/s2 (joint b: %.4f against %.4f rad/s). The speed factors are ArmScene.PEAK (%s)'
      % (r3['a']['speed_rad_s'], r3['a']['peak_accel_rad_s2'], seen['a'], acc['a'], r3['b']['speed_rad_s'], seen['b'], AS.ArmScene.PEAK),
      EN.PEAK_SPEED == AS.ArmScene.PEAK and all(abs(seen[j] - r3[j]['speed_rad_s']) < 0.01 * r3[j]['speed_rad_s'] + 1e-6
                                                  and seen[j] <= r3[j]['speed_rad_s'] + 1e-9
                                                  and acc[j] <= r3[j]['peak_accel_rad_s2'] * 1.02 + 1e-6 for j in p0), (r3, seen, acc))

# what cannot be put in the row is named
RAMP = [mv('ramp', 'dock', [], 2.0, 'line')]
Tr, _Sr, _ = task(4, RAMP)
Er = EN.envelope({'ramp': Tr, 'no twin': dict(steps=QUICK, start_pose={'arm': start}, stands=None)})
LOOSE = [mv('one', 'dock', [], 2.0), mv('two', 'rack_g', [], 2.0)]              # nothing orders the two moves of one arm
El = EN.envelope({'loose': dict(steps=LOOSE, start_pose={'arm': start}, stands=None)})
check('what cannot be put in the row is NAMED, never 0: a move as a straight ramp asks its speed in no time, so it is listed (%s) '
      'and left out of the accelerations while its speed and travel count; a task with no standing check says its holds are not '
      'known ("%s"); a device whose own moves the plan does not order has no known start for each ("%s"). Refused: no task, a '
      'device with no start pose, a task that leaves a key out, an unknown profile'
      % (Er['steps_in_speed'], next((u for u in Er['not_stated'] if 'no twin' in u), '')[:70], (El['not_stated'][0] if El['not_stated'] else '')[:80]),
      Er['steps_in_speed'] == [('ramp', 'ramp')] and any("task 'no twin'" in u for u in Er['not_stated'])
      and El['joints']['arm']['a']['speed_rad_s'] is None and any('does not put' in u for u in El['not_stated'])
      and any('turns in no task' in u for u in El['not_stated'])
      and 'at least one task' in bad(lambda: EN.envelope({})) and 'at the start' in bad(lambda: EN.moves(QUICK, {}))
      and 'states no stands' in bad(lambda: EN.envelope({'x': dict(steps=QUICK, start_pose={'arm': start})}))
      and 'profile' in bad(lambda: EN.moves([mv('odd', 'dock', [], 2.0, 'bang')], {'arm': start})), (Er, El))


# ---- found by an independent review (2026-12-30): paths, kinds, holds and NaN
def stepped(poses, seconds):
    """A path stepped in the arm scene itself (poses[0] is where its setpoint stands): the setpoint's fastest speed and
    greatest change of speed per joint, as seen 1 ms step by 1 ms step, and the scene's own bound (ArmScene.speeds)."""
    ts, _w, _d = C.cell(3)
    ts.run(0.5)
    p = {j: ts.arm.loops[j].setpoint for j in ts.arm.joints}
    assert all(abs(p[j] - poses[0][j]) < 1e-12 for j in p), (p, poses[0])
    r = ts.arm.follow(poses, seconds, 'smooth')
    assert r == 'applied', r
    last, t_last = dict(p), ts.arm.now()
    fast, acc, v_last = {j: 0.0 for j in p}, {j: 0.0 for j in p}, {j: 0.0 for j in p}
    while ts.arm.ramp is not None:
        ts.step()
        dt = ts.arm.now() - t_last
        for j in p:
            v = (ts.arm.loops[j].setpoint - last[j]) / dt
            fast[j], acc[j] = max(fast[j], abs(v)), max(acc[j], abs(v - v_last[j]) / dt)
            last[j], v_last[j] = ts.arm.loops[j].setpoint, v
        t_last = ts.arm.now()
    return fast, acc, ts.arm.speeds(poses, seconds, 'smooth')[0]


pa = lambda name, poses, s=2.0: dict(name=name, device='arm', kind='path', goal=dict(poses=poses, seconds=s, profile='smooth'))
here = p0                                                          # the arm scene's setpoint after 0.5 s, as in the check above
midway = {j: 0.5 * (here[j] + C.POSE['dock'][j]) for j in here}    # half-way on the line to the dock: a path with no corner
WAYS = dict(one=[here, C.POSE['dock']], straight=[here, midway, C.POSE['dock']], back=[here, C.POSE['dock'], here])
SEEN = {k: stepped(w, 2.0) for k, w in WAYS.items()}               # selftest choice: 2 s for each path
PAPER = {k: {r['joint']: r for r in EN.moves([pa(k, w)], {'arm': here})[0]} for k, w in WAYS.items()}
EB = EN.envelope({'t': dict(steps=[pa('back', WAYS['back'])], start_pose={'arm': here}, stands=None)})
d_a = abs(C.POSE['dock']['a'] - here['a'])
check('a PATH is counted as the arm scene runs it: its first pose is where the arm stands, so [here, dock] is one stretch and '
      '[here, half-way, dock] two. In 2 s joint a is asked %.4f and %.4f rad/s on paper, ArmScene.speeds says %.4f and %.4f, and '
      'stepping the scene its setpoint was seen at %.4f and %.4f (before the review the paper said %.4f and %.4f: one stretch '
      'too many). Out and back [here, dock, here]: %.4f on paper, %.4f by ArmScene.speeds, %.4f seen. A path whose first pose is '
      'not where the arm stands by then is refused ("%s")'
      % (PAPER['one']['a']['speed_rad_s'], PAPER['straight']['a']['speed_rad_s'], SEEN['one'][2]['a'], SEEN['straight'][2]['a'],
         SEEN['one'][0]['a'], SEEN['straight'][0]['a'], 1.5 * d_a / 1.0, 1.5 * 0.5 * d_a / (2.0 / 3), PAPER['back']['a']['speed_rad_s'],
         SEEN['back'][2]['a'], SEEN['back'][0]['a'], bad(lambda: EN.moves([pa('wrong start', [C.POSE['dock'], here])], {'arm': here}))[:70]),
      all(abs(PAPER[k][j]['speed_rad_s'] - SEEN[k][2][j]) < 1e-9 and SEEN[k][0][j] <= PAPER[k][j]['speed_rad_s'] + 1e-9
          and abs(SEEN[k][0][j] - PAPER[k][j]['speed_rad_s']) < 0.01 * PAPER[k][j]['speed_rad_s'] + 1e-6 for k in WAYS for j in here)
      and 'does not start where' in bad(lambda: EN.moves([pa('wrong start', [C.POSE['dock'], here])], {'arm': here})), (PAPER, SEEN))
check('a path that TURNS BACK at a pose inside it has no finite speeding-up: the scene smooths the whole path, so out and back '
      '[here, dock, here] in 2 s reverses joint a\'s setpoint at once at the dock, at the path\'s fastest moment: seen %.0f rad/s2 '
      'in one step, where a smooth stretch on paper would say %.1f. Such a step is listed (%s), its rows carry why ("%s") and no '
      'acceleration; a path with no corner keeps its figures (half-way pose: %.3f rad/s2 on paper, %.3f seen)'
      % (SEEN['back'][1]['a'], 6.0 * d_a / 1.0 ** 2, EB['steps_in_speed'], PAPER['back']['a'].get('why_no_accel'),
         PAPER['straight']['a']['peak_accel_rad_s2'] or float('nan'), SEEN['straight'][1]['a']),
      EB['steps_in_speed'] == [('t', 'back')] and EB['joints']['arm']['a']['peak_accel_rad_s2'] is None
      and all(PAPER['back'][j]['peak_accel_rad_s2'] is None and PAPER['back'][j]['mean_accel_rad_s2'] is None and PAPER['back'][j]['reach_s'] is None
              and PAPER['back'][j].get('why_no_accel') == 'the path bends at one of its poses' for j in PAPER['back'])
      and SEEN['back'][1]['a'] > 10 * 6.0 * d_a / 1.0 ** 2
      and all(PAPER[k][j]['peak_accel_rad_s2'] is not None and SEEN[k][1][j] <= PAPER[k][j]['peak_accel_rad_s2'] * 1.02 + 1e-6
              for k in ('one', 'straight') for j in here), (PAPER['back'], EB, SEEN['back'][1]))

S0 = {'arm': dict(a=0.0, b=0.0)}                                   # selftest choice: a two-joint arm at rest at 0
mt = lambda n, a, after, s=1.0: dict(name=n, device='arm', kind='move_to', after=after, goal=dict(pose=dict(a=a, b=0.0), seconds=s, profile='smooth'))
LOOPMOVE = [mt('out', 1.0, []), dict(name='loop move', device='arm', goal=dict(a=2.0, b=0.0), after=['out']), mt('back', 0.0, ['loop move'])]
SELECT = [mt('out', 1.0, []), dict(name='pick', device='arm', kind='select', goal=dict(unit='u', loop='a'), after=['out']), mt('back', 0.0, ['pick'])]
Rm, Um = EN.moves(LOOPMOVE, S0)
Rs, Us = EN.moves(SELECT, S0)
Em = EN.envelope({'t': dict(steps=LOOPMOVE, start_pose=S0, stands=None)})
check('a step of a kind not known to leave the arm where it stands (ao_plan\'s default \'move\', or \'select\') is NAMED and the '
      'device\'s later moves are left out, never counted from a start that may be wrong: out to a=1, a loop move to a=2, back to 0 '
      'in 1 s gives rows only for %s (joint a %.2f rad/s; counted from a=1 the move back would say 1.50 against 3.00 from a=2) and '
      'says "%s"; the same for a select (%s)'
      % (sorted({r['step'] for r in Rm}), Em['joints']['arm']['a']['speed_rad_s'], (Um[0] if Um else '')[:90], sorted({r['step'] for r in Rs})),
      {r['step'] for r in Rm} == {'out'} and {r['step'] for r in Rs} == {'out'}
      and len(Um) == 1 and "step 'loop move' is of kind 'move'" in Um[0] and len(Us) == 1 and "step 'pick' is of kind 'select'" in Us[0]
      and any("kind 'move'" in u for u in Em['not_stated']) and abs(Em['joints']['arm']['a']['speed_rad_s'] - 1.5) < 1e-12, (Rm, Um, Rs, Us, Em))


def tried(fn):
    try:
        return fn()
    except Exception as exc:                                        # an error is what the review found: show it, do not stop here
        return '%s: %s' % (type(exc).__name__, exc)


E5a = tried(lambda: EN.envelope({'t': dict(steps=[mt('go', 1.0, [])], start_pose=S0, stands={'(at the start)': {'arm': None}, 'go': {'arm': dict(a=1.0, b=1.0)}})}))
E5b = tried(lambda: EN.envelope({'t': dict(steps=[mt('go', 1.0, [])], start_pose=S0, stands={'(at the start)': {'arm': dict(a=1.0, b=0.5)}, 'go': {'arm': dict(a=9.0)}})}))
ns = lambda E_: E_['not_stated'] if isinstance(E_, dict) else [E_]
check('what a device or a joint holds standing still and is NOT stated is named, never skipped: a device whose entry in `stands` is '
      'None (ao_tools.screen gives that where hold_of gives None) -> "%s"; a step whose dict leaves joint b out -> "%s" (joint b\'s '
      'figure %s N m is then the most of what IS stated)'
      % (next((u for u in ns(E5a) if 'joints of' in u or 'Error' in u), '')[:90], next((u for u in ns(E5b) if "step 'go'" in u or 'Error' in u), '')[:90],
         E5b['joints']['arm']['b']['hold_nm'] if isinstance(E5b, dict) else None),
      isinstance(E5a, dict) and any("step '(at the start)': what the joints of 'arm' hold is not stated" in u for u in E5a['not_stated'])
      and E5a['joints']['arm']['b']['hold_nm'] == 1.0
      and isinstance(E5b, dict) and any("step 'go': what joint 'b' of 'arm' holds is not stated" in u for u in E5b['not_stated'])
      and not any("joint 'a'" in u and 'holds' in u for u in E5b['not_stated']), (E5a, E5b))
NAN = float('nan')
nan_goal = bad(lambda: EN.moves([mt('nan', NAN, []), mt('real', 2.0, ['nan'], 0.5)], S0))
nan_start = bad(lambda: EN.moves([mt('real', 2.0, [], 0.5)], {'arm': dict(a=NAN, b=0.0)}))
nan_path = bad(lambda: EN.moves([pa('p', [dict(a=0.0, b=0.0), dict(a=float('inf'), b=0.0)])], S0))
check('a pose that is not a finite number is refused, never let into the maxima (before the review a NaN goal made joint a\'s speed '
      'NaN, and "NaN > limit" reads False): a NaN goal ("%s"), a NaN start pose ("%s"), an infinite pose in a path ("%s")'
      % (nan_goal[:60], nan_start[:60], nan_path[:60]),
      all('not a finite number' in m for m in (nan_goal, nan_start, nan_path)), (nan_goal, nan_start, nan_path))

# ---- a stated drive plan against the row, on paper
row = E['joints']['arm']
fit = lambda **over: EN.short_of(row, {j: dict(dict(speed_rad_s=row[j]['speed_rad_s'] * 2, hold_nm=row[j]['hold_nm'] * 2,     # selftest choice: twice
                                                    peak_nm=row[j]['peak_accel_rad_s2'] * 4.0 * 2, inertia_kg_m2=4.0), **over.get(j, {})) for j in row})
good = fit()
slow = fit(a=dict(speed_rad_s=row['a']['speed_rad_s'] * 0.9))
weak = fit(b=dict(hold_nm=row['b']['hold_nm'] * 0.9))
heavy = fit(a=dict(inertia_kg_m2=4.0 * 3))                       # three times the inertia behind the same peak
blank = fit(a=dict(inertia_kg_m2=None))
none_b = EN.short_of(row, {'a': dict(speed_rad_s=9.0, hold_nm=99.0, peak_nm=99.0, inertia_kg_m2=1.0)})
check('A STATED DRIVE PLAN AGAINST THE ROW, on paper, before any simulation (short_of): three lower bounds a joint, so "short" is '
      'certain and "not refuted" proves nothing. A plan with twice every figure asked: nothing short, both joints not refuted. A '
      'speed limit of 0.9 of what joint a is asked: "%s". A hold of 0.9 of what joint b stands at: "%s". Three times the inertia '
      'behind the same peak: "%s". A figure the plan does not state is named, never passed ("%s"), and so is a joint with no '
      'drive ("%s"). Refused: a drive row that leaves a figure out, a figure that is not a number'
      % (slow['short']['a'][0], weak['short']['b'][0], heavy['short']['a'][0], blank['not_stated'][0], none_b['not_stated'][0]),
      not good['short'] and good['not_refuted'] == ['a', 'b'] and list(slow['short']) == ['a'] and 'speed' in slow['short']['a'][0]
      and list(weak['short']) == ['b'] and 'hold' in weak['short']['b'][0] and list(heavy['short']) == ['a'] and 'own inertia' in heavy['short']['a'][0]
      and not blank['short'] and any('own inertia' in u for u in blank['not_stated']) and blank['not_refuted'] == ['a', 'b']
      and any("'b'" in u and 'no drive' in u for u in none_b['not_stated']) and none_b['not_refuted'] == ['a']
      and 'each of them' in bad(lambda: EN.short_of(row, {'a': dict(speed_rad_s=1.0), 'b': dict(speed_rad_s=1.0)}))
      and 'finite' in bad(lambda: fit(a=dict(peak_nm=float('nan')))), (good, slow, weak, heavy, blank, none_b))

# ---- how far a joint runs on after a halt at its fastest
ro = EN.run_on(row, {'a': dict(speed_rad_s=9.0, hold_nm=99.0, peak_nm=20.0, inertia_kg_m2=4.0),
                     'b': dict(speed_rad_s=9.0, hold_nm=99.0, peak_nm=20.0, inertia_kg_m2=None)})       # selftest figures
want_a = row['a']['speed_rad_s'] ** 2 * 4.0 / (2 * 20.0)
# the same by stepping: a pure inertia of 4 kg m2 turning at the row's speed, braked by a constant 20 N m
w_, q_, dt_ = row['a']['speed_rad_s'], 0.0, 1e-5
while w_ > 0:
    q_ += w_ * dt_
    w_ -= 20.0 / 4.0 * dt_
check('HOW FAR A JOINT RUNS ON AFTER A HALT at its fastest, at the least (run_on: speed^2 x the drive\'s inertia / (2 x peak)): joint a '
      'asked %.3f rad/s with 4 kg m2 behind a 20 N m peak runs on %.4f rad (a braked inertia stepped here: %.4f); a joint whose '
      'plan states no inertia has no figure and is named ("%s"), never 0. Refused: a peak of 0, a figure that is not a number'
      % (row['a']['speed_rad_s'], ro['run_on_rad']['a'], q_, ro['not_stated'][0]),
      abs(ro['run_on_rad']['a'] - want_a) < 1e-12 and abs(q_ - want_a) < 1e-3 * want_a + 1e-5 and 'b' not in ro['run_on_rad'] and "'b'" in ro['not_stated'][0]
      and 'peak above 0' in bad(lambda: EN.run_on(row, {'a': dict(speed_rad_s=1.0, hold_nm=1.0, peak_nm=0.0, inertia_kg_m2=1.0)}))
      and 'finite' in bad(lambda: EN.run_on(row, {'a': dict(speed_rad_s=1.0, hold_nm=1.0, peak_nm=float('nan'), inertia_kg_m2=1.0)})), (ro, want_a, q_))

# ---- a clearance check's stray against the run-on
ss = EN.stray_short({'a': want_a / 2.0, 'b': 0.04}, ro['run_on_rad'])                # selftest figures: half the run-on; the guard's 0.04
ss_ok = EN.stray_short({'a': want_a, 'b': 0.04}, ro['run_on_rad'])
check('A STRAY SMALLER THAN THE RUN-ON IS REFUTED (stray_short): joint a allowed %.4f rad of stray runs on %.4f rad after a halt, so '
      'it is named short; allowed exactly the run-on it is not refuted (never "approved": the run-on is a lower bound); joint b, with '
      'no run-on figure, is named not stated (%s), never passed. Refused: a stray that is not a number or below 0'
      % (want_a / 2.0, ss['short']['a']['run_on_rad'], ss['not_stated']),
      list(ss['short']) == ['a'] and ss['not_refuted'] == [] and ss['not_stated'] == ['b'] and not ss_ok['short'] and ss_ok['not_refuted'] == ['a']
      and 'finite' in bad(lambda: EN.stray_short({'a': float('nan')}, ro['run_on_rad']))
      and 'finite' in bad(lambda: EN.stray_short({'a': -0.1}, ro['run_on_rad']))
      and 'finite' in bad(lambda: EN.stray_short({'a': None}, ro['run_on_rad'])), (ss, ss_ok))

print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
