"""Selftest of controlspace.custom.control_encoder (cs-18), host only: the open design's encoders as their datasheets
state them, the reading's arithmetic, and ctl_sense_enc.h built with the host's C compiler against a stand-in for the
three pins that plays an encoder bit by bit: every reading compared with the Python model, bit for bit, and the pin
sequence itself checked against each encoder's clocking.
From modules/:  PYTHONPATH=.:.. python3 -m controlspace.control_encoder_selftest
"""
import math
import os
import random
import shutil
import subprocess
import sys
import tempfile

from controlspace.custom import control_encoder as EN

ok = []


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


def bad(fn):
    try:
        fn()
    except ValueError as exc:
        return str(exc)
    return ''


MT, KN, KC = EN.encoder('mt6701-ssi'), EN.encoder('kth7812-n'), EN.encoder('kth7812-c')
check('the encoders are the open joint design\'s, each field from its datasheet (%d entries, every one with a source): the '
      'MT6701 sends 24 bits (14 of angle, 4 of status, 6 of check) and its frame for angle 0 is all zeros, which a dead data '
      'line also reads, while all ones fails its check (the check of 18 ones is 0x%02X, not 0x3F); the KTH7812 -N sends 16 '
      'bits with no check; its -C variant sends 12 bits and a 4-bit check, and the datasheet\'s own example holds '
      '(position 0FF: frame %04X)' % (len(EN.ENCODERS), EN.check_of(MT, 0x3FFFF), EN.frame(KC, 0x0FF)),
      EN.frame_bits(MT) == 24 and EN.frame(MT, 0) == 0 and EN.check_of(MT, 0x3FFFF) != 0x3F and EN.frame_bits(KN) == 16
      and EN.frame(KN, 0xABCD) == 0xABCD and EN.frame(KC, 0x0FF) == 0x0FF2 and all(e['source'] and e['used_by'] for e in EN.ENCODERS.values())
      and EN.frame(MT, 16383, 0b0100) >> 6 == (16383 << 4 | 0b0100))

ARGS = dict(measure='speed', frac_bits=12, tick_hz=1000, f_cpu_hz=16000000, turns_per_output_turn=(1, 1), direction=1, status_bad_mask=0b1000,
            bad_frames_max=3, dead_window=64, zero_count=0, source='selftest')
cs = lambda name='mt6701-ssi', **k: EN.compile_sense(name, **dict(ARGS, **k))
A = cs()
G = cs('kth7812-n', turns_per_output_turn=(240, 7), status_bad_mask=0)
check('what a reading can tell, said with the numbers: an MT6701 on the spindle itself, read every 5 ticks of 1 ms, sees speed in '
      'steps of %.4f rad/s and cannot tell speeds above %.0f rad/s from the other way round (half a turn a period); a '
      'KTH7812 on a motor that turns 240/7 times for one turn of the output sees %.6f rad/s steps at the output and up to '
      '%.1f rad/s. On a 16 MHz chip every pin write is made %d times (the MT6701 asks 100 ns from chip select to the clock; '
      'one write is at least 62.5 ns); the notes say what the KTH7812 -N leaves open (%d)'
      % (A['speed_step_rad_s'](5), A['max_speed_rad_s'](5), G['speed_step_rad_s'](5), G['max_speed_rad_s'](5), A['cfg']['CTL_ENC_REPEAT'], len(G['notes'])),
      abs(A['speed_step_rad_s'](5) - 2 * math.pi / 16384 * 200) < 1e-12 and abs(A['max_speed_rad_s'](5) - math.pi * 200) < 1e-9
      and abs(G['max_speed_rad_s'](5) - math.pi * 200 * 7 / 240) < 1e-9 and A['cfg']['CTL_ENC_REPEAT'] == 2 and G['cfg']['CTL_ENC_REPEAT'] == 2
      and len(G['notes']) == 5 and any('no check' in n for n in G['notes']) and any('MOSI' in n for n in G['notes'])
      and len(A['notes']) == 2 and all(any(k in n for n in X['notes']) for X in (A, G) for k in ('max_speed_with_drops_rad_s', 'wrap count')))
