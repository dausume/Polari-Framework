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
        self.sent = 0

    def send(self, cmd):
        """A command object goes down as ONE frame, the same bytes to both devices. -> the bytes."""
        self.sent += 1
        data = command_frame(self.spec, self.sent, cmd)
        self.real.receive(data)
        self.twin.receive(data)
        return data

    def tick(self):
        """One control period in both worlds. -> dict(ok, report, predicted, events, ...): `report` is what the
        REAL device sent up (decoded from its bytes), `predicted` what the twin's device sent."""
        y_r = self.bridge.real.readings()['drives'][self.drive]['position']
        y_t = self.bridge.twin.readings()['drives'][self.drive]['position']
        u_r, up_r = self.real.tick(y_r)
        u_t, up_t = self.twin.tick(y_t)
        r = self.bridge.tick({self.drive: u_r}, twin_ctrl={self.drive: u_t})
        if not r['ok']:
            return r
        rep = read_reports(self.rx_real, self.spec, up_r)
        pred = read_reports(self.rx_twin, self.spec, up_t)
        return dict(r, report=rep[-1], predicted=pred[-1], bytes_up=len(up_r))
