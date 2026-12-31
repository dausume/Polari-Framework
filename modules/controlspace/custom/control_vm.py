"""
@module controlspace.custom.control_vm

cs-12: A CONTROL DESIGN AS A PROGRAM A DEVICE LOADS WHILE IT RUNS. Dustin 2026-12-28: "likely a small interpreter in
the firmware so we can swap controller dynamically"; "no-code generated according to controller no-code is also a
particular kind of firmware code we should be able to compile and pass into the interpreter".

The no-code design (ControlDesign + ControlNode rows) is compiled by control_fixed.compile_design to an integer
program. That program has two forms that do THE SAME INTEGER OPERATIONS:
  control_fixed.render_c    C for one design, built into a firmware (the compiled form; changing it means a new build)
  image(prog)  (this file)  a table of bytes that a fixed interpreter walks every period (the loaded form; changing it
                            means sending new bytes)
Both are held bit for bit to control_fixed.FixedController (control_vm_selftest builds the C with the host compiler).

THE IMAGE (little-endian, every multi-byte value read byte by byte so the chip's own byte order does not matter):
  header 24 bytes   'P' 'C' 'V' 1 | length u16 | frac_bits u8 | nodes u8 | inputs u8 | outputs u8 | state words u16 |
                    period in microseconds u32 | design revision u16 | 0 u16 | cycle u32 (the least common multiple of
                    the nodes' `every`: the step counter restarts there, so it never wraps mid-pattern)
  per node          record length u16 | op u8 | number of inputs u8 | every u16 | state words u8 | the inputs (node
                    numbers, each EARLIER than this node) | the op's numbers
  crc32 u32         of everything before it (IEEE 802.3, the zlib one)
A coefficient is (count i32, shift u8), exactly control_fixed.coefficient's.

  image(prog, design_rev)   -> bytes                    refuses what the format cannot carry
  check(image, caps)        -> (code, words)            0 = this interpreter can run it; else why not. The C's ctl_vm_check.
  Machine(image)            the Python model of the interpreter: step_counts() from the BYTES alone
  Loader(caps)              the device's side of loading: begin / chunk / commit, the running program untouched until a
                            complete, checked program is committed, and commit refused while the loop is on
  parts(image, n)           the image cut into ControlProgramPart commands (the Polari object that carries it)
  C                         render_c(): `ctl_vm.h`, the interpreter and the loader. C99, integers only, no register, no
                            library call: the same text on every chip.

Capacities (CTL_VM_MAX_NODES, _STATE, _IMAGE, _IO, _SS) are STATED by the build from the board's memory; none has a
default. A program that needs more is refused at commit, by name.

Related concepts: control_fixed (the compiler and the integer reference); control_vm_firmware (the firmware project
around this, generated over the HAL for any chip the HAL answers for).
"""
import math
import struct
import zlib

from controlspace.custom import control_fixed as FX
from controlspace.custom import control_sim as CS

MAGIC = b'PCV\x01'
HEADER = 24
OPS = ('', 'in', 'sum', 'gain', 'pid', 'limit', 'rate_limit', 'lowpass', 'deadband', 'state_space', 'output')
OP = {k: i for i, k in enumerate(OPS) if k}
IN_KINDS = ('setpoint', 'measurement', 'feedforward')
STATE_WORDS = dict(pid=6, rate_limit=2, lowpass=2)          # a state_space block: one word per state
PID_HAS_D, PID_HAS_FILTER, PID_HI_INPUT = 1, 2, 4
CAPS = ('nodes', 'state', 'image', 'io', 'ss')
ERRORS = ('ok', 'too short', 'not a control program (magic)', 'length does not match', 'larger than this device holds',
          'checksum does not match', 'more nodes than this device holds', 'more state than this device holds',
          'more inputs or outputs than this device holds', 'a node record is malformed', 'unknown operation',
          'a node reads a node that is not before it', 'wrong number of inputs for the operation',
          'an input or output slot is wrong or used twice', 'a coefficient is out of range',
          'a state-space block is larger than this device holds', 'the state total does not match',
          'frac_bits out of range', 'the cycle does not match the nodes')
(E_OK, E_SHORT, E_MAGIC, E_LENGTH, E_IMAGE, E_CRC, E_NODES, E_STATE, E_IO, E_RECORD, E_OP, E_ORDER, E_ARITY, E_SLOT,
 E_COEF, E_SS, E_STATE_SUM, E_FRAC, E_CYCLE) = range(len(ERRORS))


def _i32(v):
    return struct.pack('<i', v)


def _coef(c):
    return struct.pack('<iB', c[0], c[1])


def image(prog, design_rev=0):
    """A compiled design (control_fixed.compile_design) as the bytes an interpreter runs."""
    us = prog['period_s'] * 1e6
    if abs(us - round(us)) > 1e-6 or not 1 <= round(us) < 2 ** 32:
        raise ValueError('period %r s is not a whole number of microseconds below 2^32' % prog['period_s'])
    if not isinstance(design_rev, int) or isinstance(design_rev, bool) or not 0 <= design_rev < 65536:
        raise ValueError('design revision %r: a whole number from 0 to 65535' % (design_rev,))
    order = prog['order']
    if len(order) > 255:
        raise ValueError('design %s has %d nodes; an image carries at most 255' % (prog['name'], len(order)))
    index = {n: i for i, n in enumerate(order)}
    body, words, cycle = b'', 0, 1
    for n in order:
        e = prog['nodes'][n]
        k = e['kind']
        op = 'in' if k in CS.INPUT_KINDS else k
        if op not in OP:
            raise ValueError("node '%s': kind '%s' has no interpreter operation" % (n, k))
        if not 1 <= e['every'] < 65536:
            raise ValueError("node '%s': every %r does not fit" % (n, e['every']))
        cycle = cycle * e['every'] // math.gcd(cycle, e['every'])
        x = [index[i] for i in e['inputs']]
        if any(i >= index[n] for i in x):
            raise ValueError("node '%s' reads a node that is not before it in the order" % n)
        st = STATE_WORDS.get(k, 0)
        if op == 'in':
            flags = (1 if 'lo' in e else 0) | (2 if 'hi' in e else 0)
            p = struct.pack('<BBB', prog['inputs'].index(n), IN_KINDS.index(k), flags) + _i32(e.get('lo', 0)) + _i32(e.get('hi', 0))
        elif op == 'sum':
            p = bytes(0 if t == 'add' else 1 for t in e['terms'])
        elif op == 'gain':
            p = _coef(e['k'])
        elif op == 'pid':
            flags = (PID_HAS_D if e['has_d'] else 0) | (PID_HAS_FILTER if 'd_a' in e else 0) | (PID_HI_INPUT if len(x) == 2 else 0)
            p = bytes([flags]) + _coef(e['kp']) + _coef(e['ki_dt']) + _coef(e['kd_dt']) + _coef(e.get('d_a', [0, 0])) \
                + _i32(e['out_min']) + _i32(e['out_max'])
        elif op == 'limit':
            p = _i32(e['lo']) + _i32(e['hi'])
        elif op == 'rate_limit':
            p = _i32(e['step'])
        elif op == 'lowpass':
            p = _coef(e['a'])
        elif op == 'deadband':
            p = _i32(e['half'])
        elif op == 'state_space':
            ns = len(e['a'])
            if ns > 255:
                raise ValueError("node '%s': %d states do not fit" % (n, ns))
            st = ns
            p = bytes([ns]) + b''.join(_coef(c) for r in e['a'] for c in r) + b''.join(_coef(c) for r in e['b'] for c in r) \
                + b''.join(_coef(c) for c in e['c']) + b''.join(_coef(c) for c in e['d']) + b''.join(_i32(v) for v in e['x0'])
        else:
            p = bytes([prog['outputs'].index(n)])
        if len(x) > 255 or st > 255:
            raise ValueError("node '%s' does not fit a record" % n)
        rec = struct.pack('<BBHB', OP[op], len(x), e['every'], st) + bytes(x) + p
        body += struct.pack('<H', len(rec) + 2) + rec
        words += st
    if cycle >= 2 ** 32 or words >= 65536:
        raise ValueError('design %s: its rates or its state do not fit an image' % prog['name'])
    total = HEADER + len(body) + 4
    if total >= 65536:
        raise ValueError('design %s: the image is %d bytes; at most 65535' % (prog['name'], total))
    head = MAGIC + struct.pack('<HBBBBHIHHI', total, prog['frac_bits'], len(order), len(prog['inputs']), len(prog['outputs']),
                               words, int(round(us)), design_rev, 0, cycle)
    return head + body + struct.pack('<I', zlib.crc32(head + body) & 0xFFFFFFFF)


