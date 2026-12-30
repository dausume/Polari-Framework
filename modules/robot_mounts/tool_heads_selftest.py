"""Selftest of robot_mounts.custom.tool_heads: the rows of a swappable head, what the arm carries, the engine at the
bit, who takes the torque, and the only order a swap or a job at a dock may happen in.
Host only; no server, no engine. Every number below is a selftest choice worked by hand, not a fact of any arm, head
or dock.   From modules/:  PYTHONPATH=.:.. python3 -m robot_mounts.tool_heads_selftest"""
import importlib
import inspect
import json
import sys
from types import SimpleNamespace

from robot_mounts import robot_mounts_basis as B, robot_mounts_seed as S
from robot_mounts.custom import tool_heads as TH

ok = []


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


def args(cls):
    return [p for p in inspect.signature(getattr(cls.__init__, '__wrapped__', cls.__init__)).parameters.values()
            if p.name not in ('self', 'manager')]


def bad(fn):
    try:
        fn()
    except ValueError as exc:
        return str(exc)
    return ''


M = SimpleNamespace(objectTables={c.__name__: {} for c in B.ROBOT_MOUNTS_CLASSES})
SRC = 'selftest choice'


def row(cls, **k):
    d = {p.name: p.default for p in args(cls)}
    unknown = set(k) - set(d)
    assert not unknown, unknown
    d.update(k)
    M.objectTables[cls.__name__][d['name']] = SimpleNamespace(**d)


TOOL = (B.RoboticToolCoupling, B.RoboticToolHead, B.RoboticToolStation)
check('the three rows: every argument has a default, manager comes last, no number has a default value, and a drive '
      'unit is named, never described (no row holds a motor, gearbox or rating figure)',
      all(p.default is not inspect.Parameter.empty for c in TOOL for p in args(c))
      and all(list(inspect.signature(getattr(c.__init__, '__wrapped__', c.__init__)).parameters)[-1] == 'manager' for c in TOOL)
      and all(p.default is None for c in TOOL for p in args(c) if p.annotation is float)
      and not [p.name for c in TOOL for p in args(c)
               if any(w in p.name for w in ('gear', 'motor', 'encoder', 'rated', 'inertia', 'resistance', 'constant'))]
      and 'drive_unit_ref' in [p.name for p in args(B.RoboticToolHead)]
      and 'drive_unit_ref' in [p.name for p in args(B.RoboticToolStation)])

# ---- a coupling on a wrist link: face 0.05 m out along the link's x, which is the coupling's axis
FACE = json.dumps(dict(at_m=[0.05, 0.0, 0.0], axis=[1, 0, 0], x_axis=[0, 1, 0]))
row(B.RoboticToolCoupling, name='cp', arm_ref='arm-a', on_link='wrist', face_json=FACE, arm_half_mass_kg=0.10,
    head_half_mass_kg=0.05, seat='three balls on three grooves', lock_kind='spring-ball-lock',
    lock_holds_without_power='yes', lock_torque_nm='2.0', lock_axial_n='150', lock_moment_nm='not stated',
    repeat_m='not stated', lines_json=json.dumps([dict(name='p', kind='power'), dict(name='s', kind='signal')]), source=SRC)
# a driver with its engine in the head, and the same driver as a bare spindle driven from the dock
row(B.RoboticToolHead, name='drv-in', coupling_ref='cp', kind='driver', mass_kg=0.20, com_json='[0.0, 0.0, 0.04]',
    tool_point_json='[0, 0, 0.12]', spindle_axis_json='[0, 0, 1]', engine_place='in-head', drive_unit_ref='unit-s',
    engine_at_json='[0.0, 0.02, 0.06]', spindle_ratio=4.0, spindle_efficiency='0.8', spindle_torque_nm='3.0',
    spindle_speed_rad_s='10', source=SRC)
row(B.RoboticToolHead, name='drv-st', coupling_ref='cp', kind='driver', mass_kg=0.20, com_json='[0.0, 0.0, 0.04]',
    tool_point_json='[0, 0, 0.12]', spindle_axis_json='[0, 0, 1]', engine_place='at-station', spindle_ratio=1.0,
    spindle_efficiency='not stated', spindle_torque_nm='3.0', spindle_speed_rad_s='not stated', source=SRC)
row(B.RoboticToolHead, name='grip', coupling_ref='cp', kind='gripper', mass_kg=0.30, com_json='[0, 0, 0.05]',
    engine_place='none', source=SRC)
for n in ('p1', 'p2', 'p3'):
    row(B.RoboticToolStation, name=n, kind='rack-pocket', coupling_ref='cp', lock_kind='spring-detent',
        lock_holds_without_power='yes', hold_torque_nm='not stated', hold_axial_n='not stated',
        hold_moment_nm='not stated', senses_seated='yes', feeds_head='no', source=SRC)
