"""
@module controlspace.custom.control_can_motor

cs-10 (CONTROL_SPACE_PLAN): a drive joint BEHIND A CAN BUS as the device of a control loop. The joint runs its own
inner loops in its own firmware; what the control space sends it is a setpoint, and what comes back is its report.
So the agent's control input stays what it is everywhere else: a ControlLoopState (control_state).

The wire is "Motor CAN Protocol V1.0" as extended by YHorizon-JM firmware 1.8 (Classic CAN, 11-bit ids, 8 data bytes,
little-endian, 1 Mbit/s, node ids 1..63). Source of every constant below: sdk/protocol/yfoc_protocol.toml and
sdk/protocol/Motor CAN Protocol V1.0.md of github.com/YHorizon-Robot/YHorizon-JM at commit f201eae4. This file is an
independent implementation written from that specification: no upstream code is copied (upstream firmware and sdk
are GPL-3.0-only; this module is apache-2.0).

  frames        position_command, velocity_command, management commands, set_gains  ->  (can_id, 8 bytes)
  parse(frame)  -> dict(kind='feedback' | 'status' | 'ack' | 'gains' | ..., node, ...) in SI units
  JointLink     the gateway's side: a ControlLoopState in, frames out; frames in, the report out
  SimJoint      a joint that answers the same frames, run by a control-space design against a plant (the twin)

A value that does not fit its field is REFUSED here, never clamped silently. Not carried by this file: Motion mode
(impedance), direct current commands, commissioning, group sync.
"""
import math
import struct

from controlspace.custom import control_state as ST

# ---- ids (base + node id)
ID_VELOCITY, ID_GAINS, ID_POSITION, ID_MGMT, ID_ACK, ID_FEEDBACK, ID_STATUS = 0x140, 0x180, 0x1C0, 0x200, 0x280, 0x300, 0x380
NODE_MIN, NODE_MAX = 1, 63
# ---- management commands
CMD_DISABLE, CMD_CLEAR_FAULT, CMD_SET_MODE, CMD_SET_CMD_TIMEOUT, CMD_GET_STATUS, CMD_GET_FEEDBACK = 0x02, 0x04, 0x06, 0x0B, 0x10, 0x11
CMD_SET_GAINS = 0x20
RESULTS = {0: 'ok', 1: 'invalid-command', 2: 'invalid-state', 3: 'out-of-range', 4: 'fault-active', 5: 'busy', 6: 'internal-error'}
STATES = {0: 'disabled', 1: 'ready', 2: 'running', 3: 'fault', 4: 'calibrating'}
MODES = {'motion': 0, 'velocity': 1, 'position': 2}
FAULTS = {0x0001: 'over-temperature', 0x0002: 'over-current', 0x0004: 'over-voltage', 0x0008: 'under-voltage',
          0x0010: 'encoder', 0x0020: 'stall-overload', 0x0040: 'driver', 0x0080: 'command-timeout',
          0x0100: 'position-error', 0x0200: 'motor-phase', 0x0800: 'current-sense'}
FAULT_CMD_TIMEOUT = 0x0080
WARNINGS = {0x01: 'temperature', 0x02: 'bus-voltage', 0x04: 'current-limit', 0x10: 'absolute-position-unknown'}
# ---- resolutions (SI per count)
POS_LSB, VEL_LSB, TORQUE_LSB, VBUS_LSB, TEMP_LSB = 0.0001, 0.1, 0.001, 0.01, 0.1
GAIN_LSB = {'velocity': (0.001, 0.001, None), 'position': (0.01, 0.001, 0.001)}      # kp, ki, kd (None: must be 0)
LEASE_MS_MIN, LEASE_MS_MAX, LEASE_MS_DEFAULT = 10, 1000, 50
LEASE_PERIODS = 8          # the specification: set the lease to 8 send periods


