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
from controlspace.custom import control_vm_firmware as FW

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
        MEASURED['step'].append(('%s, %d fraction bits' % (dsg['name'], F), ti, tc, got['ticks'][0] * PRESCALE, comp['ticks'][0] * PRESCALE))
        check('%s (%d-byte program): loaded as bytes into the interpreter built for the ATmega328P (-Os -Wall -Wextra -Werror) '
              'and run on simavr, all %d periods equal the integer reference bit for bit (%d distinct outputs, overflow reached), '
              'and equal the same design COMPILED to C on the same chip. Worst period: interpreted %d CPU cycles = %.2f ms, '
              'compiled %d = %.2f ms at 16 MHz (x%.2f)'
              % (label, len(img), n, len({tuple(w) for w in want}), ti, ti / F_CPU * 1e3, tc, tc / F_CPU * 1e3, ti / float(tc)),
              got['ended'] and got['commit'] == (0, 0) and len(got['outs']) == n and bad is None and comp['outs'] == want
              and any(w[-1] for w in want) and len({tuple(w) for w in want}) > 50 and got['ticks'][1] < 65000
              and ti / F_CPU < dsg['period_s'], (got['commit'], len(got['outs']), bad, got['raw']))
    return cost


# ---------------------------------------------------------------- what the runs below measure, for the timing profile (cs-13)
MEASURED = dict(step=[], turn={}, load={}, restart=None, drive=None, sha=None, report_bytes=0)     # turn / load: (cycles, request bytes, answer bytes)


def answer_ends(frames, cycles):
    """-> ({command number: the cycle the last byte of its first answer left the chip}, [(end cycle, kind) per frame])."""
    ends, every, at = {}, [], 0
    for f in frames:
        at += len(f)
        end = cycles[at - 1]
        for kind, vals in LK.Reader(device_id=H.DEV_ID).feed(f):
            every.append((end, kind))
            if kind == 'answer':
                ends.setdefault(vals['command_id'], (end, len(f)))
            else:
                MEASURED['report_bytes'] = max(MEASURED['report_bytes'], len(f))
    return ends, every


def turnaround(ends, sent, cid):
    """(cycles from the frame being given to the chip's serial input to the last byte of its answer leaving, the request's
    bytes, the answer's bytes). sent: {command number: (ms it is sent at, its bytes)}."""
    return ends[cid][0] - sent[cid][0] * MS, sent[cid][1], ends[cid][1]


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


def twin(tmp, P, ev, end_ms, tag='fw', extra=()):
    """extra: more flags for the twin, or a function (build directory, symbols) -> them, for flags that need the built ELF"""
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
    nm = subprocess.run(['avr-nm', 'fw.elf'], capture_output=True, text=True, timeout=60, cwd=d).stdout
    sym = {m.group(2): int(m.group(1), 16) & 0xFFFF for m in re.finditer(r'^([0-9a-f]+) \w (\w+)$', nm, re.M)}
    first_adc = 2500
    if callable(extra):
        extra = extra(d, sym)
    argv = ['polari-avr-twin', '--hex', 'fw.hex', '--mcu', 'atmega328p', '--freq', str(F_CPU), '--free', '--seconds', '%g' % (end_ms / 1000.0),
            '--status-ms', '0', '--adc0-mv', str(first_adc), '--uart-out', 'uart.bin', '--uart-tx-log', 'tx.bin', '--sp-watch',
            '--watch', '0x%x/1=rx_lost' % sym['ctl_rx_lost'],
            '--watch', '0x%x/2=store_writes' % (sym['ctl_store'] + 12)] + list(extra)      # ctl_store_t.writes: after six 16-bit fields
    for i, (t, kind, v) in enumerate(ev):
        if kind == 'rx':
            open(os.path.join(d, 'f%d.bin' % i), 'wb').write(v)
            argv += ['--inject', 'f%d.bin@%d' % (i, t * MS)]
        elif kind == 'reset' and v is None:             # the chip is reset at this time
            argv += ['--reset-at', 'cycle=%d' % (t * MS)]
        elif kind == 'reset':                           # v: (a function, n): the chip is reset as it enters it the n-th time
            argv += ['--reset-at', 'pc=0x%x,nth=%d' % (sym[v[0]], v[1])]
        else:
            argv += ['--adc-at', 'cycle=%d,ch=0,mv=%d' % (t * MS, v)]
    r = subprocess.run(argv, capture_output=True, text=True, timeout=600, cwd=d)
    facts, edges = {}, []
    for line in (r.stdout + r.stderr).splitlines():
        if line.startswith('{'):
            try:
                j = json.loads(line)
            except ValueError:
                continue
            facts[j.get('t')] = j
            if j.get('t') == 'wire-edge':           # --wire: every change of the source pin's driven level, with its cycle
                edges.append(j)
    if r.returncode or 'scenario' not in facts or not os.path.exists(os.path.join(d, 'uart.bin')):
        return dict(error='twin: %s' % (r.stdout + r.stderr)[-1500:])
    log = open(os.path.join(d, 'tx.bin'), 'rb').read()
    return dict(uart=open(os.path.join(d, 'uart.bin'), 'rb').read(), cycles=[struct.unpack_from('<Q', log, i)[0] for i in range(0, len(log), 9)],
                flash=sec.get('text', 0) + sec.get('data', 0), ram=sec.get('data', 0) + sec.get('bss', 0), scen=facts['scenario'],
                bss_end=sym.get('__bss_end'), first_adc=first_adc, edges=edges, facts=facts)


def code_of(mv):
    """What the simulated converter reads for a voltage against its 5 V reference: 1023 codes over the reference, cut
    (2500 mV reads 511). If this were not the twin's conversion the reports below would not match byte for byte."""
    return mv * 1023 // 5000


def explain(frames, ev, P, first_adc, mem=None):
    """Walk the chip's frames in order; each must be EXACTLY what the model sends, with the scenario's events applied in
    their order (an event is applied when the next frame cannot be explained without it). A store's writing time is the
    chip's, not the model's: the model's store is held, and is taken to have ended when the next frame is the one a
    finished store sends. `mem`: what the kept storage held before the run. A 'reset' event restarts the model with the
    storage it has.
    -> dict(matched, why, used, model, stores: how many stores ended)"""
    new = lambda mem_, code_: LK.DeviceModel(H.KNOBS, H.CAPS, P['scale'], P['link'], store=P['store'], core=P['core'], mem=mem_, held=True,
                                             code=code_)
    code, used, stores, cut = code_of(first_adc), 0, 0, []
    m = new(mem, code)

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
            if hit is None and m.store.phase:           # has the store under way ended on the chip?
                done = copy.deepcopy(m)
                done.store.finish(done.app)
                for tick_first in (False, True):
                    trial = copy.deepcopy(done)
                    if next_frames(trial, code, longest, tick_first) == f:
                        hit, stores = trial, stores + 1
                        break
            if hit is not None:
                m = hit
                break
            if used == len(ev):
                return dict(matched=i, why='frame %d is not what the model sends with every event applied' % i, used=used, model=m, stores=stores, cut=cut)
            _t, kind, v = ev[used]
            used += 1
            if kind == 'reset':                         # what the model was about to send is what a reset may have cut short
                cut.append(next_frames(copy.deepcopy(m), code, longest, False))
                m = new(m.store.mem, code)
            elif kind == 'rx':
                for o in range(0, len(v), 32):          # as on the chip: the main loop runs while a frame arrives
                    m.rx(v[o:o + 32])
                    if o + 32 < len(v):
                        m.poll(code)                    # mid-frame: nothing can leave because of it
            else:
                code = code_of(v)
    return dict(matched=len(frames), why='', used=used, model=m, stores=stores, cut=cut)


