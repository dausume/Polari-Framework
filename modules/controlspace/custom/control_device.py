"""
@module controlspace.custom.control_device

cs-3b (CONTROL_SPACE_PLAN): THE SIMULATED DEVICE. Dustin 2026-12-25: "polari and the isle is what will be shuttling
between the real and sim, therefore it should be our shuttle in the sim and simReal".

A SimDevice is a control loop behind the SAME BYTES a real board speaks: the standing wire frames (magic, version,
msg_type, device, sequence, length, payload, CRC32) carrying ControlLoopState in the wire v2 payload (presence mask,
enums as one byte), encoded and decoded by the framework's own reference codec (grpcbridge.custom.wire_ref,
board.custom.packet_ref). Nothing about the format is defined here: the field map comes from the class by the
standing rule (proto_gen.merge_field_map), the spec from wire_contract.spec. So whatever carries a board's bytes to
Polari (a bridge on the isle) carries a simulated device's, and the Polari object is the same in all three places:
a real board, the twin, simReal.

  command_frame(spec, seq, cmd)    what goes DOWN: only the command fields set, presence-masked (never the name:
                                   the binding addresses the device)
  SimDevice.receive(bytes)         the device reads its link: resyncs over noise, drops a frame with a bad CRC
                                   without an answer, answers a payload it cannot decode with rejected-invalid
  SimDevice.tick(measurement)      one control period: the loop steps, the report goes UP as a frame
  read_reports(parser, spec, bytes)  the other end: frames -> ControlLoopState dicts

  Shuttle                          one device in the simReal world and one in the twin, the same design, the SAME
                                   command bytes to both; each closes its own loop on its own world; the two-world
                                   bridge compares what the twin predicts with what the real side reports

The board semantics are control_state's (apply_command, loop_tick); this file only puts them behind the wire.

Pure but for Shuttle, which is handed two engine worlds and a bridge (it imports no engine itself).
"""
import struct

from controlspace.custom import control_sim as CS
from controlspace.custom import control_state as ST

CLASS = 'ControlLoopState'
MSG_TYPE = 1


def field_map():
    """The class's field map by the standing rule (tags alphabetical for a fresh class)."""
    from grpcbridge.custom import proto_gen
    return proto_gen.merge_field_map(ST.field_snapshot())


def wire_spec(instances=1):
    """The wire v2 spec of ControlLoopState, from the framework's own spec builder."""
    from grpcbridge.custom import wire_contract
    return wire_contract.spec(CLASS, field_map(), enums=ST.ENUMS, instances=instances)


def command_frame(spec, seq, cmd, device_id=0, index=0):
    """A command as bytes. cmd: control_state.command(...). Only its command fields go on the wire."""
    from grpcbridge.custom import wire_ref
    vals = {k: v for k, v in cmd.items() if k != 'name'}
    return wire_ref.frame(MSG_TYPE, device_id, seq, wire_ref.encode(spec, vals, index=index, present=list(vals)),
                          version=spec['wire_version'])


def new_parser():
    from board.custom.packet_ref import StreamParser
    return StreamParser()


def read_reports(parser, spec, data):
    """Bytes from a device -> the ControlLoopState dicts they carry (frames of other types are skipped)."""
    from grpcbridge.custom import wire_ref
    out = []
    for mt, _dev, _seq, payload, _ver in parser.feed(data):
        if mt != MSG_TYPE:
            continue
        _ix, _present, vals = wire_ref.decode(spec, payload)
        out.append(vals)
    return out


class SimDevice:
    """One loop on one simulated device. design: control_sim.design_specs(...). The three node names say which
    blocks are the setpoint, the measurement and the actuator's output."""

    def __init__(self, design, name, boot_session, setpoint_node, measurement_node, actuator, design_rev=0,
                 spec=None, device_id=0):
        self.design, self.name = design, name
        self.sp, self.y, self.actuator = setpoint_node, measurement_node, actuator
        self.spec = spec or wire_spec()
        self.device_id = device_id
        self.design_rev = design_rev
        self.limits = ST.setpoint_limits(design)
        self.controller = CS.Controller(design)
        self.parser = new_parser()
        self.state = ST.new_state(name, design['name'], design_rev, boot_session)
        self.undecodable = 0

    def restart(self, boot_session):
        """A device start: the loop is off, nothing answered, the link's half-read bytes are gone."""
        self.controller.reset()
        self.parser = new_parser()
        self.state = ST.new_state(self.name, self.design['name'], self.design_rev, boot_session)

    def receive(self, data):
        """Read the link. -> how many commands were answered."""
        from grpcbridge.custom import wire_ref
        n = 0
        for mt, _dev, _seq, payload, _ver in self.parser.feed(data):
            if mt != MSG_TYPE:
                continue
            try:
                _ix, _present, vals = wire_ref.decode(self.spec, payload)
            except (ValueError, IndexError, struct.error):   # a payload that says a field is there and ends
                self.undecodable += 1
                self.state = dict(self.state, last_command_result='rejected-invalid')
                n += 1
                continue
            self.state = ST.apply_command(self.state, dict(vals, name=self.name), self.limits)
            n += 1
        return n

    def tick(self, measurement, extra=None):
        """One control period. -> (output, the report as frame bytes)."""
        from grpcbridge.custom import wire_ref
        self.state, u = ST.loop_tick(self.state, self.controller, measurement, self.sp, self.y, self.actuator, extra)
        payload = wire_ref.encode(self.spec, self.state)
        return u, wire_ref.frame(MSG_TYPE, self.device_id, self.state['seq'], payload,
                                 version=self.spec['wire_version'])


