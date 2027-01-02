"""open_driver_firmware: driver_seat.h compiled here and run on the model of the screwdriver, beside the Python law; the disc's readings; integer overflow trapped"""
import ctypes
import shutil
import sys
import tempfile

from robot_mounts.custom import open_driver as O
from robot_mounts.custom import open_driver_control as C
from robot_mounts.custom import open_driver_coupling as K
from robot_mounts.custom import open_driver_firmware as F
from robot_mounts.custom import open_driver_seat as S

ok = []


def check(what, good, got=''):
    ok.append(bool(good))
    print('%s %s%s' % ('PASS' if good else 'FAIL', what, '' if good else ' -> %s' % (got,)))


if not shutil.which('gcc'):
    print('SKIPPED no gcc here')
    sys.exit(0)
lib = F.build(tempfile.mkdtemp(), sanitize=True)
word = lambda b: b[0] | b[1] << 1 | b[2] << 2
check('the C reads the disc as the Python does, all eight readings', all(lib.t_piece(b) == (255 if C.piece((b & 1, b >> 1 & 1, b >> 2)) is None else C.piece((b & 1, b >> 1 & 1, b >> 2))) for b in range(8)))
want = {(p, r, w): sum(1 << x for x in C.both_table(1 if w else -1, 15.0 * r)[p]) for p in range(6) for r in (0, 1) for w in (0, 1)}
got = {k: lib.t_phases(*k) for k in want}
check('and switches the same phases for both rotors, forward and back', got == want, {k: (got[k], want[k]) for k in want if got[k] != want[k]})
check('no phase on a reading that is none', lib.t_phases(255, 0, 1) == 0)
s = lib.t_new(F.bits_at(0))
for n in [1, 2, 3, 4, 5, 6, 7, 6, 5, 4, 3, 2, 1, 0, -1]:
    lib.t_edge(s, F.bits_at(n))
check('it counts steps forward and back', lib.t_count(s) == -1, lib.t_count(s))
M = O.MOTORS['block 2']
R = O.gears(O.STAGES_M8, M, 2.0)
g = {'M4': next(x for x in R['gears'] if round(x['ratio']) == 24), 'M6': next(x for x in R['gears'] if x['rings'] == ('reduces', 'reduces', 'locked')), 'M8': max(R['gears'], key=lambda x: x['ratio'])}
c = F.config(g['M6']['ratio'], 3000.0, 570.0, 1.0, 0.1, 0.088, 5.2e-5)
cfg = (ctypes.c_int32 * len(F.FIELDS))(*[c[k] for k in F.FIELDS])
for what, bits in (('a wire breaks (all off)', 0), ('a step is left out', F.bits_at(2))):
    s = lib.t_new(F.bits_at(0))
    lib.t_tick(s, ctypes.byref(cfg))
    lib.t_edge(s, bits)
    out = lib.t_tick(s, ctypes.byref(cfg))
    check('%s: the motor is off within the tick, a fault' % what, out == 0 and F.ENDED[lib.t_ended(s)] == 'FAULT: the disc', (out, lib.t_ended(s)))
lo, hi = K.spread(10.0, 60.0)
J, W = K.inertia(), K.washer_nm()
run = lambda z, cp, deg, fast=None, brain=None, **k: S.run_screw(z, g[z], M, 2, fast or S.FAST_RPM[z], S.SLOW_RPM[z], coupling=cp, disc_kgm2=J, washer_nm=W, deg=deg, pairs=K.DISC['pairs'], brain=brain, **k)
both = {}
for z in g:
    for deg in (20.0, 45.0, 90.0):
        for cp in (lo, hi):
            both[z, deg, round(cp, 3)] = tuple(run(z, cp, deg, brain=b, turns=0.3, most_s=30.0) for b in (None, F.brain(lib)))
for z in g:
    v = [b['most_nm'] for k, (a, b) in both.items() if k[0] == z]
    print('     %s by the C: %.1f to %.1f N m' % (z, min(v), max(v)))
check('ON THE MODEL THE C ENDS EVERY SCREW AS THE PYTHON DOES', all((a['ended'] == 'tight') == (b['ended'] == 'tight') for a, b in both.values()), {k: (a, b) for k, (a, b) in both.items() if a['ended'] != b['ended']})
far = {k: abs(a['most_nm'] / b['most_nm'] - 1.0) for k, (a, b) in both.items()}
# not equal: whole numbers and a few lines in another order shift by a tick when the slowing begins
check('with the same torque within 10 percent (most: %.1f)' % (100 * max(far.values())), max(far.values()) < 0.1, far)
strip = S.run_screw('M6', g['M6'], M, 2, 3000.0, 570.0, turns=0.2, coupling=lo, disc_kgm2=J, deg=1000.0, most_s=30.0, brain=F.brain(lib))
check('a stripped thread: %s' % strip['ended'], 'FAULT' in strip['ended'], strip)
fast = run('M4', lo, 45.0, 5400.0, F.brain(lib), turns=0.3, most_s=8.0)
check('slipping magnets: %s' % fast['ended'], 'FAULT' in fast['ended'], fast)
long = run('M6', hi, 45.0, None, F.brain(lib), turns=40.0, most_s=90.0)
check('a whole M6 x 40, 40 turns from rest, without a number running over: %s, %.1f N m, %.0f s' % (long['ended'], long['most_nm'], long['seconds']), long['ended'] == 'tight', long)
check('%d bytes of memory' % lib.t_size(), lib.t_size() <= 80)
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
