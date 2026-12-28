"""
@module controlspace.custom.control_vm_firmware

cs-12: THE FIRMWARE AROUND THE INTERPRETER, generated over the HAL so it is not tied to one chip (Dustin 2026-12-28:
"it should be firmware we build via the generalized no-code for firmware generation so it works for any boards defined
by our HAL, not just AVR").

The loop is a C-ATOM of this module's own catalogue (custom/catoms/run-control-loop, isotope `interpreted`): its C
(ctl_app.c) names no register and has no interrupt syntax; it calls the HAL by ROLE. Its isotope.json declares the
HAL operations it requires per variable. From that one declaration:

  fit(soc)                              the HAL's own answer for a chip: which pins fit, which needs are missing and why
  answer(soc, pins, baud_op)            every need on the chosen pins: fits | chip-lacks | not-recorded | refused
  project(soc, pins, knobs, caps, sensor, drive)
                                        -> the files of a plain-C project for that chip: the HAL header generated for
                                           exactly these needs, ctl_vm.h, ctl_app.c, ctl_app_cfg.h. Refused, naming each
                                           unmet need, on a chip the HAL cannot answer for.
  AppModel(...)                         the Python model of ctl_app.c, operation for operation (the host-built C is
                                        compared with it)

Nothing has a default. `knobs` are the board's own numbers (clock, division factors, rates, full-scale counts);
`caps` is what the interpreter may hold (the board's memory decides); `sensor` and `drive` state the scale of the
measurement and of the output, each with its source.

Not in this file, and not built yet: the link's framing (the generated codec turning received bytes into commands and
program parts, and reports back). ctl_app.c hands received bytes to ctl_link_rx() and offers ctl_app_tx().
"""
import hashlib
import math
import os
import re

from controlspace.custom import control_fixed as FX
from controlspace.custom import control_vm as VM

CATOM, ISOTOPE = 'run-control-loop', 'interpreted'
KNOBS = ('f_cpu_hz', 'tick_prescaler', 'tick_hz', 'adc_prescaler', 'adc_channel', 'adc_codes', 'pwm_prescaler', 'pwm_top',
         'baud', 'frac_bits')
BAUD_OPS = ('uart.set_baud', 'uart.set_baud_x2')
APPLIED, INVALID, BUSY = 0, 1, 2
R_NONE, R_SHAPE, R_FRAC, R_PERIOD = 0, 1, 2, 3
REFUSALS = ('', 'not one setpoint and one measurement in and one output', 'another fraction-bit count than this build is scaled for',
            'its period is not a whole number of this board\'s ticks')


def isotope():
    from hal.custom import isotopes as ISO
    c = next((x for x in ISO.catalogue() if x['catom'] == CATOM and x['isotope'] == ISOTOPE), None)
    if c is None:
        raise ValueError('isotope %s:%s is not in the HAL\'s catalogue' % (CATOM, ISOTOPE))
    return c


def requires(baud_op):
    """The isotope's declared needs, with the build's choice of baud-rate operation."""
    if baud_op not in BAUD_OPS:
        raise ValueError('baud_op %r: state one of %s (no default)' % (baud_op, ', '.join(BAUD_OPS)))
    r = {v: list(ops) for v, ops in isotope()['requires'].items()}
    r['uart'] = [baud_op] + r['uart']
    return r


def fit(soc):
    from hal.custom import isotopes as ISO
    return ISO.fit(CATOM, ISOTOPE, soc)


def answer(soc, pins, baud_op):
    from hal.custom import needs as N
    return N.answer(soc, requires(baud_op), pins)


def _whole(what, v, lo=1):
    if not isinstance(v, int) or isinstance(v, bool) or v < lo:
        raise ValueError('%s: state a whole number of at least %d (no default); got %r' % (what, lo, v))
    return v