class Shuttle:
    """The object path over the two-world bridge. bridge: assembly_orchestrator's Bridge (two worlds in step).
    real, twin: a SimDevice each, built from the same design. drive: the world actuator the loop drives; its
    position reading is the measurement."""

    def __init__(self, bridge, real, twin, drive):
        if real.design is not twin.design and real.design != twin.design:
            raise ValueError('the twin\'s device must run the same design as the real one')
        self.bridge, self.real, self.twin, self.drive = bridge, real, twin, drive
        self.spec = real.spec
        self.rx_real, self.rx_twin = new_parser(), new_parser()
        self.last_real = self.last_twin = None
        self.sent = 0

    def send(self, cmd):
        """A command object goes down as ONE frame, the same bytes to both devices. -> the bytes."""
        self.sent += 1
        data = command_frame(self.spec, self.sent, cmd)
        self.real.receive(data)
        self.twin.receive(data)
        return data

    @staticmethod
    def _step(dev, y):
        """One period of either kind of device on a measurement in SI. -> (output in SI, the report frame or None).
        A FixedDevice (the firmware's model) takes and gives counts: the measurement is rounded to a count at the
        board's edge, and one that does not fit reads as missing."""
        prog = getattr(dev, 'prog', None)
        if prog is None:
            return dev.tick(y)
        c = dev.FX.rha(y * 2 ** prog['frac_bits'])
        out, frame = dev.tick(c if abs(c) <= dev.FX.I32_MAX else None)
        return out * prog['lsb'], frame

    def tick(self):
        """One control period in both worlds. -> dict(ok, report, predicted, events, ...): `report` is the latest
        the REAL device sent up (decoded from its bytes), `predicted` the latest the twin's device sent; either is
        None until that device has reported (a firmware device reports every few periods, not every one)."""
        y_r = self.bridge.real.readings()['drives'][self.drive]['position']
        y_t = self.bridge.twin.readings()['drives'][self.drive]['position']
        u_r, up_r = self._step(self.real, y_r)
        u_t, up_t = self._step(self.twin, y_t)
        r = self.bridge.tick({self.drive: u_r}, twin_ctrl={self.drive: u_t})
        if not r['ok']:
            return r
        if up_r:
            self.last_real = read_reports(self.rx_real, self.spec, up_r)[-1]
        if up_t:
            self.last_twin = read_reports(self.rx_twin, self.spec, up_t)[-1]
        return dict(r, report=self.last_real, predicted=self.last_twin, bytes_up=len(up_r or b''))


