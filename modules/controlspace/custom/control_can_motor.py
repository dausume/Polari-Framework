"""
@module controlspace.custom.control_can_motor

cs-10 (CONTROL_SPACE_PLAN): a drive unit BEHIND A CAN BUS as the device of a control loop. The drive unit runs its own
inner loops in its own firmware; what the control space sends it is a setpoint, and what comes back is its report.
So the agent's control input stays what it is everywhere else: a ControlLoopState (control_state).

The wire is "Motor CAN Protocol V1.0" as extended by YHorizon-JM firmware 1.8 (Classic CAN, 11-bit ids, 8 data bytes,
little-endian, 1 Mbit/s, node ids 1..63). Source of every constant below: sdk/protocol/yfoc_protocol.toml and
sdk/protocol/Motor CAN Protocol V1.0.md of github.com/YHorizon-Robot/YHorizon-JM at commit f201eae4. This file is an
independent implementation written from that specification: no upstream code is copied (upstream firmware and sdk
are GPL-3.0-only; this module is apache-2.0).

  frames        position_command, velocity_command, management commands, set_gains  ->  (can_id, 8 bytes)
  parse(frame)  -> dict(kind='feedback' | 'status' | 'ack' | 'gains' | ..., node, ...) in SI units
  DriveUnitLink     the gateway's side: a ControlLoopState in, frames out; frames in, the report out. It asks the
                drive unit what it is before it will drive it, waits for every answer, and watches that the drive unit
                keeps answering
  SimDriveUnit      a drive unit that answers the same frames, run by a control-space design against a control-plant (the twin)

The link is given nothing about a drive unit that the drive unit can say itself (firmware, capabilities, torque exponent), so
the same link code runs against the twin and a real unit (Dustin 2026-12-27: "the simReal and Real should be as
similar as is feasible so it can act as an effective means of testing"). What carries the frames is control_can_bus;
what turns loops into the standing wire frames is control_gateway.

A value that does not fit its field is REFUSED here, never clamped silently. Not carried by this file: Motion mode
(impedance), direct current commands, commissioning, group sync.
"""
import math
import struct

from controlspace.custom import control_state as ST

# ---- ids (base + node id)
ID_VELOCITY, ID_GAINS, ID_POSITION, ID_MGMT, ID_ACK, ID_FEEDBACK, ID_STATUS = 0x140, 0x180, 0x1C0, 0x200, 0x280, 0x300, 0x380
ID_CURRENT_CONFIG = 0x440
ID_BASES = (ID_FEEDBACK, ID_STATUS, ID_ACK, ID_CURRENT_CONFIG, ID_GAINS)      # what a drive unit sends (parse reads these)
NODE_MIN, NODE_MAX = 1, 63
# ---- management commands
CMD_DISABLE, CMD_CLEAR_FAULT, CMD_SET_MODE, CMD_SET_CMD_TIMEOUT, CMD_GET_STATUS, CMD_GET_FEEDBACK = 0x02, 0x04, 0x06, 0x0B, 0x10, 0x11
CMD_SET_GAINS = 0x20
CMD_GET_DEVICE_INFO, CMD_GET_CURRENT_CONFIG = 0x09, 0x22
BOARDS = {1: 'YH_JM', 2: 'YH_JM2', 3: 'YH_ESC_G4'}
CAP_CURRENT, CAP_CURRENT_LOOP, CAP_CONTROL_EXT = 0x02, 0x08, 0x10     # capability bits of GET_DEVICE_INFO
#: what this link needs of a drive unit: the command lease is firmware 1.8 ("Real-time command lease (firmware 1.8)"),
#: DISABLE / GET_FEEDBACK are the motion extension (bit4), amperes and the inner-loop state the current protocol (bit3)
FIRMWARE_MIN = (1, 8)
CAP_NEEDED = CAP_CURRENT_LOOP | CAP_CONTROL_EXT
ACK_TIMEOUT_S, ACK_RETRIES = 0.020, 2      # the specification's recommendation: wait 20 ms, retry at most twice
TORQUE_EXP_MAX = 3                         # the specification: reported as 0..3
STOP_SLOW_RAD_S, STOP_SLOW_S, STOP_GIVE_UP_S = 0.2, 0.1, 1.0   # lease expiry, stage 2: when the bridge opens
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
        raise ValueError('node id %r: a drive unit\'s id is a whole number from %d to %d' % (node, NODE_MIN, NODE_MAX))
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
    """The drive unit's OWN outer-loop gains, in the wire's units: velocity kp in pu per rad/s and ki in pu per rad;
    position kp in 1/s, ki in 1/s^2, kd dimensionless (pu = the drive unit's per-unit torque command)."""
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
    """The lease the specification asks for at a send period: 8 periods, in whole ms, within what the drive unit takes."""
    ms = int(math.ceil(LEASE_PERIODS * send_period_s * 1000.0 - 1e-9))
    if ms > LEASE_MS_MAX:
        raise ValueError('a send period of %r s needs a lease of %d ms; the drive unit takes at most %d (send at 8 Hz or faster)'
                         % (send_period_s, ms, LEASE_MS_MAX))
    return max(ms, LEASE_MS_MIN)