def needs(img):
    """What a device must hold to run this image -> dict(nodes, state, image, io, ss)."""
    m = Machine(img)
    return dict(nodes=m.n_nodes, state=m.state_words, image=len(img), io=max(m.n_in, m.n_out),
                ss=max([r['ns'] for r in m.recs if r['op'] == 'state_space'] or [0]))


# ---------------------------------------------------------------- reading an image (the model of the C's check)

def _caps(caps):
    if caps is None:
        return None
    missing = [c for c in CAPS if not isinstance(caps.get(c), int) or isinstance(caps.get(c), bool) or caps[c] < 1]
    if missing:
        raise ValueError('state what the device holds: %s (whole numbers, no default)' % ', '.join(missing))
    return caps


def _read(img, caps=None):
    """-> (error code, header dict, records). The checks, in the order the C makes them."""
    caps = _caps(caps)
    if len(img) < HEADER + 4:
        return E_SHORT, None, None
    if img[:4] != MAGIC:
        return E_MAGIC, None, None
    total, F, nn, ni, no, words, us, rev, _z, cycle = struct.unpack('<HBBBBHIHHI', img[4:HEADER])
    if total != len(img):
        return E_LENGTH, None, None
    if caps and total > caps['image']:
        return E_IMAGE, None, None
    if struct.unpack('<I', img[-4:])[0] != zlib.crc32(img[:-4]) & 0xFFFFFFFF:
        return E_CRC, None, None
    if not 1 <= F <= 30:
        return E_FRAC, None, None
    if caps and nn > caps['nodes']:
        return E_NODES, None, None
    if caps and words > caps['state']:
        return E_STATE, None, None
    if caps and (ni > caps['io'] or no > caps['io']):
        return E_IO, None, None
    head = dict(frac_bits=F, nodes=nn, inputs=ni, outputs=no, state=words, period_us=us, design_rev=rev, cycle=cycle)
    recs, at, end, used, seen_in, seen_out, lcm = [], HEADER, len(img) - 4, 0, set(), set(), 1
    coef_at = []

    def coef(o):
        c, s = struct.unpack('<iB', img[o:o + 5])
        coef_at.append((c, s))
        return [c, s]

    for i in range(nn):
        if at + 7 > end:
            return E_RECORD, None, None
        ln, op, nx, every, st = struct.unpack('<HBBHB', img[at:at + 7])
        if ln < 7 + nx or at + ln > end or every < 1:
            return E_RECORD, None, None
        if not 1 <= op < len(OPS):
            return E_OP, None, None
        x = list(img[at + 7:at + 7 + nx])
        if any(j >= i for j in x):
            return E_ORDER, None, None
        o, k = at + 7 + nx, OPS[op]
        r = dict(op=k, x=x, every=every, st=st, at=used)
        arity = dict(gain=1, limit=1, rate_limit=1, lowpass=1, deadband=1, output=1).get(k)
        want_st = STATE_WORDS.get(k, 0)
        n_before = len(coef_at)
        if k == 'in':
            size, arity = 11, 0
            if ln == 7 + nx + size:
                r['slot'], r['kind'], r['flags'] = img[o], img[o + 1], img[o + 2]
                r['lo'], r['hi'] = struct.unpack('<ii', img[o + 3:o + 11])
        elif k == 'sum':
            size = nx
            r['signs'] = list(img[o:o + nx])
        elif k == 'gain':
            size = 5
        elif k == 'pid':
            size = 29
        elif k in ('limit',):
            size = 8
        elif k in ('rate_limit', 'deadband'):
            size = 4
        elif k == 'lowpass':
            size = 5
        elif k == 'state_space':
            if ln < 7 + nx + 1:
                return E_RECORD, None, None
            ns = img[o]
            if ns < 1 or nx < 1:
                return E_ARITY, None, None
            if caps and (ns > caps['ss'] or nx > caps['ss']):
                return E_SS, None, None
            size, want_st = 1 + 5 * (ns * ns + ns * nx + ns + nx) + 4 * ns, ns
            r['ns'] = ns
        else:
            size = 1
        if ln != 7 + nx + size:
            return E_RECORD, None, None
        if k == 'sum':
            if nx < 1 or any(s > 1 for s in r['signs']):
                return E_ARITY if nx < 1 else E_RECORD, None, None
        elif k == 'pid':
            r['flags'] = img[o]
            if r['flags'] > 7 or nx != (2 if r['flags'] & PID_HI_INPUT else 1):
                return E_ARITY, None, None
            r['kp'], r['ki_dt'], r['kd_dt'], r['d_a'] = coef(o + 1), coef(o + 6), coef(o + 11), coef(o + 16)
            r['out_min'], r['out_max'] = struct.unpack('<ii', img[o + 21:o + 29])
        elif k == 'state_space':
            q = o + 1
            r['a'] = [[coef(q + 5 * (a * ns + b)) for b in range(ns)] for a in range(ns)]
            q += 5 * ns * ns
            r['b'] = [[coef(q + 5 * (a * nx + b)) for b in range(nx)] for a in range(ns)]
            q += 5 * ns * nx
            r['c'] = [coef(q + 5 * b) for b in range(ns)]
            q += 5 * ns
            r['d'] = [coef(q + 5 * b) for b in range(nx)]
            q += 5 * nx
            r['x0'] = list(struct.unpack('<%di' % ns, img[q:q + 4 * ns]))
        elif k == 'gain':
            r['k'] = coef(o)
        elif k == 'lowpass':
            r['a'] = coef(o)
        elif k == 'limit':
            r['lo'], r['hi'] = struct.unpack('<ii', img[o:o + 8])
        elif k == 'rate_limit':
            r['step'] = struct.unpack('<i', img[o:o + 4])[0]
        elif k == 'deadband':
            r['half'] = struct.unpack('<i', img[o:o + 4])[0]
        elif k == 'output':
            r['slot'] = img[o]
        if arity is not None and nx != arity:
            return E_ARITY, None, None
        if k == 'in':
            if r['slot'] >= ni or r['slot'] in seen_in or r['kind'] >= len(IN_KINDS) or r['flags'] > 3:
                return E_SLOT, None, None
            seen_in.add(r['slot'])
        if k == 'output':
            if r['slot'] >= no or r['slot'] in seen_out:
                return E_SLOT, None, None
            seen_out.add(r['slot'])
        # the values a step relies on being the right way round (an honest compile never gives another; the board takes
        # any program whose CRC matches): a limit's low above its high, a PID's least output above its most, a rate
        # limit's step or a deadband's half width below 0 (which overflows 32 bits in the step, and flips the drive)
        if (k == 'limit' and r['lo'] > r['hi']) or (k == 'pid' and r['out_min'] > r['out_max']) \
                or (k == 'rate_limit' and r['step'] < 0) or (k == 'deadband' and r['half'] < 0):
            return E_COEF, None, None
        if any(s > 30 or abs(c) > FX.COEF_LIMIT for c, s in coef_at[n_before:]):
            return E_COEF, None, None
        if st != want_st:
            return E_RECORD, None, None
        used += st
        lcm = lcm * every // math.gcd(lcm, every)
        if lcm >= 2 ** 32:
            return E_CYCLE, None, None
        recs.append(r)
        at += ln
    if at != end:
        return E_RECORD, None, None
    if len(seen_in) != ni or len(seen_out) != no:
        return E_SLOT, None, None
    if used != words:
        return E_STATE_SUM, None, None
    if lcm != cycle:
        return E_CYCLE, None, None
    return E_OK, head, recs


