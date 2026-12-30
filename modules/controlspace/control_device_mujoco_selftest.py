"""Selftest: the object path over two MuJoCo worlds (cs-3b). One simulated device in the simReal world and one in
the twin, the same design, the same command BYTES to both. Needs mujoco (a capped container).
From modules/:  PYTHONPATH=.:.. python3 -m controlspace.control_device_mujoco_selftest"""
import json
import math
import sys
from types import SimpleNamespace

import mujoco

from assembly_orchestrator.custom.ao_bridge import Bridge
from controlspace.custom import control_device as DV
from controlspace.custom import control_sim as CS
from controlspace.custom import control_state as ST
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


def make():
    m = mujoco.MjModel.from_xml_string(XML)
    d = mujoco.MjData(m)
    mujoco.mj_forward(m, d)
    return World(m, d, {b: m.body(b).id for b in ('link', 'payload')}, [], {}, 50.0)


def node(name, kind, params=None, inputs=()):
    return SimpleNamespace(name=name, design_name='shoulder-pos', kind=kind, params_json=json.dumps(params or {}),
                           inputs_json=json.dumps(list(inputs)))


M = SimpleNamespace(objectTables={
    'ControlDesign': {'shoulder-pos': SimpleNamespace(name='shoulder-pos', period_s=0.01)},
    'ControlNode': {n.name: n for n in [
        node('sp', 'setpoint', dict(lo=-1.0, hi=1.0, unit='rad')), node('y', 'measurement', dict(unit='rad')),
        node('err', 'sum', dict(signs=[1, -1]), ['sp', 'y']),
        node('pid', 'pid', dict(kp=20.0, ki=40.0, kd=2.0, out_min=-5.0, out_max=5.0), ['err']),
        node('out', 'output', dict(actuator='shoulder_motor', unit='N m'), ['pid'])]}})
design = CS.design_specs(M, 'shoulder-pos')
spec = DV.wire_spec()
mk = lambda boot: DV.SimDevice(design, 'shoulder', boot, 'sp', 'y', 'shoulder_motor', design_rev=1, spec=spec)
br = Bridge(make(), make(), steps_per_tick=5, tolerance=dict(position_m=0.002, ratio=0.15, force_floor=0.05))
sh = DV.Shuttle(br, mk(1), mk(1), 'shoulder_motor')


last = []                # the events of the last 200 TICKS of the latest run (after the transient)


def run(n):
    ev, r = [], None
    del last[:]
    for i in range(n):
        r = sh.tick()
        got = [(e['kind'], e['subject']) for e in r['events']]
        ev += got
        if i >= n - 200:
            last.extend(got)
    return r, ev


r, ev = run(20)
check('with no command both devices report idle and drive nothing; the arm falls the same in both worlds (no event)',
      r['report']['status'] == 'idle' and r['predicted']['status'] == 'idle' and r['report']['output'] == 0.0
      and ev == [], sorted(set(ev)))
down = sh.send(ST.command('shoulder', 1, setpoint=0.0, enable=True))
r, ev = run(600)
hold = 9.81 * (0.1 * 0.15 + 0.5 * 0.3)
check('ONE command frame (%d bytes) goes to both devices; both confirm it by number' % len(down),
      ST.confirmed(r['report'], 1, 1) is True and ST.confirmed(r['predicted'], 1, 1) is True)
check('the real device\'s report, read back from its bytes: level within 1 mrad, output the holding torque '
      'g (0.1 x 0.15 + 0.5 x 0.3) = 1.618 N m by hand (within 1 %)',
      abs(r['report']['measurement']) < 1e-3 and abs(abs(r['report']['output']) - hold) / hold < 0.01, r['report'])
check('the twin\'s device predicts the same report, field for field, and no event was raised',
      all(r['report'][f] == r['predicted'][f] for f in ST.FIELD_NAMES) and ev == [], sorted(set(ev)))
sh.send(ST.command('shoulder', 2, setpoint=0.4))
r, ev = run(600)
check('a new setpoint by command 2: both worlds move to 0.4 rad together, no event',
      abs(r['report']['measurement'] - 0.4) < 2e-3 and r['report']['last_command_id'] == 2 and ev == [],
      (r['report'], sorted(set(ev))))

# the real payload is 40 % heavier than the twin's
br.fault_mass('payload', 1.4)
r, ev = run(800)
h_real = 9.81 * math.cos(0.4) * (0.1 * 0.15 + 0.7 * 0.3)
h_twin = 9.81 * math.cos(0.4) * (0.1 * 0.15 + 0.5 * 0.3)
check('with a 40 % heavier REAL payload both loops still hold 0.4 rad: the shapes stay aligned',
      abs(r['report']['measurement'] - 0.4) < 2e-3 and abs(r['predicted']['measurement'] - 0.4) < 2e-3
      and ('object_update', 'payload') not in last, (r['report']['measurement'], sorted(set(last))))