def whole_firmware(tmp):
    P = H.project(design=H.CORE_PROPORTIONAL)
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
          'interpreter, the compiled core controller, the two codec headers, unedited) builds with avr-gcc -Os -Wall -Wextra -Werror and fits the board: '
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
          'bits leaves the loop ON THE CORE, holding (status %s, design %r, enabled), with the next command %s'
          % (max(s_['output'] for s_ in by_design.get('general', [{'output': 0}])), by_design['general'][0]['measurement'],
             [s_['output'] for s_ in by_design['general'] if s_['enable']][-1], ', '.join(r[2] for r in commits if r[1] == 'program'),
             last['status'], last['design'], last['last_command_result']),
          commits[:3] == [('commit', 'ok', 'none'), ('commit', 'busy', 'none'), ('commit', 'ok', 'none')]
          and [r[2] for r in commits if r[1] == 'program'] == ['loop-frac-bits', 'loop-shape', 'loop-period']
          and any(s_['last_command_result'] == 'rejected-invalid' and 'design' not in s_ for s_ in states)
          and any(s_['last_command_result'] == 'rejected-invalid' and s_.get('setpoint') == 0.5 for s_ in states)
          and 'firm' in by_design and any(s_['enable'] and s_['setpoint'] == -0.5 for s_ in by_design['firm'])
          and len({s_['output'] for s_ in by_design['general'] if s_['enable']}) >= 2
          and sum(1 for a in answers if a['command_id'] == again_id) == 2
          and last['status'] == 'fault' and last['last_command_result'] == 'rejected-busy' and last['design'] == H.CORE['design']['name'] and last['enable']
          and last['setpoint'] == last['measurement'], (commits, last))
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


# ---------------------------------------------------------------- 2b. the core controller on the twin (cs-12d)
def core_scenario():
    """A build that HOLDS at restart. Proportional designs only (see scenario())."""
    ids, seqs = iter(range(1, 60000)), iter(range(1, 60000))
    ev, tags = [], {}
    cmd = lambda t, **k: ev.append((t, 'rx', H.DV.command_frame(H.SSPEC, next(seqs), dict(command_id=next(ids), **k), device_id=H.DEV_ID)))

    at, loads = {}, {}

    def part(t, tag, **k):
        tags[tag] = next(ids)
        ev.append((t, 'rx', LK.part_frame(H.PSPEC, next(seqs), dict(dict(command_id=tags[tag], design='', design_rev=0), **k), H.DEV_ID)))
        at[tags[tag]] = (t, len(ev[-1][2]))

    def load(t, name, gap=45):
        ps = VM.parts(H.IMG[name], '', H.DESIGNS[name]['name'], 3, next(ids))
        for _ in ps[1:]:
            next(ids)
        loads[name] = [p['command_id'] for p in ps]
        for p in ps:
            ev.append((t, 'rx', LK.part_frame(H.PSPEC, next(seqs), p, H.DEV_ID)))
            at[p['command_id']] = (t, len(ev[-1][2]))
            t += gap
        return t

    cmd(400, setpoint=0.5)                          # nothing was sent before this: the board came up holding on its core
    ev.append((700, 'adc', 3750))
    t = load(900, 'general')                        # a program arrives with the loop on (the core runs)
    part(t + 100, 'to_program', step='use-program')
    cmd(t + 250, setpoint=-0.5)
    ev.append((t + 400, 'adc', 1250))
    part(t + 550, 'to_core', step='use-core')
    t = load(t + 700, 'boom')
    part(t + 100, 'to_boom', step='use-program')
    cmd(t + 250, setpoint=1.0)                      # the arithmetic leaves 32 bits: the core holds
    cmd(t + 500, setpoint=0.0)                      # answered busy
    ev.append((t + 650, 'adc', 4000))
    ev.append((t + 850, 'reset', None))             # the board restarts with the axis somewhere else
    cmd(t + 1300, setpoint=0.25)
    tags['at'], tags['loads'], tags['reset_ms'] = at, loads, t + 850
    return ev, t + 1700, tags


# the drive's two pins in this build's HAL (ctl_app_drive: the direction pin, then the duty): ATmega328P I/O addresses
# PORTD 0x0B, OCR0A 0x27 (DS40002061B, register summary). PB0 is unused by this build: the direction pin is wired to it
# only so that the twin reports every change of the pin's driven level with its cycle (--wire); the firmware is unchanged.
DIR_PIN, DIR_WIRED_TO = 'PD7', 'PB0'
DRIVE_HAL = ('#define HAL_DIR_SET_HIGH() HAL_GPIO_SET_HIGH_PD7()', 'do { PORTD |= _BV(7); }',
             '#define HAL_DRIVE_PWM_SET_DUTY(level) HAL_PWM_SET_DUTY_PD6(level)', 'do { OCR0A = (uint8_t)((level)); }')
DRIVE_MARKS = {}


def drive_marks(d, _sym):
    """The flags that observe the drive in the core run, from the built ELF: the direction pin wired out (every change of
    its level, with the cycle), and the cycles from the one instruction that sets it high (sbi PORTD,7) to the one that
    writes a computed duty (out OCR0A from a register other than r1, the zero register the start-up write uses)."""
    lst = subprocess.run(['avr-objdump', '-d', 'fw.elf'], capture_output=True, text=True, timeout=120, cwd=d).stdout
    DRIVE_MARKS['sbi'] = [int(a, 16) for a in re.findall(r'^\s*([0-9a-f]+):\t[0-9a-f ]+\tsbi\t0x0b, 7\b', lst, re.M)]
    DRIVE_MARKS['out'] = [int(a, 16) for a, r_ in re.findall(r'^\s*([0-9a-f]+):\t[0-9a-f ]+\tout\t0x27, r(\d+)', lst, re.M) if r_ != '1']
    flags = ['--wire', '%s:%s' % (DIR_PIN, DIR_WIRED_TO)]
    if len(DRIVE_MARKS['sbi']) == 1 and len(DRIVE_MARKS['out']) == 1:
        flags += ['--fn-cycles', '0x%x:0x%x' % (DRIVE_MARKS['sbi'][0], DRIVE_MARKS['out'][0])]
    return flags