def scale(frac_bits, sensor, drive):
    """The stated scales as the integers the firmware uses.
    sensor: value_at_zero_code, value_at_full_scale (SI, what the converter's lowest code and its full scale mean), source.
    drive: value_at_full_duty (SI, the output that means full duty), source."""
    for what, d, fields in (('sensor', sensor, ('value_at_zero_code', 'value_at_full_scale', 'source')),
                            ('drive', drive, ('value_at_full_duty', 'source'))):
        missing = [f for f in fields if d.get(f) in (None, '')]
        if missing:
            raise ValueError('%s: state %s (no default)' % (what, ', '.join(missing)))
    s = 2 ** frac_bits
    z, full, fd = FX.rha(sensor['value_at_zero_code'] * s), FX.rha(sensor['value_at_full_scale'] * s), FX.rha(drive['value_at_full_duty'] * s)
    if max(abs(z), abs(full)) > FX.I32_MAX or full == z:
        raise ValueError('sensor: %r to %r does not fit, or is no range, at frac_bits %d' % (sensor['value_at_zero_code'], sensor['value_at_full_scale'], frac_bits))
    if not 0 < fd <= FX.I32_MAX:
        raise ValueError('drive: value_at_full_duty %r must be above 0 and fit at frac_bits %d' % (drive['value_at_full_duty'], frac_bits))
    return dict(sense_at_zero=z, sense_span=full - z, drive_full=fd)