row(B.RoboticToolStation, name='dock', kind='jig-dock', jig_ref='jig-1', coupling_ref='cp', lock_kind='vice',
    lock_holds_without_power='yes', hold_torque_nm='4.0', hold_axial_n='200', hold_moment_nm='not stated',
    senses_seated='yes', drive_unit_ref='unit-d', feeds_head='no', source=SRC)
row(B.RoboticToolStation, name='rest', kind='rack-pocket', coupling_ref='cp', lock_kind='none', senses_seated='no',
    feeds_head='no', source=SRC)

cp = TH.read_coupling(M, 'cp')
h_in, h_st, grip = (TH.read_head(M, n) for n in ('drv-in', 'drv-st', 'grip'))
dock, rest = TH.read_station(M, 'dock'), TH.read_station(M, 'rest')
pockets = [TH.read_station(M, n) for n in ('p1', 'p2', 'p3')]

# ---- what the arm carries
c0 = TH.carried(cp)
c1 = TH.carried(cp, h_in, dict(mass_kg=0.25))
# by hand: 0.10 + 0.05 at the face, 0.20 at z 0.04, 0.25 at (0, 0.02, 0.06) -> 0.60 kg; com z = (0.008 + 0.015) / 0.6,
# com y = 0.005 / 0.6; on the link the coupling's z is the link's x and its x is the link's y, so its y is the link's z
check('carried: with no head only the coupling\'s arm half (0.10 kg); with the driver whose engine is in the head '
      '0.60 kg, centre of mass by hand, given in the coupling\'s frame and on the link (face 0.05 m out along the '
      'link\'s x)',
      c0['total_kg'] == 0.10 and len(c0['loads']) == 1 and abs(c1['total_kg'] - 0.60) < 1e-12
      and abs(c1['com_m'][2] - 0.023 / 0.6) < 1e-12 and abs(c1['com_m'][1] - 0.005 / 0.6) < 1e-12
      and abs(c1['com_on_link_m'][0] - (0.05 + 0.023 / 0.6)) < 1e-12 and abs(c1['com_on_link_m'][2] - 0.005 / 0.6) < 1e-12
      and abs(c1['tool_point_on_link_m'][0] - 0.17) < 1e-12 and c1['unknown'] == [], c1)
c2 = TH.carried(cp, h_in)
c3 = TH.carried(cp, h_st)
check('carried: an engine in the head whose mass is not given makes the total UNKNOWN, never lighter; the same '
      'driver with its engine at the dock weighs 0.35 kg on the arm, 0.25 kg less than with the engine in the head',
      c2['total_kg'] is None and 'the mass of drive unit unit-s in the head' in c2['unknown']
      and abs(c3['total_kg'] - 0.35) < 1e-12 and abs(c1['total_kg'] - c3['total_kg'] - 0.25) < 1e-12, (c2, c3))

# ---- the engine at the bit
s1 = TH.spindle(h_in, None, dict(name='unit-s', torque_nm=1.0, speed_rad_s=60.0))
s2 = TH.spindle(h_in, None, dict(torque_nm=0.9, speed_rad_s=60.0))
check('spindle, engine in the head: torque at the bit = unit torque x ratio x efficiency (1.0 x 4 x 0.8 = 3.2 N m), '
      'speed = unit speed / ratio (15 rad/s); against the work\'s 3.0 N m and 10 rad/s it passes with 6.7 % to spare; '
      'a unit of 0.9 N m gives 2.88 N m and is refused',
      s1['ok'] is True and abs(s1['torque_nm'] - 3.2) < 1e-12 and abs(s1['speed_rad_s'] - 15.0) < 1e-12
      and abs(s1['torque_margin'] - (3.2 / 3.0 - 1)) < 1e-12 and s2['ok'] is False and '2.88' in s2['why'], (s1, s2))
s3 = TH.spindle(h_st, dock, dict(name='unit-d', torque_nm=5.0, speed_rad_s=20.0))
check('spindle, engine at the dock: the dock\'s unit is the engine; with the head\'s efficiency and the work\'s speed '
      'not stated the answer is unknown (None), not a pass; a rack pocket has no unit (refused); with no station '
      'named it is unknown; figures of another unit are refused; a gripper turns nothing',
      s3['ok'] is None and s3['drive_unit'] == 'unit-d' and s3['torque_nm'] is None and s3['speed_rad_s'] == 20.0
      and len(s3['unknown']) == 2 and TH.spindle(h_st, pockets[0], {})['ok'] is False
      and TH.spindle(h_st, None, {})['ok'] is None
      and 'unit-x' in bad(lambda: TH.spindle(h_st, dock, dict(name='unit-x')))
      and TH.spindle(grip)['why'] == 'this head turns nothing', s3)

