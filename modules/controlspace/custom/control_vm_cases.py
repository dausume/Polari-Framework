"""
@module controlspace.custom.control_vm_cases

cs-12b: the CASES the interpreted-loop firmware is tested on, shared by its host selftest (control_vm_firmware_selftest)
and its simulated-chip selftest (control_vm_firmware_avr_selftest, which runs in the board engines image: python with
no numpy, so nothing here may need it). Test data only: the board's numbers, a link, a few no-code designs and their
programs. Only the selftests read this file.
"""
import json
from types import SimpleNamespace

from controlspace.custom import control_device as DV
from controlspace.custom import control_fixed as FX
from controlspace.custom import control_sim as CS
from controlspace.custom import control_vm as VM
from controlspace.custom import control_vm_firmware as FW


def design(name, nodes, period=0.01):
    rows = [SimpleNamespace(name=n, design_name=name, kind=k, params_json=json.dumps(p), inputs_json=json.dumps(i))
            for n, k, p, i in nodes]
    return CS.design_specs(SimpleNamespace(objectTables={
        'ControlDesign': {name: SimpleNamespace(name=name, period_s=period)},
        'ControlNode': {r.name: r for r in rows}}), name)


def pid_loop(name, kp, ki, kd, out=(-5.0, 5.0)):
    return design(name, [('sp', 'setpoint', dict(lo=-1.0, hi=1.0, unit='rad'), []), ('y', 'measurement', dict(unit='rad'), []),
                         ('err', 'sum', dict(signs=[1, -1]), ['sp', 'y']),
                         ('pid', 'pid', dict(kp=kp, ki=ki, kd=kd, out_min=out[0], out_max=out[1]), ['err']),
                         ('out', 'output', dict(actuator='drive', unit='N m'), ['pid'])])


# three inputs: more than the one-sensor loop firmware takes
CAPPED = design('capped', [
    ('sp', 'setpoint', dict(lo=-1.0, hi=1.0, unit='rad'), []), ('y', 'measurement', dict(unit='rad'), []),
    ('cap', 'feedforward', dict(unit='N m'), []), ('err', 'sum', dict(signs=[1, -1]), ['sp', 'y']),
    ('pid', 'pid', dict(kp=3.0, ki=20.0, kd=0.0, out_min=-2.0, out_max=5.0), ['err', 'cap']),
    ('out', 'output', dict(actuator='drive', unit='N m'), ['pid'])])

# The UNO's numbers, each from where the board template already states it (controlspace.custom.control_binding and
# control_firmware: the 16 MHz crystal, the ADC at clk/128 with 1024 codes, 8-bit PWM at clk/64, 115200 Bd at double
# speed; the template's tick is 1 ms: 16 MHz / 64 / 1000).
from controlspace.custom import control_binding as CB  # noqa: E402
from controlspace.custom import control_firmware as CF  # noqa: E402
KNOBS = dict(f_cpu_hz=CF.F_CPU, tick_prescaler=64, tick_hz=1000, adc_prescaler=CB.ADC_PRESCALE, adc_channel=0, adc_codes=CB.ADC_CODES,
             pwm_prescaler=CB.PWM_PRESCALE, pwm_top=CB.PWM_TOP, baud=CF.BAUD, frac_bits=12)
