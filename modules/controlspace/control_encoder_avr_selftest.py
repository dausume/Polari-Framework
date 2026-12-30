"""Selftest: the loop firmware with an ENCODER as its sensor ON THE CHIP (cs-18). control_vm_firmware.project(encoder=...)
for the ATmega328P, unedited, built with avr-gcc and run on the simulated chip (polari-avr-twin).

What the twin can and cannot show: it has no encoder to put on the pins, only a level on the data pin. So the chip is
run with the data line DEAD, low and high, which is the case the reading must catch: what it then reports is compared
with the firmware's model field for field. Frames that carry an angle are proven on the host, where the same
ctl_sense_enc.h is held to the model bit for bit against a stand-in that plays an encoder (control_encoder_selftest).

Needs avr-gcc, simavr and polari-avr-twin (the board engines image; python there has no numpy). From the repo root:
    docker run --rm --memory 2g --memory-swap 2g --cpus 2 --network none -v "$PWD":/src:ro -w /src/modules \\
      prf-board-engines:trixie sh -c 'PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=.:.. python3 -m controlspace.control_encoder_avr_selftest'
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

from controlspace.custom import control_encoder as EN
from controlspace.custom import control_vm_cases as K
from controlspace.custom import control_vm_firmware as FW
from controlspace.custom import control_vm_link as LK

ok = []
F_CPU = K.KNOBS['f_cpu_hz']
MS = F_CPU // 1000
CFLAGS = ['-mmcu=atmega328p', '-Os', '-std=c99', '-Wall', '-Wextra', '-Werror', '-ffunction-sections', '-fdata-sections', '-Wl,--gc-sections']


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


PINS = dict(tick='TIMER2', uart='USART0', cpu='CPU', store='EEPROM', drive_pin='PD6', dir_pin='PD7', enc_cs_pin='PD3', enc_clk_pin='PD4', enc_data_pin='PD2')
KNOBS = {k: v for k, v in K.KNOBS.items() if not k.startswith('adc_')}
SPEED = K.design('spin', [('sp', 'setpoint', dict(lo=-60.0, hi=60.0, unit='rad/s'), []), ('y', 'measurement', dict(unit='rad/s'), []),
                          ('err', 'sum', dict(signs=[1, -1]), ['sp', 'y']),
                          ('pid', 'pid', dict(kp=0.015, ki=0.32, kd=0.0, out_min=-1.0, out_max=1.0), ['err']),
                          ('out', 'output', dict(actuator='drive', unit='N m'), ['pid'])], 0.005)
END_MS = 1500
EV = [(300, LK.part_frame(K.PSPEC, 1, dict(command_id=1, design='', design_rev=0, step='use-core'), K.DEV_ID)),
      (450, K.DV.command_frame(K.SSPEC, 2, dict(command_id=2, enable=True), device_id=K.DEV_ID)),
      (600, K.DV.command_frame(K.SSPEC, 3, dict(command_id=3, setpoint=20.0), device_id=K.DEV_ID))]
FIELDS = ('design', 'enable', 'setpoint', 'measurement', 'error', 'output', 'saturated', 'status', 'last_command_id', 'last_command_result')


def project(name, mask):
    bind = dict(name=name, measure='speed', turns_per_output_turn=(1, 1), direction=1, status_bad_mask=mask, bad_frames_max=3,
                dead_window=64, zero_count=0, source='selftest: the encoder on the controlled shaft itself')
    return FW.project('atmega328p', PINS, KNOBS, K.CAPS, None, K.DRIVE, link=K.LINK, baud_op=K.BAUD_OP, store=K.STORE,
                      core=dict(design=SPEED, at_restart='off'), encoder=bind)


def model(P, word):
    dev = LK.DeviceModel(KNOBS, K.CAPS, P['scale'], P['link'], store=P['store'], core=P['core'], encoder=P['encoder'])
    rd, out = LK.Reader(device_id=K.DEV_ID), []
    for ms in range(END_MS):
        for t, f in EV:
            if t == ms:
                dev.rx(f)
        dev.tick()
        out += rd.feed(dev.poll(word))
    return [v for k, v in out if k == 'state'], [v for k, v in out if k == 'answer'], dev


def chip(tmp, tag, P, level):
    d = os.path.join(tmp, tag)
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
            '--status-ms', '0', '--uart-out', 'uart.bin']
    if level:
        argv += ['--pin-at', 'cycle=1,pin=%s,level=1' % PINS['enc_data_pin']]
    for i, (t, f) in enumerate(EV):
        open(os.path.join(d, 'f%d.bin' % i), 'wb').write(f)
        argv += ['--inject', 'f%d.bin@%d' % (i, t * MS)]
    r = subprocess.run(argv, capture_output=True, text=True, timeout=600, cwd=d)
    if r.returncode or not os.path.exists(os.path.join(d, 'uart.bin')):
        return dict(error='twin: %s' % (r.stdout + r.stderr)[-1500:])
    frames = LK.Reader(device_id=K.DEV_ID).feed(open(os.path.join(d, 'uart.bin'), 'rb').read())
    return dict(states=[v for k, v in frames if k == 'state'], answers=[v for k, v in frames if k == 'answer'],
                flash=sec.get('text', 0) + sec.get('data', 0), ram=sec.get('data', 0) + sec.get('bss', 0))


have = shutil.which('avr-gcc') and shutil.which('simavr') and shutil.which('polari-avr-twin')
if not have:
    print('SKIPPED no avr-gcc / simavr / polari-avr-twin here: run this in the board engines image (see the top of this file)')
else:
    tmp = tempfile.mkdtemp(prefix='enc-avr-')
    try:
        runs = []
        for name, mask in (('mt6701-ssi', 0b1000), ('kth7812-n', 0), ('kth7812-c', 0)):
            P = project(name, mask)
            for level in (0, 1):
                enc = P['encoder']['enc']
                word = ((1 << EN.frame_bits(enc)) - 1) if level else 0
                runs.append((name, level, chip(tmp, '%s-%d' % (name, level), P, level), model(P, word)))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    errs = [(n, lv, c['error']) for n, lv, c, _m in runs if 'error' in c]
    if errs:
        check('the encoder firmware builds and runs on the simulated chip', False, errs[0])
    else:
        sizes = {n: (c['flash'], c['ram']) for n, _lv, c, _m in runs}
        check('the loop firmware with an encoder for its sensor, unedited, builds for the ATmega328P with avr-gcc -Os -Wall -Wextra '
              '-Werror for each of the three encoders: flash / static RAM in bytes %s, of 32,768 and 2,048'
              % ', '.join('%s %d / %d' % (n, f, r) for n, (f, r) in sorted(sizes.items())),
              all(0 < f < 32768 and 0 < r < 2048 for f, r in sizes.values()), sizes)
        same, shown = [], []
        for name, level, c, (ms, ma, dev) in runs:
            last, m_last = (c['states'][-1] if c['states'] else {}), ms[-1]
            same.append(bool(c['states']) and all(last.get(f) == m_last.get(f) for f in FIELDS) and last.get('status') == 'fault'
                        and last.get('enable') is False and last.get('output') == 0.0 and last.get('last_command_result') == 'rejected-busy'
                        and [a.get('result') for a in c['answers']] == [a.get('result') for a in ma] == ['ok']
                        and dev.app.fault == FW.FAULT_SENSOR)
            shown.append((name, level, {f: last.get(f) for f in FIELDS}, {f: m_last.get(f) for f in FIELDS}))
        check('on the chip with the encoder\'s data line DEAD (held low, then held high, for each encoder: %d runs): put on its '
              'controller, three unusable frames later the loop is off with a fault; being told to turn on and to run at '
              '20 rad/s is answered rejected-busy, the drive stays at 0, and the last report equals the model\'s field for field '
              'in every run. A dead line never reads as a speed' % len(runs), all(same) and len(same) == 6,
              [s for s, k in zip(shown, same) if not k][:1])


def main():
    print('%d/%d checks passed' % (sum(ok), len(ok)))
    return 0 if all(ok) and have else 1


if __name__ == '__main__':
    sys.exit(main())
