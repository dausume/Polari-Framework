"""
@module controlspace.custom.control_fixed

cs-3 (CONTROL_SPACE_PLAN): A CONTROL DESIGN IN FIXED POINT, and the C that does the same sums. Dustin 2026-12-25:
"fixed point can be fine we just need to ensure accuracy and that it gets relayed properly, the translation layer
should translate it from floating to fixed point and then back to floating point at the boundary".

THE FORMAT. Every signal inside the loop is a signed 32-bit COUNT of its SI value:

    count = round_half_away(value * 2^F)         value = count / 2^F          F = frac_bits

F is STATED by whoever compiles the design (no default): it sets the resolution (2^-F of the SI unit) and the range
(+-2^(31-F)). One F for every signal keeps "SI units everywhere" true inside the board too: a count is the SI value
times a power of two, whatever the unit.

A COEFFICIENT (a gain, ki*dt, kd/dt, a filter factor) is an integer with its own shift s, chosen as large as keeps
it under 2^30:  c = round_half_away(k * 2^s). A product is  round_half_away(c * x / 2^s)  in 64 bits. The shift is
derived from the number, never picked, and every coefficient's rounding error is in the compile report.

WHAT IS EXACT AND WHAT IS NOT.
  - FixedController (this file, integers only) and the generated C do the SAME integer operations: they must agree
    bit for bit on every input (control_compile_selftest builds the C with the host compiler and compares).
  - Fixed point against the float reference (control_sim.Controller) is NOT exact; the difference is MEASURED on
    runs and reported in counts, never assumed.
  - Arithmetic that would leave 32 bits SATURATES and raises `overflow`, which the loop reports as a fault. It never
    wraps, and it never passes silently.
  - A value arriving at the boundary that does not fit is REFUSED (control_wire.to_fixed).

Known limits, stated in the compile report rather than hidden:
  - a low-pass or filtered derivative stops moving when |input - state| * factor rounds to 0 (`stall_counts`)
  - the integral sums error counts in 64 bits, held to +-2^32 counts (overflow beyond)

Pure. The C is text; building it is the selftest's (or the board pipeline's) business.
"""
import math

from controlspace.custom import control_sim as CS
from controlspace.custom import control_wire as WR

I32_MAX = 2 ** 31 - 1
COEF_LIMIT = 2 ** 30
COEF_SHIFT_MAX = 30
INTEGRAL_LIMIT = 2 ** 32


def rha(x):
    """Round half away from zero, a float to an int."""
    return int(math.floor(abs(x) + 0.5)) * (1 if x >= 0 else -1)


def shift_round(v, s):
    """v / 2^s, rounded half away from zero, on integers (the C does the same on magnitudes)."""
    if s == 0:
        return v
    m = (abs(v) + (1 << (s - 1))) >> s
    return m if v >= 0 else -m


def coefficient(name, k):
    """A real number as (count, shift). Refuses one too large to carry."""
    if not isinstance(k, (int, float)) or isinstance(k, bool) or not math.isfinite(k):
        raise ValueError('%s: %r is not a finite number' % (name, k))
    if abs(k) >= COEF_LIMIT:
        raise ValueError('%s: %r is too large for a coefficient (limit 2^30)' % (name, k))
    if k == 0:
        return dict(name=name, value=0.0, count=0, shift=0, carried=0.0, rel_error=0.0)
    s = min(COEF_SHIFT_MAX, int(math.floor(math.log2(COEF_LIMIT / abs(k)))))
    while s > 0 and abs(rha(k * 2 ** s)) >= COEF_LIMIT:
        s -= 1
    c = rha(k * 2 ** s)
    carried = c / 2 ** s
    return dict(name=name, value=float(k), count=c, shift=s, carried=carried, rel_error=abs(carried - k) / abs(k))