class FixedDevice:
    """The MODEL of the generated firmware (control_firmware): the loop in fixed point behind the standing frames,
    with the board's edge (the codec's 4-byte float <-> count) reproduced. Its report frames are what the firmware
    must send, byte for byte.

    How it differs from SimDevice (which runs the float reference):
      - a setpoint is held as a count, so what is reported back is the commanded value rounded to one count and
        then to the board's 4-byte float; limits are compared in counts
      - arithmetic overflow in the loop is a fault: output 0, loop off (like a missing measurement)
      - a report goes up every `report_every` periods (a frame takes longer to send than one period can spare)
      - the measurement comes as a count, or None for 'missing'

    prog: control_fixed.compile_design(...). The design must have one setpoint, one measurement, one output."""

    def __init__(self, prog, name, boot_session, report_every, design_rev=0, spec=None, device_id=0):
        from controlspace.custom import control_fixed as FX
        d = prog['design']
        kinds = [d['specs'][n]['kind'] for n in prog['inputs']]
        if sorted(kinds) != ['measurement', 'setpoint'] or len(prog['outputs']) != 1:
            raise ValueError('the firmware loop takes one setpoint, one measurement and one output; design %s has '
                             'inputs %s and %d output(s)' % (prog['name'], kinds, len(prog['outputs'])))
        if not isinstance(report_every, int) or isinstance(report_every, bool) or report_every < 1:
            raise ValueError('report_every %r: state a whole number of periods' % (report_every,))
        self.FX, self.prog, self.name = FX, prog, name
        self.design = d
        self.sp = next(n for n in prog['inputs'] if d['specs'][n]['kind'] == 'setpoint')
        self.y = next(n for n in prog['inputs'] if d['specs'][n]['kind'] == 'measurement')
        self.actuator = prog['nodes'][prog['outputs'][0]]['actuator']
        self.lo = prog['nodes'][self.sp].get('lo', -FX.I32_MAX)
        self.hi = prog['nodes'][self.sp].get('hi', FX.I32_MAX)
        self.F = prog['frac_bits']
        self.spec = spec or wire_spec()
        self.device_id, self.design_rev, self.report_every = device_id, design_rev, report_every
        self.controller = FX.FixedController(prog)
        self.parser = new_parser()
        self.restart(boot_session)

    def restart(self, boot_session):
        self.controller.reset()
        self.parser = new_parser()
        self.s = dict(seq=0, boot_session=boot_session, enable=False, sp=0, meas=0, out=0, err=0, saturated=False,
                      last_command_id=0, last_command_result='', status='idle')

    def _sat(self, v):
        m = self.FX.I32_MAX
        return m if v > m else -m if v < -m else v

    def receive(self, data):
        from grpcbridge.custom import wire_ref
        s, n = self.s, 0
        for mt, _dev, _seq, payload, ver in self.parser.feed(data):
            if mt != MSG_TYPE:
                continue
            n += 1
            try:
                if ver != self.spec['wire_version']:
                    raise ValueError('another wire version')
                _ix, present, vals = wire_ref.decode(self.spec, payload)
            except (ValueError, IndexError, struct.error):
                s['last_command_result'] = 'rejected-invalid'
                continue
            cid = vals.get('command_id')
            if cid is None or not 1 <= cid <= ST.COMMAND_ID_MAX:
                s['last_command_result'] = 'rejected-invalid'
                continue
            if cid == s['last_command_id']:
                continue
            s['last_command_id'] = cid
            bad = bool(set(present) - {'command_id', 'setpoint', 'enable', 'name'}) or not (
                'setpoint' in vals or 'enable' in vals)
            c = None
            if 'setpoint' in vals:
                c = self.FX.f32_bits_to_count(self.FX.f32_bits(vals['setpoint']), self.F)
                bad = bad or c is None or c < self.lo or c > self.hi
            if bad:
                s['last_command_result'] = 'rejected-invalid'
            elif s['status'] == 'fault':
                s['last_command_result'] = 'rejected-busy'
            else:
                s['last_command_result'] = 'applied'
                if c is not None:
                    s['sp'] = c
                if 'enable' in vals:
                    s['enable'] = bool(vals['enable'])
        return n

    def _fault(self):
        self.controller.reset()
        self.s.update(out=0, saturated=False, status='fault', enable=False)

    def tick(self, measurement_count):
        """One control period. -> (output count, the report frame or None when this period sends none)."""
        s = self.s
        s['seq'] += 1
        if measurement_count is None:
            self._fault()
        else:
            s['meas'] = measurement_count
            if not s['enable']:
                self.controller.reset()
                s.update(out=0, err=self._sat(s['sp'] - s['meas']), saturated=False,
                         status='fault' if s['status'] == 'fault' else 'idle')
            else:
                out = self.controller.step_counts({self.sp: s['sp'], self.y: s['meas']})[self.actuator]
                if self.controller.overflow:
                    self._fault()
                else:
                    sat = any(st.get('saturated') for st in self.controller.state.values())
                    s.update(out=out, err=self._sat(s['sp'] - s['meas']), saturated=sat,
                             status='saturated' if sat else 'active')
        return s['out'], (self.report_frame() if s['seq'] % self.report_every == 0 else None)

    def report(self):
        """The report as the Polari object's values (floats in SI: the board's 4-byte floats, widened exactly)."""
        s, FX = self.s, self.FX
        f = lambda c: FX.f32_value(FX.count_to_f32_bits(c, self.F))
        return dict(name=self.name, seq=s['seq'], boot_session=s['boot_session'], design=self.prog['name'],
                    design_rev=self.design_rev, enable=s['enable'], setpoint=f(s['sp']), measurement=f(s['meas']),
                    output=f(s['out']), error=f(s['err']), saturated=s['saturated'],
                    last_command_id=s['last_command_id'], last_command_result=s['last_command_result'],
                    status=s['status'])

    def report_frame(self):
        from grpcbridge.custom import wire_ref
        vals = self.report()
        return wire_ref.frame(MSG_TYPE, self.device_id, self.s['seq'],
                              wire_ref.encode(self.spec, vals, present=list(vals)), version=self.spec['wire_version'])
