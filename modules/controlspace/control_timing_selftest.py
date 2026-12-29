"""Selftest of controlspace.custom.control_timing (cs-13): the timing profile of one implementation of a loop, as
simplified numbers. Pure Python; the profile kept in the repository is measured by control_vm_firmware_avr_selftest.

    PYTHONPATH=.:.. python3 -m controlspace.control_timing_selftest
"""
import inspect
import json
import os
import sys
from types import SimpleNamespace

from controlspace.custom import control_timing as TM
from controlspace.objects.control.ControlTimingProfile import ControlTimingProfile

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


def bad(fn):
    try:
        fn()
    except ValueError as e:
        return str(e)
    return ''


IMPL = dict(f_cpu_hz=16000000, tick_hz=1000, baud=115200)
T = [TM.entry('step', 0.0009, 'made up for this selftest', 'd1', 'interpreted', 14400),
     TM.entry('step', 0.0003, 'made up for this selftest', 'd1', 'compiled', 4800),
     TM.entry('load', 0.080, 'made up for this selftest', 'd1'),
     TM.entry('select', 0.030, 'made up for this selftest'),
     TM.entry('use-core', 0.010, 'made up for this selftest'),
     TM.entry('use-program', 0.012, 'made up for this selftest'),
     TM.entry('restart-hold', 0.110, 'made up for this selftest'),
     TM.entry('keep', None, 'not measured in this selftest')]
P = TM.profile('p1', 'arm-a', 'joint2', None, 'board-x', IMPL, T, 'arm-a-reachable', 'nothing: numbers made up for this selftest', '')
check('a timing states its action, its seconds and where the number comes from; a step also its design and form; refused: '
      'an action that is not one of the %d, a step with no form, a form on another action, a load with no design, 0 or '
      'negative seconds, no basis; None is allowed and means NOT measured'
      % len(TM.ACTIONS),
      'one of' in bad(lambda: TM.entry('jump', 1.0, 'x')) and 'states its form' in bad(lambda: TM.entry('step', 1.0, 'x', 'd'))
      and 'states its form' in bad(lambda: TM.entry('select', 1.0, 'x', '', 'compiled')) and 'state the design' in bad(lambda: TM.entry('load', 1.0, 'x'))
      and 'never 0' in bad(lambda: TM.entry('select', 0, 'x')) and 'never 0' in bad(lambda: TM.entry('select', -1.0, 'x'))
      and 'state its basis' in bad(lambda: TM.entry('select', 1.0, ' ')) and TM.entry('keep', None, 'why')['seconds'] is None)
check('a profile states its board, what it was measured on and its build\'s clock, tick and baud; the same timing twice is '
      'refused; an arm, joint, binding and pose set may be None, which means not bound',
      'state its name' in bad(lambda: TM.profile('p', None, None, None, '', IMPL, T, None, 'x', ''))
      and 'f_cpu_hz' in bad(lambda: TM.profile('p', None, None, None, 'b', dict(tick_hz=1, baud=1), T, None, 'x', ''))
      and 'stated twice' in bad(lambda: TM.profile('p', None, None, None, 'b', IMPL, T + [T[3]], None, 'x', ''))
      and TM.profile('p', None, None, None, 'b', IMPL, T, None, 'x', '')['arm'] is None)
check('asking for a time: the measured one is given; one that was NOT measured, or that the profile does not have, is refused '
      'with the reason, and is never read as 0',
      TM.seconds(P, 'select') == 0.030 and TM.seconds(P, 'step', 'd1', 'compiled') == 0.0003
      and 'was not measured (not measured in this selftest)' in bad(lambda: TM.seconds(P, 'keep'))
      and 'has no timing for part' in bad(lambda: TM.seconds(P, 'part')) and 'has no timing for load d2' in bad(lambda: TM.seconds(P, 'load', 'd2')))
r_i, r_c = TM.rate(P, 'd1', 'interpreted', 0.001), TM.rate(P, 'd1', 'compiled', 0.001)
check('compiled against interpreted, as the share of the period one step takes: at a 1 ms period the interpreted step takes '
      '%.0f %% and the compiled %.0f %%; at 0.5 ms the interpreted one does not fit (%s) and the compiled does (%s)'
      % (r_i['fraction'] * 100, r_c['fraction'] * 100, TM.rate(P, 'd1', 'interpreted', 0.0005)['fits'], TM.rate(P, 'd1', 'compiled', 0.0005)['fits']),
      abs(r_i['fraction'] - 0.9) < 1e-12 and abs(r_c['fraction'] - 0.3) < 1e-12 and r_i['fits'] and r_c['fits']
      and not TM.rate(P, 'd1', 'interpreted', 0.0005)['fits'] and TM.rate(P, 'd1', 'compiled', 0.0005)['fits']
      and 'state the period' in bad(lambda: TM.rate(P, 'd1', 'compiled', 0)))
