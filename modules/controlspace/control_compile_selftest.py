"""Selftest of the fixed-point compiler (cs-3): the integer model against the float reference (measured), and the
generated C against the integer model (bit for bit, built with the host C compiler). Host only.
From modules/:  PYTHONPATH=.:.. python3 -m controlspace.control_compile_selftest"""
import json
import math
import os
import random
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace

from controlspace.custom import control_fixed as FX
from controlspace.custom import control_sim as CS

ok = []
skipped = []


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


def bad(fn):
    try:
        fn()
        return ''
    except ValueError as e:
        return str(e)


def design(name, nodes, period=0.01):
    rows = [SimpleNamespace(name=n, design_name=name, kind=k, params_json=json.dumps(p), inputs_json=json.dumps(i))
            for n, k, p, i in nodes]
    return CS.design_specs(SimpleNamespace(objectTables={
        'ControlDesign': {name: SimpleNamespace(name=name, period_s=period)},
        'ControlNode': {r.name: r for r in rows}}), name)


def pid_loop(name, kp, ki, kd, out=(-5.0, 5.0), n=None):
    pid = dict(kp=kp, ki=ki, kd=kd, out_min=out[0], out_max=out[1])
    if n is not None:
        pid['n'] = n
    return design(name, [('sp', 'setpoint', dict(lo=-1.0, hi=1.0, unit='rad'), []),
                         ('y', 'measurement', dict(unit='rad'), []),
                         ('err', 'sum', dict(signs=[1, -1]), ['sp', 'y']),
                         ('pid', 'pid', pid, ['err']),
                         ('out', 'output', dict(actuator='drive', unit='N m'), ['pid'])])


# every node kind in one design
EVERY = design('every', [
    ('sp', 'setpoint', dict(lo=-2.0, hi=2.0, unit='rad'), []),
    ('y', 'measurement', dict(unit='rad'), []),
    ('ff', 'feedforward', dict(unit='N m'), []),
    ('sp-rate', 'rate_limit', dict(per_s=3.0), ['sp']),
    ('y-filt', 'lowpass', dict(tau_s=0.03), ['y']),
    ('err', 'sum', dict(signs=[1, -1]), ['sp-rate', 'y-filt']),
    ('err-db', 'deadband', dict(width=0.004), ['err']),
    ('pid', 'pid', dict(kp=12.5, ki=30.0, kd=0.8, n=40.0, out_min=-4.0, out_max=4.0), ['err-db']),
    ('ff-g', 'gain', dict(k=0.731), ['ff']),
    ('err-q', 'gain', dict(k=0.25), ['err']),
    ('total', 'sum', dict(signs=[1, 1, -1]), ['pid', 'ff-g', 'err-q']),
    ('lim', 'limit', dict(lo=-3.5, hi=3.5), ['total']),
    ('out', 'output', dict(actuator='drive', unit='N m'), ['lim'])])

# ---- the format
check('the number of fraction bits must be stated: none, or one outside 1..30, is refused',
      'frac_bits' in bad(lambda: FX.compile_design(EVERY, None)) and 'frac_bits' in bad(lambda: FX.compile_design(EVERY, 31)))
P = FX.compile_design(EVERY, 16)
check('at 16 fraction bits one count is 2^-16 of the SI unit and the range is +-32768',
      P['lsb'] == 2.0 ** -16 and abs(P['range'] - 32768) < 1e-4)
check('a limit that does not fit the format is refused, naming the node: an output limit of 40000 at 16 bits',
      "node 'pid'" in bad(lambda: FX.compile_design(pid_loop('big', 1.0, 0.0, 0.0, out=(-40000.0, 40000.0)), 16)))
check('a rate limit below one count a period is refused (the output would never move)',
      'never move' in bad(lambda: FX.compile_design(design('slow', [
          ('sp', 'setpoint', {}, []), ('r', 'rate_limit', dict(per_s=0.0001), ['sp']),
          ('out', 'output', dict(actuator='a'), ['r'])]), 16)))
