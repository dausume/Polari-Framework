"""
@module controlspace.custom.control_encoder

cs-18: a loop's sensor as an ABSOLUTE ANGLE ENCODER read over a serial line (Dustin 2026-12-29: "we definitely need to
be capable of reading encoders ... preferably the open source defined encoders").

THE ENCODERS are the ones the open joint design defines (YHorizon-JM, README "Hardware variants": YH_JM boards carry
two MT6701, the YH_JM2 board the KTH7812). What each one's frame is comes from ITS DATASHEET, cited per field; nothing
is taken from the open design's firmware (GPL-3.0-only) except one fact its datasheet leaves out, named where used.

  frame(enc, angle, status)   the frame the encoder sends for an angle (for models and tests)
  decode / Sense              the firmware's reading in Python: which frames are used, the speed or angle in counts
  compile_sense(...)          the stated numbers as the integers the firmware uses, with what the reading can and
                              cannot tell (one count in the loop's unit, the fastest speed a period can tell)
  render_cfg(...)             those integers as the CTL_ENC_* lines of the generated configuration

The C is ctl_sense_enc.h (catom run-control-loop, isotope interpreted-encoder): the frame is clocked in on three
ordinary pins, so it needs no serial peripheral and runs on every chip the HAL answers GPIO for.
"""
import math

from controlspace.custom import control_fixed as FX

_MT = ('MagnTek MT6701 datasheet (Chinese, version 1.9, 2024.05; read from an LCSC-hosted copy, the maker\'s own links were '
       'dead on 2026-12-29)')
_KTH = ('CONNTEK KTH7812 datasheet (Chinese, no revision printed, PDF dated 2024-01-08; read from an LCSC-hosted copy)')

ENCODERS = {
    'mt6701-ssi': dict(
        angle_bits=14, status_bits=4, crc_bits=6, check='crc-msb-first', crc_poly=0x03, crc_init=0,
        clock_idle=0, sample_edge='falling',
        min_cs_to_clock_s=100e-9, min_clock_high_s=30e-9, min_clock_low_s=30e-9, min_clock_to_cs_s=32e-9, max_data_delay_s=15e-9,
        power_up_s=0.032, status_names=['overspeed', 'knob pressed', 'field bit 1 (10 = too weak)', 'field bit 0 (01 = too strong)'],
        used_by='YHorizon-JM boards YH_JM (two of them, 30/31-tooth vernier)',
        source=_MT + ': section 7.8.2 and figure 25 p.26 (24 bits: D13..D0, Mg3..Mg0, CRC5..CRC0; the check covers the 18 '
               'bits, polynomial X6+X+1, most significant first; DO changes on the rising clock edge, read on the falling); '
               'SSI timing table p.25 (TH 100 ns, TCLKH/TCLKL 30 ns, TL half a clock period of 64 ns, TDV 15 ns); section 5 '
               'p.7 (power-up 32 ms). The clock\'s idle level is drawn low in figures 24/25 and not stated in text. The '
               'check\'s START VALUE is not in the datasheet: 0 is what the open design\'s firmware uses '
               '(YHorizon-JM firmware/Hw/include/mt6701.h, fact only), and it agrees with the all-zero frame being valid'),
    'kth7812-n': dict(
        angle_bits=16, status_bits=0, crc_bits=0, check='none', crc_poly=0, crc_init=0,
        clock_idle=1, sample_edge='rising',
        min_cs_to_clock_s=None, min_clock_high_s=50e-9, min_clock_low_s=50e-9, min_clock_to_cs_s=120e-9, max_data_delay_s=50e-9,
        power_up_s=0.001, status_names=[], needs_mosi_low=True,
        used_by='YHorizon-JM board YH_JM2 (65536 counts a turn in its firmware\'s configuration)',
        source=_KTH + ': section 5 (SPI mode 3), section 5.4 (16 bits A15..A0, most significant first; MOSI is to be held '
               'low while the angle is read), section 2.4 (0..65535 over a turn), table 9 p.11 (TSCKL/TSCKH 50 ns, TH 120 ns, '
               'TDV 50 ns), tables 7/8 (start-up 1 ms, typical). Variant -N: no check in the frame. The time from chip '
               'select to the first clock is not stated'),
    'kth7812-c': dict(
        angle_bits=12, status_bits=0, crc_bits=4, check='crc4-itu-two-bytes', crc_poly=0x0C, crc_init=0,
        clock_idle=1, sample_edge='rising',
        min_cs_to_clock_s=None, min_clock_high_s=50e-9, min_clock_low_s=50e-9, min_clock_to_cs_s=120e-9, max_data_delay_s=50e-9,
        power_up_s=0.001, status_names=[], needs_mosi_low=True,
        used_by='no board of the open design (its firmware reads 16 bits); listed because it is the variant whose frame can be checked',
        source=_KTH + ': section 5.6 (12 bits of position, most significant first, then 4 bits CRC-4/ITU, X4+X+1, start 0, '
               'input and output reflected; its one example: position 0FF gives check 2, frame 0FF2). HOW the 12 bits are '
               'laid into bytes is not stated: right-aligned in two bytes, high byte first, reproduces the example, and one '
               'example does not prove it'),
}
CHECKS = {'none': 0, 'crc-msb-first': 1, 'crc4-itu-two-bytes': 2}
MEASURES = ('speed', 'angle')
I32 = 2147483647