def compile_design(design, frac_bits):
    """design: control_sim.design_specs(...). -> the fixed-point program:
      dict(name, period_s, frac_bits, lsb, range, order, inputs, outputs, nodes={name: {...integers...}},
           coefficients=[...], notes=[...])
    Refuses a design whose stated limits do not fit the format, and a rate limit below one count a period."""
    if not isinstance(frac_bits, int) or isinstance(frac_bits, bool) or not 1 <= frac_bits <= 30:
        raise ValueError('frac_bits %r: state a whole number from 1 to 30' % (frac_bits,))
    F, base_dt = frac_bits, design['period_s']
    scale, rng = 2 ** F, I32_MAX / 2 ** F
    coefs, notes, nodes = [], [], {}
    idents = {}
    for n in design['order']:
        if idents.setdefault(_ident(n), n) != n:
            raise ValueError("nodes '%s' and '%s' would have the same name in C (%s): rename one"
                             % (idents[_ident(n)], n, _ident(n)))

    def cnt(node, what, v):
        c = rha(v * scale)
        if abs(c) > I32_MAX:
            raise ValueError("node '%s': %s %r does not fit +-%g at frac_bits %d" % (node, what, v, rng, F))
        return c

    def coef(node, what, k):
        c = coefficient('%s.%s' % (node, what), k)
        coefs.append(c)
        return [c['count'], c['shift']]

    for n in design['order']:
        s = design['specs'][n]
        p, k = s['params'], s['kind']
        dt = s.get('dt', base_dt)                 # a node of a slower layer works in its own layer's period
        e = dict(kind=k, inputs=list(s['inputs']), every=int(s.get('every', 1)), dt=dt)
        if k in CS.INPUT_KINDS:
            for b in ('lo', 'hi'):
                if p.get(b) is not None:
                    e[b] = cnt(n, b, p[b])
        elif k == 'sum':
            e['terms'] = ['add' if sg == 1 else 'sub' for sg in p['signs']]     # design_specs allows only +-1
        elif k == 'gain':
            e['k'] = coef(n, 'k', p['k'])
        elif k == 'pid':
            e.update(kp=coef(n, 'kp', p['kp']), ki_dt=coef(n, 'ki*dt', p['ki'] * dt),
                     kd_dt=coef(n, 'kd/dt', p['kd'] / dt), has_d=bool(p['kd']),
                     out_min=cnt(n, 'out_min', p['out_min']), out_max=cnt(n, 'out_max', p['out_max']))
            nf = p.get('n')
            if p['kd'] and nf:
                a = nf * dt / (1 + nf * dt)
                e['d_a'] = coef(n, 'd filter', a)
                notes.append(dict(node=n, what='derivative filter', stall_counts=int(math.ceil(0.5 / a))))
        elif k == 'limit':
            e.update(lo=cnt(n, 'lo', p['lo']), hi=cnt(n, 'hi', p['hi']))
        elif k == 'rate_limit':
            st = rha(p['per_s'] * dt * scale)
            if st < 1:
                raise ValueError("node '%s': %r per second is less than one count a period at frac_bits %d; the "
                                 "output would never move" % (n, p['per_s'], F))
            if st > I32_MAX:
                raise ValueError("node '%s': rate step does not fit" % n)
            e['step'] = st
        elif k == 'lowpass':
            a = dt / (p['tau_s'] + dt)
            e['a'] = coef(n, 'alpha', a)
            notes.append(dict(node=n, what='low-pass', stall_counts=int(math.ceil(0.5 / a))))
        elif k == 'deadband':
            e['half'] = cnt(n, 'width/2', p['width'] / 2.0)
        elif k == 'state_space':
            # every matrix entry is a coefficient (count, shift); a zero entry costs nothing in the C. States are counts
            # like every signal: a state that leaves 32 bits saturates and raises the overflow flag (a fault)
            e.update(a=[[coef(n, 'a[%d][%d]' % (i, j), v) for j, v in enumerate(r)] for i, r in enumerate(p['a'])],
                     b=[[coef(n, 'b[%d][%d]' % (i, j), v) for j, v in enumerate(r)] for i, r in enumerate(p['b'])],
                     c=[coef(n, 'c[%d]' % j, v) for j, v in enumerate(p['c'])],
                     d=[coef(n, 'd[%d]' % j, v) for j, v in enumerate(p['d'])],
                     x0=[cnt(n, 'x0[%d]' % j, v) for j, v in enumerate(p.get('x0') or [0.0] * len(p['a']))])
            notes.append(dict(node=n, what='state-space block', states=len(p['a']), inputs=len(p['b'][0]),
                              products=sum(1 for r in e['a'] + e['b'] + [e['c'], e['d']] for c in r if c[0]),
                              rounding='each product is rounded to a count before the row is summed: a row of k '
                                       'terms is within k/2 counts of the exact sum'))
        else:
            e['actuator'] = p['actuator']
        nodes[n] = e
    return dict(name=design['name'], period_s=base_dt, rates=sorted({e_['every'] for e_ in nodes.values()}), frac_bits=F, lsb=1.0 / scale, range=rng, order=list(design['order']),
                inputs=list(design['inputs']), outputs=list(design['outputs']), nodes=nodes, coefficients=coefs,
                notes=notes, design=design)