c = {x['name']: x for x in P['coefficients']}
check('each coefficient carries its own shift, as large as keeps it under 2^30, and its rounding error is reported: '
      'kp 12.5 is exact, kd/dt 80 is exact, 0.731 is within 1e-9 of itself',
      c['pid.kp']['carried'] == 12.5 and c['pid.kd/dt']['carried'] == 80.0 and 0 < c['ff-g.k']['rel_error'] < 1e-9
      and all(abs(x['count']) < 2 ** 30 and 0 <= x['shift'] <= 30 for x in P['coefficients']), c['ff-g.k'])
check('a coefficient too large to carry is refused', 'too large' in bad(lambda: FX.coefficient('k', 2.0 ** 30)))
check('the stall of each filter is stated: a 0.25 low-pass factor stops within 2 counts of its input',
      {x['node']: x['stall_counts'] for x in P['notes']}['y-filt'] == 2, P['notes'])
check('rounding on integers is half away from zero, both signs',
      [FX.shift_round(v, 2) for v in (5, 6, 7, -5, -6, -7, 2, -2)] == [1, 2, 2, -1, -2, -2, 1, -1])

# ---- fixed point against the float reference: measured, not assumed
def compare(dsg, F, ticks, control_plant, sp):
    prog = FX.compile_design(dsg, F)
    fx, fl = FX.FixedController(prog), CS.Controller(dsg)
    (s1, r1), (s2, r2) = control_plant(), control_plant()
    worst_u = worst_y = 0.0
    for i in range(ticks):
        r = sp(i * dsg['period_s'])
        u1 = fx.step({'sp': r, 'y': r1()})['drive']
        u2 = fl.step({'sp': r, 'y': r2()})['drive']
        worst_u, worst_y = max(worst_u, abs(u1 - u2)), max(worst_y, abs(r1() - r2()))
        s1(u1, dsg['period_s'])
        s2(u2, dsg['period_s'])
    return dict(worst_u_counts=worst_u / prog['lsb'], worst_y_counts=worst_y / prog['lsb'], y_fixed=r1(), y_float=r2(),
                overflow=fx.overflow)


PI = pid_loop('pi', 5.0, 20.0, 0.0, out=(-10.0, 10.0))
m16 = compare(PI, 16, 600, lambda: CS.first_order(1.0, 0.2), lambda t: 0.700013)
m24 = compare(PI, 24, 600, lambda: CS.first_order(1.0, 0.2), lambda t: 0.700013)
print('     measured, PI on a first-order control-plant: 16 bits %.2f counts of output, %.2f of control-plant; 24 bits %.2f, %.2f'
      % (m16['worst_u_counts'], m16['worst_y_counts'], m24['worst_u_counts'], m24['worst_y_counts']))
check('a PI loop in fixed point follows the float reference: at 16 fraction bits the control-plant never differs by more '
      'than 2 counts (3e-5) and settles on the setpoint within 1 count; no overflow',
      m16['worst_y_counts'] <= 2.0 and abs(m16['y_fixed'] - 0.700013) <= 2.0 ** -16 and not m16['overflow'], m16)
check('more fraction bits bring it closer in SI units: 24 bits is at least 100 times nearer than 16',
      m24['worst_y_counts'] * 2.0 ** -24 * 100 <= max(m16['worst_y_counts'], 0.01) * 2.0 ** -16, (m16, m24))
PD = pid_loop('pd', 400.0, 0.0, 40.0, out=(-1000.0, 1000.0))
mpd = compare(PD, 16, 400, lambda: CS.mass_damper(1.0, 0.0), lambda t: 1.0)
check('a PD loop on a mass (critically damped): the fixed-point position stays within 4 counts of the float one',
      mpd['worst_y_counts'] <= 4.0 and not mpd['overflow'], mpd)
sat = compare(pid_loop('sat', 50.0, 100.0, 0.0, out=(-1.0, 1.0)), 16, 600, lambda: CS.first_order(1.0, 0.5),
              lambda t: 0.9)
check('a loop that saturates and recovers (anti-windup) does so the same way in fixed point: within 8 counts '
      'throughout, the same final value within 1 count',
      sat['worst_y_counts'] <= 8.0 and abs(sat['y_fixed'] - sat['y_float']) <= 2.0 ** -16, sat)
