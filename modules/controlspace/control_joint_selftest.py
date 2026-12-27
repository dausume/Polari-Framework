"""Selftest of a real drive joint in the control space (cs-10): the YHorizon YH-JM1 open joint actuator as a plant
and its cascade (current at 20 kHz under velocity and position at 4 kHz) as three layered designs at two rates.
Host only (numpy, scipy). From modules/:  PYTHONPATH=.:.. python3 -m controlspace.control_joint_selftest

Where the numbers come from: github.com/YHorizon-Robot/YHorizon-JM at commit f201eae4 (read 2026-12-27; firmware
GPL-3.0-only, hardware and documents CERN-OHL-S-2.0). Only published FIGURES are used here, each cited; no upstream
code or text is copied into this module.
"""
import json
import math
import sys
from types import SimpleNamespace

from controlspace import controlspace_seed as S
from controlspace.custom import control_analyses as A
from controlspace.custom import control_drive as DR
from polariNoCode.analysis_calls import call_analysis, is_read_only

ok = []


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


UP = 'YHorizon-JM f201eae4'
# ---- published figures (firmware/Boards/YH_JM/board_config.h, firmware/App/config.h, README.en.md)
R_PHASE = 6.02 * 0.5          # ohm: CFG_MOTOR_R_LL_OHM 6.02 line to line, phase = half (config.h CFG_MOTOR_R_OHM)
L_PHASE = 900e-6 * 0.5        # H:   CFG_MOTOR_L_LL_H 900e-6 line to line, phase = half (config.h CFG_MOTOR_L_H)
KT = 0.23                     # N m per A of peak q-axis current: CFG_MOTOR_KT_NM_A
GEAR = 8.0                    # CFG_GEAR_RATIO
I_MAX = 3.2                   # A: CFG_I_MAX_A, the command limit of the YH_JM board
V_MAX = 0.45 * 24.0           # V: CFG_V_LIMIT 0.45 of the bus, CFG_VBUS_NOMINAL_V 24
F_PWM, F_CTRL = 20000.0, 4000.0   # Hz: CFG_PWM_HZ (current loop), CFG_CTRL_HZ (velocity and position loops)
F_CURRENT = 350.0             # Hz: CFG_CUR_BW_HZ of YH_JM; README: Kp = L 2 pi f, Ki = R 2 pi f
RATED_SPEED = 36.0            # rad/s: CFG_MOTOR_RATED_RAD_S
BENCH_RISE_S = 0.92e-3        # README "Bench results": 10 %-90 % rise of a 0.28 A step at the 350 Hz setting, measured
# ---- NOT published as measurements: upstream's own TEST FIXTURE values (tests/current_calibration_test.c, TestPipelineDyn).
# The firmware identifies inertia and friction on each unit at commissioning (parameter record words 147, 148).
J_MOTOR = 0.00018             # kg m2 at the motor shaft (fixture)
B_MOTOR = 0.00012             # N m s/rad at the motor shaft (fixture)
# ---- THIS selftest's design choices for the outer loops (upstream: velocity gains default to 0 under the current
# loop and are tuned per unit). A common cascade rule: each loop a fraction of the one inside it.
F_VELOCITY, F_POSITION = 35.0, 7.0   # Hz

PAIRS = {}
for _n, _c, _r in S.CONTROLSPACE_SEED_PAIRS:
    PAIRS.setdefault(_n, []).extend(_r)
M = SimpleNamespace(objectTables={
    'ControlDesign': {}, 'ControlNode': {}, 'ControlPlant': {},
    'AnalysisDefinition': {r['name']: SimpleNamespace(**r) for r in PAIRS['AnalysisDefinition']},
    'GraphCompilerDefinition': {r['name']: SimpleNamespace(**r) for r in PAIRS['GraphCompilerDefinition']}})
run = lambda name, **p: call_analysis(M, name, p)