def _node(node):
    if isinstance(node, bool) or not isinstance(node, int) or not NODE_MIN <= node <= NODE_MAX:
        raise ValueError('node id %r: a joint\'s id is a whole number from %d to %d' % (node, NODE_MIN, NODE_MAX))
    return node


def _count(what, value, lsb, lo, hi):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError('%s %r is not a finite number' % (what, value))
    c = int(math.floor(abs(value) / lsb + 0.5)) * (1 if value >= 0 else -1)
    if not lo <= c <= hi:
        raise ValueError('%s %r does not fit its field (%g to %g): it is not sent clamped' % (what, value, lo * lsb, hi * lsb))
    return c


def position_command(node, position_rad, max_velocity_rad_s):
    """Position mode: the target of the OUTPUT shaft (continuous, from the mechanical zero) and the speed limit."""
    return (ID_POSITION + _node(node), struct.pack('<iI', _count('position', position_rad, POS_LSB, -2 ** 31, 2 ** 31 - 1),
                                                   _count('maximum velocity', max_velocity_rad_s, VEL_LSB, 1, 2 ** 32 - 1)))


def velocity_command(node, velocity_rad_s):
    return (ID_VELOCITY + _node(node), struct.pack('<iI', _count('velocity', velocity_rad_s, VEL_LSB, -2 ** 31, 2 ** 31 - 1), 0))


def management(node, cmd, seq, params=b''):
    if not 0 <= seq <= 255 or len(params) > 6:
        raise ValueError('a management frame carries a sequence 0..255 and at most 6 parameter bytes')
    return (ID_MGMT + _node(node), bytes([cmd, seq]) + bytes(params) + bytes(6 - len(params)))


def set_mode(node, seq, mode):
    if mode not in MODES:
        raise ValueError('mode %r is not one of %s' % (mode, ', '.join(MODES)))
    return management(node, CMD_SET_MODE, seq, bytes([MODES[mode]]))


def set_command_timeout(node, seq, lease_ms):
    if isinstance(lease_ms, bool) or not isinstance(lease_ms, int) or not LEASE_MS_MIN <= lease_ms <= LEASE_MS_MAX:
        raise ValueError('lease %r ms: a whole number from %d to %d' % (lease_ms, LEASE_MS_MIN, LEASE_MS_MAX))
    return management(node, CMD_SET_CMD_TIMEOUT, seq, struct.pack('<H', lease_ms))


def set_gains(node, seq, mode, kp, ki, kd):
    """The joint's OWN outer-loop gains, in the wire's units: velocity kp in pu per rad/s and ki in pu per rad;
    position kp in 1/s, ki in 1/s^2, kd dimensionless (pu = the joint's per-unit torque command)."""
    if mode not in GAIN_LSB:
        raise ValueError('gains of mode %r are not carried here (velocity, position)' % (mode,))
    raw = []
    for what, v, lsb in zip(('kp', 'ki', 'kd'), (kp, ki, kd), GAIN_LSB[mode]):
        if lsb is None:
            if v:
                raise ValueError('%s gains have no %s: it must be 0' % (mode, what))
            raw.append(0)
        else:
            raw.append(_count('%s %s' % (mode, what), v, lsb, 0, 65535))
    return (ID_GAINS + _node(node), struct.pack('<BBHHH', MODES[mode], seq, *raw))


def lease_for(send_period_s):
    """The lease the specification asks for at a send period: 8 periods, in whole ms, within what the joint takes."""
    ms = int(math.ceil(LEASE_PERIODS * send_period_s * 1000.0 - 1e-9))
    if ms > LEASE_MS_MAX:
        raise ValueError('a send period of %r s needs a lease of %d ms; the joint takes at most %d (send at 8 Hz or faster)'
                         % (send_period_s, ms, LEASE_MS_MAX))
    return max(ms, LEASE_MS_MIN)