def boundary_format(prog, field, unit):
    """The control_wire format of this program's boundary: one count = 2^-F of the SI unit, 32 bits."""
    return WR.fixed_format(field, prog['lsb'], 32, unit, 'frac_bits %d of design %s' % (prog['frac_bits'], prog['name']))


class FixedController:
    """The integer model of a compiled design. step_counts() is what the C does, operation for operation."""

    def __init__(self, prog):
        self.p = prog
        self.dt = prog['period_s']
        self._fmt = WR.fixed_format('value', prog['lsb'], 32, 'SI', 'frac_bits %d' % prog['frac_bits'])
        self.reset()

    def reset(self):
        self.state = {n: {} for n in self.p['order']}
        self.overflow = False
        self.values = {}
        self.ticks = 0

    def _sat(self, v):
        if v > I32_MAX:
            self.overflow = True
            return I32_MAX
        if v < -I32_MAX:
            self.overflow = True
            return -I32_MAX
        return v

    def _mul(self, c, x):
        return self._sat(shift_round(c[0] * x, c[1]))

    def step_counts(self, inputs):
        """inputs: {input node: count}. -> {actuator: count}. Sets self.overflow (sticky until reset)."""
        P, v = self.p, {}
        missing = [n for n in P['inputs'] if n not in inputs or inputs[n] is None]
        if missing:
            raise ValueError('no value for input(s): %s' % ', '.join(missing))
        for n in P['order']:
            e, st = P['nodes'][n], self.state[n]
            if e['every'] > 1 and self.ticks % e['every']:
                v[n] = self.values[n]
                continue
            x = [v[i] for i in e['inputs']]
            k = e['kind']
            if k in CS.INPUT_KINDS:
                y = int(inputs[n])
                if abs(y) > I32_MAX:
                    raise ValueError("input '%s' is not a 32-bit count" % n)
            elif k == 'sum':
                acc = 0
                for t, xi in zip(e['terms'], x):
                    acc += xi if t == 'add' else -xi
                y = self._sat(acc)
            elif k == 'gain':
                y = self._mul(e['k'], x[0])
            elif k == 'pid':
                err = x[0]
                acc = st.get('i', 0)
                if e['has_d']:
                    rawk = 0 if 'e' not in st else self._mul(e['kd_dt'], self._sat(err - st['e']))
                    if 'd_a' in e:
                        dk = st.get('d', 0)
                        dk = self._sat(dk + self._mul(e['d_a'], self._sat(rawk - dk)))
                    else:
                        dk = rawk
                else:
                    dk = 0
                acc_try = acc + err
                if acc_try > INTEGRAL_LIMIT:
                    acc_try, self.overflow = INTEGRAL_LIMIT, True
                elif acc_try < -INTEGRAL_LIMIT:
                    acc_try, self.overflow = -INTEGRAL_LIMIT, True
                pk = self._mul(e['kp'], err)
                u = pk + self._mul_wide(e['ki_dt'], acc_try) + dk
                hi = e['out_max']
                if len(x) == 2:                                   # this period's upper limit, from an input
                    hi = max(min(hi, x[1]), e['out_min'])
                if (u > hi and err > 0) or (u < e['out_min'] and err < 0):
                    u = pk + self._mul_wide(e['ki_dt'], acc) + dk
                else:
                    acc = acc_try
                y = hi if u > hi else e['out_min'] if u < e['out_min'] else u
                st.update(i=acc, e=err, d=dk, saturated=bool(y != u))
            elif k == 'limit':
                y = min(max(x[0], e['lo']), e['hi'])
            elif k == 'rate_limit':
                prev = st.get('y', x[0])
                y = self._sat(prev + min(max(x[0] - prev, -e['step']), e['step']))
                st['y'] = y
            elif k == 'lowpass':
                prev = st.get('y', x[0])
                y = self._sat(prev + self._mul(e['a'], self._sat(x[0] - prev)))
                st['y'] = y
            elif k == 'deadband':
                y = 0 if abs(x[0]) <= e['half'] else x[0] - (e['half'] if x[0] > 0 else -e['half'])
            elif k == 'state_space':
                xs = st.get('x') or list(e['x0'])
                row = lambda cx, cu: self._sat(sum(self._mul(c, v_) for c, v_ in zip(cx, xs) if c[0])
                                               + sum(self._mul(c, v_) for c, v_ in zip(cu, x) if c[0]))
                y = row(e['c'], e['d'])
                st['x'] = [row(ar, br) for ar, br in zip(e['a'], e['b'])]
            else:
                y = x[0]
            v[n] = y
        self.values, self.ticks = v, self.ticks + 1
        return {P['nodes'][n]['actuator']: v[n] for n in P['outputs']}

    def integral_out(self):
        """The integral part of the output, a count: what the pid that feeds the (first) output directly has built up
        against a steady load. 0 for a design with no such pid. Changes nothing (no overflow flag is set)."""
        n = integral_node(self.p)
        if n is None:
            return 0
        v = shift_round(self.p['nodes'][n]['ki_dt'][0] * self.state[n].get('i', 0), self.p['nodes'][n]['ki_dt'][1])
        return max(-I32_MAX, min(I32_MAX, v))

    def _mul_wide(self, c, acc):
        """coefficient times the 64-bit integral sum (|acc| <= 2^32, |c| < 2^30: the product fits 64 bits)."""
        return self._sat(shift_round(c[0] * acc, c[1]))

    # ---- the boundary: float in SI on both sides
    def to_count(self, value):
        return WR.to_fixed(value, self._fmt)

    def from_count(self, count):
        return count * self.p['lsb']

    def step(self, inputs):
        """The same call as control_sim.Controller.step: floats in SI in, floats in SI out, counts inside."""
        out = self.step_counts({n: (None if x is None else self.to_count(x)) for n, x in inputs.items()})
        return {a: self.from_count(c) for a, c in out.items()}

    def telemetry(self):
        return {n: dict(error=st['e'] * self.p['lsb'], integral=st['i'] * self.p['lsb'] * self.p['nodes'][n]['dt'],
                        saturated=st['saturated'])
                for n, st in self.state.items() if 'e' in st}