# ---- who takes the torque
r1 = TH.reaction(3.0, cp, dock)
r2 = TH.reaction(3.0, cp)
r3 = TH.reaction(1.0, cp, None, arm_about_axis_nm=1.5)
check('reaction: at the dock the dock must hold 3.0 x 1.25 = 3.75 N m and holds 4.0 (passes); on the arm the coupling '
      'holds 2.0 < 3.75 (refused); 1.0 N m on the arm needs 1.25 from both the coupling (2.0) and the arm (1.5 '
      'stated): passes; the arm\'s figure left out is unknown, not a pass; a station with no lock takes no torque',
      r1['ok'] is True and r1['must_hold_torque_nm'] == 3.75 and r1['taken_by'] == 'dock'
      and r2['ok'] is False and 'holds 2' in r2['why'] and r3['ok'] is True
      and TH.reaction(1.0, cp)['ok'] is None and TH.reaction(1.0, cp, rest)['ok'] is False, (r1, r2, r3))
r4 = TH.reaction(3.0, cp, dock, press_force_n=180.0)
check('reaction with a press force: 180 N x 1.25 = 225 N along the axis, the dock holds 200: refused, with the words',
      r4['ok'] is False and r4['must_hold_axial_n'] == 225.0 and '225' in r4['why'], r4)

# ---- hazards
hz, un = TH.hazards(cp, [h_in, h_st, grip], pockets + [dock, rest])
check('hazards: a head fed only through the coupling cannot be let go of while it runs (D-mfc-8 has the arm let '
      'go); a station with no lock and one that does not report a seated head are named; the coupling\'s '
      'repeatability is listed as not stated',
      any('cannot let go' in h and 'drv-in' in h for h in hz) and any("'rest' has no lock" in h for h in hz)
      and any("'rest' does not report" in h for h in hz) and any('same place' in u for u in un)
      and not any('drv-st' in h for h in hz), (hz, un))
weak = dict(cp, holds_without_power=False, lock_kind='powered-latch', feeds_power=False)
hz2, _ = TH.hazards(weak, [h_in, h_st, grip], pockets[:1])
check('hazards: a coupling that lets go without power; an engine in the head that nothing feeds; a head that needs '
      'a drive unit at a dock when no dock has one; three heads and one pocket',
      any('falls when power is lost' in h for h in hz2) and any('neither the coupling nor any station feeds' in h for h in hz2)
      and any('no dock has one' in h for h in hz2) and any('3 head(s) and 1 rack pocket(s)' in h for h in hz2), hz2)

# ---- the order of a swap
def changer(on_arm='grip', **kw):
    seated = {'p1': 'drv-in', 'p2': 'drv-st', 'p3': 'grip'}
    seated = {s: h for s, h in seated.items() if h != on_arm}
    return TH.Changer(cp, [h_in, h_st, grip], pockets + [dock, rest], seated, on_arm=on_arm, **kw)


c = changer()
sw = c.swap('p3', 'p2')
check('swap: gripper put down in its pocket, the driver taken from another, in the one order allowed: at the pocket, '
      'pocket locked, coupling unlocked, away; at the other, coupling locked, pocket unlocked, away',
      sw['ok'] and sw['done'] == ['at p3', 'station p3 locked', 'coupling unlocked', 'left p3', 'at p2',
                                  'coupling locked onto drv-st', 'station p2 unlocked', 'left p2']
      and c.on_arm == 'drv-st' and c.seated['p3'] == 'grip' and c.seated['p2'] is None and c.rides_on_arm() == 'drv-st', sw)
c = changer()
n1 = c.unlock_coupling()
c.arrive('p3')
n2 = c.unlock_coupling()
c.lock_station('p3')
c.unlock_coupling()
n3 = c.unlock_station('p3')
check('a head is never held by nothing: the coupling does not unlock in the air ("it would fall"), nor in a pocket '
      'that is not locked yet; a pocket does not unlock a head the coupling is not locked onto; each refusal changes '
      'nothing',
      n1 == dict(ok=False, why="head 'grip' is in no station: it would fall") and n2['ok'] is False
      and 'not locked' in n2['why'] and n3['ok'] is False and 'held by nothing' in n3['why']
      and c.on_arm is None and c.station_locked['p3'] is True, (n1, n2, n3))
c = changer()
n4 = c.put_down('p1')
c2_ = changer()
c2_.arrive('p3'); c2_.lock_station('p3')
n5 = c2_.leave()
check('a pocket that holds a head takes no second one (refused before anything is done); the arm does not pull away '
      'while pocket and coupling both hold the head',
      n4['ok'] is False and n4['done'] == [] and "holds head 'drv-in'" in n4['why'] and c.seated['p1'] == 'drv-in'
      and n5['ok'] is False and 'both hold' in n5['why'], (n4, n5))