def design(name, period, nodes, **k):
    M.objectTables['ControlDesign'][name] = SimpleNamespace(name=name, period_s=period, revision=1, **k)
    for n, kind, params, inputs in nodes:
        M.objectTables['ControlNode']['%s:%s' % (name, n)] = SimpleNamespace(
            name=n, design_name=name, kind=kind, params_json=json.dumps(params), inputs_json=json.dumps(inputs))


SRC = ('%s: phase R and L, Kt, gear ratio from firmware/Boards/YH_JM/board_config.h; inertia and viscous friction are '
       'upstream TEST FIXTURE values (tests/current_calibration_test.c), not measurements of a unit' % UP)
JOINT = dict(phase_resistance_ohm=R_PHASE, phase_inductance_h=L_PHASE, torque_constant_nm_per_a=KT, gear_ratio=GEAR,
             inertia_kg_m2=J_MOTOR, inertia_side='motor', friction=B_MOTOR * GEAR ** 2)
p = run('controlspace-drive-plant', plant_name='yh-jm1', source=SRC, **JOINT)
f = p.get('facts', {})
check('a drive joint becomes a plant from the numbers a motor and gearbox are described by: three named states '
      '(current, velocity, position of the output shaft), the drive is the q-axis voltage. For the YH-JM1: electrical '
      'time constant %.3f ms, %.2f N m per A at the output, %.2f rad/s per volt, mechanical time constant %.1f ms'
      % (f.get('electrical_time_constant_s', 0) * 1e3, f.get('torque_per_amp_at_output_nm', 0),
         f.get('speed_per_volt_rad_s', 0), f.get('mechanical_time_constant_s', 0) * 1e3),
      p['ok'] and not is_read_only(A.drive_plant) and p['states'] == ['current', 'velocity', 'position']
      and abs(f['electrical_time_constant_s'] - L_PHASE / R_PHASE) < 1e-15 and abs(f['torque_per_amp_at_output_nm'] - 1.84) < 1e-12
      and abs(f['inertia_at_output_kg_m2'] - J_MOTOR * 64) < 1e-15 and 'NOT in this model' in M.objectTables['ControlPlant']['yh-jm1'].notes, p)
e = lambda **k: run('controlspace-drive-plant', **dict(dict(JOINT, plant_name='x', source=SRC), **k)).get('error', '')
check('nothing is assumed: friction left unstated, the shaft the inertia is at, a missing number, no source are each '
      'refused; friction may be the words "not modelled" and the plant row then says so',
      'state friction' in e(friction=None) and 'inertia_side' in e(inertia_side=None) and 'gear_ratio' in e(gear_ratio=None)
      and 'source' in e(source='') and run('controlspace-drive-plant', **dict(JOINT, plant_name='yh-jm1-nofric', source=SRC,
                                                                              friction='not modelled'))['ok']
      and 'viscous friction (not modelled)' in M.objectTables['ControlPlant']['yh-jm1-nofric'].notes,
      [e(friction=None), e(inertia_side=None), e(gear_ratio=None), e(source='')])

# ---- the three loops, as rows
pi = DR.current_pi(R_PHASE, L_PHASE, F_CURRENT)
design('jm1-current', 1 / F_PWM, [
    ('iref', 'setpoint', dict(lo=-I_MAX, hi=I_MAX, unit='A'), []), ('i', 'measurement', dict(unit='A'), []),
    ('ierr', 'sum', dict(signs=[1, -1]), ['iref', 'i']),
    ('ipi', 'pid', dict(kp=pi['kp'], ki=pi['ki'], kd=0.0, out_min=-V_MAX, out_max=V_MAX), ['ierr']),
    ('vq', 'output', dict(actuator='vq', unit='V'), ['ipi'])], frac_bits=16)