# ---------------------------------------------------------------- the C

def _ident(s):
    out = ''.join(ch if ch.isalnum() else '_' for ch in s)
    return ('n_' + out) if not out or out[0].isdigit() else out


C_PRELUDE = r'''
#include <stdint.h>

#define CTL_I32_MAX 2147483647L

static int32_t ctl_sat(int64_t v, uint8_t *ovf)
{
    if (v > (int64_t)CTL_I32_MAX) { *ovf = 1; return (int32_t)CTL_I32_MAX; }
    if (v < -(int64_t)CTL_I32_MAX) { *ovf = 1; return (int32_t)(-CTL_I32_MAX); }
    return (int32_t)v;
}

/* v / 2^s rounded half away from zero, on the magnitude (no shift of a negative number) */
static int64_t ctl_shr(int64_t v, uint8_t s)
{
    uint64_t m;
    if (s == 0u) return v;
    m = (v < 0) ? (uint64_t)(-v) : (uint64_t)v;
    m = (m + ((uint64_t)1 << (s - 1u))) >> s;
    return (v < 0) ? -(int64_t)m : (int64_t)m;
}

static int32_t ctl_mul(int32_t c, uint8_t s, int64_t x, uint8_t *ovf)
{
    return ctl_sat(ctl_shr((int64_t)c * x, s), ovf);
}
'''