def parse(frame, torque_exp=None):
    """A frame FROM a drive unit -> what it says, in SI units; None for an id this file does not carry.
    torque_exp: the drive unit's decimal exponent for torque fields (its current-configuration page 2, byte 7); without
    it the torque of a feedback frame is not read (None), never assumed."""
    can_id, data = frame
    base, node = can_id & ~0x3F, can_id & 0x3F
    if base not in ID_BASES:
        return None                         # another protocol's frame on the same bus, whatever its length
    if len(data) != 8:
        raise ValueError('a frame of this protocol has 8 data bytes (got %d)' % len(data))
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
        m = dict(kind='ack', node=node, command=cmd, seq=seq, result=RESULTS.get(res, 'unknown-%d' % res),
                 state=STATES.get(state, 'unknown-%d' % state), fault_code=fault)
        if cmd == CMD_GET_DEVICE_INFO and res == 0:        # bytes 4..7 are then not a fault code
            m.update(fault_code=None, board=BOARDS.get(data[4], 'unknown-%d' % data[4]), capability=data[5],
                     firmware=(data[6], data[7]))
        return m
    if base == ID_CURRENT_CONFIG:
        m = dict(kind='config', node=node, page=data[0], seq=data[1], raw=struct.unpack('<HHH', data[2:]))
        if data[0] == 2:
            m.update(torque_constant=m['raw'][0] / 1000.0, gear_ratio=m['raw'][1] / 100.0, direct_iq=bool(data[6] & 1),
                     torque_exp=data[7])
        return m
    if base == ID_GAINS:
        mode, seq, kp, ki, kd = struct.unpack('<BBHHH', data)
        name = {v_: k for k, v_ in MODES.items()}.get(mode)
        lsb = GAIN_LSB.get(name)
        return dict(kind='gains', node=node, mode=name, seq=seq, raw=(kp, ki, kd),
                    gains=None if lsb is None else tuple(None if l_ is None else r * l_ for r, l_ in zip((kp, ki, kd), lsb)))
    return None


def broadcast_disable():
    """Every drive unit on the bus opens its bridge; none answers (the specification: node id 0, DISABLE only)."""
    return (ID_MGMT, bytes([CMD_DISABLE]) + bytes(7))


def status_frame(node, state, fault_code, bus_voltage, mode, inner_current=True, warnings=0):
    """What a drive unit sends as its status (used by SimDriveUnit)."""
    st = {v: k for k, v in STATES.items()}[state]
    return (ID_STATUS + _node(node), struct.pack('<BHHHB', st, fault_code, _count('bus voltage', bus_voltage, VBUS_LSB, 0, 65535),
                                                 0, (warnings & 0x1F) | (MODES[mode] << 5) | (0x80 if inner_current else 0)))