j_out, nkt = J_MOTOR * GEAR ** 2, GEAR * KT
wv, wp = 2 * math.pi * F_VELOCITY, 2 * math.pi * F_POSITION
design('jm1-velocity', 1 / F_CTRL, [
    ('vref', 'setpoint', dict(lo=-RATED_SPEED, hi=RATED_SPEED, unit='rad/s'), []), ('v', 'measurement', dict(unit='rad/s'), []),
    ('i', 'measurement', dict(unit='A'), []), ('verr', 'sum', dict(signs=[1, -1]), ['vref', 'v']),
    ('vpi', 'pid', dict(kp=j_out * wv / nkt, ki=j_out * wv / nkt * wv / 4.0, kd=0.0, out_min=-I_MAX, out_max=I_MAX), ['verr']),
    ('cur', 'component', dict(design='jm1-current', ports=['iref', 'i']), ['vpi', 'i']),
    ('vq', 'output', dict(actuator='vq', unit='V'), ['cur'])])
design('jm1-position', 1 / F_CTRL, [
    ('pref', 'setpoint', dict(lo=-3.0, hi=3.0, unit='rad'), []), ('p', 'measurement', dict(unit='rad'), []),
    ('v', 'measurement', dict(unit='rad/s'), []), ('i', 'measurement', dict(unit='A'), []),
    ('perr', 'sum', dict(signs=[1, -1]), ['pref', 'p']), ('pk', 'gain', dict(k=wp), ['perr']),
    ('vel', 'component', dict(design='jm1-velocity', ports=['vref', 'v', 'i']), ['pk', 'v', 'i']),
    ('vq', 'output', dict(actuator='vq', unit='V'), ['vel'])], frac_bits=16)

# ---- the innermost loop against the published bench figure
M.objectTables['ControlPlant']['jm1-winding'] = SimpleNamespace(
    name='jm1-winding', kind='state_space', source='%s: the phase winding alone (rotor not moving): L di/dt = v - R i' % UP,
    params_json=json.dumps(dict(a=[[-R_PHASE / L_PHASE]], b=[[1 / L_PHASE]], c=[[1.0]], time='continuous')),
    input_unit='V', output_unit='A')
c = run('controlspace-step-response', design_name='jm1-current', plant='jm1-winding', setpoint=0.28, t_end=0.01)
rise = c['metrics']['rise_s']
check('the current loop alone, with the PI the upstream rule gives (kp = L 2 pi f = %.4f V/A, ki = R 2 pi f = %.0f '
      'V/(A s) at 350 Hz), run at 20 kHz against the winding: a 0.28 A step rises in %.2f ms. Upstream MEASURED '
      '0.92 ms on a real unit at this setting: the model is within %.0f %% of the bench'
      % (pi['kp'], pi['ki'], rise * 1e3, 100 * abs(rise - BENCH_RISE_S) / BENCH_RISE_S),
      c['ok'] and abs(rise - BENCH_RISE_S) / BENCH_RISE_S < 0.25 and c['metrics']['overshoot'] < 0.1
      and c['fixed']['overflow'] is False, c.get('metrics') or c)

# ---- the whole cascade
L = run('controlspace-layers', design_name='jm1-position')
t = L['tree']
check('the cascade is three designs in three layers at two rates: position and velocity at 4 kHz (every 5th step), '
      'current at 20 kHz (every step); the stack steps at 50 microseconds',
      L['ok'] and L['depth'] == 2 and L['rates'] == [1, 5] and abs(L['period_s'] - 5e-5) < 1e-18
      and (t['every'], t['components'][0]['every'], t['components'][0]['components'][0]['every']) == (5, 5, 1), L)
MEAS = dict(v='velocity', i='current')
PROBES = ['vel/cur/iref', 'vel/cur/ipi', 'pk', 'vel/vpi']
s1 = run('controlspace-step-response', design_name='jm1-position', plant='yh-jm1', setpoint=0.5, t_end=0.6, measurements=MEAS,
         probes=PROBES, limits=dict(overshoot_max=0.05, steady_state_error_max=0.001, settling_s_max=0.4))