def render_c(prog):
    """The C of a compiled design: `<name>_ctl.h` text. One state struct, ctl_reset, ctl_step(in[], out[]) -> the
    overflow flag. Inputs and outputs are counts, in the order of CTL_IN_* / CTL_OUT_*. C99, integers only."""
    P, name = prog, _ident(prog['name'])
    up = name.upper()
    L = ['/* GENERATED by controlspace.custom.control_fixed from ControlDesign %s. Do not edit.' % P['name'],
         ' * period %r s, frac_bits %d: one count = 2^-%d of the SI unit, range +-%g.' % (
             P['period_s'], P['frac_bits'], P['frac_bits'], P['range']),
         ' * rates: %s.' % ', '.join('every step' if r == 1 else 'every %d steps' % r for r in P['rates']),
         ' * Integers only. Arithmetic that leaves 32 bits saturates and sets the overflow flag. */',
         '#ifndef %s_CTL_H' % up, '#define %s_CTL_H' % up, C_PRELUDE.strip('\n'), '',
         '#define %s_FRAC_BITS %d' % (up, P['frac_bits']),
         '#define %s_N_IN %d' % (up, len(P['inputs'])), '#define %s_N_OUT %d' % (up, len(P['outputs']))]
    for i, n in enumerate(P['inputs']):
        L.append('#define %s_IN_%s %d' % (up, _ident(n).upper(), i))
    for i, n in enumerate(P['outputs']):
        L.append('#define %s_OUT_%s %d  /* actuator %s */' % (up, _ident(n).upper(), i, P['nodes'][n]['actuator']))
    fields, whole = ['    uint8_t overflow;'], []
    for r in P['rates']:
        if r > 1:
            fields.append('    uint16_t div_%d;' % r)
    for n in P['order']:
        e, k, v = P['nodes'][n], P['nodes'][n]['kind'], 'v_' + _ident(n)
        body = []
        x = ['v_' + _ident(i) for i in e['inputs']]
        s = 's->' + _ident(n)
        body.append('    /* %s: %s */' % (n, k))
        if k in CS.INPUT_KINDS:
            body.append('    const int32_t %s = in[%d];' % (v, P['inputs'].index(n)))
        elif k == 'sum':
            parts = []
            for t, xi in zip(e['terms'], x):
                parts.append(('+ (int64_t)%s' if t == 'add' else '- (int64_t)%s') % xi)
            body.append('    const int32_t %s = ctl_sat((int64_t)0 %s, &s->overflow);' % (v, ' '.join(parts)))
        elif k == 'gain':
            body.append('    const int32_t %s = ctl_mul(%dL, %du, %s, &s->overflow);' % (v, e['k'][0], e['k'][1], x[0]))
        elif k == 'pid':
            fields += ['    int64_t %s_i;' % _ident(n), '    int32_t %s_e;' % _ident(n), '    int32_t %s_d;' % _ident(n),
                       '    uint8_t %s_has_e;' % _ident(n), '    uint8_t %s_saturated;' % _ident(n)]
            body += ['    int32_t %s;' % v, '    {',
                     '        const int32_t err = %s;' % x[0],
                     '        int64_t acc = %s_i, acc_try, u;' % s, '        int32_t dk = 0, pk, hi;']
            if e['has_d']:
                body += ['        if (%s_has_e) {' % s,
                         '            dk = ctl_mul(%dL, %du, ctl_sat((int64_t)err - %s_e, &s->overflow), &s->overflow);'
                         % (e['kd_dt'][0], e['kd_dt'][1], s), '        }']
                if 'd_a' in e:
                    body += ['        dk = ctl_sat((int64_t)%s_d + ctl_mul(%dL, %du, ctl_sat((int64_t)dk - %s_d, '
                             '&s->overflow), &s->overflow), &s->overflow);' % (s, e['d_a'][0], e['d_a'][1], s)]
            body += ['        acc_try = acc + err;',
                     '        if (acc_try > (int64_t)4294967296LL) { acc_try = (int64_t)4294967296LL; s->overflow = 1; }',
                     '        else if (acc_try < -(int64_t)4294967296LL) { acc_try = -(int64_t)4294967296LL; '
                     's->overflow = 1; }',
                     '        pk = ctl_mul(%dL, %du, err, &s->overflow);' % (e['kp'][0], e['kp'][1]),
                     '        u = (int64_t)pk + ctl_mul(%dL, %du, acc_try, &s->overflow) + dk;' % tuple(e['ki_dt']),
                     '        hi = (int32_t)%dL;' % e['out_max']]
            if len(x) == 2:                                   # this period's upper limit, from an input
                body += ['        if (%s < hi) { hi = %s; }' % (x[1], x[1]),
                         '        if (hi < (int32_t)%dL) { hi = (int32_t)%dL; }' % (e['out_min'], e['out_min'])]
            body += ['        if ((u > (int64_t)hi && err > 0) || (u < (int64_t)%dL && err < 0)) {' % e['out_min'],
                     '            u = (int64_t)pk + ctl_mul(%dL, %du, acc, &s->overflow) + dk;' % tuple(e['ki_dt']),
                     '        } else {', '            acc = acc_try;', '        }',
                     '        %s = (u > (int64_t)hi) ? hi : (u < (int64_t)%dL) ? (int32_t)%dL : (int32_t)u;'
                     % (v, e['out_min'], e['out_min']),
                     '        %s_saturated = (uint8_t)((int64_t)%s != u);' % (s, v),
                     '        %s_i = acc; %s_e = err; %s_d = dk; %s_has_e = 1;' % (s, s, s, s), '    }']
        elif k == 'limit':
            body.append('    const int32_t %s = (%s < (int32_t)%dL) ? (int32_t)%dL : (%s > (int32_t)%dL) ? (int32_t)%dL : %s;'
                        % (v, x[0], e['lo'], e['lo'], x[0], e['hi'], e['hi'], x[0]))
        elif k in ('rate_limit', 'lowpass'):
            fields += ['    int32_t %s_y;' % _ident(n), '    uint8_t %s_has_y;' % _ident(n)]
            body += ['    int32_t %s;' % v, '    {',
                     '        const int32_t prev = %s_has_y ? %s_y : %s;' % (s, s, x[0]),
                     '        const int64_t d = (int64_t)%s - prev;' % x[0]]
            if k == 'rate_limit':
                body.append('        %s = ctl_sat((int64_t)prev + ((d > (int64_t)%dL) ? (int64_t)%dL : (d < -(int64_t)%dL) '
                            '? -(int64_t)%dL : d), &s->overflow);' % (v, e['step'], e['step'], e['step'], e['step']))
            else:
                body.append('        %s = ctl_sat((int64_t)prev + ctl_mul(%dL, %du, ctl_sat(d, &s->overflow), '
                            '&s->overflow), &s->overflow);' % (v, e['a'][0], e['a'][1]))
            body += ['        %s_y = %s; %s_has_y = 1;' % (s, v, s), '    }']
        elif k == 'state_space':
            nm = _ident(n)
            ns = len(e['a'])
            fields += ['    int32_t %s_x[%d];' % (nm, ns), '    uint8_t %s_has_x;' % nm]

            def row(cx, cu):
                t = ['(int64_t)ctl_mul(%dL, %du, x[%d], &s->overflow)' % (c[0], c[1], j) for j, c in enumerate(cx) if c[0]]
                t += ['(int64_t)ctl_mul(%dL, %du, %s, &s->overflow)' % (c[0], c[1], x[j]) for j, c in enumerate(cu) if c[0]]
                return 'ctl_sat(%s, &s->overflow)' % (' + '.join(t) if t else '(int64_t)0')
            body += ['    int32_t %s;' % v, '    {', '        int32_t x[%d], nx[%d];' % (ns, ns), '        uint8_t i;',
                     '        if (!%s_has_x) {' % s]
            body += ['            %s_x[%d] = (int32_t)%dL;' % (s, j, c) for j, c in enumerate(e['x0'])]
            body += ['            %s_has_x = 1;' % s, '        }',
                     '        for (i = 0; i < %du; i++) x[i] = %s_x[i];' % (ns, s),
                     '        %s = %s;' % (v, row(e['c'], e['d']))]
            body += ['        nx[%d] = %s;' % (i, row(ar, br)) for i, (ar, br) in enumerate(zip(e['a'], e['b']))]
            body += ['        for (i = 0; i < %du; i++) %s_x[i] = nx[i];' % (ns, s), '    }']
        elif k == 'deadband':
            h = e['half']
            body.append('    const int32_t %s = (%s > (int32_t)%dL) ? %s - (int32_t)%dL : (%s < -(int32_t)%dL) ? %s + '
                        '(int32_t)%dL : 0;' % (v, x[0], h, x[0], h, x[0], h, x[0], h))
        else:
            body.append('    const int32_t %s = %s;' % (v, x[0]))
            body.append('    out[%d] = %s;' % (P['outputs'].index(n), v))
        if e['every'] > 1:
            # a node of a slower layer: computed every `every`-th step, its value held in the state between
            import re as _re
            wv = 'w_' + _ident(n)
            inner = [_re.sub(r'\b%s\b' % _re.escape(v), wv, ln) for ln in body[1:] if not ln.lstrip().startswith('out[')]
            fields.append('    int32_t hold_%s;' % _ident(n))
            body = [body[0][:-3] + ', every %d steps */' % e['every'], '    int32_t %s = s->hold_%s;' % (v, _ident(n)),
                    '    if (s->div_%d == 0u) {' % e['every']] + ['    ' + ln for ln in inner] \
                + ['        %s = %s;' % (v, wv), '        s->hold_%s = %s;' % (_ident(n), wv), '    }']
            if k == 'output':
                body.append('    out[%d] = %s;' % (P['outputs'].index(n), v))
        whole += body
    body = whole + ['    if (++s->div_%d >= %du) s->div_%d = 0u;' % (r, r, r) for r in P['rates'] if r > 1]
    L += ['', 'typedef struct {'] + fields + ['} %s_ctl_t;' % name, '',
          'static void %s_ctl_reset(%s_ctl_t *s)' % (name, name), '{',
          '    uint16_t i; uint8_t *b = (uint8_t *)s;',
          '    for (i = 0; i < (uint16_t)sizeof(*s); i++) b[i] = 0;', '}', '',
          '/* one control period: in[] and out[] are counts. Returns the overflow flag (sticky until reset). */',
          'static uint8_t %s_ctl_step(%s_ctl_t *s, const int32_t *in, int32_t *out)' % (name, name), '{'] \
        + body + ['    return s->overflow;', '}', '', '#endif', '']
    return '\n'.join(L)


