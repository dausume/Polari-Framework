"""Selftest of the drive unit gateway (cs-11): a drive unit as a ControlBinding of board 'can-drive-unit', the bus that carries
its frames, and the gateway that makes it a device like any board. Host only (numpy, scipy), no CAN interface: the
bus is a local socket pair carrying the kernel's own frame layout.
From modules/:  PYTHONPATH=.:.. python3 -m controlspace.control_gateway_selftest

It builds on the rows of control_drive_unit_selftest (the YH-JM1 control-plant and its three-layer cascade, every figure cited
there), which it runs first and requires to pass.
"""
import contextlib
import io
import json
import struct
import sys
import time
from types import SimpleNamespace

with contextlib.redirect_stdout(io.StringIO()):
    from controlspace import control_drive_unit_selftest as J
from controlspace.custom import control_analyses as A
from controlspace.custom import control_can_bus as BUS
from controlspace.custom import control_can_motor as CAN
from controlspace.custom import control_device as DEV
from controlspace.custom import control_gateway as GW
from controlspace.custom import control_sim as CS
from controlspace.custom import control_state as ST
from polariNoCode.analysis_calls import is_read_only

ok = []
M, run = J.M, J.run


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


def bad(fn):
    try:
        fn()
        return ''
    except ValueError as exc:
        return str(exc)


check('the drive unit selftest this builds on passes (%d checks)' % len(J.ok), all(J.ok) and len(J.ok) >= 20)

# ================================================================ the frame on the socket
raw = BUS.pack(CAN.position_command(5, 1.2345, 10.0))
little = sys.byteorder == 'little'
check('a frame crosses the socket as the kernel\'s struct can_frame: 16 bytes, the id as 32 bits in the machine\'s '
      'byte order, the length, three unused bytes, eight data bytes (checked against bytes worked by hand); read '
      'back it is the same frame',
      len(raw) == 16 and raw == (bytes.fromhex('c5010000' if little else '000001c5') + bytes.fromhex('08000000')
                                 + bytes.fromhex('3930000064000000'))
      and BUS.unpack(raw) == ('data', CAN.position_command(5, 1.2345, 10.0)), raw.hex())
flag = lambda f: BUS.unpack(BUS.CAN_FRAME.pack(0x1C5 | f, 8, bytes(8)))[0]
check('what is not a standard data frame is told apart by the id\'s flag bits (error, extended, remote) and never '
      'handed to a link; an id beyond 11 bits, more than 8 data bytes and a read of the wrong size are refused',
      (flag(BUS.ERR_FLAG), flag(BUS.EFF_FLAG), flag(BUS.RTR_FLAG)) == ('error', 'extended', 'remote')
      and '11-bit' in bad(lambda: BUS.pack((0x800, bytes(8)))) and 'at most 8' in bad(lambda: BUS.pack((1, bytes(9))))
      and '16 bytes' in bad(lambda: BUS.unpack(bytes(15))))

# ================================================================ the binding rows
SEND = J.SEND
TWIN = dict(control_plant='yh-jm1', measurements=J.MEAS, torque_node='vel/vpi', bus_voltage=J.SAYS['bus_voltage'],
            torque_exp=J.SAYS['torque_exp'], torque_constant_nm_per_a=J.KT, gear_ratio=J.GEAR,
            stop_decel_rad_s2=J.SAYS['stop_decel_rad_s2'], board=J.SAYS['board'], firmware=list(J.SAYS['firmware']),
            capability=J.SAYS['capability'], source='%s; see control_drive_unit_selftest (SAYS)' % J.UP)
DRIVE = dict(kind='can_drive_unit', node=5, send_period_s=SEND, max_velocity_rad_s=J.RATED_SPEED,
             source='%s: node id set on the unit; rated speed CFG_MOTOR_RATED_RAD_S' % J.UP, twin=TWIN)
SENSOR = dict(kind='drive_unit', source='%s: the drive unit\'s own encoder, over the bus' % J.UP)
M.objectTables['ControlBinding'] = {}


