"""Selftest of controlspace.custom.control_regions (cs-17): regions by formula, the scheduler, and a scheduled joint on an
arm scene. Pure Python: the "world" is two joints, and the first one's inertia grows as the second swings out (the
MuJoCo version, on a real arm model, is control_regions_mujoco_selftest).

    PYTHONPATH=.:.. python3 -m controlspace.control_regions_selftest
"""
import os
import sys

from controlspace.custom import control_arm_scene as AS
from controlspace.custom import control_regions as RG
from controlspace.custom import control_timed as TD
from controlspace.custom import control_timing as TM

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


def bad(fn):
    try:
        fn()
    except ValueError as e:
        return str(e)
    return ''


KEPT = TM.load_file(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'custom', 'timing_profiles', 'atmega328p-bench-loop.json'))
PID_STEP = 'pid, 16 fraction bits'
DT, OMEGA, LONG, SHORT = 0.001, 12.0, 0.005, 0.001
JLO, JHI, BA = 0.02, 0.47, 0.2          # joint a's inertia with joint b at its lower and upper end, and a's damping


def inertia_a(qb):
    return JLO + (JHI - JLO) * (qb + 0.5)


SET = dict(arm='two-joint (made up for this selftest)', payload_kg=0.0, torque_meaning='load torque about the joint axis',
           joints=[dict(name='a', lower_rad=-1.0, upper_rad=2.0, effort_nm=20.0, velocity_rad_s=None),
                   dict(name='b', lower_rad=-0.5, upper_rad=0.5, effort_nm=5.0, velocity_rad_s=None)],
           poses=[[0.0, 0.0]], torques=[[-2.0, 0.5]])

R = RG.regions(JLO, JHI, BA, OMEGA, LONG, 0.2)
# by hand: the widest region from 0.02 covers down to 0.02 / 1.2 and so up to (0.02 / 1.2 / 0.005 + 0.2) / 36 = 0.09815,
# its border 0.08179; the next from there reaches 0.321, the third passes 0.47: three regions, then borders in equal ratio
step = (JHI / JLO) ** (1 / 3)
check('regions by formula for an inertia of 0.02 to 0.47 at a 5 ms period, poles at -12 rad/s, 20 %% overlap: three is the '
      'fewest (by hand), with borders in equal ratio %.3f; each has the gains of its largest covered inertia and takes '
      'away no more than the whole speed in one period on its smallest (ratios %s). At 1 ms, with no overlap asked, one region '
      'covers it all (the whole-range controller); at '
      '20 ms no region has width and it is refused' % (step, ' / '.join('%.2f' % r['ratio'] for r in R)),
      len(R) == 3 and abs(R[0]['hi'] - JLO * step) < 1e-12 and abs(R[1]['hi'] - JLO * step ** 2) < 1e-12 and R[2]['hi'] == JHI
      and all(r['ratio'] <= 1.0 for r in R) and abs(R[0]['cover_hi'] - R[0]['hi'] * 1.2) < 1e-12
      and R[1]['gains'] == AS.gains(R[1]['hi'] * 1.2, BA, OMEGA) and len(RG.regions(JLO, JHI, BA, OMEGA, SHORT, 0.0)) == 1
      and 'no region has width' in bad(lambda: RG.regions(JLO, JHI, BA, OMEGA, 0.02, 0.2))
      and 'overlap' in bad(lambda: RG.regions(JLO, JHI, BA, OMEGA, LONG, None)), R)


def jd(j, tag, inertia, damping, period):
    sp = next(x for x in SET['joints'] if x['name'] == j)
    return AS.joint_design('%s-%s' % (j, tag), lower_rad=sp['lower_rad'], upper_rad=sp['upper_rad'], effort=sp['effort_nm'], period_s=period,
                           **{k: v for k, v in AS.gains(inertia, damping, OMEGA).items() if k != 'form'})


S = RG.Scheduler(R, {r['name']: object() for r in R}, lambda pose: inertia_a(pose['b']))
b12 = R[0]['hi']
check('the scheduler: a value is in the region its borders say; the running region is KEPT while the value is inside what its '
      'controller covers (20 % past the border), so an arm resting at a border does not swap back and forth; past that it '
      'changes; outside every region is None; regions that do not touch or a missing design are refused',
      S.home(0.03) == 'r1' and S.home(b12 * 1.01) == 'r2' and S.pick(b12 * 1.1, 'r1') == 'r1' and S.pick(b12 * 1.25, 'r1') == 'r2'
      and S.pick(b12 * 0.9, 'r2') == 'r2' and S.pick(b12 * 0.8, 'r2') == 'r1' and S.home(1.0) is None and S.pick(1.0, 'r3') is None
      and 'do not touch' in bad(lambda: RG.Scheduler([R[0], R[2]], {'r1': 1, 'r3': 1}, None))
      and 'one design for every region' in bad(lambda: RG.Scheduler(R, {'r1': 1}, None)))


class World:
    def __init__(self):
        self.t, self.k = 0.0, 0
        self.q, self.w, self.u = dict(a=0.0, b=-0.5), dict(a=0.0, b=0.0), dict(a=0.0, b=0.0)

    def step(self):
        ja = inertia_a(self.q['b'])
        self.w['a'] += DT * (self.u['a'] - 2.0 - BA * self.w['a']) / ja
        self.w['b'] += DT * (self.u['b'] + 0.5 - 0.5 * self.w['b']) / 0.05
        for j in 'ab':
            self.q[j] += DT * self.w[j]
        self.k += 1
        self.t = self.k * DT


