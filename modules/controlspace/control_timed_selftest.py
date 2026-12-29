"""Selftest of controlspace.custom.control_timed (cs-14): a simple loop that takes time the way its profiled
implementation does. Pure Python, with a one-joint arm integrated here (the MuJoCo version is
control_timed_mujoco_selftest).

    PYTHONPATH=.:.. python3 -m controlspace.control_timed_selftest
"""
import math
import os
import sys

from controlspace.custom import control_timed as TD
from controlspace.custom import control_timing as TM
from controlspace.custom import control_vm_cases as C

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
PID_STEP, EVERY_STEP = 'pid, 16 fraction bits', 'every, 16 fraction bits'
D1, D2, CORE = C.pid_loop('first', 20.0, 40.0, 2.0), C.pid_loop('second', 30.0, 60.0, 2.5), C.pid_loop('hold', 25.0, 0.0, 2.0)
DT = 0.0005                             # the world's step in this selftest: half a millisecond
J, B, MGL = 0.05, 0.5, 1.6              # a 0.3 m arm with a payload, about one joint: inertia, damping, weight moment


def loop(seed, profile=KEPT, design=D1, step=(PID_STEP, 'interpreted')):
    return TD.TimedLoop(profile, design, CORE, 'sp', 'y', 'drive', step, (PID_STEP, 'compiled'), 10, seed)


class Arm:
    def __init__(self):
        self.t, self.q, self.w, self.k = 0.0, 0.0, 0.0, 0

    def run(self, lp, until, on_step=None):
        while self.t < until - 1e-12:
            u = lp.advance(self.t, self.q)
            if on_step:
                on_step(self.t, u)
            self.w += DT * (u - B * self.w - MGL * math.cos(self.q)) / J
            self.q += DT * self.w
            self.k += 1
            self.t = self.k * DT


# ---- every period's output takes effect a step time later
lp, arm = loop(1), Arm()
lp.command(setpoint=0.0, enable=True)
arm.run(lp, 0.5)
lag = [round(a - b, 9) for b, a in lp.applied]
st = TM.find(KEPT, 'step', PID_STEP, 'interpreted')
drawn = lp.draws[('step', PID_STEP, 'interpreted')]
want = [math.ceil(d / DT - 1e-9) * DT for d in drawn]
check('every period\'s output takes effect one step time after the period began: %d periods in 0.5 s, the step times are this '
      'simulation\'s ten samples used in turn (shortest %.3f ms and longest %.3f ms both among them), each taking effect at '
      'the next step of the world (%.1f ms), so the delays seen are %s ms; an untimed loop would apply at once'
      % (len(lp.applied), min(drawn) * 1e3, max(drawn) * 1e3, DT * 1e3, sorted({round(x * 1e3, 3) for x in lag})),
      len(lp.applied) == 50 and min(drawn) == st['min_seconds'] and max(drawn) == st['max_seconds'] and len(drawn) == 10
      and all(abs(lag[i] - want[i % 10]) < 1e-9 for i in range(50)) and min(lag) >= DT - 1e-12 and lp.overruns == 0, (lag[:12], want))
arm.run(lp, 3.0)
check('and the loop still does its job with those delays: the arm is held level against its weight (%.4f rad off, output %.3f '
      'N m against %.1f N m of weight moment)' % (arm.q, lp.output, MGL),
      abs(arm.q) < 2e-3 and abs(lp.output - MGL) < 0.02, (arm.q, lp.output))

# ---- a swap through the core
plan = lp.swap(arm.t, D2, 'load', load_of='general')
t0 = arm.t
trace = []
arm.run(lp, t0 + 0.4, lambda t, u: trace.append((t, lp.source, lp.setpoint, arm.q)))
on_core = [x for x in trace if x[1] == TD.CORE]
uc, ld, up = (lp.draws[('use-core', '', '')][0], lp.draws[('load', 'general', '')][0], lp.draws[('use-program', '', '')][0])
check('a change of program with the loop on takes the profiled time: asked at %.3f s, the first program runs on for the '
      'use-core time (%.1f ms), then the CORE holds for the load and use-program times (%.1f + %.1f ms; %d steps of the world on '
      'the core, its setpoint the reading when it took over), then the second program starts from rest, holding. Largest '
      'movement of the joint over the swap: %.4f rad'
      % (t0, uc * 1e3, ld * 1e3, up * 1e3, len(on_core), max(abs(x[3]) for x in trace)),
      abs(plan[1][0] - (t0 + uc)) < 1e-12 and abs(plan[3][0] - (t0 + uc + ld + up)) < 1e-12
      and abs(on_core[0][0] - math.ceil((t0 + uc) / DT - 1e-9) * DT) < 1e-9 and abs(len(on_core) * DT - (ld + up)) <= DT + 1e-9
      and trace[0][1] == TD.PROGRAM and trace[-1][1] == TD.PROGRAM and lp.design['name'] == 'second' and not lp.swapping
      and len({x[2] for x in on_core}) == 1 and abs(on_core[0][2]) < 2e-3 and max(abs(x[3]) for x in trace) < 0.2
      and 'already under way' in bad(lambda: (lp.swap(arm.t, D1, 'select'), lp.swap(arm.t, D1, 'select'))), (plan, on_core[:2], len(on_core)))