fx = FX.FixedController(FX.compile_design(pid_loop('ovf', 1000.0, 0.0, 0.0, out=(-30000.0, 30000.0)), 16))
fx.step({'sp': 1.0, 'y': -1000.0})
check('arithmetic that leaves 32 bits saturates and raises the overflow flag; it does not wrap to a wrong sign',
      fx.overflow and fx.step({'sp': 1.0, 'y': -1000.0})['drive'] > 0)
check('a value that does not fit the boundary is refused, not clipped',
      'refused, not clipped' in bad(lambda: fx.step({'sp': 1.0, 'y': 40000.0})))

# a PID whose upper limit comes from an input (a cap that moves: the SRM's current cap falls with speed)
CAPPED = design('capped', [
    ('sp', 'setpoint', dict(lo=-1.0, hi=1.0, unit='rad'), []),
    ('y', 'measurement', dict(unit='rad'), []),
    ('cap', 'feedforward', dict(unit='N m'), []),
    ('err', 'sum', dict(signs=[1, -1]), ['sp', 'y']),
    ('pid', 'pid', dict(kp=3.0, ki=20.0, kd=0.0, out_min=-2.0, out_max=5.0), ['err', 'cap']),
    ('out', 'output', dict(actuator='drive', unit='N m'), ['pid'])])


def capped_run(cap_of_t, ticks=400):
    """The capped loop with the error held at +0.5: -> (outputs, the integral at the end)."""
    c = CS.Controller(CAPPED)
    us = [c.step(dict(sp=0.5, y=0.0, cap=cap_of_t(i)))['drive'] for i in range(ticks)]
    return us, c.state['pid']['i']


us_free, i_free = capped_run(lambda i: 9.0)
us_cap, i_cap = capped_run(lambda i: 1.25)
us_low, _ = capped_run(lambda i: -7.0)
us_rel, i_rel = capped_run(lambda i: 1.25 if i < 200 else 9.0)
check('a PID takes a SECOND input, the upper limit for this period. By hand, error held at +0.5 with kp 3, ki 20, '
      '10 ms: the proportional part alone is 1.5 and the integral adds 0.1 per period. Limit input 9 (above out_max '
      '5): the integral stops at 0.17, the last value that keeps its own sum within 5, and the output is the limit itself, 5 '
      '(until 2026-12-29 it rested at 4.9, one addition short: a loop held against its limit gave less than was asked). Limit input 1.25: '
      'the output is 1.25 from the first period and the integral never moves (%.4f), where a loop that did not know '
      'of the limit would have wound up. When the limit lifts after 2 s the output goes 1.6, 1.7, 1.8: it rises from '
      'the proportional part, not from a stored sum. A limit input below out_min gives out_min (-2)' % i_cap,
      us_free[-1] == 5.0 and abs(i_free - 0.17) < 1e-9 and set(us_cap) == {1.25} and i_cap == 0.0
      and set(us_low) == {-2.0} and us_rel[199] == 1.25 and all(abs(a_ - b_) < 1e-9 for a_, b_ in zip(us_rel[200:203], (1.6, 1.7, 1.8)))
      and bad(lambda: design('three', [('a', 'setpoint', {}, []), ('b', 'measurement', {}, []), ('c', 'feedforward', {}, []),
                                       ('pid', 'pid', dict(kp=1.0, ki=0.0, kd=0.0, out_min=-1.0, out_max=1.0), ['a', 'b', 'c']),
                                       ('out', 'output', dict(actuator='d'), ['pid'])])),
      (us_free[-1], us_cap[-1], set(us_low), i_cap, i_free, us_rel[198:203]))

_cp = FX.compile_design(CAPPED, 16)
_fx, _fl, _worst = FX.FixedController(_cp), CS.Controller(CAPPED), 0.0
for _i in range(600):
    # Inputs are whole counts (what a board reads), off the round numbers: where the float sum lands EXACTLY on a
    # limit, rounding decides which side it is on and the two may hold the integral one period apart.
    _capc = round(1.2537 * 65536) if _i < 200 else round((0.4037 + 0.00413 * (_i - 200)) * 65536)
    _yc = round(0.0131 * 65536) if _i < 400 else round(0.8713 * 65536)
    _spc = round(0.5171 * 65536)
    _uf = _fl.step(dict(sp=_spc / 65536.0, y=_yc / 65536.0, cap=_capc / 65536.0))['drive']
    _uc = _fx.step_counts(dict(sp=_spc, y=_yc, cap=_capc))['drive']
    _worst = max(_worst, abs(_uc - _uf * 65536))
