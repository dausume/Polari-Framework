"""Selftest: the control-loop FIRMWARE on the ATmega328P twin (cs-3c, cs-4c). The project is the board module's
variant uno-control-loop, made by its own generator (template app + shared hardware layer + generated HAL header +
the part compiled from the design's rows; the measurement is a REPLAY table). It is built with avr-gcc (the board
module's flags), run on polari-avr-twin with command frames injected into its UART at fixed cycles and a
reset part way, and every report frame it sends is compared, byte for byte, with the model
(control_device.FixedDevice). Needs the board engines image:

  from the repo root, capped and with no network:
    docker run --rm --memory 2g --memory-swap 2g --cpus 2 --network none -v "$PWD":/src:ro -w /src/modules \
      prf-board-engines:trixie sh -c 'PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=.:.. python3 -m controlspace.control_firmware_avr_selftest'
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace

from controlspace.custom import control_device as DV
from controlspace.custom import control_firmware as FW
from controlspace.custom import control_fixed as FX
from controlspace.custom import control_sim as CS
from controlspace.custom import control_state as ST
from grpcbridge.custom import wire_ref

ok = []
CYC_MS = FW.F_CPU // 1000


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


def bad(fn):
    try:
        fn()
        return ''
    except ValueError as e:
        return str(e)


def design(name, nodes, period=0.01):
    rows = [SimpleNamespace(name=n, design_name=name, kind=k, params_json=json.dumps(p), inputs_json=json.dumps(i))
            for n, k, p, i in nodes]
    return CS.design_specs(SimpleNamespace(objectTables={
        'ControlDesign': {name: SimpleNamespace(name=name, period_s=period)},
        'ControlNode': {r.name: r for r in rows}}), name)


LOOP = [('sp', 'setpoint', dict(lo=-1.0, hi=1.0, unit='rad'), []), ('y', 'measurement', dict(unit='rad'), []),
        ('err', 'sum', dict(signs=[1, -1]), ['sp', 'y']),
        ('pid', 'pid', dict(kp=5.0, ki=20.0, kd=0.02, n=50.0, out_min=-2.0, out_max=2.0), ['err']),
        ('out', 'output', dict(actuator='drive', unit='N m'), ['pid'])]
PROG = FX.compile_design(design('shoulder-pos', LOOP), 16)
SPEC = DV.wire_spec()
EVERY, REV, NAME = 5, 3, 'shoulder'

from controlspace.custom import control_binding as CB
RP = CB.compile_binding(PROG, dict(kind='replay', counts=[0], source='selftest'), dict(kind='none', source='selftest'))

# ---- what the generator refuses
check('a report that cannot be sent in the time given is refused with the arithmetic: %d bytes at 115200 Bd is '
      '%.2f ms, more than one 5 ms period' % (FW.report_bytes(NAME, 'fast', SPEC), FW.report_bytes(NAME, 'fast', SPEC) / 11.52),
      'does not fit' in bad(lambda: FW.parts(FX.compile_design(design('fast', LOOP, period=0.005), 16), NAME, 1, RP)))
check('a period that is not a whole number of milliseconds is refused (the board\'s tick is 1 ms)',
      'whole number of milliseconds' in bad(lambda: FW.parts(FX.compile_design(design('odd', LOOP, period=0.0105), 16), NAME, 5, RP)))
check('a design with a feedforward input is refused: this firmware loop takes one setpoint and one measurement',
      'one setpoint' in bad(lambda: FW.parts(FX.compile_design(design('ff', LOOP[:4] + [
          ('ff', 'feedforward', {}, []), ('tot', 'sum', dict(signs=[1, 1]), ['pid', 'ff']),
          ('out', 'output', dict(actuator='drive'), ['tot'])]), 16), NAME, 5, RP)))

# ---- the scenario: commands at fixed times (ms), a missing measurement, a reset
c = lambda cid, **k: DV.command_frame(SPEC, cid, ST.command(NAME, cid, **k))
full3 = wire_ref.parse_frames(c(9, setpoint=0.1))[0][4]
truncated = wire_ref.frame(DV.MSG_TYPE, 0, 9, bytes(full3)[:SPEC['prelude_bytes'] + 3], version=SPEC['wire_version'])
flipped = bytearray(c(8, setpoint=0.3))
flipped[-6] ^= 0x01
RESET_MS, END_MS, MISSING_AT = 1107, 1600, 90
COMMANDS = [(33, c(1, setpoint=0.25, enable=True), 'enable, setpoint 0.25'),
            (213, c(2, setpoint=0.700013), 'a setpoint between counts'),
            (413, c(2, setpoint=-0.9), 'the same number again: not applied twice'),
            (453, c(3, setpoint=1.5), 'beyond the design\'s limit'),
            (493, DV.command_frame(SPEC, 4, dict(name=NAME, command_id=4, output=1.0)), 'tries to set the output'),
            (533, truncated, 'a payload that ends mid-field'),
            (573, bytes(flipped), 'a flipped bit (bad CRC)'),
            (613, c(5, setpoint=-0.4), 'a far setpoint: the output saturates'),
            (953, c(6, enable=True), 'after the fault: busy'),
            (RESET_MS + 33, c(7, setpoint=0.1, enable=True), 'after the restart')]


def make_script(n):
    """The measurement of each period: the model in closed loop on a first-order control-plant (so the numbers are a real
    response), commands applied on the nominal schedule; one period has no measurement."""
    dev = DV.FixedDevice(PROG, NAME, 1, EVERY, design_rev=REV, spec=SPEC)
    step, read = CS.first_order(1.0, 0.15)
    out = []
    for k in range(n):
        for t, fr, _ in COMMANDS:
            if t < RESET_MS and t // 10 + 1 == k:
                dev.receive(fr)
        m = None if k + 1 == MISSING_AT else FX.rha(read() * 2 ** 16)
        out.append(m)
        u, _ = dev.tick(m)
        step(u * PROG['lsb'], 0.01)
    return out


SCRIPT = make_script(120)


def model(shift):
    """{(boot_session, seq): frame} with every command applied `shift` periods later than the nominal schedule (the
    board's first period starts after its start-up work, which the model does not know in advance)."""
    frames = {}
    for boot, t0, t1 in ((1, 0, RESET_MS), (2, RESET_MS, END_MS)):
        dev = DV.FixedDevice(PROG, NAME, boot, EVERY, design_rev=REV, spec=SPEC)
        for k in range((t1 - t0) // 10 + 2):
            for t, fr, _ in COMMANDS:
                if t0 <= t < t1 and (t - t0) // 10 + 1 - shift == k:
                    dev.receive(fr)
            _, f = dev.tick(SCRIPT[k] if k < len(SCRIPT) else None)
            if f:
                frames[(boot, dev.s['seq'])] = f
    return frames


have = shutil.which('avr-gcc') and shutil.which('polari-avr-twin')
if not have:
    print('SKIPPED no avr-gcc / polari-avr-twin here: run this in the board engines image (see the top of this file)')
else:
    from board.custom import build as board_build
    flash_max, ram_max, _cite = board_build.limits('arduino-uno-r3')
    tmp = tmp_root = tempfile.mkdtemp(prefix='ctl-fw-')
    try:
        from controlspace import controlspace_seed as SEED
        nrow = lambda n, k, p, i: dict(name=n, design_name='shoulder-pos', kind=k, params_json=json.dumps(p), inputs_json=json.dumps(i))
        tables = {
            'ControlDesign': [dict(name='shoulder-pos', period_s=0.01, revision=REV, frac_bits=16, report_every=EVERY)],
            'ControlNode': [nrow(*x) for x in LOOP],
            'ControlBinding': [dict(name='shoulder-replay', design_name='shoulder-pos', loop_name=NAME, device_id=0,
                                    board='arduino-uno-r3',
                                    sensor_json=json.dumps(dict(kind='replay', counts=SCRIPT, source='this selftest: the '
                                                                'model in closed loop on a first-order control-plant')),
                                    drive_json=json.dumps(dict(kind='none', source='this selftest: nothing driven')))],
            'EnumMapping': [dict(r) for r in SEED.SEED_CONTROL_ENUM_MAPPINGS]}
        mg = SimpleNamespace(objectTables={c: {r['name']: SimpleNamespace(**r) for r in rs} for c, rs in tables.items()})
        rec = FW.generate(mg, 'shoulder-replay', os.path.join(tmp, 'work'))
        tmp_root, tmp = tmp, rec['project_dir']
        files = sorted(os.listdir(tmp))
        cflags = list(board_build.CFLAGS) + list(board_build.LDFLAGS)
        srcs = sorted(f for f in files if f.endswith('.c'))
        check('the project `pol board gen uno --variant uno-control-loop` makes is plain C on the board template: %s'
              % ', '.join(files), all(f.endswith(('.c', '.h')) or f == 'Makefile' for f in files)
              and srcs == ['hal.c', 'hw_binding.c', 'main.c'], files)
        b = subprocess.run(['avr-gcc'] + cflags + ['-o', 'firmware.elf'] + srcs, cwd=tmp, capture_output=True,
                           text=True, timeout=300)
        nolink = subprocess.run(['avr-gcc'] + cflags + ['-o', 'nohw.elf', 'hal.c', 'main.c'], cwd=tmp, capture_output=True,
                                text=True, timeout=300)
        check('it builds for the ATmega328P with the board module\'s own flags (-Os -Wall -Wextra -Werror); without a '
              'measurement and output binding it does NOT link (ctl_hw_read is undefined), on purpose',
              b.returncode == 0 and nolink.returncode != 0 and 'ctl_hw_read' in nolink.stderr, b.stderr[-1200:])
        if b.returncode == 0:
            subprocess.run(['avr-objcopy', '-O', 'ihex', '-R', '.eeprom', 'firmware.elf', 'firmware.hex'], cwd=tmp, check=True)
            sizes = board_build.parse_size_A(subprocess.run(['avr-size', '-A', 'firmware.elf'], cwd=tmp, capture_output=True,
                                                            text=True).stdout)
            flash, ram, why = board_build.check_limits(sizes, flash_max, ram_max)
            script_bytes = len(SCRIPT) * 4
            print('     measured: flash %d B (of which %d B is the test\'s measurement table), static RAM %d B'
                  % (flash, script_bytes, ram))
            check('it fits the board: flash %d of %d B, static RAM %d of %d B' % (flash, flash_max, ram, ram_max), not why, why)
            argv = ['polari-avr-twin', '--hex', 'firmware.hex', '--mcu', 'atmega328p', '--freq', str(FW.F_CPU), '--free',
                    '--seconds', '%g' % (END_MS / 1000.0), '--status-ms', '0', '--uart-out', 'uart.bin',
                    '--reset-at', 'cycle=%d' % (RESET_MS * CYC_MS)]
            for i, (t, fr, _) in enumerate(COMMANDS):
                open(os.path.join(tmp, 'cmd%d.bin' % i), 'wb').write(fr)
                argv += ['--inject', 'cmd%d.bin@%d' % (i, t * CYC_MS)]
            r = subprocess.run(argv, cwd=tmp, capture_output=True, text=True, timeout=600)
            raw = open(os.path.join(tmp, 'uart.bin'), 'rb').read() if os.path.exists(os.path.join(tmp, 'uart.bin')) else b''
            parser = DV.new_parser()
            got = []
            for mt, dev_id, seq, payload, ver in parser.feed(raw):
                _ix, present, vals = wire_ref.decode(SPEC, payload)
                got.append((vals, wire_ref.frame(mt, dev_id, seq, payload, version=ver)))
            boots = sorted({v['boot_session'] for v, _ in got})
            check('the twin ran: %d report frames came up, from two board starts (boot_session 1 then 2), none with a '
                  'bad CRC before the reset cut one' % len(got),
                  r.returncode == 0 and len(got) > 25 and boots == [1, 2] and parser.bad_crc <= 1,
                  (r.returncode, r.stderr[-600:], len(raw), boots, parser.bad_crc))
            fits = {}
            for shift in range(0, 5):
                m = model(shift)
                miss = [(v['boot_session'], v['seq']) for v, f in got if m.get((v['boot_session'], v['seq'])) != f]
                fits[shift] = miss
            good = [s for s, miss in fits.items() if not miss]
            print('     the model matches with commands taking effect %s period(s) after the nominal schedule'
                  % (good or 'no number of'))
            check('EVERY report frame the firmware sent equals the model\'s, byte for byte, for exactly one start-up '
                  'offset (a whole number of periods, the same before and after the reset)',
                  len(good) == 1, {s: miss[:4] for s, miss in fits.items()})
            by = {(v['boot_session'], v['seq']): v for v, _ in got}
            last1 = max(s for b_, s in by if b_ == 1)
            seen = {v['last_command_id']: v['last_command_result'] for v, _ in got if v['boot_session'] == 1}
            check('read from the board\'s own frames: command 1 applied; 2 applied and the setpoint 0.700013 came back '
                  'as the nearest count; 3 (beyond the limit) and 4 (sets the output) refused by number; 5 applied; 6 '
                  'refused as busy after the fault',
                  seen.get(1) == 'applied' and seen.get(2) == 'applied' and seen.get(3) == 'rejected-invalid'
                  and seen.get(4) == 'rejected-invalid' and seen.get(5) == 'applied' and seen.get(6) == 'rejected-busy', seen)
            q = [v['setpoint'] for v, _ in got if v['boot_session'] == 1 and v['last_command_id'] == 2]
            check('the reported setpoint is within half a count of 0.700013 and never -0.9 (the repeat of number 2)',
                  q and all(abs(x - 0.700013) <= 2.0 ** -17 for x in q), q[:3])
            sat = [v for v, _ in got if v['status'] == 'saturated']
            flt = [v for v, _ in got if v['boot_session'] == 1 and v['status'] == 'fault']
            check('the far setpoint drove the output to its limit (status saturated, output -2 N m exactly); the period '
                  'with no measurement put the loop in fault with output 0 and the loop off',
                  sat and all(abs(v['output']) == 2.0 and v['saturated'] for v in sat)
                  and flt and all(v['output'] == 0.0 and v['enable'] is False for v in flt)
                  and min(v['seq'] for v in flt) == MISSING_AT, (len(sat), flt[:1]))
            b2 = [v for v, _ in got if v['boot_session'] == 2]
            check('after the reset the board reports a new start with its count of periods from 1 again, and confirms '
                  'command 7, sent into that start; a command sent into the old start reads as "not known"',
                  b2 and b2[0]['seq'] == EVERY and ST.confirmed(b2[0], 7, 2) is True and ST.confirmed(b2[-1], 5, 1) is None
                  and b2[0]['enable'] is True, (b2[0], b2[-1]))
            check('every report names its loop, its design and the design\'s revision',
                  all(v['name'] == NAME and v['design'] == 'shoulder-pos' and v['design_rev'] == REV for v, _ in got))
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)


def main():
    print('%d/%d checks passed' % (sum(ok), len(ok)))
    return 0 if all(ok) and have else 1


if __name__ == '__main__':
    sys.exit(main())
