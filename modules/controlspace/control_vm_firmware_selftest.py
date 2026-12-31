"""Selftest of controlspace.custom.control_vm_firmware (cs-12): the firmware around the interpreter, generated over the
HAL from one C-atom declaration: what the HAL answers per chip, the generated project for a chip it can answer for,
and the loop's C with its link built on the host (a stand-in HAL header under the chip header's own name, every other
file byte for byte the chip's) against its Python model: the bytes it sends are compared with the model's, byte for
byte. Host only: the ATmega328P build and its run on the simulated chip are control_vm_firmware_avr_selftest's.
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

from controlspace.custom import control_vm_cases as C
from controlspace.custom import control_fixed as FX
from controlspace.custom import control_vm as VM
from controlspace.custom import control_device as DV
from controlspace.custom import control_vm_firmware as FW
from controlspace.custom import control_vm_link as LK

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


from controlspace.custom.control_vm_cases import (KNOBS, PINS, CAPS, SENSOR, DRIVE, BAUD_OP, LINK, C3_PINS, DESIGNS, IMG, SSPEC, PSPEC, DEV_ID, STORE, CORE)  # noqa: E402

iso = FW.isotope()
fit_avr, fit_c3 = FW.fit('atmega328p'), FW.fit('esp32c3')
ans_c3 = FW.answer('esp32c3', C3_PINS, BAUD_OP)
check('the loop is a C-atom of the controlspace module\'s own catalogue, found by the HAL beside the board module\'s, and '
      'the HAL answers for each chip from its declared needs (%d operations over %d variables): on the ATmega328P it '
      'fits with %s and the drive on any of %d pins (%s); on the ESP32-C3 it does not yet (its GPIO needs fit; our rules '
      'for that chip record no timer, converter, UART, PWM or interrupt handler), and the answer names each missing need: %s'
      % (sum(len(v) for v in iso['requires'].values()), len(iso['requires']), fit_avr[0]['instances'],
         sum(1 for r in fit_avr if r['verdict'] == 'fits'), ', '.join(r['pin'] for r in fit_avr if r['verdict'] == 'fits'),
         fit_c3[0]['why']),
      iso['owner'] == 'controlspace' and [r['pin'] for r in fit_avr if r['verdict'] == 'fits'] == ['PB1', 'PB2', 'PB3', 'PD5', 'PD6']
      and not any(r['verdict'] == 'fits' for r in fit_c3) and ans_c3['viable'] is False
      and {n['operation'] for n in ans_c3['missing']} >= {'timer.handler', 'adc.result', 'uart.rx_handler', 'pwm.set_duty', 'cpu.irq_enable_all'}
      and all(n['verdict'] == 'fits' for n in ans_c3['needs'] if n['operation'].startswith('gpio.')), (fit_avr[:2], ans_c3['missing'][:3]))

P = C.project()
hal = P['files'][P['hal_header']]
app = P['files']['ctl_app.c']
defs = {m.group(1): m.group(2) or '' for m in re.finditer(r'^#define (HAL_[A-Z0-9_]+)(\([^)]*\))? ', hal, re.M)}
names = {n['name'] for n in P['needs']}
check('the generated project for the ATmega328P is plain C: %s. Its HAL header (%d lines) holds only the units this '
      'isotope requires, each also under the role name the C calls (%d names); the loop\'s C and its link name NO '
      'register and have no interrupt syntax of their own: the tick\'s and the receiver\'s handlers are declared with the '
      'HAL\'s own headers (on this chip %s and %s) and the global enable is the HAL\'s (%s). Every HAL name called is a '
      'declared need. The two codec headers are the framework\'s generated ones, unedited. The interpreter\'s arrays take '
      '%d bytes of RAM at the stated capacities'
      % (', '.join(sorted(P['files'])), hal.count('\n'), len(names), re.search(r'#define HAL_TIMER_HANDLER_TIMER2 (.*)', hal).group(1), re.search(r'#define HAL_UART_RX_HANDLER_USART0 (.*)', hal).group(1),
         'sei()', P['ram_bytes']),
      sorted(P['files']) == sorted(['ctl_app.c', 'ctl_app_cfg.h', 'ctl_core.h', 'ctl_edge.h', 'ctl_link.h', 'ctl_sense_adc.h', 'ctl_store.h', 'ctl_vm.h', 'controlloopstate_packets.h',
                                    'controlprogrampart_packets.h', P['hal_header']]) and names <= set(defs)
      and not re.search(r'\b(ISR|_vect|sei|cli|PORT[A-D]|DDR[A-D]|TCCR|UCSR|ADCSRA|EECR|EEAR|EEDR|eeprom|avr/)\b', app + P['files']['ctl_link.h'] + P['files']['ctl_store.h'] + P['files']['ctl_vm.h'] + P['files']['ctl_sense_adc.h'])
      and '#define HAL_TIMER_HANDLER_TIMER2 ISR(TIMER2_COMPA_vect)' in hal and '#define HAL_UART_RX_HANDLER_USART0 ISR(USART_RX_vect)' in hal
      and 'sei();' in hal and '<avr/interrupt.h>' in hal and P['ram_bytes'] == 640
      and P['files']['controlprogrampart_packets.h'] == FW.codec(LINK['name_max'])['files']['controlprogrampart_packets.h']
      and 'uint16_t data_len;' in P['files']['controlprogrampart_packets.h']
      and '#define CTL_APP_SENSE_AT_ZERO -4096L' in P['files']['ctl_app_cfg.h'] and P['scale'] == dict(sense_at_zero=-4096, sense_span=8192, drive_full=20480),
      sorted(names - set(defs)))
e = lambda **k: bad(lambda: FW.project(**dict(dict(soc='atmega328p', pins=PINS, knobs=KNOBS, caps=CAPS, sensor=SENSOR, drive=DRIVE, link=LINK, baud_op=BAUD_OP, store=STORE, core=CORE), **k)))
check('nothing has a default and nothing is guessed: a knob left out, a capacity left out, no baud-rate operation, a '
      'sensor without its source, a link left out or without its name, a ring that is not a power of two, reports closer '
      'together than a report takes to send (%r), a pin with no PWM (%r) and the ESP32-C3 (%r) are each refused by name'
      % (e(link=dict(LINK, idle_report_ticks=5))[:120], e(pins=dict(PINS, drive_pin='PD7'))[:110], e(soc='esp32c3', pins=C3_PINS)[:110]),
      'tick_hz' in e(knobs={k: v for k, v in KNOBS.items() if k != 'tick_hz'}) and 'no default' in e(caps=dict(nodes=4))
      and 'baud_op' in e(baud_op=None) and 'source' in e(sensor=dict(SENSOR, source='')) and 'state the link' in e(link=None)
      and 'loop_name' in e(link=dict(LINK, loop_name='')) and 'power of two' in e(link=dict(LINK, rx_ring=48))
      and 'report less often' in e(link=dict(LINK, idle_report_ticks=5))
      and 'pwm' in e(pins=dict(PINS, drive_pin='PD7')) and 'cannot be given this firmware yet' in e(soc='esp32c3', pins=C3_PINS)
      and 'state the kept storage' in e(store=None) and 'source' in e(store=dict(STORE, source=''))
      and 'more than the 1024 bytes' in e(store=dict(STORE, slots=5)) and 'smallest program' in e(store=dict(STORE, slot_bytes=16))
      and 'name_max' in e(link={k: v for k, v in LINK.items() if k != 'name_max'}) and 'name_max 64' in e(link=dict(LINK, name_max=64))
      and 'loop_name' in e(link=dict(LINK, name_max=5)) and 'this build holds a name of at most 16' in e(link=dict(LINK, name_max=16))
      and 'core design name' in e(core=dict(CORE, design=dict(CORE['design'], name='x' * 33)))
      and '[33];' in P['files']['controlloopstate_packets.h'] and '[64];' not in P['files']['controlloopstate_packets.h']
      and 'uint8_t data[64];' in P['files']['controlprogrampart_packets.h']
      and 'state the core controller' in e(core=None) and 'at_restart' in e(core=dict(design=CORE['design']))
      and 'state one of off, hold' in e(core=dict(CORE, at_restart='on'))
      and FW.REFUSALS[FW.R_SHAPE] in e(core=dict(CORE, design=DESIGNS['three_in'])) and FW.REFUSALS[FW.R_PERIOD] in e(core=dict(CORE, design=DESIGNS['odd_period'])))

# ---- the loop's C on the host. The stand-in HAL header has the chip header's file name and the SAME role names with
# the same arguments; it stores what was asked in a simulated chip. Every other file is the ATmega328P project's own
# bytes. The two handlers are plain functions here, called by the harness as the chip would call them.
STUB = r'''
#ifndef HOST_HAL_STANDIN_H
#define HOST_HAL_STANDIN_H
#include <stdint.h>
typedef struct {
    unsigned long tick_hz, baud, tx_n;
    unsigned tick_prescaler, adc_prescaler, pwm_prescaler, channel, conversions, order, tx_budget;
    uint16_t code, duty;
    uint8_t dir, frame, tx_on, rx_on, drive_out, dir_out, connected, rx_byte, tick_irq, rx_irq, irq_all, irq_order;
    uint8_t tx[1 << 20];
    uint8_t nv[1024];                       /* the kept storage: erased bytes read 0xFF */
    unsigned nv_wait, nv_write_polls;       /* after a write, `ready` answers no this many times */
    unsigned long nv_writes, nv_stuck;      /* writes asked for; an address whose cell no longer takes one */
} sim_t;
extern sim_t sim;
void sim_tick_isr(void);
void sim_rx_isr(void);
#define HAL_TICK_INIT_CTC(prescaler, hz) do { sim.tick_prescaler = (prescaler); sim.tick_hz = (hz); sim.order++; } while (0)
#define HAL_TICK_IRQ_ENABLE() do { sim.tick_irq = 1; sim.order++; } while (0)
#define HAL_TICK_HANDLER void sim_tick_isr(void)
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
#define HAL_UART_RX_IRQ_ENABLE() do { sim.rx_irq = 1; sim.order++; } while (0)
#define HAL_UART_RX_HANDLER void sim_rx_isr(void)
#define HAL_UART_TX_READY() (sim.tx_budget != 0u)
#define HAL_UART_WRITE(byte) do { sim.tx[sim.tx_n++] = (uint8_t)(byte); sim.tx_budget--; } while (0)
#define HAL_UART_READ() (sim.rx_byte)
#define HAL_CPU_IRQ_ENABLE_ALL() do { sim.irq_all = 1; sim.irq_order = (uint8_t)(++sim.order); } while (0)
#define HAL_STORE_READY() (sim.nv_wait ? (sim.nv_wait--, 0) : 1)
#define HAL_STORE_READ(addr) (sim.nv[(addr)])
#define HAL_STORE_WRITE(addr, value) do { if ((unsigned long)(addr) != sim.nv_stuck) sim.nv[(addr)] = (uint8_t)(value); sim.nv_writes++; sim.nv_wait = sim.nv_write_polls; } while (0)
#endif
'''
sdefs = {m.group(1): m.group(2) or '' for m in re.finditer(r'^#define (HAL_[A-Z0-9_]+)(\([^)]*\))? ', STUB, re.M)}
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
static long pos = 0;                      /* the simulated mechanism: the sensor's code x 64 */
static unsigned budget = 0;               /* bytes the transmitter takes in one pass; 0 = all */
static void pass(int tick)
{
    const uint32_t before = ctl_app.periods;
    if (tick) sim_tick_isr();
    sim.tx_budget = budget ? budget : 0x7FFFFFFFu;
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
int main(void)
{
    static char line[8000];
    unsigned long i;
    memset(sim.nv, 0xFF, sizeof sim.nv);
    sim.nv_stuck = 0xFFFFFFFFUL;
    ctl_app_init();
    while (fgets(line, sizeof line, stdin)) {
        char *p = line + 2;
        unsigned long a = 0; unsigned byte;
        switch (line[0]) {
        case 'A': printf("a %u %lu %u %u %u %lu %u %u %u %u %u %u %u %u %u %u\n", sim.tick_prescaler, sim.tick_hz, sim.adc_prescaler, sim.channel,
                         sim.pwm_prescaler, sim.baud, (unsigned)sim.frame, (unsigned)sim.tx_on, (unsigned)sim.rx_on,
                         (unsigned)sim.drive_out, (unsigned)sim.dir_out, (unsigned)sim.connected, (unsigned)sim.tick_irq,
                         (unsigned)sim.rx_irq, (unsigned)sim.irq_all, (unsigned)(sim.irq_order == sim.order)); break;
        case 'P': sscanf(p, "%lu", &a); pos = (long)a * 64; sim.code = (uint16_t)a; break;
        case 'R': sscanf(p, "%lu", &a); budget = (unsigned)a; break;
        case 'X': while (sscanf(p, "%2x", &byte) == 1) { sim.rx_byte = (uint8_t)byte; sim_rx_isr(); p += 2; } break;
        case 'L': sscanf(p, "%lu", &a); while (a--) pass(0); break;
        case 'T': sscanf(p, "%lu", &a); while (a--) pass(1); break;
        case 'K': sscanf(p, "%lu", &a); while (a--) sim_tick_isr(); break;
        case 'S': printf("s %lu %u %u %lu %lu %u %u %u\n", (unsigned long)ctl_app.periods, (unsigned)ctl_app.behind, (unsigned)ctl_rx_lost,
                         (unsigned long)ctl_link.skipped, (unsigned long)ctl_link.frames, (unsigned)ctl_link.last_command_id,
                         (unsigned)ctl_app.load.have, (unsigned)ctl_app.refusal); break;
        case 'Q': printf("q %lu %lu\n", (unsigned long)ctl_link.quiet, (unsigned long)ctl_link.silenced); break;
        case 'W': sscanf(p, "%lu", &a); sim.nv_write_polls = (unsigned)a; break;
        case 'U': sscanf(p, "%lu", &a); sim.nv_stuck = a; break;
        case 'F': sscanf(p, "%lu", &a); sim.nv[a] ^= 1u; break;
        case 'Z': sim.nv_wait = 0; ctl_app_init(); break;       /* a restart: RAM starts over, the kept storage stays */
        case 'D': printf("d %lu %u %u ", sim.nv_writes, (unsigned)ctl_store.writes, (unsigned)ctl_store.phase);
                  for (i = 0; i < sizeof sim.nv; i++) printf("%02x", (unsigned)sim.nv[i]);
                  printf("\n"); break;
        default: break;
        }
    }
    printf("t ");
    for (i = 0; i < sim.tx_n; i++) printf("%02x", (unsigned)sim.tx[i]);
    printf("\n");
    return 0;
}
'''
ids = iter(range(1, 60000))
seqs = iter(range(1, 60000))


def down(frame, chunk=32, polls=1):
    """A frame arrives a few bytes at a time, the main loop running between (the ring holds 63)."""
    out = []
    for o in range(0, len(frame), chunk):
        out += ['X ' + frame[o:o + chunk].hex(), 'L %d' % polls]
    return out


def cmd(setpoint=None, enable=None, cid=None, dev=None, **more):
    c = dict(command_id=next(ids) if cid is None else cid, **more)
    if setpoint is not None:
        c['setpoint'] = setpoint
    if enable is not None:
        c['enable'] = enable
    return DV.command_frame(SSPEC, next(seqs), c, device_id=DEV_ID if dev is None else dev)


def load(name, design=None, commit=True):
    ps = VM.parts(IMG[name], '', design or DESIGNS[name]['name'], 3, next(ids))
    for _ in ps[1:]:
        next(ids)
    out = []
    for part in ps if commit else ps[:-1]:
        out += down(LK.part_frame(PSPEC, next(seqs), part, DEV_ID)) + ['L 2']
    return out, ps


def commit_only(design):
    return down(LK.part_frame(PSPEC, next(seqs), dict(command_id=next(ids), design=design, design_rev=3, step='commit'), DEV_ID)) + ['L 2']


SCRIPT = ['A', 'T 250'] + down(cmd(setpoint=0.25)) + ['T 100', 'P 512']
g_lines, g_parts = load('general')
SCRIPT += g_lines + ['S', 'T 50'] + down(cmd(enable=True)) + down(cmd(setpoint=0.5)) + down(cmd(setpoint=1.5)) + ['T 4000', 'S']
# a new program while the loop is ON: its parts are taken, its commit is refused, the old one keeps running
p_lines, p_parts = load('precise', commit=False)
SCRIPT += p_lines + commit_only('precise') + ['T 100'] + down(cmd(enable=False)) + commit_only('precise') + ['T 20']
SCRIPT += down(cmd(enable=True)) + down(cmd(setpoint=-0.5)) + ['T 4000'] + down(cmd(enable=False)) + ['T 20', 'S']
for bad_one in ('other_bits', 'three_in', 'no_measurement', 'odd_period'):
    SCRIPT += load(bad_one)[0]
# a controller with memory (an integrator), so a period more or less would show
SCRIPT += load('integral')[0] + down(cmd(enable=True)) + down(cmd(setpoint=0.0)) + ['T 3000'] + down(cmd(enable=False)) + ['T 20', 'S']
# the link's own cases: a part heard twice, a flipped bit, noise before a frame, another board's frame, a command that sets
# a report field, a part without what its step needs, a commit with nothing begun
again = LK.part_frame(PSPEC, next(seqs), dict(command_id=next(ids), design='general', design_rev=3, step='begin', total=len(IMG['general'])), DEV_ID)
FLIP_ID, OTHER_ID, FIELD_ID = next(ids), next(ids), next(ids)
flipped = bytearray(cmd(enable=True, cid=FLIP_ID)); flipped[15] ^= 0x10
SCRIPT += down(again) + ['L 2'] + down(again) + ['L 2'] + down(bytes(flipped)) + ['L 2'] + down(b'\x4c\x50\x02\x01noise\x4c' + cmd(setpoint=0.125)) + ['T 20']
SCRIPT += down(cmd(enable=True, dev=DEV_ID + 1, cid=OTHER_ID)) + down(cmd(enable=True, status='active', cid=FIELD_ID)) + ['T 120']
SCRIPT += down(LK.part_frame(PSPEC, next(seqs), dict(command_id=next(ids), step='data', offset=0), DEV_ID)) + ['L 2']
SCRIPT += down(LK.part_frame(PSPEC, next(seqs), dict(command_id=next(ids), step='begin', total=4), DEV_ID)) + ['L 2'] + commit_only('none') + ['T 20', 'S']
# a slow line (1 byte leaves per pass): an answer waits for the report that is leaving and is not lost; a report that
# falls due while a frame is leaving is skipped and counted
SCRIPT += ['R 1', 'T 100'] + down(LK.part_frame(PSPEC, next(seqs), dict(command_id=next(ids), step='commit', design='x', design_rev=3), DEV_ID)) + ['T 300', 'R 0', 'T 30', 'S']
SLOW_ID = next(ids) - 1
# more bytes than the ring holds with the main loop not running: counted, the frame is lost, and it is sent again
big, cut = cmd(setpoint=0.25), cmd(setpoint=0.125)
SCRIPT += ['X ' + (big + cut).hex(), 'L 1', 'T 20', 'S'] + down(cut) + ['T 20', 'S']
# ticks that pile up while the main loop is away are all served, one a pass
SCRIPT += ['K 37', 'L 40', 'S']
# a program whose arithmetic leaves 32 bits
SCRIPT += load('boom')[0] + down(cmd(enable=True)) + down(cmd(setpoint=1.0)) + ['T 200'] + down(cmd(setpoint=0.0)) + ['T 120', 'S']


def model(script, tx_log=None, proj=None):
    proj = proj or P
    m = LK.DeviceModel(KNOBS, CAPS, P['scale'], proj['link'], store=P['store'], core=proj['core'])
    pos, out, tx = 0, [], bytearray()

    def one(tick):
        nonlocal pos
        before = m.app.periods
        if tick:
            m.tick()
        sent = m.poll(pos // 64)
        tx.extend(sent)
        if tx_log is not None and sent:
            tx_log.append(sent)
        if m.app.periods != before:
            a = m.app
            out.append('p %d %d %d %d %d %d %d %d' % (a.code, a.measurement, a.output, a.duty, a.dir, a.enable, a.fault, a.saturated))
            pos = min(1023 * 64, max(0, pos + (4 if a.dir else -4) * a.duty))
    for ln in script:
        c, arg = ln[0], ln[2:]
        if c == 'A':
            out.append('a %d %d %d %d %d %d 8 1 1 1 1 1 1 1 1 1' % (KNOBS['tick_prescaler'], KNOBS['tick_hz'], KNOBS['adc_prescaler'], KNOBS['adc_channel'],
                                                                    KNOBS['pwm_prescaler'], KNOBS['baud']))
        elif c == 'P':
            pos = int(arg) * 64
        elif c == 'R':
            m.tx_per_poll = int(arg) or None
        elif c == 'X':
            m.rx(bytes.fromhex(arg))
        elif c in 'LT':
            for _ in range(int(arg)):
                one(c == 'T')
        elif c == 'K':
            for _ in range(int(arg)):
                m.tick()
        elif c == 'W':
            m.store.write_polls = int(arg)
        elif c == 'U':
            m.store.stuck = {int(arg)}
        elif c == 'F':
            m.store.mem[int(arg)] ^= 1
        elif c == 'Z':                                     # a restart: RAM starts over, the kept storage stays
            old = m
            m = LK.DeviceModel(KNOBS, CAPS, P['scale'], proj['link'], tx_per_poll=old.tx_per_poll, store=P['store'], core=proj['core'], mem=old.store.mem,
                               write_polls=old.store.write_polls, code=pos // 64)
            m.store.stuck, m.store.all_writes = old.store.stuck, old.store.all_writes
        elif c == 'D':
            out.append('d %d %d %d %s' % (m.store.all_writes, m.store.writes, m.store.phase, bytes(m.store.mem).hex()))
        elif c == 'Q':                                     # cs-19: periods on with nothing heard, and times turned off for it
            out.append('q %d %d' % (m.quiet, m.silenced))
        elif c == 'S':
            out.append('s %d %d %d %d %d %d %d %d' % (m.app.periods, m.behind, m.rx_lost, m.skipped, m.frames, m.last_command_id,
                                                      int(m.app.load.machine is not None), m.app.refusal))
    out.append('t ' + bytes(tx).hex())
    return out, m


WANT, mfin = model(SCRIPT)
UP = LK.Reader(device_id=DEV_ID).feed(bytes.fromhex(WANT[-1][2:]))
states = [v for k, v in UP if k == 'state']
answers = [v for k, v in UP if k == 'answer']
by_id = {a['command_id']: a for a in answers}
g_ok = [by_id[p_['command_id']] for p_ in g_parts]
runs, cur = [], []
for w in WANT:
    if w[0] == 'p':
        cur.append([int(x) for x in w.split()[1:]])
    elif cur and w[0] == 's':
        runs.append(cur)
        cur = []
svals = [[int(x) for x in w.split()[1:]] for w in WANT if w[0] == 's']
first_with = next(i for i, s_ in enumerate(states) if 'design' in s_)
refused = [(a['result'], a['reason']) for a in answers if a['result'] == 'program']
check('the model of the firmware with its link, read back from the BYTES it sends (the host\'s own reader): with no program '
      'it still reports (%d reports, each without the values a loop with no program does not have, and never a '
      'boot_session), and a command is answered rejected-invalid by its number; the general controller arrives as %d '
      'parts, each answered ok by its number with the bytes held so far (%s), and from then on reports name the design '
      'and its revision (%r rev %d)'
      % (first_with, len(g_parts), ', '.join(str(a['offset']) for a in g_ok[:-1]), states[first_with]['design'], states[first_with]['design_rev']),
      first_with >= 3 and all('measurement' not in s_ and 'design' not in s_ and 'boot_session' not in s_ for s_ in states[:first_with])
      and states[first_with - 1]['last_command_id'] == 1 and states[first_with - 1]['last_command_result'] == 'rejected-invalid'
      and [a['result'] for a in g_ok] == ['ok'] * len(g_parts) and g_ok[-2]['offset'] == len(IMG['general']) and g_ok[0]['total'] == len(IMG['general'])
      and states[first_with]['design'] == 'general' and states[first_with]['design_rev'] == 3 and not any('boot_session' in s_ for s_ in states),
      (first_with, g_ok[:2], states[first_with]))
on = [s_ for s_ in states if s_.get('design') == 'general' and s_['enable']]
check('commands through the link drive the loop against the simulated mechanism: enabled and sent to 0.5 rad the general '
      'controller takes the sensor from code 512 to %d (asked: 768; proportional only, so it rests where the duty rounds '
      'to 0) and its reports say so (setpoint %.4f, measurement %.4f rad, status %s); a setpoint outside the design\'s '
      'travel is answered rejected-invalid and not applied; a new program\'s commit while the loop is ON is answered '
      '%r, the old one keeps running; with the loop off the same commit is answered ok and the precise controller '
      'takes it to %d (asked: 256)'
      % (runs[0][-1][0], on[-1]['setpoint'], on[-1]['measurement'], on[-1]['status'], 'busy', runs[1][-1][0]),
      abs(runs[0][-1][0] - 768) <= 3 and on[-1]['setpoint'] == 0.5 and abs(on[-1]['measurement'] - 0.5) < 0.01
      and any(s_['last_command_result'] == 'rejected-invalid' and s_['setpoint'] == 0.5 for s_ in on)
      and [a['result'] for a in answers if a['step'] == 'commit'][1:3] == ['busy', 'ok'] and abs(runs[1][-1][0] - 256) <= 2
      and any(s_.get('design') == 'precise' for s_ in states), ([r[-1] for r in runs[:2]], on[-1]))
check('programs this build cannot run are refused at commit with the reason as a word of the answer, the running one '
      'untouched: %s. A controller with memory (an integrator: every output depends on all the periods before it) is '
      'loaded the same way and run for %d periods, %d distinct outputs (it overshoots this mechanism, to code %d, and '
      'comes back: its tuning is not what is tested)'
      % ('; '.join('%s' % r[1] for r in refused[:4]), len(runs[2]), len({r[2] for r in runs[2]}), max(r[0] for r in runs[2])),
      refused[:4] == [('program', 'loop-frac-bits'), ('program', 'io'), ('program', 'loop-shape'), ('program', 'loop-period')]
      and len({r[2] for r in runs[2]}) > 100 and max(r[0] for r in runs[2]) > 512 > runs[2][0][0]
      and any(s_.get('design') == 'integral' and s_['enable'] for s_ in states), (refused, runs[2][-1]))
check('the link\'s own cases: a part heard twice is answered twice and applied once (%d answers to one number); a frame '
      'with a flipped bit is not answered; a frame after noise is; another board\'s frame is ignored; a command that sets '
      'a report field, a data part with no bytes (%r) and a program of four bytes (%r) are refused; on a slow line an '
      'answer waits for the report that is leaving and %d report(s) that fell due meanwhile were skipped and counted; '
      'more bytes than the ring holds with the main loop away are counted lost (%d) and the frame, sent again, is '
      'taken; 37 ticks that piled up were all served (%d behind at most); a program whose arithmetic leaves 32 bits '
      'leaves the loop ON THE CORE, holding (status %s) and a later setpoint is answered rejected-busy'
      % (sum(1 for a in answers if a['command_id'] == [x for x in answers if x['step'] == 'begin' and x['total'] == len(IMG['general'])][-1]['command_id']),
         [a['result'] for a in answers if a['step'] == 'data' and a['result'] == 'malformed'][0],
         [a['result'] for a in answers if a['result'] in ('incomplete', 'too-large')][-1], svals[5][3], svals[6][2], svals[8][1], states[-1]['status']),
      sum(1 for a in answers if a['result'] == 'malformed') == 1 and svals[5][3] >= 1
      and not any(s_['last_command_id'] in (FLIP_ID, OTHER_ID) for s_ in states)
      and any(s_['last_command_id'] == FIELD_ID and s_['last_command_result'] == 'rejected-invalid' for s_ in states) and SLOW_ID in by_id and svals[4][3] == 0
      and svals[6][2] > 0 and svals[7][2] == svals[6][2] and svals[7][5] == svals[6][5] + 1
      and svals[8][1] == 37 and svals[8][0] - svals[7][0] >= 3 and states[-1]['status'] == 'fault' and states[-1]['last_command_result'] == 'rejected-busy'
      and mfin.app.fault == FW.FAULT_PROGRAM and mfin.app.enable and mfin.app.source == FW.SRC_CORE and states[-1]['design'] == CORE['design']['name'],
      (svals, states[-1]))

# ---------------------------------------------------------------- the kept library (cs-12c)
ID = {}


def part(tag=None, **k):
    cid = next(ids)
    if tag:
        ID[tag] = cid
    return down(LK.part_frame(PSPEC, next(seqs), dict(command_id=cid, **k), DEV_ID)) + ['L 2']


def keep(tag, name, slot, design=None):
    """-> (the lines that send `name` to `slot`, the keep part's frame again: the same number, to ask how it is getting on)."""
    ps = VM.parts(IMG[name], '', design or DESIGNS[name]['name'], 3, next(ids), slot=slot)
    for _ in ps[1:]:
        next(ids)
    ID[tag] = ps[-1]['command_id']
    lines = []
    for p_ in ps:
        lines += down(LK.part_frame(PSPEC, next(seqs), p_, DEV_ID)) + ['L 2']
    return lines, down(LK.part_frame(PSPEC, next(seqs), ps[-1], DEV_ID)) + ['L 2']


body = lambda name, design=None: FW.slot_body(design or DESIGNS[name]['name'], IMG[name])
SB = STORE['slot_bytes']
S2 = ['W 3', 'P 512', 'T 120']
k0, k0_again = keep('k0', 'general', 0)
S2 += k0 + ['T 40'] + k0_again + ['T 40'] + k0_again + ['T 3000'] + k0_again + ['D']
S2 += part('ask0', step='slot', slot=0) + part('ask1', step='slot', slot=1) + part('ask9', step='slot', slot=9)
S2 += part('sel0', step='select', slot=0) + ['T 30'] + down(cmd(enable=True)) + down(cmd(setpoint=0.5)) + ['T 1500', 'S']
# a second program is kept WHILE the loop runs the first; a begin meanwhile is refused (the store reads the arrived bytes)
k1, _ = keep('k1', 'integral', 1)
S2 += k1 + ['T 20'] + part('busy_begin', step='begin', total=len(IMG['firm'])) + ['T 4000', 'S', 'D']
S2 += part('sel1_on', step='select', slot=1) + down(cmd(enable=False)) + ['T 20'] + part('sel1', step='select', slot=1) + ['T 30']
S2 += down(cmd(enable=True)) + down(cmd(setpoint=0.0)) + ['T 1000'] + down(cmd(enable=False)) + ['T 20', 'S']
# the same program into the same slot: nothing is written. Another over it: only the bytes that differ
k0b, _ = keep('k0b', 'general', 0)
S2 += k0b + ['T 1500', 'D']
k0c, _ = keep('k0c', 'firm', 0)
S2 += k0c + ['T 3000', 'D']
# refused before a byte is written
S2 += part('keep_none', step='keep', slot=2)
S2 += keep('k_odd', 'odd_period', 2)[0] + keep('k_name', 'general', 2, design='a-name-longer-than-a-slot-keeps')[0] + keep('k_slot', 'general', 7)[0]
S2 += part('sel_none', step='select') + ['T 50', 'D']
# a cell that no longer takes a write (the staged program is still the general one)
STUCK = 2 * SB + 1 + 60
S2 += ['U %d' % STUCK] + part('k_stuck', step='keep', slot=2, design='general', design_rev=3) + ['T 3000', 'U 4000000000'] + part('ask2', step='slot', slot=2) + ['D']
# the power is lost while a program is being kept
k3, _ = keep('k3', 'general', 3)
S2 += k3 + ['T 60', 'D', 'Z', 'T 250'] + part('ask3', step='slot', slot=3) + part('ask1b', step='slot', slot=1)
S2 += part('sel1b', step='select', slot=1) + ['T 30'] + down(cmd(enable=True)) + down(cmd(setpoint=0.25)) + ['T 600'] + down(cmd(enable=False)) + ['T 20', 'S']
# a kept byte that has changed: one bit of slot 0's program, then one bit of its name
S2 += ['F %d' % (0 * SB + 1 + 7 + len('firm') + 30)] + part('sel0_bad', step='select', slot=0) + ['T 120']
S2 += ['F %d' % (0 * SB + 1 + 3)] + part('ask0_bad', step='slot', slot=0) + part('sel0_bad2', step='select', slot=0) + ['T 20']
# a question that arrives while a frame is leaving waits for the line
S2 += ['R 1', 'T 100'] + part('ask_unheard', step='slot', slot=1) + ['T 300', 'R 0', 'T 30'] + part('ask_heard', step='slot', slot=1) + ['T 20', 'S', 'D']

WANT2, m2 = model(S2)
UP2 = LK.Reader(device_id=DEV_ID).feed(bytes.fromhex(WANT2[-1][2:]))
st2 = [v for k, v in UP2 if k == 'state']
an2 = {}
for k, v in UP2:
    if k == 'answer':
        an2.setdefault(v['command_id'], []).append(v)
A = lambda tag: an2.get(ID[tag], [])
R = lambda tag: [a['result'] for a in A(tag)]
D2 = [(int(w.split()[1]), int(w.split()[2]), int(w.split()[3]), bytes.fromhex(w.split()[4])) for w in WANT2 if w[0] == 'd']
s2 = [[int(x) for x in w.split()[1:]] for w in WANT2 if w[0] == 's']
bg, bi, bf = body('general'), body('integral'), body('firm')
n_ff = lambda b: sum(1 for x in b if x != 0xFF)
k0a = A('k0')
check('a program is KEPT in storage that survives a restart (slot 0 of %d, each %d bytes): the general controller is sent '
      'as usual, with keep in place of commit; the board answers %r at once, and each time the keep is asked again says '
      'how many of the %d bytes are in place (%s), then %r, and %r again when asked after the end. The slot then holds '
      'the mark, the length, the name and their checksum, and the program (%d writes: one per byte that differed from '
      'the erased storage, and the mark, written last); asked what its slots hold it answers %r rev %d (%d bytes), %r and %r'
      % (STORE['slots'], SB, k0a[0]['result'], len(bg), ', '.join(str(a['offset']) for a in k0a[:3]), k0a[3]['result'], k0a[4]['result'],
         D2[0][0], A('ask0')[0].get('design'), A('ask0')[0].get('design_rev'), A('ask0')[0]['total'], R('ask1')[0], R('ask9')[0]),
      [a['result'] for a in k0a] == ['storing', 'storing', 'storing', 'ok', 'ok'] and k0a[0]['offset'] == 0 < k0a[1]['offset'] < k0a[2]['offset'] < len(bg)
      and k0a[3]['offset'] == k0a[3]['total'] == len(bg) and all(a['slot'] == 0 for a in k0a)
      and D2[0][0] == n_ff(bg) + 1 and D2[0][3][0] == FW.STORE_MARK and D2[0][3][1:1 + len(bg)] == bg and set(D2[0][3][SB:]) == {0xFF}
      and (A('ask0')[0].get('design'), A('ask0')[0].get('design_rev'), A('ask0')[0]['total']) == ('general', 3, len(IMG['general']))
      and R('ask1') == ['empty'] and R('ask9') == ['no-slot'] and 'design' not in A('ask1')[0], (k0a, D2[0][:3], A('ask0')))
on2 = [s_ for s_ in st2 if s_.get('design') == 'general' and s_['enable']]
check('SELECTING a slot runs what it holds, with no program crossing the link and NOTHING written (%d writes before, %d '
      'after the second keep began): the general controller runs from slot 0 (reports name it; sent to 0.5 rad it reads '
      '%.4f); while it RUNS a second program is kept in slot 1 (%d control periods ran during the store, none missed: '
      'the most ticks ever waiting was %d), a begin meanwhile is answered %r, a select with the loop on %r; with the loop '
      'off slot 1 is selected and the integral controller runs'
      % (D2[0][0], D2[0][0], on2[-1]['measurement'], s2[1][0] - s2[0][0], s2[1][1], R('busy_begin')[0], R('sel1_on')[0]),
      R('sel0') == ['ok'] and abs(on2[-1]['measurement'] - 0.5) < 0.01 and R('k1') == ['storing', 'ok'] and R('busy_begin') == ['store-busy']
      and s2[1][0] - s2[0][0] == 402 and s2[1][1] <= 1 and D2[1][0] == D2[0][0] + n_ff(bi) + 1 and D2[1][3][SB + 1:SB + 1 + len(bi)] == bi
      and R('sel1_on') == ['busy'] and R('sel1') == ['ok'] and any(s_.get('design') == 'integral' and s_['enable'] for s_ in st2),
      (R('sel0'), R('k1'), R('busy_begin'), s2[:2], D2[1][:3]))
differ = sum(1 for i_, x in enumerate(bf) if D2[2][3][1 + i_] != x)      # against what the slot held; bytes past the new end are left
check('writes are spent only where needed: the same program kept again in the same slot is answered ok with %d writes (it '
      'is compared first); another program kept over it (firm over general, %d bytes) costs %d writes: the %d bytes that '
      'differ and the mark twice (cleared before the first byte changes, set after the last was read back). A keep that '
      'cannot be done costs none: nothing begun (%r), a program this loop cannot time (%r: %s), a name longer than a slot '
      'keeps (%r), a slot the board does not have (%r), a select that names no slot (%r)'
      % (D2[2][0] - D2[1][0], len(bf), D2[3][0] - D2[2][0], differ, R('keep_none')[0], R('k_odd')[0], A('k_odd')[0]['reason'], R('k_name')[0],
         R('k_slot')[0], R('sel_none')[0]),
      R('k0b') == ['storing', 'ok'] and D2[2][0] == D2[1][0] and D2[2][3] == D2[1][3]
      and R('k0c') == ['storing', 'ok'] and D2[3][0] - D2[2][0] == differ + 2 and D2[3][3][1:1 + len(bf)] == bf and D2[3][3][0] == FW.STORE_MARK
      and R('keep_none') == ['not-begun'] and (R('k_odd'), A('k_odd')[0]['reason']) == (['program'], 'loop-period')
      and R('k_name') == ['name-too-long'] and R('k_slot') == ['no-slot'] and R('sel_none') == ['no-slot'] and D2[4][0] == D2[3][0]
      and D2[4][3] == D2[3][3], (R('k0b'), R('k0c'), [d[0] for d in D2], differ))
check('a slot never counts as kept unless every byte read back: with one cell that no longer takes a write (address %d) '
      'the keep ends %r and the slot reads %r (its mark was never set); and with the power lost part-way through a keep '
      '(%d writes into slot 3) the board restarts with NO program (its reports name no design), slot 3 reads %r, slot 1 '
      'still reads %r, and selecting it runs the integral controller without one byte of program sent since the restart'
      % (STUCK, R('k_stuck')[-1], R('ask2')[0], D2[6][0] - D2[5][0], R('ask3')[0], A('ask1b')[0].get('design')),
      R('k_stuck') == ['storing', 'store-failed'] and R('ask2') == ['empty'] and D2[5][3][2 * SB] == 0xFF and D2[5][3][STUCK] == 0xFF
      and D2[6][2] != 0 and 0 < D2[6][0] - D2[5][0] < n_ff(bg) and D2[6][3][3 * SB] == 0xFF
      and R('ask3') == ['empty'] and (A('ask1b')[0].get('design'), A('ask1b')[0].get('design_rev')) == ('integral', 3) and R('sel1b') == ['ok']
      and any('design' not in s_ and s_['seq'] <= 3 for s_ in st2[len(st2) // 2:])
      and any(s_.get('design') == 'integral' and s_['enable'] and s_['setpoint'] == 0.25 for s_ in st2[-40:]),
      (R('k_stuck'), R('ask2'), R('ask3'), A('ask1b'), R('sel1b'), [d[:3] for d in D2[5:7]]))
last2 = st2[-1]
check('a slot that no longer reads as it was kept is refused and the running program stays: with ONE BIT of slot 0\'s '
      'program changed a select is answered %r (%s: the program\'s own checksum) and the board goes on reporting %r; with '
      'one bit of its name changed the slot reads %r (the header\'s checksum) and a select is refused the same way. A '
      'question that arrives while a frame is leaving waits for the line and is then answered (%d answer, %r), like one asked later (%r). '
      'Over the whole scenario the board wrote %d bytes'
      % (R('sel0_bad')[0], A('sel0_bad')[0]['reason'], last2.get('design'), R('ask0_bad')[0], len(A('ask_unheard')), R('ask_unheard')[0], R('ask_heard')[0], D2[-1][0]),
      R('sel0_bad') == ['damaged'] and A('sel0_bad')[0]['reason'] == 'checksum' and R('ask0_bad') == ['damaged'] and R('sel0_bad2') == ['damaged']
      and A('sel0_bad2')[0]['reason'] == 'none' and last2.get('design') == 'integral' and R('ask_unheard') == ['ok'] and R('ask_heard') == ['ok']
      and D2[-1][0] == D2[6][0] and m2.app.load.loads == 1, (R('sel0_bad'), A('sel0_bad'), R('ask0_bad'), A('ask_unheard'), R('ask_heard'), last2))


# ---------------------------------------------------------------- the core controller (cs-12d)
CN = CORE['design']['name']
S3 = ['P 400', 'T 120'] + part('up_none', step='use-program') + part('uc', step='use-core') + ['T 30'] + down(cmd(enable=True)) + ['T 300', 'S']
S3 += down(cmd(setpoint=0.5)) + down(cmd(setpoint=1.5)) + ['T 5000', 'S']
# a program arrives WHILE the loop runs on the core, and the loop is then put on it
c_lines, c_parts = load('general')
S3 += c_lines + ['T 120'] + part('up', step='use-program') + ['T 120'] + down(cmd(setpoint=-0.5)) + ['T 5000', 'S']
# the program that RUNS cannot be replaced; on the core it can
f_lines, f_parts = load('firm', commit=False)
ID['commit_running'] = next(ids)
S3 += f_lines + down(LK.part_frame(PSPEC, next(seqs), dict(command_id=ID['commit_running'], design='firm', design_rev=3, step='commit'), DEV_ID)) + ['L 2']
S3 += part('uc2', step='use-core') + ['T 20']
ID['commit_on_core'] = next(ids)
S3 += down(LK.part_frame(PSPEC, next(seqs), dict(command_id=ID['commit_on_core'], design='firm', design_rev=3, step='commit'), DEV_ID)) + ['L 2', 'T 120']
S3 += part('up2', step='use-program') + ['T 300', 'S']
# a program whose arithmetic leaves 32 bits: the core takes over and holds; nothing but turning the loop off is taken
S3 += part('uc3', step='use-core') + load('boom')[0] + part('up3', step='use-program') + ['T 50'] + down(cmd(setpoint=1.0)) + ['T 300', 'S']
S3 += down(cmd(setpoint=0.0)) + part('up_faulted', step='use-program') + ['T 120'] + down(cmd(enable=False)) + ['T 120'] + down(cmd(enable=True)) + ['T 120', 'S']
# a new program clears that fault
S3 += load('general')[0] + ['T 120'] + down(cmd(enable=True)) + part('up4', step='use-program') + ['T 200', 'S']
# the kept library with the loop on the core: a select; and use-core is taken while a store is under way
k_c, _ = keep('kc', 'firm', 1)
S3 += part('uc4', step='use-core') + ['W 3'] + k_c + part('store_begin', step='begin', total=64) + part('up5', step='use-program') + part('uc5', step='use-core')
S3 += ['T 3000'] + part('sel_core', step='select', slot=1) + ['T 120'] + part('up6', step='use-program') + ['T 200', 'S']

WANT3, m3 = model(S3)
UP3 = LK.Reader(device_id=DEV_ID).feed(bytes.fromhex(WANT3[-1][2:]))
st3 = [v for k, v in UP3 if k == 'state']
an3 = {}
for k, v in UP3:
    if k == 'answer':
        an3.setdefault(v['command_id'], []).append(v)
R3 = lambda tag: [a['result'] for a in an3.get(ID[tag], [])]
s3 = [[int(x) for x in w.split()[1:]] for w in WANT3 if w[0] == 's']
runs3, cur = [], []
for w in WANT3:
    if w[0] == 'p':
        cur.append([int(x) for x in w.split()[1:]])
    elif w[0] == 's':
        runs3.append(cur)
        cur = []
seq_designs = []
for s_ in st3:
    d_ = s_.get('design', '')
    if not seq_designs or seq_designs[-1] != d_:
        seq_designs.append(d_)
on_core = [s_ for s_ in st3 if s_.get('design') == CN and s_['enable']]
check('the CORE CONTROLLER, compiled into the firmware from a no-code design (%r, in ctl_core.h; its name, revision, '
      'period in ticks and travel are the build\'s): with no program on the board use-program is answered %r and use-core '
      '%r; enabled on the core the loop HOLDS where it stood (the sensor at code %d, %d periods with output 0), a setpoint '
      'within the core\'s travel moves it (to code %d, asked 768) and one outside it is answered rejected-invalid; the '
      'reports name the core as the design that runs'
      % (CN, R3('up_none')[0], R3('uc')[0], runs3[0][-1][0], len(runs3[0]), runs3[1][-1][0]),
      R3('up_none') == ['no-program'] and R3('uc') == ['ok'] and len(runs3[0]) >= 30 and all(r[0] == 400 and r[2] == 0 for r in runs3[0])
      and sum(1 for r in runs3[0] if r[5]) == 30
      and abs(runs3[1][-1][0] - 768) <= 3 and on_core[0]['design_rev'] == P['core']['rev'] and on_core[0]['setpoint'] == on_core[0]['measurement']
      and any(s_['last_command_result'] == 'rejected-invalid' and s_.get('design') == CN and s_['setpoint'] == 0.5 for s_ in st3),
      (R3('up_none'), R3('uc'), runs3[0][:2], runs3[1][-1], on_core[0]))
c_ok = [an3[p_['command_id']][0]['result'] for p_ in c_parts]
held = next(s_ for s_ in st3 if s_.get('design') == 'general')      # its first report: nothing commanded yet
check('a program is changed WITH THE LOOP ON by going through the core: the general controller arrives and is committed '
      'while the loop runs on the core (every part %s; the reports go on naming the core), use-program then puts the loop '
      'on it, HOLDING where it stands (its first report: setpoint = measurement = %.4f rad, output %g), and it is driven to -0.5 rad (code %d, '
      'asked 256). The program that RUNS cannot be replaced (a commit is answered %r); with the loop on the core the same '
      'commit is %r, and use-program runs the new one. Designs reported, in order: %s'
      % (c_ok[0], held['setpoint'], held['output'], runs3[2][-1][0], R3('commit_running')[0], R3('commit_on_core')[0], ' > '.join(d_ or '(none)' for d_ in seq_designs[:6])),
      c_ok == ['ok'] * len(c_parts) and R3('up') == ['ok'] and held['output'] == 0 and held['setpoint'] == held['measurement'] and abs(held['measurement'] - 0.5) < 0.01 and held['enable']
      and abs(runs3[2][-1][0] - 256) <= 3
      and R3('commit_running') == ['busy'] and R3('uc2') == ['ok'] and R3('commit_on_core') == ['ok'] and R3('up2') == ['ok']
      and seq_designs[:6] == ['', CN, 'general', CN, 'firm', CN], (c_ok, R3('up'), held, runs3[2][-1], seq_designs))
flt = [s_ for s_ in st3 if s_['status'] == 'fault']
check('a program whose arithmetic leaves 32 bits no longer leaves the axis undriven: the loop goes onto the core in that '
      'period and holds (status %s, design %r, still enabled, setpoint = the measurement of that moment: %s); with the '
      'fault latched a setpoint is %s and use-program is %r, but turning the loop off is applied (and on again is not); a '
      'new program committed clears the fault, and the loop is enabled and put on it (%r, status %s)'
      % (flt[0]['status'], flt[0]['design'], flt[0]['setpoint'] == flt[0]['measurement'], 'rejected-busy', R3('up_faulted')[0], R3('up4')[0], st3[-30]['status']),
      R3('up3') == ['ok'] and flt[0]['design'] == CN and flt[0]['enable'] and flt[0]['setpoint'] == flt[0]['measurement'] and R3('up_faulted') == ['faulted']
      and any(s_['status'] == 'fault' and s_['last_command_result'] == 'rejected-busy' and s_['enable'] for s_ in flt)
      and any(s_['status'] == 'fault' and not s_['enable'] and s_['last_command_result'] == 'applied' for s_ in flt)
      and flt[-1]['last_command_result'] == 'rejected-busy' and not flt[-1]['enable']
      and R3('up4') == ['ok'] and s3[5][7] == 0 and any(s_.get('design') == 'general' and s_['enable'] and s_['status'] != 'fault' for s_ in st3[st3.index(flt[-1]):]),
      (R3('up3'), flt[0], R3('up_faulted'), flt[-1], R3('up4')))
check('the core and the kept library: while a program is being kept a begin is answered %r (the store reads those bytes) '
      'but use-core is taken at once (%r: it is what the board falls back on; use-program too, %r); with the loop ON the '
      'core a slot is selected (%r) and use-program then runs it (%r, the board reports %r)'
      % (R3('store_begin')[0], R3('uc5')[0], R3('up5')[0], R3('sel_core')[0], R3('up6')[0], st3[-1].get('design')),
      R3('kc') == ['storing', 'ok'] and R3('store_begin') == ['store-busy'] and R3('up5') == ['ok'] and R3('uc5') == ['ok']
      and R3('sel_core') == ['ok'] and R3('up6') == ['ok'] and st3[-1].get('design') == 'firm' and st3[-1]['enable'] and m3.app.source == FW.SRC_PROGRAM,
      (R3('kc'), R3('store_begin'), R3('up5'), R3('uc5'), R3('sel_core'), R3('up6'), st3[-1]))
# a build that HOLDS at restart
PH = C.project(at_restart='hold')
S4 = ['P 300', 'Z', 'T 250', 'S'] + down(cmd(setpoint=0.0)) + ['T 5000', 'S', 'P 700', 'Z', 'T 250', 'S']
WANT4, m4 = model(S4, proj=PH)
st4 = [v for k, v in LK.Reader(device_id=DEV_ID).feed(bytes.fromhex(WANT4[-1][2:])) if k == 'state']
runs4, cur = [], []
for w in WANT4:
    if w[0] == 'p':
        cur.append([int(x) for x in w.split()[1:]])
    elif w[0] == 's':
        runs4.append(cur)
        cur = []
check('what a board does at restart is the build\'s stated choice: built with at_restart = hold it comes up ENABLED ON ITS '
      'CORE, holding where it stands, with nothing sent to it (restarted at code 300: %d periods, each reading 300 with '
      'output 0, reports naming %r with setpoint = measurement); it then takes a setpoint (to code %d, asked 512), and '
      'restarted at code 700 it holds there. Built with at_restart = off (every other case here) it comes up with the '
      'loop off and no controller'
      % (len(runs4[0]), st4[-1]['design'], runs4[1][-1][0]),
      len(runs4[0]) == 25 and all(r[0] == 300 and r[2] == 0 and r[5] == 1 for r in runs4[0]) and abs(runs4[1][-1][0] - 512) <= 3
      and all(r[0] == 700 and r[2] == 0 for r in runs4[2]) and st4[-1]['design'] == CN and st4[-1]['enable'] and st4[-1]['setpoint'] == st4[-1]['measurement']
      and '#define CTL_CORE_AT_RESTART_HOLD 1' in PH['files']['ctl_app_cfg.h'] and '#define CTL_CORE_AT_RESTART_HOLD 0' in P['files']['ctl_app_cfg.h']
      and 'design' not in st2[0], (runs4[0][:2], runs4[1][-1], runs4[2][:2], st4[-1]))


# ---------------------------------------------------------------- the steady load is carried over a change of source (cs-15)
# a LOAD the bench mechanism does not have: the sensor is held at one code whatever the drive does, so the controller's
# integral part builds up as it would against a weight
def stuck(a, n, code=400):
    for _ in range(n * a.ticks_per_period):
        a.tick_(code)


a5 = FW.AppModel(KNOBS, CAPS, P['scale'], P['core'])
a5.use_core(400)
a5.command(enable=True)
a5.command(setpoint=a5.setpoint + 40)                   # 40 counts above where it stands: an error that does not go away
stuck(a5, 30)
core_i, core_out = a5.fc.integral_out(), a5.output
img5 = IMG['integral']
a5.begin(len(img5)); a5.data(0, img5); a5.commit(400)
r_up = a5.use_program(400)
at_up = (a5.carry, a5.output, a5.setpoint == a5.measurement)
stuck(a5, 1)
first_prog = a5.output                                  # the program from rest, no error: its own output is 0
a5.command(setpoint=a5.setpoint + 40)
stuck(a5, 30)
prog_i, carry_before = a5.load.machine.integral_out(), a5.carry
a5.use_core(400)
at_uc = a5.carry
stuck(a5, 1)
back_on_core = a5.output
a5.command(enable=False); stuck(a5, 1); off_out = a5.output
a5.command(enable=True); stuck(a5, 1)
from_off = (a5.carry, a5.output)
b5 = FW.AppModel(KNOBS, CAPS, P['scale'], P['core'])
b5.use_core(400); b5.command(enable=True); b5.command(setpoint=b5.setpoint + 1); stuck(b5, 3)
small_i = b5.fc.integral_out()
b5.begin(len(img5)); b5.data(0, img5); b5.commit(400); b5.use_program(400)
one_step = -(-P['scale']['drive_full'] // (2 * KNOBS['pwm_top']))        # the smallest count the drive shows as one step (rounded half up)
check('THE STEADY LOAD IS CARRIED over a change of source (cs-15), against a load (the sensor held at one code, an error of 40 '
      'counts that does not go away): after 30 periods the core\'s output is %d counts, %d of them its INTEGRAL part; use-program '
      'then hands exactly that integral part on (carry %d; what the core did about the error of the moment is dropped), the '
      'program starts from rest with the setpoint at the reading and the drive is carry + its own output = %d; 30 periods on, '
      'the program\'s own integral part is %d, and use-core hands on the SUM (%d + %d = %d), which the core starts from (%d). '
      'Turned off the drive is %d, and turned on again nothing is carried (%d). An integral part under one step of the drive '
      '(%d counts, a step is %d) is carried as nothing (%d)'
      % (core_out, core_i, at_up[0], first_prog, prog_i, carry_before, prog_i, at_uc, back_on_core, off_out, from_off[0], small_i, one_step, b5.carry),
      r_up == VM.R_OK and core_i > one_step and core_out > core_i and at_up == (core_i, core_i, True) and first_prog == core_i
      and prog_i > 0 and carry_before == core_i and at_uc == core_i + prog_i and back_on_core == at_uc
      and off_out == 0 and from_off == (0, 0) and 0 < small_i < one_step and b5.carry == 0,
      (core_out, core_i, at_up, first_prog, prog_i, at_uc, back_on_core, off_out, from_off, small_i, one_step, b5.carry))
# the same hand-overs on the bench mechanism, in the middle of moves, for the C to be held to
S5 = ['P 400', 'T 120'] + part('uc_5', step='use-core') + down(cmd(enable=True)) + ['T 30'] + load('integral')[0]
S5 += down(cmd(setpoint=0.9)) + ['T 400'] + part('up_5', step='use-program') + ['T 300'] + down(cmd(setpoint=-0.6)) + ['T 700']
S5 += part('uc_5b', step='use-core') + ['T 300', 'S', 'T 9000', 'S']
WANT5, m5 = model(S5)
runs5, cur = [], []
for w in WANT5:
    if w[0] == 'p':
        cur.append([int(x) for x in w.split()[1:]])
    elif w[0] == 's':
        runs5.append(cur)
        cur = []
check('the same hand-overs in the middle of moves on the bench mechanism (which has no load): a carry is handed on (%d counts '
      'at the end, never taken back while the loop is on), the core\'s own integral works it off, and the mechanism comes to '
      'rest and stays (the last 200 periods at code %d with the drive at 0)'
      % (m5.app.carry, runs5[1][-1][0]),
      m5.app.carry != 0 and len({r_[0] for r_ in runs5[1][-200:]}) == 1 and all(r_[3] == 0 for r_ in runs5[1][-200:]) and m5.app.source == FW.SRC_CORE,
      (m5.app.carry, runs5[1][-3:]))


# ---------------------------------------------------------------- a command that states the load to carry (cs-22)
T7 = P['core']['ticks']
per7 = lambda n: 'T %d' % (n * T7)
ID7 = {}


def c7(tag, **k):
    ID7[tag] = next(ids)
    return down(cmd(cid=ID7[tag], **k))


S7 = ['P 400', 'T 120'] + part('uc_7', step='use-core') + ['T %d' % (2 * T7)] + c7('on', enable=True) + [per7(12)]
S7 += c7('wind', setpoint=0.2) + [per7(12)]                          # an error that stays: the integral part gathers
S7 += c7('carry', enable=True, output=0.25) + [per7(12)]             # ON already: started again from rest, carrying 0.25
S7 += c7('no enable', output=0.25) + [per7(12)]                      # a load without enable on: refused
S7 += c7('with off', enable=False, output=0.25) + [per7(12)]         # a load with enable OFF: refused, the loop stays on
S7 += c7('too much', enable=True, output=100.0) + [per7(12)]         # beyond the drive's full scale: refused
S7 += c7('and where', enable=True, output=-0.125, setpoint=0.15) + [per7(12)]     # a load and a setpoint in one command
S7 += c7('off', enable=False) + [per7(12)] + c7('from off', enable=True, output=0.25) + [per7(12), 'S']
WANT7, m7 = model(S7)
p7 = [[int(x) for x in w.split()[1:]] for w in WANT7 if w[0] == 'p']
st7 = [v for k, v in LK.Reader(device_id=DEV_ID).feed(bytes.fromhex(WANT7[-1][2:])) if k == 'state']
res7 = {}
for s_ in st7:
    res7.setdefault(s_.get('last_command_id'), s_.get('last_command_result'))
after7 = lambda tag: next(s_ for s_ in st7 if s_.get('last_command_id') == ID7[tag])      # the first report that answers it
before7 = lambda tag: [s_ for s_ in st7 if s_.get('last_command_id') == ID7[tag] - 1][-1]
Q25 = FX.f32_bits_to_count(FX.f32_bits(0.25), KNOBS['frac_bits'])
first_carry = next(i for i in range(1, len(p7)) if p7[i][2] == Q25 and p7[i - 1][2] != Q25)
check('A COMMAND MAY STATE THE LOAD TO CARRY (cs-22): `output` in a command, with enable on, starts the loop from rest carrying just '
      'that, standing where the joint is. A loop that had gathered %.3f against an error that stayed is told to carry 0.25: the '
      'next period drives exactly 0.25 (%d counts) and the setpoint is where the joint is (%.3f, was %.3f). It is refused without '
      'enable on (%s), with enable off (%s; the loop stays on) and beyond the drive\'s full scale (%s). With a setpoint in the '
      'same command the loop stands there instead (%.2f) carrying what was stated (%.3f). From off it starts carrying 0.25 '
      'where a plain enable starts from 0'
      % (before7('carry')['output'], Q25, after7('carry')['setpoint'], before7('carry')['setpoint'], res7[ID7['no enable']], res7[ID7['with off']],
         res7[ID7['too much']], after7('and where')['setpoint'], m7.app.carry * 0 + FX.f32_bits_to_count(FX.f32_bits(-0.125), KNOBS['frac_bits']) / (1 << KNOBS['frac_bits'])),
      all(res7[ID7[t]] == 'applied' for t in ('on', 'wind', 'carry', 'and where', 'off', 'from off'))
      and all(res7[ID7[t]] == 'rejected-invalid' for t in ('no enable', 'with off', 'too much'))
      and abs(before7('carry')['output']) > 0.3 and p7[first_carry][5] == 1 and abs(after7('carry')['setpoint'] - 0.2) > 0.01
      and after7('with off')['enable'] and abs(after7('and where')['setpoint'] - 0.15) < 1e-3 and m7.app.enable and m7.app.carry == Q25
      and sum(1 for i in range(1, len(p7)) if p7[i][2] == Q25 and p7[i - 1][2] != Q25) >= 2,
      (res7, ID7, before7('carry'), after7('carry'), p7[first_carry - 1:first_carry + 2], m7.app.carry))

# ---------------------------------------------------------------- the host goes silent (cs-19)
PQ = C.project(link=C.LINK_STOPS)
QN, QT = C.LINK_STOPS['host_silence_periods'], PQ['core']['ticks']        # the limit in periods; ticks a period on the core
per = lambda n: 'T %d' % (n * QT)
S6 = ['P 400', 'T 120'] + part('uc_6', step='use-core') + ['T %d' % (2 * QT)] + down(cmd(enable=True)) + [per(QN - 2), 'Q', per(4), 'Q', 'S']
# turned on again and KEPT on by the last command said again, byte for byte, every 30 periods
on_again = cmd(enable=True)
S6 += down(on_again) + [per(2)] + down(cmd(setpoint=0.5))
keep_frame = cmd(setpoint=0.5)
S6 += down(keep_frame)
for _ in range(8):
    S6 += [per(30)] + down(keep_frame)
S6 += ['Q', 'S']
# what does NOT count as the host: a frame for another board, and a frame with a flipped bit
other = cmd(setpoint=0.25, dev=DEV_ID + 1)
broken = bytearray(keep_frame); broken[15] ^= 0x10
for _ in range(3):
    S6 += [per(20)] + down(other) + down(bytes(broken))
S6 += ['Q', per(10), 'Q', 'S']
# off: nothing is counted and nothing is latched; on again it runs
S6 += [per(3 * QN), 'Q'] + down(cmd(enable=True)) + [per(5), 'Q', 'S']
WANT6, m6 = model(S6, proj=PQ)
q6 = [tuple(int(x) for x in w.split()[1:]) for w in WANT6 if w[0] == 'q']
runs6, cur = [], []
for w in WANT6:
    if w[0] == 'p':
        cur.append([int(x) for x in w.split()[1:]])
    elif w[0] == 's':
        runs6.append(cur)
        cur = []
on6 = [[r_[5] for r_ in run] for run in runs6]
st6 = [v for k, v in LK.Reader(device_id=DEV_ID).feed(bytes.fromhex(WANT6[-1][2:])) if k == 'state']
first_off = next(i for i, s_ in enumerate(st6) if i and st6[i - 1]['enable'] and not s_['enable'])
ev = lambda **k: bad(lambda: FW.project(**dict(dict(soc='atmega328p', pins=PINS, knobs=KNOBS, caps=CAPS, sensor=SENSOR, drive=DRIVE, link=LINK, baud_op=BAUD_OP,
                                                    store=STORE, core=CORE), **k)))
check('THE HOST GOES SILENT (cs-19). What a loop that is ON does then is stated in the build, with no default: off after so many '
      'control periods with no frame for this board, or \'never\' (every other case here: they run for hundreds of periods with '
      'a silent host). Built with %d: turned on and left alone, the loop is still on after %d periods (%d counted) and off after '
      '%d more (turned off %d time, the count back at 0): it ran %d periods, the last of them the one after which it was turned '
      'off, and the drive is 0 from the next. Its reports show a '
      'loop that is off (enable false, status %s) with the last command still answered \'applied\': the host knows it did not '
      'ask for that. Turned on again and told its last command again every 30 periods (answered, applied to nothing), it runs '
      '%d periods and is still on. A frame for another board and a frame with a flipped bit do not count: with only those it '
      'goes off again (%d times in all). Off, nothing is counted and nothing is latched: on again, it runs. A link that does '
      'not state it is refused, and so is 0'
      % (QN, QN - 2, q6[0][0], 4, q6[1][1], sum(on6[0]) + 1, st6[first_off]['status'], sum(on6[1]), q6[3][1]),
      q6[0] == (QN - 2, 0) and q6[1] == (0, 1) and sum(on6[0]) == QN - 1 and on6[0][-1] == 0 and all(r_[3] == 0 for r_ in runs6[0][QN:])
      and st6[first_off]['status'] == 'idle' and st6[first_off]['last_command_result'] == 'applied'
      and all(on6[1][2:]) and sum(on6[1]) >= 240 and q6[2][1] == 1 and q6[2][0] <= 1
      and q6[3] == (0, 2) and q6[4] == (0, 2) and sum(on6[2]) == QN - 1 and on6[2][-1] == 0 and q6[5] == (0, 2) and q6[6] == (5, 2) and all(on6[3][-5:])
      and '#define CTL_LINK_SILENCE_PERIODS %dUL' % QN in PQ['files']['ctl_app_cfg.h'] and 'CTL_LINK_SILENCE_PERIODS' not in P['files']['ctl_app_cfg.h']
      and sorted(n for n in P['files'] if P['files'][n] != PQ['files'][n]) == ['ctl_app_cfg.h']
      and 'host_silence_periods' in ev(link={k: v for k, v in LINK.items() if k != 'host_silence_periods'})
      and 'at least 1' in ev(link=dict(LINK, host_silence_periods=0)) and 'at least 1' in ev(link=dict(LINK, host_silence_periods='soon')),
      (q6, [sum(x) for x in on6], st6[first_off]))

# ---------------------------------------------------------------- a damaged frame, then a stop right behind it
# (an independent review, 2026-12-30: the C's receiver threw away the bytes after a frame it found inside a damaged one,
# so of a damaged frame, an 'on' and an 'off' sent back to back the board never saw the 'off' and its model did)
S8 = ['P 400', 'T 120'] + part('uc_8', step='use-core') + ['T %d' % (2 * QT)] + down(cmd(enable=True)) + [per(3), 'Q', 'S']   # selftest choice
LEN_AT = 10                                                             # the frame's payload length field (its low byte)
noisy8 = bytearray(cmd(setpoint=0.5)); len8 = (noisy8[LEN_AT], noisy8[LEN_AT] ^ 0x20); noisy8[LEN_AT] ^= 0x20     # one bit: selftest choice
ON8, OFF8 = next(ids), next(ids)
on8, off8 = cmd(enable=True, cid=ON8), cmd(enable=False, cid=OFF8)
S8 += down(bytes(noisy8) + on8 + off8) + ['L 1', per(5), 'Q', 'S']    # 5 periods on, well under the silence limit QN: selftest choice
WANT8 = {q: model(S8, proj=pj)[0] for q, pj in (('never', P), (QN, PQ))}


def end8(out):
    """-> (enable in the last period before the three frames, enable in the last period, last command id the board took,
    times turned off for a silent host)."""
    first_s = next(i for i, w in enumerate(out) if w[0] == 's')
    en = [int(w.split()[6]) for w in out[:first_s] if w[0] == 'p'][-1], [int(w.split()[6]) for w in out if w[0] == 'p'][-1]
    return en[0], en[1], int([w for w in out if w[0] == 's'][-1].split()[6]), [int(w.split()[2]) for w in out if w[0] == 'q'][-1]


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
        b = subprocess.run([CC, '-std=c99', '-O2', '-Wall', '-Wextra', '-Werror', '-o', exe, os.path.join(tmp, 'host_main.c')],
                           capture_output=True, text=True, timeout=120)
        check('the loop\'s C with its link (the project\'s own files but the HAL header) builds on the host against the '
              'stand-in HAL with -Wall -Wextra -Werror (C99)', b.returncode == 0, b.stderr[:2000])
        if b.returncode == 0:
            r3 = subprocess.run([exe], input='\n'.join(S3) + '\n', capture_output=True, text=True, timeout=120)
            got3 = r3.stdout.split('\n')[:-1]
            check('the core controller\'s C (the compiled design beside the interpreter, and the loop\'s change of source) does '
                  'what its model does over that scenario: the %d bytes it sends, every control period and every counter'
                  % (len(WANT3[-1]) // 2 - 1), got3 == WANT3,
                  next(((i, g[:200], w[:200]) for i, (g, w) in enumerate(zip(got3, WANT3)) if g != w), (len(got3), len(WANT3), r3.stderr[:300])))
            r5 = subprocess.run([exe], input='\n'.join(S5) + '\n', capture_output=True, text=True, timeout=120)
            got5 = r5.stdout.split('\n')[:-1]
            check('and the C hands the load on as its model does: over the hand-overs in the middle of moves, every one of %d '
                  'control periods and every byte sent' % sum(1 for w in WANT5 if w[0] == 'p'), got5 == WANT5,
                  next(((i, g[:200], w[:200]) for i, (g, w) in enumerate(zip(got5, WANT5)) if g != w), (len(got5), len(WANT5), r5.stderr[:300])))
            open(os.path.join(tmp, 'ctl_app_cfg.h'), 'w').write(PH['files']['ctl_app_cfg.h'])
            exe_h = os.path.join(tmp, 'app_hold')
            bh = subprocess.run([CC, '-std=c99', '-O2', '-Wall', '-Wextra', '-Werror', '-o', exe_h, os.path.join(tmp, 'host_main.c')],
                                capture_output=True, text=True, timeout=120)
            r4 = subprocess.run([exe_h], input='\n'.join(S4) + '\n', capture_output=True, text=True, timeout=120) if bh.returncode == 0 else None
            got4 = r4.stdout.split('\n')[:-1] if r4 else []
            check('and so does the build that holds at restart (the same files but the one stated line of its configuration)',
                  bh.returncode == 0 and got4 == WANT4 and sorted(n for n in P['files'] if P['files'][n] != PH['files'][n]) == ['ctl_app_cfg.h'],
                  (bh.stderr[:600], next(((i, g[:200], w[:200]) for i, (g, w) in enumerate(zip(got4, WANT4)) if g != w), (len(got4), len(WANT4)))))
            open(os.path.join(tmp, 'ctl_app_cfg.h'), 'w').write(PQ['files']['ctl_app_cfg.h'])
            exe_q = os.path.join(tmp, 'app_stops')
            bq = subprocess.run([CC, '-std=c99', '-O2', '-Wall', '-Wextra', '-Werror', '-o', exe_q, os.path.join(tmp, 'host_main.c')],
                                capture_output=True, text=True, timeout=120)
            r6 = subprocess.run([exe_q], input='\n'.join(S6) + '\n', capture_output=True, text=True, timeout=120) if bq.returncode == 0 else None
            got6 = r6.stdout.split('\n')[:-1] if r6 else []
            check('and the C of the build that stops when its host is silent does what its model does over that scenario: every one '
                  'of %d control periods, every byte sent and both counts at each of %d looks' % (sum(1 for w in WANT6 if w[0] == 'p'), len(q6)),
                  bq.returncode == 0 and got6 == WANT6,
                  (bq.stderr[:600], next(((i, g[:200], w[:200]) for i, (g, w) in enumerate(zip(got6, WANT6)) if g != w), (len(got6), len(WANT6)))))
            open(os.path.join(tmp, 'ctl_app_cfg.h'), 'w').write(P['files']['ctl_app_cfg.h'])
            r2 = subprocess.run([exe], input='\n'.join(S2) + '\n', capture_output=True, text=True, timeout=120)
            r7 = subprocess.run([exe], input='\n'.join(S7) + '\n', capture_output=True, text=True, timeout=120)
            got7 = r7.stdout.split('\n')[:-1]
            check('the C does what its model does over the scenario of the load-carrying command (cs-22): every one of %d control '
                  'periods and every byte sent' % len(p7), got7 == WANT7,
                  next(((i, g[:200], w[:200]) for i, (g, w) in enumerate(zip(got7, WANT7)) if g != w), (len(got7), len(WANT7), r7.stderr[:300])))
            got2 = r2.stdout.split('\n')[:-1]
            check('the kept library\'s C does what its model does over that whole scenario: the %d bytes it sends are the model\'s '
                  'byte for byte, and so are the storage\'s %d bytes and the count of writes at each of %d looks, every control '
                  'period and every counter' % (len(WANT2[-1]) // 2 - 1, STORE['bytes'], len(D2)),
                  got2 == WANT2, next(((i, g[:200], w[:200]) for i, (g, w) in enumerate(zip(got2, WANT2)) if g != w), (len(got2), len(WANT2), r2.stderr[:300])))
            r = subprocess.run([exe], input='\n'.join(SCRIPT) + '\n', capture_output=True, text=True, timeout=120)
            got = r.stdout.split('\n')[:-1]
            n_per = sum(1 for w in WANT if w[0] == 'p')
            check('and it does what the model does: the %d bytes it sends (%d reports and %d answers) are the model\'s byte for '
                  'byte, and so is every one of %d control periods (reading, output, duty, direction) and every counter, over '
                  '%d frames sent down' % (len(WANT[-1]) // 2 - 1, len(states), len(answers), n_per, next(seqs) - 1),
                  got == WANT, next(((i, g[:300], w[:300]) for i, (g, w) in enumerate(zip(got, WANT)) if g != w), (len(got), len(WANT), r.stderr[:300])))
            got8 = {'never': subprocess.run([exe], input='\n'.join(S8) + '\n', capture_output=True, text=True, timeout=120).stdout.split('\n')[:-1],
                    QN: subprocess.run([exe_q], input='\n'.join(S8) + '\n', capture_output=True, text=True, timeout=120).stdout.split('\n')[:-1]
                    if bq.returncode == 0 else []}
            e8 = {q: (end8(got8[q]) if got8[q] else (-1, -1, -1, -1), end8(WANT8[q])) for q in WANT8}
            one8 = lambda q: ('built with host silence %s the C and its model agree on %s of %d lines (the loop on before: C %d, model %d; '
                              'at the end: C %d, model %d; the last command taken: C %d, model %d, the off being %d; turned off for '
                              'silence: C %d, model %d times)'
                              % (q, 'every one' if got8[q] == WANT8[q] else 'NOT all', len(WANT8[q]), e8[q][0][0], e8[q][1][0], e8[q][0][1],
                                 e8[q][1][1], e8[q][0][2], e8[q][1][2], OFF8, e8[q][0][3], e8[q][1][3]))
            check('ONE BIT ERROR DOES NOT SWALLOW THE STOP BEHIND IT: with the loop on, a setpoint frame whose length field took a '
                  'bit error (%d -> %d), an \'on\' and an \'off\' are sent back to back; %s' % (len8[0], len8[1], '; '.join(one8(q) for q in WANT8)),
                  all(got8[q] == WANT8[q] and e8[q][1] == (1, 0, OFF8, 0) for q in WANT8),
                  {q: (e8[q], next(((i, g[:200], w[:200]) for i, (g, w) in enumerate(zip(got8[q], WANT8[q])) if g != w), (len(got8[q]), len(WANT8[q]))))
                   for q in WANT8})
            # an independent review (2026-12-30): a data part whose offset is near 2^32 made `offset + n` wrap in the C, which
            # answered 'repeat' (counted as applied) where its model answered 'past'; a design name with a NUL byte was cut
            # there by the C and kept whole by its model
            ans_of = lambda out, tag: [v['result'] if 'design' not in v or tag[:1] != 'n' else (v['result'], v['design'])
                                       for k, v in LK.Reader(device_id=DEV_ID).feed(bytes.fromhex(out[-1][2:])) if k == 'answer' and v['command_id'] == ID[tag]]
            S9 = ['P 500', 'T 120'] + part('w_begin', step='begin', total=len(IMG['general']), design='general', design_rev=3)
            S9 += part('w_first', step='data', offset=0, data=IMG['general'][:48])                       # 48 bytes: selftest choice
            S9 += part('w_ff', step='data', offset=0xFFFFFFFF, data=b'\x00')                              # selftest choice
            S9 += part('w_f0', step='data', offset=0xFFFFFFF0, data=bytes(48)) + ['T 50', 'S']           # selftest choice
            WANT9 = model(S9)[0]
            got9 = subprocess.run([exe], input='\n'.join(S9) + '\n', capture_output=True, text=True, timeout=120).stdout.split('\n')[:-1]
            w9 = {t: (ans_of(got9, t) if got9 else [], ans_of(WANT9, t)) for t in ('w_first', 'w_ff', 'w_f0')}
            check('a data part whose offset is near 2^32, after the first 48 bytes of a program have arrived, is answered alike by the '
                  'C and its model: at offset 0xFFFFFFFF with 1 byte C %s, model %s; at 0xFFFFFFF0 with 48 bytes C %s, model %s; and '
                  'the C agrees with the model on %s of its %d lines of output (every byte it sent among them)' % (w9['w_ff'][0], w9['w_ff'][1], w9['w_f0'][0], w9['w_f0'][1],
                                                                    'every one' if got9 == WANT9 else 'NOT all', len(WANT9)),
                  got9 == WANT9 and w9['w_first'][1] == ['ok'] and w9['w_ff'][1] == w9['w_f0'][1] == ['past'],
                  (w9, next(((i, g[:200], w[:200]) for i, (g, w) in enumerate(zip(got9, WANT9)) if g != w), (len(got9), len(WANT9)))))
            NUL = 'gen\x00eral'                                                                           # selftest choice
            k10, _ = keep('n_keep', 'general', 1, design=NUL)
            S10 = ['P 500', 'T 120'] + k10 + ['T 2000'] + part('n_ask', step='slot', slot=1) + ['T 50', 'D']   # selftest choice
            WANT10 = model(S10)[0]
            got10 = subprocess.run([exe], input='\n'.join(S10) + '\n', capture_output=True, text=True, timeout=120).stdout.split('\n')[:-1]
            a10 = (ans_of(got10, 'n_ask') if got10 else [], ans_of(WANT10, 'n_ask'))
            bl = LK.BoardLoop(LINK['loop_name'], DEV_ID, KNOBS['frac_bits'], CAPS, KNOBS['tick_hz'], None)
            f10 = (bad(lambda: bl.fits(dict(DESIGNS['general'], name=NUL))), bad(lambda: bl.fits(dict(DESIGNS['general'], name=''))))
            check('a design name with a NUL byte (%r): the slot kept under it answers C %s, model %s, and the C agrees with the model '
                  'on %s of its %d lines of output (every byte it sent and the storage\'s bytes among them); the host\'s fits refuses such a name (%s) and an empty one (%s)'
                  % (NUL, a10[0], a10[1], 'every one' if got10 == WANT10 else 'NOT all', len(WANT10), f10[0] or 'taken', f10[1] or 'taken'),
                  got10 == WANT10 and a10[1] and a10[1][-1][1] == NUL.split('\x00')[0] and all('NUL' in f for f in f10)
                  and not bad(lambda: bl.fits(DESIGNS['general'])),
                  (a10, f10, next(((i, g[:200], w[:200]) for i, (g, w) in enumerate(zip(got10, WANT10)) if g != w), (len(got10), len(WANT10)))))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    for s in skipped:
        print('SKIPPED %s' % s)
    print('%d/%d checks passed' % (sum(ok), len(ok)))
    return 0 if all(ok) else 1


if __name__ == '__main__':
    sys.exit(main())
