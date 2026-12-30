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
import struct
import zlib

from controlspace.custom import control_fixed as FX
from controlspace.custom import control_vm as VM

CATOM, ISOTOPE = 'run-control-loop', 'interpreted'
#: cs-18: the same loop with its sensor an absolute angle encoder on three ordinary pins (control_encoder)
ISOTOPE_ENCODER = 'interpreted-encoder'
ADC_KNOBS = ('adc_prescaler', 'adc_channel', 'adc_codes')
KNOBS = ('f_cpu_hz', 'tick_prescaler', 'tick_hz', 'adc_prescaler', 'adc_channel', 'adc_codes', 'pwm_prescaler', 'pwm_top',
         'baud', 'frac_bits')
BAUD_OPS = ('uart.set_baud', 'uart.set_baud_x2')
#: name_max (cs-12e): the longest name (the loop's, a design's) this build holds, in bytes. It sizes the codec's structs and
#: the frame buffers, which are most of the firmware's RAM
LINK = ('loop_name', 'device_id', 'report_every', 'idle_report_ticks', 'rx_ring', 'name_max', 'host_silence_periods')
NEVER = 'never'          # host_silence_periods: the loop runs on with no host (stated, never assumed)
#: cs-12c, the kept library: how many bytes the chip's kept storage has (with where that is stated), how many slots, the
#: bytes of each, and the longest design name a slot keeps
STORE = ('bytes', 'slots', 'slot_bytes', 'name_max', 'source')
STORE_MARK, STORE_ERASED = 0xA5, 0xFF
(P_IDLE, P_COMPARE, P_UNMARK, P_WRITE, P_VERIFY, P_MARK, P_CONFIRM) = range(7)
#: cs-12d, the core controller: a no-code design COMPILED into the firmware, and what the board does at restart
CORE = ('design', 'at_restart')
AT_RESTART = ('off', 'hold')
SRC_NONE, SRC_PROGRAM, SRC_CORE = 0, 1, 2
FAULT_PROGRAM, FAULT_CORE, FAULT_SENSOR = 1, 2, 3
APPLIED, INVALID, BUSY = 0, 1, 2
R_NONE, R_SHAPE, R_FRAC, R_PERIOD = 0, 1, 2, 3
REFUSALS = ('', 'not one setpoint and one measurement in and one output', 'another fraction-bit count than this build is scaled for',
            'its period is not a whole number of this board\'s ticks')


def isotope(name=ISOTOPE):
    from hal.custom import isotopes as ISO
    c = next((x for x in ISO.catalogue() if x['catom'] == CATOM and x['isotope'] == name), None)
    if c is None:
        raise ValueError('isotope %s:%s is not in the HAL\'s catalogue' % (CATOM, name))
    return c


def requires(baud_op, name=ISOTOPE):
    """The isotope's declared needs, with the build's choice of baud-rate operation."""
    if baud_op not in BAUD_OPS:
        raise ValueError('baud_op %r: state one of %s (no default)' % (baud_op, ', '.join(BAUD_OPS)))
    r = {v: list(ops) for v, ops in isotope(name)['requires'].items()}
    r['uart'] = [baud_op] + r['uart']
    return r


def fit(soc, name=ISOTOPE):
    from hal.custom import isotopes as ISO
    return ISO.fit(CATOM, name, soc)


def answer(soc, pins, baud_op, name=ISOTOPE):
    from hal.custom import needs as N
    return N.answer(soc, requires(baud_op, name), pins)


def _whole(what, v, lo=1):
    if not isinstance(v, int) or isinstance(v, bool) or v < lo:
        raise ValueError('%s: state a whole number of at least %d (no default); got %r' % (what, lo, v))
    return v


def scale(frac_bits, sensor, drive):
    """The stated scales as the integers the firmware uses.
    sensor: value_at_zero_code, value_at_full_scale (SI, what the converter's lowest code and its full scale mean), source.
    drive: value_at_full_duty (SI, the output that means full duty), source."""
    for what, d, fields in ((('sensor', sensor, ('value_at_zero_code', 'value_at_full_scale', 'source')),) if sensor is not None else ()) + (
                            ('drive', drive, ('value_at_full_duty', 'source')),):
        missing = [f for f in fields if d.get(f) in (None, '')]
        if missing:
            raise ValueError('%s: state %s (no default)' % (what, ', '.join(missing)))
    s = 2 ** frac_bits
    fd = FX.rha(drive['value_at_full_duty'] * s)
    if sensor is None:                      # the sensor is an encoder: its scale is control_encoder's
        if not 0 < fd <= FX.I32_MAX:
            raise ValueError('drive: value_at_full_duty %r must be above 0 and fit at frac_bits %d' % (drive['value_at_full_duty'], frac_bits))
        return dict(sense_at_zero=0, sense_span=0, drive_full=fd)
    z, full = FX.rha(sensor['value_at_zero_code'] * s), FX.rha(sensor['value_at_full_scale'] * s)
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