check('the fixed-point model of that PID follows the float reference through a held limit, a moving one and a sign '
      'change of the error: worst difference %.2f counts at 16 bits, no overflow' % _worst,
      _worst < 8 and not _fx.overflow, _worst)

# ---- the generated C against the integer model: bit for bit
HARNESS = r'''
#include <stdio.h>
#include <string.h>
#include "%(name)s_ctl.h"
int main(void)
{
    static %(name)s_ctl_t s;
    int32_t in[%(up)s_N_IN], out[%(up)s_N_OUT];
    char line[512];
    int i;
    %(name)s_ctl_reset(&s);
    while (fgets(line, sizeof line, stdin)) {
        char *p = line;
        int n = 0;
        if (line[0] == 'R') { %(name)s_ctl_reset(&s); continue; }
        for (i = 0; i < %(up)s_N_IN; i++) { long v; if (sscanf(p, "%%ld%%n", &v, &n) != 1) return 2; in[i] = (int32_t)v; p += n; }
        {
            unsigned o = %(name)s_ctl_step(&s, in, out);
            for (i = 0; i < %(up)s_N_OUT; i++) printf("%%ld ", (long)out[i]);
            printf("%%u\n", o);
        }
    }
    return 0;
}
'''


def run_c(prog, lines, tmp):
    name = FX._ident(prog['name'])
    open(os.path.join(tmp, name + '_ctl.h'), 'w').write(FX.render_c(prog))
    open(os.path.join(tmp, name + '_main.c'), 'w').write(HARNESS % dict(name=name, up=name.upper()))
    exe = os.path.join(tmp, name + '_test')
    b = subprocess.run([CC, '-std=c99', '-O2', '-Wall', '-Wextra', '-Werror', '-pedantic', '-o', exe,
                        os.path.join(tmp, name + '_main.c')], capture_output=True, text=True, timeout=120)
    if b.returncode:
        return None, b.stderr
    r = subprocess.run([exe], input='\n'.join(lines) + '\n', capture_output=True, text=True, timeout=120)
    return r.stdout.split('\n')[:-1], r.stderr


def model(prog, lines):
    fx, out = FX.FixedController(prog), []
    for ln in lines:
        if ln == 'R':
            fx.reset()
            continue
        vals = [int(t) for t in ln.split()]
        o = fx.step_counts(dict(zip(prog['inputs'], vals)))
        out.append(' '.join(str(o[prog['nodes'][n]['actuator']]) for n in prog['outputs']) + ' %d' % int(fx.overflow))
    return out


# ---- cs-5a: the state-space block
SS_A = [[0.9, 0.1, 0.0], [-0.2, 0.7, 0.05], [0.0, -0.3, 0.5]]
SS_B = [[0.5, -0.5], [0.0, 1.25], [0.3, 0.0]]
SS_C, SS_D = [1.0, -2.0, 0.75], [0.25, 0.0]
SSD = design('ss', [('sp', 'setpoint', dict(lo=-2.0, hi=2.0, unit='rad'), []), ('y', 'measurement', dict(unit='rad'), []),
                    ('k', 'state_space', dict(a=SS_A, b=SS_B, c=SS_C, d=SS_D, x0=[0.1, 0.0, -0.2]), ['sp', 'y']),
                    ('out', 'output', dict(actuator='drive', unit='N m'), ['k'])])
import numpy as np
ctl, fxs = CS.Controller(SSD), FX.FixedController(FX.compile_design(SSD, 20))
x, worst, worst_fx = np.array([0.1, 0.0, -0.2]), 0.0, 0.0
rs = random.Random(5)
for i in range(300):
    u = np.array([rs.uniform(-2, 2), rs.uniform(-2, 2)])
    want = float(np.dot(SS_C, x) + np.dot(SS_D, u))
    x = np.array(SS_A) @ x + np.array(SS_B) @ u
    got = ctl.step(dict(sp=u[0], y=u[1]))['drive']
    worst = max(worst, abs(got - want))
    worst_fx = max(worst_fx, abs(fxs.step(dict(sp=u[0], y=u[1]))['drive'] - want))