def _div(num, den):
    return (num + den // 2) // den if num >= 0 else -((-num + den // 2) // den)


def read_count(sc, code, adc_codes):
    return sc['sense_at_zero'] + _div(sc['sense_span'] * code, adc_codes)


def duty_of(sc, count, pwm_top):
    return min(pwm_top, _div(abs(count) * pwm_top, sc['drive_full'])), int(count >= 0)


def app_text():
    return open(os.path.join(isotope()['dir'], 'ctl_app.c')).read()


def project(soc, pins, knobs, caps, sensor, drive, baud_op=None):
    """-> dict(files {name: text}, needs [records], requires, hal_header, ram_bytes, sha256)."""
    from hal.custom import needs as N
    missing = [k for k in KNOBS if k not in knobs]
    if missing:
        raise ValueError('state the board\'s knobs: %s (no default)' % ', '.join(missing))
    for k in KNOBS:
        _whole(k, knobs[k], 0 if k == 'adc_channel' else 1)
    if not 1 <= knobs['frac_bits'] <= 30:
        raise ValueError('frac_bits %r: 1 to 30' % knobs['frac_bits'])
    VM._caps(caps)
    sc = scale(knobs['frac_bits'], sensor, drive)
    reqs = requires(baud_op)
    try:
        h = N.header(soc, reqs, pins)
    except N.NeedsRefused as exc:
        raise ValueError('chip %s cannot be given this firmware yet: %s' % (soc, exc))
    names = {n['operation'] + '@' + n['variable']: n['name'] for n in h['needs']}
    app = app_text()
    used = set(re.findall(r'\bHAL_[A-Z0-9_]+\b', re.sub(r'/\*.*?\*/', '', app, flags=re.S)))
    declared = set(names.values())
    baud_name = names[baud_op + '@uart']
    undeclared, unused = sorted(used - declared), sorted(declared - used - {baud_name})
    if undeclared or unused:
        raise ValueError('the isotope\'s C and its declared needs differ: %s%s' % (
            'calls not declared: %s' % ', '.join(undeclared) if undeclared else '',
            ('; ' if undeclared else '') + 'declared but not called: %s' % ', '.join(unused) if unused else ''))
    cfg = ['/* GENERATED by controlspace.custom.control_vm_firmware for chip %s. Do not edit.' % soc,
           ' * sensor: %s' % sensor['source'], ' * drive: %s */' % drive['source'],
           '#ifndef CTL_APP_CFG_H', '#define CTL_APP_CFG_H',
           '#ifndef F_CPU', '#define F_CPU %dUL' % knobs['f_cpu_hz'], '#endif',
           '#define CTL_APP_HAL_HEADER "%s"' % h['name']]
    cfg += ['#define CTL_VM_MAX_%s %d' % (c.upper(), caps[c]) for c in VM.CAPS]
    cfg += ['#define CTL_APP_TICK_PRESCALER %du' % knobs['tick_prescaler'], '#define CTL_APP_TICK_HZ %dUL' % knobs['tick_hz'],
            '#define CTL_APP_ADC_PRESCALER %du' % knobs['adc_prescaler'], '#define CTL_APP_ADC_CHANNEL %du' % knobs['adc_channel'],
            '#define CTL_APP_ADC_CODES %dL' % knobs['adc_codes'], '#define CTL_APP_PWM_PRESCALER %du' % knobs['pwm_prescaler'],
            '#define CTL_APP_PWM_TOP %dL' % knobs['pwm_top'], '#define CTL_APP_BAUD %dUL' % knobs['baud'],
            '#define CTL_APP_UART_SET_BAUD(baud) %s(baud)' % baud_name,
            '#define CTL_APP_FRAC_BITS %du' % knobs['frac_bits'],
            '#define CTL_APP_SENSE_AT_ZERO %dL' % sc['sense_at_zero'], '#define CTL_APP_SENSE_SPAN %dL' % sc['sense_span'],
            '#define CTL_APP_DRIVE_FULL %dL' % sc['drive_full'], '#endif', '']
    files = {h['name']: h['text'], 'ctl_vm.h': VM.render_c(), 'ctl_app.c': app, 'ctl_app_cfg.h': '\n'.join(cfg)}
    return dict(files=files, needs=h['needs'], requires=reqs, hal_header=h['name'], scale=sc,
                # the interpreter's own arrays: the running and the arriving program, each node's value, the blocks' state
                ram_bytes=2 * caps['image'] + 4 * caps['nodes'] + 4 * caps['state'],
                sha256=hashlib.sha256('\n'.join('%s\n%s' % (n, files[n]) for n in sorted(files)).encode()).hexdigest())


class AppModel:
    """ctl_app.c in Python, operation for operation (the device's side of a loop with a loadable controller)."""

    def __init__(self, knobs, caps, sc):
        self.k, self.sc, self.load = knobs, sc, VM.Loader(caps)
        self.setpoint = self.measurement = self.output = self.error = 0
        self.periods = self.ticks_per_period = self.tick = self.code = self.duty = 0
        self.dir, self.enable, self.fault, self.saturated, self.refusal, self.sp_slot, self.y_slot = 0, False, False, False, 0, 0, 1

    def _sense(self, code):
        self.code, self.measurement = code, read_count(self.sc, code, self.k['adc_codes'])

    def tick_(self, code):
        """One tick. code: what the converter would read now. -> True when a control period ran."""
        if not self.ticks_per_period:
            return False
        self.tick += 1
        if self.tick < self.ticks_per_period:
            return False
        self.tick = 0
        self._sense(code)
        self.error = max(-FX.I32_MAX, min(FX.I32_MAX, self.setpoint - self.measurement))
        self.saturated, self.output = False, 0
        m = self.load.machine
        if self.enable and m is not None and not self.fault:
            ins = [0, 0]
            ins[self.sp_slot], ins[self.y_slot] = self.setpoint, self.measurement
            out = m.step_counts(ins)
            if m.overflow:
                self.fault, self.enable = True, False
            else:
                self.output, self.saturated = out[0], m.saturated
        self.duty, self.dir = duty_of(self.sc, self.output, self.k['pwm_top'])
        self.periods += 1
        return True

    def command(self, setpoint=None, enable=None):
        if self.fault:
            return BUSY
        m = self.load.machine
        if m is None:
            return INVALID
        if setpoint is not None:
            lo, hi = m.input_limits[self.sp_slot]
            if (lo is not None and setpoint < lo) or (hi is not None and setpoint > hi):
                return INVALID
            self.setpoint = setpoint
        if enable is not None:
            if enable and not self.enable:
                m.reset()
            self.enable = bool(enable)
        return APPLIED

    def begin(self, total):
        return self.load.begin(total)

    def data(self, offset, data):
        return self.load.chunk(offset, data)

    def commit(self, code):
        """code: what the converter reads now (a commit takes one reading to hold the loop where it stands)."""
        L, self.refusal = self.load, R_NONE
        if self.enable:
            return VM.R_BUSY
        if not L.total:
            return VM.R_NOT_BEGUN
        if len(L.staging) != L.total:
            return VM.R_INCOMPLETE
        img = bytes(L.staging)
        L.error = VM._read(img, L.caps)[0]
        if L.error:
            return VM.R_PROGRAM
        m = VM.Machine(img, L.caps)
        if m.n_in != 2 or m.n_out != 1 or sorted(m.input_kinds) != ['measurement', 'setpoint']:
            self.refusal = R_SHAPE
            return VM.R_PROGRAM
        if m.frac_bits != self.k['frac_bits']:
            self.refusal = R_FRAC
            return VM.R_PROGRAM
        e6 = m.head['period_us'] * self.k['tick_hz']
        if e6 == 0 or e6 % 1000000:
            self.refusal = R_PERIOD
            return VM.R_PROGRAM
        r = L.commit(False)
        if r == VM.R_OK:
            self.sp_slot = m.input_kinds.index('setpoint')
            self.y_slot = 1 - self.sp_slot
            self.ticks_per_period, self.tick = e6 // 1000000, 0
            self._sense(code)
            self.setpoint = self.measurement
        return r