sl, ss = TM.swap(P, 'd1', 'load'), TM.swap(P, 'd1', 'select')
pl = TM.plan(P, 5.0, 'd1', 'load')
check('a swap with the loop on is use-core, then the load (or the select), then use-program: over the link %.0f ms of which '
      'the core holds %.0f; out of the kept library %.0f ms (core %.0f). As the simplified side plays it, asked at 5 s: the '
      'running program goes on until %.3f s, the core holds until %.3f s, then the new program starts from rest'
      % (sl['total_s'] * 1e3, sl['hold_s'] * 1e3, ss['total_s'] * 1e3, ss['hold_s'] * 1e3, pl[1][0], pl[2][0]),
      abs(sl['total_s'] - 0.102) < 1e-12 and abs(sl['hold_s'] - 0.092) < 1e-12 and abs(ss['total_s'] - 0.052) < 1e-12
      and [w for w, _s in sl['steps']] == ['use-core', 'load', 'use-program'] and abs(pl[1][0] - 5.010) < 1e-12 and abs(pl[2][0] - 5.102) < 1e-12
      and pl[0][0] == 5.0 and 'one of' in bad(lambda: TM.swap(P, 'd1', 'flash')) and 'no timing for load d2' in bad(lambda: TM.swap(P, 'd2', 'load')))
S = TM.simplified(P, {'d1': 0.001})
check('what the simplified simulation side takes: for each design and form the step\'s share of its period, for each design '
      'its swap, the restart time, the arm, the joint and the pose set that limits its poses; what was not measured is '
      'LISTED (%s) and nothing is filled in for it' % S['not_measured'],
      S['arm'] == 'arm-a' and S['joint'] == 'joint2' and S['pose_set'] == 'arm-a-reachable' and S['not_measured'] == ['keep']
      and sorted(S['step']['d1']) == ['compiled', 'interpreted'] and S['swap']['d1']['load'] == sl and S['restart_hold_s'] == 0.110
      and S['swap']['(a kept program)']['select'] == TM.swap(P, '', 'select') and 'keep' not in json.dumps(S['swap']), S)
m = SimpleNamespace()
TM.keep(m, P)
rw = m.objectTables['ControlTimingProfile']['p1']
P2 = TM.profile('p2', None, None, None, 'board-x', IMPL, T, None, 'x', '')
TM.keep(m, P2)
sig = inspect.signature(ControlTimingProfile.__init__)
check('kept in the control systems model as a ControlTimingProfile row and read back equal; the class\'s fields are exactly '
      'control_timing.FIELDS; a profile not bound to an arm keeps empty text there and reads back as None',
      TM.from_row(rw) == P and [f for f, _t, _m in TM.FIELDS] == [n for n in sig.parameters if n not in ('self', 'manager')]
      and sorted(TM.row(P)) == sorted(f for f, _t, _m in TM.FIELDS) and m.objectTables['ControlTimingProfile']['p2'].arm == ''
      and TM.from_row(m.objectTables['ControlTimingProfile']['p2']) == P2, (TM.row(P), list(sig.parameters)))
# ---------------------------------------------------------------- ranges and samples (cs-13b)
lo, hi = TM.wire_range(37, 57, 115200, 0.0027, 96)
check('a link action\'s shortest and longest time FROM BYTE COUNTS: 37 + 57 bytes at 115200 baud, 10 bits a byte, is %.3f ms '
      'on the wire; with 2.7 ms of processing the shortest is %.3f ms, and waiting for one 96-byte frame already leaving '
      'makes the longest %.3f ms. The processing time is the caller\'s (no default). An estimate is widened to hold what '
      'was measured, and how many measurements lay outside it is counted'
      % (94 * 10 / 115200.0 * 1e3, lo * 1e3, hi * 1e3),
      abs(lo - (94 * 10 / 115200.0 + 0.0027)) < 1e-15 and abs(hi - lo - 96 * 10 / 115200.0) < 1e-15
      and 'state processing_s' in bad(lambda: TM.wire_range(37, 57, 115200, None, 96)) and 'whole number' in bad(lambda: TM.wire_range(0, 57, 115200, 0.0, 96))
      and TM.widened(0.010, 0.020, [0.012, 0.025, 0.009]) == (0.009, 0.025, 2) and TM.widened(0.010, 0.020, [0.015]) == (0.010, 0.020, 0))
TR = [TM.entry('use-core', 0.012, 'made up', min_seconds=0.010, max_seconds=0.019, range_basis='made up for this selftest'),
      TM.entry('select', 0.030, 'made up'), TM.entry('keep', None, 'not measured in this selftest'),
      TM.entry('step', 0.0009, 'made up', 'd1', 'interpreted', None, 0.0006, 0.0009, 'made up for this selftest')]