check('a state_space block (3 states, 2 inputs, a stated start state) gives y = c.x + d.u then x = a x + b u: the '
      'reference equals an independent numpy recursion on 300 random periods (worst %.1e)' % worst, worst < 1e-12, worst)
check('the same block in fixed point at 20 fraction bits stays within %.1f counts of the exact recursion over those '
      '300 periods (each product is rounded once; this block is stable, so the rounding does not build up)'
      % (worst_fx * 2 ** 20), worst_fx * 2 ** 20 < 40 and not fxs.overflow, worst_fx * 2 ** 20)
ssn = lambda **k: design('ssb', [('sp', 'setpoint', {}, []), ('k', 'state_space', dict(dict(a=[[0.5]], b=[[1.0]], c=[1.0], d=[0.0]), **k), ['sp']),
                                 ('out', 'output', dict(actuator='drive'), ['k'])])
check('a block whose matrices do not fit together is refused by name: b with the wrong number of columns, a not '
      'square, a start state of the wrong length, a missing matrix',
      'b must be 1 row(s) of 1' in bad(lambda: ssn(b=[[1.0, 2.0]])) and 'a must be' in bad(lambda: ssn(a=[[0.5, 0.1]]))
      and 'x0 must be' in bad(lambda: ssn(x0=[0.0, 0.0])) and 'missing d' in bad(lambda: design('ssc', [
          ('sp', 'setpoint', {}, []), ('k', 'state_space', dict(a=[[0.5]], b=[[1.0]], c=[1.0]), ['sp']),
          ('out', 'output', dict(actuator='drive'), ['k'])])), bad(lambda: ssn(b=[[1.0, 2.0]])))

# ---- cs-6b: layers at different rates
def stack(name, designs):
    """designs: [(design name, period, nodes)] -> the specs of `name`."""
    dz, nz = {}, {}
    for dn, per, nodes in designs:
        dz[dn] = SimpleNamespace(name=dn, period_s=per)
        for n, k, p, i in nodes:
            nz['%s:%s' % (dn, n)] = SimpleNamespace(name=n, design_name=dn, kind=k, params_json=json.dumps(p), inputs_json=json.dumps(i))
    return CS.design_specs(SimpleNamespace(objectTables={'ControlDesign': dz, 'ControlNode': nz}), name)


FAST = ('fast', 0.001, [('fsp', 'setpoint', dict(lo=-3.0, hi=3.0), []), ('fy', 'measurement', {}, []),
                        ('fe', 'sum', dict(signs=[1, -1]), ['fsp', 'fy']),
                        ('fpi', 'pid', dict(kp=2.0, ki=30.0, kd=0.0, out_min=-9.0, out_max=9.0), ['fe']),
                        ('fo', 'output', dict(actuator='inner'), ['fpi'])])
MR = stack('slow', [FAST, ('slow', 0.01, [
    ('sp', 'setpoint', dict(lo=-2.0, hi=2.0), []), ('y', 'measurement', {}, []), ('y2', 'measurement', {}, []),
    ('e', 'sum', dict(signs=[1, -1]), ['sp', 'y']),
    ('pi', 'pid', dict(kp=1.5, ki=4.0, kd=0.02, out_min=-3.0, out_max=3.0), ['e']),
    ('lp', 'lowpass', dict(tau_s=0.05), ['pi']), ('ramp', 'rate_limit', dict(per_s=20.0), ['lp']),
    ('inner', 'component', dict(design='fast', ports=['fsp', 'fy']), ['ramp', 'y2']),
    ('out', 'output', dict(actuator='drive'), ['inner'])])])
check('layers may run at different rates: a 1 ms loop inside a 10 ms design is one stack stepped every 1 ms, in '
      'which the outer layer\'s nodes are computed every 10th step and the output follows the inner loop',
      MR['period_s'] == 0.001 and MR['rates'] == [1, 10] and MR['specs']['pi']['every'] == 10 and MR['specs']['pi']['dt'] == 0.01
      and MR['specs']['inner/fpi']['every'] == 1 and MR['specs']['out']['every'] == 1 and MR['specs']['y2']['every'] == 1,
      {n: (s_['every'], s_['dt']) for n, s_ in MR['specs'].items()})