def check(img, caps=None):
    """-> (code, words): 0 and 'ok' when an interpreter of these capacities can run the image."""
    code = _read(bytes(img), caps)[0]
    return code, ERRORS[code]


class Machine:
    """The Python model of the interpreter: it knows ONLY the image's bytes. step_counts() must equal
    control_fixed.FixedController's and the C's, bit for bit."""

    def __init__(self, img, caps=None):
        code, head, recs = _read(bytes(img), caps)
        if code:
            raise ValueError('not a program this interpreter runs: %s' % ERRORS[code])
        self.head, self.recs = head, recs
        self.n_nodes, self.n_in, self.n_out, self.state_words = head['nodes'], head['inputs'], head['outputs'], head['state']
        self.frac_bits, self.period_s, self.design_rev = head['frac_bits'], head['period_us'] / 1e6, head['design_rev']
        ins = sorted((r for r in recs if r['op'] == 'in'), key=lambda r: r['slot'])
        self.input_kinds = [IN_KINDS[r['kind']] for r in ins]
        self.input_limits = [(r['lo'] if r['flags'] & 1 else None, r['hi'] if r['flags'] & 2 else None) for r in ins]
        self.reset()

    def reset(self):
        self.st = [0] * self.state_words
        for r in self.recs:
            if r['op'] == 'state_space':
                self.st[r['at']:r['at'] + r['ns']] = r['x0']
        self.v = [0] * self.n_nodes
        self.ticks, self.overflow, self.saturated = 0, False, False

    def _sat(self, v):
        if v > FX.I32_MAX:
            self.overflow = True
            return FX.I32_MAX
        if v < -FX.I32_MAX:
            self.overflow = True
            return -FX.I32_MAX
        return v

    def _mul(self, c, x):
        return self._sat(FX.shift_round(c[0] * x, c[1]))

    def integral_out(self):
        """The integral part of the output, a count: what the pid that feeds the (first) output directly has built up.
        0 for a program with no such pid. As control_fixed.FixedController.integral_out. Changes nothing."""
        out = next(r for r in self.recs if r['op'] == 'output')
        r = self.recs[out['x'][0]]
        if r['op'] != 'pid':
            return 0
        a = r['at']
        acc = self.st[a] | (self.st[a + 1] << 32)
        if acc >= 1 << 63:
            acc -= 1 << 64
        return max(-FX.I32_MAX, min(FX.I32_MAX, FX.shift_round(r['ki_dt'][0] * acc, r['ki_dt'][1])))

    def step_counts(self, inputs):
        """inputs: the counts, in slot order. -> the outputs' counts, in slot order."""
        if len(inputs) != self.n_in or any(not isinstance(q, int) or abs(q) > FX.I32_MAX for q in inputs):
            raise ValueError('%d input counts, each 32 bits' % self.n_in)
        out, st, v, sat = [0] * self.n_out, self.st, self.v, False
        for i, r in enumerate(self.recs):
            k, a = r['op'], r['at']
            if r['every'] > 1 and self.ticks % r['every']:
                if k == 'output':
                    out[r['slot']] = v[i]
                continue
            x = [v[j] for j in r['x']]
            if k == 'in':
                y = inputs[r['slot']]
            elif k == 'sum':
                y = self._sat(sum(-xi if s else xi for s, xi in zip(r['signs'], x)))
            elif k == 'gain':
                y = self._mul(r['k'], x[0])
            elif k == 'pid':
                err, acc, dk = x[0], st[a] | (st[a + 1] << 32), 0
                if acc >= 1 << 63:
                    acc -= 1 << 64
                if r['flags'] & PID_HAS_D:
                    if st[a + 4]:
                        dk = self._mul(r['kd_dt'], self._sat(err - st[a + 2]))
                    if r['flags'] & PID_HAS_FILTER:
                        dk = self._sat(st[a + 3] + self._mul(r['d_a'], self._sat(dk - st[a + 3])))
                acc_try = acc + err
                if acc_try > FX.INTEGRAL_LIMIT:
                    acc_try, self.overflow = FX.INTEGRAL_LIMIT, True
                elif acc_try < -FX.INTEGRAL_LIMIT:
                    acc_try, self.overflow = -FX.INTEGRAL_LIMIT, True
                pk = self._mul(r['kp'], err)
                u = pk + self._mul(r['ki_dt'], acc_try) + dk
                hi = r['out_max']
                if r['flags'] & PID_HI_INPUT:
                    hi = max(min(hi, x[1]), r['out_min'])
                if not ((u > hi and err > 0) or (u < r['out_min'] and err < 0)):
                    acc = acc_try           # else the integral is held and the output is at the limit
                y = hi if u > hi else r['out_min'] if u < r['out_min'] else u
                st[a], st[a + 1] = acc & 0xFFFFFFFF, (acc >> 32) & 0xFFFFFFFF
                st[a + 2], st[a + 3], st[a + 4], st[a + 5] = err, dk, 1, int(y != u)
                sat = sat or y != u
            elif k == 'limit':
                y = min(max(x[0], r['lo']), r['hi'])
            elif k in ('rate_limit', 'lowpass'):
                prev = st[a] if st[a + 1] else x[0]
                d = x[0] - prev
                y = self._sat(prev + (min(max(d, -r['step']), r['step']) if k == 'rate_limit' else self._mul(r['a'], self._sat(d))))
                st[a], st[a + 1] = y, 1
            elif k == 'deadband':
                y = 0 if abs(x[0]) <= r['half'] else x[0] - (r['half'] if x[0] > 0 else -r['half'])
            elif k == 'state_space':
                xs = st[a:a + r['ns']]
                row = lambda cx, cu: self._sat(sum(self._mul(c, q) for c, q in zip(cx, xs) if c[0])
                                               + sum(self._mul(c, q) for c, q in zip(cu, x) if c[0]))
                y = row(r['c'], r['d'])
                st[a:a + r['ns']] = [row(ar, br) for ar, br in zip(r['a'], r['b'])]
            else:
                y = x[0]
                out[r['slot']] = y
            v[i] = y
        self.ticks = (self.ticks + 1) % self.head['cycle']
        self.saturated = sat or any(st[r['at'] + 5] for r in self.recs if r['op'] == 'pid')
        return out


