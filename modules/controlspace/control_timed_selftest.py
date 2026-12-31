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
D1, D2, CORE = C.pid_loop('first', 20.0, 40.0, 2.0), C.pid_loop('second', 30.0, 60.0, 2.5), C.pid_loop('hold', 25.0, 50.0, 2.0)
DT = 0.0005                             # the world's step in this selftest: half a millisecond
J, B, MGL = 0.05, 0.5, 1.6              # a 0.3 m arm with a payload, about one joint: inertia, damping, weight moment


def loop(seed, profile=KEPT, design=D1, step=(PID_STEP, 'interpreted')):
    return TD.TimedLoop(profile, design, CORE, 'sp', 'y', 'drive', step, (PID_STEP, 'compiled'), 10, seed, 5.0)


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
      'the core, its setpoint the reading when it took over), then the second program starts from rest, holding. THE ARM '
      'DOES NOT SAG: the weight the first program was holding is handed to the core and on to the second program (the '
      'carry), and the largest movement of the joint over the swap is %.5f rad'
      % (t0, uc * 1e3, ld * 1e3, up * 1e3, len(on_core), max(abs(x[3]) for x in trace)),
      abs(plan[1][0] - (t0 + uc)) < 1e-12 and abs(plan[3][0] - (t0 + uc + ld + up)) < 1e-12
      and abs(on_core[0][0] - math.ceil((t0 + uc) / DT - 1e-9) * DT) < 1e-9 and abs(len(on_core) * DT - (ld + up)) <= DT + 1e-9
      and trace[0][1] == TD.PROGRAM and trace[-1][1] == TD.PROGRAM and lp.design['name'] == 'second' and not lp.swapping
      and len({x[2] for x in on_core}) == 1 and abs(on_core[0][2]) < 2e-3 and max(abs(x[3]) for x in trace) < 1e-3
      and abs(lp.carry - MGL) < 0.02
      and 'already under way' in bad(lambda: (lp.swap(arm.t, D1, 'select'), lp.swap(arm.t, D1, 'select'))), (plan, on_core[:2], len(on_core)))
arm.run(lp, arm.t + 3.0)
held_at = arm.q
# the same two swaps with the carry taken away at each change of source: what the hand-over is worth
lz, az = loop(1), Arm()
lz._take_carry = lambda: setattr(lz, 'carry', 0.0)
lz.command(setpoint=0.0, enable=True)
az.run(lz, 3.0)
lz.swap(az.t, D2, 'load', load_of='general')
zt = []
az.run(lz, az.t + 0.4, lambda t, u: zt.append(az.q))
check('what a swap leaves behind: the new program holds where the joint stood at the hand-over, and since nothing sagged that '
      'is where it was: after the swap (and one more, out of the kept library) the arm rests %.5f rad off level under program '
      '%r, with no setpoint sent again. WITHOUT the carry (taken away here for the comparison) the same first swap moves '
      'the joint %.4f rad: every controller starting from rest lets go of the weight until its own integral has it again'
      % (held_at, lp.design['name'], max(abs(q) for q in zt)),
      abs(held_at) < 1e-3 and lp.design['name'] == 'first' and lp.source == TD.PROGRAM and max(abs(q) for q in zt) > 0.02, (held_at, max(abs(q) for q in zt), lp.log[-3:]))

# ---- re-randomized per simulation, replayable
def swap_run(seed):
    l_, a_ = loop(seed), Arm()
    l_.command(setpoint=0.0, enable=True)
    a_.run(l_, 2.0)
    pl = l_.swap(a_.t, D2, 'load', load_of='general')
    a_.run(l_, 2.5)                     # every swap is over by then (the longest the profile allows is under 0.2 s)
    sag = a_.q
    a_.run(l_, 6.0)
    return pl[3][0] - pl[0][0], a_.q, l_, sag


