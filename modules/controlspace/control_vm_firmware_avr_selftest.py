"""Selftest: the interpreter and the HAL-generated loop firmware ON THE CHIP (cs-12b). Built for the ATmega328P with
avr-gcc and run on the simulated chip (simavr; the whole firmware on polari-avr-twin, which feeds its serial line and
its converter and logs every byte it sends with the cycle it left).

  1. the interpreter alone: designs loaded as bytes, stepped on test vectors, every output compared with the integer
     reference bit for bit; the time of one period read from the chip's own Timer1, beside the same design compiled
  2. the generated project (control_vm_firmware.project for the ATmega328P, unedited): commands and program parts
     arrive as standing frames on the serial line; every frame the chip sends is compared with the model's
     (control_vm_link.DeviceModel), byte for byte; the report cadence and the stack are measured

Needs avr-gcc, simavr and polari-avr-twin (the board engines image). From the repo root, capped and with no network:
    docker run --rm --memory 2g --memory-swap 2g --cpus 2 --network none -v "$PWD":/src:ro -w /src/modules \
      prf-board-engines:trixie sh -c 'PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=.:.. python3 -m controlspace.control_vm_firmware_avr_selftest'
"""
import copy
import json
import os
import random
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib

from controlspace.custom import control_vm_cases as H                   # the board's numbers, the link, the designs and their programs
from controlspace.custom import control_fixed as FX
from controlspace.custom import control_vm as VM
from controlspace.custom import control_vm_link as LK

ok = []
F_CPU = H.KNOBS['f_cpu_hz']
PRESCALE = 8              # Timer1 clk/8 in the interpreter-alone harness
CFLAGS = ['-mmcu=atmega328p', '-Os', '-std=c99', '-Wall', '-Wextra', '-Werror', '-ffunction-sections', '-fdata-sections', '-Wl,--gc-sections']


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


# ---------------------------------------------------------------- 1. the interpreter alone
C = H
PID = C.design('pid', [('sp', 'setpoint', dict(lo=-1.0, hi=1.0, unit='rad'), []), ('y', 'measurement', dict(unit='rad'), []),
                       ('err', 'sum', dict(signs=[1, -1]), ['sp', 'y']),
                       ('pid', 'pid', dict(kp=20.0, ki=40.0, kd=2.0, out_min=-5.0, out_max=5.0), ['err']),
                       ('out', 'output', dict(actuator='drive', unit='N m'), ['pid'])])
EVERY = C.design('every', [
    ('sp', 'setpoint', dict(lo=-2.0, hi=2.0, unit='rad'), []), ('y', 'measurement', dict(unit='rad'), []), ('ff', 'feedforward', dict(unit='N m'), []),
    ('sp-rate', 'rate_limit', dict(per_s=3.0), ['sp']), ('y-filt', 'lowpass', dict(tau_s=0.03), ['y']),
    ('err', 'sum', dict(signs=[1, -1]), ['sp-rate', 'y-filt']), ('err-db', 'deadband', dict(width=0.004), ['err']),
    ('pid', 'pid', dict(kp=12.5, ki=30.0, kd=0.8, n=40.0, out_min=-4.0, out_max=4.0), ['err-db']),
    ('ff-g', 'gain', dict(k=0.731), ['ff']), ('err-q', 'gain', dict(k=0.25), ['err']),
    ('total', 'sum', dict(signs=[1, 1, -1]), ['pid', 'ff-g', 'err-q']), ('lim', 'limit', dict(lo=-3.5, hi=3.5), ['total']),
    ('out', 'output', dict(actuator='drive', unit='N m'), ['lim'])])
SS = C.design('ss2', [('sp', 'setpoint', dict(lo=-2.0, hi=2.0), []), ('y', 'measurement', {}, []),
                      ('blk', 'state_space', dict(a=[[0.42, -0.31], [0.27, 0.38]], b=[[0.5, -0.2], [0.1, 0.4]], c=[0.8, -0.6], d=[0.3, -0.9]), ['sp', 'y']),
                      ('out', 'output', dict(actuator='drive'), ['blk'])])