def whole_core(tmp):
    P = H.project(at_restart='hold', design=H.CORE_PROPORTIONAL)
    CN = H.CORE['design']['name']
    ev, end_ms, tags = core_scenario()
    got = twin(tmp, P, ev, end_ms, tag='core', extra=drive_marks)
    if 'error' in got:
        check('the project that holds at restart builds for the ATmega328P and runs on the twin', False, got['error'])
        return
    sc = got['scen']
    frames, rest = split(got['uart'])
    ex = explain(frames, ev, P, got['first_adc'])
    cut = ex['cut'][0] if ex['cut'] else b''
    free = sc['min_sp'] - got['bss_end'] if got['bss_end'] else None
    ends, every = answer_ends(frames, got['cycles'])
    MEASURED['sha'] = P['sha256']
    for tag, action in (('to_program', 'use-program'), ('to_core', 'use-core'), ('to_boom', 'use-program')):
        MEASURED['turn'].setdefault(action, []).append(turnaround(ends, tags['at'], tags[tag]))
    for name, cids in tags['loads'].items():
        MEASURED['load'][H.DESIGNS[name]['name']] = [turnaround(ends, tags['at'], c) for c in cids]
    after_reset = [e for e, _k in every if e > tags['reset_ms'] * MS]
    MEASURED['restart'] = (after_reset[0] - tags['reset_ms'] * MS) if after_reset else None
    # THE FIRST DRIVE AFTER THE RESET (restart-drive): the direction pin's first rise after the reset (only ctl_app_drive sets
    # it high, at every control period whose output is not negative; start-up sets it low), plus the cycles from that sbi to
    # the out that writes the duty, which the twin measured over every drive of the run (--fn-cycles)
    reset0 = tags['reset_ms'] * MS
    dir_edges = [e for e in got['edges'] if e['src'] == DIR_PIN]
    rise = next((e['cycle'] for e in dir_edges if e['v'] == 1 and e['cycle'] > reset0), None)
    fn = sc.get('fn_cycles') or {}
    gap = fn.get('min') if fn.get('n') and fn.get('min') == fn.get('max') else None       # the same on every drive: so on the first
    MEASURED['drive'] = (rise + gap - reset0) if rise is not None and gap is not None else None
    MEASURED['drive_seen'] = dict(rise=rise, gap=gap, fn=fn, reset0=reset0, marks=dict(DRIVE_MARKS),
                                  before=[e for e in dir_edges if rise is not None and e['cycle'] < rise][-1:],
                                  resets=[r_['cycle'] for r_ in (sc.get('resets') or {}).get('list', [])],
                                  wire=sc.get('wire'), conflict='wire-conflict' in got['facts'],
                                  hal=all(t_ in P['files']['polari_hal_atmega328p.h'] for t_ in DRIVE_HAL),
                                  ticks=P['core']['ticks'])
    check('the CORE CONTROLLER on the simulated chip, in the build that holds at restart: over %.1f s, with a program '
          'arriving while the loop runs, two changes of controller, a program that faults and a restart, every one of the '
          '%d whole frames the chip sent is EXACTLY the model\'s, byte for byte; what was left over (%d bytes) is the '
          'start of the frame the restart cut short; no byte lost by the receiver (%d); the stack reached down to %d, '
          '%s B above the static data in this run'
          % (end_ms / 1000.0, len(frames), len(rest), sc['watches'][0]['final'], sc['min_sp'], free),
          ex['matched'] == len(frames) and ex['used'] == len(ev) and len(frames) > 40 and sc['watches'][0]['final'] == 0
          and (not rest or cut.startswith(bytes(rest))) and free is not None and free > 64,
          (ex['matched'], len(frames), ex['why'], ex['used'], len(ev), len(rest), free))
    up = LK.Reader(device_id=H.DEV_ID).feed(got['uart'][:len(got['uart']) - len(rest)])
    states = [v for k, v in up if k == 'state']
    ans = {v['command_id']: v['result'] for k, v in up if k == 'answer'}
    names = []
    for s_ in states:
        if not names or names[-1] != s_.get('design'):
            names.append(s_.get('design'))
    first = states[0]
    flt = [s_ for s_ in states if s_['status'] == 'fault']
    after = states[next((i for i in range(1, len(states)) if states[i]['seq'] < states[i - 1]['seq']), 0):]     # the count starts again at a restart
    check('read back with the host\'s own reader: with NOTHING sent to it the chip\'s first report already shows the loop '
          'enabled on its core, holding (design %r, setpoint = measurement = %.4f rad, output %g V); it takes a setpoint '
          'and drives (%.3f V); the general program is committed with the loop on and use-program is answered %r; '
          'use-core %r; the program that faults leaves status %s on design %r, still enabled, the next setpoint %s; '
          'after the restart, with the converter\'s input moved meanwhile, the chip again reports the core holding where '
          'the axis now is (%.4f rad) and takes a setpoint. Never, in %d reports, is the loop reported off. Designs in '
          'order: %s'
          % (first['design'], first['setpoint'], first['output'], max(s_['output'] for s_ in states[:8]), ans.get(tags['to_program']),
             ans.get(tags['to_core']), flt[0]['status'], flt[0]['design'], flt[-1]['last_command_result'], after[0]['measurement'], len(states),
             ' > '.join(names)),
          first['design'] == CN and first['enable'] and first['setpoint'] == first['measurement'] and first['output'] == 0 and first['last_command_id'] == 0
          and ans.get(tags['to_program']) == 'ok' and ans.get(tags['to_core']) == 'ok' and ans.get(tags['to_boom']) == 'ok'
          and names == [CN, 'general', CN, 'boom', CN] and flt[0]['design'] == CN and flt[0]['enable'] and flt[-1]['last_command_result'] == 'rejected-busy'
          and all(s_['enable'] for s_ in states) and after[0]['design'] == CN and after[0]['status'] != 'fault'
          and after[0]['setpoint'] == after[0]['measurement'] and after[0]['measurement'] != flt[0]['measurement']
          and after[-1]['setpoint'] == 0.25 and after[-1]['last_command_result'] == 'applied', (first, ans, names, flt[:1], after[:1], after[-1]))


# ---------------------------------------------------------------- 3. the kept library on the twin (cs-12c)
CUT_AT = 40                              # the power goes as the chip begins its 40th byte write into slot 2


