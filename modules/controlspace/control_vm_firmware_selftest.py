"""Selftest of controlspace.custom.control_vm_firmware (cs-12): the firmware around the interpreter, generated over the
HAL from one C-atom declaration: what the HAL answers per chip, the generated project for a chip it can answer for,
and the loop's C built on the host (a stand-in HAL header under the chip header's own name, every other file byte for
byte the chip's) against its Python model. Host only: no AVR compiler is used here, so nothing below is a statement
about the built ATmega328P binary.
From modules/:  PYTHONPATH=.:.. python3 -m controlspace.control_vm_firmware_selftest
"""
import contextlib
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile

with contextlib.redirect_stdout(io.StringIO()):
    from controlspace import control_compile_selftest as C
from controlspace.custom import control_fixed as FX
from controlspace.custom import control_vm as VM
from controlspace.custom import control_vm_firmware as FW

ok, skipped = [], []


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


def bad(fn):
    try:
        fn()
    except ValueError as exc:
        return str(exc)
    return ''


# The UNO's numbers, each from where the board template already states it (controlspace.custom.control_binding and
# control_firmware: the 16 MHz crystal, the ADC at clk/128 with 1024 codes, 8-bit PWM at clk/64, 115200 Bd at double
# speed; the template's tick is 1 ms: 16 MHz / 64 / 1000).
from controlspace.custom import control_binding as CB
from controlspace.custom import control_firmware as CF
KNOBS = dict(f_cpu_hz=CF.F_CPU, tick_prescaler=64, tick_hz=1000, adc_prescaler=CB.ADC_PRESCALE, adc_channel=0, adc_codes=CB.ADC_CODES,
             pwm_prescaler=CB.PWM_PRESCALE, pwm_top=CB.PWM_TOP, baud=CF.BAUD, frac_bits=12)
PINS = dict(tick='TIMER2', adc='ADC', uart='USART0', drive_pin='PD6', dir_pin='PD7')
CAPS = dict(nodes=16, state=16, image=256, io=2, ss=2)                     # a selftest choice, not a measured budget
SENSOR = dict(value_at_zero_code=-1.0, value_at_full_scale=1.0, source='selftest: a sensor reading -1 to +1 rad over the converter\'s range')
DRIVE = dict(value_at_full_duty=5.0, source='selftest: full duty means 5 V')
BAUD_OP = 'uart.set_baud_x2'

iso = FW.isotope()
fit_avr, fit_c3 = FW.fit('atmega328p'), FW.fit('esp32c3')
ans_c3 = FW.answer('esp32c3', dict(tick='', adc='', uart='', drive_pin='GPIO4', dir_pin='GPIO5'), BAUD_OP)
check('the loop is a C-atom of the controlspace module\'s own catalogue, found by the HAL beside the board module\'s, and '
      'the HAL answers for each chip from its declared needs (%d operations over %d variables): on the ATmega328P it '
      'fits with %s and the drive on any of %d pins (%s); on the ESP32-C3 it does not yet (its GPIO needs fit; our rules '
      'for that chip record no timer, converter, UART or PWM), and the answer names each missing need: %s'
      % (sum(len(v) for v in iso['requires'].values()), len(iso['requires']), fit_avr[0]['instances'],
         sum(1 for r in fit_avr if r['verdict'] == 'fits'), ', '.join(r['pin'] for r in fit_avr if r['verdict'] == 'fits'),
         fit_c3[0]['why']),
      iso['owner'] == 'controlspace' and [r['pin'] for r in fit_avr if r['verdict'] == 'fits'] == ['PB1', 'PB2', 'PB3', 'PD5', 'PD6']
      and not any(r['verdict'] == 'fits' for r in fit_c3) and ans_c3['viable'] is False
      and {n['operation'] for n in ans_c3['missing']} >= {'timer.elapsed', 'adc.result', 'uart.rx_ready', 'pwm.set_duty'}
      and all(n['verdict'] == 'fits' for n in ans_c3['needs'] if n['operation'].startswith('gpio.')), (fit_avr[:2], ans_c3['missing'][:3]))

