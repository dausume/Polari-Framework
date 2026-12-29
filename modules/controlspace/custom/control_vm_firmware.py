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
  project(soc, pins, knobs, caps, sensor, drive, link)
                                        -> the files of a plain-C project for that chip: the HAL header generated for
                                           exactly these needs, ctl_vm.h, ctl_app.c, ctl_link.h, the codec headers,
                                           ctl_edge.h, ctl_app_cfg.h. Refused, naming each unmet need, on a chip the
                                           HAL cannot answer for.
  AppModel(...)                         the Python model of ctl_app.c, operation for operation (the host-built C is
                                        compared with it)

Nothing has a default. `knobs` are the board's own numbers (clock, division factors, rates, full-scale counts);
`caps` is what the interpreter may hold (the board's memory decides); `sensor` and `drive` state the scale of the
measurement and of the output, each with its source.

The LINK is in the project too (ctl_link.h beside ctl_app.c): the standing generated codec headers of ControlLoopState
and ControlProgramPart (grpcbridge c_twin, rendered here from the two wire specs, never written by hand) and the count
<-> 4-byte float edge (control_fixed). `link` states the loop's name, the board's device id, how often it reports, and
the size of the receive ring. controlspace.custom.control_vm_link holds the device's model and the host's side.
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
LINK = ('loop_name', 'device_id', 'report_every', 'idle_report_ticks', 'rx_ring')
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


def app_text(name='ctl_app.c'):
    return open(os.path.join(isotope()['dir'], name)).read()


def codec():
    """The standing codec for the two classes this firmware speaks -> dict(files {header name: text}, state (spec), part (spec),
    rx_payload_max). Rendered by the framework's own generator from the classes' wire specs; `avr` is its 4-byte-float form
    (binary32 in the struct, binary64 on the wire, converted on integers), used here on every chip."""
    from grpcbridge.custom import c_twin, c_twin_v2, proto_gen
    from controlspace.custom import control_device as DV
    from controlspace.custom import control_state as ST
    st, pt = DV.wire_spec(), VM.part_spec()
    files = {'controlloopstate_packets.h': c_twin.render_c_header(DV.CLASS, proto_gen.merge_field_map(ST.field_snapshot()), DV.MSG_TYPE,
                                                                   target='avr', wire=st),
             'controlprogrampart_packets.h': c_twin.render_c_header(VM.PART_CLASS, proto_gen.merge_field_map(VM.part_snapshot()),
                                                                     VM.PART_MSG_TYPE, target='avr', wire=pt)}
    return dict(files=files, state=st, part=pt, rx_payload_max=max(c_twin_v2.payload_max(st), c_twin_v2.payload_max(pt)),
                name_max=c_twin.C_STR_MAX - 1)


def link_checked(link, knobs):
    """The link's stated numbers, checked. Nothing has a default."""
    missing = [k for k in LINK if not isinstance(link, dict) or link.get(k) in (None, '')]
    if missing:
        raise ValueError('state the link: %s (no default)' % ', '.join(missing))
    nm = link['loop_name']
    if not isinstance(nm, str) or not 1 <= len(nm.encode()) <= codec()['name_max'] or '"' in nm or '\\' in nm or any(ord(ch) < 32 for ch in nm):
        raise ValueError('loop_name %r: 1 to %d bytes, no quote, backslash or control character' % (nm, codec()['name_max']))
    if not isinstance(link['device_id'], int) or isinstance(link['device_id'], bool) or not 0 <= link['device_id'] <= 65535:
        raise ValueError('device_id %r: 0 to 65535' % (link['device_id'],))
    _whole('report_every', link['report_every'])
    _whole('idle_report_ticks', link['idle_report_ticks'])
    r = _whole('rx_ring', link['rx_ring'], 2)
    if r > 256 or r & (r - 1):
        raise ValueError('rx_ring %r: a power of two from 2 to 256 (the ring\'s indices are one byte each)' % r)
    # a report must have left before the next is due, or reports are skipped: checked for the one interval the build knows
    worst = report_bytes_max() * 10.0 / knobs['baud']
    if worst >= link['idle_report_ticks'] / float(knobs['tick_hz']):
        raise ValueError('a report of up to %d bytes takes %.1f ms at %d Bd, longer than the %d idle tick(s) between reports; '
                         'report less often' % (report_bytes_max(), worst * 1e3, knobs['baud'], link['idle_report_ticks']))
    return dict(link)


def report_bytes_max():
    """The longest frame this firmware sends (a report with every field and the longest names)."""
    from grpcbridge.custom import c_twin_v2
    return 12 + c_twin_v2.payload_max(codec()['state']) + 4


def project(soc, pins, knobs, caps, sensor, drive, link=None, baud_op=None):
    """-> dict(files {name: text}, needs [records], requires, hal_header, ram_bytes, sha256, link, codec)."""
    from hal.custom import needs as N
    missing = [k for k in KNOBS if k not in knobs]
    if missing:
        raise ValueError('state the board\'s knobs: %s (no default)' % ', '.join(missing))
    for k in KNOBS:
        _whole(k, knobs[k], 0 if k == 'adc_channel' else 1)
    if not 1 <= knobs['frac_bits'] <= 30:
        raise ValueError('frac_bits %r: 1 to 30' % knobs['frac_bits'])
    VM._caps(caps)
    link = link_checked(link, knobs)
    cd = codec()
    sc = scale(knobs['frac_bits'], sensor, drive)
    reqs = requires(baud_op)
    try:
        h = N.header(soc, reqs, pins)
    except N.NeedsRefused as exc:
        raise ValueError('chip %s cannot be given this firmware yet: %s' % (soc, exc))
    names = {n['operation'] + '@' + n['variable']: n['name'] for n in h['needs']}
    app, lnk = app_text(), app_text('ctl_link.h')
    used = set(re.findall(r'\bHAL_[A-Z0-9_]+\b', re.sub(r'/\*.*?\*/', '', app + lnk, flags=re.S)))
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
            '#define CTL_APP_DRIVE_FULL %dL' % sc['drive_full'],
            '#define CTL_APP_RX_RING %d' % link['rx_ring'],
            '/* the link */',
            '#define CTL_LINK_LOOP_NAME "%s"' % link['loop_name'], '#define CTL_LINK_DEVICE_ID %du' % link['device_id'],
            '#define CTL_LINK_REPORT_EVERY %dUL' % link['report_every'], '#define CTL_LINK_IDLE_REPORT_TICKS %dUL' % link['idle_report_ticks'],
            '/* the codec: the longest payload either class carries, and its 4-byte float as `float` on every chip (the',
            ' * macro\'s name is the codec\'s own, from its host test; here it is the build\'s choice of type) */',
            '#define POLARI_RX_PAYLOAD_MAX %du' % cd['rx_payload_max'], '#define POLARI_AVR_DOUBLE_TEST 1',
            '#endif', '']
    files = {h['name']: h['text'], 'ctl_vm.h': VM.render_c(), 'ctl_app.c': app, 'ctl_link.h': lnk, 'ctl_edge.h': FX.render_edge_c(),
             'ctl_app_cfg.h': '\n'.join(cfg)}
    files.update(cd['files'])
    return dict(files=files, needs=h['needs'], requires=reqs, hal_header=h['name'], scale=sc, link=link, codec=cd,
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
            self.error, self.output, self.saturated = 0, 0, False
        return r