def binding(name, device_id, loop, design='jm1-position', board='can-drive-unit', sensor=None, **drive):
    d = dict(DRIVE, **drive)
    d = {k: v for k, v in d.items() if v is not None}
    M.objectTables['ControlBinding'][name] = SimpleNamespace(
        name=name, design_name=design, loop_name=loop, device_id=device_id, board=board,
        sensor_json=json.dumps(SENSOR if sensor is None else sensor), drive_json=json.dumps(d))
    return name


binding('shoulder-joint', 3, 'shoulder', node=5)
binding('elbow-joint', 4, 'elbow', node=6)
b = GW.read_binding(M, 'shoulder-joint')
check('a drive unit is a ControlBinding row like a board\'s: the design (here the model of the drive unit\'s own cascade), the '
      'loop name, the wire device id, and in its drive entry the node id, send period and speed limit. Its travel is '
      'not in the binding: it is the lo / hi of the design\'s setpoint (%g to %g rad), where every loop keeps its limits'
      % b['limits'], b['limits'] == (-3.0, 3.0) and b['device_id'] == 3 and b['setpoint'] == 'pref' and b['measurement'] == 'p'
      and b['actuator'] == 'vq' and b['measurements'] == J.MEAS, b['limits'])
J.design('jm1-free', 1 / J.F_CTRL, [('pref', 'setpoint', dict(unit='rad'), []), ('p', 'measurement', dict(unit='rad'), []),
                                    ('e', 'sum', dict(signs=[1, -1]), ['pref', 'p']), ('vq', 'output', dict(actuator='vq', unit='V'), ['e'])])
rb = lambda name: bad(lambda: GW.read_binding(M, name))
check('nothing is assumed: a binding of another board, a node id of 0, a send period too slow for any lease, a '
      'drive without its source, a twin missing a figure, an entry that is not used, and a design that states no '
      'travel are each refused; a binding with no twin is read (a real drive unit needs none) and only its simulation is refused',
      "board 'arduino-uno-r3'" in rb(binding('x1', 9, 'x', board='arduino-uno-r3')) and 'node id' in rb(binding('x2', 9, 'x', node=0))
      and 'at most 1000' in rb(binding('x3', 9, 'x', send_period_s=0.2)) and 'does not state: source' in rb(binding('x4', 9, 'x', source=None))
      and 'does not state: stop_decel_rad_s2' in rb(binding('x5', 9, 'x', twin={k: v for k, v in TWIN.items() if k != 'stop_decel_rad_s2'}))
      and 'does not use: gain' in rb(binding('x6', 9, 'x', gain=2.0)) and 'no lo / hi' in rb(binding('x7', 9, 'x', design='jm1-free', twin=None))
      and GW.read_binding(M, binding('real-only', 9, 'x', twin=None))['twin'] is None
      and 'states no twin' in bad(lambda: GW.twin_drive_unit(M, GW.read_binding(M, 'real-only'))),
      [rb('x1'), rb('x2'), rb('x3'), rb('x4'), rb('x5'), rb('x6'), rb('x7')])

# ================================================================ the gateway over the bus
NAMES = ['shoulder-joint', 'elbow-joint']
near, far = BUS.pair()
gw = GW.gateway_from_bindings(M, NAMES, near, boot_session=11)
seg = GW.twin_segment(M, NAMES, far)
jt = {j.node: j for j in seg.drive_units}
up_parser, reports = DEV.new_parser(), {3: [], 4: []}
spec = gw.spec


def spin(seconds, gateway=None, segment=None):
    gateway, segment = gateway or gw, segment or seg
    for _ in range(int(round(seconds / SEND))):
        for mt, dev, _seq, payload, _ver in up_parser.feed(gateway.tick()):
            from grpcbridge.custom import wire_ref
            reports[dev].append(wire_ref.decode(spec, payload)[2])
        segment.pump(SEND)


spin(0.1)
f = gw.facts()
check('two drive units on one bus, one gateway: each link asks its own drive unit what it is over the socket and comes ready; '
      'every frame the gateway sent was read at the far end, none failed, and of the drive units\' answers only the last '
      'period\'s two are still on their way',
      all(f['drive_units'][d]['phase'] == 'ready' and f['drive_units'][d]['firmware'] == (1, 8) for d in (3, 4))
      and near.sent == far.received > 0 and far.sent - near.received == 2 and near.tx_failed == far.tx_failed == 0, f)