check('nothing has a default and what cannot be read is refused: an encoder this module does not know; no measure; no source; '
      'a ratio that is not two whole numbers; a direction other than +1 or -1; a status bit the encoder does not send; no '
      'fault count; a dead-line window of 0',
      'not one this module' in bad(lambda: cs('as5047')) and 'measure' in bad(lambda: cs(measure='turns')) and 'source' in bad(lambda: cs(source=''))
      and 'numerator' in bad(lambda: cs(turns_per_output_turn=34.286)) and 'direction' in bad(lambda: cs(direction=0))
      and 'status_bad_mask' in bad(lambda: cs('kth7812-n')) and 'bad_frames_max' in bad(lambda: cs(bad_frames_max=0))
      and 'dead_window' in bad(lambda: cs(dead_window=0)))

# ---- the model alone: speed and angle, the wrap, frames not used
s = EN.Sense(A)
m = 0
seq = []
for a in (16000, 16300, 100, 400):          # through the wrap point, 300 / 184 / 300 counts a period
    m = s.sense(EN.frame(MT, a), m, True, 5)
    seq.append(m)
per_count = 2 * math.pi / 16384 * 200 * 4096
check('speed is the angle\'s change the short way round: 16000, 16300, 100, 400 counts in successive 5 ms periods read as 0 (the '
      'first reading has nothing before it), then %d, %d, %d counts of the loop (300, 184 and 300 encoder counts a period: '
      '%.3f, %.3f, %.3f rad/s); with direction -1 the same readings are the negatives'
      % (seq[1], seq[2], seq[3], seq[1] / 4096.0, seq[2] / 4096.0, seq[3] / 4096.0),
      seq[0] == 0 and all(abs(v - n * per_count) <= 0.5 for v, n in zip(seq[1:], (300, 184, 300)))
      and [EN.Sense(cs(direction=-1)).sense(EN.frame(MT, 16000), 0, True, 5)] == [0]
      and (lambda t: (t.sense(EN.frame(MT, 16000), 0, True, 5), t.sense(EN.frame(MT, 16300), 0, True, 5))[1] == -seq[1])(EN.Sense(cs(direction=-1))), seq)
p = EN.Sense(cs(measure='angle', zero_count=16000))
pos = [p.sense(EN.frame(MT, a), 0, True, 5) for a in (16300, 100, 400, 16300)]
check('angle is the changes added up from the stated zero: with the zero at 16000 counts, readings 16300, 100, 400 and back to '
      '16300 are %.4f, %.4f, %.4f, %.4f rad (300, 484, 784, 300 counts): the wrap point is passed both ways without a jump'
      % tuple(v / 4096.0 for v in pos),
      all(abs(v - n * 2 * math.pi / 16384 * 4096) <= 0.5 for v, n in zip(pos, (300, 484, 784, 300))), pos)
f = EN.Sense(A)
v0 = f.sense(EN.frame(MT, 5000), 0, True, 5)
v1 = f.sense(EN.frame(MT, 5100), 0, True, 5)
kept = [f.sense(EN.frame(MT, 5200) ^ 0x000100, v1, True, 5), f.sense(EN.frame(MT, 5300, 0b1000), v1, True, 5)]     # a flipped bit; the overspeed bit
state1 = (f.bad, f.fault)
v2 = f.sense(EN.frame(MT, 5400), v1, True, 5)
dead = EN.Sense(A)
dead.sense(EN.frame(MT, 5000), 0, True, 5)
low = [dead.sense(0, 7, True, 5) for _ in range(3)]
near = EN.Sense(A)
near.sense(EN.frame(MT, 10), 0, True, 5)
through = near.sense(0, 0, True, 5)
check('a frame is not used when its check fails or a status bit the build calls bad is set (here the overspeed bit): the '
      'measurement stays as it was and the frame is counted (%d in a row, no fault yet); the next good frame is the change '
      'since the last USED angle (300 counts over the gap). A data line stuck low reads the all-zero frame, which passes the '
      'MT6701\'s check: it is believed only when the last angle was within %d counts of the wrap point, so from 5000 counts '
      'three of them are a fault, while from 10 counts the same frame is angle 0 (%d counts of speed)'
      % (state1[0], A['cfg']['CTL_ENC_DEAD_WINDOW'], through),
      v0 == 0 and kept == [v1, v1] and state1 == (2, False) and abs(v2 - 300 * per_count) <= 0.5 and f.bad == 0
      and low == [7, 7, 7] and dead.fault and dead.bad == 3 and abs(through - (-10) * per_count) <= 0.5 and not near.fault, (kept, state1, v2, low, through))

