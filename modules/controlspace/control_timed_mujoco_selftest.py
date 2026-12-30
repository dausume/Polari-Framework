"""Selftest: the timed loop (cs-14) driving a joint of a MuJoCo world, with its delays taken from the kept timing
profile. Needs mujoco (a capped container).
From modules/:  PYTHONPATH=.:.. python3 -m controlspace.control_timed_mujoco_selftest"""
import os
import sys

import mujoco

from controlspace.custom import control_sim as CS
from controlspace.custom import control_timed as TD
from controlspace.custom import control_timing as TM
from controlspace.custom import control_vm_cases as C
from materialsScience.engines.mujoco_engine import World

ok = []


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


# the same 0.3 m arm and torque motor as control_mujoco_selftest
XML = """
<mujoco>
  <option timestep="0.002" gravity="0 0 -9.81"/>
  <worldbody>
    <body name="link" pos="0 0 0.5">
      <joint name="shoulder" type="hinge" axis="0 1 0" damping="0.5"/>
      <geom type="capsule" fromto="0 0 0 0.3 0 0" size="0.01" mass="0.1"/>
      <body name="payload" pos="0.3 0 0"><geom type="sphere" size="0.02" mass="0.5"/></body>
    </body>
  </worldbody>
  <actuator><motor name="shoulder_motor" joint="shoulder" ctrlrange="-5 5"/></actuator>
</mujoco>
"""
KEPT = TM.load_file(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'custom', 'timing_profiles', 'atmega328p-bench-loop.json'))
PID_STEP = 'pid, 16 fraction bits'
D1, D2, CORE = C.pid_loop('first', 20.0, 40.0, 2.0), C.pid_loop('second', 30.0, 60.0, 2.5), C.pid_loop('hold', 25.0, 50.0, 2.0)
HOLD = 9.81 * (0.1 * 0.15 + 0.5 * 0.3)       # the weight's moment about the joint with the arm level, by hand


def world():
    m = mujoco.MjModel.from_xml_string(XML)
    d = mujoco.MjData(m)
    mujoco.mj_forward(m, d)
    return World(m, d, {b: m.body(b).id for b in ('link', 'payload')}, [], {}, 50.0)


class Untimed:
    """The same loop with no delay at all: the reference controller stepped every period, its output applied at once."""

    def __init__(self, design):
        self.ctl, self.setpoint, self.next, self.output = CS.Controller(design), 0.0, 0.0, 0.0

    def advance(self, t, y):
        if t >= self.next - 1e-12:
            self.next += self.ctl.dt
            self.output = self.ctl.step({'sp': self.setpoint, 'y': y})['drive']
        return self.output


def run(w, lp, until, each=None):
    while w.d.time < until - 1e-12:
        y = float(w.d.qpos[0])
        u = lp.advance(float(w.d.time), y)
        r = w.set_ctrl({'shoulder_motor': u})
        if not r['ok']:
            raise ValueError(r['error'])
        if each:
            each(float(w.d.time), y, u)
        w.step()


def timed(seed):
    return TD.TimedLoop(KEPT, D1, CORE, 'sp', 'y', 'drive', (PID_STEP, 'interpreted'), (PID_STEP, 'compiled'), 10, seed, 5.0)


# ---- the delay, against the same loop without it
wt, wu, lt, lu = world(), world(), timed(11), Untimed(D1)
lt.command(setpoint=0.0, enable=True)
tt, tu = [], []
run(wt, lt, 3.0, lambda t, y, u: tt.append((t, y, u)))
run(wu, lu, 3.0, lambda t, y, u: tu.append((t, y, u)))
gap = max(abs(a[1] - b[1]) for a, b in zip(tt, tu))
lag = sorted({round((a - b) * 1e3, 3) for b, a in lt.applied})
check('in a MuJoCo world (time step 2 ms) the timed loop\'s output takes effect at the first step after its step time (0.31 to '
      '0.46 ms from the profile): every one of %d periods was applied %s ms after it began, where the loop without timing '
      'applies at once. Both hold the arm level against %.3f N m (timed %.4f rad off, untimed %.4f); the largest difference '
      'between the two arms on the way there was %.4f rad'
      % (len(lt.applied), lag, HOLD, tt[-1][1], tu[-1][1], gap),
      lag == [2.0] and len(lt.applied) >= 299 and abs(tt[-1][1]) < 1e-3 and abs(tu[-1][1]) < 1e-3 and abs(abs(tt[-1][2]) - HOLD) / HOLD < 0.01
      and 0 < gap < 0.05 and lt.overruns == 0, (lag, tt[-1], tu[-1], gap))

