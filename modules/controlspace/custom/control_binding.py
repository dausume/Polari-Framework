"""
@module controlspace.custom.control_binding

cs-4b (CONTROL_SPACE_PLAN): the BINDING of a firmware loop to a sensor and a drive on the ATmega328P: the two
functions control_firmware's main.c leaves undefined, generated from stated numbers.

  sensor  potentiometer   a pot wired as a divider between AVcc and GND, its wiper on an analogue pin. The ADC
                          uses AVcc as its reference, so the reading is the wiper's FRACTION of travel whatever the
                          supply is (ratiometric). The ADC's own rule (ATmega328P datasheet, "ADC Conversion
                          Result"): code = Vin x 1024 / Vref, 0..1023; code 1023 is one step below the reference.
                              value = value_at_gnd + (value_at_ref - value_at_gnd) x code / 1024
  drive   pwm             8-bit fast PWM at clk/64 (16 MHz / 64 / 256 = 976.5625 Hz) on a Timer0 or Timer1 output;
                          Timer2 is the loop's 1 ms tick. The size of the output sets the duty:
                              duty (0..255) = |output| x 255 / value_at_full_duty
                          and its sign sets a direction pin (high = positive). A design whose output can go
                          negative is refused without one.

Every number is STATED and says where it came from (`source`): the pot's travel is on its datasheet or measured on
the bench, the drive's full-scale value comes from the drive. None has a default.

The firmware works in counts and integers only. `compile_binding` turns the stated numbers into those integers;
`read_count` / `write_duty` are the Python model of the generated C, the same arithmetic (products in 64 bits,
rounded half away from zero), so the C can be checked against them on the simulated chip.

Related concepts: control_firmware (the project this adds hw_binding.c to); control_fixed (the count format).
"""
import math

from controlspace.custom import control_fixed as FX

ADC_CODES = 1024                 # 10-bit: code = Vin x 1024 / Vref
ADC_MAX = 1023
PWM_TOP = 255
ADC_PRESCALE = 128               # 16 MHz / 128 = 125 kHz (the datasheet asks 50..200 kHz for full resolution)
ADC_CLOCKS = (25, 13)            # ADC clock cycles: the first conversion, every later one (datasheet, ADC timing)
PWM_PRESCALE = 64
FX_F_CPU = 16000000              # the UNO's crystal (control_firmware.F_CPU)
SENSOR_FIELDS = {'potentiometer': ('adc_channel', 'value_at_gnd', 'value_at_ref', 'source')}
DRIVE_FIELDS = {'pwm': ('pwm_pin', 'value_at_full_duty', 'source')}
DRIVE_OPTIONAL = {'pwm': ('direction_pin',)}
#: UNO digital pin -> (timer, compare register, DDR, bit, COM bits name). D5/D6 Timer0, D9/D10 Timer1.
PWM_OUT = {5: (0, 'OCR0B', 'DDRD', 5, 'COM0B1'), 6: (0, 'OCR0A', 'DDRD', 6, 'COM0A1'),
           9: (1, 'OCR1A', 'DDRB', 1, 'COM1A1'), 10: (1, 'OCR1B', 'DDRB', 2, 'COM1B1')}


def _num(what, v):
    if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v):
        raise ValueError('%s: %r is not a finite number' % (what, v))
    return float(v)


def _whole(what, v):
    if not isinstance(v, int) or isinstance(v, bool):
        raise ValueError('%s: %r is not a whole number' % (what, v))
    return v


def _fields(what, d, kinds, optional=None):
    if not isinstance(d, dict) or d.get('kind') not in kinds:
        raise ValueError('%s kind %r is not one of: %s' % (what, (d or {}).get('kind') if isinstance(d, dict) else d,
                                                           ', '.join(sorted(kinds))))
    need = kinds[d['kind']]
    missing = [k for k in need if d.get(k) in (None, '')]
    if missing:
        raise ValueError('the %s (%s) does not state: %s' % (what, d['kind'], ', '.join(missing)))
    extra = sorted(set(d) - set(need) - set((optional or {}).get(d['kind'], ())) - {'kind'})
    if extra:
        raise ValueError('the %s (%s) has entries it does not use: %s' % (what, d['kind'], ', '.join(extra)))


def board_pins():
    """(PWM-capable digital pins not on the tick's timer, analogue channels) from the board module's own rows."""
    from board.custom import variants as V
    return tuple(V.PWM_PINS), tuple(range(6))


def _digital(pin):
    """UNO digital pin -> (PORT, DDR, bit): D2..D7 = PD2..7, D8..D13 = PB0..5."""
    return ('PORTD', 'DDRD', pin) if pin <= 7 else ('PORTB', 'DDRB', pin - 8)


