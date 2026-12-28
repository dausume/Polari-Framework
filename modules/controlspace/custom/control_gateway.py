"""
@module controlspace.custom.control_gateway

cs-11 (CONTROL_SPACE_PLAN): THE GATEWAY. A joint behind a CAN bus speaks its maker's frames, not Polari's. The
gateway stands between: towards Polari it is a device like any board, the SAME BYTES (the standing wire frames
carrying ControlLoopState, control_device), one wire device id per joint; towards the bus it is one JointLink per
joint (control_can_motor) on one bus (control_can_bus).

  Polari / the isle's bridge  <- standing frames ->  JointGateway  <- CAN frames ->  joints (real, or a SimSegment)

So what commands an Arduino loop commands a joint, and what reads its report reads a joint's. And because the bus is
the same class whether real or twin, the gateway that is tested against the twin is, to the last line, the gateway
that drives the unit.

  joint_binding(sensor, drive)        a ControlBinding row of board 'can-joint', checked: nothing defaulted
  gateway_from_bindings(...)          the gateway of some ControlBinding rows on a bus
  twin_segment(...)                   the SimSegment of the SAME rows (their `twin` entries) on the far end
  JointGateway.receive(bytes)         commands, as standing frames; the frame's device id says which joint
  JointGateway.tick()                 one send period -> the reports, as standing frames
  run(gateway, ...)                   the gateway against a clock; when it stops, for any reason, every joint on
                                      the bus is told to open its bridge (the broadcast DISABLE)

A ControlBinding row of board 'can-joint' (ControlBinding's own fields, no new ones):
  design_name   the design that MODELS the joint's own loops. Its setpoint node's lo / hi are the joint's travel
                (the same place every loop keeps its limits); the twin runs it. Nothing is compiled from it: the
                joint runs its maker's firmware.
  loop_name, device_id   as on a board
  sensor_json   {"kind": "joint", "source": ...}    the joint's own encoder, read over the bus
  drive_json    {"kind": "can_joint", "node": 1..63, "send_period_s": ..., "max_velocity_rad_s": ..., "source": ...,
                 "twin": {...}}
                `twin` (only the twin reads it) is what a real joint would say or do by itself, stated:
                  control-plant, measurements {design node: control-plant output}, torque_node (the node whose value is the q-axis
                  current, A), bus_voltage, torque_exp, torque_constant_nm_per_a, gear_ratio, stop_decel_rad_s2,
                  board, firmware [major, minor], capability, source

Not here: which CAN interface a gateway opens (the machine's set-up, given to open_can where the gateway is
started), and the carrier of the standing frames to a running Polari server.
"""
import json
import struct
import time

from controlspace.custom import control_can_bus as BUS
from controlspace.custom import control_can_motor as CAN
from controlspace.custom import control_device as DEV

BOARD = 'can-joint'
SENSOR_FIELDS = ('source',)
DRIVE_FIELDS = ('node', 'send_period_s', 'max_velocity_rad_s', 'source')
TWIN_FIELDS = ('control_plant', 'measurements', 'torque_node', 'bus_voltage', 'torque_exp', 'torque_constant_nm_per_a',
               'gear_ratio', 'stop_decel_rad_s2', 'board', 'firmware', 'capability', 'source')


def _g(row, key, default=None):
    return row.get(key, default) if isinstance(row, dict) else getattr(row, key, default)


def _rows(manager, cls):
    t = (getattr(manager, 'objectTables', {}) or {}).get(cls, {}) or {}
    return list(t.values()) if isinstance(t, dict) else list(t)


def _stated(what, d, need, optional=()):
    missing = [k for k in need if d.get(k) in (None, '')]
    if missing:
        raise ValueError('the %s does not state: %s' % (what, ', '.join(missing)))
    extra = sorted(set(d) - set(need) - set(optional) - {'kind'})
    if extra:
        raise ValueError('the %s has entries it does not use: %s' % (what, ', '.join(extra)))