# ---- a swap through the core, in the world
plan = lt.swap(float(wt.d.time), D2, 'load', load_of='general')
sw = []
run(wt, lt, 3.5, lambda t, y, u: sw.append((t, lt.source, y, u)))
core = [x for x in sw if x[1] == TD.CORE]
run(wt, lt, 7.0)
check('a swap asked at 3 s in that world: the first program runs on until %.4f s, the core holds until %.4f s (%.1f ms), then '
      'the second program holds where the arm stood. THE ARM DOES NOT SAG: the weight is handed on at each change (the carry '
      'is %.3f N m against %.3f by hand), the drive stays between %.3f and %.3f N m throughout, the joint moves at most '
      '%.5f rad over the swap, and with nothing sent again it is level (%.5f rad off) under %r'
      % (plan[1][0], plan[3][0], (plan[3][0] - plan[1][0]) * 1e3, abs(lt.carry), HOLD, min(abs(x[3]) for x in sw), max(abs(x[3]) for x in sw),
         max(abs(x[2]) for x in sw), float(wt.d.qpos[0]), lt.design['name']),
      abs(core[0][0] - plan[1][0]) <= 0.002 + 1e-9 and abs(core[-1][0] - plan[3][0]) <= 0.004 + 1e-9 and max(abs(x[2]) for x in sw) < 1e-3
      and abs(abs(lt.carry) - HOLD) / HOLD < 0.01 and min(abs(x[3]) for x in sw) > 0.95 * HOLD and max(abs(x[3]) for x in sw) < 1.05 * HOLD
      and abs(float(wt.d.qpos[0])) < 1e-3 and lt.design['name'] == 'second' and lt.source == TD.PROGRAM, (plan, core[:1], core[-1:]))

# ---- many simulations, each with its own timing
def one(seed):
    w, lp = world(), timed(seed)
    lp.command(setpoint=0.0, enable=True)
    run(w, lp, 2.0)
    pl = lp.swap(float(w.d.time), D2, 'select')
    run(w, lp, 2.4)
    sag = float(w.d.qpos[0])
    lp.command(setpoint=0.2)
    run(w, lp, 6.0)
    return pl[3][0] - pl[0][0], sag, float(w.d.qpos[0]), [round(float(x), 12) for x in w.d.qpos]


runs = [one(s) for s in range(30)]
dur = [r[0] for r in runs]
check('thirty simulations of the same task (hold, swap out of the kept library, move to 0.2 rad), each with its own draw of '
      'the timing: the swap took from %.1f to %.1f ms, the arm was at most %.5f rad off level when it was over, and EVERY one '
      'ended at 0.2 rad (worst %.5f rad off): the task comes out the same in each. Seed 4 run again gives the same world to '
      'the last digit kept'
      % (min(dur) * 1e3, max(dur) * 1e3, max(abs(r[1]) for r in runs), max(abs(r[2] - 0.2) for r in runs)),
      len({round(x, 9) for x in dur}) >= 25 and max(dur) - min(dur) > 0.005 and all(abs(r[2] - 0.2) < 1e-3 for r in runs)
      and max(abs(r[1]) for r in runs) < 1e-3 and one(4)[3] == runs[4][3], (min(dur), max(dur)))

# ---- a restart, in the world
wr, lr = world(), timed(2)
lr.command(setpoint=0.0, enable=True)
run(wr, lr, 2.0)
up = lr.restart(float(wr.d.time))
rs = []
run(wr, lr, up + 1.5, lambda t, y, u: rs.append((t, lr.source, y, u)))
down = [x for x in rs if x[1] == TD.NONE]
first = next(x for x in rs if x[1] == TD.CORE)
check('a restart at 2 s: for %.1f ms (the profile\'s restart time) the motor is given nothing and the arm falls %.4f rad; the '
      'build then comes up holding on its core at the place it finds the arm (%.4f rad) and brings it back there (%.4f rad '
      '1.5 s on: nothing is carried over a restart, the core\'s integral takes the weight up)' % ((up - 2.0) * 1e3, abs(down[-1][2]), first[2], float(wr.d.qpos[0])),
      abs(len(down) * 0.002 - TM.seconds(KEPT, 'restart-hold')) <= 0.002 + 1e-9 and all(x[3] == 0.0 for x in down) and abs(first[2]) > 0.02
      and abs(lr.setpoint - first[2]) < 1e-12 and abs(float(wr.d.qpos[0]) - first[2]) < 5e-3 and lr.carry == 0.0 and lr.source == TD.CORE, (len(down), first))

print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