# ---------------------------------------------------------------- the board's edge: binary32 <-> count
# The standing codec hands an AVR board each wire double as a 4-byte float (binary32, converted in software). These
# two conversions between that float and a count are done on the BITS, with integers only, so they are the same on
# every compiler: no float library, no rounding mode to trust.

def f32_bits(x):
    """The binary32 bits of a Python float, rounded to nearest, ties to even; too large -> infinity (as the codec)."""
    import struct
    try:
        return struct.unpack('<I', struct.pack('<f', x))[0]
    except OverflowError:
        return 0x7F800000 | (0x80000000 if x < 0 else 0)


def f32_value(bits):
    import struct
    return struct.unpack('<f', struct.pack('<I', bits & 0xFFFFFFFF))[0]


def count_to_f32_bits(count, frac_bits):
    """What the board reports for a count: count / 2^F as binary32 (exact up to 24 bits, else nearest-even)."""
    return f32_bits(count * 2.0 ** -frac_bits)


def f32_bits_to_count(bits, frac_bits):
    """What the board makes of a received float: round_half_away(value * 2^F), or None when it is not finite or
    does not fit 32 bits (the command is then refused)."""
    v = f32_value(bits)
    if not math.isfinite(v):
        return None
    c = rha(v * 2.0 ** frac_bits)
    return c if abs(c) <= I32_MAX else None