# ---- a job at the dock
c = changer(on_arm='drv-st')
w = c.work('dock', 3.0, let_go=True)
mid = (c.on_arm, c.running, c.torque_taken_by(), c.rides_on_arm(), c.power_lost())
n6 = c.unlock_station('dock')
f = c.finish('dock')
check('work at the dock, engine at the dock, the arm lets go (D-mfc-8): seated, dock locked, coupling unlocked, '
      'running; the dock takes the torque, the arm carries no head, and nothing falls if power is lost; the dock '
      'does not unlock while the spindle runs; finishing stops it, takes the head back, unlocks the dock and leaves',
      w['ok'] and w['done'] == ['at dock', 'station dock locked', 'coupling unlocked', 'drv-st running']
      and mid == (None, 'drv-st', 'dock', None, []) and n6['ok'] is False
      and f['ok'] and f['done'] == ['drv-st stopped', 'coupling locked onto drv-st', 'station dock unlocked', 'left dock']
      and c.on_arm == 'drv-st' and c.seated['dock'] is None, (w, mid, f))
c = changer(on_arm='drv-in')
w2 = c.work('dock', 3.0, let_go=True)
c = changer(on_arm='drv-in')
w3 = c.work('dock', 3.0, let_go=False)
n7 = c.unlock_coupling()
check('the same job with the engine IN the head, fed through the coupling: with the arm letting go nothing feeds '
      'the engine, so it does not start; with the arm staying on it runs, and the coupling then refuses to unlock',
      w2['ok'] is False and 'nothing feeds' in w2['why'] and w3['ok'] and c.torque_taken_by() == 'dock'
      and n7['ok'] is False and 'fed through the coupling' in n7['why'], (w2, w3, n7))
c = changer(on_arm='drv-in')
n8 = c.start('drv-in', 1.0)
c = changer(on_arm='drv-in', free_run_torque_nm=1.5)
n9, n10 = c.start('drv-in', 1.0), None
c.stop()
n10 = c.start('drv-in', 1.3)
c = changer(on_arm='drv-st')
c.arrive('dock'); c.lock_station('dock')
n11 = c.start('drv-st', 3.5)
check('a spindle runs off a station only up to a torque the caller has shown the arm and coupling to hold (1.0 N m '
      'x 1.25 within 1.5: runs, taken by the arm; 1.3 N m: refused; nothing shown: refused); at the dock 3.5 N m '
      'needs 4.375 > the dock\'s 4.0: refused',
      n8['ok'] is False and n9['ok'] and n10['ok'] is False and n11['ok'] is False and '4.375' in n11['why'], (n8, n9, n10, n11))
c = TH.Changer(weak, [grip], [rest], {}, on_arm='grip')
p1_ = c.power_lost()
c.arrive('rest'); c.unlock_coupling(); c.leave()
check('power lost: a head on a coupling that lets go without power falls, and the state says so; resting in a '
      'pocket with no lock it does not; every head is in exactly one place at the start, or the changer is refused',
      p1_ == ["head 'grip' is held by nothing without power"] and c.power_lost() == [] and c.seated['rest'] == 'grip'
      and 'exactly one place' in bad(lambda: TH.Changer(cp, [h_in, grip], pockets, {'p1': 'grip'})), p1_)

# ---- refusals of the rows
def with_row(cls, name, **k):
    keep = M.objectTables[cls.__name__][name]
    M.objectTables[cls.__name__]['tmp'] = SimpleNamespace(**dict(vars(keep), name='tmp', **k))
    return 'tmp'


check('rows that do not say enough are refused with the words: a face without a second direction, a lock kind not '
      'in the list, power not said yes or no, an engine with no spindle axis or ratio, an engine in the head with '
      'no drive unit named, a station whose lock is not stated, a head on another coupling',
      'x_axis' in bad(lambda: TH.read_coupling(M, with_row(B.RoboticToolCoupling, 'cp', face_json='{"at_m": [0,0,0], "axis": [1,0,0]}')))
      and 'lock_kind is one of' in bad(lambda: TH.read_coupling(M, with_row(B.RoboticToolCoupling, 'cp', lock_kind='glue')))
      and "'yes' or 'no'" in bad(lambda: TH.read_coupling(M, with_row(B.RoboticToolCoupling, 'cp', lock_holds_without_power='')))
      and 'spindle_axis_json' in bad(lambda: TH.read_head(M, with_row(B.RoboticToolHead, 'drv-in', spindle_axis_json='[]')))
      and 'spindle_ratio' in bad(lambda: TH.read_head(M, with_row(B.RoboticToolHead, 'drv-in', spindle_ratio=None)))
      and 'drive_unit_ref' in bad(lambda: TH.read_head(M, with_row(B.RoboticToolHead, 'drv-in', drive_unit_ref='')))
      and 'lock_kind is not stated' in bad(lambda: TH.read_station(M, with_row(B.RoboticToolStation, 'dock', lock_kind='')))
      and "fits coupling 'other'" in bad(lambda: TH.carried(cp, dict(h_in, coupling='other'))))