cmd = DEV.command_frame(spec, 1, ST.command('elbow', 1, setpoint=0.5, enable=True), device_id=4)
board = DEV.SimDevice(CS.design_specs(M, 'jm1-current'), 'bench-loop', 11, 'iref', 'i', 'vq', spec=spec)
board.receive(cmd)
_u, board_up = board.tick(0.0)
board_rep = DEV.read_reports(DEV.new_parser(), spec, board_up)[-1]
gw.receive(cmd)
spin(1.0)
r3, r4 = reports[3][-1], reports[4][-1]
check('towards Polari the gateway is a device like any board: THE SAME command bytes that a simulated board takes '
      '(answered applied to command 1) are taken by the gateway, whose device id 4 says which drive unit; the report comes '
      'up in the same frames, read by the same reader, with the same fields. The elbow reaches %.4f rad and is '
      'confirmed; the shoulder, on the same bus, was not commanded and has not moved (%.4f rad, idle)'
      % (r4['measurement'], r3['measurement']),
      board_rep['last_command_id'] == 1 and board_rep['last_command_result'] == 'applied' and sorted(board_rep) == sorted(r4)
      and ST.confirmed(r4, 1, 11) is True and abs(r4['measurement'] - 0.5) <= 1.5e-4 and r4['status'] == 'active' and r4['name'] == 'elbow'
      and r3['name'] == 'shoulder' and r3['status'] == 'idle' and r3['enable'] is False and abs(r3['measurement']) < 1e-4
      and jt[5].bridge is False and jt[6].bridge is True, (board_rep, r3, r4))
n_bad = gw.receive(DEV.command_frame(spec, 2, ST.command('wrist', 2, setpoint=0.1, enable=True), device_id=9))
from grpcbridge.custom import wire_ref as _wr
torn = _wr.frame(DEV.MSG_TYPE, 3, 3, DEV.command_frame(spec, 3, ST.command('shoulder', 3, setpoint=0.1), device_id=3)[-12:-6],
                 version=spec['wire_version'])
gw.receive(torn)
spin(0.01)
check('a command for a device id this gateway does not carry is counted and answered by no drive unit; a payload that '
      'cannot be decoded is answered rejected-invalid by the drive unit it was addressed to, and moves nothing',
      n_bad == 0 and gw.unrouted == 1 and gw.undecodable == 1 and reports[3][-1]['last_command_result'] == 'rejected-invalid'
      and reports[3][-1]['enable'] is False and reports[4][-1]['last_command_result'] == 'applied', (gw.facts(), reports[3][-1]))
two = lambda **k: bad(lambda: GW.gateway_from_bindings(M, ['shoulder-joint', binding('y', 8, 'y', **k)], near, 1))
check('one gateway, one send period, one drive unit per node id: a second binding at another period or on the same node '
      'is refused', 'one period' in two(node=7, send_period_s=0.01) and 'same drive unit' in two(node=5), [two(node=7, send_period_s=0.01), two(node=5)])
gw.receive(DEV.command_frame(spec, 4, ST.command('shoulder', 4, setpoint=0.3, enable=True), device_id=3))
gw.receive(DEV.command_frame(spec, 5, ST.command('elbow', 5, setpoint=-0.4), device_id=4))
spin(0.05)
seg.unplug(6)
spin(0.1)
lost4, f4 = reports[4][-1], gw.links[4].facts()
spin(1.0)
jt[6].restart()
seg.plug(6)
spin(0.2)
back4, s3 = reports[4][-1], reports[3][-1]
check('one drive unit drops off the bus while both move: its loop reports fault within the lease (%r) and enable off; the '
      'other drive unit, on the same bus and gateway, goes on to its setpoint (%.4f rad). When the lost drive unit answers again '
      'the link starts over and the loop is idle, not moving, until commanded' % (f4['lost'], s3['measurement']),
      lost4['status'] == 'fault' and lost4['enable'] is False and f4['phase'] == 'offline'
      and abs(s3['measurement'] - 0.3) <= 1.5e-4 and s3['status'] == 'active'
      and back4['status'] == 'idle' and back4['enable'] is False and gw.links[4].phase == 'ready' and gw.links[4].starts == 2
      and jt[6].bridge is False, (lost4, f4, back4, s3))

