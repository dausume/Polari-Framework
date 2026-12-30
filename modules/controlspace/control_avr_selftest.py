"""Selftest: the generated fixed-point C on an 8-bit AVR (cs-3a). Builds it for the ATmega328P with avr-gcc, measures
its size, runs it on simavr, and compares every output with the integer model, bit for bit; the time of one control
period is read from the simulated chip's own Timer1. Needs avr-gcc and simavr (the board engines image):

  from the repo root, capped and with no network:
    docker run --rm --memory 2g --memory-swap 2g --cpus 2 --network none -v "$PWD":/src:ro -w /src/modules \
      prf-board-engines:trixie sh -c 'PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=.:.. python3 -m controlspace.control_avr_selftest'
"""
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace

from controlspace.custom import control_fixed as FX
from controlspace.custom import control_sim as CS

ok = []
F_CPU = 16000000          # the Uno's crystal (board.custom.board_uno); used for the UART divisor and to turn ticks into time
PRESCALE = 8              # Timer1 clk/8: 16-bit ticks of 8 CPU cycles, so one read spans up to 524 280 cycles


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


def design(name, nodes, period=0.01):
    rows = [SimpleNamespace(name=n, design_name=name, kind=k, params_json=json.dumps(p), inputs_json=json.dumps(i))
            for n, k, p, i in nodes]
    return CS.design_specs(SimpleNamespace(objectTables={
        'ControlDesign': {name: SimpleNamespace(name=name, period_s=period)},
        'ControlNode': {r.name: r for r in rows}}), name)


PID = design('pid', [('sp', 'setpoint', dict(lo=-1.0, hi=1.0, unit='rad'), []),
                     ('y', 'measurement', dict(unit='rad'), []),
                     ('err', 'sum', dict(signs=[1, -1]), ['sp', 'y']),
                     ('pid', 'pid', dict(kp=20.0, ki=40.0, kd=2.0, out_min=-5.0, out_max=5.0), ['err']),
                     ('out', 'output', dict(actuator='drive', unit='N m'), ['pid'])])
EVERY = design('every', [
    ('sp', 'setpoint', dict(lo=-2.0, hi=2.0, unit='rad'), []),
    ('y', 'measurement', dict(unit='rad'), []),
    ('ff', 'feedforward', dict(unit='N m'), []),
    ('sp-rate', 'rate_limit', dict(per_s=3.0), ['sp']),
    ('y-filt', 'lowpass', dict(tau_s=0.03), ['y']),
    ('err', 'sum', dict(signs=[1, -1]), ['sp-rate', 'y-filt']),
    ('err-db', 'deadband', dict(width=0.004), ['err']),
    ('pid', 'pid', dict(kp=12.5, ki=30.0, kd=0.8, n=40.0, out_min=-4.0, out_max=4.0), ['err-db']),
    ('ff-g', 'gain', dict(k=0.731), ['ff']),
    ('err-q', 'gain', dict(k=0.25), ['err']),
    ('total', 'sum', dict(signs=[1, 1, -1]), ['pid', 'ff-g', 'err-q']),
    ('lim', 'limit', dict(lo=-3.5, hi=3.5), ['total']),
    ('out', 'output', dict(actuator='drive', unit='N m'), ['lim'])])