LIB_AT = {}                              # when each single part of the library scenario is sent, by its number


def library_scenario():
    """-> (events, end ms, ids {tag: command number}, the storage before the run). Proportional designs only (see scenario())."""
    ids, seqs = iter(range(1, 60000)), iter(range(1, 60000))
    ev, ID = [], {}
    cmd = lambda t, **k: ev.append((t, 'rx', H.DV.command_frame(H.SSPEC, next(seqs), dict(command_id=next(ids), **k), device_id=H.DEV_ID)))

    def part(t, tag, **k):
        ID[tag] = next(ids)
        ev.append((t, 'rx', LK.part_frame(H.PSPEC, next(seqs), dict(command_id=ID[tag], **k), H.DEV_ID)))
        LIB_AT[ID[tag]] = (t, len(ev[-1][2]))

    def keep(t, tag, name, slot, gap=45):
        ps = VM.parts(H.IMG[name], '', H.DESIGNS[name]['name'], 3, next(ids), slot=slot)
        for _ in ps[1:]:
            next(ids)
        ID[tag] = ps[-1]['command_id']
        for p in ps:
            ev.append((t, 'rx', LK.part_frame(H.PSPEC, next(seqs), p, H.DEV_ID)))
            t += gap
        return t - gap                                   # when the keep part goes

    SB = H.STORE['slot_bytes']
    mem = bytearray(b'\xff' * H.STORE['bytes'])
    worn = bytearray(bytes([FW.STORE_MARK]) + FW.slot_body('firm', H.IMG['firm']))
    worn[1 + 7 + len('firm') + 30] ^= 0x04               # slot 3 as if kept long ago, one bit of its program since changed
    mem[3 * SB:3 * SB + len(worn)] = worn
    n_w = lambda name: sum(1 for x in FW.slot_body(H.DESIGNS[name]['name'], H.IMG[name]) if x != 0xFF) + 1
    part(300, 'ask0', step='slot', slot=0)               # a report is leaving at this very moment: the question waits for the line
    part(450, 'ask3', step='slot', slot=3)
    part(550, 'sel3', step='select', slot=3)             # damaged: refused
    keep(700, 'k0', 'general', 0)
    part(1850, 'ask0b', step='slot', slot=0)
    part(1950, 'sel0', step='select', slot=0)
    cmd(2050, enable=True)
    cmd(2150, setpoint=0.5)
    ev.append((2300, 'adc', 3750))
    keep(2500, 'k1', 'firm', 1)                          # kept while the loop runs
    keep(3400, 'k0same', 'general', 0)                   # what the slot already holds
    part(3750, 'sel1_on', step='select', slot=1)
    cmd(3850, enable=False)
    part(3950, 'sel1', step='select', slot=1)
    cmd(4150, enable=True)
    cmd(4250, setpoint=-0.5)
    cmd(4550, enable=False)
    t = keep(4700, 'k2', 'general', 2)
    # the power goes while slot 2 is being written: as the chip begins the CUT_AT-th byte write of that store. The count
    # is of EVERY byte write since the start, so it also holds that the stores before it wrote exactly what the model says
    # (keeping again what slot 0 held: none)
    ev.append((t, 'reset', ('eeprom_write_byte', n_w('general') + n_w('firm') + CUT_AT)))
    part(t + 350, 'ask2', step='slot', slot=2)
    part(t + 450, 'ask1', step='slot', slot=1)
    part(t + 550, 'sel1r', step='select', slot=1)
    cmd(t + 650, enable=True)
    cmd(t + 850, setpoint=0.25)
    return ev, t + 1250, ID, mem


def whole_library(tmp):
    P = H.project(design=H.CORE_PROPORTIONAL)
    ev, end_ms, ID, mem0 = library_scenario()
    SB, DUMP = H.STORE['slot_bytes'], 64                 # the twin presets and reads out at most 64 bytes at a time, one read-out a run
    extra = ['--eeprom-dump', '0x%x:%d' % (2 * SB, DUMP)]
    for o in range(3 * SB, 3 * SB + 192, 64):
        extra += ['--eeprom-set', '0x%x=%s' % (o, bytes(mem0[o:o + 64]).hex())]
    got = twin(tmp, P, ev, end_ms, tag='lib', extra=extra)
    if 'error' in got:
        check('the kept library runs on the twin', False, got['error'])
        return
    sc = got['scen']
    resets = (sc.get('resets') or {}).get('list') or []
    if len(resets) != 1:
        check('the kept library on the twin: the chip was reset once, part-way through a store', False, resets)
        return
    # what left the chip before the reset and after it: the reset may have cut one frame short
    n_pre = sum(1 for c in got['cycles'] if c < resets[0]['cycle'])
    pre, cut = split(got['uart'][:n_pre])
    post, rest = split(got['uart'][n_pre:])
    frames = pre + post
    ex = explain(frames, ev, P, got['first_adc'], mem=bytearray(mem0))
    n_rx = sum(1 for e in ev if e[1] == 'rx')
    free = sc['min_sp'] - got['bss_end'] if got['bss_end'] else None
    was_sending = ex['cut'][0] if ex['cut'] else b''
    check('the kept library on the simulated chip (its EEPROM, written through the HAL\'s kept-storage operations): fed %d '
          'frames over %.1f s, with the power cut once while a slot was being written, every one of the %d whole frames the '
          'chip sent is EXACTLY the model\'s, byte for byte, with the events in their order and each of %d stores ending '
          'where the chip\'s did; the %d bytes the reset cut off are the start of the frame the model was sending then; no '
          'received byte was lost (%d), and the stack reached down to %d, leaving %s B above the static data in this run'
          % (n_rx, end_ms / 1000.0, len(frames), ex['stores'], len(cut), sc['watches'][0]['final'], sc['min_sp'], free),
          ex['matched'] == len(frames) and ex['used'] == len(ev) and not rest and sc['watches'][0]['final'] == 0
          and ex['stores'] == 3 and bytes(was_sending).startswith(bytes(cut)) and len(cut) < len(was_sending)
          and free is not None and free > 64,
          (ex['matched'], len(frames), ex['why'], ex['used'], len(ev), len(rest), len(cut), len(was_sending), free))
    try:
        library_read_back(got, pre, len(cut), post, ev, ID, sc, resets[0]['cycle'])
    except (IndexError, KeyError, ValueError, TypeError, ZeroDivisionError) as exc:    # an answer the checks below read is not there
        check('the kept library, read back from the chip\'s bytes', False, repr(exc))