P = FW.project('atmega328p', PINS, KNOBS, CAPS, SENSOR, DRIVE, baud_op=BAUD_OP)
hal = P['files'][P['hal_header']]
app = P['files']['ctl_app.c']
defs = dict(re.findall(r'^#define (HAL_[A-Z0-9_]+)(\([^)]*\))? ', hal, re.M))
names = {n['name'] for n in P['needs']}
check('the generated project for the ATmega328P is plain C: %s. Its HAL header (%d lines) holds only the units this '
      'isotope requires, each also under the role name the C calls (%d names); the loop\'s C names NO register and has '
      'no interrupt syntax, and every HAL name it calls is a declared need. The interpreter\'s arrays take %d bytes of '
      'RAM at the stated capacities'
      % (', '.join(sorted(P['files'])), hal.count('\n'), len(names), P['ram_bytes']),
      sorted(P['files']) == ['ctl_app.c', 'ctl_app_cfg.h', 'ctl_vm.h', P['hal_header']] and names <= set(defs)
      and not re.search(r'\b(ISR|_vect|sei|cli|PORT[A-D]|DDR[A-D]|TCCR|UCSR|ADCSRA|avr/)\b', app + P['files']['ctl_vm.h'])
      and 'TIFR2 = _BV(1)' in hal and 'UCSR0A & _BV(7)' in hal and P['ram_bytes'] == 640
      and '#define CTL_APP_SENSE_AT_ZERO -4096L' in P['files']['ctl_app_cfg.h'] and P['scale'] == dict(sense_at_zero=-4096, sense_span=8192, drive_full=20480),
      sorted(names - set(defs)))
e = lambda **k: bad(lambda: FW.project(**dict(dict(soc='atmega328p', pins=PINS, knobs=KNOBS, caps=CAPS, sensor=SENSOR, drive=DRIVE, baud_op=BAUD_OP), **k)))
check('nothing has a default and nothing is guessed: a knob left out, a capacity left out, no baud-rate operation, a '
      'sensor without its source, a pin with no PWM (%r) and the ESP32-C3 (%r) are each refused by name'
      % (e(pins=dict(PINS, drive_pin='PD7'))[:110], e(soc='esp32c3', pins=dict(tick='', adc='', uart='', drive_pin='GPIO4', dir_pin='GPIO5'))[:110]),
      'tick_hz' in e(knobs={k: v for k, v in KNOBS.items() if k != 'tick_hz'}) and 'no default' in e(caps=dict(nodes=4))
      and 'baud_op' in e(baud_op=None) and 'source' in e(sensor=dict(SENSOR, source=''))
      and 'pwm' in e(pins=dict(PINS, drive_pin='PD7')) and 'cannot be given this firmware yet' in e(soc='esp32c3', pins=dict(tick='', adc='', uart='', drive_pin='GPIO4', dir_pin='GPIO5')))

# ---- the loop's C on the host. The stand-in HAL header has the chip header's file name and the SAME role names with
# the same arguments; it stores what was asked in a simulated chip. ctl_app.c, ctl_app_cfg.h and ctl_vm.h are the
# ATmega328P project's own bytes.
STUB = r'''
#ifndef HOST_HAL_STANDIN_H
#define HOST_HAL_STANDIN_H
#include <stdint.h>
typedef struct {
    unsigned long tick_hz, baud;
    unsigned tick_prescaler, adc_prescaler, pwm_prescaler, channel, conversions, order;
    uint16_t code, duty, rx_n, rx_at, tx_n;
    uint8_t elapsed, dir, frame, tx_on, rx_on, drive_out, dir_out, connected, rx[256], tx[256];
} sim_t;
extern sim_t sim;
#define HAL_TICK_INIT_CTC(prescaler, hz) do { sim.tick_prescaler = (prescaler); sim.tick_hz = (hz); sim.order++; } while (0)
#define HAL_TICK_ELAPSED() (sim.elapsed)
#define HAL_TICK_ELAPSED_CLEAR() do { sim.elapsed = 0; } while (0)
#define HAL_ADC_INIT(prescaler) do { sim.adc_prescaler = (prescaler); sim.order++; } while (0)
#define HAL_ADC_SELECT(ch) do { sim.channel = (ch); } while (0)
#define HAL_ADC_START() do { sim.conversions++; } while (0)
#define HAL_ADC_BUSY() (sim.conversions == 0u)
#define HAL_ADC_RESULT() (sim.code)
#define HAL_DRIVE_OUTPUT() do { sim.drive_out = 1; } while (0)
#define HAL_DRIVE_PWM_INIT_FAST(prescaler) do { sim.pwm_prescaler = (prescaler); } while (0)
#define HAL_DRIVE_PWM_SET_DUTY(level) do { sim.duty = (uint16_t)(level); } while (0)
#define HAL_DRIVE_PWM_CONNECT() do { sim.connected = 1; } while (0)
#define HAL_DIR_OUTPUT() do { sim.dir_out = 1; } while (0)
#define HAL_DIR_SET_HIGH() do { sim.dir = 1; } while (0)
#define HAL_DIR_SET_LOW() do { sim.dir = 0; } while (0)
#define HAL_UART_SET_BAUD_X2(bd) do { sim.baud = (bd); } while (0)
#define HAL_UART_FRAME_8N1() do { sim.frame = 8; } while (0)
#define HAL_UART_TX_ENABLE() do { sim.tx_on = 1; } while (0)
#define HAL_UART_RX_ENABLE() do { sim.rx_on = 1; } while (0)
#define HAL_UART_TX_READY() (1)
#define HAL_UART_WRITE(byte) do { sim.tx[sim.tx_n++ & 255u] = (uint8_t)(byte); } while (0)
#define HAL_UART_RX_READY() (sim.rx_at < sim.rx_n)
#define HAL_UART_READ() (sim.rx[sim.rx_at++])
#endif
'''
sdefs = dict(re.findall(r'^#define (HAL_[A-Z0-9_]+)(\([^)]*\))? ', STUB, re.M))
argc = lambda a: 0 if not a or a == '()' else a.count(',') + 1
check('the host stand-in cannot drift from the chip: it defines exactly the %d role names the ATmega328P header gives '
      'this isotope, each with the same number of arguments' % len(names),
      set(sdefs) == names and all(argc(sdefs[n]) == argc(defs[n]) for n in names),
      (sorted(set(sdefs) ^ names), [n for n in names & set(sdefs) if argc(sdefs[n]) != argc(defs[n])]))