MAIN = r'''
#include <avr/io.h>
#include <avr/interrupt.h>
#include <avr/pgmspace.h>
#include <avr/sleep.h>
#include <stdlib.h>
#include "%(name)s_ctl.h"

#define N_PERIODS %(n)d
static const int32_t vectors[N_PERIODS][%(up)s_N_IN] PROGMEM = {
%(vectors)s
};

static void put(char c) { while (!(UCSR0A & (1 << UDRE0))) { } UDR0 = c; }
static void put_long(long v) { char b[12]; char *p = b; ltoa(v, b, 10); while (*p) put(*p++); }

int main(void)
{
    static %(name)s_ctl_t s;
    int32_t in[%(up)s_N_IN], out[%(up)s_N_OUT];
    uint16_t k, t0, t1, tmin = 0xFFFFu, tmax = 0;
    uint8_t i, o;
    UCSR0A = (1 << U2X0);
    UBRR0 = (uint16_t)(%(f_cpu)luUL / 8UL / 115200UL - 1UL);
    UCSR0B = (1 << TXEN0);
    UCSR0C = (1 << UCSZ01) | (1 << UCSZ00);
    TCCR1A = 0;
    TCCR1B = (1 << CS11);                 /* clk / 8 */
    %(name)s_ctl_reset(&s);
    for (k = 0; k < N_PERIODS; k++) {
        for (i = 0; i < %(up)s_N_IN; i++) in[i] = (int32_t)pgm_read_dword(&vectors[k][i]);
        t0 = TCNT1;
        o = %(name)s_ctl_step(&s, in, out);
        t1 = TCNT1;
        t1 = (uint16_t)(t1 - t0);
        if (t1 < tmin) tmin = t1;
        if (t1 > tmax) tmax = t1;
        put('O');
        for (i = 0; i < %(up)s_N_OUT; i++) { put(' '); put_long((long)out[i]); }
        put(' '); put_long((long)o); put('\n');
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


def vectors(prog, n, amp, seed):
    rnd, rows, hold = random.Random(seed), [], [0] * len(prog['inputs'])
    for i in range(n - 2):
        if i % 23 == 0:
            a = amp if rnd.random() < 0.5 else max(1, amp // 200)
            hold = [rnd.randint(-a, a) for _ in prog['inputs']]
        rows.append([h + rnd.randint(-3, 3) for h in hold])
    big = [2147483647 if i % 2 == 0 else -2147483647 for i in range(len(prog['inputs']))]
    return rows + [big, [-b for b in big]]


def model(prog, rows):
    fx, out = FX.FixedController(prog), []
    for r in rows:
        o = fx.step_counts(dict(zip(prog['inputs'], r)))
        out.append([o[prog['nodes'][n]['actuator']] for n in prog['outputs']] + [int(fx.overflow)])
    return out


def run_avr(prog, rows, tmp):
    name = FX._ident(prog['name'])
    d = os.path.join(tmp, '%s-%d' % (name, prog['frac_bits']))
    os.makedirs(d)
    open(os.path.join(d, name + '_ctl.h'), 'w').write(FX.render_c(prog))
    vec = ',\n'.join('    {' + ', '.join('%dL' % v for v in r) + '}' for r in rows)
    open(os.path.join(d, 'main.c'), 'w').write(MAIN % dict(name=name, up=name.upper(), n=len(rows), vectors=vec,
                                                         f_cpu=F_CPU))
    elf = os.path.join(d, 'fw.elf')
    b = subprocess.run(['avr-gcc', '-mmcu=atmega328p', '-DF_CPU=%dUL' % F_CPU, '-std=c99', '-Os', '-Wall', '-Wextra',
                        '-Werror', '-o', elf, os.path.join(d, 'main.c')], capture_output=True, text=True, timeout=300)
    if b.returncode:
        return dict(error='build: ' + b.stderr[-1500:])
    sz = subprocess.run(['avr-size', '-A', elf], capture_output=True, text=True, timeout=60).stdout
    sec = {m.group(1): int(m.group(2)) for m in re.finditer(r'^\.(text|data|bss)\s+(\d+)', sz, re.M)}
    # the step function alone: the same build without the vectors is not separable, so the vector table is subtracted
    try:
        r = subprocess.run(['simavr', '-m', 'atmega328p', '-f', str(F_CPU), elf], capture_output=True, text=True,
                           timeout=300)
        raw = r.stdout + r.stderr
    except subprocess.TimeoutExpired as e:
        raw = (e.stdout or b'').decode('utf-8', 'replace') if isinstance(e.stdout, bytes) else (e.stdout or '')
        return dict(error='simavr did not stop within 300 s', raw=raw[-500:])
    clean = re.sub(r'\x1b\[[0-9;]*m', '', raw)
    outs = [[int(t) for t in m.group(1).split()] for m in re.finditer(r'O ((?:-?\d+ ?)+)\.{0,2}\s*$', clean, re.M)]
    t = re.search(r'T (\d+) (\d+)', clean)
    return dict(outs=outs, ticks=(int(t.group(1)), int(t.group(2))) if t else None, ended=bool(re.search(r'^E', clean, re.M)),
                flash=sec.get('text', 0) + sec.get('data', 0), ram=sec.get('data', 0) + sec.get('bss', 0),
                vector_bytes=len(rows) * len(prog['inputs']) * 4, raw=clean[-400:])


have = shutil.which('avr-gcc') and shutil.which('simavr')
if not have:
    print('SKIPPED no avr-gcc / simavr here: run this in the board engines image (see the top of this file)')
else:
    from board.custom import build as board_build
    flash_max, ram_max, _cite = board_build.limits('arduino-uno-r3')
    tmp = tempfile.mkdtemp(prefix='ctl-avr-')
    try:
        for label, dsg, F, amp, n in (('a PID loop, 16 fraction bits', PID, 16, 60000, 400),
                                      ('every node kind, 16 fraction bits', EVERY, 16, 60000, 400),
                                      ('every node kind, 24 fraction bits', EVERY, 24, 9000000, 400)):
            prog = FX.compile_design(dsg, F)
            rows = vectors(prog, n, amp, 20261225 + F)
            want = model(prog, rows)
            got = run_avr(prog, rows, tmp)
            if 'error' in got:
                check('%s: builds for the ATmega328P and runs on simavr' % label, False, got)
                continue
            bad = next(((i, g, w) for i, (g, w) in enumerate(zip(got['outs'], want)) if g != w), None)
            check('%s: built for the ATmega328P (-Os -Wall -Wextra -Werror) and run on simavr, all %d periods equal the '
                  'integer model bit for bit (%d distinct outputs, overflow reached)' % (label, n, len({tuple(w) for w in want})),
                  got['ended'] and len(got['outs']) == n and bad is None and any(w[-1] for w in want)
                  and len({tuple(w) for w in want}) > 50, (len(got['outs']), bad, got['raw']))
            code = got['flash'] - got['vector_bytes']
            tmin, tmax = (x * PRESCALE for x in got['ticks'])
            print('     measured: flash %d B without the %d B of test vectors (whole test program, UART and printing '
                  'included), static RAM %d B (stack not counted); one period %d to %d CPU cycles = %.2f to %.2f ms at 16 MHz'
                  % (code, got['vector_bytes'], got['ram'], tmin, tmax, tmin / F_CPU * 1e3, tmax / F_CPU * 1e3))
            check('%s: it fits the board (flash %d of %d B, static RAM %d of %d B) and one period takes less than the design\'s '
                  '%g ms period (worst %.2f ms measured on the simulated chip\'s Timer1)'
                  % (label, got['flash'], flash_max, got['ram'], ram_max, dsg['period_s'] * 1e3, tmax / F_CPU * 1e3),
                  got['flash'] <= flash_max and got['ram'] <= ram_max and 0 < tmax / F_CPU < dsg['period_s']
                  and got['ticks'][1] < 65000, got)
        # ---- cs-5a: what a state-space block costs on this chip, by its number of states (dense matrices: every
        # entry a product; an LQG controller for an n-state model is such a block with 2 inputs)
        cost = []
        for n in (1, 2, 4, 8):
            rs = random.Random(1000 + n)
            dense = lambda rows, cols, scale: [[rs.choice((-1, 1)) * rs.uniform(0.2, 1.0) * scale for _ in range(cols)]
                                               for _ in range(rows)]
            dsg = design('ss%d' % n, [
                ('sp', 'setpoint', dict(lo=-2.0, hi=2.0), []), ('y', 'measurement', {}, []),
                ('blk', 'state_space', dict(a=dense(n, n, 0.9 / n), b=dense(n, 2, 0.5), c=dense(1, n, 1.0)[0],
                                            d=dense(1, 2, 1.0)[0]), ['sp', 'y']),
                ('out', 'output', dict(actuator='drive'), ['blk'])])
            prog = FX.compile_design(dsg, 16)
            rows = vectors(prog, 200, 60000, 77 + n)
            want, got = model(prog, rows), run_avr(prog, rows, tmp)
            if 'error' in got:
                check('a state-space block of %d state(s) builds and runs on the simulated chip' % n, False, got)
                continue
            products = next(x['products'] for x in prog['notes'] if x['what'] == 'state-space block')
            bad = next(((i, g, w) for i, (g, w) in enumerate(zip(got['outs'], want)) if g != w), None)
            tmax = got['ticks'][1] * PRESCALE
            cost.append((n, products, tmax, got['flash'] - got['vector_bytes'], got['ram']))
            check('a state-space block of %d state(s) and 2 inputs (%d products a period) on the ATmega328P equals the '
                  'integer model bit for bit on %d periods; worst period %d CPU cycles = %.2f ms at 16 MHz, flash %d B, '
                  'static RAM %d B' % (n, products, len(rows), tmax, tmax / F_CPU * 1e3, got['flash'] - got['vector_bytes'], got['ram']),
                  got['ended'] and len(got['outs']) == len(rows) and bad is None and got['ticks'][1] < 65000
                  and got['flash'] <= flash_max and got['ram'] <= ram_max, (len(got['outs']), bad, got['raw']))
        if len(cost) == 4:
            per = [c[2] / float(c[1]) for c in cost]
            print('     measured: CPU cycles per product %s' % ', '.join('%d states: %.0f' % (c[0], p_) for c, p_ in zip(cost, per)))
            check('the cost follows the number of products (n x n + 3 n + 2 for a dense block of n states and 2 inputs): '
                  'between %.0f and %.0f CPU cycles a product across 1 to 8 states, so the period a block needs can be '
                  'told from its size before it is built' % (min(per), max(per)), max(per) < 2.0 * min(per), per)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    print('%d/%d checks passed' % (sum(ok), len(ok)))
    return 0 if all(ok) and have else 1


if __name__ == '__main__':
    sys.exit(main())
