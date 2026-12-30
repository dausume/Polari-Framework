"""Selftest of robot_mounts.custom.tool_spindle_board's dock board (rm-head-10), host only: ONE board at a dock whose
engine serves two heads, each head's spindle design kept in a slot of the board's kept library and run when that head
docks. The chip's numbers are the UNO's as controlspace's firmware cases state them; the two heads, their gains and
limits, the rest design and what the converter's range and full duty mean are THIS SELFTEST'S choices.
From modules/:  PYTHONPATH=.:.. python3 -m robot_mounts.tool_dock_board_selftest
"""
import sys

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


SP = dict(J=2e-4, b=1e-3, w=40.0, period=0.005, screw_nm_per_rad=0.05)
KP, KI = 2 * SP['J'] * SP['w'] - SP['b'], SP['J'] * SP['w'] ** 2
DRV = TS.spindle_design('spin-drv', KP, KI, 60.0, 0.8, SP['period'])          # a driver: fast, up to 0.8 N m
NUT = TS.spindle_design('spin-nut', KP, KI, 20.0, 0.4, SP['period'])          # a nut runner: slower, half the torque
REST = TS.spindle_design('rest', KP, KI, 0.0, 0.1, SP['period'])              # no head: holds still, a tenth of a N m at most
H_DRV = dict(name='drv', engine_place='at-station', need_torque_nm='not stated', need_speed_rad_s='not stated')
H_NUT = dict(name='nut', engine_place='at-station', need_torque_nm='not stated', need_speed_rad_s='not stated')
SENSOR = dict(value_at_zero_code=-64.0, value_at_full_scale=64.0, source='selftest: a speed signal of -64 to +64 rad/s over the converter\'s range')
DRIVE = dict(value_at_full_duty=1.0, source='selftest: full duty means 1 N m at the bit')
LINK = dict(K.LINK, loop_name='dock-a')
HEADS = [dict(head=H_DRV, design=DRV, slot=0), dict(head=H_NUT, design=NUT, slot=1)]


def build(heads=HEADS, rest=REST, store=K.STORE, dock='dock-a', link=LINK):
    return SB.build_dock(dock, rest, heads, 'atmega328p', K.PINS, K.KNOBS, K.CAPS, SENSOR, DRIVE, link, K.BAUD_OP, store)


B = build()
pr = {p['head']: p for p in B['programs']}
check('ONE firmware project for the dock: the rest design compiled in (what the board runs with no head docked; off after a '
      'restart), and a program per head for the board\'s kept library: the driver in slot %d (%d bytes, travel +-%g rad/s, '
      '%g N m), the nut runner in slot %d (%d bytes, +-%g rad/s, %g N m). The sensor, the drive and the pins are the board\'s, '
      'so one converter code is %.3f rad/s for both'
      % (pr['drv']['slot'], pr['drv']['bytes'], pr['drv']['speed_hi_rad_s'], pr['drv']['torque_hi_nm'],
         pr['nut']['slot'], pr['nut']['bytes'], pr['nut']['speed_hi_rad_s'], pr['nut']['torque_hi_nm'], pr['drv']['rad_s_per_code']),
      B['project']['core']['name'] == 'rest' and B['project']['core']['at_restart'] == 'off' and (pr['drv']['slot'], pr['nut']['slot']) == (0, 1)
      and pr['drv']['torque_hi_nm'] == 0.8 and pr['nut']['speed_hi_rad_s'] == 20.0 and pr['drv']['rad_s_per_code'] == pr['nut']['rad_s_per_code'] == 0.125)