# ================================================================ the gateway against a clock
now = [100.0]
slept = []


def sleep(w):
    slept.append(w)
    now[0] += w
    seg.pump(SEND)


ups = []


def up(data):
    ups.append(data)
    if len(ups) == 50:
        now[0] += 0.012                      # one period that took 12 ms longer: its own deadline (7 ms ago) and the next (2 ms ago) are missed


gw.receive(DEV.command_frame(spec, 6, ST.command('elbow', 6, setpoint=0.2, enable=True), device_id=4))
res = GW.run(gw, seconds=1.0, up=up, clock=lambda: now[0], sleep=sleep)
seg.pump(SEND)
check('the gateway against a clock keeps a schedule that does not drift: 200 periods in 1 s; when one period takes '
      '12 ms too long the %d deadlines it misses are counted and the schedule is back on its marks after (the clock '
      'ends at exactly 1 s). When the run ends, the bus is sent the broadcast DISABLE: both bridges open, no fault, '
      'both loops off' % res['late'],
      res == dict(periods=200, late=2) and abs(now[0] - 101.0) < 1e-9 and len(ups) == 200
      and jt[5].bridge is False and jt[6].bridge is False and jt[5].fault == 0 and jt[6].fault == 0
      and not gw.links[3].state['enable'] and not gw.links[4].state['enable'], (res, now[0], len(slept)))


def boom(_data):
    raise RuntimeError('the carrier of the reports failed')


gw.receive(DEV.command_frame(spec, 7, ST.command('elbow', 7, enable=True), device_id=4))
spin(0.05)
moving = jt[6].bridge
try:
    GW.run(gw, seconds=1.0, up=boom, clock=lambda: now[0], sleep=sleep)
    raised = False
except RuntimeError:
    raised = True
seg.pump(SEND)
check('if the gateway stops for a reason of its own (here the carrier of its reports raises), the error is not '
      'swallowed and the drive units are still told to open their bridges on the way out',
      moving is True and raised and jt[6].bridge is False and jt[6].fault == 0)
t0 = time.monotonic()
gw.receive(DEV.command_frame(spec, 8, ST.command('shoulder', 8, setpoint=0.0, enable=True), device_id=3))
res2 = GW.run(gw, seconds=0.2, sleep=lambda w: (time.sleep(w), seg.pump(SEND)))
wall = time.monotonic() - t0
check('against the machine\'s own clock the same run takes the time it says (0.2 s asked, %.3f s taken, %d of 40 '
      'periods late on this machine)' % (wall, res2['late']), res2['periods'] == 40 and 0.19 < wall < 0.6, (res2, wall))

# ---- a bus nobody reads
n2, f2 = BUS.pair()
g2 = GW.gateway_from_bindings(M, ['shoulder-joint'], n2, boot_session=1)
for _ in range(3000):
    g2.tick()
c2 = n2.counts()
check('a bus on which nothing answers and nothing is taken (an adapter with no drive unit powered) does not raise: once '
      'the socket takes no more the frames are counted as failed (%d of %d), the link is offline (%r) and the loop '
      'reports fault' % (c2['tx_failed'], c2['tx_failed'] + c2['sent'], g2.links[3].lost),
      c2['tx_failed'] > 0 and c2['last_error'] and g2.links[3].phase == 'offline' and g2.links[3].report()['status'] == 'fault', c2)
for s_ in (near, far, n2, f2):
    s_.close()

