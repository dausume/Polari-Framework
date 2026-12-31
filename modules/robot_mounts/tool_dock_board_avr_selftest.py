"""Selftest: the DOCK board ON THE CHIP (rm-head-10). tool_spindle_board.build_dock's project for the ATmega328P, unedited,
built with avr-gcc and run on the simulated chip (polari-avr-twin) with NO HEAD DOCKED and nothing kept yet: what the
board itself answers then, compared with the firmware's model answer for answer and field for field.

Keeping a program in a slot and running it from there ON THE CHIP is controlspace's proof (control_vm_firmware_avr_selftest,
the kept library): this project's C is the same, only the compiled-in design (the rest design) differs.

Needs avr-gcc, simavr and polari-avr-twin (the board engines image; python there has no numpy). From the repo root:
    docker run --rm --memory 2g --memory-swap 2g --cpus 2 --network none -v "$PWD":/src:ro -w /src/modules \\
      prf-board-engines:trixie sh -c 'PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=.:.. python3 -m robot_mounts.tool_dock_board_avr_selftest'
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

from controlspace.custom import control_device as DV
from controlspace.custom import control_vm_cases as K
from controlspace.custom import control_vm_link as LK
from robot_mounts.custom import tool_spindle_board as SB

ok = []
F_CPU = K.KNOBS['f_cpu_hz']
MS = F_CPU // 1000
CFLAGS = ['-mmcu=atmega328p', '-Os', '-std=c99', '-Wall', '-Wextra', '-Werror', '-ffunction-sections', '-fdata-sections', '-Wl,--gc-sections']


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


J, FRICTION, W, PERIOD = 2e-4, 1e-3, 40.0, 0.005


def sd(name, speed, torque):
    return K.design(name, [('sp', 'setpoint', dict(lo=-speed, hi=speed, unit='rad/s'), []), ('y', 'measurement', dict(unit='rad/s'), []),
                           ('err', 'sum', dict(signs=[1, -1]), ['sp', 'y']),
                           ('pid', 'pid', dict(kp=2 * J * W - FRICTION, ki=J * W ** 2, kd=0.0, out_min=-torque, out_max=torque), ['err']),
                           ('out', 'output', dict(actuator='drive', unit='N m'), ['pid'])], PERIOD)


def head(n):
    return dict(name=n, engine_place='at-station', need_torque_nm='not stated', need_speed_rad_s='not stated')


# the dock of tool_dock_board_selftest: a rest design, a driver in slot 0, a nut runner in slot 1 (this selftest's choices)
B = SB.build_dock('dock', sd('rest', 0.0, 0.1), [dict(head=head('drv'), design=sd('spin-drv', 60.0, 0.8), slot=0),
                                                 dict(head=head('nut'), design=sd('spin-nut', 20.0, 0.4), slot=1)],
                  'atmega328p', K.PINS, K.KNOBS, K.CAPS,
                  dict(value_at_zero_code=-64.0, value_at_full_scale=64.0, source='selftest: -64 to +64 rad/s over the converter\'s range'),
                  dict(value_at_full_duty=1.0, source='selftest: full duty means 1 N m at the bit'), dict(K.LINK, loop_name='dock'), K.BAUD_OP, K.STORE)
P = B['project']
DEV = P['link']['device_id']
STILL_MV = 2500
CODE = STILL_MV * 1023 // 5000
RESET_MS, END_MS = 2000, 2600
EV = [(300, LK.part_frame(K.PSPEC, 1, dict(command_id=1, design='', design_rev=0, step='use-core'), DEV)),
      (450, DV.command_frame(K.SSPEC, 2, dict(command_id=2, enable=True), device_id=DEV)),
      (600, DV.command_frame(K.SSPEC, 3, dict(command_id=3, setpoint=20.0), device_id=DEV)),
      (900, LK.part_frame(K.PSPEC, 4, dict(command_id=4, design='', design_rev=0, step='select', slot=1), DEV)),
      (1200, LK.part_frame(K.PSPEC, 5, dict(command_id=5, design='', design_rev=0, step='slot', slot=0), DEV))]


def model():
    dev = LK.DeviceModel(K.KNOBS, K.CAPS, P['scale'], P['link'], store=P['store'], core=P['core'], code=CODE)
    rd, out = LK.Reader(device_id=DEV), []
    for ms in range(RESET_MS):
        for t, f in EV:
            if t == ms:
                dev.rx(f)
        dev.tick()
        out += rd.feed(dev.poll(CODE))
    return [v for k, v in out if k == 'state'], [v for k, v in out if k == 'answer'], dev


def chip(tmp):
    d = os.path.join(tmp, 'fw')
    os.makedirs(d)
    for n, t in P['files'].items():
        open(os.path.join(d, n), 'w').write(t)
    b = subprocess.run(['avr-gcc'] + CFLAGS + ['-o', 'fw.elf', 'ctl_app.c'], capture_output=True, text=True, timeout=300, cwd=d)
    if b.returncode:
        return dict(error='build: ' + b.stderr[-2000:])
    subprocess.run(['avr-objcopy', '-O', 'ihex', '-R', '.eeprom', 'fw.elf', 'fw.hex'], check=True, cwd=d, timeout=60)
    sz = subprocess.run(['avr-size', '-A', 'fw.elf'], capture_output=True, text=True, timeout=60, cwd=d).stdout
    sec = {m.group(1): int(m.group(2)) for m in re.finditer(r'^\.(text|data|bss)\s+(\d+)', sz, re.M)}
    argv = ['polari-avr-twin', '--hex', 'fw.hex', '--mcu', 'atmega328p', '--freq', str(F_CPU), '--free', '--seconds', '%g' % (END_MS / 1000.0),
            '--status-ms', '0', '--adc0-mv', str(STILL_MV), '--uart-out', 'uart.bin', '--uart-tx-log', 'tx.bin', '--sp-watch',
            '--reset-at', 'cycle=%d' % (RESET_MS * MS)]
    for i, (t, f) in enumerate(EV):
        open(os.path.join(d, 'f%d.bin' % i), 'wb').write(f)
        argv += ['--inject', 'f%d.bin@%d' % (i, t * MS)]
    r = subprocess.run(argv, capture_output=True, text=True, timeout=600, cwd=d)
    facts = {}
    for line in (r.stdout + r.stderr).splitlines():
        if line.startswith('{'):
            try:
                j = json.loads(line)
            except ValueError:
                continue
            facts[j.get('t')] = j
    if r.returncode or not os.path.exists(os.path.join(d, 'uart.bin')):
        return dict(error='twin: %s' % (r.stdout + r.stderr)[-1500:])
    rd = LK.Reader(device_id=DEV)
    frames = rd.feed(open(os.path.join(d, 'uart.bin'), 'rb').read())
    return dict(states=[v for k, v in frames if k == 'state'], answers=[v for k, v in frames if k == 'answer'],
                flash=sec.get('text', 0) + sec.get('data', 0), ram=sec.get('data', 0) + sec.get('bss', 0), scen=facts.get('scenario', {}))


have = shutil.which('avr-gcc') and shutil.which('simavr') and shutil.which('polari-avr-twin')
if not have:
    print('SKIPPED no avr-gcc / simavr / polari-avr-twin here: run this in the board engines image (see the top of this file)')
else:
    tmp = tempfile.mkdtemp(prefix='dock-avr-')
    try:
        C = chip(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if 'error' in C:
        check('the dock board builds and runs on the simulated chip', False, C['error'])
    else:
        mstates, manswers, mdev = model()
        FIELDS = ('design', 'enable', 'setpoint', 'measurement', 'error', 'output', 'saturated', 'status', 'last_command_id', 'last_command_result')
        AF = ('command_id', 'step', 'result', 'reason', 'slot')
        check('the dock board\'s project, unedited, builds for the ATmega328P with avr-gcc -Os -Wall -Wextra -Werror: %d bytes of '
              'flash of 32,768 and %d bytes of static RAM of 2,048' % (C['flash'], C['ram']),
              0 < C['flash'] < 32768 and 0 < C['ram'] < 2048, (C['flash'], C['ram']))
        ca = [tuple(a.get(f) for f in AF) for a in C['answers']]
        on = [s for s in C['states'] if s.get('enable')]
        last_on, m_last = (on[-1] if on else {}), mstates[-1]
        told = [s for s in on if s.get('last_command_id') == 3]
        check('on the chip with NO HEAD DOCKED and nothing kept: put on its rest design (%s) and enabled, a speed of 20 rad/s is '
              'refused BY THE BOARD (command 3: %s; the rest design\'s travel is 0) and its drive stays %.3f N m; running slot 1 is '
              'answered \'%s\' and slot 0 reads \'%s\': a head whose program was never kept cannot be started. The %d answers and '
              'the last report before the restart equal the model\'s'
              % (ca[0][2] if ca else None, told[0].get('last_command_result') if told else None, last_on.get('output', float('nan')),
                 ca[1][2] if len(ca) > 1 else None, ca[2][2] if len(ca) > 2 else None, len(ca)),
              ca == [tuple(a.get(f) for f in AF) for a in manswers] and [x[2] for x in ca] == ['ok', 'empty', 'empty']
              and bool(told) and told[0]['last_command_result'] == 'rejected-invalid' and all(s.get('output') == 0.0 and s.get('design') == 'rest' for s in on)
              and all(last_on.get(f) == m_last.get(f) for f in FIELDS) and mdev.app.duty == 0,
              (ca, [tuple(a.get(f) for f in AF) for a in manswers], {f: last_on.get(f) for f in FIELDS}, {f: m_last.get(f) for f in FIELDS}))
        k_on = max(i for i, s in enumerate(C['states']) if s.get('enable')) if on else -1
        after = C['states'][k_on + 1:]
        check('after a restart (the chip reset at %d ms with the loop on) the dock board is OFF: each of the %d reports it sends '
              'afterwards shows the loop not enabled and idle' % (RESET_MS, len(after)),
              len(after) >= 3 and all(s.get('enable') is False and s.get('status') == 'idle' and not s.get('output') for s in after), after[:2])


def main():
    print('%d/%d checks passed' % (sum(ok), len(ok)))
    return 0 if all(ok) and have else 1


if __name__ == '__main__':
    sys.exit(main())