mc = CS.Controller(MR)
seen = []
for i in range(40):
    mc.step(dict(sp=1.0, y=0.0, y2=0.0))
    seen.append((mc.values['pi'], mc.values['inner/fpi'], mc.state['pi']['i']))
check('a slower layer holds its value between its own periods and integrates over ITS period: the outer PID changes '
      'only every 10th step (4 values in 40 steps) while the inner one moves every step; after 4 outer periods on a '
      'constant error of 1 the outer integral is 4 x 0.01 s',
      len({a_ for a_, _b, _c in seen}) == 4 and len({b_ for _a, b_, _c in seen}) == 40
      and all(seen[i][0] == seen[i - i % 10][0] for i in range(40)) and abs(seen[-1][2] - 0.04) < 1e-12,
      (len({a_ for a_, _b, _c in seen}), seen[-1]))
check('a period that is not a whole number of the fastest one is refused by name',
      'not a whole number' in bad(lambda: stack('slow', [FAST, ('slow', 0.0025, [
          ('sp', 'setpoint', {}, []), ('y', 'measurement', {}, []),
          ('inner', 'component', dict(design='fast', ports=['fsp', 'fy']), ['sp', 'y']),
          ('out', 'output', dict(actuator='drive'), ['inner'])])])))

CC = shutil.which('cc') or shutil.which('gcc')
if not CC:
    skipped.append('no C compiler on this host: the generated C was NOT compared with the integer model')