def parse(frame, torque_exp=None):
    """A frame FROM a joint -> what it says, in SI units; None for an id this file does not carry.
    torque_exp: the joint's decimal exponent for torque fields (its current-configuration page 2, byte 7); without
    it the torque of a feedback frame is not read (None), never assumed."""
    can_id, data = frame
    if len(data) != 8:
        raise ValueError('a frame of this protocol has 8 data bytes (got %d)' % len(data))
    base, node = can_id & ~0x3F, can_id & 0x3F
    if base == ID_FEEDBACK:
        p, v, t = struct.unpack('<ihh', data)
        return dict(kind='feedback', node=node, position=p * POS_LSB, velocity=v * VEL_LSB,
                    torque=None if torque_exp is None else t * TORQUE_LSB * 10.0 ** torque_exp)
    if base == ID_STATUS:
        state, fault, vbus, temp, b7 = struct.unpack('<BHHHB', data)
        return dict(kind='status', node=node, state=STATES.get(state, 'unknown-%d' % state), fault_code=fault,
                    faults=[n for bit, n in FAULTS.items() if fault & bit], bus_voltage=vbus * VBUS_LSB,
                    temperature=temp * TEMP_LSB, warnings=[n for bit, n in WARNINGS.items() if b7 & bit],
                    mode={v_: k for k, v_ in MODES.items()}.get((b7 >> 5) & 3), inner_loop='current' if b7 >> 7 else 'voltage')
    if base == ID_ACK:
        cmd, seq, res, state, fault = struct.unpack('<BBBBH', data[:6])
        return dict(kind='ack', node=node, command=cmd, seq=seq, result=RESULTS.get(res, 'unknown-%d' % res),
                    state=STATES.get(state, 'unknown-%d' % state), fault_code=fault)
    if base == ID_GAINS:
        mode, seq, kp, ki, kd = struct.unpack('<BBHHH', data)
        name = {v_: k for k, v_ in MODES.items()}.get(mode)
        lsb = GAIN_LSB.get(name)
        return dict(kind='gains', node=node, mode=name, seq=seq, raw=(kp, ki, kd),
                    gains=None if lsb is None else tuple(None if l_ is None else r * l_ for r, l_ in zip((kp, ki, kd), lsb)))
    return None


def status_frame(node, state, fault_code, bus_voltage, mode, inner_current=True, warnings=0):
    """What a joint sends as its status (used by SimJoint)."""
    st = {v: k for k, v in STATES.items()}[state]
    return (ID_STATUS + _node(node), struct.pack('<BHHHB', st, fault_code, _count('bus voltage', bus_voltage, VBUS_LSB, 0, 65535),
                                                 0, (warnings & 0x1F) | (MODES[mode] << 5) | (0x80 if inner_current else 0)))