def encoder(name):
    if name not in ENCODERS:
        raise ValueError("encoder '%s' is not one this module can read: %s" % (name, ', '.join(sorted(ENCODERS))))
    return dict(ENCODERS[name], name=name)


def frame_bits(enc):
    return enc['angle_bits'] + enc['status_bits'] + enc['crc_bits']


def check_of(enc, data):
    """The check over the angle and status bits (`data`: angle above status)."""
    n = enc['angle_bits'] + enc['status_bits']
    if enc['check'] == 'none':
        return 0
    if enc['check'] == 'crc-msb-first':
        w, crc = enc['crc_bits'], enc['crc_init']
        for b in range(n - 1, -1, -1):
            top = (crc >> (w - 1)) & 1
            crc = (crc << 1) & ((1 << w) - 1)
            if top ^ ((data >> b) & 1):
                crc ^= enc['crc_poly']
        return crc
    crc = 0
    for byte in ((data >> 8) & 0xFF, data & 0xFF):
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ enc['crc_poly'] if crc & 1 else crc >> 1
    return crc & ((1 << enc['crc_bits']) - 1)


def frame(enc, angle, status=0):
    """The frame the encoder sends for this angle (counts) and these status bits."""
    if not 0 <= angle < (1 << enc['angle_bits']) or not 0 <= status < (1 << enc['status_bits']):
        raise ValueError('frame: angle 0..%d, status 0..%d' % ((1 << enc['angle_bits']) - 1, (1 << enc['status_bits']) - 1))
    data = (angle << enc['status_bits']) | status
    return (data << enc['crc_bits']) | check_of(enc, data)


def _whole(what, v, lo, hi=None):
    if not isinstance(v, int) or isinstance(v, bool) or v < lo or (hi is not None and v > hi):
        raise ValueError('%s: state a whole number from %d%s (no default); got %r' % (what, lo, '' if hi is None else ' to %d' % hi, v))
    return v