HARNESS = r'''
#include <stdio.h>
#define CTL_APP_NO_MAIN
#include "ctl_app.c"
sim_t sim;
static unsigned link_bytes;
void ctl_link_rx(uint8_t byte) { (void)byte; link_bytes++; }
static long pos = 0;                      /* the simulated mechanism: the sensor's code x 64 */
static uint8_t buf[2048];
int main(void)
{
    static char line[8000];
    ctl_app_init();
    while (fgets(line, sizeof line, stdin)) {
        char *p = line + 2;
        unsigned long a = 0; int n = 0; unsigned k = 0, byte;
        switch (line[0]) {
        case 'A': printf("a %u %lu %u %u %u %lu %u %u %u %u %u %u\n", sim.tick_prescaler, sim.tick_hz, sim.adc_prescaler, sim.channel,
                         sim.pwm_prescaler, sim.baud, (unsigned)sim.frame, (unsigned)sim.tx_on, (unsigned)sim.rx_on,
                         (unsigned)sim.drive_out, (unsigned)sim.dir_out, (unsigned)sim.connected); break;
        case 'P': sscanf(p, "%lu", &a); pos = (long)a * 64; sim.code = (uint16_t)a; break;
        case 'B': sscanf(p, "%lu", &a); printf("b %u\n", (unsigned)ctl_app_begin(a)); break;
        case 'D': sscanf(p, "%lu%n", &a, &n); p += n; while (*p == ' ') p++;
                  while (sscanf(p, "%2x", &byte) == 1) { buf[k++] = (uint8_t)byte; p += 2; }
                  printf("d %u\n", (unsigned)ctl_app_data(a, buf, (uint16_t)k)); break;
        case 'K': { const unsigned r = ctl_app_commit(); printf("k %u %u %u\n", r, (unsigned)ctl_app.refusal, (unsigned)ctl_app.load.error); } break;
        case 'S': { long v; sscanf(p, "%ld", &v); printf("s %u\n", (unsigned)ctl_app_command(1, (int32_t)v, 0, 0)); } break;
        case 'E': sscanf(p, "%lu", &a); printf("e %u\n", (unsigned)ctl_app_command(0, 0, 1, (uint8_t)a)); break;
        case 'X': while (sscanf(p, "%2x", &byte) == 1) { sim.rx[sim.rx_n++ & 255u] = (uint8_t)byte; p += 2; }
                  ctl_app_poll(); ctl_app_tx(0x55); printf("x %u %u\n", link_bytes, (unsigned)sim.tx_n); break;
        case 'T': sscanf(p, "%lu", &a);
                  while (a--) {
                      const uint32_t before = ctl_app.periods;
                      sim.elapsed = 1;
                      ctl_app_poll();
                      if (ctl_app.periods != before) {
                          printf("p %u %ld %ld %u %u %u %u %u\n", (unsigned)ctl_app.code, (long)ctl_app.measurement, (long)ctl_app.output,
                                 (unsigned)sim.duty, (unsigned)sim.dir, (unsigned)ctl_app.enable, (unsigned)ctl_app.fault, (unsigned)ctl_app.saturated);
                          pos += (sim.dir ? 4L : -4L) * (long)sim.duty;
                          if (pos < 0) pos = 0;
                          if (pos > 1023L * 64L) pos = 1023L * 64L;
                          sim.code = (uint16_t)(pos / 64);
                      }
                  }
                  break;
        default: break;
        }
    }
    return 0;
}
'''
plain = lambda name, nodes, period=0.01: C.design(name, [('sp', 'setpoint', dict(lo=-1.0, hi=1.0, unit='rad'), []), ('y', 'measurement', dict(unit='rad'), []),
                                                         ('err', 'sum', dict(signs=[1, -1]), ['sp', 'y'])] + nodes + [('out', 'output', dict(actuator='drive', unit='V'), [nodes[-1][0]])], period)