def app_text(name='ctl_app.c', iso=ISOTOPE):
    return open(os.path.join(isotope(iso)['dir'], name)).read()


#: The receiver the generated headers carry (grpcbridge c_twin_v2.RX_PARSERS). 'keep-tail': when a damaged frame is thrown
#: away and a good one is found among the bytes held, the bytes AFTER that good frame are kept. The plain 'resync'
#: receiver drops them, and with them the start of the next frame: an independent review sent a damaged frame, an
#: "enable on" and an "enable off" back to back, and the board never saw the off (the Python model, which every
#: simulation runs on, did). One bit error must not swallow the stop that follows it.
RX_PARSER = 'keep-tail'

def codec(name_max):
    """The standing codec for the two classes this firmware speaks -> dict(files {header name: text}, state (spec), part (spec),
    rx_payload_max, name_max). name_max: the longest name the build holds (the link's stated number). Rendered by the framework's own generator from the classes' wire specs; `avr` is its 4-byte-float form
    (binary32 in the struct, binary64 on the wire, converted on integers), used here on every chip."""
    from grpcbridge.custom import c_twin, c_twin_v2, proto_gen
    from controlspace.custom import control_device as DV
    from controlspace.custom import control_state as ST
    st, pt = DV.wire_spec(), VM.part_spec()
    files = {'controlloopstate_packets.h': c_twin.render_c_header(DV.CLASS, proto_gen.merge_field_map(ST.field_snapshot()), DV.MSG_TYPE,
                                                                   target='avr', wire=st, str_max=name_max + 1, rx_parser=RX_PARSER),
             'controlprogrampart_packets.h': c_twin.render_c_header(VM.PART_CLASS, proto_gen.merge_field_map(VM.part_snapshot()),
                                                                     VM.PART_MSG_TYPE, target='avr', wire=pt, str_max=name_max + 1, rx_parser=RX_PARSER)}
    return dict(files=files, state=st, part=pt, rx_payload_max=max(c_twin_v2.payload_max(st, name_max + 1), c_twin_v2.payload_max(pt, name_max + 1)),
                name_max=name_max)


def link_checked(link, knobs):
    """The link's stated numbers, checked. Nothing has a default."""
    missing = [k for k in LINK if not isinstance(link, dict) or link.get(k) in (None, '')]
    if missing:
        raise ValueError('state the link: %s (no default)' % ', '.join(missing))
    from grpcbridge.custom import c_twin
    nmax = link['name_max']
    if not isinstance(nmax, int) or isinstance(nmax, bool) or not 1 <= nmax <= c_twin.C_STR_MAX - 1:
        raise ValueError('link name_max %r: 1 to %d bytes' % (nmax, c_twin.C_STR_MAX - 1))
    nm = link['loop_name']
    if not isinstance(nm, str) or not 1 <= len(nm.encode()) <= nmax or '"' in nm or '\\' in nm or any(ord(ch) < 32 for ch in nm):
        raise ValueError('loop_name %r: 1 to %d bytes, no quote, backslash or control character' % (nm, nmax))
    if not isinstance(link['device_id'], int) or isinstance(link['device_id'], bool) or not 0 <= link['device_id'] <= 65535:
        raise ValueError('device_id %r: 0 to 65535' % (link['device_id'],))
    _whole('report_every', link['report_every'])
    _whole('idle_report_ticks', link['idle_report_ticks'])
    # cs-19: what a loop that is ON does when its host goes silent is stated: off after so many control periods with no
    # frame for this board, or 'never' (a joint that must go on holding). There is no default: either is a decision.
    if link['host_silence_periods'] != NEVER:
        q = _whole('host_silence_periods', link['host_silence_periods'])
        if q > 0xFFFFFFFF:
            raise ValueError('host_silence_periods %r: at most %d' % (q, 0xFFFFFFFF))
    r = _whole('rx_ring', link['rx_ring'], 2)
    if r > 256 or r & (r - 1):
        raise ValueError('rx_ring %r: a power of two from 2 to 256 (the ring\'s indices are one byte each)' % r)
    # a report must have left before the next is due, or reports are skipped: checked for the one interval the build knows
    worst = report_bytes_max(nmax) * 10.0 / knobs['baud']
    if worst >= link['idle_report_ticks'] / float(knobs['tick_hz']):
        raise ValueError('a report of up to %d bytes takes %.1f ms at %d Bd, longer than the %d idle tick(s) between reports; '
                         'report less often' % (report_bytes_max(nmax), worst * 1e3, knobs['baud'], link['idle_report_ticks']))
    return dict(link)