# ---------------------------------------------------------------- the device's side of loading

RESULTS = ('ok', 'repeat', 'refused: the loop is on', 'refused: no load was begun', 'refused: larger than this device holds',
           'refused: not the next bytes', 'refused: past the stated length', 'refused: not complete', 'refused: the program')
R_OK, R_REPEAT, R_BUSY, R_NOT_BEGUN, R_TOO_LARGE, R_GAP, R_PAST, R_INCOMPLETE, R_PROGRAM = range(len(RESULTS))


class Loader:
    """What the device does with a program that arrives in parts (the model of the C's ctl_load_*).

    The running program is untouched until commit; commit is refused while the loop is on (the device's own half of
    the switching rule: a controller is changed at rest), when bytes are missing, or when the interpreter cannot run
    what arrived (`error`: why). A part that repeats bytes already taken is answered 'repeat' and changes nothing, so a
    sender that did not hear the answer can send it again."""

    def __init__(self, caps):
        self.caps = _caps(caps)
        self.active, self.machine = b'', None
        self.staging, self.total, self.error, self.loads = bytearray(), 0, 0, 0

    def begin(self, total):
        if total > self.caps['image'] or total < HEADER + 4:
            self.total = 0
            return R_TOO_LARGE
        self.staging, self.total = bytearray(), total
        return R_OK

    def chunk(self, offset, data):
        if not self.total:
            return R_NOT_BEGUN
        if offset + len(data) > self.total:
            return R_PAST
        if offset + len(data) <= len(self.staging):
            return R_REPEAT
        if offset != len(self.staging):
            return R_GAP
        self.staging += bytes(data)
        return R_OK

    def commit(self, loop_on):
        if loop_on:
            return R_BUSY
        if not self.total:
            return R_NOT_BEGUN
        if len(self.staging) != self.total:
            return R_INCOMPLETE
        self.error = _read(bytes(self.staging), self.caps)[0]
        if self.error:
            return R_PROGRAM
        self.active, self.machine = bytes(self.staging), Machine(bytes(self.staging), self.caps)
        self.staging, self.total, self.loads = bytearray(), 0, self.loads + 1
        return R_OK


# ---------------------------------------------------------------- the Polari object that carries a program

PART_CLASS = 'ControlProgramPart'
PART_MSG_TYPE = 2
PART_DATA_MAX = 48                    # bytes of program in one part (the standing codec's byte field holds 64)
#: cs-12c: keep, select, slot are the kept library's; cs-12d: use-core, use-program say which controller the loop runs
PART_STEPS = ('begin', 'data', 'commit', 'keep', 'select', 'slot', 'use-core', 'use-program')
#: a device's answer to a part: the Loader's RESULTS in their order, then what only the link can say
PART_RESULTS = ('ok', 'repeat', 'busy', 'not-begun', 'too-large', 'gap', 'past', 'incomplete', 'program', 'malformed',
                'storing', 'store-busy', 'no-slot', 'empty', 'damaged', 'store-failed', 'name-too-long',
                'faulted', 'no-program')
R_MALFORMED = len(RESULTS)
#: cs-12c, the kept library's own answers, after the loader's and 'malformed'
R_STORING, R_STORE_BUSY, R_NO_SLOT, R_EMPTY, R_DAMAGED, R_STORE_FAILED, R_NAME_LONG = range(R_MALFORMED + 1, R_MALFORMED + 8)
STORE_WORDS = ('being kept: the storage is being written', 'refused: a program is being kept (the storage is being written)',
               'refused: this board has no such slot', 'refused: the slot holds nothing',
               'refused: what the slot holds does not read back as it was kept (the running program is untouched)',
               'refused: a kept byte did not read back as written (the slot is left empty)',
               'refused: the design\'s name is longer than a slot keeps')
#: cs-12d, changing which controller runs
R_FAULTED, R_NO_PROGRAM = R_MALFORMED + 8, R_MALFORMED + 9
SOURCE_WORDS = ('refused: a fault is latched (a program\'s until a new program is committed or selected; the core\'s until restart)',
                'refused: the board holds no program')
#: why a program was refused (result 'program'): none, then ERRORS[1:] in their order, then the loop's own reasons
ERROR_LABELS = ('too-short', 'magic', 'length', 'image-too-large', 'checksum', 'nodes', 'state', 'io', 'record', 'operation',
                'order', 'arity', 'slot', 'coefficient', 'state-space', 'state-total', 'frac-bits', 'cycle')