CAPS1 = dict(nodes=16, state=16, image=384, io=3, ss=2)        # this harness's choice: what the three designs need

MAIN = r'''
#include <avr/io.h>
#include <avr/interrupt.h>
#include <avr/pgmspace.h>
#include <avr/sleep.h>
#include <stdlib.h>
%(defs)s
#include "%(header)s"

#define N_PERIODS %(n)d
#define N_IN %(n_in)d
static const int32_t vectors[N_PERIODS][N_IN] PROGMEM = {
%(vectors)s
};
%(statics)s

static void put(char c) { while (!(UCSR0A & (1 << UDRE0))) { } UDR0 = c; }
static void put_long(long v) { char b[12]; char *p = b; ltoa(v, b, 10); while (*p) put(*p++); }

int main(void)
{
    int32_t in[N_IN], out[1];
    uint16_t k, t0, t1, tmin = 0xFFFFu, tmax = 0;
    uint8_t i, o;
    UCSR0A = (1 << U2X0);
    UBRR0 = (uint16_t)(%(f_cpu)luUL / 8UL / 115200UL - 1UL);
    UCSR0B = (1 << TXEN0);
    UCSR0C = (1 << UCSZ01) | (1 << UCSZ00);
    TCCR1A = 0;
    TCCR1B = (1 << CS11);                 /* clk / 8 */
%(init)s
    for (k = 0; k < N_PERIODS; k++) {
        for (i = 0; i < N_IN; i++) in[i] = (int32_t)pgm_read_dword(&vectors[k][i]);
        t0 = TCNT1;
        o = %(step)s;
        t1 = TCNT1;
        t1 = (uint16_t)(t1 - t0);
        if (t1 < tmin) tmin = t1;
        if (t1 > tmax) tmax = t1;
        put('O'); put(' '); put_long((long)out[0]); put(' '); put_long((long)o); put('\n');
    }
    put('T'); put(' '); put_long((long)tmin); put(' '); put_long((long)tmax); put('\n');
    put('E'); put('\n');
    while (!(UCSR0A & (1 << TXC0))) { }
    cli();
    set_sleep_mode(SLEEP_MODE_PWR_DOWN);
    sleep_enable();
    sleep_cpu();
    for (;;) { }
}
'''
INTERPRETED = dict(
    statics='static const uint8_t image[] PROGMEM = { %(image)s };\nstatic ctl_load_t L;\nstatic uint8_t part[48];',
    init=r'''    {
        uint16_t at = 0, n, j;
        uint8_t kind = 0, hl = 0, hh = 0, r;
        int32_t lo = 0, hi = 0;
        ctl_load_init(&L);
        r = ctl_load_begin(&L, sizeof image);
        while (r == CTL_LOAD_OK && at < sizeof image) {            /* the program arrives as bytes, 48 at a time */
            n = (uint16_t)((sizeof image - at) < 48u ? (sizeof image - at) : 48u);
            for (j = 0; j < n; j++) part[j] = pgm_read_byte(&image[at + j]);
            r = ctl_load_chunk(&L, at, part, n);
            at = (uint16_t)(at + n);
        }
        if (r == CTL_LOAD_OK) r = ctl_load_commit(&L, 0);
        (void)ctl_vm_input(L.active, 0, &kind, &lo, &hl, &hi, &hh);
        put('C'); put(' '); put_long((long)r); put(' '); put_long((long)L.error); put('\n');
    }''',
    step='ctl_vm_step(&L.vm, in, out)')