for t_ in TOOL:
    M.objectTables[t_.__name__].pop('tmp', None)

# ---- the door
a_ = next(a for a in S.SEED_ROBOT_MOUNT_ANALYSES if a['name'] == 'robot-mounts-tool-head')
mod, fn = a_['callable_ref'].split(':')
door = getattr(importlib.import_module(mod), fn)
d1 = door(M, head_name='drv-in', station_name='dock', unit_mass_kg='0.25', unit_torque_nm=1.0, unit_speed_rad_s=60)
d2 = door(M, head_name='drv-st', station_name='dock')
check('the door robot-mounts-tool-head is read-only and seeds no row: for the driver with its engine in the head it '
      'gives 0.60 kg carried against 0.10 kg with no head, 3.2 N m at the bit, the dock taking 3.75 N m, and the '
      'hazard that the arm cannot let go; with no figures given the answer says what is unknown; a head that does '
      'not exist is an answer (ok False)',
      getattr(door, 'polari_read_only', False) is True
      and all(rows == [] for n, _c, rows in S.ROBOT_MOUNTS_SEED_PAIRS if n.startswith('RoboticTool'))
      and d1['ok'] and abs(d1['carried']['total_kg'] - 0.60) < 1e-12 and d1['without_head']['total_kg'] == 0.10
      and abs(d1['spindle']['torque_nm'] - 3.2) < 1e-12 and d1['reaction']['ok'] is True
      and any('cannot let go' in h for h in d1['hazards'])
      and d2['ok'] and d2['spindle']['ok'] is None and abs(d2['carried']['total_kg'] - 0.35) < 1e-12
      and door(M, head_name='nope') == dict(ok=False, error="no RoboticToolHead named 'nope'"), (d1, d2))

# ---- the engine's place, chosen per scenario
UN = {'unit-s': dict(mass_kg=0.25, torque_nm=1.0, speed_rad_s=60.0), 'unit-d': dict(mass_kg=2.0, torque_nm=4.0, speed_rad_s=20.0)}
h_st1 = dict(h_st, spindle_efficiency=0.9)
fed_dock = dict(dock, feeds_head=True)
e1 = TH.engine_choice(cp, [h_in, h_st1], dock, dict(torque_nm=3.0, arm_lets_go=True, arm_about_axis_nm=None), UN)
e2 = TH.engine_choice(cp, [h_in, h_st1], fed_dock, dict(torque_nm=3.0, arm_lets_go=True, arm_about_axis_nm=None), UN)
e3 = TH.engine_choice(cp, [h_in, h_st1], None, dict(torque_nm=1.0, arm_lets_go=False, arm_about_axis_nm=1.5), UN)
e4 = TH.engine_choice(cp, [h_in, h_st], dock, dict(torque_nm=3.0, arm_lets_go=True, arm_about_axis_nm=None), UN)
by = lambda e: {r['head']: r for r in e['rows']}
check('the engine\'s place is chosen per scenario, both kept as variants of one tool. At a dock with the arm letting go: '
      'the engine-in-head variant is refused (only the coupling feeds it), the engine-at-dock variant passes (4.0 x 0.9 '
      '= 3.6 N m for 3.0) and is picked, the arm carrying 0.35 kg. At a dock that feeds the head both pass, and the pick is '
      'still the lighter one on the arm (0.35 against 0.60 kg). With NO dock (1.0 N m, the arm holding 1.5): only the '
      'engine in the head can do it. An efficiency not stated leaves that variant unknown, and nothing is picked from an '
      'unknown',
      e1['pick'] == 'drv-st' and by(e1)['drv-in']['ok'] is False and 'only the coupling feeds' in by(e1)['drv-in']['why']
      and abs(by(e1)['drv-st']['torque_at_bit_nm'] - 3.6) < 1e-12 and abs(by(e1)['drv-st']['carried_kg'] - 0.35) < 1e-12
      and e2['pick'] == 'drv-st' and by(e2)['drv-in']['ok'] is True and abs(by(e2)['drv-in']['carried_kg'] - 0.60) < 1e-12
      and e3['pick'] == 'drv-in' and 'this work has none' in by(e3)['drv-st']['why']
      and e4['pick'] is None and by(e4)['drv-st']['ok'] is None and by(e4)['drv-st']['unknown'], (e1, e2, e3, e4))
check('a scenario says everything it rests on: one with no word on whether the arm lets go is refused, and so is letting '
      'go with no dock',
      'arm_lets_go' in bad(lambda: TH.engine_choice(cp, [h_in], dock, dict(torque_nm=1.0, arm_about_axis_nm=None), UN))
      and 'cannot let go' in bad(lambda: TH.engine_choice(cp, [h_in], None, dict(torque_nm=1.0, arm_lets_go=True, arm_about_axis_nm=1.0), UN)))