LOOP_REASONS = ('loop-shape', 'loop-frac-bits', 'loop-period')
PART_REASONS = ('none',) + ERROR_LABELS + LOOP_REASONS
assert len(PART_RESULTS) == len(RESULTS) + 1 + len(STORE_WORDS) + len(SOURCE_WORDS) and len(ERROR_LABELS) == len(ERRORS) - 1
PART_ENUMS = {'step': list(PART_STEPS), 'result': list(PART_RESULTS), 'reason': list(PART_REASONS)}


def reason_label(error, loop_reason=0):
    """The `reason` word of an interpreter error code (ERRORS) or a loop's own refusal (1..len(LOOP_REASONS))."""
    return PART_REASONS[error] if error else PART_REASONS[len(ERRORS) - 1 + loop_reason] if loop_reason else PART_REASONS[0]
#: (field, type, meaning): the fields of the ControlProgramPart class, exactly
PART_FIELDS = (
    ('name', 'str', 'the loop\'s name on its device (the Push match key)'),
    ('command_id', 'int', 'the number of this part as a command (1..65535); answered by number like any command'),
    ('design', 'str', 'the ControlDesign the program was compiled from'),
    ('design_rev', 'int', 'that design\'s revision'),
    ('step', 'str', ' | '.join(PART_STEPS)),
    ('total', 'int', 'begin: the length of the whole program in bytes'),
    ('offset', 'int', 'data: where these bytes go in the program'),
    ('data', 'bytes', 'data: the bytes'),
    ('result', 'str', 'UP only, the device\'s answer to the part numbered command_id: ' + ' | '.join(PART_RESULTS)),
    ('reason', 'str', 'UP only, with result program: why this device cannot run it (' + ' | '.join(PART_REASONS) + ')'),
    ('slot', 'int', 'keep | select | slot: which slot of the device\'s kept library (from 0)'),
)


def part_snapshot():
    kind = {'str': dict(dominantType='str', dominantAffinity='TEXT'), 'int': dict(dominantType='int', dominantAffinity='INTEGER'),
            'bytes': dict(dominantType='bytes', dominantAffinity='BLOB')}
    return {f[0]: dict(kind[f[1]]) for f in PART_FIELDS}


def part_spec():
    """The wire spec of ControlProgramPart, from the framework's own rules (never written by hand)."""
    from grpcbridge.custom import proto_gen, wire_contract
    return wire_contract.spec(PART_CLASS, proto_gen.merge_field_map(part_snapshot()), enums=PART_ENUMS)


def parts(img, loop_name, design, design_rev, first_command_id, size=PART_DATA_MAX, slot=None):
    """An image as the ControlProgramPart commands that carry it, in order: begin, the data, then commit (run it now) or,
    with `slot`, keep (store it in that slot of the device's kept library; it is run later by a select)."""
    if not 1 <= size <= PART_DATA_MAX:
        raise ValueError('a part carries 1 to %d bytes' % PART_DATA_MAX)
    base = dict(name=loop_name, design=design, design_rev=design_rev)
    out = [dict(base, step='begin', total=len(img))]
    out += [dict(base, step='data', offset=o, data=bytes(img[o:o + size])) for o in range(0, len(img), size)]
    out.append(dict(base, step='commit') if slot is None else dict(base, step='keep', slot=slot))
    if first_command_id < 1 or first_command_id + len(out) - 1 > 65535:
        raise ValueError('command numbers %d.. do not fit 1..65535' % first_command_id)
    return [dict(p, command_id=first_command_id + i) for i, p in enumerate(out)]


def take_part(loader, part, loop_on):
    """What a device does with one part -> a Loader result code."""
    if part['step'] == 'begin':
        return loader.begin(part['total'])
    if part['step'] == 'data':
        return loader.chunk(part['offset'], part['data'])
    if part['step'] == 'commit':
        return loader.commit(loop_on)
    return R_NOT_BEGUN


# ---------------------------------------------------------------- the C