def vectors(n_in, n, amp, seed):
    rnd, rows, hold = random.Random(seed), [], [0] * n_in
    for i in range(n - 2):
        if i % 23 == 0:
            a = amp if rnd.random() < 0.5 else max(1, amp // 200)
            hold = [rnd.randint(-a, a) for _ in range(n_in)]
        rows.append([h + rnd.randint(-3, 3) for h in hold])
    big = [2147483647 if i % 2 == 0 else -2147483647 for i in range(n_in)]
    return rows + [big, [-b for b in big]]


def run_step(tmp, tag, files, rows, **parts):
    d = os.path.join(tmp, tag)
    os.makedirs(d)
    for n, t in files.items():
        open(os.path.join(d, n), 'w').write(t)
    vec = ',\n'.join('    {' + ', '.join('%dL' % v for v in r) + '}' for r in rows)
    open(os.path.join(d, 'main.c'), 'w').write(MAIN % dict(parts, n=len(rows), n_in=len(rows[0]), vectors=vec, f_cpu=F_CPU))
    elf = os.path.join(d, 'fw.elf')
    b = subprocess.run(['avr-gcc', '-DF_CPU=%dUL' % F_CPU] + CFLAGS + ['-o', elf, os.path.join(d, 'main.c')], capture_output=True, text=True, timeout=300)
    if b.returncode:
        return dict(error='build: ' + b.stderr[-1500:])
    sz = subprocess.run(['avr-size', '-A', elf], capture_output=True, text=True, timeout=60).stdout
    sec = {m.group(1): int(m.group(2)) for m in re.finditer(r'^\.(text|data|bss)\s+(\d+)', sz, re.M)}
    try:
        r = subprocess.run(['simavr', '-m', 'atmega328p', '-f', str(F_CPU), elf], capture_output=True, text=True, timeout=300)
    except subprocess.TimeoutExpired:
        return dict(error='simavr did not stop within 300 s')
    clean = re.sub(r'\x1b\[[0-9;]*m', '', r.stdout + r.stderr)
    outs = [[int(t) for t in m.group(1).split()] for m in re.finditer(r'O ((?:-?\d+ ?)+)\.{0,2}\s*$', clean, re.M)]
    t = re.search(r'T (\d+) (\d+)', clean)
    c = re.search(r'C (\d+) (\d+)', clean)
    return dict(outs=outs, ticks=(int(t.group(1)), int(t.group(2))) if t else None, ended=bool(re.search(r'^E', clean, re.M)),
                commit=(int(c.group(1)), int(c.group(2))) if c else None, flash=sec.get('text', 0) + sec.get('data', 0),
                ram=sec.get('data', 0) + sec.get('bss', 0), raw=clean[-300:])


def interpreter_alone(tmp):
    defs = '\n'.join('#define CTL_VM_MAX_%s %d' % (c.upper(), CAPS1[c]) for c in VM.CAPS)
    cost = []
    for label, dsg, F, amp, n in (('a PID loop, 16 fraction bits', PID, 16, 60000, 400), ('every block kind, 16 fraction bits', EVERY, 16, 60000, 400),
                                  ('every block kind, 24 fraction bits', EVERY, 24, 9000000, 400), ('a state-space block of 2 states', SS, 16, 60000, 300)):
        prog = FX.compile_design(dsg, F)
        img = VM.image(prog, 1)
        rows = vectors(len(prog['inputs']), n, amp, 20261228 + F)
        m = VM.Machine(img, CAPS1)
        want = []
        for r in rows:
            o = m.step_counts(list(r))
            want.append([o[0], int(m.overflow)])
        ident = FX._ident(prog['name'])
        got = run_step(tmp, 'vm-%s-%d' % (ident, F), {'ctl_vm.h': VM.render_c()}, rows, defs=defs, header='ctl_vm.h',
                       statics=INTERPRETED['statics'] % dict(image=', '.join(str(b) for b in img)), init=INTERPRETED['init'], step=INTERPRETED['step'])
        comp = run_step(tmp, 'c-%s-%d' % (ident, F), {ident + '_ctl.h': FX.render_c(prog)}, rows, defs='', header=ident + '_ctl.h',
                        statics='static %s_ctl_t s;' % ident, init='    %s_ctl_reset(&s);' % ident, step='%s_ctl_step(&s, in, out)' % ident)
        if 'error' in got or 'error' in comp:
            check('%s: builds for the ATmega328P and runs on simavr' % label, False, (got.get('error'), comp.get('error')))
            continue
        bad = next(((i, g, w) for i, (g, w) in enumerate(zip(got['outs'], want)) if g != w), None)
        ti, tc = got['ticks'][1] * PRESCALE, comp['ticks'][1] * PRESCALE
        cost.append((label, ti, tc))
        check('%s (%d-byte program): loaded as bytes into the interpreter built for the ATmega328P (-Os -Wall -Wextra -Werror) '
              'and run on simavr, all %d periods equal the integer reference bit for bit (%d distinct outputs, overflow reached), '
              'and equal the same design COMPILED to C on the same chip. Worst period: interpreted %d CPU cycles = %.2f ms, '
              'compiled %d = %.2f ms at 16 MHz (x%.2f)'
              % (label, len(img), n, len({tuple(w) for w in want}), ti, ti / F_CPU * 1e3, tc, tc / F_CPU * 1e3, ti / float(tc)),
              got['ended'] and got['commit'] == (0, 0) and len(got['outs']) == n and bad is None and comp['outs'] == want
              and any(w[-1] for w in want) and len({tuple(w) for w in want}) > 50 and got['ticks'][1] < 65000
              and ti / F_CPU < dsg['period_s'], (got['commit'], len(got['outs']), bad, got['raw']))
    return cost


# ---------------------------------------------------------------- 2. the generated project on the twin
MS = F_CPU // 1000                       # CPU cycles in a millisecond


def split(data):
    """The frames in a byte stream, as raw bytes, plus what is left over."""
    out, i = [], 0
    while len(data) - i >= 16:
        if data[i:i + 2] != b'\x4c\x50':
            break
        n = struct.unpack_from('<H', data, i + 10)[0]
        end = i + 12 + n + 4
        if end > len(data) or struct.unpack_from('<I', data, end - 4)[0] != (zlib.crc32(data[i:end - 4]) & 0xFFFFFFFF):
            break
        out.append(bytes(data[i:end]))
        i = end
    return out, data[i:]


def scenario():
    """-> [(ms, 'rx', frame) | (ms, 'adc', mV)] in time order. Proportional designs only: what the chip reports then does
    not depend on how many periods have run, so the comparison needs no knowledge of the chip's timing."""
    ids, seqs = iter(range(1, 60000)), iter(range(1, 60000))
    ev = []
    cmd = lambda t, **k: ev.append((t, 'rx', H.DV.command_frame(H.SSPEC, next(seqs), dict(command_id=next(ids), **k), device_id=H.DEV_ID)))

    def load(t, name, commit=True, gap=45):
        ps = VM.parts(H.IMG[name], '', H.DESIGNS[name]['name'], 3, next(ids))
        for _ in ps[1:]:
            next(ids)
        for p in ps if commit else ps[:-1]:
            ev.append((t, 'rx', LK.part_frame(H.PSPEC, next(seqs), p, H.DEV_ID)))
            t += gap
        return t

    def commit(t, design):
        ev.append((t, 'rx', LK.part_frame(H.PSPEC, next(seqs), dict(command_id=next(ids), design=design, design_rev=3, step='commit'), H.DEV_ID)))

    cmd(350, setpoint=0.25)                         # no program yet
    t = load(500, 'general')
    cmd(1000, enable=True)
    cmd(1150, setpoint=0.5)
    cmd(1350, setpoint=1.5)                         # outside the design's travel
    ev.append((1600, 'adc', 3750))                  # the mechanism is moved: the measurement changes under the loop
    t = load(1800, 'firm', commit=False)         # a new program while the loop is on
    commit(t, 'firm')                            # refused: busy
    cmd(t + 150, enable=False)
    commit(t + 300, 'firm')                      # taken
    cmd(t + 450, enable=True)
    cmd(t + 600, setpoint=-0.5)
    ev.append((t + 750, 'adc', 1250))
    cmd(t + 950, enable=False)
    t = load(t + 1100, 'other_bits')
    t = load(t + 100, 'no_measurement')
    t = load(t + 100, 'odd_period')
    again = LK.part_frame(H.PSPEC, next(seqs), dict(command_id=next(ids), design='general', design_rev=3, step='begin', total=len(H.IMG['general'])), H.DEV_ID)
    ev += [(t + 100, 'rx', again), (t + 160, 'rx', again)]          # a part heard twice
    flipped = bytearray(H.DV.command_frame(H.SSPEC, next(seqs), dict(command_id=next(ids), enable=True), device_id=H.DEV_ID))
    flipped[15] ^= 0x10
    ev.append((t + 250, 'rx', bytes(flipped)))                      # a flipped bit: no answer
    t = load(t + 400, 'boom')
    cmd(t + 100, enable=True)
    cmd(t + 250, setpoint=1.0)                      # the arithmetic leaves 32 bits: fault
    cmd(t + 500, setpoint=0.0)                      # answered busy
    return ev, t + 800, struct.unpack_from('<q', again, 12 + 2)[0]


def twin(tmp, P, ev, end_ms):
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
    nm = subprocess.run(['avr-nm', 'fw.elf'], capture_output=True, text=True, timeout=60, cwd=d).stdout
    sym = {m.group(2): int(m.group(1), 16) & 0xFFFF for m in re.finditer(r'^([0-9a-f]+) \w (\w+)$', nm, re.M)}
    first_adc = 2500
    argv = ['polari-avr-twin', '--hex', 'fw.hex', '--mcu', 'atmega328p', '--freq', str(F_CPU), '--free', '--seconds', '%g' % (end_ms / 1000.0),
            '--status-ms', '0', '--adc0-mv', str(first_adc), '--uart-out', 'uart.bin', '--uart-tx-log', 'tx.bin', '--sp-watch',
            '--watch', '0x%x/1=rx_lost' % sym['ctl_rx_lost']]
    for i, (t, kind, v) in enumerate(ev):
        if kind == 'rx':
            open(os.path.join(d, 'f%d.bin' % i), 'wb').write(v)
            argv += ['--inject', 'f%d.bin@%d' % (i, t * MS)]
        else:
            argv += ['--adc-at', 'cycle=%d,ch=0,mv=%d' % (t * MS, v)]
    r = subprocess.run(argv, capture_output=True, text=True, timeout=600, cwd=d)
    facts = {}
    for line in (r.stdout + r.stderr).splitlines():
        if line.startswith('{'):
            try:
                j = json.loads(line)
            except ValueError:
                continue
            facts[j.get('t')] = j
    if r.returncode or 'scenario' not in facts or not os.path.exists(os.path.join(d, 'uart.bin')):
        return dict(error='twin: %s' % (r.stdout + r.stderr)[-1500:])
    log = open(os.path.join(d, 'tx.bin'), 'rb').read()
    return dict(uart=open(os.path.join(d, 'uart.bin'), 'rb').read(), cycles=[struct.unpack_from('<Q', log, i)[0] for i in range(0, len(log), 9)],
                flash=sec.get('text', 0) + sec.get('data', 0), ram=sec.get('data', 0) + sec.get('bss', 0), scen=facts['scenario'],
                bss_end=sym.get('__bss_end'), first_adc=first_adc)


def code_of(mv):
    """What the simulated converter reads for a voltage against its 5 V reference: 1023 codes over the reference, cut
    (2500 mV reads 511). If this were not the twin's conversion the reports below would not match byte for byte."""
    return mv * 1023 // 5000


def explain(frames, ev, P, first_adc):
    """Walk the chip's frames in order; each must be EXACTLY what the model sends, with the scenario's events applied in
    their order (an event is applied when the next frame cannot be explained without it).
    -> dict(matched, why, used, model)"""
    m = LK.DeviceModel(H.KNOBS, H.CAPS, P['scale'], P['link'])
    code, used = code_of(first_adc), 0

    def next_frames(mm, cd, ticks, tick_first):
        if tick_first:                  # a tick was already waiting when the main loop came round
            mm.tick()
        got = bytearray(mm.poll(cd))
        for _ in range(ticks):
            if got:
                break
            mm.tick()
            got += mm.poll(cd)
        return bytes(got)

    longest = 2 * max(P['link']['idle_report_ticks'], P['link']['report_every'] * 10) + 5
    for i, f in enumerate(frames):
        while True:
            hit = None
            for tick_first in (False, True):
                trial = copy.deepcopy(m)
                if next_frames(trial, code, longest, tick_first) == f:
                    hit = trial
                    break
            if hit is not None:
                m = hit
                break
            if used == len(ev):
                return dict(matched=i, why='frame %d is not what the model sends with every event applied' % i, used=used, model=m)
            _t, kind, v = ev[used]
            used += 1
            if kind == 'rx':
                for o in range(0, len(v), 32):          # as on the chip: the main loop runs while a frame arrives
                    m.rx(v[o:o + 32])
                    if o + 32 < len(v):
                        m.poll(code)                    # mid-frame: nothing can leave because of it
            else:
                code = code_of(v)
    return dict(matched=len(frames), why='', used=used, model=m)


def whole_firmware(tmp):
    P = H.project()
    ev, end_ms, again_id = scenario()
    got = twin(tmp, P, ev, end_ms)
    if 'error' in got:
        check('the generated project builds for the ATmega328P and runs on the twin', False, got['error'])
        return
    from board.custom import build as board_build
    flash_max, ram_max, _cite = board_build.limits('arduino-uno-r3')
    sc = got['scen']
    free = sc['min_sp'] - got['bss_end'] if got['bss_end'] else None
    check('the generated project (control_vm_firmware.project for the ATmega328P: the HAL header, the loop, the link, the '
          'interpreter, the two codec headers, unedited) builds with avr-gcc -Os -Wall -Wextra -Werror and fits the board: '
          'flash %d of %d B, static RAM %d of %d B; over the run its stack reached down to address %d, leaving %s B free '
          'above the static data (measured on the simulated chip in THIS run; another program or deeper call is not covered)'
          % (got['flash'], flash_max, got['ram'], ram_max, sc['min_sp'], free),
          got['flash'] <= flash_max and got['ram'] <= ram_max and free is not None and free > 64, (got['flash'], got['ram'], sc['min_sp'], got['bss_end']))
    frames, rest = split(got['uart'])
    n_rx = sum(1 for e in ev if e[1] == 'rx')
    ex = explain(frames, ev, P, got['first_adc'])
    up = LK.Reader(device_id=H.DEV_ID).feed(got['uart'])
    states, answers = [v for k, v in up if k == 'state'], [v for k, v in up if k == 'answer']
    lost = sc['watches'][0]['final']
    check('on the simulated chip, fed %d frames on its serial line (%d bytes) and %d changes of its converter\'s input over '
          '%.1f s: every one of the %d frames it sent (%d bytes: %d reports, %d answers) is EXACTLY the model\'s, byte for '
          'byte, with the events applied in their order; no byte was lost by the receiver (its counter reads %d) and '
          'nothing but whole frames left the chip'
          % (n_rx, sum(len(e[2]) for e in ev if e[1] == 'rx'), len(ev) - n_rx, end_ms / 1000.0, len(frames), len(got['uart']),
             len(states), len(answers), lost),
          ex['matched'] == len(frames) and ex['used'] == len(ev) and not rest and lost == 0 and len(frames) > 60,
          (ex['matched'], len(frames), ex['why'], ex['used'], len(ev), len(rest)))
    res = [(a['step'], a['result'], a['reason']) for a in answers]
    commits = [r for r in res if r[0] == 'commit']
    by_design = {}
    for s_ in states:
        by_design.setdefault(s_.get('design', ''), []).append(s_)
    last = states[-1]
    check('read back from those bytes with the host\'s own reader: with no program the chip reports and refuses a command; '
          'the general controller arrives in parts answered ok; enabled and sent to 0.5 rad it drives %.3f V (the '
          'measurement read %.4f rad), and after the converter\'s input is moved its output follows (%.3f V); a setpoint '
          'outside the travel is rejected-invalid; the new program\'s commit with the loop on is answered busy, with the '
          'loop off ok, and the firmer controller then runs; the programs this build cannot run are refused with %s; a '
          'part heard twice is answered twice; the flipped frame is not answered; the program whose arithmetic leaves 32 '
          'bits ends in status %s with the next command %s'
          % (max(s_['output'] for s_ in by_design.get('general', [{'output': 0}])), by_design['general'][0]['measurement'],
             [s_['output'] for s_ in by_design['general'] if s_['enable']][-1], ', '.join(r[2] for r in commits if r[1] == 'program'),
             last['status'], last['last_command_result']),
          commits[:3] == [('commit', 'ok', 'none'), ('commit', 'busy', 'none'), ('commit', 'ok', 'none')]
          and [r[2] for r in commits if r[1] == 'program'] == ['loop-frac-bits', 'loop-shape', 'loop-period']
          and any(s_['last_command_result'] == 'rejected-invalid' and 'design' not in s_ for s_ in states)
          and any(s_['last_command_result'] == 'rejected-invalid' and s_.get('setpoint') == 0.5 for s_ in states)
          and 'firm' in by_design and any(s_['enable'] and s_['setpoint'] == -0.5 for s_ in by_design['firm'])
          and len({s_['output'] for s_ in by_design['general'] if s_['enable']}) >= 2
          and sum(1 for a in answers if a['command_id'] == again_id) == 2
          and last['status'] == 'fault' and last['last_command_result'] == 'rejected-busy' and last['design'] == 'boom', (commits, last))
    # ---- timing, from the cycle each byte left the chip
    starts, at = [], 0
    for f in frames:
        starts.append((got['cycles'][at], f[3]))
        at += len(f)
    # two reports with no answer between them: no commit moved the phase between the two
    gaps = [(b[0] - a[0]) / float(MS) for a, b in zip(starts, starts[1:]) if a[1] == H.DV.MSG_TYPE and b[1] == H.DV.MSG_TYPE]
    every = 100.0                                   # both report intervals of this build are 100 ms (100 idle ticks; 10 periods of 10 ms)
    off = [g - every * max(1, round(g / every)) for g in gaps]
    skipped = sum(1 for g in gaps if round(g / every) > 1)
    steady = [g for g in gaps if round(g / every) == 1]
    check('the cadence, from the cycle each byte left the chip: %d of %d report intervals are one interval of 100 ms '
          '(shortest %.3f, longest %.3f ms) and %d span a report skipped because a frame was leaving or a program was '
          'being committed; none is off a whole number of intervals by more than %.2f ms, so over %.1f s with frames '
          'arriving and periods computed no tick was lost'
          % (len(steady), len(gaps), min(steady), max(steady), skipped, max(abs(o) for o in off), end_ms / 1000.0),
          len(steady) >= 30 and max(abs(o) for o in off) < 12.0, (sorted(gaps)[:3], sorted(gaps)[-3:], skipped))


have = shutil.which('avr-gcc') and shutil.which('simavr') and shutil.which('polari-avr-twin')
if not have:
    print('SKIPPED no avr-gcc / simavr / polari-avr-twin here: run this in the board engines image (see the top of this file)')
else:
    tmp = tempfile.mkdtemp(prefix='ctl-vm-avr-')
    try:
        interpreter_alone(tmp)
        whole_firmware(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    print('%d/%d checks passed' % (sum(ok), len(ok)))
    return 0 if all(ok) and have else 1


if __name__ == '__main__':
    sys.exit(main())