C_EDGE = r'''
/* GENERATED by controlspace.custom.control_fixed. The board's edge: a binary32's BITS <-> a count, integers only. */
#ifndef CTL_EDGE_H
#define CTL_EDGE_H
#include <stdint.h>

/* count / 2^f as binary32 bits: exact up to 24 significant bits, else round to nearest, ties to even */
static uint32_t ctl_f32bits_from_count(int32_t c, uint8_t f)
{
    uint32_t m, man, rem, sign = 0;
    int16_t p = 31;
    if (c == 0) return 0;
    if (c < 0) { sign = 0x80000000UL; m = (uint32_t)(-(int64_t)c); } else { m = (uint32_t)c; }
    while (!(m & 0x80000000UL)) { m <<= 1; p--; }
    man = m >> 8;
    rem = m & 0xFFUL;
    if (rem > 0x80UL || (rem == 0x80UL && (man & 1UL))) {
        man++;
        if (man == 0x01000000UL) { man >>= 1; p++; }
    }
    return sign | ((uint32_t)(p - (int16_t)f + 127) << 23) | (man & 0x007FFFFFUL);
}

/* round_half_away(value * 2^f) of a binary32's bits. Returns 1 and sets *out, or 0 when the value is not finite
 * or does not fit 32 bits (the caller refuses it). */
static uint8_t ctl_count_from_f32bits(uint32_t b, uint8_t f, int32_t *out)
{
    uint32_t man = b & 0x007FFFFFUL;
    int16_t e = (int16_t)((b >> 23) & 0xFFU), s;
    uint64_t v;
    if (e == 0xFF) return 0;
    if (e == 0) {
        if (man == 0UL) { *out = 0; return 1; }
        e = 1;
    } else {
        man |= 0x00800000UL;
    }
    s = (int16_t)(e - 127 - 23 + (int16_t)f);
    if (s >= 0) {
        if (s > 8) return 0;
        v = (uint64_t)man << s;
    } else {
        s = (int16_t)(-s);
        if (s > 25) { *out = 0; return 1; }
        v = ((uint64_t)man + ((uint64_t)1 << (s - 1))) >> s;
    }
    if (v > (uint64_t)2147483647UL) return 0;
    *out = (b & 0x80000000UL) ? -(int32_t)v : (int32_t)v;
    return 1;
}

#endif
'''


def render_edge_c():
    return C_EDGE.lstrip('\n')


def integral_node(prog):
    """The pid that feeds the program's first output directly, or None."""
    src = prog['nodes'][prog['outputs'][0]]['inputs'][0]
    return src if prog['nodes'][src]['kind'] == 'pid' else None


def integral_expr(prog, s='s', ovf='ovf'):
    """A C expression: the integral part of the output, a count (FixedController.integral_out); `ovf` a uint8_t * to a
    flag of the caller's (the design's own overflow flag is not touched)."""
    n = integral_node(prog)
    if n is None:
        return '((void)(%s), (void)(%s), (int32_t)0)' % (s, ovf)
    c = prog['nodes'][n]['ki_dt']
    return 'ctl_mul(%dL, %du, (%s)->%s_i, (%s))' % (c[0], c[1], s, _ident(n), ovf)


def saturated_expr(prog, s='s'):
    """A C expression: is any pid of this program at a limit (the struct's flags)."""
    pids = [n for n in prog['order'] if prog['nodes'][n]['kind'] == 'pid']
    return ' || '.join('(%s)->%s_saturated' % (s, _ident(n)) for n in pids) or '0'