def library_read_back(got, pre, n_cut, post, ev, ID, sc, reset_cycle):
    at, timed = 0, []
    rd = LK.Reader(device_id=H.DEV_ID)
    for part_, skip in ((pre, n_cut), (post, 0)):
        for f in part_:
            for kind, vals in rd.feed(f):
                timed.append((got['cycles'][at], kind, vals))
                if kind == 'answer' and vals['command_id'] in (ID['sel0'], ID['sel1']) and vals['result'] == 'ok':
                    MEASURED['turn'].setdefault('select', []).append((got['cycles'][at + len(f) - 1] - LIB_AT[vals['command_id']][0] * MS,
                                                                     LIB_AT[vals['command_id']][1], len(f)))
            at += len(f)
        at += skip
    ans = {}
    for t, kind, v in timed:
        if kind == 'answer':
            ans.setdefault(v['command_id'], []).append(v)
    A = lambda tag: ans.get(ID[tag], [])
    R = lambda tag: [v['result'] for v in A(tag)]
    states = [(t, v) for t, kind, v in timed if kind == 'state']
    after = [v for t, v in states if t > reset_cycle]
    ee = bytes.fromhex(sc['eeprom']['at_exit'])
    bg = FW.slot_body('general', H.IMG['general'])
    part2 = ee[1:]
    n2 = sum(1 for x in part2 if x != 0xFF)
    check('read back from those bytes: an empty slot reads %r (asked while a report was leaving: answered once the line was '
          'free); the slot preset as kept long ago with one bit of its program since changed still names its design (%r) '
          'but a select of it is answered %r (%s) and nothing runs; the general controller is kept in slot 0 (%s) and read '
          'back from it (%r rev %d); selected, enabled and sent to 0.5 rad it drives; the firm one is kept in slot 1 WHILE '
          'the loop runs; keeping again what slot 0 holds is answered %s; a select with the loop on is %r, off %r. After '
          'the power is cut the chip restarts with no program, slot 2 reads %r, slot 1 reads %r, and selecting it runs the '
          'firm controller (setpoint %.2f) with no program sent since the restart'
          % (R('ask0')[0], A('ask3')[0].get('design'), R('sel3')[0], A('sel3')[0]['reason'], ' then '.join(R('k0')), A('ask0b')[0].get('design'),
             A('ask0b')[0].get('design_rev'), ' then '.join(R('k0same')), R('sel1_on')[0], R('sel1')[0], R('ask2')[0], A('ask1')[0].get('design'),
             after[-1]['setpoint']),
          R('ask0') == ['empty'] and A('ask3')[0].get('design') == 'firm' and R('sel3') == ['damaged'] and A('sel3')[0]['reason'] == 'checksum'
          and R('k0') == ['storing', 'ok'] and (A('ask0b')[0].get('design'), A('ask0b')[0].get('design_rev')) == ('general', 3) and R('sel0') == ['ok']
          and R('k1') == ['storing', 'ok'] and R('k0same') == ['storing', 'ok'] and R('sel1_on') == ['busy'] and R('sel1') == ['ok']
          and R('k2') == [] and 'design' not in after[0] and after[0]['seq'] == 1 and R('ask2') == ['empty']
          and A('ask1')[0].get('design') == 'firm' and R('sel1r') == ['ok'] and after[-1].get('design') == 'firm' and after[-1]['enable']
          and after[-1]['setpoint'] == 0.25 and any(v.get('design') == 'general' and v['enable'] and v['output'] > 0 for _t, v in states),
          (R('ask0'), A('ask3'), A('sel3'), R('k0'), R('k1'), R('k0same'), R('sel1'), R('k2'), after[:1], R('ask2'), A('ask1'), after[-1]))
    check('the slot whose writing was cut short, read out of the simulated chip\'s EEPROM at the end (its first %d bytes; the '
          'twin reads out no more in a run): %d bytes of it had been written, each the right one, the rest still erased, '
          'and its MARK IS NOT SET, so it can never be taken for a program. That count is exactly one less than the write '
          'the reset was set to fall on (the %dth of that store, counted from the first byte write of the run), so the '
          'stores before it wrote exactly the bytes the model says: one a byte that differed from the erased storage, and '
          'NONE for keeping again what a slot already held. After the restart the chip wrote nothing (its count reads %d): '
          'asking and selecting cost the storage no wear'
          % (len(ee), n2, CUT_AT, sc['watches'][1]['final']),
          len(ee) == 64 and ee[0] == 0xFF and n2 == CUT_AT - 1 and all(x in (0xFF, y) for x, y in zip(part2, bg))
          and sc['watches'][1]['final'] == 0, (n2, ee.hex(), sc['watches']))


PROFILE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'custom', 'timing_profiles', 'atmega328p-bench-loop.json')


def whole_carry(tmp):
    """The cases' own core (with integral action) on the chip, and the steady load handed on at a change of source
    (cs-15). The sensor is held at one voltage, so an error asked for does not go away: the core's integral part builds up
    until its output is at its limit, and from then on nothing depends on the period an event landed in. The LAST report
    of each stretch (core, program, core again) is held to the model's."""
    P = H.project(at_restart='hold')
    ids, seqs = iter(range(1, 60000)), iter(range(1, 60000))
    ev = [(400, 'rx', H.DV.command_frame(H.SSPEC, next(seqs), dict(command_id=next(ids), setpoint=0.2), device_id=H.DEV_ID))]
    t = 2000
    ps = VM.parts(H.IMG['general'], '', H.DESIGNS['general']['name'], 3, next(ids))
    for p in ps:
        ev.append((t, 'rx', LK.part_frame(H.PSPEC, next(seqs), dict(p, command_id=next(ids)), H.DEV_ID)))
        t += 45
    for step in ('use-program', 'use-core'):
        t += 500
        ev.append((t, 'rx', LK.part_frame(H.PSPEC, next(seqs), dict(command_id=next(ids), design='', design_rev=0, step=step), H.DEV_ID)))
    end_ms = t + 500
    got = twin(tmp, P, ev, end_ms, tag='carry')
    if 'error' in got:
        check('the project with the integral core builds for the ATmega328P and runs on the twin', False, got['error'])
        return
    code = code_of(got['first_adc'])
    m = LK.DeviceModel(H.KNOBS, H.CAPS, P['scale'], P['link'], store=P['store'], core=P['core'], held=True, code=code)
    sent = bytearray()
    for ms in range(end_ms):
        for _t, _k, v in (e for e in ev if e[0] == ms):
            for o_ in range(0, len(v), 32):             # as on the chip: the main loop runs while a frame arrives
                m.rx(v[o_:o_ + 32])
                sent += m.poll(code)
        m.tick()
        sent += m.poll(code)

    def stretches(data):
        """The last report of each stretch of reports that name the same design, in order -> [(design, report)]."""
        out = []
        for k, v in LK.Reader(device_id=H.DEV_ID).feed(bytes(data)):
            if k == 'state':
                if out and out[-1][0] == v.get('design'):
                    out[-1] = (v.get('design'), v)
                else:
                    out.append((v.get('design'), v))
        return out
    frames, _rest = split(got['uart'])
    chip, model = stretches(b''.join(frames)), stretches(sent)
    same = lambda a, b: all(a[1].get(f) == b[1].get(f) for f in set(a[1]) | set(b[1]) if f != 'seq')
    from board.custom import build as board_build
    flash_max, ram_max, _cite = board_build.limits('arduino-uno-r3')
    sc = got['scen']
    free = sc['min_sp'] - got['bss_end'] if got['bss_end'] else None
    CN, full = H.CORE['design']['name'], H.DRIVE['value_at_full_duty']
    o = [c[1]['output'] for c in chip] + [None] * 3
    check('THE STEADY LOAD IS CARRIED ON THE CHIP (cs-15), in the cases\' own build (the core with integral action, holding at '
          'restart: flash %d of %d B, static RAM %d of %d B, the stack %s B above the static data): with the sensor held at one '
          'voltage and a setpoint 0.2 rad from it, the core\'s integral part builds up until one more period of it would pass the '
          'limit and stops there (output %.4f V of %.1f); '
          'use-program hands its integral part on and the proportional program, from rest with no error, drives exactly that '
          '(%.4f V); use-core hands the same carry back (%.4f V). The last report of each of the %d stretches (%s) is the '
          'model\'s in every field but its count'
          % (got['flash'], flash_max, got['ram'], ram_max, free, o[0] or 0, full, o[1] or 0, o[2] or 0,
             len(chip), ' > '.join(c[0] or '(none)' for c in chip)),
          [c[0] for c in chip] == [CN, 'general', CN] and len(model) == 3 and all(same(a, b) for a, b in zip(chip, model))
          and full - 0.05 < o[0] <= full and 1.0 < o[1] < full and o[2] == o[1] and chip[1][1]['setpoint'] == chip[1][1]['measurement']
          and got['flash'] <= flash_max and got['ram'] <= ram_max and free is not None and free > 64 and sc['watches'][0]['final'] == 0,
          (chip, model, got['flash'], got['ram'], free))


