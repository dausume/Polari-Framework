"""
@module controlspace.custom.control_gateway

cs-11 (CONTROL_SPACE_PLAN): THE GATEWAY. A drive unit behind a CAN bus speaks its maker's frames, not Polari's. The
gateway stands between: towards Polari it is a device like any board, the SAME BYTES (the standing wire frames
carrying ControlLoopState, control_device), one wire device id per drive unit; towards the bus it is one DriveUnitLink per
drive unit (control_can_motor) on one bus (control_can_bus).

  Polari / the isle's bridge  <- standing frames ->  DriveUnitGateway  <- CAN frames ->  drive units (real, or a SimSegment)

So what commands an Arduino loop commands a drive unit, and what reads its report reads a drive unit's. And because the bus is
the same class whether real or twin, the gateway that is tested against the twin is, to the last line, the gateway
that drives the unit.

  drive_unit_binding(sensor, drive)        a ControlBinding row of board 'can-drive-unit', checked: nothing defaulted
  gateway_from_bindings(...)          the gateway of some ControlBinding rows on a bus
  twin_segment(...)                   the SimSegment of the SAME rows (their `twin` entries) on the far end
  DriveUnitGateway.receive(bytes)         commands, as standing frames; the frame's device id says which drive unit
  DriveUnitGateway.tick()                 one send period -> the reports, as standing frames
  run(gateway, ...)                   the gateway against a clock; when it stops, for any reason, every drive unit on
                                      the bus is told to open its bridge (the broadcast DISABLE)

A ControlBinding row of board 'can-drive-unit' (ControlBinding's own fields, no new ones):
  design_name   the design that MODELS the drive unit's own loops. Its setpoint node's lo / hi are the drive unit's travel
                (the same place every loop keeps its limits); the twin runs it. Nothing is compiled from it: the
                drive unit runs its maker's firmware.
  loop_name, device_id   as on a board
  sensor_json   {"kind": "drive_unit", "source": ...}    the drive unit's own encoder, read over the bus
  drive_json    {"kind": "can_drive_unit", "node": 1..63, "send_period_s": ..., "max_velocity_rad_s": ..., "source": ...,
                 "twin": {...}}
                `twin` (only the twin reads it) is what a real drive unit would say or do by itself, stated:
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

BOARD = 'can-drive-unit'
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


def drive_unit_binding(sensor, drive):
    """The sensor and drive entries of a 'can-drive-unit' binding, checked -> (drive, twin or None)."""
    if not isinstance(sensor, dict) or sensor.get('kind') != 'drive_unit':
        raise ValueError("a can-drive-unit binding's sensor is {\"kind\": \"drive_unit\", \"source\": ...}: the drive unit's own "
                         "encoder, read over the bus")
    _stated('sensor (drive unit)', sensor, SENSOR_FIELDS)
    if not isinstance(drive, dict) or drive.get('kind') != 'can_drive_unit':
        raise ValueError('a can-drive-unit binding\'s drive is {"kind": "can_drive_unit", ...}')
    _stated('drive (can_drive_unit)', drive, DRIVE_FIELDS, ('twin',))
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
    """A ControlBinding row of board 'can-drive-unit' -> dict(name, loop_name, device_id, design (specs), drive, twin,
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
    drive, twin = drive_unit_binding(sensor, drive)
    if not _g(row, 'loop_name'):
        raise ValueError("binding '%s' does not state its loop_name" % binding_name)
    design = CS.design_specs(manager, _g(row, 'design_name'))
    limits = ST.setpoint_limits(design)
    if limits[0] is None or limits[1] is None:
        raise ValueError("design '%s': its setpoint states no lo / hi; a drive unit's travel must be stated there" % design['name'])
    sp, y, act, more = A._single(design, twin['measurements']) if twin is not None else (None, None, None, {})
    return dict(name=binding_name, loop_name=_g(row, 'loop_name'), device_id=int(_g(row, 'device_id') or 0), design=design,
                drive=drive, twin=twin, limits=limits, setpoint=sp, measurement=y, actuator=act, measurements=more)


def link_of(b, boot_session):
    d = b['drive']
    return CAN.DriveUnitLink(b['loop_name'], d['node'], d['send_period_s'], d['max_velocity_rad_s'], b['limits'], boot_session,
                         design=b['design']['name'], design_rev=b['design']['revision'])


def gateway_from_bindings(manager, binding_names, bus, boot_session, report_every=1):
    return DriveUnitGateway(bus, {b['device_id']: link_of(b, boot_session)
                              for b in (read_binding(manager, n) for n in binding_names)}, report_every)


def twin_drive_unit(manager, b):
    """The simulated drive unit a binding's `twin` entry describes, on a fresh control-plant."""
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
    unit = CAN.SimDriveUnit(b['drive']['node'], b['design'], control_plant, b['setpoint'], b['measurement'], b['actuator'],
                        b['measurements'], (t['torque_node'], t['gear_ratio'] * t['torque_constant_nm_per_a']),
                        t['bus_voltage'], t['torque_exp'], t['torque_constant_nm_per_a'], t['gear_ratio'],
                        t['stop_decel_rad_s2'], t['board'], tuple(t['firmware']), t['capability'])
    # for a torque from outside: the inertia at the output shaft, from the control-plant's own matrix (control_drive's
    # model has d(velocity)/dt = (gear x Kt / J) x current), where it is such a model
    p = _facts.get('params') or {}
    states = list(p.get('states') or [])
    if _facts.get('kind') == 'state_space' and 'current' in states and 'velocity' in states:
        per_amp = float(p['a'][states.index('velocity')][states.index('current')])
        if per_amp > 0:
            unit.inertia_at_output_kg_m2 = t['gear_ratio'] * t['torque_constant_nm_per_a'] / per_amp
    return unit


def load_design(manager, link, design_name, twin_unit=None, twin=None, slot=None):
    """Put ANOTHER design on one loop while it runs (a controller swapped for a task). The loop's state object stays
    the same; its `design` and `design_rev` say what now runs, and its travel is the new design's setpoint lo / hi.

    Where the design is actually loaded is the DEVICE's side:
      - a BOARD that runs the interpreted loop firmware (`link` is a control_vm_link.BoardLoop): the design is compiled
        to a program at the board's fraction bits, checked against what the board holds and can time, and sent part
        by part over its line; the board commits it only with its loop off and answers each part by number. Refused,
        with the board's own reason, when it cannot run it.
        If the loop is ON and the board's compiled core is stated (cs-12d), the change is made through the core: the
        loop goes onto it, holding where it stands, the new design is loaded or selected, and the loop goes back onto
        the program. Without a stated core a change with the loop on is refused, as before.
        With `slot` (cs-12c) the design is run FROM THE BOARD'S KEPT LIBRARY: if that slot already holds this design
        at this revision it is only selected (no program crosses the line and nothing is written to the board's
        storage); otherwise it is kept there first (written once, read back), then selected.
      - the twin's drive unit (`twin_unit`, a SimDriveUnit, with the binding's `twin` entry): its controller is replaced
        by the new design's, starting with empty state (no integrator is carried over: under a standing load the
        output steps; a transfer without that step is not built).
      - a real drive unit that runs its MAKER'S firmware has no loader, so without `twin_unit` it is refused rather
        than relabel a loop that still runs something else.
    Refused too, for a drive unit: a design with no stated travel, a loop that is on with its setpoint outside the new
    travel, a design of another period than the unit's (its rate is fixed), a design without the twin's torque node."""
    from controlspace.custom import control_analyses as A
    from controlspace.custom import control_sim as CS
    from controlspace.custom import control_state as ST
    design = CS.design_specs(manager, design_name)
    if slot is not None and not hasattr(link, 'run_kept'):
        raise ValueError("loop '%s' has no kept library: a slot is a board's (control_vm_link.BoardLoop)" % getattr(link, 'name', '?'))
    if hasattr(link, 'load') and hasattr(link, 'fits'):          # a board that runs the interpreted loop firmware
        if getattr(link, 'core', None) is not None and link.state is not None and link.state.get('enable'):
            done = link.swap(design, slot)                  # the loop is on: the board's compiled core holds meanwhile
        else:
            done = link.load(design) if slot is None else link.run_kept(design, slot)
        return dict(done, loop=link.name, design=design['name'], design_rev=design['revision'], limits=link.limits)
    lo, hi = ST.setpoint_limits(design)
    if lo is None or hi is None:
        raise ValueError("design '%s': its setpoint states no lo / hi; a drive unit's travel must be stated there" % design_name)
    s = link.state
    at = s['setpoint'] if s['enable'] else s['measurement']
    if isinstance(at, (int, float)) and not lo <= at <= hi:
        raise ValueError("loop '%s' stands at %g, outside the travel %g to %g of design '%s'" % (s['name'], at, lo, hi, design_name))
    if twin_unit is None:
        raise ValueError("loop '%s': a drive unit that runs its maker's firmware has no loader for a design; the twin's "
                         "unit can take one, and so can a board built with the interpreted loop firmware "
                         "(control_vm_link.BoardLoop)" % s['name'])
    if twin is None:
        raise ValueError('the binding\'s twin entry is needed to load a design into the simulated unit')
    sp, y, act, more = A._single(design, twin['measurements'])
    if twin['torque_node'] not in design['specs']:
        raise ValueError("design '%s' has no node '%s' (the twin's torque node)" % (design_name, twin['torque_node']))
    ctl = CS.Controller(design)
    if abs(ctl.dt - twin_unit.ctl.dt) > 1e-12:
        raise ValueError("design '%s' runs at %g s; the unit's loop runs at %g s" % (design_name, ctl.dt, twin_unit.ctl.dt))
    twin_unit.ctl, twin_unit.sp, twin_unit.y, twin_unit.act, twin_unit.more = ctl, sp, y, act, dict(more or {})
    link.limits = (lo, hi)
    link.state = dict(s, design=design['name'], design_rev=design['revision'])
    return dict(loop=s['name'], design=design['name'], design_rev=design['revision'], limits=(lo, hi))


def twin_segment(manager, binding_names, far_end):
    return BUS.SimSegment(far_end, [twin_drive_unit(manager, read_binding(manager, n)) for n in binding_names])


class DriveUnitGateway:
    """links: {wire device id: DriveUnitLink}, all on `bus`, all at one send period (the gateway's period).

      receive(data)   standing frames from Polari's side. -> how many commands were answered. A frame for a device
                      id this gateway does not carry is counted (`unrouted`), never answered by another drive unit
      tick()          one send period: read the bus, let each link send, -> the reports due, as standing frames
      share(shared_unit) / select(unit, loop)   loops behind ONE shared drive unit, and the request to change joint
      clear_fault(device_id)   an operator's act
      stop_all()      every loop off, and the broadcast DISABLE on the bus"""

    def __init__(self, bus, links, report_every=1, spec=None):
        if not links:
            raise ValueError('a gateway carries at least one drive unit')
        periods = sorted({ln.period for ln in links.values()})
        if len(periods) != 1:
            raise ValueError('the drive units of one gateway send at one period; these state %s s' % ', '.join('%g' % p for p in periods))
        nodes = [ln.node for ln in links.values()]
        if len(set(nodes)) != len(nodes):
            raise ValueError('two bindings name the same drive unit (node ids %s)' % sorted(nodes))
        if isinstance(report_every, bool) or not isinstance(report_every, int) or report_every < 1:
            raise ValueError('report_every %r: state a whole number of periods' % (report_every,))
        self.bus, self.links, self.period, self.report_every = bus, dict(links), periods[0], report_every
        self.by_node = {ln.node: ln for ln in links.values()}
        self.spec = spec or DEV.wire_spec()
        self.parser = DEV.new_parser()
        self.ticks = self.unrouted = self.undecodable = self.bad_frames = 0
        self.shared = {}                   # {name: control_shared.SharedUnit}: drive units several joints share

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
                try:
                    link.receive(frame)
                except ValueError:              # a frame cut short: counted, the frames behind it are still read
                    self.bad_frames += 1

    def tick(self):
        from grpcbridge.custom import wire_ref
        self.ticks += 1
        self._read_bus()
        for link in self.links.values():
            for frame in link.tick():
                self.bus.send(frame)
        for su in self.shared.values():
            su.tick()
        if self.ticks % self.report_every:
            return b''
        out = []
        for dev, link in sorted(self.links.items()):
            st = link.report()
            out.append(wire_ref.frame(DEV.MSG_TYPE, dev, st['seq'], wire_ref.encode(self.spec, st),
                                      version=self.spec['wire_version']))
        return b''.join(out)

    def share(self, shared_unit):
        """Put several of this gateway's loops behind one shared drive unit (control_shared.SharedUnit)."""
        mine = {id(ln) for ln in self.links.values()}
        if shared_unit.name in self.shared or any(id(ln) not in mine for ln in shared_unit.links.values()):
            raise ValueError("shared unit '%s': the name is taken, or a loop of it is not this gateway's" % shared_unit.name)
        taken = {id(ln) for su in self.shared.values() for ln in su.links.values()}
        if any(id(ln) in taken for ln in shared_unit.links.values()):
            raise ValueError("shared unit '%s': one of its loops is already behind another shared unit" % shared_unit.name)
        self.shared[shared_unit.name] = shared_unit

    def select(self, unit_name, loop):
        """Ask a shared drive unit to change to `loop`. -> dict(ok, why). An operator's or a plan's act: the
        standing frames carry no such request."""
        if unit_name not in self.shared:
            return dict(ok=False, why="no shared unit named '%s'" % unit_name)
        return self.shared[unit_name].request(loop)

    def clear_fault(self, device_id):
        self.links[device_id].clear_fault()

    def stop_all(self):
        for link in self.links.values():
            link.state = dict(link.state, enable=False)
            link._was_enabled = False
        return self.bus.send(CAN.broadcast_disable())

    def facts(self):
        return dict(period_s=self.period, report_every=self.report_every, unrouted=self.unrouted, undecodable=self.undecodable,
                    bus=self.bus.counts(), shared={n: su.facts() for n, su in sorted(self.shared.items())}, drive_units={dev: ln.facts() for dev, ln in sorted(self.links.items())})


def run(gateway, seconds=None, down=None, up=None, clock=time.monotonic, sleep=time.sleep, stop=None):
    """The gateway against a clock: one tick per period, on a schedule that does not drift (each deadline is counted
    from the start, not from the last tick). down(): bytes that arrived from Polari's side, or b''; up(bytes): the
    reports. A period that finished after the next was due is counted (`late`): the drive units' lease is 8 periods, so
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