# ================================================================ the door
d = run('controlspace-drive-unit-link', binding_name='shoulder-joint', setpoint=0.5, t_end=1.0)
direct = run('controlspace-step-response', design_name='jm1-position', control_plant='yh-jm1', setpoint=0.5, t_end=1.0, measurements=J.MEAS)
check('the door (read-only) tries a binding through the whole path with nothing but its name, a step and a time: the '
      'link came ready %.3f s after the gateway started, the command was confirmed, and the step seen through the '
      'gateway\'s 5 ms reports (rise %.0f ms, settled %.0f ms, overshoot %.3f) agrees with the same design tried '
      'directly against the control-plant (rise %.1f ms) to within the report period and the bus\'s one-period delay'
      % (d.get('start_s', -1), d.get('metrics', {}).get('rise_s', 0) * 1e3, (d.get('metrics', {}).get('settling_s') or 0) * 1e3,
         d.get('metrics', {}).get('overshoot', -1), direct['metrics']['rise_s'] * 1e3),
      d['ok'] and is_read_only(A.drive_unit_link) and d['confirmed'] is True and d['stop'] is None
      and abs(d['metrics']['rise_s'] - direct['metrics']['rise_s']) <= 2 * SEND and d['metrics']['overshoot'] < 0.01
      and abs(d['report']['measurement'] - 0.5) <= 1.5e-4 and d['bus']['gateway']['tx_failed'] == 0
      and d['drive_unit']['torque_exp'] == 1, {k: v for k, v in d.items() if k != 'trace'})
q1 = run('controlspace-drive-unit-link', binding_name='shoulder-joint', setpoint=2.5, t_end=4.0, silent_at_s=0.15)
q2 = run('controlspace-drive-unit-link', binding_name='shoulder-joint', setpoint=0.3, t_end=4.0, silent_at_s=0.5)
s1, s2 = q1.get('stop') or {}, q2.get('stop') or {}
check('the same door answers "what if the gateway dies": silent 0.15 s into a 2.5 rad move (the shaft at %.1f rad/s) '
      'the drive unit\'s own lease stops it %.2f s later, %.2f rad further on, at %.2f rad: OUTSIDE the stated travel, and '
      'the answer says so. Silent after a 0.3 rad move has settled, it stays where it is (%.4f rad, inside), its '
      'bridge open %.2f s later' % (s1.get('velocity_then_rad_s', 0), s1.get('bridge_open_after_s') or -1,
                                    s1.get('travel_after_rad', 0), s1.get('final_position_rad', 0),
                                    s2.get('final_position_rad', 0), s2.get('bridge_open_after_s') or -1),
      q1['ok'] and q2['ok'] and s1['inside_travel'] is False and s1['unit_fault'] == ['command-timeout'] and s1['bridge_was_closed']
      and s1['bridge_open_after_s'] > s1['lease_s'] and s1['travel_after_rad'] > 1.0
      and s2['inside_travel'] is True and abs(s2['final_position_rad'] - 0.3) < 0.01 and s2['unit_fault'] == ['command-timeout']
      and abs(s2['bridge_open_after_s'] - (s2['lease_s'] + CAN.STOP_SLOW_S)) <= 2 * SEND, (s1, s2))
e = lambda **k: run('controlspace-drive-unit-link', **dict(dict(binding_name='shoulder-joint', setpoint=0.5, t_end=1.0), **k)).get('error', '')
check('refusals are answers: a step beyond the travel (the command is answered rejected-invalid by the gateway, '
      'as on any board, and never reaches the drive unit), a binding with no twin, a board\'s binding, no setpoint, a silence outside the run',
      'rejected-invalid' in e(setpoint=9.0) and 'states no twin' in e(binding_name='real-only')
      and "board 'arduino-uno-r3'" in e(binding_name='x1') and 'state the setpoint' in e(setpoint=None)
      and 'between 0 and t_end' in e(silent_at_s=2.0), [e(setpoint=9.0), e(binding_name='real-only'), e(binding_name='x1')])

# ================================================================ a drive unit that restarts; a short frame of another protocol
rs_near, rs_far = BUS.pair()
rs_gw = GW.gateway_from_bindings(M, ['shoulder-joint'], rs_near, boot_session=11)
rs_seg = GW.twin_segment(M, ['shoulder-joint'], rs_far)
rs_unit, rs_parser, rs_last = rs_seg.drive_units[0], DEV.new_parser(), {}


def rs_spin(seconds):
    from grpcbridge.custom import wire_ref
    for _ in range(int(round(seconds / SEND))):
        for _mt, dev, _seq, payload, _ver in rs_parser.feed(rs_gw.tick()):
            rs_last[dev] = wire_ref.decode(rs_gw.spec, payload)[2]
        rs_seg.pump(SEND)