class JointLink:
    """The gateway's side of one joint in position mode: commands arrive as ControlLoopState commands, are answered
    by number as on any board, and leave as frames; the joint's frames become the loop's report.

      start()        -> frames to send once: position mode, the command lease for this send period
      command(cmd)   a ControlLoopState command (setpoint in rad of the output shaft, enable)
      tick()         -> frames for this send period: the target (which renews the joint's lease) while enabled; one
                        DISABLE when enable goes off; otherwise a request for feedback, so the position stays known
      receive(frame) a frame from the bus
      report()       the ControlLoopState, as the loop's report

    A joint fault (its status frame) turns the loop's status to fault and its enable off; commands are then answered
    rejected-busy until clear_fault() is sent and the joint reports running again."""

    def __init__(self, loop_name, node, send_period_s, max_velocity_rad_s, setpoint_limits, boot_session, torque_exp,
                 design='', design_rev=0):
        if setpoint_limits is None or len(setpoint_limits) != 2 or not setpoint_limits[0] < setpoint_limits[1]:
            raise ValueError('state the setpoint limits (lo, hi) in rad of the output shaft: the joint\'s travel')
        if isinstance(torque_exp, bool) or not isinstance(torque_exp, int):
            raise ValueError('state torque_exp, the joint\'s torque exponent (read from the joint: current configuration '
                             'page 2, byte 7)')
        self.node, self.period, self.vmax, self.limits = _node(node), float(send_period_s), max_velocity_rad_s, tuple(setpoint_limits)
        position_command(self.node, 0.0, max_velocity_rad_s)            # refuses a speed limit that does not fit
        self.lease_ms, self.torque_exp = lease_for(self.period), torque_exp
        self.state = ST.new_state(loop_name, design, design_rev, boot_session)
        self.fault, self.faults, self.joint_state, self._seq, self._was_enabled, self.acks = False, [], None, 0, False, []

    def _next(self):
        self._seq = self._seq % 255 + 1
        return self._seq

    def start(self):
        return [set_mode(self.node, self._next(), 'position'), set_command_timeout(self.node, self._next(), self.lease_ms)]

    def command(self, cmd):
        self.state = ST.apply_command(self.state, cmd, self.limits, busy=self.fault)
        return self.state

    def clear_fault(self):
        return [management(self.node, CMD_CLEAR_FAULT, self._next()), management(self.node, CMD_GET_STATUS, self._next())]

    def tick(self):
        s = self.state
        if s['enable'] and not self.fault:
            self._was_enabled = True
            return [position_command(self.node, s['setpoint'], self.vmax)]
        if self._was_enabled:
            self._was_enabled = False
            return [management(self.node, CMD_DISABLE, self._next())]
        return [management(self.node, CMD_GET_FEEDBACK, self._next())]

    def receive(self, frame):
        m = parse(frame, self.torque_exp)
        if m is None or m['node'] != self.node:
            return None
        s = dict(self.state)
        if m['kind'] == 'feedback':
            s.update(measurement=m['position'], error=s['setpoint'] - m['position'], output=m['torque'],
                     status='fault' if self.fault else 'active' if s['enable'] else 'idle')
        elif m['kind'] == 'status':
            self.joint_state, self.faults = m['state'], m['faults']
            self.fault = bool(m['fault_code']) or m['state'] == 'fault'
            s['saturated'] = 'current-limit' in m['warnings']
            if self.fault:
                s.update(enable=False, status='fault')
            elif s['status'] == 'fault':
                s['status'] = 'idle'
        elif m['kind'] == 'ack':
            self.acks.append(m)
        self.state = s
        return m

    def report(self):
        self.state = dict(self.state, seq=(self.state['seq'] + 1) % 65536)
        return dict(self.state)