IMG = dict(general=VM.image(FX.compile_design(C.pid_loop('general', 2.0, 0.0, 0.0), 12), 1),
           precise=VM.image(FX.compile_design(C.pid_loop('precise', 4.0, 0.0, 0.02), 12), 1),
           no_measurement=VM.image(FX.compile_design(C.design('ff', [
               ('sp', 'setpoint', dict(lo=-1.0, hi=1.0, unit='rad'), []), ('ff', 'feedforward', dict(unit='rad'), []),
               ('s', 'sum', dict(signs=[1, 1]), ['sp', 'ff']), ('out', 'output', dict(actuator='drive', unit='V'), ['s'])]), 12), 1),
           other_bits=VM.image(FX.compile_design(C.pid_loop('bits16', 2.0, 1.0, 0.0), 16), 1),
           three_in=VM.image(FX.compile_design(C.CAPPED, 12), 1),
           odd_period=VM.image(FX.compile_design(plain('odd', [('g', 'gain', dict(k=1.0), ['err'])], 0.0025), 12), 1),
           boom=VM.image(FX.compile_design(plain('boom', [('g', 'gain', dict(k=1000000.0), ['err'])]), 12), 1))


def load(name):
    img = IMG[name]
    return ['B %d' % len(img)] + ['D %d %s' % (o, img[o:o + 48].hex()) for o in range(0, len(img), 48)]


SCRIPT = (['A', 'K', 'S 100', 'T 30', 'P 512'] + load('general') + ['K', 'T 50', 'E 1', 'S 2048', 'S 5000', 'T 4000']
          + load('precise') + ['K', 'T 100', 'E 0', 'K', 'E 1', 'S -2048', 'T 4000', 'E 0']
          + load('other_bits') + ['K'] + load('three_in') + ['K'] + load('no_measurement') + ['K'] + load('odd_period') + ['K', 'E 1', 'S 0', 'T 2000', 'E 0']
          + load('boom') + ['K', 'E 1', 'S 4096', 'T 30', 'S 0', 'E 1', 'X 4c50aa'])