print('     %s' % (s1.get('metrics') or s1.get('error')))
pr = s1['probes']
check('a 0.5 rad step of the output shaft through all three layers against the three-state plant meets stated limits '
      '(rise %.1f ms, overshoot %.3f, settled in %.0f ms); the current asked for peaked at %.2f A (limit 3.2 A) and '
      'the voltage at %.2f V (limit 10.8 V): both limits come from the inner layers and hold under the outer ones'
      % (s1['metrics']['rise_s'] * 1e3, s1['metrics']['overshoot'], s1['metrics']['settling_s'] * 1e3,
         max(abs(pr['vel/cur/iref']['min']), pr['vel/cur/iref']['max']), max(abs(pr['vel/cur/ipi']['min']), pr['vel/cur/ipi']['max'])),
      s1['ok'] and s1['verdict'] == 'met' and pr['vel/cur/iref']['max'] <= I_MAX and pr['vel/cur/ipi']['max'] <= V_MAX + 1e-12,
      (s1['metrics'], s1['margins']))
check('the firmware\'s fixed point runs the same two-rate stack: at 16 fraction bits the shaft ends %.2f counts '
      '(%.1e rad) from the float reference, no overflow' % (s1['fixed']['final_difference_counts'],
                                                           s1['fixed']['final_difference_counts'] * 2.0 ** -16),
      s1['fixed'].get('overflow') is False and s1['fixed']['final_difference_counts'] * 2.0 ** -16 < 1e-3, s1['fixed'])
M.objectTables['ControlPlant']['yh-jm1-speed'] = SimpleNamespace(
    name='yh-jm1-speed', kind='state_space', source=SRC + '; the same joint, measured at its output SPEED',
    params_json=json.dumps(dict(a=DR.model(**JOINT)['a'], b=DR.model(**JOINT)['b'], c=[[0.0, 1.0, 0.0]], time='continuous',
                                states=DR.STATES)), input_unit='V', output_unit='rad/s')
v1 = run('controlspace-step-response', design_name='jm1-velocity', plant='yh-jm1-speed', setpoint=5.0, t_end=0.3, measurements=dict(i='current'))
check('each layer is still a design of its own: the velocity loop over the current loop, tried alone against the '
      'joint\'s speed (5 rad/s step: rise %.1f ms, steady error %.1e rad/s), is faster than the position loop above it'
      % (v1['metrics']['rise_s'] * 1e3, v1['metrics']['steady_state_error']),
      v1['ok'] and v1['metrics']['rise_s'] < s1['metrics']['rise_s'] and abs(v1['metrics']['steady_state_error']) < 0.05,
      v1.get('metrics') or v1)
q = run('controlspace-lqr', plant='yh-jm1', period_s=1 / F_CTRL, q=[0.0, 0.01, 100.0], r=0.01, setpoint=0.5, t_end=0.6)
check('the same plant row serves the optimal designs: LQR on the three states at 4 kHz gives three gains (V per A, '
      'per rad/s, per rad) and a stable loop (slowest pole %.4f); its model step peaks at %.1f V, far above the 10.8 V the bus gives: these weights would need a dearer drive (r) on this joint'
      % (q.get('slowest_pole', 9), q.get('response', {}).get('largest_drive', 0)),
      q['ok'] and len(q['K'][0]) == 3 and q['slowest_pole'] < 1 and q['state_names' if 'state_names' in q else 'states'] == DR.STATES, q)


# ================================================================ the joint behind its CAN bus
from controlspace.custom import control_can_motor as CAN
from controlspace.custom import control_sim as CS
from controlspace.custom import control_state as ST


def bad(fn):
    try:
        fn()
        return ''
    except ValueError as exc:
        return str(exc)


