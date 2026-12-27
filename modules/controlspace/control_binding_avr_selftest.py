"""Selftest: a control loop BOUND to a potentiometer and a PWM drive, on the ATmega328P twin (cs-4b). The project is
made through the board module's door (gen.gen_compiled, what `pol board gen uno --compiler controlspace-loop` runs),
built with avr-gcc, and run with a voltage on A0; the board's own report frames and its PWM compare register are
compared with the Python models (control_binding.read_count / write_duty, control_device.FixedDevice).

  from the repo root, capped and with no network:
    docker run --rm --memory 2g --memory-swap 2g --cpus 2 --network none -v "$PWD":/src:ro -w /src/modules \
      prf-board-engines:trixie sh -c 'PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=.:.. python3 -m controlspace.control_binding_avr_selftest'
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

from controlspace import control_binding_selftest as H          # the same design, sensor and drive (host checks run too)
from controlspace.custom import control_binding as CB
from controlspace.custom import control_device as DV
from controlspace.custom import control_firmware as FW
from controlspace.custom import control_state as ST
from grpcbridge.custom import wire_ref

ok = []
CYC_MS = FW.F_CPU // 1000
OCR0A, PORTD, DIR_BIT = 0x47, 0x2B, 7      # data-space addresses (I/O 0x27 + 0x20, 0x0B + 0x20); direction on D7 = PD7
SPEC = DV.wire_spec()
BIND = CB.compile_binding(H.PROG, H.SENSOR, H.DRIVE)
MV, VREF_MV = 1800, 5000                   # the voltage put on A0; the twin's AVcc


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


def run(tmp, setpoint, watch, mv=MV, seconds=0.6):
    fr = DV.command_frame(SPEC, 1, ST.command('axis', 1, setpoint=setpoint, enable=True))
    open(os.path.join(tmp, 'cmd.bin'), 'wb').write(fr)
    argv = ['polari-avr-twin', '--hex', 'firmware.hex', '--mcu', 'atmega328p', '--freq', str(FW.F_CPU), '--free',
            '--seconds', '%g' % seconds, '--status-ms', '0', '--uart-out', 'uart.bin', '--adc0-mv', str(mv),
            '--inject', 'cmd.bin@%d' % (33 * CYC_MS), '--watch', '0x%x/1=%s' % watch]
    r = subprocess.run(argv, cwd=tmp, capture_output=True, text=True, timeout=600)
    final = None
    for line in r.stdout.splitlines():
        if line.startswith('{"t":"scenario"'):
            final = json.loads(line)
    raw = open(os.path.join(tmp, 'uart.bin'), 'rb').read()
    parser, got = DV.new_parser(), []
    for mt, dev_id, seq, payload, ver in parser.feed(raw):
        got.append((dev_id, wire_ref.decode(SPEC, payload)[2], wire_ref.frame(mt, dev_id, seq, payload, version=ver)))
    return dict(rc=r.returncode, err=r.stderr[-500:], got=got, bad=parser.bad_crc,
                watch=((final or {}).get('watch') or {}).get('final'))


def model(count, setpoint, n, shift):
    """{seq: frame} of the firmware's model fed the same measurement count every period, the command landing in
    period 4 + shift (33 ms into 10 ms periods, plus the board's start-up)."""
    dev = DV.FixedDevice(H.PROG, 'axis', 1, 5, design_rev=1, spec=SPEC)
    dev.device_id = 4                                   # the binding's wire device id
    cmd = DV.command_frame(SPEC, 1, ST.command('axis', 1, setpoint=setpoint, enable=True))
    out = {}
    for k in range(n):
        if k == 4 + shift:
            dev.receive(cmd)
        _, f = dev.tick(count)
        if f:
            out[dev.s['seq']] = f
    return out


if not (shutil.which('avr-gcc') and shutil.which('polari-avr-twin')):
    print('SKIPPED no avr-gcc / polari-avr-twin here: run this in the board engines image (see the top of this file)')
else:
    from types import SimpleNamespace
    from board.custom import build as BB, gen as G
    tmp = tempfile.mkdtemp(prefix='ctl-bind-avr-')
    try:
        tables = dict(H.rows(), ControlBinding=[H.BIND])
        row = G.gen_compiled('uno', 'controlspace-loop', dict(design_name='pot-pos', binding_name='pot-pos-on-uno'),
                             os.path.join(tmp, 'work'), H.mgr(tables))
        proj = row['project_dir']
        srcs = sorted(f for f in os.listdir(proj) if f.endswith('.c'))
        b = subprocess.run(['avr-gcc'] + list(BB.CFLAGS) + list(BB.LDFLAGS) + ['-o', 'firmware.elf'] + srcs, cwd=proj,
                           capture_output=True, text=True, timeout=300)
        check('the project `pol board gen --compiler controlspace-loop` wrote builds with the board module\'s own '
              'compiler line (the one `pol board build` uses: -Os -Wall -Wextra -Werror), sources %s' % ', '.join(srcs),
              b.returncode == 0 and srcs == ['hw_binding.c', 'main.c'], b.stderr[-1500:])
        if b.returncode == 0:
            subprocess.run(['avr-objcopy', '-O', 'ihex', '-R', '.eeprom', 'firmware.elf', 'firmware.hex'], cwd=proj, check=True)
            sizes = BB.parse_size_A(subprocess.run(['avr-size', '-A', 'firmware.elf'], cwd=proj, capture_output=True, text=True).stdout)
            flash_max, ram_max, _ = BB.limits('arduino-uno-r3')
            flash, ram, why = BB.check_limits(sizes, flash_max, ram_max)
            check('it fits the board: flash %d of %d B, static RAM %d of %d B' % (flash, flash_max, ram, ram_max), not why, why)

            # ---- a positive output: the pot reads 1800 mV, the setpoint is above it
            a = run(proj, 2.4, (OCR0A, 'OCR0A'))
            vals = [v for _, v, _ in a['got']]
            ys = sorted({v['measurement'] for v in vals})
            code = next((c for c in range(1024) if ys and CB.read_count(BIND, c) * H.PROG['lsb'] == ys[0]), None)
            want = MV * 1024.0 / VREF_MV
            check('the twin ran and the board reported under its bound name and device id: %d frames, no bad CRC'
                  % len(a['got']), a['rc'] == 0 and len(a['got']) >= 10 and a['bad'] == 0
                  and {d for d, _, _ in a['got']} == {4} and {v['name'] for v in vals} == {'axis'}, (a['rc'], a['err'], len(a['got'])))
            check('with %d mV on A0 every report carries ONE measurement, and it is exactly the model\'s reading of ADC '
                  'code %s (the ADC\'s rule gives %d mV x 1024 / %d = %.2f, so code %d or its neighbour): %.6f rad'
                  % (MV, code, MV, VREF_MV, want, int(want), ys[0] if ys else float('nan')),
                  len(ys) == 1 and code is not None and abs(code - want) <= 1.0, ys)
            if code is not None:
                cnt = CB.read_count(BIND, code)
                fits = {}
                for shift in range(0, 5):
                    m = model(cnt, 2.4, 70, shift)
                    fits[shift] = [v['seq'] for _, v, f in a['got'] if m.get(v['seq']) != f]
                good = [s for s, miss in fits.items() if not miss]
                check('EVERY report frame equals the firmware model\'s, byte for byte, the model being fed that reading '
                      'each period (for exactly one start-up offset)', len(good) == 1, {s: m[:4] for s, m in fits.items()})
                out = vals[-1]['output']
                duty, direction = CB.write_duty(BIND, H.FX.rha(out * 2 ** 16))
                check('the loop is P only (kp 2), so its output is 2 x (2.4 - %.6f) = %.6f V by hand, and that is what '
                      'the board reports' % (ys[0], 2 * (2.4 - ys[0])),
                      abs(out - 2 * (2.4 - ys[0])) <= 2 * H.PROG['lsb'] and vals[-1]['status'] == 'active', out)
                check('the PWM compare register on the chip holds the model\'s duty for that output: %s of 255 (%.3f V '
                      'x 255 / 5 V = %.2f)' % (duty, out, out * 255 / 5.0),
                      a['watch'] == duty and abs(duty - out * 255 / 5.0) <= 0.5, a['watch'])
                p = run(proj, 2.4, (PORTD, 'PORTD'))
                check('and the direction pin (D7) is high: the output is positive',
                      p['watch'] is not None and (int(p['watch']) >> DIR_BIT) & 1 == direction == 1, p['watch'])
                # ---- a negative output: the setpoint is below the reading
                n = run(proj, 1.0, (OCR0A, 'OCR0A'))
                nout = n['got'][-1][1]['output']
                nduty, ndir = CB.write_duty(BIND, H.FX.rha(nout * 2 ** 16))
                q = run(proj, 1.0, (PORTD, 'PORTD'))
                check('a setpoint below the reading: the output is negative (%.6f V), the compare register holds the '
                      'duty of its SIZE (%d) and the direction pin is low' % (nout, nduty),
                      nout < 0 and n['watch'] == nduty and ndir == 0 and q['watch'] is not None
                      and (int(q['watch']) >> DIR_BIT) & 1 == 0, (nout, n['watch'], q['watch']))
                # ---- a far setpoint: the loop's own limit, not the drive's
                f = run(proj, 5.0, (OCR0A, 'OCR0A'))
                fv = f['got'][-1][1]
                check('a far setpoint: the loop stops at its own limit, 3 V (status saturated), and the drive is at 3/5 '
                      'of full, duty 153, not flat out',
                      fv['output'] == 3.0 and fv['status'] == 'saturated' and f['watch'] == 153, (fv['output'], fv['status'], f['watch']))
                # ---- before any command the drive is off
                fr0 = [v for _, v, _ in a['got'] if v['last_command_id'] == 0]
                z = run(proj, 2.4, (OCR0A, 'OCR0A'), seconds=0.03)
                check('before the command lands the loop is idle and the drive is off (duty 0)',
                      z['watch'] == 0 and (not fr0 or all(v['output'] == 0.0 and v['status'] == 'idle' for v in fr0)), z['watch'])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    print('%d/%d checks passed (including the host checks imported above)' % (sum(ok) + sum(H.ok), len(ok) + len(H.ok)))
    return 0 if all(ok) and all(H.ok) else 1


if __name__ == '__main__':
    sys.exit(main())