runs = [swap_run(s) for s in range(40)]
tot = [r[0] for r in runs]
rng_lo = sum(TM.find(KEPT, a, d)['min_seconds'] for a, d in (('use-core', ''), ('load', 'general'), ('use-program', '')))
rng_hi = sum(TM.find(KEPT, a, d)['max_seconds'] for a, d in (('use-core', ''), ('load', 'general'), ('use-program', '')))
again = swap_run(7)
check('each simulation draws its own times: over 40 simulations (seeds 0..39) the same swap took from %.1f to %.1f ms (the '
      'profile allows %.1f to %.1f), %d different durations; the arm was between %.5f and %.5f rad off level when the swap was '
      'over; and in EVERY one, with nothing sent again, the arm ended level under the new program (worst %.5f rad '
      'off): the same answer whatever the timing. The same seed replays the same run exactly'
      % (min(tot) * 1e3, max(tot) * 1e3, rng_lo * 1e3, rng_hi * 1e3, len({round(x, 9) for x in tot}), min(abs(r[3]) for r in runs), max(abs(r[3]) for r in runs),
         max(abs(r[1]) for r in runs)),
      len({round(x, 9) for x in tot}) >= 35 and rng_lo - 1e-12 <= min(tot) and max(tot) <= rng_hi + 1e-12 and max(tot) - min(tot) > 0.01
      and all(abs(r[1]) < 2e-3 and r[2].design['name'] == 'second' and r[2].swapping is False for r in runs)
      and max(abs(r[3]) for r in runs) < 1e-3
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
      'it there (%.3f rad two seconds on: the core\'s integral takes the weight up, nothing is carried over a restart); a command during '
      'the restart is refused. A build that comes up off stays off (output %.1f, no controller)'
      % (TM.seconds(KEPT, 'restart-drive') * 1e3, len(down), abs(first_up[3]), first_up[3], ar.q, lo_.output),
      abs(len(down) * DT - TM.seconds(KEPT, 'restart-drive')) <= DT + 1e-9 and all(x[2] == 0.0 for x in down) and abs(first_up[3]) > 0.0
      and abs(lr.setpoint - first_up[3]) < 1e-12 and abs(ar.q - first_up[3]) < 2e-3 and lr.carry == 0.0 and lr.source == TD.CORE and lr.enable
      and lo_.source == TD.NONE and lo_.output == 0.0 and lo_.command(enable=True) == 'rejected-invalid', (len(down), first_up, ar.q))

# ---- a loop turned off and on again (an independent review: its period bookkeeping was stale, so it ran every world step)
le = loop(6)
le.command(setpoint=0.0, enable=True)
te, ke = 0.0, 0


def run_e(until):
    global te, ke
    while te < until - 1e-12:
        le.advance(te, 0.01)
        ke += 1
        te = ke * DT


run_e(0.2)
le.command(enable=False)
run_e(1.2)                                      # selftest choice: off for a second
le.command(enable=True)
p0, a0 = le.periods, len(le.applied)
run_e(1.3)
lags = [a_ - b_ for b_, a_ in le.applied[a0:]]
want = round(0.1 / le.ctl.dt)
check('a loop turned OFF for a second and ON again runs at its own period: %d periods in the next 0.1 s (%d are due), and each '
      'output is applied %.2f to %.2f ms after its period began, as before it was turned off (the period that was under way '
      'when it was turned off is forgotten; before, the loop ran once every step of the world until it had "caught up")'
      % (le.periods - p0, want, min(lags) * 1e3, max(lags) * 1e3),
      abs((le.periods - p0) - want) <= 1 and min(lags) > 0 and max(lags) < le.ctl.dt, (le.periods - p0, lags[:3]))

# ---- what is refused
NOSEL = dict(KEPT, timings=[t for t in KEPT['timings'] if t['action'] != 'select'])
check('refused, never guessed: a swap over the link with no stated load timing, a swap by a way the profile has no timing for '
      '(%r), a step timing the profile does not hold, a profile whose build does not say what it does at restart'
      % bad(lambda: loop(1, profile=NOSEL).swap(0.0, D2, 'select'))[-34:],
      'state load_of' in bad(lambda: loop(1).swap(0.0, D2, 'load')) and 'no timing for select' in bad(lambda: loop(1, profile=NOSEL).swap(0.0, D2, 'select'))
      and 'no timing for step nothing compiled' in bad(lambda: loop(1, step=('nothing', 'compiled')))
      and 'no timing for load unknown' in bad(lambda: loop(1).swap(0.0, D2, 'load', load_of='unknown'))
      and 'state drive_full' in bad(lambda: TD.TimedLoop(KEPT, D1, CORE, 'sp', 'y', 'drive', (PID_STEP, 'interpreted'), (PID_STEP, 'compiled'), 10, 1, None))
      and 'at_restart' in bad(lambda: loop(1, profile=dict(KEPT, implementation=dict(f_cpu_hz=1, tick_hz=1, baud=1)))))