class SimJoint:
    """A joint on the bus, for the twin: it answers the frames above the way the specification says, and moves as a
    control-space design run against a plant says. design: the specs of the joint's position cascade; plant: a
    (step, read) pair; setpoint / measurement: the design's nodes; measurements: {node: plant output} for the rest;
    actuator: its output; torque_of: (node, N m at the output per unit of that node) for the feedback's torque field.

    Simplified, and said here: the speed limit of a position command is kept but not applied (the design's own
    velocity limit is what holds); when the lease runs out the real joint brakes along a ramp before opening its bridge;
    this one opens it at once (drive 0). With the bridge open the drive is 0 V, not an open circuit."""

    def __init__(self, node, design, plant, setpoint, measurement, actuator, measurements, torque_of, bus_voltage, torque_exp=0):
        from controlspace.custom import control_sim as CS
        self.node, self.ctl, (self.step, self.read) = _node(node), CS.Controller(design), plant
        self.sp, self.y, self.act, self.more, self.torque_of = setpoint, measurement, actuator, dict(measurements or {}), torque_of
        self.vbus, self.exp = bus_voltage, torque_exp
        self.mode, self.fault, self.bridge, self.target, self.vmax = 'motion', 0, False, None, None
        self.lease_s, self.since, self.time, self.out = LEASE_MS_DEFAULT / 1000.0, 0.0, 0.0, []

    def _status(self):
        return status_frame(self.node, 'fault' if self.fault else 'running', self.fault, self.vbus, self.mode)

    def _feedback(self):
        outs = self.read.outputs()
        tq = 0.0
        if self.bridge and self.torque_of[0] in self.ctl.values:
            tq = self.ctl.values[self.torque_of[0]] * self.torque_of[1]
        lim = 32767 * TORQUE_LSB * 10.0 ** self.exp
        return (ID_FEEDBACK + self.node, struct.pack('<ihh', _count('position', self.read(), POS_LSB, -2 ** 31, 2 ** 31 - 1),
                                                     _count('velocity', max(-3276.7, min(3276.7, outs['velocity'])), VEL_LSB, -32768, 32767),
                                                     _count('torque', max(-lim, min(lim, tq)), TORQUE_LSB * 10.0 ** self.exp, -32768, 32767)))

    def _ack(self, cmd, seq, result):
        res = {v: k for k, v in RESULTS.items()}[result]
        return (ID_ACK + self.node, struct.pack('<BBBBHBB', cmd, seq, res, 3 if self.fault else 2, self.fault, 0, 0))

    def _off(self):
        self.bridge, self.target = False, None
        self.ctl.reset()

    def send(self, frame):
        """A frame from the host -> the frames the joint answers with."""
        can_id, data = frame
        base, node = can_id & ~0x3F, can_id & 0x3F
        if node != self.node:
            return []
        if base == ID_POSITION:
            if self.mode != 'position' or self.fault:
                return []                                          # not executed, no feedback, the lease is not renewed
            p, vmax = struct.unpack('<iI', data)
            self.target, self.vmax, self.bridge, self.since = p * POS_LSB, vmax * VEL_LSB, True, 0.0
            return [self._feedback()]
        if base != ID_MGMT:
            return []
        cmd, seq = data[0], data[1]
        if cmd == CMD_GET_STATUS:
            return [self._status()]
        if cmd == CMD_GET_FEEDBACK:
            return [self._feedback()]
        if cmd == CMD_DISABLE:
            self._off()
            return [self._ack(cmd, seq, 'ok')]
        if cmd == CMD_SET_MODE:
            if self.fault:
                return [self._ack(cmd, seq, 'invalid-state')]
            if data[2] not in MODES.values():
                return [self._ack(cmd, seq, 'out-of-range')]
            self.mode = {v: k for k, v in MODES.items()}[data[2]]
            self._off()
            return [self._ack(cmd, seq, 'ok')]
        if cmd == CMD_SET_CMD_TIMEOUT:
            ms = struct.unpack('<H', data[2:4])[0]
            if not LEASE_MS_MIN <= ms <= LEASE_MS_MAX:
                return [self._ack(cmd, seq, 'out-of-range')]
            self.lease_s = ms / 1000.0
            return [self._ack(cmd, seq, 'ok')]
        if cmd == CMD_CLEAR_FAULT:
            self.fault = 0
            self._off()
            return [self._ack(cmd, seq, 'ok')]
        return [self._ack(cmd, seq, 'invalid-command')]

    def advance(self, seconds):
        """Let time pass. -> frames the joint sends on its own (a status frame when a new fault appears)."""
        sent, dt = [], self.ctl.dt
        for _ in range(int(round(seconds / dt))):
            if self.bridge:
                self.since += dt
                if self.since > self.lease_s + 1e-12:
                    self.fault |= FAULT_CMD_TIMEOUT
                    self._off()
                    sent.append(self._status())
            u = 0.0
            if self.bridge:
                outs = self.read.outputs()
                ins = {self.sp: self.target, self.y: self.read()}
                ins.update({n: outs[o] for n, o in self.more.items()})
                u = self.ctl.step(ins)[self.act]
            self.step(u, dt)
            self.time += dt
        return sent
