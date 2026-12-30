"""Selftest of robot_mounts.custom.tool_spindle_board (rm-head-9), host only: a head's spindle design built as the
generated HAL firmware, and that board's model run against a spindle with a screw, beside the same design in floating
point with a perfect sensor and drive. The chip's numbers are the UNO's as controlspace's firmware cases state them;
what the converter's range and full duty mean are THIS SELFTEST'S choices, not a drive unit's.
From modules/:  PYTHONPATH=.:.. python3 -m robot_mounts.tool_spindle_board_selftest
"""
import sys

from controlspace.custom import control_sim as CS
from controlspace.custom import control_vm_cases as K
from robot_mounts.custom import tool_scene as TS
from robot_mounts.custom import tool_spindle_board as SB

ok = []


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


def bad(fn):
    try:
        fn()
    except ValueError as exc:
        return str(exc)
    return ''


# the spindle of tool_scene_selftest: inertia, friction, both poles of the speed loop at -w, a screw that resists more the further in
SP = dict(J=2e-4, b=1e-3, w=40.0, period=0.005, screw_nm_per_rad=0.05)
KP, KI = 2 * SP['J'] * SP['w'] - SP['b'], SP['J'] * SP['w'] ** 2
DESIGN = TS.spindle_design('spin', KP, KI, 60.0, 1.0, SP['period'])
HEAD = dict(name='drv', engine_place='at-station', need_torque_nm='not stated', need_speed_rad_s='not stated')
SENSOR = dict(value_at_zero_code=-64.0, value_at_full_scale=64.0, source='selftest: a speed signal of -64 to +64 rad/s over the converter\'s range')
DRIVE = dict(value_at_full_duty=1.0, source='selftest: full duty means 1 N m at the bit')
LINK = dict(K.LINK, loop_name='spindle')


def build(head=HEAD, design=DESIGN, sensor=SENSOR, drive=DRIVE, pins=K.PINS):
    return SB.build(head, design, 'atmega328p', pins, K.KNOBS, K.CAPS, sensor, drive, LINK, K.BAUD_OP, K.STORE)


B = build()
P = B['project']
check('the head\'s spindle design becomes the general HAL firmware project (%d files of plain C, the design compiled in as the '
      'board\'s core controller, off after a restart), and the answer says what one step is worth: one converter code is '
      '%.3f rad/s, one duty step %.5f N m, one count of the fixed point %.6f; it names what the head\'s row does not state '
      '(%d) and what is owed (%s)' % (len(P['files']), B['rad_s_per_code'], B['nm_per_duty_step'], B['count'], len(B['not_stated']), B['owed'][0][:28]),
      'ctl_core.h' in P['files'] and P['core']['at_restart'] == 'off' and P['core']['name'] == 'spin'
      and abs(B['rad_s_per_code'] - 0.125) < 1e-12 and abs(B['nm_per_duty_step'] - 1 / 255.0) < 1e-12 and len(B['not_stated']) == 2
      and (B['speed_lo_rad_s'], B['speed_hi_rad_s'], B['torque_hi_nm']) == (-60.0, 60.0, 1.0) and 'encoder' in B['owed'][0])
nolimit = dict(DESIGN, specs=dict(DESIGN['specs'], pid=dict(DESIGN['specs']['pid'], params={k: v for k, v in DESIGN['specs']['pid']['params'].items() if not k.startswith('out_')})))
check('refused with the reason: a head with no engine; a sensor that cannot read the speed the design may be asked; a drive '
      'whose full duty is below the design\'s torque limit; a design that turns both ways with no direction pin; a design '
      'whose output states no limit; a head whose work asks more torque than the design allows; a sensor or drive with no source',
      'no engine' in bad(lambda: build(head=dict(HEAD, engine_place='none')))
      and 'could not see' in bad(lambda: build(sensor=dict(SENSOR, value_at_full_scale=50.0)))
      and 'only saturates' in bad(lambda: build(drive=dict(DRIVE, value_at_full_duty=0.8)))
      and 'direction pin' in bad(lambda: build(pins=dict(K.PINS, dir_pin='')))
      and 'out_min / out_max' in bad(lambda: build(design=nolimit))
      and 'asks 1.5 N m' in bad(lambda: build(head=dict(HEAD, need_torque_nm=1.5)))
      and 'source' in bad(lambda: build(sensor=dict(SENSOR, source=''))) and 'source' in bad(lambda: build(drive=dict(DRIVE, source=''))))

DT = 0.001