five = [dict(head=dict(H_DRV, name='h%d' % i), design=TS.spindle_design('d%d' % i, KP, KI, 20.0, 0.4, SP['period']), slot=i) for i in range(5)]
check('refused with the reason: two heads in one slot; a slot the board has not got (five heads, four slots); two designs of '
      'one name; a head whose engine is on the head and not at the station; a head design that asks more than full duty gives; '
      'a design too long for a slot; no dock named',
      'two heads' in bad(lambda: build([HEADS[0], dict(HEADS[1], slot=0)])) and '0 to 3' in bad(lambda: build(five))
      and 'used twice' in bad(lambda: build([HEADS[0], dict(head=H_NUT, design=DRV, slot=1)]))
      and 'at the station' in bad(lambda: build([dict(HEADS[0], head=dict(H_DRV, engine_place='on-head'))]))
      and 'only saturates' in bad(lambda: build([dict(HEADS[0], design=TS.spindle_design('big', KP, KI, 60.0, 1.5, SP['period']))]))
      and 'cannot be kept' in bad(lambda: build(store=dict(K.STORE, slot_bytes=48))) and 'name the dock' in bad(lambda: build(dock='')),
      (bad(lambda: build(five)), bad(lambda: build(store=dict(K.STORE, slot_bytes=48))), bad(lambda: build([dict(HEADS[0], head=dict(H_DRV, engine_place='on-head'))]))))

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


def run(db, w, seconds):
    end, peak = w.t + seconds, 0.0
    while w.t < end - 1e-12:
        w.u = db.advance(w.t, w.w)
        peak = max(peak, abs(w.u))
        w.step()
    return peak


db, w = SB.DockBoard(B), Spindle()
first = db.prepare()
lib = db.host.library()
again = db.prepare()
check('set-up keeps each head\'s program in its slot (sent and stored: %s) and the board\'s library then reads slot 0 \'%s\', slot 1 '
      '\'%s\', the other two empty; a second set-up finds them there and sends nothing. With no head docked a command is refused: '
      '"%s"' % (', '.join(first['kept']), lib[0]['design'], lib[1]['design'], db.command(enable=True)),
      first['kept'] == ['drv', 'nut'] and [x['state'] for x in lib] == ['kept', 'kept', 'empty', 'empty']
      and (lib[0]['design'], lib[1]['design']) == ('spin-drv', 'spin-nut') and again['kept'] == [] and 'no head is docked' in db.command(enable=True), (first, lib, again))
# the driver docks and works
w_before = db.dev.store.all_writes
d1 = db.dock('drv')
c = (db.command(enable=True), db.command(setpoint=50.0))
run(db, w, 1.0)
w_drv = w.w
on_refusals = (bad(db.undock), bad(lambda: db.dock('nut')))
db.command(setpoint=0.0)
run(db, w, 0.6)
db.command(enable=False)
run(db, w, 0.3)
u1 = db.undock()
# the nut runner docks at the same board
d2 = db.dock('nut')
w_after = db.dev.store.all_writes
too_fast = db.command(setpoint=50.0)
c2 = (db.command(enable=True), db.command(setpoint=15.0))
run(db, w, 1.0)
w_nut = w.w
w.screw, w.a = True, 0.0
peak = run(db, w, 3.0)
check('the driver docks (slot %d run; docking writes nothing to the kept storage, counted), is turned on and holds %.2f rad/s of the 50 asked. While its loop is on, '
      'taking it off and docking another are refused ("%s"). Turned off and undocked, the nut runner docks at the SAME board: '
      '50 rad/s is now outside its travel and refused, it holds %.2f of 15 rad/s, and on a screw that resists more the further '
      'in it stalls at %.3f N m, its own limit of 0.4 and not the driver\'s 0.8'
      % (d1['slot'], w_drv, on_refusals[0][:52], w_nut, abs(w.u)),
      d1 == dict(head='drv', slot=0, design='spin-drv') and c == ('applied', 'applied') and abs(w_drv - 50.0) < 0.3
      and 'loop is on' in on_refusals[0] and ('undock it first' in on_refusals[1]) and u1 == dict(head='drv')
      and w_after == w_before and d2['slot'] == 1 and 'outside the travel' in too_fast and c2 == ('applied', 'applied') and abs(w_nut - 15.0) < 0.3
      and abs(w.w) < 0.05 and 0.38 <= abs(w.u) <= 0.4 + 1e-9 and peak <= 0.4 + 1e-9, (d1, c, w_drv, on_refusals, too_fast, w_nut, w.w, w.u, peak))