class DriveUnitLink:
    """The gateway's side of one drive unit in position mode: commands arrive as ControlLoopState commands, are answered
    by number as on any board, and leave as frames; the drive unit's frames become the loop's report.

      tick()         -> frames for this send period
      receive(frame) a frame from the bus
      command(cmd)   a ControlLoopState command (setpoint in rad of the output shaft, enable)
      clear_fault()  an operator's act: ask the drive unit to clear its latched fault
      report()       the ControlLoopState, as the loop's report

    START. The link drives nothing until the drive unit has said what it is. In order, one request at a time, each
    waited for (20 ms, two retries, the specification's recommendation):
      device info     firmware at least 1.8 (the command lease) and the capabilities this link uses, else the
                      drive unit is refused (`phase` 'unsupported', `lost` says why)
      configuration   page 2: the torque exponent of its feedback, its torque constant and gear ratio
      position mode, the command lease for this send period (8 periods), its status
    Until then a command is answered rejected-busy.

    RUNNING. Every period: the target while enabled (which renews the drive unit's lease), one DISABLE (waited for) when
    enable goes off, otherwise a request for feedback, so the position stays known. Every `status_every` periods a
    status request: the drive unit sends its status unasked only when a NEW fault or warning appears.

    LOSS. No answer to a request after its retries, or no feedback for 8 send periods (the lease), and the drive unit is
    POSITION UNKNOWN. While the drive unit's status carries the warning 'absolute-position-unknown' the link holds
    the loop off (one DISABLE if it was on) and answers commands rejected-busy; it takes commands again by itself
    when the warning is gone.
    'offline': the loop's status is fault, enable goes off, commands are answered rejected-busy, and the link only
    asks for feedback. The drive unit keeps mode and lease in RAM only, so when it answers again the link starts over
    from device info. `events` keeps what happened: (send period, 'start' | 'ready' | 'offline' | 'unsupported', why). A drive unit fault (its status frame) likewise turns the loop to fault until clear_fault() and the
    drive unit reports no fault."""

    def __init__(self, loop_name, node, send_period_s, max_velocity_rad_s, setpoint_limits, boot_session, design='',
                 design_rev=0, status_every=LEASE_PERIODS):
        if setpoint_limits is None or len(setpoint_limits) != 2 or None in tuple(setpoint_limits) \
                or not setpoint_limits[0] < setpoint_limits[1]:
            raise ValueError('state the setpoint limits (lo, hi) in rad of the output shaft: the drive unit\'s travel')
        if isinstance(status_every, bool) or not isinstance(status_every, int) or status_every < 1:
            raise ValueError('status_every %r: a whole number of send periods' % (status_every,))
        self.node, self.period, self.vmax, self.limits = _node(node), float(send_period_s), max_velocity_rad_s, tuple(setpoint_limits)
        position_command(self.node, 0.0, max_velocity_rad_s)            # refuses a speed limit that does not fit
        self.lease_ms, self.status_every = lease_for(self.period), status_every
        self._ack_ticks = max(1, int(math.ceil(ACK_TIMEOUT_S / self.period - 1e-9)))
        self.state = ST.new_state(loop_name, design, design_rev, boot_session)
        self.acks, self._seq, self._ticks, self.starts, self.events = [], 0, 0, 0, []
        self.torque_exp = self.torque_constant = self.gear_ratio = self.firmware = self.board = self.capability = None
        self.held = ''                     # words while the link takes no commands (hold / release); survives a restart
        self.disable_acked = True          # False from a DISABLE being sent until the drive unit has answered it ok; a link
                                           # that starts again meanwhile asks it again once it is ready (see tick)
        self._begin()

    # ---- the order of things
    def _begin(self):
        self.phase, self.lost, self.fault, self.faults, self.warnings = 'info', '', False, [], []
        self.unit_state = self.bus_voltage = self.temperature = None
        self._queue, self._was_enabled, self._silent = [], False, 0
        if self.starts:
            # the drive unit is started again (it answered after being offline, or it restarted): for whoever reads the
            # reports this is ANOTHER board start. What was answered before is not known to hold any more: the number
            # of the start moves on and the last answer is forgotten, so a command confirmed before is "not known, send
            # again" and the same command number sent again is taken, not swallowed as a repeat.
            self.state = dict(self.state, boot_session=self.state['boot_session'] + 1, last_command_id=0,
                              last_command_result='', enable=False)
        self.starts += 1
        self.events.append((self._ticks, 'start', ''))
        self._ask(CMD_GET_DEVICE_INFO, bytes([0]))

    def _next(self):
        self._seq = self._seq % 255 + 1
        return self._seq

    def _ask(self, cmd, params=b'', expect='ack'):
        seq = self._next()
        self._queue.append(dict(frame=management(self.node, cmd, seq, params), cmd=cmd, seq=seq, expect=expect,
                                left=ACK_RETRIES, wait=None))

    def _stop(self, phase, why):
        self.phase, self.lost, self._queue, self._was_enabled, self._silent = phase, why, [], False, 0
        self.events.append((self._ticks, phase, why))
        self.state = dict(self.state, enable=False)

    def _status(self):
        s = self.state
        if self.fault or self.phase in ('offline', 'unsupported'):
            return 'fault'
        return 'idle' if not s['enable'] else 'saturated' if s['saturated'] else 'active'

    @property
    def position_unknown(self):
        """The drive unit says it does not know where its output shaft is (its warning bit 4): a position loop on it
        would move toward a setpoint from an unknown place, so the link does not hold it enabled."""
        return 'absolute-position-unknown' in self.warnings

    @property
    def busy(self):
        return self.fault or self.phase != 'ready' or self.position_unknown or bool(self.held)

    def hold(self, why, keep_enabled=False):
        """Take no commands until release(), saying why (a joint whose drive unit is connected to another joint, a
        change of joint under way). keep_enabled: the loop goes on holding its setpoint; otherwise it is switched
        off (one DISABLE on the bus)."""
        self.held = str(why) or 'held'
        if not keep_enabled and self.state['enable']:
            self.state = dict(self.state, enable=False)          # _was_enabled stays: the next period sends DISABLE
        self.state['status'] = self._status()

    def release(self):
        self.held = ''

    # ---- the loop's side
    def command(self, cmd):
        self.state = ST.apply_command(self.state, cmd, self.limits, busy=self.busy)
        self.state['status'] = self._status()
        return self.state

    def clear_fault(self):
        if self.phase == 'ready' and not any(q['cmd'] == CMD_CLEAR_FAULT for q in self._queue):
            self._ask(CMD_CLEAR_FAULT)
            self._ask(CMD_GET_STATUS, expect='status')

    def report(self):
        self.state = dict(self.state, seq=(self.state['seq'] + 1) % 65536, status=self._status())
        return dict(self.state)

    # ---- the bus's side
    def tick(self):
        out = []
        self._ticks += 1
        if self.phase == 'unsupported':
            return out
        if self.phase == 'offline':
            return [management(self.node, CMD_GET_FEEDBACK, self._next())]
        if self._queue:
            q = self._queue[0]
            if q['wait'] is None:
                q['wait'] = self._ack_ticks
                out.append(q['frame'])
            else:
                q['wait'] -= 1
                if q['wait'] <= 0:
                    if q['left'] <= 0:
                        self._stop('offline', 'no answer to request 0x%02X after %d tries of %g ms'
                                   % (q['cmd'], ACK_RETRIES + 1, ACK_TIMEOUT_S * 1e3))
                        return [management(self.node, CMD_GET_FEEDBACK, self._next())]
                    q['left'] -= 1
                    q['wait'] = self._ack_ticks
                    out.append(q['frame'])                      # the same sequence number: a repeat, not a new request
        if self.phase != 'ready':
            return out
        self._silent += 1
        if self._silent > LEASE_PERIODS:
            self._stop('offline', 'no feedback for %d send periods' % LEASE_PERIODS)
            return [management(self.node, CMD_GET_FEEDBACK, self._next())]
        if self._ticks % self.status_every == 0 and not self._queue:
            self._ask(CMD_GET_STATUS, expect='status')
            self._queue[-1]['wait'] = self._ack_ticks
            out.append(self._queue[-1]['frame'])
        s = self.state
        if s['enable'] and not self.fault:
            self._was_enabled = True
            out.append(position_command(self.node, s['setpoint'], self.vmax))
        else:
            if self._was_enabled or (not self.disable_acked and self.phase == 'ready' and not any(q['cmd'] == CMD_DISABLE for q in self._queue)):
                self._was_enabled = False
                self.disable_acked = False          # until the drive unit has answered it (see _answered)
                self._ask(CMD_DISABLE)
            out.append(management(self.node, CMD_GET_FEEDBACK, self._next()))
        return out

    def _answered(self, q, m):
        cmd = q['cmd']
        if cmd == CMD_DISABLE and m.get('result') == 'ok':
            self.disable_acked = True
        if q['expect'] == 'ack' and m['result'] != 'ok' and cmd not in (CMD_DISABLE, CMD_CLEAR_FAULT):
            return self._stop('unsupported', 'the drive unit answered %s to request 0x%02X' % (m['result'], cmd))
        if cmd == CMD_GET_DEVICE_INFO:
            self.board, self.capability, self.firmware = m['board'], m['capability'], m['firmware']
            if m['firmware'] < FIRMWARE_MIN:
                return self._stop('unsupported', 'firmware %d.%d: the command lease this link relies on is firmware %d.%d'
                                  % (m['firmware'] + FIRMWARE_MIN))
            if m['capability'] & CAP_NEEDED != CAP_NEEDED:
                return self._stop('unsupported', 'capability byte 0x%02X lacks the current protocol (bit 3) or the '
                                                 'motion extension (bit 4)' % m['capability'])
            self.phase = 'config'
            self._ask(CMD_GET_CURRENT_CONFIG, bytes([2]), expect='config')
        elif cmd == CMD_GET_CURRENT_CONFIG:
            if m.get('page') != 2 or not 0 <= m['torque_exp'] <= TORQUE_EXP_MAX:
                return self._stop('unsupported', 'configuration page 2 was not answered with a torque exponent 0..%d (%r)'
                                  % (TORQUE_EXP_MAX, m))
            self.torque_exp, self.torque_constant, self.gear_ratio = m['torque_exp'], m['torque_constant'], m['gear_ratio']
            self.phase = 'mode'
            self._ask(CMD_SET_MODE, bytes([MODES['position']]))
        elif cmd == CMD_SET_MODE:
            self.phase = 'lease'
            self._ask(CMD_SET_CMD_TIMEOUT, struct.pack('<H', self.lease_ms))
        elif cmd == CMD_SET_CMD_TIMEOUT:
            self.phase = 'status'
            self._ask(CMD_GET_STATUS, expect='status')
        elif cmd == CMD_GET_STATUS and self.phase == 'status':
            if m['mode'] != 'position':
                return self._stop('unsupported', 'the drive unit reports mode %r after being set to position' % (m['mode'],))
            self.phase, self._silent = 'ready', 0
            self.events.append((self._ticks, 'ready', ''))

    def receive(self, frame):
        m = parse(frame, self.torque_exp)
        if m is None or m['node'] != self.node:
            return None
        if self.phase == 'offline':                              # it answers again: it may have restarted
            self._begin()
            self.state['status'] = self._status()
            return m
        if self.phase == 'unsupported':
            return m
        s = dict(self.state)
        if m['kind'] == 'feedback':
            self._silent = 0
            s.update(measurement=m['position'], error=s['setpoint'] - m['position'],
                     output=0.0 if m['torque'] is None else m['torque'])
        elif m['kind'] == 'status':
            self.unit_state, self.faults, self.warnings = m['state'], m['faults'], m['warnings']
            self.bus_voltage, self.temperature = m['bus_voltage'], m['temperature']
            self.fault = bool(m['fault_code']) or m['state'] == 'fault'
            s['saturated'] = 'current-limit' in m['warnings']
            if self.phase == 'ready' and m.get('mode') != 'position':
                # a drive unit that restarted while its loop was off still answers feedback, so nothing went silent; but it is
                # no longer in the mode this link set, and would drop every position command. Its status says so: start over
                # (another board start for whoever reads the reports).
                self.events.append((self._ticks, 'restarted', 'the drive unit reports mode %r while ready' % (m.get('mode'),)))
                self._begin()
                self.state['status'] = self._status()
                return m
            if self.fault:
                s['enable'] = False
                self._was_enabled = False
            elif self.position_unknown:
                s['enable'] = False                               # _was_enabled stays: the next period sends DISABLE
        elif m['kind'] == 'ack':
            self.acks.append(m)
        self.state = s
        q = self._queue[0] if self._queue else None
        if q and q['wait'] is not None and m['kind'] == q['expect'] and (
                m['kind'] == 'status' or (m['seq'] == q['seq'] and m.get('command', q['cmd']) == q['cmd'])):
            self._queue.pop(0)
            self._answered(q, m)
        elif q and q['wait'] is not None and m['kind'] == 'ack' and q['expect'] != 'ack' and m['seq'] == q['seq'] \
                and m['command'] == q['cmd']:                    # refused where an answer frame was expected
            self._stop('unsupported', 'the drive unit answered %s to request 0x%02X' % (m['result'], q['cmd']))
        self.state['status'] = self._status()
        return m

    def facts(self):
        """What the link knows of its drive unit, for a person: all of it READ from the drive unit but the send period."""
        return dict(node=self.node, phase=self.phase, lost=self.lost, board=self.board, firmware=self.firmware,
                    capability=self.capability, torque_exp=self.torque_exp, torque_constant_nm_per_a=self.torque_constant,
                    gear_ratio=self.gear_ratio, send_period_s=self.period, lease_ms=self.lease_ms, unit_state=self.unit_state,
                    faults=list(self.faults), warnings=list(self.warnings), position_unknown=self.position_unknown, held=self.held, bus_voltage=self.bus_voltage, starts=self.starts,
                    events=[list(e) for e in self.events[-8:]])


