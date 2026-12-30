"""Selftest of ao_bridge and the World control inputs (ao-4c stage 1). Needs mujoco (a capped container).
From modules/:  PYTHONPATH=.:.. python3 -m assembly_orchestrator.ao_bridge_selftest"""
import math
import sys

import mujoco
import numpy as np

from assembly_orchestrator.custom.ao_bridge import Bridge
from materialsScience.engines.mujoco_engine import World

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


# A 0.3 m arm on one hinge (about y), a position servo on it, a 0.5 kg payload fixed at its tip; and a free block
# resting on the floor. Gravity -9.81 along z.
XML = """
<mujoco>
  <option timestep="0.002" gravity="0 0 -9.81"/>
  <worldbody>
    <geom name="floor" type="plane" size="2 2 0.1"/>
    <body name="link" pos="0 0 0.5">
      <joint name="shoulder" type="hinge" axis="0 1 0" damping="0.5"/>
      <geom type="capsule" fromto="0 0 0 0.3 0 0" size="0.01" mass="0.1"/>
      <body name="payload" pos="0.3 0 0">
        <geom type="sphere" size="0.02" mass="0.5"/>
      </body>
    </body>
    <body name="block" pos="0.6 0 0.025">
      <freejoint/>
      <geom type="box" size="0.025 0.025 0.025" mass="0.2"/>
    </body>
  </worldbody>
  <actuator>
    <position name="shoulder_servo" joint="shoulder" kp="200" kv="20" ctrlrange="-1.5 1.5" forcerange="-20 20"/>
  </actuator>
  <sensor>
    <jointpos name="shoulder_pos" joint="shoulder"/>
  </sensor>
</mujoco>
"""


def make():
    m = mujoco.MjModel.from_xml_string(XML)
    d = mujoco.MjData(m)
    mujoco.mj_forward(m, d)
    ids = {b: m.body(b).id for b in ('link', 'payload', 'block')}
    return World(m, d, ids, ['block'], {}, 50.0)


w = make()
acts = w.actuators()
check('actuators: the servo, its joint and its control range', acts == {
    'shoulder_servo': dict(index=0, joint='shoulder', ctrl_range=[-1.5, 1.5])}, acts)
check('a command outside the range is refused and nothing is applied (never clipped silently)',
      w.set_ctrl({'shoulder_servo': 2.0})['ok'] is False and w.d.ctrl[0] == 0.0)
check('an unknown actuator and a non-finite value are refused',
      w.set_ctrl({'elbow': 0.1})['ok'] is False and w.set_ctrl({'shoulder_servo': float('nan')})['ok'] is False)
check('a valid command is held', w.set_ctrl({'shoulder_servo': 0.0})['ok'] and w.d.ctrl[0] == 0.0)
for _ in range(1500):
    w.step()
rd = w.readings()
# holding horizontal: torque about y from the link (0.1 kg at 0.15 m) and the payload (0.5 kg at 0.3 m)
hold = 9.81 * (0.1 * 0.15 + 0.5 * 0.3)
check('readings: holding the arm level takes g (0.1 x 0.15 + 0.5 x 0.3) = 1.618 N m, by hand (within 1 %)',
      abs(abs(rd['drives']['shoulder_servo']['force']) - hold) / hold < 0.01, rd['drives'])
check('readings carry joint position and velocity, and the named sensor agrees with the joint',
      abs(rd['drives']['shoulder_servo']['velocity']) < 1e-3
      and abs(rd['sensors']['shoulder_pos'][0] - rd['drives']['shoulder_servo']['position']) < 1e-12, rd)
st = w.get_state()
for _ in range(50):
    w.step()
a = w.sample()
check('set_state restores a world exactly: the same 50 steps give the same frame', w.set_state(st)['ok']
      and [w.step() for _ in range(50)] and w.sample() == a)
check('set_body_pose moves a free body; a jointed body is refused',
      w.set_body_pose('block', pos_m=[0.7, 0.1, 0.025])['ok']
      and np.allclose(w.sample()[3][:3], [0.7, 0.1, 0.025], atol=1e-9)
      and w.set_body_pose('payload', pos_m=[0, 0, 0])['ok'] is False)
check('scale_body_mass: 0.5 kg x 1.4 = 0.7 kg, the factor kept',
      abs(w.scale_body_mass('payload', 1.4)['mass_kg'] - 0.7) < 1e-12 and w.mass_scale == {'payload': 1.4})

# ---- the bridge: two worlds, one engine, lockstep
TOL = dict(position_m=0.002, ratio=0.15, force_floor=0.05)
br = Bridge(make(), make(), steps_per_tick=10, tolerance=TOL)
r = None
for _ in range(150):
    r = br.tick({'shoulder_servo': 0.0})