PINS = dict(tick='TIMER2', adc='ADC', uart='USART0', cpu='CPU', store='EEPROM', drive_pin='PD6', dir_pin='PD7')
CAPS = dict(nodes=16, state=16, image=256, io=2, ss=2)                     # a selftest choice, not a measured budget
SENSOR = dict(value_at_zero_code=-1.0, value_at_full_scale=1.0, source='selftest: a sensor reading -1 to +1 rad over the converter\'s range')
DRIVE = dict(value_at_full_duty=5.0, source='selftest: full duty means 5 V')
BAUD_OP = 'uart.set_baud_x2'
# the link: a selftest's choices (a report every 10 control periods; with no program, every 100 ticks; a 64-byte ring)
# name_max 32: a selftest's choice (cs-12e), above the slots' 24 so that a name a slot cannot keep still reaches the board;
# the codec allows up to 63, at 31 more bytes in each of four buffers
# cs-19: host_silence_periods 'never': the bench cases run their loop for hundreds of periods with a host that says
# nothing (they are about other things), which is this build's STATED choice; the silent-host stop has its own cases,
# built with LINK_STOPS.
LINK = dict(loop_name='bench-loop', device_id=7, report_every=10, idle_report_ticks=100, rx_ring=64, name_max=32, host_silence_periods='never')
LINK_STOPS = dict(LINK, host_silence_periods=50)        # a selftest choice: 50 control periods with no frame for this board
C3_PINS = dict(tick='', adc='', uart='', cpu='', store='', drive_pin='GPIO4', dir_pin='GPIO5')
# the kept library (cs-12c): the chip's 1024 bytes of EEPROM as 4 slots of 256 bytes (a selftest's choice of layout)
STORE = dict(bytes=1024, slots=4, slot_bytes=256, name_max=24,
             source='ATmega328P EEPROM: avr-libc 2.2.1 include/avr/iom328p.h E2END 0x3FF (addresses 0 to 1023)')



def project(link=None, **core):
    """The ATmega328P project of these cases. core: what to state otherwise about the core (at_restart='hold').
    link: another link than LINK (LINK_STOPS: the build that turns its loop off when its host is silent)."""
    return FW.project('atmega328p', PINS, KNOBS, CAPS, SENSOR, DRIVE, link=LINK if link is None else link, baud_op=BAUD_OP, store=STORE,
                      core=dict(CORE, **core))


plain = lambda name, nodes, period=0.01: design(name, [('sp', 'setpoint', dict(lo=-1.0, hi=1.0, unit='rad'), []), ('y', 'measurement', dict(unit='rad'), []),
                                                         ('err', 'sum', dict(signs=[1, -1]), ['sp', 'y'])] + nodes + [('out', 'output', dict(actuator='drive', unit='V'), [nodes[-1][0]])], period)
DESIGNS = dict(general=pid_loop('general', 2.0, 0.0, 0.0), precise=pid_loop('precise', 4.0, 0.0, 0.02),
               integral=pid_loop('integral', 1.0, 2.0, 0.0),
               firm=pid_loop('firm', 4.0, 0.0, 0.0),            # proportional only, like general: no memory of past periods
               no_measurement=design('ff', [('sp', 'setpoint', dict(lo=-1.0, hi=1.0, unit='rad'), []), ('ff', 'feedforward', dict(unit='rad'), []),
                                              ('s', 'sum', dict(signs=[1, 1]), ['sp', 'ff']), ('out', 'output', dict(actuator='drive', unit='V'), ['s'])]),
               other_bits=pid_loop('bits16', 2.0, 1.0, 0.0), three_in=CAPPED,
               odd_period=plain('odd', [('g', 'gain', dict(k=1.0), ['err'])], 0.0025),
               boom=plain('boom', [('g', 'gain', dict(k=1000000.0), ['err'])]))
# the core controller compiled into the firmware (cs-12d): a selftest's choice of gains. It has INTEGRAL action (cs-15): a
# core that only answers the error of the moment gives way under a steady load, and what the board falls back on must
# hold steady. After a restart the loop is off (the cases that hold at restart say so)
CORE = dict(design=pid_loop('hold', 12.0, 22.4, 0.0), at_restart='off')
# a PROPORTIONAL core, for the scenarios on the simulated chip that hold every frame to the model byte for byte: those
# cannot know in which control period an event landed, so what the chip reports must not depend on how many periods
# have run. The same firmware with one other design compiled in; the integral core's own behaviour on the chip is held
# separately, on states that no longer depend on the period (control_vm_firmware_avr_selftest.whole_carry)
CORE_PROPORTIONAL = pid_loop('hold', 3.0, 0.0, 0.0)
IMG = {n: VM.image(FX.compile_design(d, 16 if n == 'other_bits' else 12), 3) for n, d in DESIGNS.items()}
SSPEC, PSPEC, DEV_ID = DV.wire_spec(), VM.part_spec(), LINK['device_id']