def whole_silence(tmp):
    """The host goes silent (cs-19), on the chip: the build stated to turn its loop off after LINK_STOPS' number of control
    periods with no frame for this board. What it sends depends on HOW MANY periods have run, so explain() (which applies
    an event only when the next frame needs it, and knows no time) cannot hold it: the model is run in time instead, a tick
    each millisecond with each frame at the millisecond it is given to the chip, as in whole_carry(). Both count periods
    from the use-core frame; every later frame is given HALF A PERIOD after that phase, so it is whole on the chip before
    its next period and heard in the same period by chip and model. A PROPORTIONAL core (see scenario())."""
    P = H.project(link=H.LINK_STOPS, design=H.CORE_PROPORTIONAL)
    QN, per_ms = P['link']['host_silence_periods'], P['core']['ticks'] * 1000.0 / H.KNOBS['tick_hz']
    ids, seqs = iter(range(1, 60000)), iter(range(1, 60000))
    ev, cid, at_ms = [], {}, {}

    def cmd(t, tag, dev=H.DEV_ID, **k):
        cid[tag], at_ms[tag] = next(ids), t
        ev.append((t, 'rx', H.DV.command_frame(H.SSPEC, next(seqs), dict(command_id=cid[tag], **k), device_id=dev)))
        return ev[-1][2]
    U, half = 400, int(per_ms / 2)
    ev.append((U, 'rx', LK.part_frame(H.PSPEC, next(seqs), dict(command_id=next(ids), design='', design_rev=0, step='use-core'), H.DEV_ID)))
    cmd(U + 200 + half, 'on1', enable=True)                 # then left alone
    cmd(U + 1100 + half, 'on2', enable=True)
    keep = cmd(U + 1200 + half, 'keep', setpoint=0.5)
    REPEAT = 30                                     # the scenario's choice: the last command again every 30 periods, 8 times
    for k in range(1, 9):
        ev.append((at_ms['keep'] + int(k * REPEAT * per_ms), 'rx', keep))
    last_keep = at_ms['keep'] + int(8 * REPEAT * per_ms)
    for k in range(1, 4):                           # a frame for another board every 20 periods: not the host
        cmd(last_keep + int(k * 20 * per_ms), 'other%d' % k, dev=H.DEV_ID + 1, setpoint=0.25)
    cmd(last_keep + int(2 * QN * per_ms), 'on3', enable=True)
    end_ms = at_ms['on3'] + int(QN * per_ms / 2)
    got = twin(tmp, P, ev, end_ms, tag='silence')
    if 'error' in got:
        check('the project that stops when its host is silent builds for the ATmega328P and runs on the twin', False, got['error'])
        return
    code = code_of(got['first_adc'])
    m = LK.DeviceModel(H.KNOBS, H.CAPS, P['scale'], P['link'], store=P['store'], core=P['core'], held=True, code=code)
    sent = bytearray()
    for ms in range(end_ms):
        for _t, _k, v in (e for e in ev if e[0] == ms):
            for o_ in range(0, len(v), 32):             # as on the chip: the main loop runs while a frame arrives
                m.rx(v[o_:o_ + 32])
                sent += m.poll(code)
        m.tick()
        sent += m.poll(code)
    frames, rest = split(got['uart'])
    model_frames, _r = split(bytes(sent))
    rd, at, seen = LK.Reader(device_id=H.DEV_ID), 0, []      # (ms the frame began leaving the chip, kind, values)
    for f in frames:
        for kind, vals in rd.feed(f):
            seen.append((got['cycles'][at] / float(MS), kind, vals))
        at += len(f)
    states = [(t, v) for t, k, v in seen if k == 'state']
    offs = [i for i in range(1, len(states)) if states[i - 1][1]['enable'] and not states[i][1]['enable']]
    ons = [i for i in range(1, len(states)) if not states[i - 1][1]['enable'] and states[i][1]['enable']]     # on1, on2, on3
    off1, off2 = (states[offs[0]] if offs else (0, {})), (states[offs[1]] if len(offs) > 1 else (0, {}))
    p_off1, p_off2 = (off1[0] - at_ms['on1']) / per_ms, (off2[0] - last_keep) / per_ms
    run2 = [s_ for t, s_ in states if at_ms['on2'] < t < off2[0]]
    p_run2 = (states[offs[1] - 1][0] - at_ms['on2']) / per_ms if len(offs) > 1 else 0
    others = [t for t, kind, _v in ev if kind == 'rx' and last_keep < t < off2[0]]       # given before it was reported off
    within = lambda p: QN - 1 <= p <= QN + P['link']['report_every'] + 1   # given inside a period, off after QN; shown by the next report
    check('THE HOST GOES SILENT, ON THE SIMULATED CHIP (cs-19), in the build stated to stop after %d control periods (%g ms) with '
          'no frame for it: turned on (on its core) and left alone, its first report with the loop off began leaving %.1f ms '
          '(%.1f periods) after the turn-on was given to it, saying enable false, status %s, last command %r. Turned on again and '
          'sent its last command again, the same bytes, every %d periods, it stays on for %.1f periods (%d reports, every one '
          'enabled, last command %r); with then only frames for another board (%d of them before it was reported off) it goes '
          'off %.1f periods after the last of its own frames; turned on once more, it runs (%d reports since, enabled). Flash %d B, '
          'static RAM %d B; no byte lost by the receiver (%d)'
          % (QN, QN * per_ms, off1[0] - at_ms['on1'], p_off1, off1[1].get('status'), off1[1].get('last_command_result'), REPEAT,
             p_run2, len(run2), run2[-1]['last_command_result'] if run2 else None, len(others), p_off2,
             len(states) - ons[-1] if ons else 0, got['flash'], got['ram'], got['scen']['watches'][0]['final']),
          len(offs) == 2 and len(ons) == 3 and within(p_off1) and within(p_off2) and off1[1]['status'] == 'idle'
          and off1[1]['last_command_result'] == 'applied' and p_run2 > 8 * REPEAT and run2 and all(s_['enable'] for s_ in run2)
          and all(s_['last_command_result'] == 'applied' and s_['last_command_id'] == cid['keep'] for s_ in run2[2:])
          and len(others) >= 2 and states[ons[2]][0] > at_ms['on3'] and all(s_['enable'] for _t, s_ in states[ons[2]:])
          and got['scen']['watches'][0]['final'] == 0,
          (offs, ons, p_off1, p_off2, p_run2, len(others), off1[1], states[-1]))
    check('and the chip\'s bytes over that run are EXACTLY the model\'s (control_vm_link.DeviceModel built with this project\'s '
          'link, host_silence_periods %r, run a tick a millisecond with the %d frames at the times they were given): all %d '
          'whole frames, byte for byte, and the %d bytes left over at the end of the run are the start of the model\'s next; '
          'the model turned the loop off %d times for it, as the chip\'s reports show'
          % (m.link['host_silence_periods'], len(ev), len(frames), len(rest), m.silenced),
          m.link['host_silence_periods'] == QN == H.LINK_STOPS['host_silence_periods'] and bytes(sent).startswith(got['uart'])
          and model_frames[:len(frames)] == frames and len(model_frames) - len(frames) <= 1 and m.silenced == 2 == len(offs)
          and len(frames) > 40 and '#define CTL_LINK_SILENCE_PERIODS %dUL' % QN in P['files']['ctl_app_cfg.h'],
          (len(frames), len(model_frames), len(rest), m.silenced,
           next((i for i, (a_, b_) in enumerate(zip(frames, model_frames)) if a_ != b_), None)))