class Spindle:
    def __init__(self):
        self.t, self.k, self.w, self.a, self.u, self.screw = 0.0, 0, 0.0, 0.0, 0.0, False

    def step(self):
        res = min(SP['screw_nm_per_rad'] * max(self.a, 0.0), abs(self.u)) if self.screw else 0.0
        self.w += DT * (self.u - res - SP['b'] * self.w) / SP['J']
        self.a += DT * self.w
        self.k += 1
        self.t = self.k * DT


def run_board(speed, seconds, screw, limit=1.0):
    w, bs = Spindle(), SB.BoardSpindle(B)
    w.screw = screw
    setup = bs.prepare()
    first = (bs.command(enable=True), bs.command(setpoint=speed))
    tr = []
    while w.t < seconds - 1e-12:
        w.u = max(-limit, min(limit, bs.advance(w.t, w.w)))
        w.step()
        tr.append((w.t, w.w, w.u))
    return w, bs, tr, setup, first


def run_float(speed, seconds, screw, limit=1.0):
    w, c = Spindle(), CS.Controller(DESIGN)
    w.screw = screw
    tr = []
    per = int(round(SP['period'] / DT))
    while w.t < seconds - 1e-12:
        if w.k % per == 0:
            w.u = max(-limit, min(limit, c.step({'sp': speed, 'y': w.w})['drive']))
        w.step()
        tr.append((w.t, w.w, w.u))
    return w, tr


wb, bs, trb, setup, first = run_board(20.0, 1.5, False)
wf, trf = run_float(20.0, 1.5, False)
tail_b, tail_f = [x[1] for x in trb[-500:]], [x[1] for x in trf[-500:]]
mean_b = sum(tail_b) / len(tail_b)
rep = bs.report()
check('the board, put on its compiled controller in %d ticks of set-up and commanded by two frames one after the other (enable, '
      '20 rad/s), runs the spindle free at 20 rad/s: its report shows both taken (enabled, setpoint 20) and answers the later '
      'one by its number (%s; a report carries the LAST command\'s answer, so a command followed at once by another is '
      'answered only through what the report shows). Over the last half second the speed is %.2f rad/s on average, between '
      '%.2f and %.2f (the floating-point design with a perfect sensor and drive: %.3f to %.3f): the board sees speed in '
      'steps of %.3f rad/s and sets torque in steps of %.5f N m, and holding 20 rad/s against friction takes %.4f N m, '
      '%.1f of those steps'
      % (setup, sorted(set(bs.answers.values())), mean_b, min(tail_b), max(tail_b), min(tail_f), max(tail_f), B['rad_s_per_code'],
         B['nm_per_duty_step'], SP['b'] * 20.0, SP['b'] * 20.0 / B['nm_per_duty_step']),
      first == ('applied', 'applied') and bs.answers == {bs.sent[-1]: 'applied'} and abs(mean_b - 20.0) < 0.5
      and max(tail_b) - min(tail_b) < 4.0 and max(tail_f) - min(tail_f) < 0.01 and rep['design'] == 'spin' and rep['enable'] is True
      and abs(rep['setpoint'] - 20.0) < 1e-3, (first, bs.answers, mean_b, min(tail_b), max(tail_b), rep))

wb2, bs2, trb2, _s, _f = run_board(20.0, 4.0, True)
wf2, trf2 = run_float(20.0, 4.0, True)
check('a screw that resists more the further it is in: the board drives it to the design\'s torque limit and stops there, as the '
      'floating-point design does: both end stalled at 1 N m with the screw %.2f rad in on the board and %.2f rad in floating '
      'point (%.1f %% apart); the board\'s last report says the same (output %.3f N m, saturated)'
      % (wb2.a, wf2.a, 100.0 * abs(wb2.a - wf2.a) / wf2.a, bs2.report()['output']),
      abs(wb2.u - 1.0) < 1e-9 and abs(wf2.u - 1.0) < 1e-9 and abs(wb2.w) < 0.05 and abs(wf2.w) < 0.05 and abs(wb2.a - wf2.a) / wf2.a < 0.02
      and abs(bs2.report()['output'] - 1.0) < 1e-3 and bs2.report()['saturated'] is True, (wb2.a, wf2.a, wb2.u, wb2.w, bs2.report()))

bs3 = SB.BoardSpindle(B)
before = bs3.command(enable=True)
bs3.prepare()
check('before it is put on its controller the board takes no command; on it, a speed outside the design\'s travel is refused '
      'by the host before a byte is sent; and the frames go at the line\'s speed (%d bytes a tick at %d Bd)' % (bs3.bytes_per_tick, K.KNOBS['baud']),
      'prepare' in before and 'outside the travel' in bs3.command(setpoint=80.0) and not bs3.pending and bs3.bytes_per_tick == 11
      and bs3.command(enable=True) == 'applied' and len(bs3.pending) > 11, (before, bs3.pending))

print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