def joint_binding(sensor, drive):
    """The sensor and drive entries of a 'can-joint' binding, checked -> (drive, twin or None)."""
    if not isinstance(sensor, dict) or sensor.get('kind') != 'joint':
        raise ValueError("a can-joint binding's sensor is {\"kind\": \"joint\", \"source\": ...}: the joint's own "
                         "encoder, read over the bus")
    _stated('sensor (joint)', sensor, SENSOR_FIELDS)
    if not isinstance(drive, dict) or drive.get('kind') != 'can_joint':
        raise ValueError('a can-joint binding\'s drive is {"kind": "can_joint", ...}')
    _stated('drive (can_joint)', drive, DRIVE_FIELDS, ('twin',))
    CAN._node(drive['node'])
    CAN.lease_for(drive['send_period_s'])
    CAN.position_command(drive['node'], 0.0, drive['max_velocity_rad_s'])
    twin = drive.get('twin')
    if twin is not None:
        if not isinstance(twin, dict):
            raise ValueError('the drive\'s twin entry is an object')
        _stated('drive\'s twin', twin, TWIN_FIELDS)
    return drive, twin


def read_binding(manager, binding_name):
    """A ControlBinding row of board 'can-joint' -> dict(name, loop_name, device_id, design (specs), drive, twin,
    limits, setpoint, measurement, actuator, measurements)."""
    from controlspace.custom import control_analyses as A
    from controlspace.custom import control_sim as CS
    from controlspace.custom import control_state as ST
    row = next((r for r in _rows(manager, 'ControlBinding') if _g(r, 'name') == binding_name), None)
    if row is None:
        raise ValueError("no ControlBinding named '%s'" % binding_name)
    if _g(row, 'board') != BOARD:
        raise ValueError("binding '%s': board %r; a gateway carries bindings of board '%s'" % (binding_name, _g(row, 'board'), BOARD))
    try:
        sensor, drive = json.loads(_g(row, 'sensor_json') or '{}'), json.loads(_g(row, 'drive_json') or '{}')
    except ValueError:
        raise ValueError("binding '%s': sensor_json / drive_json is not JSON" % binding_name)
    drive, twin = joint_binding(sensor, drive)
    if not _g(row, 'loop_name'):
        raise ValueError("binding '%s' does not state its loop_name" % binding_name)
    design = CS.design_specs(manager, _g(row, 'design_name'))
    limits = ST.setpoint_limits(design)
    if limits[0] is None or limits[1] is None:
        raise ValueError("design '%s': its setpoint states no lo / hi; a joint's travel must be stated there" % design['name'])
    sp, y, act, more = A._single(design, twin['measurements']) if twin is not None else (None, None, None, {})
    return dict(name=binding_name, loop_name=_g(row, 'loop_name'), device_id=int(_g(row, 'device_id') or 0), design=design,
                drive=drive, twin=twin, limits=limits, setpoint=sp, measurement=y, actuator=act, measurements=more)


def link_of(b, boot_session):
    d = b['drive']
    return CAN.JointLink(b['loop_name'], d['node'], d['send_period_s'], d['max_velocity_rad_s'], b['limits'], boot_session,
                         design=b['design']['name'], design_rev=b['design']['revision'])


def gateway_from_bindings(manager, binding_names, bus, boot_session, report_every=1):
    return JointGateway(bus, {b['device_id']: link_of(b, boot_session)
                              for b in (read_binding(manager, n) for n in binding_names)}, report_every)


def twin_joint(manager, b):
    """The simulated joint a binding's `twin` entry describes, on a fresh control-plant."""
    from controlspace.custom import control_analyses as A
    t = b['twin']
    if t is None:
        raise ValueError("binding '%s' states no twin (drive_json.twin): there is nothing to simulate it with" % b['name'])
    if t['torque_node'] not in b['design']['specs']:
        raise ValueError("binding '%s': twin torque_node '%s' is not a node of design '%s'"
                         % (b['name'], t['torque_node'], b['design']['name']))
    make, _facts = A.plant_factory(manager, t['control_plant'])
    control_plant = make()
    have = control_plant[1].outputs()
    missing = sorted(o for o in list(b['measurements'].values()) + ['velocity'] if o not in have)
    if missing:
        raise ValueError("control-plant '%s' has no output %s; it measures %s" % (t['control_plant'], ', '.join(missing), ', '.join(sorted(have))))
    return CAN.SimJoint(b['drive']['node'], b['design'], control_plant, b['setpoint'], b['measurement'], b['actuator'],
                        b['measurements'], (t['torque_node'], t['gear_ratio'] * t['torque_constant_nm_per_a']),
                        t['bus_voltage'], t['torque_exp'], t['torque_constant_nm_per_a'], t['gear_ratio'],
                        t['stop_decel_rad_s2'], t['board'], tuple(t['firmware']), t['capability'])


def twin_segment(manager, binding_names, far_end):
    return BUS.SimSegment(far_end, [twin_joint(manager, read_binding(manager, n)) for n in binding_names])