rs_spin(0.1)
rs_gw.receive(DEV.command_frame(rs_gw.spec, 1, ST.command('shoulder', 7, setpoint=0.4, enable=True), device_id=3))
rs_spin(0.6)
rs_before = dict(rs_last[3])
rs_unit.restart()
rs_spin(0.5)                             # selftest choice: long enough for the link to see the restart and come ready again
rs_after = dict(rs_last[3])
rs_gw.receive(DEV.command_frame(rs_gw.spec, 2, ST.command('shoulder', 7, setpoint=0.4, enable=True), device_id=3))
rs_spin(0.2)                             # selftest choice: a few periods for the command to be taken and reported
rs_again = dict(rs_last[3])
check('a drive unit that restarts is another board start: command 7 was confirmed under boot session %s (%.3f rad); '
      'after the restart the link came ready again (start %d) and reports boot session %s, last command %s, enable %s, '
      'so command 7, sent into session 11, is "not known, send again" (confirmed %s), never confirmed for a unit that no longer runs it. The '
      'same command number sent again is taken (%r, enable %s, bridge closed %s), not swallowed as a repeat'
      % (rs_before['boot_session'], rs_before['measurement'], rs_gw.links[3].starts, rs_after['boot_session'],
         rs_after['last_command_id'], rs_after['enable'], ST.confirmed(rs_after, 7, 11),
         rs_again['last_command_result'], rs_again['enable'], rs_unit.bridge),
      ST.confirmed(rs_before, 7, 11) is True and rs_gw.links[3].starts == 2 and rs_gw.links[3].phase == 'ready'
      and rs_after['boot_session'] == 12 and rs_after['last_command_id'] == 0 and rs_after['enable'] is False
      and ST.confirmed(rs_after, 7, 11) is None
      and rs_again['last_command_result'] == 'applied' and rs_again['enable'] is True and rs_unit.bridge is True,
      (rs_before, rs_after, rs_again))
rs_gw.receive(DEV.command_frame(rs_gw.spec, 3, ST.command('shoulder', 8, setpoint=0.4, enable=True), device_id=3))
rs_spin(0.2)                             # a fresh command, so this check does not lean on the one above
rs_bad0 = rs_gw.bad_frames
rs_far.send((0x105, b'\x01\x02'))                          # selftest choice: an id of no base of this protocol, low 6 bits = node 5
rs_far.send((CAN.ID_FEEDBACK + 5, b'\x01\x02\x03'))       # a frame of THIS protocol cut short
rs_far.send((CAN.ID_FEEDBACK + 5, struct.pack('<ihh', int(round(1.0 / CAN.POS_LSB)), 0, 0)))   # a whole one behind it: 1 rad (selftest choice, to be seen)
try:
    rs_gw.tick()
    rs_raised = ''
    rs_seen = rs_gw.links[3].state['measurement']        # the whole frame behind the bad ones was read in that tick
except Exception as exc:                                    # the old behaviour: out of tick(), and through run() every unit stops
    rs_raised, rs_seen = '%s: %s' % (type(exc).__name__, exc), None
rs_other = []
for f_ in ((0x105, b'\x01\x02'), (0x105, bytes(8))):       # another protocol's id, short and whole
    try:
        rs_other.append(CAN.parse(f_))
    except ValueError as exc:
        rs_other.append(str(exc))
rs_other = tuple(rs_other)
rs_spin(0.1)
check('one short frame on the bus does not stop the gateway: an id of another protocol whose low 6 bits match node 5 '
      'is not read as this protocol (parse answers None), a frame of this protocol cut short is counted (%d bad frame) '
      'and the frame behind it is still read (it said %s rad); tick raised nothing (%r) and the loop goes on (%r, %.3f rad)'
      % (rs_gw.bad_frames - rs_bad0, rs_seen, rs_raised, rs_last[3]['status'], rs_last[3]['measurement']),
      rs_raised == '' and rs_other == (None, None) and rs_gw.bad_frames - rs_bad0 == 1 and rs_seen is not None and abs(rs_seen - 1.0) < 1e-3
      and rs_gw.links[3].phase == 'ready' and rs_last[3]['status'] == 'active', (rs_raised, rs_other, rs_gw.bad_frames, rs_last.get(3)))