# ---- the C against the model, and the pins against the datasheets
HARNESS = r'''
#include <stdint.h>
#include <stdio.h>
#include "cfg.h"
#define IDLE CTL_ENC_CLK_IDLE_HIGH
#define FRAME_BITS (CTL_ENC_ANGLE_BITS + CTL_ENC_STATUS_BITS + CTL_ENC_CRC_BITS)
static struct { uint32_t frame; int bit, cs, clk, pulses, reads, cs_low_writes, away_writes, back_writes, order_bad, started; } pin;
#define HAL_ENC_CS_OUTPUT() do { } while (0)
#define HAL_ENC_CLK_OUTPUT() do { } while (0)
#define HAL_ENC_DATA_INPUT() do { } while (0)
#define HAL_ENC_CS_SET_LOW() do { if (pin.cs) { pin.bit = -1; pin.started = 1; if (pin.clk != IDLE) pin.order_bad++; } pin.cs = 0; pin.cs_low_writes++; } while (0)
#define HAL_ENC_CS_SET_HIGH() do { if (pin.clk != IDLE) pin.order_bad++; pin.cs = 1; } while (0)
static void clk_to(int level) {
    if (level != pin.clk) {
        if (level != IDLE) { if (pin.cs) pin.order_bad++; pin.bit++; pin.pulses++; }      /* the edge away: the next bit is put out */
        pin.clk = level;
    }
}
#define HAL_ENC_CLK_SET_HIGH() do { if (IDLE) pin.back_writes++; else pin.away_writes++; clk_to(1); } while (0)
#define HAL_ENC_CLK_SET_LOW() do { if (IDLE) pin.away_writes++; else pin.back_writes++; clk_to(0); } while (0)
static int data_read(void) {
    pin.reads++;
    if (pin.cs || pin.clk != IDLE || pin.bit < 0 || pin.bit >= FRAME_BITS) { pin.order_bad++; return 0; }   /* read only after the edge back */
    return (int)((pin.frame >> (FRAME_BITS - 1 - pin.bit)) & 1u);
}
#define HAL_ENC_DATA_READ() data_read()
#include "ctl_sense_enc.h"
int main(void) {
    unsigned long w; int inp, ticks; long m = 0;
    pin.cs = 1; pin.clk = IDLE;
    ctl_enc_init();
    while (scanf("%lx %d %d", &w, &inp, &ticks) == 3) {
        pin.frame = (uint32_t)w;
        m = ctl_enc_sense((int32_t)m, (uint8_t)inp, (uint16_t)ticks);
        printf("%ld %u %ld %u %u\n", m, (unsigned)ctl_enc.raw, (long)ctl_enc.pos, (unsigned)ctl_enc.bad, (unsigned)ctl_enc.fault);
    }
    printf("PINS %d %d %d %d %d %d\n", pin.pulses, pin.reads, pin.cs_low_writes, pin.away_writes, pin.back_writes, pin.order_bad);
    return 0;
}
'''
HDR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'custom', 'catoms', 'run-control-loop', 'isotopes', 'interpreted-encoder', 'ctl_sense_enc.h')
CC = shutil.which('cc') or shutil.which('gcc')