def compile_sense(name, measure, frac_bits, tick_hz, f_cpu_hz, turns_per_output_turn, direction, status_bad_mask, bad_frames_max,
                  dead_window, zero_count, source):
    """The stated numbers -> the integers the firmware uses. Nothing has a default.
    measure: 'speed' (rad/s) or 'angle' (rad), at the OUTPUT: the encoder turns turns_per_output_turn = (num, den) times
    for one turn of what the loop controls ((1, 1): the encoder is on it). direction: +1 or -1, which way of the encoder
    counts as positive. status_bad_mask: which status bits make a frame unusable (status_names, first-sent bit highest).
    bad_frames_max: how many unusable frames in a row are a fault. dead_window: how near the wrap point (counts) the last
    angle must have been for an all-zero or all-one frame to be believed. zero_count: the encoder's angle that is 0
    (angle mode; state 0 for speed). source: where these came from.
    -> dict(enc, cfg {CTL_ENC_*}, count_per_step (one encoder count in the loop's unit; for speed: over one tick x ticks),
            max_speed_rad_s(ticks) ..., notes)"""
    enc = encoder(name)
    if measure not in MEASURES:
        raise ValueError('measure %r: state one of %s (no default)' % (measure, ', '.join(MEASURES)))
    if not source:
        raise ValueError('encoder binding: state its source (no default)')
    if (enc['clock_idle'], enc['sample_edge']) not in ((0, 'falling'), (1, 'rising')):
        raise ValueError("encoder '%s': a clock resting %s that is read on the %s edge is not built (the reading pulses away "
                         "from rest and back, then reads)" % (name, 'high' if enc['clock_idle'] else 'low', enc['sample_edge']))
    num, den = turns_per_output_turn if isinstance(turns_per_output_turn, (tuple, list)) and len(turns_per_output_turn) == 2 else (None, None)
    _whole('turns_per_output_turn numerator', num, 1)
    _whole('turns_per_output_turn denominator', den, 1)
    if direction not in (1, -1):
        raise ValueError('direction %r: state +1 or -1 (no default)' % (direction,))
    cpr = 1 << enc['angle_bits']
    _whole('status_bad_mask', status_bad_mask, 0, (1 << enc['status_bits']) - 1)
    _whole('bad_frames_max', bad_frames_max, 1, 255)
    _whole('dead_window', dead_window, 1, cpr // 2)
    _whole('zero_count', zero_count, 0, cpr - 1)
    _whole('tick_hz', tick_hz, 1)
    if frame_bits(enc) > 32:
        raise ValueError("encoder '%s': a frame of %d bits is more than the 32 the reading holds" % (name, frame_bits(enc)))
    # every pin write is at least one CPU cycle; the same level written again is the wait
    need = max(v for v in (enc['min_cs_to_clock_s'], enc['min_clock_high_s'], enc['min_clock_low_s'], enc['min_clock_to_cs_s'],
                           enc['max_data_delay_s']) if v is not None)
    repeat = max(1, int(math.ceil(need * f_cpu_hz - 1e-9)))
    if repeat > 255:
        raise ValueError("encoder '%s' on a %d Hz chip: %d writes of wait are more than the reading's counter holds" % (name, f_cpu_hz, repeat))
    s = 2 ** frac_bits
    k = (2.0 * math.pi * s * den * direction)
    cfg_num = FX.rha(k * tick_hz) if measure == 'speed' else FX.rha(k)
    cfg_den = cpr * num
    if abs(cfg_num) > 2 ** 46:
        raise ValueError('encoder scale does not fit: lower frac_bits or the tick rate')
    cfg = dict(CTL_ENC_ANGLE_BITS=enc['angle_bits'], CTL_ENC_STATUS_BITS=enc['status_bits'], CTL_ENC_CRC_BITS=enc['crc_bits'],
               CTL_ENC_CHECK=CHECKS[enc['check']], CTL_ENC_CRC_POLY=enc['crc_poly'], CTL_ENC_CRC_INIT=enc['crc_init'],
               CTL_ENC_STATUS_BAD_MASK=status_bad_mask, CTL_ENC_CLK_IDLE_HIGH=enc['clock_idle'], CTL_ENC_REPEAT=repeat,
               CTL_ENC_BAD_MAX=bad_frames_max, CTL_ENC_DEAD_WINDOW=dead_window, CTL_ENC_ZERO=zero_count,
               CTL_ENC_MEASURE_SPEED=int(measure == 'speed'), CTL_ENC_NUM=cfg_num, CTL_ENC_DEN=cfg_den)
    turn = 2.0 * math.pi * den / num                 # the output's angle for one encoder turn, rad
    notes = []
    if bad_frames_max > 1:
        notes.append("up to %d unusable frames in a row pass without a fault; the change over such a gap is still taken as less than "
                     "half a turn, so with frames dropped the fastest speed read without losing a turn is max_speed_with_drops_rad_s "
                     "(max_speed_rad_s / %d), and in speed mode the first reading after a gap is the whole gap's change in one period"
                     % (bad_frames_max - 1, bad_frames_max))
    notes.append("a frame of all zeros or all ones next to the wrap point is believed (it may be the angle), but %d of them in a row are "
                 "taken for a dead data line and fault: do not let a joint rest on the encoder's wrap count" % bad_frames_max)
    if enc['check'] == 'none':
        notes.append("encoder '%s' sends no check: a frame damaged on the line is used as it came; only a dead data line is caught" % name)
    if enc.get('needs_mosi_low'):
        notes.append("encoder '%s' wants its MOSI held low while the angle is read: wire it low (the reading drives three pins only)" % name)
    if enc['min_cs_to_clock_s'] is None:
        notes.append("encoder '%s': the time from chip select to the first clock is not stated; the reading waits %d write(s) as for its other times" % (name, repeat))
    return dict(enc=enc, measure=measure, cfg=cfg, cpr=cpr, frac_bits=frac_bits, tick_hz=tick_hz, direction=direction,
                rad_per_count=turn / cpr,
                # speed: one encoder count of change in a period of `ticks` ticks, and the fastest speed such a period can tell
                speed_step_rad_s=lambda ticks: turn / cpr * tick_hz / ticks,
                max_speed_rad_s=lambda ticks: turn / 2.0 * tick_hz / ticks,
                # with frames dropped: up to bad_frames_max - 1 in a row pass without a fault, and the next good frame's change
                # then spans bad_frames_max periods and is still taken as less than half a turn
                max_speed_with_drops_rad_s=lambda ticks: turn / 2.0 * tick_hz / ticks / bad_frames_max,
                power_up_s=enc['power_up_s'], source=source, encoder_source=enc['source'], notes=notes)


def render_cfg(cs):
    """compile_sense(...) -> the configuration's lines."""
    c = cs['cfg']
    out = ['/* the encoder: %s; %s */' % (cs['enc']['name'], cs['source'])]
    for k in sorted(c):
        out.append('#define %s %s' % (k, ('%dLL' % c[k]) if k in ('CTL_ENC_NUM', 'CTL_ENC_DEN') else ('0x%02Xu' % c[k]) if k in ('CTL_ENC_CRC_POLY', 'CTL_ENC_STATUS_BAD_MASK') else ('%d' % c[k])))
    idle_high = c['CTL_ENC_CLK_IDLE_HIGH']
    out += ['#define CTL_ENC_CLK_AWAY() %s' % ('HAL_ENC_CLK_SET_LOW()' if idle_high else 'HAL_ENC_CLK_SET_HIGH()'),
            '#define CTL_ENC_CLK_BACK() %s' % ('HAL_ENC_CLK_SET_HIGH()' if idle_high else 'HAL_ENC_CLK_SET_LOW()')]
    return out


def _div(num, den):
    return (num + den // 2) // den if num >= 0 else -((-num + den // 2) // den)


class Sense:
    """ctl_sense_enc.h in Python, operation for operation."""

    def __init__(self, cs):
        self.cs, self.c, self.enc = cs, cs['cfg'], cs['enc']
        self.frame, self.raw, self.pos, self.have, self.bad, self.fault, self.dead = 0, 0, 0, False, 0, False, 0

    def decode(self, w):
        """-> the angle when the frame may be used, else None."""
        e, c = self.enc, self.c
        data = w >> e['crc_bits']
        if e['check'] != 'none' and check_of(e, data) != (w & ((1 << e['crc_bits']) - 1)):
            return None
        if e['status_bits'] and (data & ((1 << e['status_bits']) - 1)) & c['CTL_ENC_STATUS_BAD_MASK']:
            return None
        if w == 0 or w == (1 << frame_bits(e)) - 1:
            cpr, win = self.cs['cpr'], c['CTL_ENC_DEAD_WINDOW']
            if not self.have or not (self.raw < win or self.raw >= cpr - win):
                return None
        return data >> e['status_bits']

    def sense(self, w, measurement, in_period, ticks):
        """One reading: `w` is the frame on the line now. -> the measurement, counts."""
        c, cpr = self.c, self.cs['cpr']
        self.frame = w
        a = self.decode(w)
        if a is None:
            self.bad = min(255, self.bad + 1)
            if self.bad >= c['CTL_ENC_BAD_MAX']:
                self.fault = True
            return measurement
        self.bad = 0
        # a frame of all zeros or all ones next to the wrap point may be the angle or a dead line; believing it keeps the
        # angle next to the wrap point, so the next is believed too: CTL_ENC_BAD_MAX of them in a row are the dead line
        if w == 0 or w == (1 << frame_bits(self.enc)) - 1:
            self.dead = min(255, self.dead + 1)
            if self.dead >= c['CTL_ENC_BAD_MAX']:
                self.fault = True
        else:
            self.dead = 0
        wrap = lambda d: d - cpr if d >= cpr // 2 else d + cpr if d < -(cpr // 2) else d
        if not self.have:
            self.have, self.pos, d = True, wrap(a - c['CTL_ENC_ZERO']), 0
        else:
            d = wrap(a - self.raw)
            self.pos += d
        self.raw = a
        if c['CTL_ENC_MEASURE_SPEED']:
            if not in_period or not ticks:
                return measurement
            m = _div(d * c['CTL_ENC_NUM'], c['CTL_ENC_DEN'] * ticks)
        else:
            m = _div(self.pos * c['CTL_ENC_NUM'], c['CTL_ENC_DEN'])
        return max(-I32, min(I32, m))