arm.run(lp, arm.t + 3.0)
held_at = arm.q
ans = lp.command(setpoint=0.0)
arm.run(lp, arm.t + 3.0)
check('what a swap leaves behind, as on the real board: the new program HOLDS WHERE THE JOINT STOOD at the hand-over, and this '
      'core, being proportional, had let the arm sag under its weight: after the swap (and one more, out of the kept library) '
      'the arm rests %.4f rad off level under program %r. The setpoint is not restored by the board: the one who asked for the '
      'swap sends it again (%s), and the arm is level (%.4f rad off)' % (held_at, lp.design['name'], ans, arm.q),
      0.02 < abs(held_at) < 0.2 and lp.design['name'] == 'first' and lp.source == TD.PROGRAM
      and ans == 'applied' and abs(arm.q) < 2e-3, (held_at, arm.q, lp.log[-3:]))

# ---- re-randomized per simulation, replayable
def swap_run(seed):
    l_, a_ = loop(seed), Arm()
    l_.command(setpoint=0.0, enable=True)
    a_.run(l_, 2.0)
    pl = l_.swap(a_.t, D2, 'load', load_of='general')
    a_.run(l_, 2.5)                     # every swap is over by then (the longest the profile allows is under 0.2 s)
    sag = a_.q
    l_.command(setpoint=0.0)            # the one who asked sends the setpoint again
    a_.run(l_, 6.0)
    return pl[3][0] - pl[0][0], a_.q, l_, sag


runs = [swap_run(s) for s in range(40)]
tot = [r[0] for r in runs]
rng_lo = sum(TM.find(KEPT, a, d)['min_seconds'] for a, d in (('use-core', ''), ('load', 'general'), ('use-program', '')))
rng_hi = sum(TM.find(KEPT, a, d)['max_seconds'] for a, d in (('use-core', ''), ('load', 'general'), ('use-program', '')))
again = swap_run(7)
check('each simulation draws its own times: over 40 simulations (seeds 0..39) the same swap took from %.1f to %.1f ms (the '
      'profile allows %.1f to %.1f), %d different durations; the arm sagged between %.3f and %.3f rad under the core; and in EVERY '
      'one, the setpoint sent again, the arm ended level under the new program (worst %.4f rad '
      'off): the same answer whatever the timing. The same seed replays the same run exactly'
      % (min(tot) * 1e3, max(tot) * 1e3, rng_lo * 1e3, rng_hi * 1e3, len({round(x, 9) for x in tot}), min(abs(r[3]) for r in runs), max(abs(r[3]) for r in runs),
         max(abs(r[1]) for r in runs)),
      len({round(x, 9) for x in tot}) >= 35 and rng_lo - 1e-12 <= min(tot) and max(tot) <= rng_hi + 1e-12 and max(tot) - min(tot) > 0.01
      and all(abs(r[1]) < 2e-3 and r[2].design['name'] == 'second' and r[2].swapping is False for r in runs)
      and max(abs(r[3]) for r in runs) > min(abs(r[3]) for r in runs) > 0.01
      and again[0] == runs[7][0] and again[1] == runs[7][1] and again[2].applied == runs[7][2].applied, (min(tot), max(tot)))

# ---- a step that does not fit its period; compiled against interpreted
FAST = C.design('fast', [('sp', 'setpoint', dict(lo=-1.0, hi=1.0, unit='rad'), []), ('y', 'measurement', dict(unit='rad'), []),
                         ('err', 'sum', dict(signs=[1, -1]), ['sp', 'y']),
                         ('pid', 'pid', dict(kp=20.0, ki=40.0, kd=0.0, out_min=-5.0, out_max=5.0), ['err']),
                         ('out', 'output', dict(actuator='drive', unit='N m'), ['pid'])], period=0.0005)