# a power cut: RAM starts over, the kept storage stays
db2, w2 = SB.DockBoard(B, mem=db.dev.store.mem), Spindle()
back = db2.prepare()
run(db2, w2, 0.3)
st, u_rest = db2.report(), abs(w2.u)
d3 = db2.dock('nut')
db2.command(enable=True)
db2.command(setpoint=10.0)
run(db2, w2, 1.0)
check('after a power cut (the board\'s RAM starts over, its kept storage stays) both programs are still in their slots, so set-up '
      'sends nothing; the board comes back OFF on its rest design with no head docked (its drive %.3f N m), and the nut runner '
      'docks and holds %.2f of 10 rad/s without anything being loaded again' % (u_rest, w2.w),
      back['kept'] == [] and st is not None and not st.get('enable') and u_rest == 0.0 and db2.docked == 'nut' and d3['slot'] == 1 and abs(w2.w - 10.0) < 0.3, (back, st, w2.w))
check('refused: a head the dock keeps no program for; docking a second head while one is docked; undocking when none is; a board '
      'not built by build_dock',
      'keeps no program' in bad(lambda: SB.DockBoard(B).dock('saw')) and 'undock it first' in bad(lambda: db2.dock('drv'))
      and 'holds no head' in bad(lambda: SB.DockBoard(B).undock()) and 'build_dock' in bad(lambda: SB.DockBoard(dict(B, rest=None))))

# ---- cs-19: the board stops its spindle when its host is silent, and the host keeps it on by saying its last command again
BQ = build(link=dict(K.LINK_STOPS, loop_name='dock-a'))
QN = BQ['project']['link']['host_silence_periods']
limit_s = QN * SP['period']
dq, wq = SB.DockBoard(BQ), Spindle()
dq.prepare()
dq.dock('drv')
dq.command(setpoint=20.0, enable=True)
run(dq, wq, 2.0)                                    # eight times the limit
kept_on = (wq.w, dq.repeats, dq.fault())
dq.host_dead = True
t0, t_off = wq.t, None
while wq.t < t0 + 2 * limit_s:
    wq.u = dq.advance(wq.t, wq.w)
    if t_off is None and wq.u == 0.0:
        t_off = wq.t - t0
    wq.step()
dq.host_dead = False
run(dq, wq, 0.1)
said = dq.fault()
dq.command(enable=False)
run(dq, wq, 0.1)
cleared = dq.fault()
dq.command(setpoint=20.0, enable=True)
run(dq, wq, 1.0)
dn, wn = SB.DockBoard(B), Spindle()                 # the build that states 'never'
dn.prepare()
dn.dock('drv')
dn.command(setpoint=20.0, enable=True)
run(dn, wn, 0.5)                                    # the command has reached the board
dn.host_dead = True
run(dn, wn, 2.0)
check('THE HOST GOES SILENT (cs-19). A dock board built to turn its loop off after %d control periods (%.2f s) with no frame from '
      'its host: over 2 s of work, eight times that, the host says its last command again every %d ticks (half the limit, so one '
      'lost on the line does not stop the spindle; %d times) and the spindle holds %.2f of 20 rad/s with nothing reported wrong. '
      'The host dies: %.3f s later the board has taken its drive to 0 by itself. A host that comes back hears it from the '
      'reports ("%s"); it turns the loop off (nothing is then wrong) and on again, and the spindle runs (%.2f rad/s): nothing '
      'was latched. The build that states \'never\' is sent no repeats (%d) and runs on with its host dead (%.2f rad/s after '
      '2 s): that is what was stated for it'
      % (QN, limit_s, dq.alive_ticks, kept_on[1], kept_on[0], t_off if t_off is not None else float('nan'), said[:90], wq.w, dn.repeats, wn.w),
      abs(kept_on[0] - 20.0) < 0.3 and kept_on[1] >= 14 and kept_on[2] == '' and dq.alive_ticks == int(limit_s * K.KNOBS['tick_hz']) // 2
      and t_off is not None and limit_s / 2 - 0.01 <= t_off <= limit_s + 0.01 and 'turned its loop off by itself' in said and cleared == ''
      and abs(wq.w - 20.0) < 0.3 and dn.alive_ticks is None and dn.repeats == 0 and abs(wn.w - 20.0) < 0.3,
      (kept_on, t_off, said, cleared, wq.w, dn.repeats, wn.w))

print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