# ---- heads in series: a wire feed (guide always there, stripper and cutter stacked on it)
FEED = json.dumps([dict(name='w', kind='passage', bore_m=0.003, lip_radius_m=0.010)])
row(B.RoboticToolCoupling, name='fc', arm_ref='arm-a', on_link='link6', face_json=FACE, arm_half_mass_kg=0.10,
    head_half_mass_kg=0.05, seat='balls on grooves', lock_kind='screw-lock', lock_holds_without_power='yes',
    lock_torque_nm='not stated', lock_axial_n='not stated', lock_moment_nm='not stated', repeat_m='not stated', lines_json=FEED, source=SRC)
SF = lambda z: json.dumps(dict(at_m=[0, 0, z], axis=[0, 0, 1], x_axis=[1, 0, 0]))
PJ = json.dumps(dict(bore_m=0.002, lip_radius_m=0.008))
row(B.RoboticToolHead, name='guide', coupling_ref='fc', kind='other', mass_kg=0.08, com_json='[0, 0, 0.02]', engine_place='none',
    always_fitted='yes', operation='guide', stack_face_json=SF(0.04), passage_json=PJ, source=SRC)
row(B.RoboticToolHead, name='strip', coupling_ref='fc', kind='other', mass_kg=0.06, com_json='[0, 0, 0.01]', engine_place='none',
    stacks_on_ref='guide', operation='strip', stack_face_json=SF(0.03), passage_json=PJ, source=SRC)
row(B.RoboticToolHead, name='cut', coupling_ref='fc', kind='other', mass_kg=0.07, com_json='[0, 0.01, 0.01]', tool_point_json='[0, 0, 0.02]',
    engine_place='none', stacks_on_ref='strip', operation='cut', source=SRC)
fc = TH.read_coupling(M, 'fc')
gd, sr, ct = (TH.read_head(M, n) for n in ('guide', 'strip', 'cut'))
cs = TH.carried_stack(fc, [ct, gd, sr])
# by hand: 0.10 at the face; guide 0.05 at z 0 + 0.08 at 0.02; stripper's face at 0.04: 0.05 there + 0.06 at 0.05;
# cutter's face at 0.07: 0.05 there + 0.07 at (y 0.01, z 0.08); total 0.46 kg
mz = 0.08 * 0.02 + 0.05 * 0.04 + 0.06 * 0.05 + 0.05 * 0.07 + 0.07 * 0.08
check('heads in series: given in any order they are put in order from the coupling outward (guide, stripper, cutter); '
      'each is measured from the stack face of the one before, so the cutter\'s face is 0.07 m out; the stack weighs '
      '0.46 kg on the arm with its centre of mass by hand, and the working point is the cutter\'s, 0.09 m out (0.14 m '
      'along the link\'s x)',
      cs['order'] == ['guide', 'strip', 'cut'] and abs(cs['faces']['cut'][2] - 0.07) < 1e-12 and abs(cs['total_kg'] - 0.46) < 1e-12
      and abs(cs['com_m'][2] - mz / 0.46) < 1e-12 and abs(cs['com_m'][1] - 0.07 * 0.01 / 0.46) < 1e-12
      and abs(cs['tool_point_on_link_m'][0] - 0.14) < 1e-12 and cs['unknown'] == [], cs)
check('a stack that does not hold together is refused: two heads on the coupling itself, two on one face, a head '
      'fitted onto one that states no stack face',
      'exactly one head on the coupling' in bad(lambda: TH.stack_order([gd, dict(sr, stacks_on=None)]))
      and 'two heads on one face' in bad(lambda: TH.stack_order([gd, sr, dict(ct, stacks_on='guide')]))
      and 'states no stack face' in bad(lambda: TH.stack_order([dict(gd, stack_face=None), sr])))
COVERED = dict(kind='insulated copper', diameter_m=0.001, least_bend_radius_m=0.005, stripped=True)
wf = TH.wire_feed(fc, [gd, sr, ct], COVERED)
wf2 = TH.wire_feed(fc, [gd, dict(ct, stacks_on='guide')], dict(kind='glass fibre', diameter_m=0.001, least_bend_radius_m=0.005, stripped=False))
check('a wire feed (Dustin 2026-12-29): the guide is always fitted and first, the stripper and the cutter in series after '
      'it; one feed is: feed through the guide, strip briefly, cut. A 1 mm covered wire with a 5 mm least bend radius '
      'passes every way through (bores 3 and 2 mm, lips 10 and 8 mm). A wire with no cover uses guide and cutter only',
      wf['ok'] is True and wf['order'] == ['guide', 'strip', 'cut'] and wf['sequence'] == ['feed through the guide to the length wanted', 'strip briefly', 'cut']
      and wf2['ok'] is True and wf2['sequence'][-1] == 'cut' and len(wf2['sequence']) == 2 and wf['cut'] is None, (wf, wf2))