hx = lambda fr: '%03X %s' % (fr[0], fr[1].hex())
check('frames are built from SI values exactly as the specification lays them out (checked against bytes worked by '
      'hand): position 1.2345 rad at up to 10 rad/s to joint 5 is id 1C5, 12345 and 100 little-endian; -0.5 rad is '
      'FFFFEC78; a position-mode request and a 40 ms lease are management frames on id 205',
      hx(CAN.position_command(5, 1.2345, 10.0)) == '1C5 3930000064000000'
      and hx(CAN.position_command(5, -0.5, 36.0)) == '1C5 78ecffff68010000'
      and hx(CAN.set_mode(5, 1, 'position')) == '205 0601020000000000'
      and hx(CAN.set_command_timeout(5, 2, 40)) == '205 0b02280000000000'
      and hx(CAN.set_gains(5, 3, 'position', 43.98, 0.0, 0.0)) == '185 02032e1100000000',
      [hx(CAN.position_command(5, 1.2345, 10.0)), hx(CAN.position_command(5, -0.5, 36.0)), hx(CAN.set_mode(5, 1, 'position')),
       hx(CAN.set_command_timeout(5, 2, 40)), hx(CAN.set_gains(5, 3, 'position', 43.98, 0.0, 0.0))])
fb = CAN.parse((0x305, bytes.fromhex('78ecffff0c005901')), torque_exp=0)
stt = CAN.parse((0x385, bytes.fromhex('03800060090000c0')))
check('frames from a joint are read back into SI: feedback (-0.5 rad, 1.2 rad/s, 0.345 N m; the torque is not read at '
      'all unless the joint\'s torque exponent is stated), status (fault, command-timeout, 24.00 V, position mode, '
      'current inner loop)',
      abs(fb['position'] + 0.5) < 1e-12 and abs(fb['velocity'] - 1.2) < 1e-12 and abs(fb['torque'] - 0.345) < 1e-12
      and CAN.parse((0x305, bytes.fromhex('78ecffff0c005901')))['torque'] is None
      and abs(CAN.parse((0x305, bytes.fromhex('78ecffff0c005901')), torque_exp=-1)['torque'] - 0.0345) < 1e-12
      and stt['state'] == 'fault' and stt['faults'] == ['command-timeout'] and abs(stt['bus_voltage'] - 24.0) < 1e-9
      and stt['mode'] == 'position' and stt['inner_loop'] == 'current', (fb, stt))
check('what does not fit is refused, never sent clamped: joint id 0 and 64, a position beyond the 32-bit field, a '
      'speed limit of 0, a value that is not finite, a lease outside 10..1000 ms, a derivative gain in velocity mode; '
      'the lease for a 5 ms send period is 40 ms (8 periods, as the specification asks) and a 0.2 s period has none',
      'node id' in bad(lambda: CAN.position_command(0, 0.0, 1.0)) and 'node id' in bad(lambda: CAN.position_command(64, 0.0, 1.0))
      and 'does not fit' in bad(lambda: CAN.position_command(5, 3e5, 1.0)) and 'does not fit' in bad(lambda: CAN.position_command(5, 0.0, 0.0))
      and 'not a finite' in bad(lambda: CAN.position_command(5, float('nan'), 1.0))
      and 'lease' in bad(lambda: CAN.set_command_timeout(5, 1, 5)) and 'must be 0' in bad(lambda: CAN.set_gains(5, 1, 'velocity', 0.1, 0.1, 0.1))
      and CAN.lease_for(0.005) == 40 and 'at most 1000' in bad(lambda: CAN.lease_for(0.2)))

# ---- the gateway's link against a joint that answers the same frames and moves as the cascade above says
SEND = 0.005                                   # s: 200 Hz, the rate the specification's group sync runs at
make, _facts = A.plant_factory(M, 'yh-jm1')
joint = CAN.SimJoint(5, CS.design_specs(M, 'jm1-position'), make(), 'pref', 'p', 'vq', MEAS, ('vel/vpi', GEAR * KT), 24.0)
link = CAN.JointLink('shoulder', 5, SEND, RATED_SPEED, (-3.0, 3.0), boot_session=7, torque_exp=0, design='jm1-position', design_rev=1)
log = []


def bus(frames):
    for fr in frames:
        log.append(fr[0])
        for back in joint.send(fr):
            link.receive(back)