def compile_binding(prog, sensor, drive):
    """-> the binding as integers: dict(sensor={...}, drive={...}, facts={...}). Refuses anything not stated, a pin
    the board does not have for that use, a range that does not fit the count format, a design whose output can
    exceed the drive's full scale or go negative with no direction pin."""
    from controlspace.custom import control_wire as CW
    F = prog['frac_bits']
    scale = float(2 ** F)
    pwm_pins, adc_channels = board_pins()
    _fields('sensor', sensor, SENSOR_FIELDS)
    _fields('drive', drive, DRIVE_FIELDS, DRIVE_OPTIONAL)
    # ---- sensor
    ch = _whole('adc_channel', sensor['adc_channel'])
    if ch not in adc_channels:
        raise ValueError('adc_channel %d: the board has A0..A%d' % (ch, adc_channels[-1]))
    v0, v1 = _num('value_at_gnd', sensor['value_at_gnd']), _num('value_at_ref', sensor['value_at_ref'])
    if v0 == v1:
        raise ValueError('value_at_gnd and value_at_ref are the same (%r): the pot would measure nothing' % v0)
    for what, v in (('value_at_gnd', v0), ('value_at_ref', v1)):
        if abs(v) * scale > FX.I32_MAX:
            raise ValueError('%s %r does not fit %d fraction bits (range +-%g)' % (what, v, F, prog['range']))
    step = (v1 - v0) / ADC_CODES                                   # SI per ADC code
    k = FX.coefficient('sensor step', step * scale)                # counts per ADC code
    offset = FX.rha(v0 * scale * 2 ** k['shift'])                  # carried at the coefficient's scale: ONE rounding
    if abs(offset) + abs(k['count']) * ADC_MAX >= 2 ** 62:
        raise ValueError('the sensor\'s range does not fit 64-bit arithmetic at %d fraction bits' % F)
    # ---- drive
    pin = _whole('pwm_pin', drive['pwm_pin'])
    if pin not in pwm_pins or pin not in PWM_OUT:
        raise ValueError('pwm_pin D%d: PWM is on %s (D3 and D11 belong to Timer2, the loop\'s 1 ms tick)'
                         % (pin, ', '.join('D%d' % p for p in pwm_pins)))
    full = _num('value_at_full_duty', drive['value_at_full_duty'])
    if full <= 0:
        raise ValueError('value_at_full_duty %r must be above 0 (the sign is the direction pin\'s)' % full)
    lo, hi, _unit = CW.design_ranges(prog['design'])['output']
    if lo is None:
        raise ValueError("design '%s': its output states no lo / hi, so the drive cannot be checked against it"
                         % prog['name'])
    if max(abs(lo), abs(hi)) > full:
        raise ValueError('the design\'s output reaches %g but the drive is full at %g: the drive would be flat out '
                         'while the loop believes it is not (its saturation flag and anti-windup would be wrong); '
                         'lower the design\'s limit or use a larger drive' % (max(abs(lo), abs(hi)), full))
    dpin = drive.get('direction_pin')
    if dpin is None:
        if lo < 0:
            raise ValueError('the design\'s output goes down to %g but the drive states no direction_pin' % lo)
    else:
        dpin = _whole('direction_pin', dpin)
        if not 2 <= dpin <= 13 or dpin == pin:
            raise ValueError('direction_pin D%d: use D2..D13, not the PWM pin (D0 and D1 are the serial line)' % dpin)
    kd = FX.coefficient('duty per count', PWM_TOP / (full * scale))
    tick_ms = prog['period_s'] * 1000.0
    adc_us = [c * ADC_PRESCALE / (FX_F_CPU / 1e6) for c in ADC_CLOCKS]
    return dict(
        sensor=dict(kind='potentiometer', adc_channel=ch, offset=offset, count=k['count'], shift=k['shift'],
                    value_at_gnd=v0, value_at_ref=v1, source=str(sensor['source'])),
        drive=dict(kind='pwm', pwm_pin=pin, count=kd['count'], shift=kd['shift'], direction_pin=dpin,
                   value_at_full_duty=full, source=str(drive['source'])),
        facts=dict(frac_bits=F, lsb=prog['lsb'],
                   sensor_step=abs(step), sensor_step_counts=abs(step) * scale,
                   sensor_top=v0 + (v1 - v0) * ADC_MAX / ADC_CODES,
                   sensor_coefficient_rel_error=k['rel_error'],
                   adc_first_us=adc_us[0], adc_us=adc_us[1], adc_share_of_period=adc_us[1] / (tick_ms * 1000.0),
                   drive_step=full / PWM_TOP, drive_step_counts=full * scale / PWM_TOP,
                   pwm_hz=FX_F_CPU / float(PWM_PRESCALE) / 256.0,
                   notes=['a reading is the value at the LOWER edge of its ADC code: the true value is up to one '
                          'sensor step (%g) above it' % abs(step),
                          'the highest reading is %g, one step short of value_at_ref (code 1023)'
                          % (v0 + (v1 - v0) * ADC_MAX / ADC_CODES),
                          'the drive moves in steps of %g (1/255 of full): an output smaller than half a step is '
                          'duty 0' % (full / PWM_TOP)]))



def read_count(b, code):
    """ADC code (0..1023) -> the measurement in counts: the model of ctl_hw_read."""
    if not 0 <= code <= ADC_MAX:
        raise ValueError('ADC code %r is outside 0..1023' % (code,))
    return FX.shift_round(b['sensor']['offset'] + b['sensor']['count'] * code, b['sensor']['shift'])


