"""
@module controlspace.custom.control_wire

cs-1b (CONTROL_SPACE_PLAN): the TRANSLATION LAYER at the firmware boundary (Dustin 2026-12-25: "fixed point can be
fine we just need to ensure accuracy and that it gets relayed properly, the translation layer should translate it
from floating to fixed point and then back to floating point at the boundary"; "SI units everywhere").

Everything above the boundary (designs, agents, the twin, the stored rows) is a float in SI units. A board with no
floating-point unit carries each float field of ControlLoopState as a signed integer COUNT:

    count = round_half_away(value / lsb)        value' = count * lsb

`lsb` is the size of one count in the field's SI unit. It is never assumed: it is derived from a range the design
DECLARES (lsb_for_range) or given with its basis. A field with no format is refused, never sent as a guess.

What "relayed properly" means here, and is tested:
  - the error of one trip down or up is at most lsb / 2 (worst_error)
  - a value that does not fit is REFUSED, naming the field: never clipped, never wrapped
  - a not-finite value is refused
  - translating a relayed value again gives the same count (to_fixed(from_fixed(c)) == c), so a setpoint the board
    reports back is exactly the one it was sent, and reads the same on every hop
  - whether the resolution is good enough is a comparison with a stated need (meets); no need stated = unknown

Rounding is half away from zero because that is one line of integer C on the board (cs-3), the same both ways.

Pure: dicts in, dicts out.
"""
import math

from controlspace.custom import control_state as ST

FLOAT_FIELDS = tuple(f[0] for f in ST.FIELDS if f[1] == 'float')      # setpoint, measurement, output, error
BITS = (16, 32)


def fixed_format(field, lsb, bits, unit, basis):
    """How one float field is carried. lsb: SI units per count. bits: 16 or 32, signed two's complement."""
    if bits not in BITS:
        raise ValueError('%s: %r bits; the wire carries %s' % (field, bits, ' or '.join(map(str, BITS))))
    if not isinstance(lsb, (int, float)) or isinstance(lsb, bool) or not math.isfinite(lsb) or lsb <= 0:
        raise ValueError('%s: lsb %r is not a positive size of one count' % (field, lsb))
    if not unit or not basis:
        raise ValueError('%s: a format states its SI unit and its basis (where its resolution comes from)' % field)
    top = 2 ** (bits - 1) - 1
    return dict(field=field, lsb=float(lsb), bits=bits, unit=unit, basis=basis, count_min=-top, count_max=top,
                value_min=-top * lsb, value_max=top * lsb)


def lsb_for_range(lo, hi, bits):
    """The finest count that still carries the whole declared range in `bits`: max(|lo|, |hi|) / (2^(bits-1) - 1)."""
    if lo is None or hi is None:
        raise ValueError('no range declared: the resolution cannot be derived')
    span = max(abs(lo), abs(hi))
    if not math.isfinite(span) or span <= 0:
        raise ValueError('range %r..%r has no size' % (lo, hi))
    return span / (2 ** (bits - 1) - 1)


def design_ranges(design):
    """The ranges a design declares for the loop state's float fields, None where it declares none.
    setpoint and measurement: their node's lo / hi. output: the output node's lo / hi. error: derived,
    setpoint - measurement at their extremes."""
    def one(kind):
        ns = [s for s in design['specs'].values() if s['kind'] == kind]
        if len(ns) != 1:
            raise ValueError('a loop state carries one %s; this design has %d' % (kind, len(ns)))
        p = ns[0]['params']
        lo, hi = p.get('lo'), p.get('hi')
        return (lo, hi, p.get('unit')) if lo is not None and hi is not None else (None, None, p.get('unit'))
    sp, y, out = one('setpoint'), one('measurement'), one('output')
    err = (sp[0] - y[1], sp[1] - y[0], sp[2]) if None not in sp[:2] + y[:2] else (None, None, sp[2])
    return dict(setpoint=sp, measurement=y, output=out, error=err)


def formats_for(design, bits):
    """One format per float field, from the design's declared ranges. A field with no declared range or unit is
    refused, naming it."""
    out = {}
    for f, (lo, hi, unit) in design_ranges(design).items():
        if lo is None or not unit:
            raise ValueError('%s: design %r declares no %s for it, so it cannot be put on a fixed-point wire'
                             % (f, design['name'], 'range' if lo is None else 'unit'))
        out[f] = fixed_format(f, lsb_for_range(lo, hi, bits), bits, unit,
                              'declared range %g..%g %s over %d bits' % (lo, hi, unit, bits))
    return out


def to_fixed(value, fmt):
    """float -> count. Refuses what cannot be carried."""
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
        raise ValueError('%s: %r is not a finite number' % (fmt['field'], value))
    q = value / fmt['lsb']
    c = int(math.floor(abs(q) + 0.5)) * (1 if q >= 0 else -1)
    if not fmt['count_min'] <= c <= fmt['count_max']:
        raise ValueError('%s: %r %s does not fit (%g..%g %s at %d bits); refused, not clipped'
                         % (fmt['field'], value, fmt['unit'], fmt['value_min'], fmt['value_max'], fmt['unit'],
                            fmt['bits']))
    return c


def from_fixed(count, fmt):
    """count -> float, in the field's SI unit."""
    if not isinstance(count, int) or isinstance(count, bool) or not fmt['count_min'] <= count <= fmt['count_max']:
        raise ValueError('%s: %r is not a count of this format' % (fmt['field'], count))
    return count * fmt['lsb']


def worst_error(fmt):
    """The most one trip can move a value: half a count, in the field's unit."""
    return fmt['lsb'] / 2.0


def meets(fmt, need):
    """Is the resolution good enough? need: the smallest change that must survive the trip, in the field's unit.
    -> True / False, or None when no need is stated (unknown, not 'fine')."""
    if need is None:
        return None
    return fmt['lsb'] <= need


def encode(obj, formats):
    """A command or a report, floats -> counts, at the boundary going down / coming up. Other fields pass as they
    are. A float field present with no format is refused."""
    out = dict(obj)
    for f in FLOAT_FIELDS:
        if f in obj:
            if f not in formats:
                raise ValueError('%s: no fixed-point format; it cannot cross the boundary' % f)
            out[f] = to_fixed(obj[f], formats[f])
    return out


def decode(obj, formats):
    """The other side of encode: counts -> floats in SI units."""
    out = dict(obj)
    for f in FLOAT_FIELDS:
        if f in obj:
            if f not in formats:
                raise ValueError('%s: no fixed-point format; it cannot cross the boundary' % f)
            out[f] = from_fixed(obj[f], formats[f])
    return out


def relay(obj, formats):
    """What the far side holds after one crossing."""
    return decode(encode(obj, formats), formats)