def timing_profile():
    """The runs above, as the build's TIMING PROFILE (cs-13), held against the one kept in the repository."""
    from controlspace.custom import control_timing as TM
    M = MEASURED
    sec = lambda cyc: cyc / float(F_CPU)
    on = 'simavr ATmega328P at %d Hz, cycle counts' % F_CPU
    turn = ('from the frame being given to the chip\'s serial input to the last byte of its answer leaving, at %d baud; '
            'the worst of %%d in the run' % H.KNOBS['baud'])
    T = []
    for name, ti, tc, ti0, tc0 in M['step']:
        rb = 'measured: the best and the worst period of the run'
        T.append(TM.entry('step', sec(ti), 'worst period of the run on %s; the interpreter alone, without the loop around it' % on, name, 'interpreted', ti,
                          sec(ti0), sec(ti), rb))
        T.append(TM.entry('step', sec(tc), 'worst period of the run on %s; the same design compiled, alone' % on, name, 'compiled', tc, sec(tc0), sec(tc), rb))
    baud, rpt = H.KNOBS['baud'], M['report_bytes']
    simple = M['turn'].get('use-core', []) + M['turn'].get('use-program', [])
    wire = lambda rq, an: (rq + an) * 10.0 / baud
    proc = min(sec(c) - wire(rq, an) for c, rq, an in simple)       # the time that is not bytes on the wire, on the simplest action
    est = ('estimated from byte counts (control_timing.wire_range): request + answer bytes at %d baud, 10 bits a byte, plus %.3f ms '
           'of processing (the least left over on use-core / use-program in this run), at most one %d-byte report in the way; '
           'widened to hold what was measured' % (baud, proc * 1e3, rpt))

    def ranged(action, got, design=''):
        """One request-and-answer action from its measured samples [(cycles, request bytes, answer bytes)]."""
        lo = min(TM.wire_range(rq, an, baud, proc, rpt)[0] for _c, rq, an in got)
        hi = max(TM.wire_range(rq, an, baud, proc, rpt)[1] for _c, rq, an in got)
        lo, hi, out = TM.widened(lo, hi, [sec(c) for c, _r, _a in got])
        worst = max(c for c, _r, _a in got)
        return TM.entry(action, sec(worst), turn % len(got), design, '', worst, lo, hi, est + ('; %d of %d measured lay outside the estimate' % (out, len(got))))
    parts = [x for xs in M['load'].values() for x in xs]
    if parts:
        T.append(ranged('part', parts))
    for d in sorted(M['load']):
        got = M['load'][d]
        lo = sum(TM.wire_range(rq, an, baud, proc, rpt)[0] for _c, rq, an in got)
        hi = sum(TM.wire_range(rq, an, baud, proc, rpt)[1] for _c, rq, an in got)
        tot = sum(c for c, _r, _a in got)
        lo, hi, out = TM.widened(lo, hi, [sec(tot)])
        T.append(TM.entry('load', sec(tot), 'the %d parts of this program, each %s, one sent when the last was answered '
                          '(a sum of measured parts, not one measured load)' % (len(got), (turn % 1).split(';')[0]), d, '', tot, lo, hi,
                          est + ' (summed over the parts); the measured sum lay %s the estimate' % ('outside' if out else 'inside')))
    for a in ('select', 'use-core', 'use-program'):
        if M['turn'].get(a):
            T.append(ranged(a, M['turn'][a]))
    if M['restart']:
        T.append(TM.entry('restart-hold', sec(M['restart']), 'from the reset to the last byte of the first report leaving (a build that holds at '
                          'restart; the loop holds from before that report), on %s; one measurement, no range' % on, cycles=M['restart']))
    if M['drive']:
        T.append(TM.entry('restart-drive', sec(M['drive']), 'from the reset to the holding loop\'s first drive (a build that holds at restart; '
                          'the same run and build as restart-hold): the reset is the cycle it was asked at, the end is the cycle the duty '
                          'register (OCR0A) is written by the first control period after it, observed as the first rise of the drive\'s '
                          'direction pin PD7 after the reset (the twin wired it out and stamped each change of its level with its cycle; only '
                          'the drive sets it high, start-up sets it low) plus the %d cycles from that pin write to the duty write, which the '
                          'twin measured as the same on all %d drives of the run that set the pin high; the duty takes effect at the pin from the next PWM cycle '
                          '(OCR0A is double-buffered), not in this number; on %s; one measurement, no range'
                          % (M['drive_seen']['gap'], M['drive_seen']['fn']['n'], on), cycles=M['drive']))
    T.append(TM.entry('keep', None, 'not measured: the simulated chip finishes a write to its kept storage at once, a real one does not'))
    P = H.project(at_restart='hold', design=H.CORE_PROPORTIONAL)
    prof = TM.profile('atmega328p-bench-loop', None, None, None, 'atmega328p',
                      dict(f_cpu_hz=F_CPU, tick_hz=H.KNOBS['tick_hz'], baud=H.KNOBS['baud'], frac_bits=H.KNOBS['frac_bits'], caps=H.CAPS,
                           name_max=H.LINK['name_max'], core_design=H.CORE['design']['name'], at_restart='hold', project_sha256=P['sha256']),
                      T, None, on,
                      'the selftest\'s bench build; not bound to an arm. The step timings are of the selftest\'s own designs. One run each: '
                      'an answer that has to wait for a report leaving takes longer than these. The hash names the build that holds at '
                      'restart (use-core, use-program, part, load, restart-hold); select was measured on the same files built to '
                      'come up off, the steps on the interpreter and the compiled design alone. The link actions were measured with a '
                      'PROPORTIONAL core compiled in (the frame-exact scenarios need one); the core with integral action is a few more '
                      'operations at a change of source, not measured here.')
    out = os.environ.get('CONTROL_TIMING_OUT')
    if out:
        with open(out, 'w') as f:
            json.dump(prof, f, indent=1, sort_keys=True)
    try:
        kept = TM.load_file(PROFILE_FILE)
    except (OSError, ValueError) as e:
        kept = dict(error=str(e))
    acts = sorted({t['action'] for t in T if t['seconds'] is not None})
    swp = TM.swap(prof, H.DESIGNS['general']['name'], 'load')
    check('THE TIMING PROFILE of this build (cs-13), from the runs above: %d timings over the actions %s; e.g. a swap to the '
          'general controller over the link takes %.1f ms, %.1f of them held by the core, one out of the kept library %.1f ms, '
          'and a restart is reported holding after %.1f ms; a keep is listed as NOT measured. Each link action also carries a '
          'shortest and a longest time estimated from its byte counts (%.2f ms of processing left over on the simplest '
          'action; a %d-byte report in the way at most), each step its best and worst period. It equals, number for number, the '
          'profile kept in the repository (custom/timing_profiles/atmega328p-bench-loop.json), which names this build by the '
          'hash of its files: a change to the firmware fails here until the profile is measured again (CONTROL_TIMING_OUT=<file>)'
          % (len(T), ', '.join(acts), swp['total_s'] * 1e3, swp['hold_s'] * 1e3, TM.swap(prof, '', 'select')['total_s'] * 1e3,
             TM.seconds(prof, 'restart-hold') * 1e3, proc * 1e3, rpt),
          kept == prof and len(M['step']) == 4 and set(acts) == set(TM.ACTIONS) - {'keep'} and TM.find(prof, 'keep')['seconds'] is None
          and all(t['min_seconds'] is not None for t in T if t['action'] not in ('keep', 'restart-hold', 'restart-drive')) and 0 < proc < 0.01,
          'kept profile differs' if 'error' not in kept else kept['error'])