li, lc = loop(3, design=FAST, step=(EVERY_STEP, 'interpreted')), loop(3, design=FAST, step=(EVERY_STEP, 'compiled'))
for l_ in (li, lc):
    a_ = Arm()
    l_.command(setpoint=0.0, enable=True)
    a_.run(l_, 0.2)
ei, ec = TM.find(KEPT, 'step', EVERY_STEP, 'interpreted'), TM.find(KEPT, 'step', EVERY_STEP, 'compiled')
check('compiled against interpreted, at a period the interpreter cannot keep: a 0.5 ms loop whose step is taken to cost like '
      'the every-block design. Interpreted (%.2f to %.2f ms a step) %d of %d periods overran and their outputs were not '
      'applied; compiled (%.2f to %.2f ms) none overran'
      % (ei['min_seconds'] * 1e3, ei['max_seconds'] * 1e3, li.overruns, li.periods, ec['min_seconds'] * 1e3, ec['max_seconds'] * 1e3),
      li.overruns == li.periods > 300 and li.applied == [] and lc.overruns == 0 and len(lc.applied) >= lc.periods - 2, (li.overruns, li.periods, lc.overruns))

# ---- a restart
lr, ar = loop(5), Arm()
lr.command(setpoint=0.0, enable=True)
ar.run(lr, 2.0)
up_at = lr.restart(ar.t)
tr = []
ar.run(lr, up_at + 0.3, lambda t, u: tr.append((t, lr.source, u, ar.q)))
down = [x for x in tr if x[1] == TD.NONE]
first_up = next(x for x in tr if x[1] == TD.CORE)
ar.run(lr, ar.t + 2.0)
OFF = dict(KEPT, implementation=dict(KEPT['implementation'], at_restart='off'))
lo_, ao = loop(5, profile=OFF), Arm()
lo_.command(setpoint=0.0, enable=True)
ao.run(lo_, 1.0)
lo_.restart(ao.t)
ao.run(lo_, ao.t + 0.5)
check('a restart: nothing is driven for the profile\'s restart time (%.1f ms: %d steps of the world with output 0, the arm '
      'sagging %.3f rad meanwhile), then this build comes up holding on its core WHERE THE ARM THEN IS (%.3f rad), and holds '
      'it there (%.3f rad two seconds on; the core is proportional and gives a little under the weight); a command during '
      'the restart is refused. A build that comes up off stays off (output %.1f, no controller)'
      % (TM.seconds(KEPT, 'restart-hold') * 1e3, len(down), abs(first_up[3]), first_up[3], ar.q, lo_.output),
      abs(len(down) * DT - TM.seconds(KEPT, 'restart-hold')) <= DT + 1e-9 and all(x[2] == 0.0 for x in down) and abs(first_up[3]) > 0.05
      and abs(lr.setpoint - first_up[3]) < 1e-12 and abs(ar.q - first_up[3]) < 0.08 and lr.source == TD.CORE and lr.enable
      and lo_.source == TD.NONE and lo_.output == 0.0 and lo_.command(enable=True) == 'rejected-invalid', (len(down), first_up, ar.q))

# ---- what is refused
NOSEL = dict(KEPT, timings=[t for t in KEPT['timings'] if t['action'] != 'select'])
check('refused, never guessed: a swap over the link with no stated load timing, a swap by a way the profile has no timing for '
      '(%r), a step timing the profile does not hold, a profile whose build does not say what it does at restart'
      % bad(lambda: loop(1, profile=NOSEL).swap(0.0, D2, 'select'))[-34:],
      'state load_of' in bad(lambda: loop(1).swap(0.0, D2, 'load')) and 'no timing for select' in bad(lambda: loop(1, profile=NOSEL).swap(0.0, D2, 'select'))
      and 'no timing for step nothing compiled' in bad(lambda: loop(1, step=('nothing', 'compiled')))
      and 'no timing for load unknown' in bad(lambda: loop(1).swap(0.0, D2, 'load', load_of='unknown'))
      and 'at_restart' in bad(lambda: loop(1, profile=dict(KEPT, implementation=dict(f_cpu_hz=1, tick_hz=1, baud=1)))))

print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