C_VM = r'''
/* ---- reading the image: byte by byte, so the chip's byte order and alignment do not matter ---- */
static uint16_t ctl_vm_u16(const uint8_t *p) { return (uint16_t)((uint16_t)p[0] | ((uint16_t)p[1] << 8)); }
static uint32_t ctl_vm_u32(const uint8_t *p)
{
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}
/* a 32-bit two's complement word as a signed value, without relying on how the compiler converts */
static int32_t ctl_vm_signed(uint32_t u)
{
    return (u & 0x80000000UL) ? (int32_t)(-(int64_t)((~u + 1UL) & 0xFFFFFFFFUL)) : (int32_t)u;
}
static int32_t ctl_vm_i32(const uint8_t *p) { return ctl_vm_signed(ctl_vm_u32(p)); }
static uint32_t ctl_vm_word(int32_t v) { return (uint32_t)v; }

static uint32_t ctl_vm_crc(const uint8_t *p, uint16_t n)
{
    uint32_t c = 0xFFFFFFFFUL;
    uint16_t i; uint8_t b;
    for (i = 0; i < n; i++) {
        c ^= p[i];
        for (b = 0; b < 8u; b++) c = (c & 1UL) ? (c >> 1) ^ 0xEDB88320UL : (c >> 1);
    }
    return c ^ 0xFFFFFFFFUL;
}

typedef struct {
    const uint8_t *img;                 /* the program being run; 0 = none */
    int32_t v[CTL_VM_MAX_NODES];        /* each node's value this period (a slower node's value is held here) */
    int32_t st[CTL_VM_MAX_STATE];       /* the blocks' own state */
    uint32_t ticks, cycle;
    uint8_t overflow, saturated, n_nodes, n_in, n_out, frac_bits;
} ctl_vm_t;

static uint8_t ctl_vm_coef_ok(const uint8_t *p)
{
    const int32_t c = ctl_vm_i32(p);
    return (uint8_t)(p[4] <= 30u && c <= (int32_t)1073741824L && c >= -(int32_t)1073741824L);
}

static uint32_t ctl_vm_gcd(uint32_t a, uint32_t b)
{
    while (b != 0UL) { const uint32_t t = a % b; a = b; b = t; }
    return a;
}

/* can this interpreter run the image? 0 = yes; else the reason (CTL_VM_E_*). Everything ctl_vm_step relies on is
 * checked HERE, once, so the step itself checks nothing. */
static uint8_t ctl_vm_check(const uint8_t *img, uint16_t len)
{
    uint16_t at = CTL_VM_HEADER, end, used = 0, words, i;
    uint8_t nn, ni, no, in_seen[CTL_VM_MAX_IO], out_seen[CTL_VM_MAX_IO];
    uint32_t lcm = 1UL;
    if (len < (uint16_t)(CTL_VM_HEADER + 4u)) return CTL_VM_E_SHORT;
    if (img[0] != (uint8_t)'P' || img[1] != (uint8_t)'C' || img[2] != (uint8_t)'V' || img[3] != 1u) return CTL_VM_E_MAGIC;
    if (ctl_vm_u16(img + 4) != len) return CTL_VM_E_LENGTH;
    if (len > (uint16_t)CTL_VM_MAX_IMAGE) return CTL_VM_E_IMAGE;
    end = (uint16_t)(len - 4u);
    if (ctl_vm_u32(img + end) != ctl_vm_crc(img, end)) return CTL_VM_E_CRC;
    if (img[6] < 1u || img[6] > 30u) return CTL_VM_E_FRAC;
    nn = img[7]; ni = img[8]; no = img[9]; words = ctl_vm_u16(img + 10);
    if (nn > (uint8_t)CTL_VM_MAX_NODES) return CTL_VM_E_NODES;
    if (words > (uint16_t)CTL_VM_MAX_STATE) return CTL_VM_E_STATE;
    if (ni > (uint8_t)CTL_VM_MAX_IO || no > (uint8_t)CTL_VM_MAX_IO) return CTL_VM_E_IO;
    for (i = 0; i < (uint16_t)CTL_VM_MAX_IO; i++) { in_seen[i] = 0; out_seen[i] = 0; }
    for (i = 0; i < nn; i++) {
        uint16_t ln, every, size, want = 0, o, j;
        uint8_t op, nx, st, arity = 255u, ncoef = 0;
        if ((uint32_t)at + 7u > end) return CTL_VM_E_RECORD;
        ln = ctl_vm_u16(img + at); op = img[at + 2u]; nx = img[at + 3u]; every = ctl_vm_u16(img + at + 4u); st = img[at + 6u];
        if (ln < (uint16_t)(7u + nx) || (uint32_t)at + ln > end || every < 1u) return CTL_VM_E_RECORD;
        if (op < 1u || op > CTL_VM_OP_OUT) return CTL_VM_E_OP;
        for (j = 0; j < nx; j++) if (img[at + 7u + j] >= i) return CTL_VM_E_ORDER;
        o = (uint16_t)(at + 7u + nx);
        switch (op) {
        case CTL_VM_OP_IN: size = 11u; arity = 0; break;
        case CTL_VM_OP_SUM: size = nx; break;
        case CTL_VM_OP_GAIN: size = 5u; arity = 1; ncoef = 1; break;
        case CTL_VM_OP_PID: size = 29u; want = 6u; break;
        case CTL_VM_OP_LIMIT: size = 8u; arity = 1; break;
        case CTL_VM_OP_RATE: size = 4u; arity = 1; want = 2u; break;
        case CTL_VM_OP_LOWPASS: size = 5u; arity = 1; want = 2u; ncoef = 1; break;
        case CTL_VM_OP_DEADBAND: size = 4u; arity = 1; break;
        case CTL_VM_OP_SS:
            if (ln < (uint16_t)(8u + nx)) return CTL_VM_E_RECORD;
            want = img[o];
            if (want < 1u || nx < 1u) return CTL_VM_E_ARITY;
            if (want > (uint16_t)CTL_VM_MAX_SS || nx > (uint8_t)CTL_VM_MAX_SS) return CTL_VM_E_SS;
            size = (uint16_t)(1u + 5u * (want * want + want * nx + want + nx) + 4u * want);
            break;
        default: size = 1u; arity = 1; break;
        }
        if (ln != (uint16_t)(7u + nx + size)) return CTL_VM_E_RECORD;
        if (op == CTL_VM_OP_SUM) {
            if (nx < 1u) return CTL_VM_E_ARITY;
            for (j = 0; j < nx; j++) if (img[o + j] > 1u) return CTL_VM_E_RECORD;
        } else if (op == CTL_VM_OP_PID) {
            if (img[o] > 7u || nx != ((img[o] & CTL_VM_PID_HI_INPUT) ? 2u : 1u)) return CTL_VM_E_ARITY;
            for (j = 0; j < 4u; j++) if (!ctl_vm_coef_ok(img + o + 1u + 5u * j)) return CTL_VM_E_COEF;
        } else if (op == CTL_VM_OP_SS) {
            const uint16_t n = (uint16_t)(want * want + want * nx + want + nx);
            for (j = 0; j < n; j++) if (!ctl_vm_coef_ok(img + o + 1u + 5u * j)) return CTL_VM_E_COEF;
        }
        if (arity != 255u && nx != arity) return CTL_VM_E_ARITY;
        if (op == CTL_VM_OP_IN) {
            if (img[o] >= ni || in_seen[img[o]] || img[o + 1u] > 2u || img[o + 2u] > 3u) return CTL_VM_E_SLOT;
            in_seen[img[o]] = 1;
        }
        if (op == CTL_VM_OP_OUT) {
            if (img[o] >= no || out_seen[img[o]]) return CTL_VM_E_SLOT;
            out_seen[img[o]] = 1;
        }
        /* the values a step relies on being the right way round: a limit's low above its high, a PID's least output
         * above its most, a rate limit's step or a deadband's half width below 0 (which overflows in the step) */
        if (op == CTL_VM_OP_LIMIT && ctl_vm_i32(img + o) > ctl_vm_i32(img + o + 4u)) return CTL_VM_E_COEF;
        if (op == CTL_VM_OP_PID && ctl_vm_i32(img + o + 21u) > ctl_vm_i32(img + o + 25u)) return CTL_VM_E_COEF;
        if ((op == CTL_VM_OP_RATE || op == CTL_VM_OP_DEADBAND) && ctl_vm_i32(img + o) < 0) return CTL_VM_E_COEF;
        if (ncoef && !ctl_vm_coef_ok(img + o)) return CTL_VM_E_COEF;
        if (st != want) return CTL_VM_E_RECORD;
        used = (uint16_t)(used + st);
        {
            const uint64_t m = (uint64_t)lcm / ctl_vm_gcd(lcm, every) * every;
            if (m >= (uint64_t)4294967296ULL) return CTL_VM_E_CYCLE;
            lcm = (uint32_t)m;
        }
        at = (uint16_t)(at + ln);
    }
    if (at != end) return CTL_VM_E_RECORD;
    for (i = 0; i < ni; i++) if (!in_seen[i]) return CTL_VM_E_SLOT;
    for (i = 0; i < no; i++) if (!out_seen[i]) return CTL_VM_E_SLOT;
    if (used != words) return CTL_VM_E_STATE_SUM;
    if (lcm != ctl_vm_u32(img + 20)) return CTL_VM_E_CYCLE;
    return CTL_VM_E_OK;
}

/* start a CHECKED image from rest: every block's state empty, a state-space block at its stated start */
static void ctl_vm_reset(ctl_vm_t *vm, const uint8_t *img)
{
    uint16_t at = CTL_VM_HEADER, a = 0, i, j;
    vm->img = img; vm->ticks = 0; vm->overflow = 0; vm->saturated = 0;
    vm->frac_bits = img[6]; vm->n_nodes = img[7]; vm->n_in = img[8]; vm->n_out = img[9]; vm->cycle = ctl_vm_u32(img + 20);
    for (i = 0; i < (uint16_t)CTL_VM_MAX_STATE; i++) vm->st[i] = 0;
    for (i = 0; i < (uint16_t)CTL_VM_MAX_NODES; i++) vm->v[i] = 0;
    for (i = 0; i < vm->n_nodes; i++) {
        const uint8_t nx = img[at + 3u], st = img[at + 6u];
        if (img[at + 2u] == CTL_VM_OP_SS) {
            const uint16_t x0 = (uint16_t)(at + 8u + nx + 5u * ((uint16_t)st * st + (uint16_t)st * nx + st + nx));
            for (j = 0; j < st; j++) vm->st[a + j] = ctl_vm_i32(img + x0 + 4u * j);
        }
        a = (uint16_t)(a + st);
        at = (uint16_t)(at + ctl_vm_u16(img + at));
    }
}

/* an input of a CHECKED image by its slot: its kind and its stated limits in counts. 1 = there is such an input */
static uint8_t ctl_vm_input(const uint8_t *img, uint8_t slot, uint8_t *kind, int32_t *lo, uint8_t *has_lo, int32_t *hi, uint8_t *has_hi)
{
    uint16_t at = CTL_VM_HEADER;
    uint8_t i;
    for (i = 0; i < img[7]; i++) {
        const uint8_t *r = img + at;
        if (r[2] == CTL_VM_OP_IN && r[7] == slot) {
            *kind = r[8]; *has_lo = (uint8_t)(r[9] & 1u); *has_hi = (uint8_t)((r[9] >> 1) & 1u);
            *lo = ctl_vm_i32(r + 10); *hi = ctl_vm_i32(r + 14);
            return 1;
        }
        at = (uint16_t)(at + ctl_vm_u16(r));
    }
    return 0;
}

#define CTL_VM_MUL(p, x) ctl_mul(ctl_vm_i32(p), (p)[4], (x), &vm->overflow)

/* one control period: in[] and out[] are counts, in slot order. Returns the overflow flag (sticky until reset). */
static uint8_t ctl_vm_step(ctl_vm_t *vm, const int32_t *in, int32_t *out)
{
    const uint8_t *r = vm->img + CTL_VM_HEADER;
    int32_t *s = vm->st;
    uint8_t i, sat = 0;
    for (i = 0; i < vm->n_nodes; i++) {
        const uint8_t op = r[2], nx = r[3], st = r[6];
        const uint16_t every = ctl_vm_u16(r + 4);
        const uint8_t *xi = r + 7, *p = r + 7 + nx;
        int32_t y = vm->v[i];
        if (!(every > 1u && (vm->ticks % every) != 0UL)) {
            const int32_t x0 = nx ? vm->v[xi[0]] : 0;
            switch (op) {
            case CTL_VM_OP_IN: y = in[p[0]]; break;
            case CTL_VM_OP_SUM: {
                int64_t acc = 0; uint8_t j;
                for (j = 0; j < nx; j++) acc += p[j] ? -(int64_t)vm->v[xi[j]] : (int64_t)vm->v[xi[j]];
                y = ctl_sat(acc, &vm->overflow);
                break; }
            case CTL_VM_OP_GAIN: y = CTL_VM_MUL(p, x0); break;
            case CTL_VM_OP_PID: {
                const int32_t err = x0, out_min = ctl_vm_i32(p + 21);
                int64_t acc = (int64_t)s[1] * (int64_t)4294967296LL + (int64_t)ctl_vm_word(s[0]), acc_try, u;   /* the integral: two words */
                int32_t dk = 0, pk, hi = ctl_vm_i32(p + 25);
                if (p[0] & CTL_VM_PID_HAS_D) {
                    if (s[4]) dk = CTL_VM_MUL(p + 11, ctl_sat((int64_t)err - s[2], &vm->overflow));
                    if (p[0] & CTL_VM_PID_HAS_FILTER)
                        dk = ctl_sat((int64_t)s[3] + CTL_VM_MUL(p + 16, ctl_sat((int64_t)dk - s[3], &vm->overflow)), &vm->overflow);
                }
                acc_try = acc + err;
                if (acc_try > (int64_t)4294967296LL) { acc_try = (int64_t)4294967296LL; vm->overflow = 1; }
                else if (acc_try < -(int64_t)4294967296LL) { acc_try = -(int64_t)4294967296LL; vm->overflow = 1; }
                pk = CTL_VM_MUL(p + 1, err);
                u = (int64_t)pk + CTL_VM_MUL(p + 6, acc_try) + dk;
                if (p[0] & CTL_VM_PID_HI_INPUT) {
                    const int32_t lim = vm->v[xi[1]];
                    if (lim < hi) hi = lim;
                    if (hi < out_min) hi = out_min;
                }
                if (!((u > (int64_t)hi && err > 0) || (u < (int64_t)out_min && err < 0))) {
                    acc = acc_try;      /* else the integral is held and the output is at the limit */
                }
                y = (u > (int64_t)hi) ? hi : (u < (int64_t)out_min) ? out_min : (int32_t)u;
                {
                    const int64_t high = (acc >= 0) ? acc / (int64_t)4294967296LL : -((-acc + (int64_t)4294967295LL) / (int64_t)4294967296LL);
                    s[1] = (int32_t)high;                                              /* floor(acc / 2^32): -1, 0 or 1 */
                    s[0] = ctl_vm_signed((uint32_t)(acc - high * (int64_t)4294967296LL));
                }
                s[2] = err; s[3] = dk; s[4] = 1; s[5] = (int32_t)((int64_t)y != u);
                break; }
            case CTL_VM_OP_LIMIT: {
                const int32_t lo = ctl_vm_i32(p), hi = ctl_vm_i32(p + 4);
                y = (x0 < lo) ? lo : (x0 > hi) ? hi : x0;
                break; }
            case CTL_VM_OP_RATE: case CTL_VM_OP_LOWPASS: {
                const int32_t prev = s[1] ? s[0] : x0;
                const int64_t d = (int64_t)x0 - prev;
                if (op == CTL_VM_OP_RATE) {
                    const int64_t step = ctl_vm_i32(p);
                    y = ctl_sat((int64_t)prev + ((d > step) ? step : (d < -step) ? -step : d), &vm->overflow);
                } else {
                    y = ctl_sat((int64_t)prev + CTL_VM_MUL(p, ctl_sat(d, &vm->overflow)), &vm->overflow);
                }
                s[0] = y; s[1] = 1;
                break; }
            case CTL_VM_OP_DEADBAND: {
                const int32_t h = ctl_vm_i32(p);
                y = (x0 > h) ? x0 - h : (x0 < -h) ? x0 + h : 0;
                break; }
            case CTL_VM_OP_SS: {
                const uint8_t ns = p[0];
                const uint8_t *a = p + 1, *b = a + 5u * ((uint16_t)ns * ns), *c = b + 5u * ((uint16_t)ns * nx), *d = c + 5u * ns;
                int32_t nxt[CTL_VM_MAX_SS];
                uint8_t q, j;
                for (q = 0; q <= ns; q++) {              /* q = ns: the output row (c, d) */
                    const uint8_t *cx = (q < ns) ? a + 5u * ((uint16_t)q * ns) : c;
                    const uint8_t *cu = (q < ns) ? b + 5u * ((uint16_t)q * nx) : d;
                    int64_t acc = 0;
                    for (j = 0; j < ns; j++) if (ctl_vm_i32(cx + 5u * j) != 0) acc += CTL_VM_MUL(cx + 5u * j, s[j]);
                    for (j = 0; j < nx; j++) if (ctl_vm_i32(cu + 5u * j) != 0) acc += CTL_VM_MUL(cu + 5u * j, vm->v[xi[j]]);
                    if (q < ns) nxt[q] = ctl_sat(acc, &vm->overflow);
                    else y = ctl_sat(acc, &vm->overflow);
                }
                for (j = 0; j < ns; j++) s[j] = nxt[j];
                break; }
            default: y = x0; break;
            }
            vm->v[i] = y;
        }
        if (op == CTL_VM_OP_PID && s[5]) sat = 1;
        if (op == CTL_VM_OP_OUT) out[p[0]] = y;
        s += st;
        r += ctl_vm_u16(r);
    }
    if (++vm->ticks >= vm->cycle) vm->ticks = 0;
    vm->saturated = sat;
    return vm->overflow;
}

/* ---- loading a program in parts. The running one is untouched until a complete, checked one is committed. ---- */
typedef struct {
    ctl_vm_t vm;
    uint8_t active[CTL_VM_MAX_IMAGE], staging[CTL_VM_MAX_IMAGE];
    uint16_t total, got;
    uint8_t have, error;
} ctl_load_t;

static void ctl_load_init(ctl_load_t *L) { L->total = 0; L->got = 0; L->have = 0; L->error = 0; L->vm.img = 0; }

static uint8_t ctl_load_begin(ctl_load_t *L, uint32_t total)
{
    if (total > (uint32_t)CTL_VM_MAX_IMAGE || total < (uint32_t)(CTL_VM_HEADER + 4u)) { L->total = 0; return CTL_LOAD_TOO_LARGE; }
    L->total = (uint16_t)total; L->got = 0;
    return CTL_LOAD_OK;
}

static uint8_t ctl_load_chunk(ctl_load_t *L, uint32_t offset, const uint8_t *data, uint16_t n)
{
    uint16_t i;
    if (!L->total) return CTL_LOAD_NOT_BEGUN;
    if (offset > (uint32_t)L->total || n > (uint32_t)L->total - offset) return CTL_LOAD_PAST;   /* offset + n may wrap */
    if (offset + n <= (uint32_t)L->got) return CTL_LOAD_REPEAT;
    if (offset != (uint32_t)L->got) return CTL_LOAD_GAP;
    for (i = 0; i < n; i++) L->staging[L->got + i] = data[i];
    L->got = (uint16_t)(L->got + n);
    return CTL_LOAD_OK;
}

static uint8_t ctl_load_commit(ctl_load_t *L, uint8_t loop_on)
{
    uint16_t i;
    if (loop_on) return CTL_LOAD_BUSY;
    if (!L->total) return CTL_LOAD_NOT_BEGUN;
    if (L->got != L->total) return CTL_LOAD_INCOMPLETE;
    L->error = ctl_vm_check(L->staging, L->total);
    if (L->error) return CTL_LOAD_PROGRAM;
    for (i = 0; i < L->total; i++) L->active[i] = L->staging[i];
    ctl_vm_reset(&L->vm, L->active);
    L->have = 1; L->total = 0; L->got = 0;
    return CTL_LOAD_OK;
}
'''


