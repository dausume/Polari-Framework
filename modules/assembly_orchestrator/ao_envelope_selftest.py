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

print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