def run_for(seconds):
    for _ in range(int(round(seconds / SEND))):
        bus(link.tick())
        for back in joint.advance(SEND):
            link.receive(back)


bus(link.start())
run_for(0.05)
r0 = link.report()
check('the loop\'s control input is the same state object as on any board. Before it is enabled the link only asks '
      'for feedback: the joint is in position mode with a 40 ms lease, both acknowledged, its bridge is off and the '
      'position is known (%.4f rad)' % r0['measurement'],
      joint.mode == 'position' and abs(joint.lease_s - 0.040) < 1e-12 and [a_['result'] for a_ in link.acks] == ['ok', 'ok']
      and joint.bridge is False and r0['status'] == 'idle' and r0['enable'] is False and set(log[2:]) == {0x205}, (r0, link.acks))
link.command(ST.command('shoulder', 1, setpoint=0.5, enable=True))
run_for(1.0)
r1 = link.report()
check('a command by number (setpoint 0.5 rad, enable) is answered applied and confirmed for that board start; the '
      'link then sends the target every 5 ms and the joint, running the three-layer cascade against the three-state '
      'plant, reports %.4f rad after 1 s (the wire resolves 0.0001 rad), status active'
      % r1['measurement'], ST.confirmed(r1, 1, 7) is True and abs(r1['measurement'] - 0.5) <= 1.5e-4 and r1['status'] == 'active'
      and abs(r1['error']) <= 1.5e-4 and log.count(0x1C5) == 200, r1)
link.command(ST.command('shoulder', 2, setpoint=9.0))
r2 = link.report()
link.command(ST.command('shoulder', 3, enable=False))
n0 = len(log)
run_for(0.05)
r3 = link.report()
check('a setpoint outside the stated travel is answered rejected-invalid and nothing changes; enable off sends ONE '
      'DISABLE (acknowledged, bridge off, no fault) and then only feedback requests',
      r2['last_command_result'] == 'rejected-invalid' and r2['setpoint'] == 0.5 and r3['enable'] is False and r3['status'] == 'idle'
      and joint.bridge is False and joint.fault == 0 and link.acks[-1]['command'] == CAN.CMD_DISABLE
      and 0x1C5 not in log[n0:], (r2, r3))
link.command(ST.command('shoulder', 4, setpoint=0.2, enable=True))
run_for(0.1)
moving = joint.bridge
for back in joint.advance(0.1):                 # the gateway goes silent: no target for 100 ms
    link.receive(back)
r4 = link.report()
link.command(ST.command('shoulder', 5, enable=True))
r5 = link.report()
check('if the gateway goes silent the joint\'s lease runs out (40 ms): it opens its bridge, latches command-timeout '
      'and says so unasked; the loop\'s status becomes fault, enable goes off, and a new command is answered '
      'rejected-busy, never applied',
      moving is True and joint.bridge is False and link.faults == ['command-timeout'] and r4['status'] == 'fault'
      and r4['enable'] is False and r5['last_command_result'] == 'rejected-busy' and r5['enable'] is False, (r4, r5, link.faults))
bus(link.clear_fault())
link.command(ST.command('shoulder', 6, setpoint=0.2, enable=True))
run_for(1.0)
r6 = link.report()
check('after an explicit clear-fault the joint reports running, the loop takes commands again and reaches the new '
      'setpoint (%.4f rad)' % r6['measurement'],
      link.fault is False and ST.confirmed(r6, 6, 7) is True and abs(r6['measurement'] - 0.2) <= 1.5e-4 and r6['status'] == 'active', r6)
check('frames for another joint are not answered and not read',
      joint.send(CAN.position_command(6, 1.0, 5.0)) == [] and link.receive((0x306, bytes(8))) is None)


def main():
    print('%d/%d checks passed' % (sum(ok), len(ok)))
    return 0 if all(ok) else 1


if __name__ == '__main__':
    sys.exit(main())
