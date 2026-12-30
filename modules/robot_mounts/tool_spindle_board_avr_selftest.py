"""Selftest: the spindle board ON THE CHIP (rm-head-9). tool_spindle_board.build's project for the ATmega328P, unedited,
built with avr-gcc and run on the simulated chip (polari-avr-twin), with the speed signal held at standstill: a stalled
spindle. What the chip reports is compared with the firmware's model on states that no longer depend on in which
control period a frame landed (the output at rest near its limit; off after a restart).

Needs avr-gcc, simavr and polari-avr-twin (the board engines image; python there has no numpy, so nothing here may
need it). From the repo root, capped and with no network:
    docker run --rm --memory 2g --memory-swap 2g --cpus 2 --network none -v "$PWD":/src:ro -w /src/modules \\
      prf-board-engines:trixie sh -c 'PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=.:.. python3 -m robot_mounts.tool_spindle_board_avr_selftest'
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


# the spindle of tool_spindle_board_selftest, written with the cases' own helper (no module that needs numpy)
J, FRICTION, W, PERIOD = 2e-4, 1e-3, 40.0, 0.005
DESIGN = K.design('spin', [('sp', 'setpoint', dict(lo=-60.0, hi=60.0, unit='rad/s'), []), ('y', 'measurement', dict(unit='rad/s'), []),
                           ('err', 'sum', dict(signs=[1, -1]), ['sp', 'y']),
                           ('pid', 'pid', dict(kp=2 * J * W - FRICTION, ki=J * W ** 2, kd=0.0, out_min=-1.0, out_max=1.0), ['err']),
                           ('out', 'output', dict(actuator='drive', unit='N m'), ['pid'])], PERIOD)
HEAD = dict(name='drv', engine_place='at-station', need_torque_nm='not stated', need_speed_rad_s='not stated')
B = SB.build(HEAD, DESIGN, 'atmega328p', K.PINS, K.KNOBS, K.CAPS,
             dict(value_at_zero_code=-64.0, value_at_full_scale=64.0, source='selftest: -64 to +64 rad/s over the converter\'s range'),
             dict(value_at_full_duty=1.0, source='selftest: full duty means 1 N m at the bit'), dict(K.LINK, loop_name='spindle'), K.BAUD_OP, K.STORE)
P = B['project']
DEV = P['link']['device_id']
STILL_MV = 2500                 # the speed signal at standstill: mid-range
CODE = STILL_MV * 1023 // 5000   # what the twin's converter reads for it (controlspace's chip selftest holds this rule)
RESET_MS, END_MS = 2000, 2600
EV = [(300, LK.part_frame(K.PSPEC, 1, dict(command_id=1, design='', design_rev=0, step='use-core'), DEV)),
      (450, DV.command_frame(K.SSPEC, 2, dict(command_id=2, enable=True), device_id=DEV)),
      (600, DV.command_frame(K.SSPEC, 3, dict(command_id=3, setpoint=20.0), device_id=DEV))]


def model():
    dev = LK.DeviceModel(K.KNOBS, K.CAPS, P['scale'], P['link'], store=P['store'], core=P['core'], code=CODE)
    rd, out = LK.Reader(device_id=DEV), []
    for ms in range(RESET_MS):
        for t, f in EV:
            if t == ms:
                dev.rx(f)
        dev.tick()
        out += rd.feed(dev.poll(CODE))
    return [v for k, v in out if k == 'state'], dev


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
    tmp = tempfile.mkdtemp(prefix='spindle-avr-')
    try:
        C = chip(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if 'error' in C:
        check('the spindle board builds and runs on the simulated chip', False, C['error'])
    else:
        mstates, mdev = model()
        FIELDS = ('design', 'enable', 'setpoint', 'measurement', 'error', 'output', 'saturated', 'status', 'last_command_id', 'last_command_result')
        on = [s for s in C['states'] if s.get('enable')]
        last_on, m_last = (on[-1] if on else {}), mstates[-1]
        check('the spindle board\'s project, unedited, builds for the ATmega328P with avr-gcc -Os -Wall -Wextra -Werror: %d bytes of '
              'flash of 32,768 and %d bytes of static RAM of 2,048' % (C['flash'], C['ram']),
              0 < C['flash'] < 32768 and 0 < C['ram'] < 2048, (C['flash'], C['ram']))
        step = DESIGN['specs']['pid']['params']['ki'] * PERIOD * last_on.get('error', 0.0)     # what one period adds to the integral
        check('on the chip, put on its compiled controller (answered %s), enabled and told 20 rad/s with the speed signal at '
              'standstill (a stalled spindle; the converter reads code %d, %.3f rad/s): the loop winds up toward the design\'s '
              '1 N m limit and stops. Its last report before the restart equals the model\'s field for field: output %.4f N m, '
              'setpoint %.1f rad/s, command %d %s. The output rests %.4f N m BELOW the limit: this pid stops adding to its '
              'integral when the next addition (%.4f N m a period at this error) would pass the limit, so a stalled spindle '
              'gives up to one such addition less than the torque asked'
              % ([a.get('result') for a in C['answers']], CODE, last_on.get('measurement', float('nan')), last_on.get('output', float('nan')),
                 last_on.get('setpoint', float('nan')), last_on.get('last_command_id', -1), last_on.get('last_command_result'),
                 1.0 - last_on.get('output', float('nan')), step),
              [a.get('result') for a in C['answers']] == ['ok'] and bool(on) and all(last_on.get(f) == m_last.get(f) for f in FIELDS)
              and 0.0 <= 1.0 - last_on['output'] < step and last_on['output'] > 0.9
              and mdev.app.duty == round(last_on['output'] * K.KNOBS['pwm_top']),
              ({f: last_on.get(f) for f in FIELDS}, {f: m_last.get(f) for f in FIELDS}, mdev.app.duty))
        k_on = max(i for i, s in enumerate(C['states']) if s.get('enable')) if on else -1
        after = C['states'][k_on + 1:]
        check('after a restart (the chip reset at %d ms with the spindle\'s loop on and at its limit) the board is OFF: every one '
              'of the %d reports it sends afterwards shows the loop not enabled, idle, running no design. A spindle does not start '
              'turning because its board came back' % (RESET_MS, len(after)),
              len(after) >= 3 and all(s.get('enable') is False and s.get('status') == 'idle' and not s.get('design') and not s.get('output') for s in after), after[:2])


def main():
    print('%d/%d checks passed' % (sum(ok), len(ok)))
    return 0 if all(ok) and have else 1


if __name__ == '__main__':
    sys.exit(main())