def run(mode, seed=1):
    w = World()
    core = dict(a=jd('a', 'core', JHI, BA, SHORT), b=jd('b', 'core', 0.05, 0.5, 0.01))
    first = dict(core)
    sched = None
    if mode == 'long':
        first['a'] = jd('a', 'long', JHI, BA, LONG)
    if mode == 'regions':
        ds = {r['name']: jd('a', r['name'], r['cover_hi'], BA, LONG) for r in R}
        sched = RG.Scheduler(R, ds, lambda pose: inertia_a(pose['b']))
        first['a'] = ds['r1']
    loops = {j: TD.TimedLoop(KEPT, first[j], core[j], 'sp', 'y', 'drive', (PID_STEP, 'interpreted'), (PID_STEP, 'compiled'), 10, seed * 100 + i,
                             next(x for x in SET['joints'] if x['name'] == j)['effort_nm']) for i, j in enumerate('ab')}
    sc = AS.ArmScene(SET, loops, lambda: w.t, lambda j: w.q[j], lambda j, v: w.u.__setitem__(j, v), w.step)
    sc.enable()
    sc.command(dict(a=0.0, b=-0.5))
    sc.run(1.0)
    if sched:
        sc.schedule('a', sched)
    track, src = [], set()
    sc.move(dict(a=1.5, b=0.5), 2.0)
    sc.run(4.0, lambda s_: (track.append(abs(s_.loops['a'].setpoint - w.q['a'])), src.add(s_.loops['a'].source)))
    sc.move(dict(a=0.0, b=-0.5), 2.0)
    sc.run(7.0, lambda s_: (track.append(abs(s_.loops['a'].setpoint - w.q['a'])), src.add(s_.loops['a'].source)))
    return dict(track=max(track), end=abs(w.q['a']), speed=abs(w.w['a']), periods=loops['a'].periods, sources=src,
                log=sc.scheduled['a']['log'] if sched else [], sc=sc, sched=sched)


short, long_, reg = run('short'), run('long'), run('regions')
check('one joint, three ways, over a move out and back while its inertia goes from 0.02 to 0.47 and back. The whole-range '
      'controller at 1 ms follows within %.4f rad (%d periods). The same gains at 5 ms do NOT hold on the light end: off the '
      'line by %.3f rad and still moving at %.2f rad/s at the end. A controller per region at 5 ms follows within %.4f rad '
      'in %d periods, a fifth of the work, ending %.1e rad from the pose'
      % (short['track'], short['periods'], long_['track'], long_['speed'], reg['track'], reg['periods'], reg['end']),
      short['track'] < 0.05 and reg['track'] < 1.5 * short['track'] + 0.01 and reg['end'] < 1e-3 and reg['periods'] < short['periods'] / 4
      and (long_['track'] > 3 * reg['track'] or long_['speed'] > 0.1), (short['track'], long_['track'], long_['speed'], reg['track']))
names = [n for _t, n, _v in reg['log']]
check('the swaps: the regions were entered in order going out and coming back (%s), each swap through the core (the joint '
      'ran on both program and core), and each was asked when the commanded pose left what the running controller covers, '
      'not at the bare border (values %s)' % (' > '.join(names), ' / '.join('%.3f' % v for _t, _n, v in reg['log'][1:])),
      names == ['r1', 'r2', 'r3', 'r2', 'r1'] and reg['sources'] == {TD.PROGRAM, TD.CORE}
      and reg['log'][1][2] > R[0]['cover_hi'] and reg['log'][3][2] < R[2]['cover_lo'], reg['log'])
sc = reg['sc']
check('schedule refuses a joint that does not run the design of the region it is in, and a joint that is not the arm\'s; '
      'the same seed replays the same swaps to the microsecond',
      'does not run that region' in bad(lambda: short['sc'].schedule('a', reg['sched'])) and "no joint 'x'" in bad(lambda: sc.schedule('x', reg['sched']))
      and [round(t, 6) for t, _n, _v in run('regions')['log']] == [round(t, 6) for t, _n, _v in reg['log']])

nan = float('nan')
nsc = RG.Scheduler(R, {r['name']: object() for r in R}, lambda pose: pose)
last_on_light = AS.derivative_ratio(R[-1]['gains']['kd'], JLO, LONG)   # the last region's gains on the lightest inertia
mid2 = (R[1]['lo'] + R[1]['hi']) / 2


def says(fn, *a):
    try:
        return fn(*a)
    except Exception as e:                   # the old answer for None: a TypeError out of the comparison
        return type(e).__name__


nan_says = [says(nsc.home, nan), says(nsc.home, None), says(nsc.pick, nan, 'r1'), says(nsc.pick, nan, R[-1]['name']),
            says(nsc.pick, nan, None), says(nsc.pick, None, 'r2')]
check('a scheduled value that is not a number lies in no region: home and pick answer None for NaN and for None (%s), '
      'never the last region, whose gains on the lightest inertia would take away %.1f times the whole speed in one period; '
      'a number still finds its region (%.4f: %s) and below / above the range is still None'
      % (nan_says, last_on_light, mid2, nsc.home(mid2)),
      nan_says == [None] * 6 and last_on_light > 1.0 and nsc.home(mid2) == 'r2' and nsc.pick(R[0]['hi'] * 1.1, 'r1') == 'r1'
      and nsc.home(0.01) is None and nsc.home(0.5) is None, (nan_says, nsc.home(mid2)))

print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