def frames(enc, n, seed):
    """A shaft that turns, stops and reverses, with damaged frames, dead lines and status bits among the readings."""
    rnd = random.Random(seed)
    cpr = 1 << enc['angle_bits']
    a, v, out = rnd.randrange(cpr), 0, []
    for i in range(n):
        if i % 40 == 0:
            v = rnd.choice([0, 3, -7, cpr // 9, -cpr // 5, cpr // 2 - 1, 1])
        a = (a + v) % cpr
        w = EN.frame(enc, a, rnd.choice([0] * 12 + list(range(1 << enc['status_bits']))))
        r = rnd.random()
        if r < 0.05:
            w ^= 1 << rnd.randrange(EN.frame_bits(enc))
        elif r < 0.09:
            w = 0
        elif r < 0.12:
            w = (1 << EN.frame_bits(enc)) - 1
        out.append((w, int(rnd.random() < 0.9), rnd.choice([1, 5, 5, 10, 0])))
    return out


if CC is None:
    print('SKIPPED no C compiler on this host: the C was not compared with the model')
else:
    tmp = tempfile.mkdtemp(prefix='ctl-enc-')
    try:
        cases, same, built, pins_ok, total = [], [], [], [], 0
        for name, mask in (('mt6701-ssi', 0b1000), ('kth7812-n', 0), ('kth7812-c', 0)):
            for measure in EN.MEASURES:
                for ratio, direction in (((1, 1), 1), ((240, 7), -1)):
                    c = cs(name, measure=measure, turns_per_output_turn=ratio, direction=direction, status_bad_mask=mask, zero_count=37)
                    d = os.path.join(tmp, '%s-%s-%d' % (name, measure, ratio[0]))
                    os.makedirs(d)
                    open(os.path.join(d, 'cfg.h'), 'w').write('\n'.join(EN.render_cfg(c)) + '\n')
                    shutil.copy(HDR, d)
                    open(os.path.join(d, 'h.c'), 'w').write(HARNESS)
                    b = subprocess.run([CC, '-std=c99', '-Wall', '-Wextra', '-Werror', '-O1', '-o', 'h', 'h.c'], cwd=d, capture_output=True, text=True, timeout=120)
                    built.append(b.returncode == 0)
                    if b.returncode:
                        cases.append((name, measure, b.stderr[:800]))
                        continue
                    fr = frames(c['enc'], 600, len(built))
                    r = subprocess.run([os.path.join(d, 'h')], input=''.join('%x %d %d\n' % f for f in fr), capture_output=True, text=True, timeout=120)
                    lines = r.stdout.split('\n')
                    mdl, m, want = EN.Sense(c), 0, []
                    for w, inp, ticks in fr:
                        m = mdl.sense(w, m, bool(inp), ticks)
                        want.append('%d %d %d %d %d' % (m, mdl.raw, mdl.pos, mdl.bad, int(mdl.fault)))
                    same.append(lines[:len(fr)] == want)
                    total += len(fr)
                    if not same[-1]:
                        k = next(i for i, (x, y) in enumerate(zip(lines, want)) if x != y)
                        cases.append((name, measure, ratio, k, fr[k], lines[k], want[k]))
                    pulses, reads, cs_w, away, back, order_bad = [int(x) for x in lines[len(fr)].split()[1:]]
                    nb, rp = EN.frame_bits(c['enc']), c['cfg']['CTL_ENC_REPEAT']
                    pins_ok.append(pulses == reads == nb * len(fr) and cs_w == rp * len(fr) and away == rp * nb * len(fr) and order_bad == 0)
        check('ctl_sense_enc.h builds on the host for all %d configurations (three encoders, speed and angle, on the output and '
              'behind a 240/7 gear the other way round) with -Wall -Wextra -Werror, and every one of %d readings (a shaft that '
              'turns, stops and reverses up to just under half a turn a period, with damaged frames, dead lines and status bits '
              'among them) gives the same measurement, angle, added-up position, count of unused frames and fault as the model'
              % (len(built), total), all(built) and len(built) == 12 and all(same) and len(same) == 12, cases[:2])
        check('the pins do what each datasheet asks: per frame exactly as many clock pulses as the frame has bits and one read '
              'after each pulse\'s edge back to rest (never between the edges, never with chip select high), chip select low '
              'before the first pulse and high only with the clock at rest (low for the MT6701, high for the KTH7812), every '
              'write made twice on a 16 MHz chip', all(pins_ok) and len(pins_ok) == 12, pins_ok)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

# ---- the encoder as the loop firmware's sensor (isotope interpreted-encoder)
import re  # noqa: E402

from controlspace.custom import control_vm_cases as K  # noqa: E402
from controlspace.custom import control_vm_firmware as FW  # noqa: E402
from controlspace.custom import control_vm_link as LK  # noqa: E402

ENC_PINS = dict(tick='TIMER2', uart='USART0', cpu='CPU', store='EEPROM', drive_pin='PD6', dir_pin='PD7', enc_cs_pin='PB2', enc_clk_pin='PB5', enc_data_pin='PB4')
ENC_KNOBS = {k: v for k, v in K.KNOBS.items() if not k.startswith('adc_')}
BIND = dict(name='mt6701-ssi', measure='speed', turns_per_output_turn=(1, 1), direction=1, status_bad_mask=0b1000, bad_frames_max=3,
            dead_window=64, zero_count=0, source='selftest: an MT6701 on the controlled shaft itself')
SPEED = K.design('spin', [('sp', 'setpoint', dict(lo=-60.0, hi=60.0, unit='rad/s'), []), ('y', 'measurement', dict(unit='rad/s'), []),
                          ('err', 'sum', dict(signs=[1, -1]), ['sp', 'y']),
                          ('pid', 'pid', dict(kp=0.015, ki=0.32, kd=0.0, out_min=-1.0, out_max=1.0), ['err']),
                          ('out', 'output', dict(actuator='drive', unit='N m'), ['pid'])], 0.005)
CORE = dict(design=SPEED, at_restart='off')


def enc_project(**k):
    a = dict(soc='atmega328p', pins=ENC_PINS, knobs=ENC_KNOBS, encoder=BIND, core=CORE)
    a.update(k)
    return FW.project(a['soc'], a['pins'], a['knobs'], K.CAPS, None, K.DRIVE, link=K.LINK, baud_op=K.BAUD_OP, store=K.STORE, core=a['core'], encoder=a['encoder'])


PE = enc_project()
cfg = PE['files']['ctl_app_cfg.h']
enc_names = sorted(n['name'] for n in PE['needs'] if n['name'].startswith('HAL_ENC_'))
c3 = FW.answer('esp32c3', dict(tick='', uart='', cpu='', store='', drive_pin='GPIO4', dir_pin='GPIO5', enc_cs_pin='GPIO6', enc_clk_pin='GPIO7', enc_data_pin='GPIO10'),
               K.BAUD_OP, FW.ISOTOPE_ENCODER)
check('the loop firmware takes the encoder as its sensor: the same ctl_app.c with ctl_sense_enc_loop.h as its sensor header, the '
      'three pins asked of the HAL by role (%s), no converter need at all, and the encoder\'s numbers in the generated '
      'configuration. On the ESP32-C3 the three encoder pins FIT today (the HAL answers GPIO there); what that chip still '
      'lacks is the loop\'s tick, line and drive. Refused: a sensor AND an encoder, or neither; a board that holds at '
      'restart with so few bad frames allowed that the encoder\'s own power-up time (32 ms) would be a fault'
      % ', '.join(enc_names),
      enc_names == ['HAL_ENC_CLK_OUTPUT', 'HAL_ENC_CLK_SET_HIGH', 'HAL_ENC_CLK_SET_LOW', 'HAL_ENC_CS_OUTPUT', 'HAL_ENC_CS_SET_HIGH', 'HAL_ENC_CS_SET_LOW',
                    'HAL_ENC_DATA_INPUT', 'HAL_ENC_DATA_READ']
      and not any('ADC' in n['name'] for n in PE['needs']) and 'ctl_sense_adc.h' not in PE['files'] and 'ctl_sense_enc.h' in PE['files']
      and '#define CTL_APP_SENSE_HEADER "ctl_sense_enc_loop.h"' in cfg and '#define CTL_ENC_ANGLE_BITS 14' in cfg and 'CTL_APP_ADC' not in cfg
      and PE['files']['ctl_app.c'] == K.project()['files']['ctl_app.c'] and not re.search(r'HAL_ADC', PE['files']['ctl_app.c'])
      and all(n['verdict'] == 'fits' for n in c3['needs'] if n['variable'].startswith('enc_'))
      and 'not both' in bad(lambda: FW.project('atmega328p', ENC_PINS, ENC_KNOBS, K.CAPS, K.SENSOR, K.DRIVE, link=K.LINK, baud_op=K.BAUD_OP, store=K.STORE, core=CORE, encoder=BIND))
      and 'not both' in bad(lambda: FW.project('atmega328p', ENC_PINS, ENC_KNOBS, K.CAPS, None, K.DRIVE, link=K.LINK, baud_op=K.BAUD_OP, store=K.STORE, core=CORE))
      and 'power-up' in bad(lambda: enc_project(core=dict(CORE, at_restart='hold'))), (enc_names, [n for n in c3['needs'] if n['variable'].startswith('enc_')][:2]))

# the firmware's model with a shaft behind it: inertia and friction, the encoder on the shaft
J_, B_, DT_ = 2e-4, 1e-3, 0.001


def spin(seconds, dead_at=None, speed=20.0):
    dev = LK.DeviceModel(ENC_KNOBS, K.CAPS, PE['scale'], PE['link'], store=PE['store'], core=PE['core'], encoder=PE['encoder'])
    rd, w, th, t, out = LK.Reader(device_id=K.DEV_ID), 0.0, 1.0, 0, []
    ev = {300: LK.part_frame(K.PSPEC, 1, dict(command_id=1, design='', design_rev=0, step='use-core'), K.DEV_ID),
          450: K.DV.command_frame(K.SSPEC, 2, dict(command_id=2, enable=True), device_id=K.DEV_ID),
          600: K.DV.command_frame(K.SSPEC, 3, dict(command_id=3, setpoint=speed), device_id=K.DEV_ID),
          int(seconds * 1000) - 300: K.DV.command_frame(K.SSPEC, 4, dict(command_id=4, enable=True), device_id=K.DEV_ID)}
    for ms in range(int(seconds * 1000)):
        if ms in ev:
            dev.rx(ev[ms])
        word = 0 if dead_at is not None and ms >= dead_at else EN.frame(MT, int(th / (2 * math.pi) * 16384) % 16384)
        dev.tick()
        out += [v for k_, v in rd.feed(dev.poll(word)) if k_ == 'state']
        a = dev.app
        u = (1.0 if a.dir else -1.0) * a.duty / ENC_KNOBS['pwm_top'] * K.DRIVE['value_at_full_duty'] / 5.0     # full duty: 1 N m here
        w += DT_ * (u - B_ * w) / J_
        th += DT_ * w
    return dev, out, w


dev1, rep1, w1 = spin(3.0)
check('the loop closes on the encoder: the board, told 20 rad/s, brings a shaft (inertia, friction) to %.2f rad/s reading only '
      'MT6701 frames, and reports %.3f rad/s (a speed step is %.4f rad/s at its 5 ms period)'
      % (w1, rep1[-1]['measurement'], PE['encoder']['speed_step_rad_s'](5)),
      abs(w1 - 20.0) < 0.5 and abs(rep1[-1]['measurement'] - 20.0) < 0.5 and rep1[-1]['status'] in ('active', 'saturated') and dev1.app.fault == 0, (w1, rep1[-1]))
dev2, rep2, w2 = spin(3.0, dead_at=2000)
after = [r for r in rep2 if r['status'] == 'fault']
check('the encoder\'s data line goes dead at 2 s with the shaft turning at 20 rad/s: three unusable frames later (15 ms) the loop '
      'is OFF with a fault that stays until restart, the drive at 0, and the shaft runs down (%.1f rad/s at 3 s); turning the '
      'loop on again is answered %s'
      % (w2, rep2[-1]['last_command_result']),
      dev2.app.fault == FW.FAULT_SENSOR and dev2.app.enable is False and dev2.app.duty == 0 and len(after) >= 5 and w2 < 1.0
      and rep2[-1]['last_command_id'] == 4 and rep2[-1]['last_command_result'] == 'rejected-busy' and rep2[-1]['enable'] is False, (dev2.app.fault, w2, rep2[-1]))

# ---- a dead data line next to the wrap point (review 6, finding 1): the C and the model fault at the same frame
def dead_script(enc, dead_word):
    """A joint resting 30 counts from the wrap point (inside the 64-count window): one dead frame, a good one, two dead, a
    good one, then the line stays dead. With CTL_ENC_BAD_MAX 3 the fault is due at frame 8 and not before (selftest choice)."""
    g = EN.frame(enc, 30)
    return [(w, 1, 5) for w in [g, dead_word, g, dead_word, dead_word, g] + [dead_word] * 40]


dead_cases = [(n, m, dw) for n in ('mt6701-ssi', 'kth7812-n', 'kth7812-c') for m in EN.MEASURES
              for dw in (0, (1 << EN.frame_bits(EN.encoder(n))) - 1)]
dead_model, dead_c, dead_why = {}, {}, []
for name, measure, dw in dead_cases:
    c = cs(name, measure=measure, status_bad_mask=0b1000 if name == 'mt6701-ssi' else 0, zero_count=37)
    mdl, m, first = EN.Sense(c), 0, None
    for i, (w, inp, ticks) in enumerate(dead_script(c['enc'], dw)):
        m = mdl.sense(w, m, bool(inp), ticks)
        if mdl.fault and first is None:
            first = i
    dead_model[(name, measure, dw)] = (first, mdl.dead, mdl.bad)
if CC is not None:
    tmp = tempfile.mkdtemp(prefix='ctl-enc-dead-')
    try:
        for name, measure, dw in dead_cases:
            c = cs(name, measure=measure, status_bad_mask=0b1000 if name == 'mt6701-ssi' else 0, zero_count=37)
            d = os.path.join(tmp, '%s-%s-%x' % (name, measure, dw))
            os.makedirs(d)
            open(os.path.join(d, 'cfg.h'), 'w').write('\n'.join(EN.render_cfg(c)) + '\n')
            shutil.copy(HDR, d)
            open(os.path.join(d, 'h.c'), 'w').write(HARNESS)
            b = subprocess.run([CC, '-std=c99', '-Wall', '-Wextra', '-Werror', '-O1', '-o', 'h', 'h.c'], cwd=d, capture_output=True, text=True, timeout=120)
            if b.returncode:
                dead_why.append((name, measure, b.stderr[:400]))
                continue
            fr = dead_script(c['enc'], dw)
            r = subprocess.run([os.path.join(d, 'h')], input=''.join('%x %d %d\n' % f for f in fr), capture_output=True, text=True, timeout=120)
            lines = r.stdout.split('\n')[:len(fr)]
            mdl, m, want = EN.Sense(c), 0, []
            for w, inp, ticks in fr:
                m = mdl.sense(w, m, bool(inp), ticks)
                want.append('%d %d %d %d %d' % (m, mdl.raw, mdl.pos, mdl.bad, int(mdl.fault)))
            fc = next((i for i, x in enumerate(lines) if x.split()[-1:] == ['1']), None)
            dead_c[(name, measure, dw)] = (fc, lines == want)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
# the frames a build believes (they pass its check): all zeros everywhere, all ones only on the KTH7812 -N (no check); the
# others are unusable frames and fault on the old count of unused frames, also at frame 8
believed = [k for k in dead_cases if k[2] == 0 or k[0] == 'kth7812-n']
check('a data line that dies with the joint 30 counts from the wrap point (frames of all zeros, or all ones where the check '
      'passes them) is believed for a frame or two, but CTL_ENC_BAD_MAX (3) such frames in a row are a fault: one believed '
      'dead frame, a good frame, two dead, a good frame, then dead for good: the model faults first at frame %s in all %d '
      'cases it believes (dead count then %s), never before, so the count went back to 0 on each good frame; the C built on '
      'the host faults at frames %s and agrees with the model reading for reading in %d of %d builds'
      % (sorted(set(dead_model[k][0] for k in believed)), len(believed), sorted(set(dead_model[k][1] for k in believed)),
         sorted(set(str(v[0]) for v in dead_c.values())), sum(v[1] for v in dead_c.values()), len(dead_cases)),
      len(believed) == 8 and all(dead_model[k][0] == 8 and dead_model[k][1] == 40 for k in believed)
      and all(v[0] == 8 for v in dead_model.values())
      and (CC is None or (not dead_why and len(dead_c) == len(dead_cases) and all(v == (8, True) for v in dead_c.values()))),
      (dead_model, dead_c, dead_why))


# ---- the stated fastest speed with frames dropped (review 6, finding 2): stated, not cured; both sides of it shown
def drops_run(per, drops):
    """An MT6701 read for its angle every 5 ms, the shaft turning `per` counts a period, the frames of periods 4 .. 3+drops
    damaged (check fails). -> (position counts, truth counts, fault)."""
    p = EN.Sense(cs(measure='angle'))
    a, truth = 0, 0
    p.sense(EN.frame(MT, a), 0, True, 5)
    for k in range(12):
        a, truth = (a + per) % 16384, truth + per
        p.sense(EN.frame(MT, a) ^ (0x100 if 4 <= k < 4 + drops else 0), 0, True, 5)
    return p.pos, truth, p.fault


AA = cs(measure='angle')
lim = AA.get('max_speed_with_drops_rad_s')
lim_rad = lim(5) if lim else AA['max_speed_rad_s'](5)      # without the stated limit, the only fastest speed stated
per_rad = 2 * math.pi / 16384 * 200                    # rad/s for one count a 5 ms period
under, over = int(lim_rad / per_rad), int(lim_rad / per_rad) + 1       # selftest choice: the whole counts a period either side
nd = ARGS['bad_frames_max'] - 1                        # the most frames dropped in a row without a fault
pu, tu, fu = drops_run(under, nd)
po, to, fo = drops_run(over, nd)
check('the stated fastest speed with frames dropped is the true one: max_speed_with_drops_rad_s is %.2f rad/s (max_speed_rad_s '
      '%.2f over bad_frames_max %d); with %d frames dropped in a row, at %d counts a period (%.2f rad/s, just under) the '
      'position is %d counts off the truth, and at %d counts (%.2f rad/s, just over) it is %d counts off (%.3f turns) with '
      'fault=%r: the turn is lost unseen'
      % (lim_rad, AA['max_speed_rad_s'](5), ARGS['bad_frames_max'], nd, under, under * per_rad, tu - pu, over, over * per_rad,
         to - po, (to - po) / 16384.0, fo),
      lim is not None and abs(lim_rad - AA['max_speed_rad_s'](5) / ARGS['bad_frames_max']) < 1e-9
      and under * per_rad < lim_rad < over * per_rad and pu == tu and not fu and to - po == 16384 and not fo,
      (lim_rad, pu, tu, po, to, fu, fo))

print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