# ---- review 6, finding 6: a world step longer than the period, and a setpoint or load that is not a number
def stepped(dt, seconds=3.0):
    """The loop advanced by a world of step `dt` for `seconds`. -> (periods run, the error raised or '')."""
    lp_ = loop(61)
    lp_.command(enable=True, setpoint=0.5)
    k = 0
    try:
        while k * dt < seconds - 1e-12:
            lp_.advance(k * dt, 0.0)
            k += 1
    except ValueError as e:
        return lp_.periods, str(e)
    return lp_.periods, ''


PER6 = loop(61)._active().dt
ST6 = {dt: stepped(dt) for dt in (0.001, PER6, 0.015, 0.03)}        # selftest choice: shorter, equal, 1.5 and 3 times the period
check('a world that steps longer than the loop\'s period is refused, not run slow: the period is %g s; with world steps of 1 ms '
      'and of the period itself the loop runs %d and %d periods in 3 s (a board runs 300); with 15 and 30 ms steps it raises '
      '("%s") after %d and %d periods, instead of running about 200 and 100 and falling behind'
      % (PER6, ST6[0.001][0], ST6[PER6][0], ST6[0.015][1][:96], ST6[0.015][0], ST6[0.03][0]),
      abs(PER6 - 0.01) < 1e-12 and ST6[0.001] == (300, '') and ST6[PER6] == (300, '')
      and all('period of 0.01 s' in ST6[d][1] and ST6[d][0] < 10 for d in (0.015, 0.03)), ST6)     # < 10: within the first 0.1 s (selftest choice)

lp6 = loop(62)
lp6.command(enable=True, setpoint=0.0)
for k in range(30):
    lp6.advance(k * DT, 0.0)
ans6 = [lp6.command(setpoint=float('nan')), lp6.command(setpoint=float('inf')), lp6.command(setpoint=float('-inf')),
        lp6.command(enable=True, load=float('nan')), lp6.command(enable=True, load=float('inf'))]
outs6 = [lp6.advance((30 + k) * DT, 0.0) for k in range(200)]
check('a setpoint that is not a number (NaN, +inf, -inf) or a load that is not one (NaN, inf) is answered %s, the setpoint stays '
      '%r, and the loop, its joint at that setpoint, drives %r at the end of 0.1 s more (the old fault: NaN applied, the drive '
      'stuck at full scale)' % ('/'.join(ans6), lp6.setpoint, outs6[-1]),
      ans6 == ['rejected-invalid'] * 5 and lp6.setpoint == 0.0 and all(math.isfinite(u) for u in outs6) and abs(outs6[-1]) < 1e-6,
      (ans6, lp6.setpoint, outs6[-5:]))

# ---- a loop that is switched off and not advanced meanwhile (a spindle that is not running) has no period pending
def off_gap(clear):
    lp_ = loop(31)
    lp_.advance(0.0, 0.0)
    lp_.command(enable=True, setpoint=0.5)
    k = 0
    while k * 0.001 < 0.1:
        lp_.advance(k * 0.001, 0.0)
        k += 1
    lp_.command(enable=False)
    pending = lp_.next_period
    lp_.command(enable=True, setpoint=0.5)  # 2 s later, with no advance in between (selftest choice)
    if not clear:
        lp_.next_period = 0.1               # as it was before the fix: the period of the last run still pending
    elif pending is not None:
        return pending, 'a period was left pending by the off'
    try:
        lp_.advance(2.1, 0.0)
    except ValueError as exc:
        return None, str(exc)
    return lp_.next_period, ''


np_ok, err_ok = off_gap(True)
np_old, err_old = off_gap(False)
check('a loop switched off and not advanced while it is off (the tool scene does this with a spindle that is not running) has no '
      'period pending when it is started again: started 2 s later its first period begins at that moment (the next is due at %s s) '
      'and nothing is refused; with the period of its last run left pending, as it was, the same start is taken for a world that '
      'stepped past a period ("%s")' % (None if np_ok is None else '%.3f' % np_ok, err_old[:70]),
      err_ok == '' and np_ok is not None and abs(np_ok - (2.1 + 0.01)) < 1e-9 and 'stepped past a whole period' in err_old, (np_ok, err_ok, np_old, err_old))

print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