check('identical worlds under the same commands: 150 ticks, lockstep kept, not one event',
      r['ok'] and br.in_step() and all(not row['events'] for row in br.log) and r['tick'] == 150, r['events'])
check('the tick returns the REAL side\'s drive readings, and the paired space with both sides of every object',
      abs(abs(r['readings']['drives']['shoulder_servo']['force']) - hold) / hold < 0.01
      and set(r['space']['objects']) == {'link', 'payload', 'block', 'drive:shoulder_servo'})
av = br.agent_view()
check('the agent view is the twin: no real value in it', set(av['objects']) == {'link', 'payload', 'block',
                                                                                'drive:shoulder_servo'}
      and all('real' not in v for v in av['objects'].values()))
check('a command the real world refuses is applied to neither', br.tick({'shoulder_servo': 9.0})['ok'] is False
      and br.real.d.ctrl[0] == 0.0 and br.twin.d.ctrl[0] == 0.0 and br.tick_no == 150)

# fault 1: the block is moved 10 mm in reality
br.fault_move('block', [0.01, 0, 0])
r = br.tick()
ev = [(e['kind'], e['subject']) for e in r['events']]
check('a 10 mm move of the block in the real world: one object_update on the block, the twin untouched',
      ev == [('object_update', 'block')] and abs(br.twin.sample()[3][0] - 0.6) < 1e-6, ev)
br.correct_body('block')
r = br.tick()
check('after correcting the twin for the block: no event', r['events'] == [], r['events'])

# fault 2: the payload is 40 % heavier in reality
br.fault_mass('payload', 1.4)
evs = []
for _ in range(100):
    r = br.tick()
    evs += [(e['kind'], e['subject']) for e in r['events']]
m_real = abs(r['readings']['drives']['shoulder_servo']['force'])
hold14 = 9.81 * (0.1 * 0.15 + 0.7 * 0.3)
check('a 40 % heavier payload: the real drive now reads g (0.1 x 0.15 + 0.7 x 0.3) = 2.207 N m (within 2 %), '
      'against 1.618 predicted', abs(m_real - hold14) / hold14 < 0.02, m_real)
check('that is a force_mismatch on the drive (36 % over the 15 % tolerance)',
      ('force_mismatch', 'drive:shoulder_servo') in evs, sorted(set(evs)))
check('a fault changes the real world only: the twin still holds the 0.5 kg payload',
      abs(br.twin.m.body_mass[br.twin.ids['payload']] - 0.5) < 1e-12
      and abs(br.real.m.body_mass[br.real.ids['payload']] - 0.7) < 1e-12)
br.correct_mass('payload')
for _ in range(150):
    r = br.tick()
check('after the twin takes the real mass and both settle: no event', r['events'] == [], r['events'])
check('every fault is logged with its tick', [(f['kind'], f['subject'], f['tick']) for f in br.faults] == [
    ('move_object', 'block', 150), ('scale_load', 'payload', 152)], br.faults)

# a small fault stays under the tolerance
br2 = Bridge(make(), make(), 10, TOL)
for _ in range(150):
    br2.tick({'shoulder_servo': 0.0})
br2.fault_move('block', [0.001, 0, 0])
check('a 1 mm move is under the 2 mm tolerance: no event (the error an agent tolerates)', br2.tick()['events'] == [])
br2.fault_mass('payload', 1.05)
last = None
for _ in range(100):
    last = br2.tick()
check('a 5 % heavier payload stays under the 15 % load tolerance: no event', last['events'] == [], last['events'])


# determinism: the same run twice gives the same log
def run():
    b = Bridge(make(), make(), 10, TOL)
    for i in range(120):
        if i == 40:
            b.fault_move('block', [0.01, 0, 0])
        if i == 60:
            b.fault_mass('payload', 1.4)
        b.tick({'shoulder_servo': 0.3 * math.sin(i / 20.0)})
    return b.log, b.real.sample(), b.twin.sample()


check('the same scenario run twice gives the same event log and the same final frames (reproducible)', run() == run())
log, _, _ = run()
check('in that run the block event starts at the fault\'s tick (41), and a load event follows the mass fault',
      min(r_['tick'] for r_ in log if any(e['subject'] == 'block' for e in r_['events'])) == 41
      and any(e['kind'] == 'force_mismatch' for r_ in log if r_['tick'] > 60 for e in r_['events']), [
          (r_['tick'], [e['subject'] for e in r_['events']]) for r_ in log if r_['events']][:6])
no_tol = Bridge(make(), make(), 10)
no_tol.fault_move('block', [0.01, 0, 0])
check('with no tolerance given, a difference is unjudged, never silently equal or an event',
      no_tol.tick()['events'] == [] and any('block' in u for u in no_tol.tick()['unjudged']))

print('%d/%d' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