def model(script):
    m, pos, out, rx, tx = FW.AppModel(KNOBS, CAPS, P['scale']), 0, [], 0, 0
    for ln in script:
        c, arg = ln[0], ln[2:]
        if c == 'A':
            out.append('a %d %d %d %d %d %d 8 1 1 1 1 1' % (KNOBS['tick_prescaler'], KNOBS['tick_hz'], KNOBS['adc_prescaler'], KNOBS['adc_channel'],
                                                            KNOBS['pwm_prescaler'], KNOBS['baud']))
        elif c == 'P':
            pos = int(arg) * 64
        elif c == 'B':
            out.append('b %d' % m.begin(int(arg)))
        elif c == 'D':
            o, hx = arg.split()
            out.append('d %d' % m.data(int(o), bytes.fromhex(hx)))
        elif c == 'K':
            out.append('k %d %d %d' % (m.commit(pos // 64), m.refusal, m.load.error))
        elif c == 'S':
            out.append('s %d' % m.command(setpoint=int(arg)))
        elif c == 'E':
            out.append('e %d' % m.command(enable=int(arg)))
        elif c == 'X':
            rx, tx = rx + len(arg) // 2, tx + 1
            out.append('x %d %d' % (rx, tx))
        elif c == 'T':
            for _ in range(int(arg)):
                if m.tick_(pos // 64):
                    out.append('p %d %d %d %d %d %d %d %d' % (m.code, m.measurement, m.output, m.duty, m.dir, m.enable, m.fault, m.saturated))
                    pos = min(1023 * 64, max(0, pos + (4 if m.dir else -4) * m.duty))
    return out, m


WANT, mfin = model(SCRIPT)
per = [w.split() for w in WANT if w[0] == 'p']
ks = [w for w in WANT if w[0] == 'k']
runs, cur = [], []
for w in WANT:
    if w[0] == 'p':
        cur.append([int(x) for x in w.split()[1:]])
    elif cur and w[0] in 'ek':
        runs.append(cur)
        cur = []
check('the model of the loop, run against a simulated mechanism: with no program nothing is timed and a command is '
      'refused; the general controller, loaded as bytes, takes the sensor from code 512 to %d (asked: 768; proportional '
      'only, so it rests where the duty rounds to 0); a new program '
      'committed while the loop is ON is refused (%r), the loop keeps running the old one, and with the loop off the '
      'precise controller is committed and takes it to %d (asked: 256). Programs this build cannot run are refused '
      'with the reason, the running one untouched: %s; %s; %s; %s. A program whose arithmetic leaves 32 bits turns the '
      'loop off (fault) with the drive at 0, and further commands are answered busy'
      % (runs[1][-1][0], VM.RESULTS[VM.R_BUSY], runs[3][-1][0], FW.REFUSALS[FW.R_FRAC], VM.ERRORS[VM.E_IO], FW.REFUSALS[FW.R_SHAPE], FW.REFUSALS[FW.R_PERIOD]),
      WANT[1:3] == ['k %d 0 0' % VM.R_NOT_BEGUN, 's %d' % FW.INVALID] and ks[1] == 'k 0 0 0' and abs(runs[1][-1][0] - 768) <= 3
      and ks[2] == 'k %d 0 0' % VM.R_BUSY and ks[3] == 'k 0 0 0' and abs(runs[3][-1][0] - 256) <= 2
      and ks[4:8] == ['k %d %d %d' % (VM.R_PROGRAM, r, e_) for r, e_ in ((FW.R_FRAC, 0), (0, VM.E_IO), (FW.R_SHAPE, 0), (FW.R_PERIOD, 0))]
      and abs(runs[4][-1][0] - 512) <= 2 and mfin.fault and not mfin.enable and per[-1][3:5] == ['0', '0'] and per[-1][7] == '1'
      and WANT[-3:-1] == ['s %d' % FW.BUSY, 'e %d' % FW.BUSY] and 's %d' % FW.INVALID in WANT[10:25],
      (ks, [r[-1] for r in runs], WANT[-4:]))

CC = shutil.which('cc') or shutil.which('gcc')
if not CC:
    skipped.append('no C compiler on this host: the loop\'s C was NOT compared with its model')
else:
    tmp = tempfile.mkdtemp(prefix='ctl-app-')
    try:
        for n, t in P['files'].items():
            open(os.path.join(tmp, n), 'w').write(STUB if n == P['hal_header'] else t)
        open(os.path.join(tmp, 'host_main.c'), 'w').write(HARNESS)
        exe = os.path.join(tmp, 'app')
        b = subprocess.run([CC, '-std=c99', '-O2', '-Wall', '-Wextra', '-Werror', '-pedantic', '-o', exe, os.path.join(tmp, 'host_main.c')],
                           capture_output=True, text=True, timeout=120)
        check('the loop\'s C (the project\'s own ctl_app.c, ctl_app_cfg.h and ctl_vm.h) builds on the host against the '
              'stand-in HAL with -Wall -Wextra -Werror -pedantic (C99)', b.returncode == 0, b.stderr[:2000])
        if b.returncode == 0:
            r = subprocess.run([exe], input='\n'.join(SCRIPT) + '\n', capture_output=True, text=True, timeout=120)
            got = r.stdout.split('\n')[:-1]
            check('and it does what the model does, line for line over %d control periods and %d commands and program '
                  'parts: the same readings, outputs, duties and directions, the same answers and refusals; it asks the '
                  'HAL for the stated tick, converter, PWM and link settings at start, hands received bytes to the link '
                  'and can send' % (len(per), len(WANT) - len(per)),
                  got == WANT, next(((i, g, w) for i, (g, w) in enumerate(zip(got, WANT)) if g != w), (len(got), len(WANT), r.stderr[:300])))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    for s in skipped:
        print('SKIPPED %s' % s)
    print('%d/%d checks passed' % (sum(ok), len(ok)))
    return 0 if all(ok) else 1


if __name__ == '__main__':
    sys.exit(main())