check('what differs is the REPORT: the real device reports 2.033 N m (within 1 %), the twin predicted 1.491 N m',
      abs(abs(r['report']['output']) - h_real) / h_real < 0.01
      and abs(abs(r['predicted']['output']) - h_twin) / h_twin < 0.01,
      (r['report']['output'], r['predicted']['output']))
check('and that is the event: a force mismatch at the drive, found from the drive itself with no force sensor',
      ('force_mismatch', 'drive:shoulder_motor') in ev, sorted(set(ev)))
br.correct_mass('payload')
r, ev = run(800)
check('once the twin takes the real mass its device predicts the real report again (within 1 %) and the events stop',
      abs(r['report']['output'] - r['predicted']['output']) / h_real < 0.01 and last == [],
      (r['report']['output'], r['predicted']['output'], sorted(set(last))))

# a restart of the real device only
sh.real.restart(2)
r, ev = run(5)
check('the real device restarts: it reports a new start, idle; command 2 is "not known" there while the twin still '
      'holds it',
      r['report']['boot_session'] == 2 and r['report']['status'] == 'idle'
      and ST.confirmed(r['report'], 2, 1) is None and ST.confirmed(r['predicted'], 2, 1) is True, r['report'])
a = Bridge(make(), make(), steps_per_tick=5, tolerance=dict(position_m=0.002, ratio=0.15, force_floor=0.05))
b = Bridge(make(), make(), steps_per_tick=5, tolerance=dict(position_m=0.002, ratio=0.15, force_floor=0.05))
outs = []
for brx in (a, b):
    s = DV.Shuttle(brx, mk(1), mk(1), 'shoulder_motor')
    s.send(ST.command('shoulder', 1, setpoint=0.3, enable=True))
    brx.fault_mass('payload', 1.2)
    outs.append([(t['report']['output'], t['report']['measurement'], len(t['events']))
                 for t in (s.tick() for _ in range(300))])
check('the same scenario run twice gives the same reports and events, tick for tick', outs[0] == outs[1])

# ---- the same, with the FIRMWARE's model in both worlds (fixed point, a report every 5th period)
from controlspace.custom import control_fixed as FX
prog = FX.compile_design(design, 16)
fmk = lambda: DV.FixedDevice(prog, 'shoulder', 1, 5, design_rev=1, spec=spec)
fb = Bridge(make(), make(), steps_per_tick=5, tolerance=dict(position_m=0.002, ratio=0.15, force_floor=0.05))
fs = DV.Shuttle(fb, fmk(), fmk(), 'shoulder_motor')
fs.send(ST.command('shoulder', 1, setpoint=0.4, enable=True))


def frun(n):
    ev, r, tail = [], None, []
    for i in range(n):
        r = fs.tick()
        got = [(e['kind'], e['subject']) for e in r['events']]
        ev += got
        if i >= n - 200:
            tail += got
    return r, ev, tail


r, ev, tail = frun(800)
check('with the firmware\'s fixed-point model as the device in both worlds: the arm holds 0.4 rad within 2 mrad, the '
      'report (every 5th period) reads the hand-computed holding torque g cos(0.4) x 0.165 = 1.491 N m within 1 %, '
      'the twin predicts the same report field for field, no event',
      abs(r['report']['measurement'] - 0.4) < 2e-3 and abs(abs(r['report']['output']) - h_twin) / h_twin < 0.01
      and r['report'] == r['predicted'] and r['report']['seq'] % 5 == 0 and ev == [], (r['report'], sorted(set(ev))))
fb.fault_mass('payload', 1.4)
r, ev, tail = frun(800)
check('a 40 % heavier REAL payload: the fixed-point loops still hold position, the real report reads 2.033 N m '
      'against 1.491 predicted (each within 1 %), and the drive raises a force mismatch',
      abs(r['report']['measurement'] - 0.4) < 2e-3 and abs(abs(r['report']['output']) - h_real) / h_real < 0.01
      and abs(abs(r['predicted']['output']) - h_twin) / h_twin < 0.01
      and ('force_mismatch', 'drive:shoulder_motor') in tail, (r['report']['output'], r['predicted']['output'], sorted(set(tail))))


def main():
    print('%d/%d checks passed' % (sum(ok), len(ok)))
    return 0 if all(ok) else 1


if __name__ == '__main__':
    sys.exit(main())