def code_for(b, value):
    """The ADC code an ideal pot gives at `value` (floor, clamped to 0..1023): for simulations that want the
    sensor's steps in the loop."""
    s = b['sensor']
    x = (value - s['value_at_gnd']) / (s['value_at_ref'] - s['value_at_gnd']) * ADC_CODES
    return min(ADC_MAX, max(0, int(math.floor(x))))


def write_duty(b, count):
    """Output count -> (duty 0..255, direction level 0|1): the model of ctl_hw_write."""
    d = FX.shift_round(b['drive']['count'] * abs(count), b['drive']['shift'])
    return min(PWM_TOP, d), (0 if count < 0 else 1)


def render_c(prog, b):
    """hw_binding.c: ctl_hw_read and ctl_hw_write for this binding. Integers only."""
    s, d = b['sensor'], b['drive']
    timer, ocr, ddr, bit, com = PWM_OUT[d['pwm_pin']]
    if timer == 0:
        init = ['    TCCR0A = (uint8_t)((1u << %s) | (1u << WGM01) | (1u << WGM00));   /* fast PWM 8-bit, non-inverting */' % com,
                '    TCCR0B = (uint8_t)((1u << CS01) | (1u << CS00));                 /* clk/64: 976.5625 Hz */']
    else:
        init = ['    TCCR1A = (uint8_t)((1u << %s) | (1u << WGM10));                   /* fast PWM 8-bit, non-inverting */' % com,
                '    TCCR1B = (uint8_t)((1u << WGM12) | (1u << CS11) | (1u << CS10));  /* clk/64: 976.5625 Hz */']
    dir_init, dir_set = [], []
    if d['direction_pin'] is not None:
        port, dddr, dbit = _digital(d['direction_pin'])
        dir_init = ['    %s |= (uint8_t)(1u << %d);                                        /* direction pin D%d: an output */'
                    % (dddr, dbit, d['direction_pin'])]
        dir_set = ['    if (count < 0) %s &= (uint8_t)~(1u << %d); else %s |= (uint8_t)(1u << %d);   /* high = positive */'
                   % (port, dbit, port, dbit)]
    lines = [
        '/* GENERATED by controlspace.custom.control_binding for design %s. Do not edit.' % prog['name'],
        ' * sensor: potentiometer on A%d, %r at GND to %r at AVcc (source: %s)' % (
            s['adc_channel'], s['value_at_gnd'], s['value_at_ref'], s['source'].replace('*/', '* /')),
        ' * drive:  PWM on D%d, full duty = %r%s (source: %s)' % (
            d['pwm_pin'], d['value_at_full_duty'],
            '' if d['direction_pin'] is None else ', direction on D%d' % d['direction_pin'],
            d['source'].replace('*/', '* /')),
        ' * %d fraction bits. Integers only. */' % prog['frac_bits'],
        '#include <avr/io.h>', '#include <stdint.h>', '',
        '/* v / 2^s, rounded half away from zero (the same rule as the loop\'s own arithmetic) */',
        'static int64_t bind_shr(int64_t v, uint8_t s)',
        '{',
        '    int64_t m = (v < 0) ? -v : v;',
        '    if (s) m = (m + ((int64_t)1 << (s - 1u))) >> s;',
        '    return (v < 0) ? -m : m;',
        '}', '',
        'static uint8_t ready;',
        'static void bind_init(void)',
        '{',
        '    ADMUX = (uint8_t)((1u << REFS0) | %du);                                   /* AVcc reference, channel A%d */'
        % (s['adc_channel'], s['adc_channel']),
        '    ADCSRA = (uint8_t)((1u << ADEN) | (1u << ADPS2) | (1u << ADPS1) | (1u << ADPS0));   /* on, clk/128 = 125 kHz */',
        '    %s = 0u;' % ocr] + init + [
        '    %s |= (uint8_t)(1u << %d);                                        /* PWM pin D%d: an output, duty 0 */'
        % (ddr, bit, d['pwm_pin'])] + dir_init + [
        '    ready = 1u;',
        '}', '',
        'uint8_t ctl_hw_read(uint32_t period, int32_t *count)',
        '{',
        '    uint16_t code;',
        '    (void)period;',
        '    if (!ready) bind_init();',
        '    ADCSRA |= (uint8_t)(1u << ADSC);                                      /* one conversion, waited for */',
        '    while (ADCSRA & (uint8_t)(1u << ADSC)) { }',
        '    code = ADC;',
        '    *count = (int32_t)bind_shr((int64_t)%dLL + (int64_t)%dL * (int32_t)code, %du);' % (s['offset'], s['count'], s['shift']),
        '    return 1u;',
        '}', '',
        'void ctl_hw_write(int32_t count)',
        '{',
        '    int64_t duty;',
        '    if (!ready) bind_init();',
        '    duty = bind_shr((int64_t)%dL * ((count < 0) ? -(int64_t)count : (int64_t)count), %du);'
        % (d['count'], d['shift']),
        '    if (duty > 255) duty = 255;'] + dir_set + [
        '    %s = (uint8_t)duty;' % ocr,
        '}', '']
    return '\n'.join(lines)