else:
    tmp = tempfile.mkdtemp(prefix='ctl-c-')
    try:
        rnd = random.Random(20261225)
        cases = [('every node kind, 16 bits', FX.compile_design(EVERY, 16), 60000),
                 ('every node kind, 24 bits', FX.compile_design(EVERY, 24), 100),
                 ('a PID with an unfiltered derivative, 12 bits', FX.compile_design(pid_loop('pidraw', 3.3, 7.7, 0.05), 12), 500000),
                 ('a PID whose upper limit is an input, 16 bits', FX.compile_design(CAPPED, 16), 200000),
                 ('a state-space block of 3 states and 2 inputs, 20 bits', FX.compile_design(SSD, 20), 2000000),
                 ('two layers at two rates (1 ms inside 10 ms), 16 bits', FX.compile_design(MR, 16), 60000)]
        for label, prog, amp in cases:
            lines = []
            for seg in range(6):
                if seg:
                    lines.append('R')
                hold = [0] * len(prog['inputs'])
                for i in range(400):
                    if i % 37 == 0:          # step the inputs, sometimes far (saturation), sometimes a little
                        a = amp if rnd.random() < 0.5 else max(1, amp // 200)
                        hold = [rnd.randint(-a, a) for _ in prog['inputs']]
                    lines.append(' '.join(str(h + rnd.randint(-3, 3)) for h in hold))
            big = ['2147483647' if i % 2 == 0 else '-2147483647' for i in range(len(prog['inputs']))]
            neg = [b[1:] if b[0] == '-' else '-' + b for b in big]
            lines += ['R', ' '.join(big), ' '.join(neg), ' '.join(big)]      # the far corners of the input range
            got, err = run_c(prog, lines, tmp)
            want = model(prog, lines)
            ovf = sum(1 for w in want if w.endswith(' 1'))
            varied = len(set(want))
            check('the generated C builds with -Wall -Wextra -Werror -pedantic (C99) and equals the integer model on '
                  '%d periods, bit for bit: %s (%d distinct outputs, overflow raised on %d)' % (len(want), label, varied, ovf),
                  got is not None and got == want and varied > 100 and ovf >= 1,
                  err if got is None else next(((i, g, w) for i, (g, w) in enumerate(zip(got, want)) if g != w), len(got)))
        # ---- the board's edge: binary32 bits <-> count, the C against an independent Python reading (struct)
        EDGE = r"""
#include <stdio.h>
#include "ctl_edge.h"
int main(void)
{
    char op; long a; unsigned f; unsigned long b;
    while (scanf(" %c", &op) == 1) {
        if (op == 'c') { if (scanf("%ld %u", &a, &f) != 2) return 2; printf("%lu\n", (unsigned long)ctl_f32bits_from_count((int32_t)a, (uint8_t)f)); }
        else { int32_t o = 0; unsigned k; if (scanf("%lu %u", &b, &f) != 2) return 2; k = ctl_count_from_f32bits((uint32_t)b, (uint8_t)f, &o); printf("%u %ld\n", k, (long)(k ? o : 0)); }
    }
    return 0;
}
"""
        open(os.path.join(tmp, 'ctl_edge.h'), 'w').write(FX.render_edge_c())
        open(os.path.join(tmp, 'edge.c'), 'w').write(EDGE)
        b = subprocess.run([CC, '-std=c99', '-O2', '-Wall', '-Wextra', '-Werror', '-pedantic', '-o', os.path.join(tmp, 'edge'),
                            os.path.join(tmp, 'edge.c')], capture_output=True, text=True, timeout=120)
        counts = [0, 1, -1, 2 ** 24 - 1, 2 ** 24, 2 ** 24 + 1, 2 ** 24 + 3, 2 ** 25 + 2, 2 ** 25 + 6, FX.I32_MAX, -FX.I32_MAX,
                  2 ** 31 - 64, 2 ** 31 - 128, 2 ** 31 - 129] + [rnd.randint(-FX.I32_MAX, FX.I32_MAX) for _ in range(3000)] \
            + [rnd.randint(-70000, 70000) for _ in range(1000)]
        fl = [0.0, -0.0, 0.5, -0.5, 1.5, 2.5, 1e-9, 1e-30, 32767.9999, 32768.0, -32768.0, 1e10, float('inf'), float('nan'),
              0.700013, 1 / 3.0] + [rnd.uniform(-40000, 40000) for _ in range(2000)] + [rnd.uniform(-3, 3) for _ in range(2000)]
        lines, want = [], []
        for F in (8, 16, 24, 30):
            for cc in counts:
                lines.append('c %d %d' % (cc, F)); want.append(str(FX.count_to_f32_bits(cc, F)))
            for x in fl:
                bits = FX.f32_bits(x)
                k = FX.f32_bits_to_count(bits, F)
                lines.append('f %d %d' % (bits, F)); want.append('0 0' if k is None else '1 %d' % k)
        r = subprocess.run([os.path.join(tmp, 'edge')], input='\n'.join(lines) + '\n', capture_output=True, text=True,
                           timeout=120) if not b.returncode else None
        got = r.stdout.split('\n')[:-1] if r else None
        check('the board\'s edge (a 4-byte float\'s bits to a count and back, integers only) equals an independent '
              'Python reading on %d cases at 8, 16, 24 and 30 fraction bits: ties, values past 24 bits, infinity and nan '
              'refused, values that do not fit refused' % len(want),
              got == want and '0 0' in want, b.stderr if b.returncode else next(
                  ((lines[i], g, w) for i, (g, w) in enumerate(zip(got, want)) if g != w), len(got)))
        check('a count of up to 24 bits crosses the float exactly; a longer one comes back within the float\'s rounding',
              all(FX.f32_bits_to_count(FX.count_to_f32_bits(cc, 16), 16) == cc for cc in counts if abs(cc) < 2 ** 24)
              and all(abs(FX.f32_bits_to_count(FX.count_to_f32_bits(cc, 16), 16) - cc) <= 64
                      for cc in counts if abs(cc) <= 2 ** 31 - 129))
        text = FX.render_c(FX.compile_design(EVERY, 16))
        import re
        code = re.sub(r'/\*.*?\*/', '', text, flags=re.S)
        check('the C uses integers only: no float, no double, no division',
              not any(w in code for w in ('float', 'double', '/', '%')), [w for w in ('float', 'double', '/', '%') if w in code])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    for s in skipped:
        print('SKIPPED %s' % s)
    print('%d/%d checks passed%s' % (sum(ok), len(ok), ' (%d skipped)' % len(skipped) if skipped else ''))
    return 0 if all(ok) and not skipped else 1


if __name__ == '__main__':
    sys.exit(main())