def render_c():
    """`ctl_vm.h`: the interpreter and the loader. The build states CTL_VM_MAX_* before including it."""
    L = ['/* GENERATED by controlspace.custom.control_vm. Do not edit.',
         ' * The interpreter of control programs (images of no-code control designs) and their loader.',
         ' * C99, integers only, no register and no library call: the same text on every chip. */',
         '#ifndef CTL_VM_H', '#define CTL_VM_H']
    for c in CAPS:
        L += ['#ifndef CTL_VM_MAX_%s' % c.upper(), '#error "state CTL_VM_MAX_%s for this board (no default)"' % c.upper(), '#endif']
    L += ['#if CTL_VM_MAX_SS > 60 || CTL_VM_MAX_NODES > 255 || CTL_VM_MAX_IO > 255',
          '#error "CTL_VM_MAX_SS at most 60, CTL_VM_MAX_NODES and CTL_VM_MAX_IO at most 255 (the record sizes are 16 bits)"', '#endif']
    L.append(FX.C_PRELUDE.strip('\n'))
    L.append('#define CTL_VM_HEADER %du' % HEADER)
    names = dict(in_='IN', sum='SUM', gain='GAIN', pid='PID', limit='LIMIT', rate_limit='RATE', lowpass='LOWPASS',
                 deadband='DEADBAND', state_space='SS', output='OUT')
    for k, i in sorted(OP.items(), key=lambda kv: kv[1]):
        L.append('#define CTL_VM_OP_%s %du' % (names['in_' if k == 'in' else k], i))
    L += ['#define CTL_VM_PID_HAS_D %du' % PID_HAS_D, '#define CTL_VM_PID_HAS_FILTER %du' % PID_HAS_FILTER,
          '#define CTL_VM_PID_HI_INPUT %du' % PID_HI_INPUT]
    for i, n in enumerate(('OK', 'SHORT', 'MAGIC', 'LENGTH', 'IMAGE', 'CRC', 'NODES', 'STATE', 'IO', 'RECORD', 'OP', 'ORDER', 'ARITY',
                           'SLOT', 'COEF', 'SS', 'STATE_SUM', 'FRAC', 'CYCLE')):
        L.append('#define CTL_VM_E_%s %du  /* %s */' % (n, i, ERRORS[i]))
    for i, n in enumerate(('OK', 'REPEAT', 'BUSY', 'NOT_BEGUN', 'TOO_LARGE', 'GAP', 'PAST', 'INCOMPLETE', 'PROGRAM')):
        L.append('#define CTL_LOAD_%s %du  /* %s */' % (n, i, RESULTS[i]))
    return '\n'.join(L) + '\n' + C_VM.strip('\n') + '\n\n#endif\n'
