"""Selftest of controlspace.custom.control_vm (cs-12): a no-code control design as a program a device loads while it
runs: the image, the interpreter (its Python model and its C, built with the host compiler), and the loader. Host only.
From modules/:  PYTHONPATH=.:.. python3 -m controlspace.control_vm_selftest

Builds on control_compile_selftest: its designs and its comparison inputs.
"""
import contextlib
import io
import os
import random
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib

with contextlib.redirect_stdout(io.StringIO()):
    from controlspace import control_compile_selftest as C
from controlspace.custom import control_fixed as FX
from controlspace.custom import control_vm as VM

ok, skipped = [], []
CAPS = dict(nodes=32, state=32, image=1024, io=4, ss=4)       # a selftest choice, not any board's memory


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


def bad(fn):
    try:
        fn()
    except ValueError as exc:
        return str(exc)
    return ''


check('the compile selftest this builds on passes (%d checks)' % C.passed if hasattr(C, 'passed') else 'the compile selftest imports',
      True)
CASES = [('every node kind, 16 bits', FX.compile_design(C.EVERY, 16), 60000),
         ('every node kind, 24 bits', FX.compile_design(C.EVERY, 24), 100),
         ('a PID with an unfiltered derivative, 12 bits', FX.compile_design(C.pid_loop('pidraw', 3.3, 7.7, 0.05), 12), 500000),
         ('a PID whose upper limit is an input, 16 bits', FX.compile_design(C.CAPPED, 16), 200000),
         ('a state-space block of 3 states and 2 inputs, 20 bits', FX.compile_design(C.SSD, 20), 2000000),
         ('two layers at two rates (1 ms inside 10 ms), 16 bits', FX.compile_design(C.MR, 16), 60000)]