PR = TM.profile('pr', None, None, None, 'board-x', IMPL, TR, None, 'nothing: made up', '')
s1, s1b, s2 = TM.samples(PR, 'use-core', '', '', 10, 1), TM.samples(PR, 'use-core', '', '', 10, 1), TM.samples(PR, 'use-core', '', '', 10, 2)
many = [TM.samples(PR, 'use-core', '', '', 10, k) for k in range(200)]
check('samples for ONE simulation: 10 times, the shortest (10 ms) and the longest (19 ms) both among them, the other eight '
      'inside the range; the same seed gives the same list (a run can be replayed), another simulation\'s seed another list; '
      'over 200 simulations every list holds both ends and the ends fall at different places (%d different places for the '
      'shortest)' % len({m_.index(0.010) for m_ in many}),
      len(s1) == 10 and min(s1) == 0.010 and max(s1) == 0.019 and s1.count(0.010) == 1 and s1.count(0.019) == 1 and s1 == s1b and s1 != s2
      and all(min(m_) == 0.010 and max(m_) == 0.019 and all(0.010 <= x <= 0.019 for x in m_) for m_ in many)
      and len({m_.index(0.010) for m_ in many}) >= 8 and len({round(x, 9) for m_ in many for x in m_}) > 1500, (s1, s2))
dr = TM.draw(PR, 10, 7)
check('a timing with one measurement and no range gives that time every '
      'time (select: %s); one that was not measured and has no range is refused, and draw() leaves it out and lists it '
      '(%s); a range must be in order, hold the measured time and state where it comes from; n is at least 2 and the '
      'seed is stated' % (sorted(set(TM.samples(PR, 'select', '', '', 10, 1))), dr['not_sampled']),
      TM.samples(PR, 'select', '', '', 10, 1) == [0.030] * 10 and 'was not measured' in bad(lambda: TM.samples(PR, 'keep', '', '', 10, 1))
      and dr['not_sampled'] == ['keep'] and sorted(k for k in dr if k != 'not_sampled') == [('select', '', ''), ('step', 'd1', 'interpreted'), ('use-core', '', '')]
      and dr[('use-core', '', '')] == TM.samples(PR, 'use-core', '', '', 10, 7) and min(dr[('step', 'd1', 'interpreted')]) == 0.0006
      and 'must be in order and hold' in bad(lambda: TM.entry('select', 0.030, 'x', min_seconds=0.031, max_seconds=0.04, range_basis='x'))
      and 'both ends' in bad(lambda: TM.entry('select', 0.030, 'x', min_seconds=0.02))
      and 'where its range comes from' in bad(lambda: TM.entry('select', 0.030, 'x', min_seconds=0.02, max_seconds=0.04))
      and 'at least 2' in bad(lambda: TM.samples(PR, 'use-core', '', '', 1, 1)) and 'seed' in bad(lambda: TM.samples(PR, 'use-core', '', '', 10, None))
      and TM.from_row(TM.row(PR)) == PR, dr)

KEPT = TM.load_file(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'custom', 'timing_profiles', 'atmega328p-bench-loop.json'))
steps = {}
for t in KEPT['timings']:
    if t['action'] == 'step':
        steps.setdefault(t['design'], {})[t['form']] = t['seconds']
ratio = sorted(v['interpreted'] / v['compiled'] for v in steps.values())
ks = TM.swap(KEPT, 'general', 'load')
check('the profile kept in the repository (measured by control_vm_firmware_avr_selftest on %s; build %s...) loads and is '
      'usable: %d designs timed in both forms, interpreted %.2f to %.2f times the compiled step, every one under 1 ms; a swap '
      'to the general controller %.1f ms, out of the kept library %.1f ms; it is not bound to an arm (arm None, no pose '
      'set), and its keep is not measured'
      % (KEPT['measured_on'], KEPT['implementation']['project_sha256'][:12], len(steps), ratio[0], ratio[-1], ks['total_s'] * 1e3,
         TM.swap(KEPT, '', 'select')['total_s'] * 1e3),
      len(steps) == 4 and all(sorted(v) == ['compiled', 'interpreted'] and v['compiled'] < v['interpreted'] < 0.001 for v in steps.values())
      and 0.05 < ks['total_s'] < 0.5 and KEPT['arm'] is None and KEPT['pose_set'] is None
      and 'was not measured' in bad(lambda: TM.seconds(KEPT, 'keep')) and len(KEPT['implementation']['project_sha256']) == 64
      and all(t['basis'] for t in KEPT['timings']), (steps, ks))
kd = TM.draw(KEPT, 10, 20261229)
ku = TM.find(KEPT, 'use-core')
check('the kept profile sampled for a simulation: every timing but the keep gives 10 times; use-core between %.2f and %.2f '
      'ms (estimated from its bytes), a load of the general controller between %.1f and %.1f ms, a step between its best '
      'and worst measured period; the restart, measured once, gives its one time'
      % (ku['min_seconds'] * 1e3, ku['max_seconds'] * 1e3, min(kd[('load', 'general', '')]) * 1e3, max(kd[('load', 'general', '')]) * 1e3),
      kd['not_sampled'] == ['keep'] and all(len(v) == 10 for k, v in kd.items() if k != 'not_sampled')
      and min(kd[('use-core', '', '')]) == ku['min_seconds'] and max(kd[('use-core', '', '')]) == ku['max_seconds'] and ku['min_seconds'] < ku['max_seconds']
      and len(set(kd[('restart-hold', '', '')])) == 1
      and all(t['min_seconds'] is not None and t['min_seconds'] < t['max_seconds'] for t in KEPT['timings'] if t['action'] == 'step'), kd)

print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