for s_ in (rs_near, rs_far):
    s_.close()

# ================================================================ a drive unit that restarts while its loop is OFF
# It still answers every request for feedback, so nothing goes silent: only its status (mode no longer 'position') shows it.
ro_near, ro_far = BUS.pair()
ro_gw = GW.gateway_from_bindings(M, ['shoulder-joint'], ro_near, boot_session=11)
ro_seg = GW.twin_segment(M, ['shoulder-joint'], ro_far)
ro_unit, ro_parser, ro_last, ro_link = ro_seg.drive_units[0], DEV.new_parser(), {}, None


def ro_spin(periods):
    from grpcbridge.custom import wire_ref
    for _ in range(periods):
        for _mt, dev, _seq, payload, _ver in ro_parser.feed(ro_gw.tick()):
            ro_last[dev] = wire_ref.decode(ro_gw.spec, payload)[2]
        ro_seg.pump(SEND)


ro_spin(20)                              # selftest choice: 0.1 s, the link comes ready (it takes 6 periods)
ro_link = ro_gw.links[3]
ro_gw.receive(DEV.command_frame(ro_gw.spec, 1, ST.command('shoulder', 5, setpoint=0.3, enable=False), device_id=3))
ro_spin(1)
while ro_link._ticks % ro_link.status_every != 1:  # just after a status request: the restart has the whole status period to be seen
    ro_spin(1)
ro_first = dict(ro_last[3])
ro_unit.restart()
ro_mode = CAN.parse(ro_unit._status())['mode']      # what its status frames say now
ro_gw.receive(DEV.command_frame(ro_gw.spec, 2, ST.command('shoulder', 6, setpoint=0.25, enable=False), device_id=3))
ro_spin(1)
ro_mid = dict(ro_last[3])                # command 6 is taken by a link that does not yet know
ro_spin(ro_link.status_every)            # one status period
ro_after = dict(ro_last[3])
ro_seen = [e_ for e_ in ro_link.events if e_[1] == 'restarted']
ro_spin(10)                              # selftest choice: 50 ms, enough for the 6 periods of a start
ro_gw.receive(DEV.command_frame(ro_gw.spec, 3, ST.command('shoulder', 7, setpoint=0.3, enable=True), device_id=3))
ro_spin(100)                             # selftest choice: 0.5 s for the shaft to get to 0.3 rad
ro_moved = dict(ro_last[3])
check('a drive unit that restarts while its loop is off still answers feedback, but its status says mode %r: within one '
      'status period (%d periods) the link says restarted (%d event) and starts over (start %d, phase %s, boot session %s -> %s); '
      'command 5 and command 6 (both loop off; 6 sent after the restart and taken while the link did not yet know: %r) are '
      '"not known" (confirmed %s, %s), never confirmed for a unit that dropped them; once ready again command 7 moves '
      'the unit (%r, bridge closed %s, %.3f rad of 0.3)'
      % (ro_mode, ro_link.status_every, len(ro_seen), ro_link.starts, ro_link.phase,
         ro_first['boot_session'], ro_after['boot_session'], ro_mid['last_command_result'],
         ST.confirmed(ro_after, 5, 11), ST.confirmed(ro_after, 6, 11), ro_moved['last_command_result'], ro_unit.bridge,
         ro_moved['measurement']),
      ro_mode != 'position' and ST.confirmed(ro_first, 5, 11) is True and len(ro_seen) == 1 and ro_link.starts == 2
      and ro_after['boot_session'] == 12 and ST.confirmed(ro_after, 5, 11) is None and ST.confirmed(ro_after, 6, 11) is None
      and ro_after['enable'] is False and ro_moved['boot_session'] == 12 and ST.confirmed(ro_moved, 7, 12) is True
      and ro_link.phase == 'ready' and ro_unit.bridge is True and abs(ro_moved['measurement'] - 0.3) < 0.01,
      (ro_first, ro_after, ro_moved, ro_link.events))
for s_ in (ro_near, ro_far):
    s_.close()


def main():
    print('%d/%d checks passed' % (sum(ok), len(ok)))
    return 0 if all(ok) else 1


if __name__ == '__main__':
    sys.exit(main())