check('refused with the words: a wire thicker than a bore (2.5 mm through the 2 mm of the guide), a lip tighter than the '
      'wire allows (12 mm), a covered wire with no stripper, a stripper for a wire with no cover, the cutter before the '
      'stripper, a coupling with no way through; a wire whose bend radius is not stated is unknown, not a pass; the '
      'guide is never put down',
      'bore 0.002' in TH.wire_feed(fc, [gd, sr, ct], dict(COVERED, diameter_m=0.0025))['why']
      and 'lip radius' in TH.wire_feed(fc, [gd, sr, ct], dict(COVERED, least_bend_radius_m=0.012))['why']
      and 'no head strips it' in TH.wire_feed(fc, [gd, dict(ct, stacks_on='guide')], COVERED)['why']
      and 'has no cover' in TH.wire_feed(fc, [gd, sr, ct], dict(COVERED, stripped=False))['why']
      and 'order guide, strip, cut' in TH.wire_feed(fc, [gd, dict(ct, stacks_on='guide', stack_face=gd['stack_face'], passage=gd['passage']),
                                                         dict(sr, stacks_on='cut')], COVERED)['why']
      and 'no way through' in TH.wire_feed(cp, [dict(h, coupling='cp') for h in (gd, sr, ct)], COVERED)['why']
      and TH.wire_feed(fc, [gd, sr, ct], dict(kind='cnt rope', diameter_m=0.001, stripped=True))['ok'] is None
      and 'always fitted' in TH.Changer(fc, [gd], [], {}, on_arm='guide').unlock_coupling()['why'])

wc = TH.wire_feed(fc, [gd, sr, ct], COVERED, cut=dict(strip_length_m=0.012, cut_from_strip_start_m=0.006))
check('the cut falls INSIDE the bared length: the stripper bares 12 mm, its face is 30 mm before the cutter\'s, the cut is '
      'asked 6 mm in: the wire is fed on 24 mm between strip and cut, and the laid piece ends with 6 mm bare, the next '
      'starts with 6 mm bare; the sequence says so. A cut place outside the bared length is refused; one the wire would '
      'have to be drawn back for is refused with the words',
      wc['ok'] is True and abs(wc['cut']['feed_between_strip_and_cut_m'] - 0.024) < 1e-12 and abs(wc['cut']['laid_end_bare_m'] - 0.006) < 1e-12
      and abs(wc['cut']['next_start_bare_m'] - 0.006) < 1e-12 and wc['cut']['both_bare'] and len(wc['sequence']) == 4 and '0.024 m' in wc['sequence'][2]
      and 'within the bared length' in bad(lambda: TH.cut_place(0.012, 0.02, 0.03))
      and 'drawn back' in TH.wire_feed(fc, [gd, sr, ct], COVERED, cut=dict(strip_length_m=0.05, cut_from_strip_start_m=0.04))['why'], wc)
# ---- one head of a stack changed: another cutter for another wire kind
ct2 = dict(ct, name='cut-glass')
FP = [dict(pockets[0], name=n, coupling='fc') for n in ('f1', 'f2')]
sc_ = TH.Changer(fc, [gd, sr, ct, ct2], FP, {'f1': 'cut-glass'}, on_arm='guide', stacked=['strip', 'cut'])
m1 = sc_.top_on('f1')
m2 = sc_.top_off('f1')
o1 = sc_.top_off('f2')
o2 = sc_.top_on('f1')
check('the outermost head of a stack is changed at a station with the rest staying on the arm: the copper cutter is left '
      'in a free pocket (seated and locked there), the glass cutter is taken from its pocket onto the stripper. Refused: '
      'fitting a head while the place it goes onto is taken, leaving a head in a pocket that holds one; the guide under '
      'the stack is never let go; nothing falls if power is lost',
      m1['ok'] is False and "outermost head on the arm is 'cut'" in m1['why'] and m2['ok'] is False and "holds head 'cut-glass'" in m2['why']
      and o1 == dict(ok=True, did='cut left in f2') and o2 == dict(ok=True, did='cut-glass fitted onto strip')
      and sc_.stack_now() == ['guide', 'strip', 'cut-glass'] and sc_.seated == dict(f1=None, f2='cut') and sc_.station_locked['f2']
      and sc_.unlock_coupling()['ok'] is False and sc_.power_lost() == []
      and 'none is on it' in bad(lambda: TH.Changer(fc, [gd, sr], FP, {'f1': 'guide'}, stacked=['strip']))
      and "fitted onto 'strip'" in bad(lambda: TH.Changer(fc, [gd, sr, ct], FP, {'f1': 'strip'}, on_arm='guide', stacked=['cut'])), (m1, m2, o1, o2))