class SimDriveUnit:
    """A drive unit on the bus, for the twin: it answers the frames above the way the specification says, and moves as a
    control-space design run against a control-plant says. design: the specs of the drive unit's position cascade; control-plant: a
    (step, read) pair; setpoint / measurement: the design's nodes; measurements: {node: control-plant output} for the rest;
    actuator: its output; torque_of: (node, N m at the output per unit of that node) for the feedback's torque field.
    What a real drive unit reports of itself is STATED here, none defaulted: bus_voltage, torque_exp, torque_constant,
    gear_ratio (its configuration page 2), stop_decel_rad_s2 (its deceleration at lease expiry, output shaft; 0 = a
    pure damped stop), board, firmware, capability (its device info).

    When the command lease runs out it does what the specification's two stages say: it latches command-timeout and
    says so, drops every later target, brings its reference speed from the measured speed down to 0 at stop_decel,
    and opens its bridge once the speed has stayed under 0.2 rad/s for 100 ms, or 1 s after the reference stopped.

    Simplified, and said here: the stop follows the ramp with the design's own position loop (the real drive unit uses a
    damping term) and the braking current is not held to half the rated current; the speed limit of a position
    command is kept but not applied (the design's own velocity limit is what holds); with the bridge open the drive
    is 0 V, not an open circuit; clear-fault is taken at once (the real drive unit asks for the current to have fallen);
    configuration pages 0 and 1 are not carried (answered invalid-command)."""

    def __init__(self, node, design, control_plant, setpoint, measurement, actuator, measurements, torque_of, bus_voltage,
                 torque_exp, torque_constant, gear_ratio, stop_decel_rad_s2, board, firmware, capability):
        from controlspace.custom import control_sim as CS
        self.node, self.ctl, (self.step, self.read) = _node(node), CS.Controller(design), control_plant
        self.position_unknown = False      # set True: the unit reports it does not know its absolute position
        # a torque from OUTSIDE at the output shaft, N m (a hand moving the arm, a test's applied force); it needs the
        # inertia at the output shaft, which whoever builds the unit sets from the control-plant's own numbers
        self.outside_torque_nm, self.inertia_at_output_kg_m2 = 0.0, None
        self.sp, self.y, self.act, self.more, self.torque_of = setpoint, measurement, actuator, dict(measurements or {}), torque_of
        if isinstance(torque_exp, bool) or not isinstance(torque_exp, int) or not 0 <= torque_exp <= TORQUE_EXP_MAX:
            raise ValueError('torque_exp %r: a drive unit reports 0..%d' % (torque_exp, TORQUE_EXP_MAX))
        if stop_decel_rad_s2 is None or stop_decel_rad_s2 < 0:
            raise ValueError('state stop_decel_rad_s2, the drive unit\'s deceleration at lease expiry (0 = a damped stop)')
        if board not in BOARDS or len(tuple(firmware)) != 2:
            raise ValueError('state the board (%s) and the firmware (major, minor) the drive unit reports'
                             % ', '.join('%d %s' % kv for kv in sorted(BOARDS.items())))
        self.vbus, self.exp, self.decel = bus_voltage, torque_exp, float(stop_decel_rad_s2)
        self.board, self.firmware, self.capability = board, tuple(firmware), capability
        self.kt_raw = _count('torque constant', torque_constant, 0.001, 0, 65535)
        self.gear_raw = _count('gear ratio', gear_ratio, 0.01, 0, 65535)
        self.mode, self.fault, self.bridge, self.target, self.vmax, self.stopping = 'motion', 0, False, None, None, None
        self.lease_s, self.since, self.time, self.out = LEASE_MS_DEFAULT / 1000.0, 0.0, 0.0, []

    def _status(self):
        return status_frame(self.node, 'fault' if self.fault else 'running', self.fault, self.vbus, self.mode,
                            warnings=0x10 if self.position_unknown else 0)

    def _feedback(self):
        outs = self.read.outputs()
        tq = 0.0
        if self.bridge and self.torque_of[0] in self.ctl.values:
            tq = self.ctl.values[self.torque_of[0]] * self.torque_of[1]
        lim = 32767 * TORQUE_LSB * 10.0 ** self.exp
        return (ID_FEEDBACK + self.node, struct.pack('<ihh', _count('position', self.read(), POS_LSB, -2 ** 31, 2 ** 31 - 1),
                                                     _count('velocity', max(-3276.7, min(3276.7, outs['velocity'])), VEL_LSB, -32768, 32767),
                                                     _count('torque', max(-lim, min(lim, tq)), TORQUE_LSB * 10.0 ** self.exp, -32768, 32767)))

    def _ack(self, cmd, seq, result, tail=None):
        res = {v: k for k, v in RESULTS.items()}[result]
        return (ID_ACK + self.node, struct.pack('<BBBB', cmd, seq, res, 3 if self.fault else 2)
                + (bytes(tail) if tail is not None else struct.pack('<HBB', self.fault, 0, 0)))

    def _off(self):
        self.bridge, self.target, self.stopping = False, None, None
        self.ctl.reset()

    def send(self, frame):
        """A frame from the host -> the frames the drive unit answers with."""
        can_id, data = frame
        base, node = can_id & ~0x3F, can_id & 0x3F
        if can_id == ID_MGMT:                                      # the broadcast: DISABLE only, never answered
            if data[0] == CMD_DISABLE and not any(data[1:]):
                self._off()
            return []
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
        if cmd == CMD_GET_DEVICE_INFO:
            if data[2] == 0:
                return [self._ack(cmd, seq, 'ok', [self.board, self.capability, self.firmware[0], self.firmware[1]])]
            if data[2] == 1:
                return [self._ack(cmd, seq, 'ok', [0, 0, 0, 0])]   # extended capabilities: none (no group sync)
            return [self._ack(cmd, seq, 'out-of-range')]
        if cmd == CMD_GET_CURRENT_CONFIG:
            if data[2] != 2:
                return [self._ack(cmd, seq, 'invalid-command')]    # pages 0 and 1 are not carried by this twin
            return [(ID_CURRENT_CONFIG + self.node, struct.pack('<BBHHBB', 2, seq, self.kt_raw, self.gear_raw, 0, self.exp))]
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

    def restart(self):
        """A power cycle: mode, lease and fault are RAM only."""
        self._off()
        self.mode, self.fault, self.lease_s, self.since = 'motion', 0, LEASE_MS_DEFAULT / 1000.0, 0.0

    def advance(self, seconds):
        """Let time pass. -> frames the drive unit sends on its own (a status frame when a new fault appears)."""
        sent, dt = [], self.ctl.dt
        for _ in range(int(round(seconds / dt))):
            outs = self.read.outputs()
            st = self.stopping
            if self.bridge and st is None:
                self.since += dt
                if self.since > self.lease_s + 1e-12:              # stage 1: the soft stop
                    self.fault |= FAULT_CMD_TIMEOUT
                    st = self.stopping = dict(v=outs['velocity'] if self.decel > 0 else 0.0, slow=0.0, after=0.0)
                    self.target = self.read()
                    sent.append(self._status())
            if st is not None:
                if st['v']:
                    cut = self.decel * dt
                    st['v'] = 0.0 if abs(st['v']) <= cut else st['v'] - math.copysign(cut, st['v'])
                    self.target += st['v'] * dt
                else:                                              # stage 2: the bridge opens
                    st['after'] += dt
                    st['slow'] = st['slow'] + dt if abs(outs['velocity']) < STOP_SLOW_RAD_S else 0.0
                    if st['slow'] >= STOP_SLOW_S - 1e-12 or st['after'] >= STOP_GIVE_UP_S - 1e-12:
                        self._off()
            u = 0.0
            if self.bridge:
                ins = {self.sp: self.target, self.y: self.read()}
                ins.update({n: outs[o] for n, o in self.more.items()})
                u = self.ctl.step(ins)[self.act]
            if self.outside_torque_nm:
                if self.inertia_at_output_kg_m2 is None or not hasattr(self.step, 'kick'):
                    raise ValueError('this simulated drive unit cannot be pushed from outside: its control-plant states no '
                                     'velocity and inertia (a state-space model of a drive is needed)')
                self.step.kick('velocity', self.outside_torque_nm / self.inertia_at_output_kg_m2 * dt)
            self.step(u, dt)
            self.time += dt
        return sent
