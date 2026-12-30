"""Selftest: a control-space design, commanded by a state object, driving a MuJoCo joint through the two-world bridge
(cs-1 with ao-4c stage 1). Needs mujoco (a capped container).
From modules/:  PYTHONPATH=.:.. python3 -m controlspace.control_mujoco_selftest"""
import json
import math
import sys
from types import SimpleNamespace

import mujoco

from assembly_orchestrator.custom.ao_bridge import Bridge
from controlspace.custom import control_sim as CS
from controlspace.custom import control_state as ST
from materialsScience.engines.mujoco_engine import World

ok = []


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


# The same 0.3 m arm as ao_bridge_selftest, but driven by a TORQUE motor: the control-space design closes the loop.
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
lim = ST.setpoint_limits(design)
ctl = CS.Controller(design)
br = Bridge(make(), make(), steps_per_tick=5, tolerance=dict(position_m=0.002, ratio=0.15, force_floor=0.05))
check('one control period (0.01 s) is five physics steps (0.002 s)', abs(5 * br.real.m.opt.timestep - ctl.dt) < 1e-12)

state = ST.new_state('shoulder', 'shoulder-pos', 1, boot_session=1)
state = ST.apply_command(state, ST.command('shoulder', 1, setpoint=0.0, enable=True), lim)
check('the agent\'s control input is a state object, and the board answers it by number',
      ST.confirmed(state, 1, 1) is True)


def run(n, state):
    events, r = [], None
    for _ in range(n):
        y = br.real.readings()['drives']['shoulder_motor']['position']     # the measurement comes from REAL
        state, u = ST.loop_tick(state, ctl, y, 'sp', 'y', 'shoulder_motor')
        r = br.tick({'shoulder_motor': u})
        events += [(e['kind'], e['subject']) for e in r['events']]
    return state, r, events


state, r, ev = run(500, state)
hold = 9.81 * (0.1 * 0.15 + 0.5 * 0.3)
check('the design holds the arm level against gravity: position within 1 mrad of the setpoint',
      abs(state['measurement']) < 1e-3 and state['status'] == 'active', state)
check('its output settles at the holding torque g (0.1 x 0.15 + 0.5 x 0.3) = 1.618 N m, by hand (within 1 %)',
      abs(abs(state['output']) - hold) / hold < 0.01, state['output'])
check('twin and real got the same commands and agree: no event in 5 s', ev == [], sorted(set(ev))[:4])
state = ST.apply_command(state, ST.command('shoulder', 2, setpoint=0.4), lim)
state, r, ev = run(500, state)
check('a new setpoint by command 2: the arm moves to 0.4 rad, still no event', abs(state['measurement'] - 0.4) < 2e-3
      and ST.confirmed(state, 2, 1) is True and ev == [], (state['measurement'], sorted(set(ev))[:4]))
refused = ST.apply_command(state, ST.command('shoulder', 3, setpoint=2.0), lim)
check('a setpoint beyond the design\'s limit is refused at the board, and the arm stays commanded to 0.4',
      refused['last_command_result'] == 'rejected-invalid' and refused['setpoint'] == 0.4)

# the real payload is 40 % heavier than the twin's
br.fault_mass('payload', 1.4)
state, r, ev = run(600, state)
hold14 = 9.81 * math.cos(0.4) * (0.1 * 0.15 + 0.7 * 0.3)
check('with a 40 % heavier REAL payload the loop still holds 0.4 rad (the integral makes up the difference)',
      abs(state['measurement'] - 0.4) < 2e-3, state['measurement'])
check('and its output is now the heavier holding torque g cos(0.4) (0.1 x 0.15 + 0.7 x 0.3) = 2.033 N m (within 1 %)',
      abs(abs(state['output']) - hold14) / hold14 < 0.01, state['output'])
check('the twin, given the same torque but the lighter payload, no longer matches: events on the moved bodies',
      ('object_update', 'payload') in ev, sorted(set(ev)))
br.correct_mass('payload')
st_real = br.real.get_state()
br.twin.set_state(dict(st_real, k=br.twin.k))
state, r, ev = run(200, state)
check('once the twin takes the real mass and state, they agree again', ev == [], sorted(set(ev)))


def main():
    print('%d/%d checks passed' % (sum(ok), len(ok)))
    return 0 if all(ok) else 1


if __name__ == '__main__':
    sys.exit(main())