class JointGateway:
    """links: {wire device id: JointLink}, all on `bus`, all at one send period (the gateway's period).

      receive(data)   standing frames from Polari's side. -> how many commands were answered. A frame for a device
                      id this gateway does not carry is counted (`unrouted`), never answered by another joint
      tick()          one send period: read the bus, let each link send, -> the reports due, as standing frames
      clear_fault(device_id)   an operator's act
      stop_all()      every loop off, and the broadcast DISABLE on the bus"""

    def __init__(self, bus, links, report_every=1, spec=None):
        if not links:
            raise ValueError('a gateway carries at least one joint')
        periods = sorted({ln.period for ln in links.values()})
        if len(periods) != 1:
            raise ValueError('the joints of one gateway send at one period; these state %s s' % ', '.join('%g' % p for p in periods))
        nodes = [ln.node for ln in links.values()]
        if len(set(nodes)) != len(nodes):
            raise ValueError('two bindings name the same joint (node ids %s)' % sorted(nodes))
        if isinstance(report_every, bool) or not isinstance(report_every, int) or report_every < 1:
            raise ValueError('report_every %r: state a whole number of periods' % (report_every,))
        self.bus, self.links, self.period, self.report_every = bus, dict(links), periods[0], report_every
        self.by_node = {ln.node: ln for ln in links.values()}
        self.spec = spec or DEV.wire_spec()
        self.parser = DEV.new_parser()
        self.ticks = self.unrouted = self.undecodable = 0

    def receive(self, data):
        from grpcbridge.custom import wire_ref
        n = 0
        for mt, dev, _seq, payload, _ver in self.parser.feed(data):
            if mt != DEV.MSG_TYPE:
                continue
            link = self.links.get(dev)
            if link is None:
                self.unrouted += 1
                continue
            n += 1
            try:
                _ix, _present, vals = wire_ref.decode(self.spec, payload)
            except (ValueError, IndexError, struct.error):
                self.undecodable += 1
                link.state = dict(link.state, last_command_result='rejected-invalid')
                continue
            link.command(dict(vals, name=link.state['name']))
        return n

    def _read_bus(self):
        for frame in self.bus.recv():
            link = self.by_node.get(frame[0] & 0x3F)
            if link is not None:
                link.receive(frame)

    def tick(self):
        from grpcbridge.custom import wire_ref
        self.ticks += 1
        self._read_bus()
        for link in self.links.values():
            for frame in link.tick():
                self.bus.send(frame)
        if self.ticks % self.report_every:
            return b''
        out = []
        for dev, link in sorted(self.links.items()):
            st = link.report()
            out.append(wire_ref.frame(DEV.MSG_TYPE, dev, st['seq'], wire_ref.encode(self.spec, st),
                                      version=self.spec['wire_version']))
        return b''.join(out)

    def clear_fault(self, device_id):
        self.links[device_id].clear_fault()

    def stop_all(self):
        for link in self.links.values():
            link.state = dict(link.state, enable=False)
            link._was_enabled = False
        return self.bus.send(CAN.broadcast_disable())

    def facts(self):
        return dict(period_s=self.period, report_every=self.report_every, unrouted=self.unrouted, undecodable=self.undecodable,
                    bus=self.bus.counts(), joints={dev: ln.facts() for dev, ln in sorted(self.links.items())})


def run(gateway, seconds=None, down=None, up=None, clock=time.monotonic, sleep=time.sleep, stop=None):
    """The gateway against a clock: one tick per period, on a schedule that does not drift (each deadline is counted
    from the start, not from the last tick). down(): bytes that arrived from Polari's side, or b''; up(bytes): the
    reports. A period that finished after the next was due is counted (`late`): the joints' lease is 8 periods, so
    a few late periods are harmless and many are a reason to send slower.
    However it ends (the time is up, stop() says so, an exception), the bus is sent the broadcast DISABLE.
    -> dict(periods, late)"""
    n = late = 0
    t0 = clock()
    limit = None if seconds is None else int(round(seconds / gateway.period))
    try:
        while (limit is None or n < limit) and not (stop is not None and stop()):
            data = down() if down is not None else b''
            if data:
                gateway.receive(data)
            out = gateway.tick()
            if out and up is not None:
                up(out)
            n += 1
            wait = t0 + n * gateway.period - clock()
            if wait > 0:
                sleep(wait)
            else:
                late += 1
    finally:
        gateway.stop_all()
    return dict(periods=n, late=late)