s2 = TH.Changer(fc, [gd, sr, ct], FP, {}, on_arm='guide', stacked=['strip', 'cut'])
s2.top_off('f1')
s2.top_off('f2')
check('a stack comes apart from the outside in (cutter, then stripper) down to the guide alone, and goes back in the same '
      'order only: the cutter is refused while the stripper is off',
      s2.stack_now() == ['guide'] and s2.top_off('f1')['ok'] is False and s2.top_on('f1')['ok'] is False
      and s2.top_on('f2')['ok'] and s2.top_on('f1')['ok'] and s2.stack_now() == ['guide', 'strip', 'cut'])

TW = dict(COVERED, needs_swivel=True)
gsw = dict(gd, passage=dict(gd['passage'], swivel=True))
gno = dict(gd, passage=dict(gd['passage'], swivel=False))
sno = dict(sr, passage=dict(sr['passage'], swivel=False))
fno = dict(fc, lines=[dict(fc['lines'][0], swivel=False)])
check('a wire the arm\'s twist joints turn needs to turn freely somewhere: with a free-turning bore in the guide it passes; '
      'with every way through stated as not turning it is refused, with the other answer named (a swivel at the spool); '
      'where it is not stated the answer is unknown; a wire that does not ask for it is not checked',
      TH.wire_feed(fc, [gsw, sr, ct], TW)['ok'] is True and 'no way through lets it turn' in TH.wire_feed(fno, [gno, sno, ct], TW)['why']
      and TH.wire_feed(fc, [gd, sr, ct], TW)['ok'] is None and TH.wire_feed(fno, [gno, sno, ct], COVERED)['ok'] is True
      and 'swivel is true or false' in bad(lambda: TH._passage('p', dict(swivel='yes'))))
both = TH.sampler_loads(TH.carried(cp, h_st), cs)
check('two couplings on one arm, the hand\'s head on the wrist and the wire feed on link6 by its own coupling (joint 7 is '
      'not crossed): their loads go to the arm sampler as one list, each on its own link (0.35 kg on wrist, 0.46 kg on '
      'link6); an unknown mass is refused, never dropped',
      abs(sum(l['mass_kg'] for l in both if l['body'] == 'wrist') - 0.35) < 1e-12
      and abs(sum(l['mass_kg'] for l in both if l['body'] == 'link6') - 0.46) < 1e-12
      and 'is not known' in bad(lambda: TH.sampler_loads(TH.carried(cp, h_in))), both)

row(B.RoboticToolHead, name='laser', coupling_ref='cp', kind='other', mass_kg=0.05, com_json='[0, 0, 0.02]',
    engine_place='none', electrical_json=json.dumps(dict(supply_v=5.0, continuous_w=0.5)), source=SRC)
el = TH.read_head(M, 'laser')['electrical']
check('what a head needs fed to it: stated keys are kept (5 V, 0.5 W), a key left out is None (not stated), never 0; '
      'a head that says nothing has every figure None; a negative figure is refused',
      el['supply_v'] == 5.0 and el['continuous_w'] == 0.5 and el['peak_w'] is None and el['duty'] is None
      and all(v is None for v in h_in['electrical'].values()) and d1['electrical'] == h_in['electrical']
      and 'electrical_json holds numbers' in bad(lambda: TH.read_head(M, with_row(B.RoboticToolHead, 'laser', electrical_json='{"peak_w": -1}'))))

cw = changer()                                   # 'grip' on the arm, 'rest' empty
snap = lambda c_: (dict(c_.seated), dict(c_.station_locked), c_.on_arm, list(c_.stacked), c_.mated, c_.running, len(c_.log))
before = snap(cw)
sw_no = cw.swap('p3', 'rest')                    # put grip down in p3, then take from the EMPTY rest: the take is refused
after = snap(cw)
sw_again = cw.swap('p3', 'rest')
sw_ok = cw.swap('p3', 'p2')
check('a swap is whole or not at all: with the take refused (%r) the head is NOT left put down; the gripper is still on '
      'the arm (%r), every station, lock and the log as before, done is empty and what would have been done is named '
      '(%d steps, %s). The same swap asked again answers the same; a swap that can be done still is (%r on the arm)'
      % (sw_no['why'], after[2], len(sw_no.get('refused_after') or []), ' > '.join(sw_no.get('refused_after') or [])
         or 'nothing', cw.on_arm),
      sw_no['ok'] is False and after == before and sw_no['done'] == [] and sw_no.get('refused_after', [])[:4]
      == ['at p3', 'station p3 locked', 'coupling unlocked', 'left p3'] and cw.rides_on_arm() == 'drv-st'
      and sw_again['ok'] is False and sw_again['why'] == sw_no['why'] and sw_ok['ok'] and cw.on_arm == 'drv-st'
      and cw.seated['p3'] == 'grip', (sw_no, before, after, sw_again, sw_ok))

print('%d/%d' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