def restart_drive():
    """From the reset to the first drive of the holding loop, against the reset to the first report (restart-hold): the
    time a host-side model may count as 'nothing drives the joint' is the first, not the second."""
    M, D = MEASURED, MEASURED.get('drive_seen') or {}
    per = D.get('ticks', 0) * F_CPU // H.KNOBS['tick_hz']            # one core period in cycles, from the build's numbers
    ms = lambda c: (c or 0) * 1e3 / F_CPU
    before = D.get('before') or [{}]
    check('RESTART TO DRIVE, in the build that holds at restart (the same run as restart-hold): reset at cycle %s, the holding '
          'loop first drove its actuator %s cycles (%.3f ms) after it: the direction pin %s first rose at reset + %s cycles '
          '(it was low before: its last change was to %s at cycle %s) and the duty register was written %s cycles later (the '
          'same on all %s drives of the run that set the pin high); the first report\'s last byte left %s cycles (%.3f ms) after the reset. So the '
          'core was driving the joint for %.3f ms of the %.3f ms a restart takes to be reported; 0 < restart-drive <= restart-hold'
          % (D.get('reset0'), M['drive'], ms(M['drive']), DIR_PIN, (D['rise'] - D['reset0']) if D.get('rise') else None, before[0].get('v'),
             before[0].get('cycle'), D.get('gap'), (D.get('fn') or {}).get('n'), M['restart'], ms(M['restart']),
             ms((M['restart'] or 0) - (M['drive'] or 0)), ms(M['restart'])),
          M['drive'] is not None and M['restart'] is not None and 0 < M['drive'] <= M['restart']
          and D['hal'] and len(D['marks'].get('sbi', [])) == 1 and len(D['marks'].get('out', [])) == 1 and not D['conflict']
          # the one reset, at the cycle asked or at the end of the instruction under way then (an AVR instruction takes at most
          # 4 cycles; both times are counted from the cycle ASKED, so they are at most that much long)
          and len(D['resets']) == 1 and 0 <= D['resets'][0] - D['reset0'] <= 4
          and before[0].get('v') == 0 and before[0]['cycle'] < D['reset0'] + per            # low going in: no rise missed
          and M['drive'] >= per,                                     # not before the core's first period could come due
          D)


have = shutil.which('avr-gcc') and shutil.which('simavr') and shutil.which('polari-avr-twin')
if not have:
    print('SKIPPED no avr-gcc / simavr / polari-avr-twin here: run this in the board engines image (see the top of this file)')
else:
    tmp = tempfile.mkdtemp(prefix='ctl-vm-avr-')
    try:
        interpreter_alone(tmp)
        whole_firmware(tmp)
        whole_core(tmp)
        whole_library(tmp)
        whole_carry(tmp)
        whole_silence(tmp)
        timing_profile()
        restart_drive()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    print('%d/%d checks passed' % (sum(ok), len(ok)))
    return 0 if all(ok) and have else 1


if __name__ == '__main__':
    sys.exit(main())