def core_checked(core, knobs, name_max):
    """The core controller, checked and compiled at the build's fraction bits -> dict(design, at_restart, prog, name, rev,
    ident, sp_slot, ticks, lo, hi). `core`: dict(design: control_sim.design_specs(...), at_restart: 'off' | 'hold').
    Nothing has a default: whether a board holds on its core after a restart is the builder's stated choice."""
    missing = [k for k in CORE if not isinstance(core, dict) or core.get(k) in (None, '')]
    if missing:
        raise ValueError('state the core controller: %s (no default)' % ', '.join(missing))
    if core['at_restart'] not in AT_RESTART:
        raise ValueError('core at_restart %r: state one of %s (no default)' % (core['at_restart'], ', '.join(AT_RESTART)))
    d = core['design']
    prog = FX.compile_design(d, knobs['frac_bits'])
    kinds = [prog['nodes'][n]['kind'] for n in prog['inputs']]
    if sorted(kinds) != ['measurement', 'setpoint'] or len(prog['outputs']) != 1:
        raise ValueError("core design '%s': %s" % (d['name'], REFUSALS[R_SHAPE]))
    e6 = FX.rha(prog['period_s'] * 1e6) * knobs['tick_hz']
    if e6 == 0 or e6 % 1000000:
        raise ValueError("core design '%s': %s (period %g s, tick %d Hz)" % (d['name'], REFUSALS[R_PERIOD], prog['period_s'], knobs['tick_hz']))
    nm = d['name']
    if not 1 <= len(nm.encode()) <= name_max or '"' in nm or '\\' in nm or any(ord(ch) < 32 for ch in nm):
        raise ValueError('core design name %r: 1 to %d bytes (the link\'s name_max), no quote, backslash or control character' % (nm, name_max))
    sp = kinds.index('setpoint')
    spn = prog['nodes'][prog['inputs'][sp]]
    return dict(design=d, at_restart=core['at_restart'], prog=prog, name=nm, rev=d['revision'] % 65536, ident=FX._ident(nm), sp_slot=sp,
                ticks=e6 // 1000000, lo=spn.get('lo'), hi=spn.get('hi'))


def core_files(core):
    """-> (ctl_core.h text, the cfg lines that name it). The header is control_fixed's compiled design, without the
    arithmetic helpers the interpreter's header already gives (the same text, once)."""
    c = FX.render_c(core['prog'])
    pre = FX.C_PRELUDE.strip('\n')
    if c.count(pre) != 1:
        raise ValueError('control_fixed.render_c no longer carries its prelude as one block')
    c = c.replace(pre, '/* ctl_sat, ctl_shr, ctl_mul: from ctl_vm.h, included before this file */')
    i = core['ident']
    cfg = ['/* the core controller: design %s revision %d, compiled into this firmware */' % (core['name'], core['rev']),
           '#define CTL_CORE_NAME "%s"' % core['name'], '#define CTL_CORE_REV %du' % core['rev'],
           '#define CTL_CORE_T %s_ctl_t' % i, '#define CTL_CORE_RESET(s) %s_ctl_reset(s)' % i,
           '#define CTL_CORE_STEP(s, in, out) %s_ctl_step((s), (in), (out))' % i,
           '#define CTL_CORE_SATURATED(s) (%s)' % FX.saturated_expr(core['prog'], 's'),
           '#define CTL_CORE_INTEGRAL(s, ovf) (%s)' % FX.integral_expr(core['prog'], 's', 'ovf'),
           '#define CTL_CORE_SP_SLOT %du' % core['sp_slot'], '#define CTL_CORE_TICKS %dUL' % core['ticks'],
           '#define CTL_CORE_HAS_LO %du' % int(core['lo'] is not None), '#define CTL_CORE_LO %dL' % (core['lo'] or 0),
           '#define CTL_CORE_HAS_HI %du' % int(core['hi'] is not None), '#define CTL_CORE_HI %dL' % (core['hi'] or 0),
           '#define CTL_CORE_AT_RESTART_HOLD %d' % int(core['at_restart'] == 'hold')]
    return c, cfg


def store_checked(store, caps, name_max=None):
    """The kept library's stated layout, checked. Nothing has a default."""
    missing = [k for k in STORE if not isinstance(store, dict) or store.get(k) in (None, '')]
    if missing:
        raise ValueError('state the kept storage: %s (no default)' % ', '.join(missing))
    for k in ('bytes', 'slots', 'slot_bytes', 'name_max'):
        _whole('store %s' % k, store[k])
    if store['bytes'] > 65536 or store['slots'] > 255:
        raise ValueError('store: at most 65536 bytes and 255 slots (addresses are 16 bits, a slot number one byte)')
    if store['slots'] * store['slot_bytes'] > store['bytes']:
        raise ValueError('store: %d slots of %d bytes are more than the %d bytes of kept storage' % (store['slots'], store['slot_bytes'], store['bytes']))
    if name_max is not None and store['name_max'] > name_max:
        raise ValueError('store name_max %d: this build holds a name of at most %d bytes (the link\'s name_max)' % (store['name_max'], name_max))
    if store['slot_bytes'] < 8 + VM.HEADER + 4:
        raise ValueError('store slot_bytes %d: the smallest program with its slot header takes %d' % (store['slot_bytes'], 8 + VM.HEADER + 4))
    return dict(store)


def slot_body(name, img):
    """What a slot holds after its mark: the program's length, the design's name, their crc32, the program."""
    nb = name.encode()
    head = struct.pack('<HB', len(img), len(nb)) + nb
    return head + struct.pack('<I', zlib.crc32(head) & 0xFFFFFFFF) + bytes(img)


def slot_fits(store, name, img):
    """Does `img` under `name` fit a slot? -> '' or why not, in words."""
    if len(name.encode()) > store['name_max']:
        return 'its name (%d bytes) is longer than a slot keeps (%d)' % (len(name.encode()), store['name_max'])
    need = 1 + len(slot_body(name, img))
    return '' if need <= store['slot_bytes'] else 'it takes %d bytes of a slot that has %d' % (need, store['slot_bytes'])


def report_bytes_max(name_max):
    """The longest frame this firmware sends (a report with every field and the longest names)."""
    from grpcbridge.custom import c_twin_v2
    return 12 + c_twin_v2.payload_max(codec(name_max)['state'], name_max + 1) + 4


def project(soc, pins, knobs, caps, sensor, drive, link=None, baud_op=None, store=None, core=None, encoder=None):
    """-> dict(files {name: text}, needs [records], requires, hal_header, ram_bytes, sha256, link, codec, store, core, encoder).
    The sensor is EITHER `sensor` (one converter channel, isotope `interpreted`) OR `encoder` (an absolute angle encoder
    on three pins, isotope `interpreted-encoder`): dict(name, measure, turns_per_output_turn, direction, status_bad_mask,
    bad_frames_max, dead_window, zero_count, source), control_encoder.compile_sense's stated numbers; `sensor` is then None."""
    from hal.custom import needs as N
    if (sensor is None) == (encoder is None):
        raise ValueError('state the sensor: either `sensor` (a converter channel) or `encoder` (an angle encoder), not both and not neither')
    iso_name = ISOTOPE if encoder is None else ISOTOPE_ENCODER
    missing = [k for k in KNOBS if k not in knobs and not (encoder is not None and k in ADC_KNOBS)]
    if missing:
        raise ValueError('state the board\'s knobs: %s (no default)' % ', '.join(missing))
    for k in KNOBS:
        if k in knobs:
            _whole(k, knobs[k], 0 if k == 'adc_channel' else 1)
    if not 1 <= knobs['frac_bits'] <= 30:
        raise ValueError('frac_bits %r: 1 to 30' % knobs['frac_bits'])
    VM._caps(caps)
    link = link_checked(link, knobs)
    store = store_checked(store, caps, link['name_max'])
    core = core_checked(core, knobs, link['name_max'])
    core_h, core_cfg = core_files(core)
    cd = codec(link['name_max'])
    sc = scale(knobs['frac_bits'], sensor, drive)
    reqs = requires(baud_op, iso_name)
    enc = None
    if encoder is not None:
        from controlspace.custom import control_encoder as EN
        enc = EN.compile_sense(frac_bits=knobs['frac_bits'], tick_hz=knobs['tick_hz'], f_cpu_hz=knobs['f_cpu_hz'], **encoder)
        if core['at_restart'] == 'hold' and enc['cfg']['CTL_ENC_BAD_MAX'] * core['ticks'] / float(knobs['tick_hz']) < enc['power_up_s']:
            raise ValueError("a board that holds at restart reads its encoder at once: '%s' gives no valid angle for %g ms after power-up, "
                             "and %d unusable frames %g ms apart are a fault before that. State more bad frames, or be off at restart"
                             % (enc['enc']['name'], enc['power_up_s'] * 1e3, enc['cfg']['CTL_ENC_BAD_MAX'], core['ticks'] * 1e3 / knobs['tick_hz']))
    try:
        h = N.header(soc, reqs, pins)
    except N.NeedsRefused as exc:
        raise ValueError('chip %s cannot be given this firmware yet: %s' % (soc, exc))
    names = {n['operation'] + '@' + n['variable']: n['name'] for n in h['needs']}
    app, lnk, sto = app_text(), app_text('ctl_link.h'), app_text('ctl_store.h')
    sense = ({'ctl_sense_adc.h': app_text('ctl_sense_adc.h')} if enc is None else
             {n: app_text(n, ISOTOPE_ENCODER) for n in ('ctl_sense_enc_loop.h', 'ctl_sense_enc.h')})
    used = set(re.findall(r'\bHAL_[A-Z0-9_]+\b', re.sub(r'/\*.*?\*/', '', app + lnk + sto + ''.join(sense.values())
                                                   + ('' if enc is None else '\n'.join(EN.render_cfg(enc))), flags=re.S)))   # the clock's two edges are named in the configuration
    declared = set(names.values())
    baud_name = names[baud_op + '@uart']
    undeclared, unused = sorted(used - declared), sorted(declared - used - {baud_name})
    if undeclared or unused:
        raise ValueError('the isotope\'s C and its declared needs differ: %s%s' % (
            'calls not declared: %s' % ', '.join(undeclared) if undeclared else '',
            ('; ' if undeclared else '') + 'declared but not called: %s' % ', '.join(unused) if unused else ''))
    cfg = ['/* GENERATED by controlspace.custom.control_vm_firmware for chip %s. Do not edit.' % soc,
           ' * sensor: %s' % (sensor['source'] if enc is None else enc['source']), ' * drive: %s */' % drive['source'],
           '#ifndef CTL_APP_CFG_H', '#define CTL_APP_CFG_H',
           '#ifndef F_CPU', '#define F_CPU %dUL' % knobs['f_cpu_hz'], '#endif',
           '#define CTL_APP_HAL_HEADER "%s"' % h['name'],
           '#define CTL_APP_SENSE_HEADER "%s"' % ('ctl_sense_adc.h' if enc is None else 'ctl_sense_enc_loop.h')]
    cfg += ['#define CTL_VM_MAX_%s %d' % (c.upper(), caps[c]) for c in VM.CAPS]
    cfg += ['#define CTL_APP_TICK_PRESCALER %du' % knobs['tick_prescaler'], '#define CTL_APP_TICK_HZ %dUL' % knobs['tick_hz'],
            ] + (['#define CTL_APP_ADC_PRESCALER %du' % knobs['adc_prescaler'], '#define CTL_APP_ADC_CHANNEL %du' % knobs['adc_channel'],
                  '#define CTL_APP_ADC_CODES %dL' % knobs['adc_codes']] if enc is None else EN.render_cfg(enc)) + [
            '#define CTL_APP_PWM_PRESCALER %du' % knobs['pwm_prescaler'],
            '#define CTL_APP_PWM_TOP %dL' % knobs['pwm_top'], '#define CTL_APP_BAUD %dUL' % knobs['baud'],
            '#define CTL_APP_UART_SET_BAUD(baud) %s(baud)' % baud_name,
            '#define CTL_APP_FRAC_BITS %du' % knobs['frac_bits'],
            '#define CTL_APP_SENSE_AT_ZERO %dL' % sc['sense_at_zero'], '#define CTL_APP_SENSE_SPAN %dL' % sc['sense_span'],
            '#define CTL_APP_DRIVE_FULL %dL' % sc['drive_full'],
            '#define CTL_APP_RX_RING %d' % link['rx_ring'],
            '/* the link */',
            '#define CTL_LINK_LOOP_NAME "%s"' % link['loop_name'], '#define CTL_LINK_DEVICE_ID %du' % link['device_id'],
            '#define CTL_LINK_REPORT_EVERY %dUL' % link['report_every'], '#define CTL_LINK_IDLE_REPORT_TICKS %dUL' % link['idle_report_ticks'],
            '/* cs-19: the loop runs on with no host (stated) */' if link['host_silence_periods'] == NEVER
            else '#define CTL_LINK_SILENCE_PERIODS %dUL   /* cs-19: on, and no frame for this board for so many periods: off */' % link['host_silence_periods'],
            ] + core_cfg + [
            '/* the kept library: %s */' % store['source'],
            '#define CTL_STORE_BYTES %dUL' % store['bytes'], '#define CTL_STORE_SLOTS %du' % store['slots'],
            '#define CTL_STORE_SLOT_BYTES %du' % store['slot_bytes'], '#define CTL_STORE_NAME_MAX %du' % store['name_max'],
            '/* the codec: the longest payload either class carries, and its 4-byte float as `float` on every chip (the',
            ' * macro\'s name is the codec\'s own, from its host test; here it is the build\'s choice of type) */',
            '#define CTL_APP_NAME_MAX %du   /* the longest name this build holds, bytes */' % link['name_max'],
            '#define POLARI_RX_PAYLOAD_MAX %du' % cd['rx_payload_max'], '#define POLARI_AVR_DOUBLE_TEST 1',
            '#endif', '']
    files = {h['name']: h['text'], 'ctl_vm.h': VM.render_c(), 'ctl_app.c': app, 'ctl_link.h': lnk, 'ctl_store.h': sto, 'ctl_core.h': core_h, 'ctl_edge.h': FX.render_edge_c(),
             'ctl_app_cfg.h': '\n'.join(cfg)}
    files.update(cd['files'])
    files.update(sense)
    return dict(files=files, needs=h['needs'], requires=reqs, hal_header=h['name'], scale=sc, link=link, codec=cd, store=store, core=core, encoder=enc,
                # the interpreter's own arrays: the running and the arriving program, each node's value, the blocks' state
                ram_bytes=2 * caps['image'] + 4 * caps['nodes'] + 4 * caps['state'],
                sha256=hashlib.sha256('\n'.join('%s\n%s' % (n, files[n]) for n in sorted(files)).encode()).hexdigest())


class AppModel:
    """ctl_app.c in Python, operation for operation (the device's side of a loop with a loadable controller)."""

    def __init__(self, knobs, caps, sc, core, code=0, encoder=None):
        """core: core_checked(...). code: what the converter reads at restart (a board that holds at restart reads it).
        encoder: project()['encoder'] when the sensor is an angle encoder; `code` is then everywhere the FRAME on its line."""
        self.k, self.sc, self.load = knobs, sc, VM.Loader(caps)
        self.enc = None
        if encoder is not None:
            from controlspace.custom import control_encoder as EN
            self.enc = EN.Sense(encoder)
        self.core, self.fc = core, FX.FixedController(core['prog'])
        self.setpoint = self.measurement = self.output = self.error = self.carry = 0
        self.periods = self.ticks_per_period = self.tick = self.code = self.duty = 0
        self.dir, self.enable, self.fault, self.saturated, self.refusal, self.sp_slot, self.y_slot = 0, False, 0, False, 0, 0, 1
        self.source, self.prog_sp_slot, self.prog_ticks = SRC_NONE, 0, 0
        if core['at_restart'] == 'hold':
            self._to_core(code)
            self.enable = True

    def _sense(self, code, in_period=True):
        if self.enc is not None:
            self.measurement = self.enc.sense(code, self.measurement, in_period, self.ticks_per_period)
            self.code = self.enc.raw
            return
        self.code, self.measurement = code, read_count(self.sc, code, self.k['adc_codes'])

    def _hold(self, code):
        """Stand where it is: the setpoint becomes what the sensor reads now, and what is on the drive stays on it (the carry)."""
        self.tick = 0
        self._sense(code, False)
        self.setpoint = self.measurement
        self.error, self.output, self.saturated = 0, self.carry, False

    def _take_carry(self, faulted=False):
        """The steady load as the outgoing controller knew it: the carry it ran with plus its own integral part, inside
        the drive's full scale; under one step of the drive it is nothing. A faulted program's integral is not trusted."""
        t = 0
        if self.enable:
            t = self.carry
            if self.source == SRC_CORE:
                t += self.fc.integral_out()
            elif self.source == SRC_PROGRAM and not faulted:
                t += self.load.machine.integral_out()
            full = self.sc['drive_full']
            t = max(-full, min(full, t))
            if duty_of(self.sc, t, self.k['pwm_top'])[0] == 0:
                t = 0
        self.carry = t

    def _with_carry(self, out):
        """A controller's output plus the carry, inside the drive's full scale (outside it: saturated)."""
        t, full = out + self.carry, self.sc['drive_full']
        if abs(t) > full:
            t, self.saturated = (full if t > 0 else -full), True
        return t

    def _to_core(self, code, faulted=False):
        self._take_carry(faulted)
        self.fc.reset()
        self.source, self.sp_slot = SRC_CORE, self.core['sp_slot']
        self.y_slot, self.ticks_per_period = 1 - self.sp_slot, self.core['ticks']
        self._hold(code)

    def use_core(self, code):
        if self.fault >= FAULT_CORE:
            return VM.R_FAULTED
        if self.source != SRC_CORE:
            self._to_core(code)
        return VM.R_OK

    def use_program(self, code):
        if self.fault:
            return VM.R_FAULTED
        if self.load.machine is None:
            return VM.R_NO_PROGRAM
        if self.source != SRC_PROGRAM:
            self._take_carry()
            self.load.machine.reset()
            self.source, self.sp_slot = SRC_PROGRAM, self.prog_sp_slot
            self.y_slot, self.ticks_per_period = 1 - self.sp_slot, self.prog_ticks
            self._hold(code)
        return VM.R_OK

    def tick_(self, code):
        """One tick. code: what the converter would read now. -> True when a control period ran."""
        if not self.ticks_per_period:
            return False
        self.tick += 1
        if self.tick < self.ticks_per_period:
            return False
        self.tick = 0
        self._sense(code)
        if self.enc is not None and self.enc.fault and self.fault < FAULT_CORE:
            self.fault, self.enable = FAULT_SENSOR, False      # nothing to steer by: off until restart
        self.error = max(-FX.I32_MAX, min(FX.I32_MAX, self.setpoint - self.measurement))
        self.saturated, total = False, 0
        ins = [0, 0]
        ins[self.sp_slot], ins[self.y_slot] = self.setpoint, self.measurement
        if self.enable and self.source == SRC_PROGRAM:
            m = self.load.machine
            out = m.step_counts(ins)
            if m.overflow:
                self.fault = FAULT_PROGRAM              # the core holds from here
                self._to_core(code, faulted=True)
                total = self.output
            else:
                self.saturated = m.saturated
                total = self._with_carry(out[0])
        elif self.enable and self.source == SRC_CORE:
            fc = self.fc
            out = fc.step_counts(dict(zip(fc.p['inputs'], ins)))
            if fc.overflow:
                self.fault, self.enable = FAULT_CORE, False
            else:
                self.saturated = any(st.get('saturated') for st in fc.state.values())
                total = self._with_carry(out[fc.p['nodes'][fc.p['outputs'][0]]['actuator']])
        self.output = total
        self.duty, self.dir = duty_of(self.sc, self.output, self.k['pwm_top'])
        self.periods += 1
        return True

    def command(self, setpoint=None, enable=None, load=None, code=None):
        """load (cs-22, a count of the drive, only with enable on): start from rest carrying just that, standing where
        the sensor reads now (code: what the converter reads, needed with a load)."""
        if self.fault >= FAULT_CORE:
            return BUSY
        if self.source == SRC_NONE:
            return INVALID
        if self.fault and (setpoint is not None or enable):
            return BUSY                                 # with the program's fault latched the core only holds
        if load is not None and (not enable or abs(load) > self.sc['drive_full']):
            return INVALID
        m = self.load.machine
        if setpoint is not None:
            lo, hi = (self.core['lo'], self.core['hi']) if self.source == SRC_CORE else m.input_limits[self.sp_slot]
            if (lo is not None and setpoint < lo) or (hi is not None and setpoint > hi):
                return INVALID
            self.setpoint = setpoint
        if enable is not None:
            if enable and (load is not None or not self.enable):
                if self.source == SRC_CORE:
                    self.fc.reset()
                else:
                    m.reset()
                self.carry = 0 if load is None else load        # the stated load; with none stated nothing was on the drive
                if load is not None:                            # stand where it is, unless this command says where
                    sp = self.setpoint
                    self._hold(code)
                    if setpoint is not None:
                        self.setpoint = sp
            self.enable = bool(enable)
        return APPLIED

    def begin(self, total):
        return self.load.begin(total)

    def data(self, offset, data):
        return self.load.chunk(offset, data)

    def check(self):
        """The program that arrived: is it complete, and can this loop run it? Changes nothing. -> (result, machine, e6)."""
        L, self.refusal = self.load, R_NONE
        if not L.total:
            return VM.R_NOT_BEGUN, None, 0
        if len(L.staging) != L.total:
            return VM.R_INCOMPLETE, None, 0
        img = bytes(L.staging)
        L.error = VM._read(img, L.caps)[0]
        if L.error:
            return VM.R_PROGRAM, None, 0
        m = VM.Machine(img, L.caps)
        if m.n_in != 2 or m.n_out != 1 or sorted(m.input_kinds) != ['measurement', 'setpoint']:
            self.refusal = R_SHAPE
            return VM.R_PROGRAM, None, 0
        if m.frac_bits != self.k['frac_bits']:
            self.refusal = R_FRAC
            return VM.R_PROGRAM, None, 0
        e6 = m.head['period_us'] * self.k['tick_hz']
        if e6 == 0 or e6 % 1000000:
            self.refusal = R_PERIOD
            return VM.R_PROGRAM, None, 0
        return VM.R_OK, m, e6

    def commit(self, code):
        """code: what the converter reads now (a commit takes one reading to hold the loop where it stands)."""
        L, self.refusal = self.load, R_NONE
        if self.enable and self.source == SRC_PROGRAM:
            return VM.R_BUSY                            # it is the one running
        r, m, e6 = self.check()
        if r != VM.R_OK:
            return r
        r = L.commit(False)
        if r == VM.R_OK:
            self.prog_sp_slot, self.prog_ticks = m.input_kinds.index('setpoint'), e6 // 1000000
            if self.fault == FAULT_PROGRAM:
                self.fault = 0                          # that program is gone
            if self.source != SRC_CORE:                 # the core, if it runs, goes on running
                self.source, self.sp_slot = SRC_PROGRAM, self.prog_sp_slot
                self.y_slot, self.ticks_per_period = 1 - self.sp_slot, self.prog_ticks
                self.carry = 0                          # the loop is off: nothing is on the drive
                self._hold(code)
        return r


class StoreModel:
    """ctl_store.h in Python, operation for operation: the kept library of an AppModel.

      mem           the kept storage's bytes (erased storage reads 0xFF); it outlives the AppModel, as it does a restart
      write_polls   after a write, how many times `ready` is asked and answers no (the host stand-in's writing time)
      held          a store makes no step until finish() (a chip's writing time is not the model's to know: whoever
                    compares with a chip decides when the store has ended)
      stuck         addresses whose cell no longer takes a write
      writes        bytes written since restart"""

    def __init__(self, store, mem=None, write_polls=0, held=False):
        self.cfg, self.write_polls, self.held = store, write_polls, held
        self.mem = mem if mem is not None else bytearray(b'\xff' * store['bytes'])
        self.stuck, self.all_writes = set(), 0
        self.restart()

    def restart(self):
        self.phase, self.ended, self.result, self.writes, self.put, self.n, self.wait = P_IDLE, False, 0, 0, 0, 0, 0
        self.base = self.at = self.hn = self.id = self.slot = 0
        self.body = b''

    def ready(self):
        if self.wait:
            self.wait -= 1
            return False
        return True

    def _write(self, addr, value):
        if addr not in self.stuck:
            self.mem[addr] = value
        self.writes = min(0xFFFF, self.writes + 1)
        self.all_writes += 1
        self.wait = self.write_polls

    def _slot(self, slot):
        return slot is not None and 0 <= slot < self.cfg['slots']

    def _end(self, app, result):
        self.phase, self.result, self.ended = P_IDLE, result, True
        if result == VM.R_OK:
            self.put = self.n
            app.load.staging, app.load.total = bytearray(), 0

    def keep(self, app, slot, name, cid):
        """-> VM.R_OK: the store has begun | why not."""
        if self.phase:
            return VM.R_STORE_BUSY
        if not self._slot(slot):
            return VM.R_NO_SLOT
        r, _m, _e6 = app.check()
        if r != VM.R_OK:
            return r
        nb = name.encode()
        if len(nb) > self.cfg['name_max']:
            return VM.R_NAME_LONG
        if 8 + len(nb) + app.load.total > self.cfg['slot_bytes']:
            return VM.R_TOO_LARGE
        self.body = slot_body(name, bytes(app.load.staging))
        self.hn, self.n = 7 + len(nb), len(self.body)
        self.base, self.slot, self.id, self.at, self.put, self.ended = slot * self.cfg['slot_bytes'], slot, cid, 0, 0, False
        self.phase = P_COMPARE
        return VM.R_OK

    def poll(self, app):
        if not self.phase or self.held or not self.ready():
            return
        a, m = self.base + 1 + self.at, self.mem
        if self.phase == P_COMPARE:
            if self.at < self.n:
                if m[a] != self.body[self.at]:
                    self.phase = P_UNMARK
                else:
                    self.at += 1
                    self.put = self.at
            elif m[self.base] == STORE_MARK:
                self._end(app, VM.R_OK)
            else:
                self.phase = P_MARK
        elif self.phase == P_UNMARK:
            if m[self.base] != STORE_ERASED:
                self._write(self.base, STORE_ERASED)
            self.phase = P_WRITE
        elif self.phase == P_WRITE:
            if self.at < self.n:
                if m[a] != self.body[self.at]:
                    self._write(a, self.body[self.at])
                self.at += 1
                self.put = self.at
            else:
                self.at, self.phase = 0, P_VERIFY
        elif self.phase == P_VERIFY:
            if self.at < self.n:
                if m[a] != self.body[self.at]:
                    self._end(app, VM.R_STORE_FAILED)
                else:
                    self.at += 1
            else:
                self.phase = P_MARK
        elif self.phase == P_MARK:
            self._write(self.base, STORE_MARK)
            self.phase = P_CONFIRM
        else:
            self._end(app, VM.R_OK if m[self.base] == STORE_MARK else VM.R_STORE_FAILED)

    def finish(self, app):
        """A held store runs to its end now."""
        held, wp, self.held, self.write_polls, self.wait = self.held, self.write_polls, False, 0, 0
        while self.phase:
            self.poll(app)
        self.held, self.write_polls = held, wp

    def header(self, base):
        """-> (result, program length, name bytes, header bytes)."""
        m, cfg = self.mem, self.cfg
        if m[base] != STORE_MARK:
            return VM.R_EMPTY, 0, b'', 0
        ln, nl = struct.unpack_from('<HB', m, base + 1)
        if nl > cfg['name_max'] or ln < VM.HEADER + 4 or ln > VM._caps(self.caps)['image'] or 8 + nl + ln > cfg['slot_bytes']:
            return VM.R_DAMAGED, ln, b'', 0
        head = bytes(m[base + 1:base + 4 + nl])
        if struct.unpack_from('<I', m, base + 4 + nl)[0] != (zlib.crc32(head) & 0xFFFFFFFF):
            return VM.R_DAMAGED, ln, b'', 0
        return VM.R_OK, ln, bytes(m[base + 4:base + 4 + nl]), 7 + nl

    def select(self, app, slot, code):
        """-> (result, the kept name)."""
        self.caps = app.load.caps
        if self.phase:
            return VM.R_STORE_BUSY, ''
        if not self._slot(slot):
            return VM.R_NO_SLOT, ''
        if app.enable and app.source == SRC_PROGRAM:
            return VM.R_BUSY, ''
        base = slot * self.cfg['slot_bytes']
        r, ln, nb, hn = self.header(base)
        if r != VM.R_OK:
            return r, ''
        L = app.load
        L.begin(ln)
        L.staging = bytearray(self.mem[base + 1 + hn:base + 1 + hn + ln])
        r = app.commit(code)
        if r != VM.R_OK:
            L.staging, L.total = bytearray(), 0
            if r == VM.R_PROGRAM:
                r = VM.R_DAMAGED
        return r, nb.decode('utf-8', 'replace')

    def ask(self, app, slot):
        """-> (result, program length, the kept name, the design's revision)."""
        self.caps = app.load.caps
        if self.phase:
            return VM.R_STORE_BUSY, 0, '', 0
        if not self._slot(slot):
            return VM.R_NO_SLOT, 0, '', 0
        base = slot * self.cfg['slot_bytes']
        r, ln, nb, hn = self.header(base)
        if r != VM.R_OK:
            # the C leaves in *len whatever it had read before it stopped: the length field once the mark was found
            return r, ln, '', 0
        return VM.R_OK, ln, nb.decode('utf-8', 'replace'), struct.unpack_from('<H', self.mem, base + 1 + hn + 16)[0]