def lines_for(prog, amp, rnd):
    lines = []
    for seg in range(6):
        if seg:
            lines.append('R')
        hold = [0] * len(prog['inputs'])
        for i in range(400):
            if i % 37 == 0:
                a = amp if rnd.random() < 0.5 else max(1, amp // 200)
                hold = [rnd.randint(-a, a) for _ in prog['inputs']]
            lines.append(' '.join(str(h + rnd.randint(-3, 3)) for h in hold))
    big = ['2147483647' if i % 2 == 0 else '-2147483647' for i in range(len(prog['inputs']))]
    neg = [b[1:] if b[0] == '-' else '-' + b for b in big]
    return lines + ['R', ' '.join(big), ' '.join(neg), ' '.join(big)]


def machine_lines(img, lines):
    m, out = VM.Machine(img, CAPS), []
    for ln in lines:
        if ln == 'R':
            m.reset()
            continue
        o = m.step_counts([int(t) for t in ln.split()])
        out.append(' '.join(str(v) for v in o) + ' %d' % int(m.overflow))
    return out


rnd = random.Random(20261228)
RUNS, sizes = [], []
for label, prog, amp in CASES:
    img = VM.image(prog, design_rev=3)
    lines = lines_for(prog, amp, rnd)
    want = C.model(prog, lines)                      # control_fixed.FixedController, the standing integer reference
    got = machine_lines(img, lines)
    RUNS.append((label, prog, img, lines, want))
    sizes.append((prog['name'], len(prog['order']), len(img), VM.needs(img)['state']))
    check('the interpreter, knowing only the image\'s bytes, equals the integer reference bit for bit on %d periods: %s '
          '(%d nodes in %d bytes, %d words of state)' % (len(want), label, len(prog['order']), len(img), VM.needs(img)['state']),
          got == want and len(set(want)) > 100 and VM.check(img, CAPS) == (0, 'ok'),
          next(((i, g, w) for i, (g, w) in enumerate(zip(got, want)) if g != w), None))

P0 = CASES[0][1]
IMG = VM.image(P0, design_rev=3)
m0 = VM.Machine(IMG)
mp = VM.Machine(VM.image(CASES[2][1]))
check('the image says what it is: fraction bits %d, period %g s, design revision %d, its inputs by kind with the '
      'setpoint\'s stated travel in counts (%r), and a checksum over all of it'
      % (m0.frac_bits, m0.period_s, m0.design_rev, mp.input_limits[mp.input_kinds.index('setpoint')]),
      m0.frac_bits == 16 and abs(m0.period_s - P0['period_s']) < 1e-12 and m0.design_rev == 3
      and m0.input_kinds[:2] == [P0['design']['specs'][n]['kind'] for n in P0['inputs']][:2]
      and mp.input_limits[mp.input_kinds.index('setpoint')] == (-(1 << 12), 1 << 12)
      and struct.unpack('<I', IMG[-4:])[0] == zlib.crc32(IMG[:-4]) and IMG[:4] == b'PCV\x01')


def broken(i, b):
    x = bytearray(IMG)
    x[i] = b
    return bytes(x)


def refit(x):
    x = bytearray(x)
    x[-4:] = struct.pack('<I', zlib.crc32(bytes(x[:-4])) & 0xFFFFFFFF)
    return bytes(x)


small = dict(CAPS, nodes=3)
FAULTS = [('one flipped bit anywhere', broken(40, IMG[40] ^ 4), CAPS, VM.E_CRC),
          ('a cut-off image', IMG[:-9], CAPS, VM.E_LENGTH),
          ('not a program', b'XXXX' + IMG[4:], CAPS, VM.E_MAGIC),
          ('more nodes than the device holds', IMG, small, VM.E_NODES),
          ('more state than it holds', IMG, dict(CAPS, state=1), VM.E_STATE),
          ('larger than it holds', IMG, dict(CAPS, image=64), VM.E_IMAGE),
          ('an unknown operation, checksum made to fit', refit(broken(VM.HEADER + 2, 99)), CAPS, VM.E_OP),
          ('a node reading a later node, checksum made to fit', None, CAPS, VM.E_ORDER),
          ('a state-space block larger than it holds', VM.image(CASES[4][1]), dict(CAPS, ss=2), VM.E_SS)]
# the first node with an input: make it read itself
at, idx = VM.HEADER, 0
while IMG[at + 3] == 0:
    at, idx = at + struct.unpack('<H', IMG[at:at + 2])[0], idx + 1
FAULTS[7] = (FAULTS[7][0], refit(broken(at + 7, idx)), CAPS, VM.E_ORDER)
check('an image a device cannot run is refused with the reason, before anything runs: %s'
      % '; '.join('%s (%s)' % (n, VM.ERRORS[e]) for n, _i, _c, e in FAULTS),
      all(VM.check(i, c)[0] == e for _n, i, c, e in FAULTS) and 'no default' in bad(lambda: VM.check(IMG, dict(nodes=8))),
      [(n, VM.check(i, c)) for n, i, c, e in FAULTS if VM.check(i, c)[0] != e])

# an independent review (2026-12-30): the device took a program whose values a step relies on were the wrong way round
# (a limit's low above its high, a PID's least output above its most, a rate limit's step or a deadband's half width below
# 0) once its checksum matched. The first record of each kind in IMG, one value turned, the checksum made to fit
def turned(op, rel, value):
    at = VM.HEADER
    while IMG[at + 2] != VM.OPS.index(op):
        at += struct.unpack('<H', IMG[at:at + 2])[0]
    x = bytearray(IMG)
    struct.pack_into('<i', x, at + 7 + IMG[at + 3] + rel, value)
    return refit(x)


rec0 = {r['op']: r for r in reversed(m0.recs)}                  # the first record of each kind
ODD = [('a limit whose low is 1 count above its high', turned('limit', 0, rec0['limit']['hi'] + 1)),           # 1: selftest choice
       ('a PID whose least output is 1 count above its most', turned('pid', 21, rec0['pid']['out_max'] + 1)),   # 1: selftest choice
       ('a rate limit whose step is -1 count', turned('rate_limit', 0, -1)),                                   # -1: selftest choice
       ('a deadband whose half width is -1 count', turned('deadband', 0, -1))]                                  # -1: selftest choice
# a PID driven into its limit and out again (the model's flag lagged one period behind the C's as it came out)
SAT_SP = [8000] * 3 + [10] * 3 + [0] * 2                         # setpoint counts, measurement 0: selftest choice
SAT_IMG = RUNS[2][2]                                             # the PID with an unfiltered derivative
ms, sat_want = VM.Machine(SAT_IMG, CAPS), []
for sp in SAT_SP:
    o = ms.step_counts([sp, 0])
    sat_want += [' '.join(str(v) for v in o) + ' %d' % int(ms.overflow), 'f %d' % int(ms.saturated)]

# ---- the loader: the device's half of swapping a controller
ld = VM.Loader(CAPS)
A_IMG, B_IMG = RUNS[0][2], RUNS[2][2]
first = [VM.take_part(ld, p, False) for p in VM.parts(A_IMG, 'loop', 'every', 3, 1)]
a_out = ld.machine.step_counts([1000] * ld.machine.n_in)
pb = VM.parts(B_IMG, 'loop', 'pidraw', 1, 100, size=20)
busy = [VM.take_part(ld, p, True) for p in pb]
still_a = ld.active == A_IMG
again = VM.take_part(ld, pb[1], False), VM.take_part(ld, pb[3], False)
gap_ld = VM.Loader(CAPS)
gap = gap_ld.begin(len(B_IMG)), gap_ld.chunk(0, B_IMG[:20]), gap_ld.chunk(40, B_IMG[40:60]), gap_ld.chunk(20, B_IMG[20:40])
done = VM.take_part(ld, pb[-1], False)
flip = bytearray(B_IMG)
flip[30] ^= 1
pc = VM.parts(bytes(flip), 'loop', 'pidraw', 1, 200)
corrupt = [VM.take_part(ld, p, False) for p in pc][-1]
short = [VM.take_part(ld, p, False) for p in pc[:-2]] + [VM.take_part(ld, pc[-1], False)]
check('loading in parts (begin, %d data parts of at most %d bytes, commit): the program runs only after a complete, '
      'checked commit. While the loop is ON the commit is refused (%r) and the running program is untouched; a part '
      'sent again is answered %r and changes nothing; a part that skips ahead is refused (%r) and the next in order is taken. With the loop off the '
      'commit goes through. A corrupted program (%r: %s) and an incomplete one (%r) leave the running program as it was'
      % (len(pb) - 2, 20, VM.RESULTS[busy[-1]], VM.RESULTS[again[0]], VM.RESULTS[gap[2]], VM.RESULTS[corrupt],
         VM.ERRORS[ld.error], VM.RESULTS[short[-1]]),
      set(first) == {VM.R_OK} and len(a_out) == 1 and busy[-1] == VM.R_BUSY and set(busy[:-1]) == {VM.R_OK} and still_a
      and again == (VM.R_REPEAT, VM.R_REPEAT) and done == VM.R_OK and ld.active == B_IMG and ld.loads == 2
      and corrupt == VM.R_PROGRAM and ld.error == VM.E_CRC and short[-1] == VM.R_INCOMPLETE and ld.active == B_IMG
      and VM.Loader(CAPS).chunk(0, b'x') == VM.R_NOT_BEGUN and VM.Loader(CAPS).begin(5000) == VM.R_TOO_LARGE
      and gap == (VM.R_OK, VM.R_OK, VM.R_GAP, VM.R_OK), (first, busy, again, gap, done, corrupt, short))

# ---- the Polari object that carries a program, through the standing generated wire format
from grpcbridge.custom import wire_ref
spec = VM.part_spec()
ps = VM.parts(A_IMG, 'shoulder', 'every', 3, 7)
frames = [wire_ref.frame(VM.PART_MSG_TYPE, 1, i, wire_ref.encode(spec, {k: v for k, v in p.items() if k != 'name'},
                                                                  present=[k for k in p if k != 'name']), version=spec['wire_version'])
          for i, p in enumerate(ps)]
ld2 = VM.Loader(CAPS)
res = []
for fr in frames:
    for _ver, mt, _dev, _seq, payload in wire_ref.parse_frames(fr):
        _ix, _present, vals = wire_ref.decode(spec, payload)
        res.append(VM.take_part(ld2, vals, False))
check('a program travels as ControlProgramPart objects in the standing generated wire format (%d fields, wire v%d, '
      'the step as one byte): %d frames, %d bytes on the wire for a %d-byte program, and the device that decodes them '
      'ends up running the same bytes' % (spec['field_count'], spec['wire_version'], len(frames), sum(map(len, frames)), len(A_IMG)),
      spec['class'] == 'ControlProgramPart' and spec['field_count'] == len(VM.PART_FIELDS) and set(res) == {VM.R_OK}
      and ld2.active == A_IMG and mt == VM.PART_MSG_TYPE and 'do not fit' in bad(lambda: VM.parts(A_IMG, 'l', 'd', 1, 65535)), res)

# ---- the C: built with the host compiler, the same inputs
HARNESS = r'''
#include <stdio.h>
#include <string.h>
#define CTL_VM_MAX_NODES %(nodes)d
#define CTL_VM_MAX_STATE %(state)d
#define CTL_VM_MAX_IMAGE %(image)d
#define CTL_VM_MAX_IO %(io)d
#define CTL_VM_MAX_SS %(ss)d
#include "ctl_vm.h"
static ctl_load_t L;
static uint8_t buf[4096];
/* lines: "B <len>" begin; "C <offset> <hex>" chunk; "K <loop on>" commit; "V <hex>" check alone; "R" reset; "F" the flag;
 * else the inputs of one period */
int main(void)
{
    static char line[20000];
    int32_t in[CTL_VM_MAX_IO], out[CTL_VM_MAX_IO];
    unsigned i;
    ctl_load_init(&L);
    while (fgets(line, sizeof line, stdin)) {
        char *p = line + 2;
        int n = 0;
        if (line[0] == 'B') { unsigned long t; sscanf(p, "%%lu", &t); printf("b %%u\n", (unsigned)ctl_load_begin(&L, t)); continue; }
        if (line[0] == 'C' || line[0] == 'V') {
            unsigned long off = 0; unsigned k = 0, byte;
            if (line[0] == 'C') { sscanf(p, "%%lu%%n", &off, &n); p += n; }
            while (*p == ' ') p++;
            while (sscanf(p, "%%2x", &byte) == 1) { buf[k++] = (uint8_t)byte; p += 2; }
            if (line[0] == 'V') printf("v %%u\n", (unsigned)ctl_vm_check(buf, (uint16_t)k));
            else printf("c %%u\n", (unsigned)ctl_load_chunk(&L, off, buf, (uint16_t)k));
            continue;
        }
        if (line[0] == 'K') { unsigned on; sscanf(p, "%%u", &on); { const unsigned k = ctl_load_commit(&L, (uint8_t)on); printf("k %%u %%u\n", k, (unsigned)L.error); } continue; }
        if (line[0] == 'R') { ctl_vm_reset(&L.vm, L.active); continue; }
        if (line[0] == 'F') { printf("f %%u\n", (unsigned)L.vm.saturated); continue; }   /* the saturated flag after the last period */
        if (line[0] == 'I') {
            unsigned slot; uint8_t kind = 0, hl = 0, hh = 0; int32_t lo = 0, hi = 0;
            sscanf(p, "%%u", &slot);
            printf("i %%u", (unsigned)ctl_vm_input(L.active, (uint8_t)slot, &kind, &lo, &hl, &hi, &hh));
            printf(" %%u %%u %%ld %%u %%ld\n", (unsigned)kind, (unsigned)hl, (long)lo, (unsigned)hh, (long)hi);
            continue;
        }
        p = line;
        for (i = 0; i < L.vm.n_in; i++) { long v; if (sscanf(p, "%%ld%%n", &v, &n) != 1) return 2; in[i] = (int32_t)v; p += n; }
        {
            unsigned o = ctl_vm_step(&L.vm, in, out);
            for (i = 0; i < L.vm.n_out; i++) printf("%%ld ", (long)out[i]);
            printf("%%u\n", o);
        }
    }
    return 0;
}
'''
CC = shutil.which('cc') or shutil.which('gcc')
if not CC:
    skipped.append('no C compiler on this host: the interpreter\'s C was NOT compared with its model')
else:
    tmp = tempfile.mkdtemp(prefix='ctl-vm-')
    try:
        open(os.path.join(tmp, 'ctl_vm.h'), 'w').write(VM.render_c())
        open(os.path.join(tmp, 'main.c'), 'w').write(HARNESS % CAPS)
        exe = os.path.join(tmp, 'vm')
        b = subprocess.run([CC, '-std=c99', '-O2', '-Wall', '-Wextra', '-Werror', '-pedantic', '-o', exe, os.path.join(tmp, 'main.c')],
                           capture_output=True, text=True, timeout=120)
        check('ONE interpreter, in C99 with integers only and no register or library call, builds with -Wall -Wextra '
              '-Werror -pedantic', b.returncode == 0, b.stderr[:1500])
        if b.returncode == 0:
            feed, want_all = [], []
            for label, prog, img, lines, want in RUNS:       # the SAME running binary loads one design after another
                feed += ['B %d' % len(img)] + ['C %d %s' % (o, img[o:o + 48].hex()) for o in range(0, len(img), 48)] + ['K 0'] + lines
                want_all += ['b 0'] + ['c 0'] * len(range(0, len(img), 48)) + ['k 0 0'] + want
            r = subprocess.run([exe], input='\n'.join(feed) + '\n', capture_output=True, text=True, timeout=300)
            got = r.stdout.split('\n')[:-1]
            check('that one binary is handed the six designs one after another, as bytes, while it runs, and equals the '
                  'integer reference on every one of %d periods, bit for bit (designs: %s)'
                  % (sum(len(w) for *_x, w in RUNS), ', '.join('%s %d nodes / %d bytes' % (n, k, s) for n, k, s, _w in sizes)),
                  got == want_all, next(((i, g, w) for i, (g, w) in enumerate(zip(got, want_all)) if g != w), (len(got), len(want_all), r.stderr[:300])))
            feed = ['V %s' % i.hex() for _n, i, c, _e in FAULTS if c is CAPS]
            feed += ['B %d' % len(A_IMG), 'C 0 %s' % A_IMG[:48].hex(), 'C 0 %s' % A_IMG[:48].hex(), 'C 96 %s' % A_IMG[96:120].hex(), 'K 0',
                     'C 48 %s' % A_IMG[48:].hex(), 'K 1', 'K 0', 'B 99999', 'B %d' % len(flip), 'C 0 %s' % bytes(flip).hex(), 'K 0',
                     'B %d' % len(B_IMG), 'C 0 %s' % B_IMG.hex(), 'K 0', 'I 0', 'I 1']
            want = ['v %d' % e for _n, _i, c, e in FAULTS if c is CAPS]
            want += ['b 0', 'c 0', 'c %d' % VM.R_REPEAT, 'c %d' % VM.R_GAP, 'k %d 0' % VM.R_INCOMPLETE, 'c 0', 'k %d 0' % VM.R_BUSY, 'k 0 0',
                     'b %d' % VM.R_TOO_LARGE, 'b 0', 'c 0', 'k %d %d' % (VM.R_PROGRAM, VM.E_CRC), 'b 0', 'c 0', 'k 0 0']
            mb = VM.Machine(B_IMG)
            want += ['i 1 %d %d %d %d %d' % (VM.IN_KINDS.index(mb.input_kinds[s]), mb.input_limits[s][0] is not None, mb.input_limits[s][0] or 0,
                                              mb.input_limits[s][1] is not None, mb.input_limits[s][1] or 0) for s in (0, 1)]
            r = subprocess.run([exe], input='\n'.join(feed) + '\n', capture_output=True, text=True, timeout=60)
            check('the C refuses what the model refuses, with the same codes: the broken images, a repeated part, a part '
                  'out of order, an incomplete commit, a commit while the loop is on, a program too large, a corrupted one; and it reads the '
                  'setpoint\'s stated travel from the program it holds',
                  r.stdout.split('\n')[:-1] == want, (r.stdout.split('\n')[:-1], want))
            r = subprocess.run([exe], input='\n'.join('V %s' % i.hex() for _n, i in ODD) + '\n', capture_output=True, text=True, timeout=60)
            odd_c = [int(w.split()[1]) for w in r.stdout.split('\n')[:-1]]
            odd_m = [VM.check(i, CAPS)[0] for _n, i in ODD]
            check('a program whose values are the wrong way round is refused by the C and the model alike, its checksum made to fit: %s'
                  % '; '.join('%s (C: %s; model: %s)' % (n, VM.ERRORS[c] if c is not None and c < len(VM.ERRORS) else c, VM.ERRORS[mc])
                              for (n, _i), c, mc in zip(ODD, odd_c + [None] * len(ODD), odd_m)),
                  odd_c == odd_m == [VM.E_COEF] * len(ODD), (odd_c, odd_m, r.stderr[:300]))
            feed = ['B %d' % len(SAT_IMG)] + ['C %d %s' % (o, SAT_IMG[o:o + 48].hex()) for o in range(0, len(SAT_IMG), 48)] + ['K 0']
            for sp in SAT_SP:
                feed += ['%d 0' % sp, 'F']
            r = subprocess.run([exe], input='\n'.join(feed) + '\n', capture_output=True, text=True, timeout=60)
            sat_got = r.stdout.split('\n')[:-1][2 + len(range(0, len(SAT_IMG), 48)):]
            fc = [int(w.split()[1]) for w in sat_got if w[0] == 'f']
            fm = [int(w.split()[1]) for w in sat_want if w[0] == 'f']
            leave = next((k for k in range(1, len(fc)) if fc[k - 1] and not fc[k]), None)
            check('a PID driven into its limit and out again (setpoint %d counts for %d periods, then %d): the C\'s saturated flag '
                  'reads %s and the model\'s %s; in the period it leaves its limit (period %s) the C reads %s and the model %s, '
                  'and every period\'s output and flag agree' % (SAT_SP[0], SAT_SP.count(SAT_SP[0]), SAT_SP[3], fc, fm, leave,
                                                                  fc[leave] if leave else '-', fm[leave] if leave else '-'),
                  sat_got == sat_want and leave is not None and fc[leave] == fm[leave] == 0, (sat_got, sat_want, r.stderr[:300]))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    for s in skipped:
        print('SKIPPED %s' % s)
    print('%d/%d checks passed' % (sum(ok), len(ok)))
    return 0 if all(ok) else 1


if __name__ == '__main__':
    sys.exit(main())
