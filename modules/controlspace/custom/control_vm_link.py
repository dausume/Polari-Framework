"""
@module controlspace.custom.control_vm_link

cs-12b: THE LINK of a loop whose controller is a loadable program, both ends.

The bytes are the standing wire frames (grpcbridge wire_ref / board packet_ref) carrying two Polari objects:
ControlLoopState (commands down, reports up) and ControlProgramPart (program parts down, the device's answers up).
Nothing about the format is defined here.

  DeviceModel            the firmware's side, operation for operation: ctl_app.c + ctl_link.h of the C-atom
                         run-control-loop / interpreted (controlspace.custom.control_vm_firmware). What the built C
                         sends is compared with what this sends, byte for byte (host build and simulated chip).
  part_frame / Reader    the host's codec calls: a part as bytes; bytes from a device as reports and answers
  ProgramSender          one program to one loop, ONE PART AT A TIME: the next part goes only when the last was
                         answered by its number; an unanswered part is sent again (the device answers a repeat without
                         applying it twice); a refusal stops the load with the device's own reason
  BoardLoop              the host's handle of such a loop (the peer of a DriveUnitLink for a board that runs this
                         firmware): its latest report, its commands, and load(): what control_gateway.load_design calls

Limits, stated: the device answers ONE part at a time (a sender that sends a second part before the first is answered
can lose the first answer); boot_session is not reported (the firmware keeps nothing across a restart yet), so a
restart shows as a report with no design, not as a new session number.
"""
import struct

from controlspace.custom import control_device as DV
from controlspace.custom import control_fixed as FX
from controlspace.custom import control_state as ST
from controlspace.custom import control_vm as VM
from controlspace.custom import control_vm_firmware as FW

COMMAND_FIELDS = {'command_id', 'setpoint', 'enable', 'name'}
DATA_MAX = 64            # the codec's byte buffer on a device (grpcbridge c_twin C_STR_MAX)


def part_frame(spec, seq, part, device_id=0):
    """One ControlProgramPart as bytes. Its name stays here: the frame's device id addresses the board."""
    from grpcbridge.custom import wire_ref
    vals = {k: v for k, v in part.items() if k != 'name'}
    return wire_ref.frame(VM.PART_MSG_TYPE, device_id, seq, wire_ref.encode(spec, vals, present=list(vals)), version=spec['wire_version'])


class Reader:
    """Bytes from a device -> [('state', {...}) | ('answer', {...})], in the order they arrived."""

    def __init__(self, state_spec=None, part_spec=None, device_id=None):
        self.state_spec, self.part_spec, self.device_id = state_spec or DV.wire_spec(), part_spec or VM.part_spec(), device_id
        self.parser = DV.new_parser()
        self.undecodable = 0

    def feed(self, data):
        from grpcbridge.custom import wire_ref
        out = []
        for mt, dev, _seq, payload, _ver in self.parser.feed(data):
            if self.device_id is not None and dev != self.device_id:
                continue
            spec = self.state_spec if mt == DV.MSG_TYPE else self.part_spec if mt == VM.PART_MSG_TYPE else None
            if spec is None:
                continue
            try:
                _ix, _present, vals = wire_ref.decode(spec, payload)
            except (ValueError, IndexError, struct.error):
                self.undecodable += 1
                continue
            out.append(('state' if mt == DV.MSG_TYPE else 'answer', vals))
        return out


class DeviceModel:
    """ctl_app.c + ctl_link.h in Python. link: control_vm_firmware.link_checked(...). The caller plays the chip:

      rx(bytes)      bytes arrive (the receive handler): into the ring while it has room, else counted lost
      tick()         the tick's handler: one more tick waiting
      poll(code)     one pass of the main loop: the ring's bytes through the link, ONE waiting tick, the bytes that can
                     leave. code: what the converter reads now. -> the bytes that left in this pass
      tx_per_poll    how many bytes the transmitter takes in one pass (None: all of them)"""

    def __init__(self, knobs, caps, sc, link, tx_per_poll=None):
        self.k, self.link, self.tx_per_poll = knobs, link, tx_per_poll
        self.app = FW.AppModel(knobs, caps, sc)
        cd = FW.codec()
        self.state_spec, self.part_spec = cd['state'], cd['part']
        from board.custom.packet_ref import StreamParser
        self.parser = StreamParser(max_payload=cd['rx_payload_max'])
        self.ring, self.rx_lost, self.waiting, self.behind = bytearray(), 0, 0, 0
        self.tx, self.frames, self.count, self.skipped = bytearray(), 0, 0, 0
        self.last_command_id, self.last_result, self.design = 0, '', ''
        self.answer, self.answer_due = None, False

    # ---- the two handlers
    def rx(self, data):
        for b in bytes(data):
            if len(self.ring) >= self.link['rx_ring'] - 1:
                self.rx_lost = min(255, self.rx_lost + 1)
            else:
                self.ring.append(b)

    def tick(self):
        self.waiting += 1

    # ---- the main loop
    def poll(self, code):
        data, self.ring = bytes(self.ring), bytearray()
        for mt, dev, _seq, payload, ver in self.parser.feed(data):
            if dev != self.link['device_id']:
                continue
            if mt == DV.MSG_TYPE:
                self._command(payload, ver)
            elif mt == VM.PART_MSG_TYPE:
                self._part(payload, ver, code)
        if self.waiting:
            self.behind = max(self.behind, self.waiting)
            self.waiting -= 1
            if not self.app.ticks_per_period:
                self._due(self.link['idle_report_ticks'])
            elif self.app.tick_(code):
                self._due(self.link['report_every'])
        if not self.tx and self.answer_due:
            self._frame(VM.PART_MSG_TYPE, self.part_spec, self.answer)
            self.answer_due = False
        n = len(self.tx) if self.tx_per_poll is None else min(len(self.tx), self.tx_per_poll)
        out = bytes(self.tx[:n])
        del self.tx[:n]
        return out

    def _due(self, every):
        self.count += 1
        if self.count >= every:
            self.count = 0
            if self.tx:
                self.skipped += 1
            else:
                self._frame(DV.MSG_TYPE, self.state_spec, self.report())

    def _frame(self, msg_type, spec, vals):
        from grpcbridge.custom import wire_ref
        self.frames += 1
        self.tx += wire_ref.frame(msg_type, self.link['device_id'], self.frames, wire_ref.encode(spec, vals, present=list(vals)),
                                  version=spec['wire_version'])

    def status(self):
        a = self.app
        return 'fault' if a.fault else 'idle' if not a.enable else 'saturated' if a.saturated else 'active'

    def report(self):
        """The report as the Polari object's values (floats: the board's 4-byte floats, widened exactly)."""
        a, F = self.app, self.k['frac_bits']
        f = lambda c: FX.f32_value(FX.count_to_f32_bits(c, F))
        vals = dict(name=self.link['loop_name'], seq=self.frames + 1, enable=bool(a.enable), last_command_id=self.last_command_id,
                    last_command_result=self.last_result, status=self.status())
        if a.load.machine is not None:
            vals.update(design=self.design, design_rev=struct.unpack_from('<H', a.load.active, 16)[0], setpoint=f(a.setpoint),
                        measurement=f(a.measurement), output=f(a.output), error=f(a.error), saturated=bool(a.saturated))
        return vals

    def _decode(self, spec, payload, ver):
        """-> (present, values, command number) or None when the frame carries nothing that can be answered by number."""
        from grpcbridge.custom import wire_ref
        try:
            if ver != spec['wire_version']:
                raise ValueError('another wire version')
            _ix, present, vals = wire_ref.decode(spec, payload)
            if len(vals.get('data') or b'') > DATA_MAX:
                raise ValueError('more data than the device\'s buffer holds')
        except (ValueError, IndexError, struct.error):
            self.last_result = 'rejected-invalid'
            return None
        cid = vals.get('command_id')
        if cid is None or not 1 <= cid <= ST.COMMAND_ID_MAX:
            self.last_result = 'rejected-invalid'
            return None
        return present, vals, cid

    def _command(self, payload, ver):
        got = self._decode(self.state_spec, payload, ver)
        if got is None:
            return
        present, vals, cid = got
        if cid == self.last_command_id:
            return
        self.last_command_id, self.last_result = cid, 'rejected-invalid'
        if set(present) - COMMAND_FIELDS or not ('setpoint' in vals or 'enable' in vals):
            return
        c = None
        if 'setpoint' in vals:
            c = FX.f32_bits_to_count(FX.f32_bits(vals['setpoint']), self.k['frac_bits'])
            if c is None:
                return
        r = self.app.command(setpoint=c, enable=vals.get('enable'))
        self.last_result = ST.ENUMS['last_command_result'][r]

    def _part(self, payload, ver, code):
        got = self._decode(self.part_spec, payload, ver)
        if got is None:
            return
        _present, vals, cid = got
        if cid == self.last_command_id:
            if self.answer is not None and self.answer['command_id'] == cid:
                self.answer_due = True
            return
        self.last_command_id = cid
        a, L = self.app, self.app.load
        a.refusal, L.error = FW.R_NONE, 0
        step, res = vals.get('step'), VM.R_MALFORMED
        if step == 'begin' and 'total' in vals and 0 <= vals['total'] <= 0xFFFFFFFF:
            res = a.begin(vals['total'])
        elif step == 'data' and 'offset' in vals and 'data' in vals and 0 <= vals['offset'] <= 0xFFFFFFFF:
            res = a.data(vals['offset'], vals['data'])
        elif step == 'commit':
            res = a.commit(code)
            if res == VM.R_OK:
                self.design = (vals.get('design') or '').encode()[:FW.codec()['name_max']].decode('utf-8', 'replace')
                self.count = 0
        self.answer = dict(name=self.link['loop_name'], command_id=cid, step=step or '', result=VM.PART_RESULTS[res],
                           reason=VM.reason_label(L.error, a.refusal) if res == VM.R_PROGRAM else VM.PART_REASONS[0],
                           total=L.total, offset=len(L.staging))
        self.answer_due = True
        self.last_result = ('applied' if res in (VM.R_OK, VM.R_REPEAT) else 'rejected-busy' if res == VM.R_BUSY else 'rejected-invalid')


# ---------------------------------------------------------------- the host's side

REASONS = dict(zip(VM.ERROR_LABELS, VM.ERRORS[1:]))
REASONS.update(zip(VM.LOOP_REASONS, FW.REFUSALS[1:]))
RESULT_WORDS = dict(zip(VM.PART_RESULTS, tuple(VM.RESULTS) + ('refused: the part lacks what its step needs',)))


def why(answer):
    """A device's refusal of a part, in words."""
    r = answer.get('result') or 'unknown'
    text = RESULT_WORDS.get(r, 'an answer this host does not know (%r)' % r)
    if r == 'program':
        text += ': ' + REASONS.get(answer.get('reason'), 'reason %r' % answer.get('reason'))
    return text


class ProgramSender:
    """One program to one loop, one part at a time.

      frame()            the bytes to send now (the part awaiting its answer), or b'' when there is nothing to send
      answered(answer)   a ControlProgramPart that came up: if it answers the awaited part, move on or stop
      unanswered()       the wait for an answer ran out: the same part goes again, at most `retries` times
      state              'sending' | 'done' | 'refused' | 'silent';  why: the device's reason, in words"""

    def __init__(self, img, design, design_rev, first_command_id, device_id=0, retries=3, part_bytes=VM.PART_DATA_MAX, spec=None):
        self.parts = VM.parts(bytes(img), '', design, design_rev, first_command_id, part_bytes)
        self.spec, self.device_id, self.retries = spec or VM.part_spec(), device_id, retries
        self.at, self.tries, self.sent, self.state, self.why, self.seq = 0, 0, 0, 'sending', '', 0
        self.last_command_id = self.parts[-1]['command_id']

    def frame(self):
        if self.state != 'sending':
            return b''
        self.seq += 1
        self.sent += 1
        return part_frame(self.spec, self.seq, self.parts[self.at], self.device_id)

    def answered(self, answer):
        if self.state != 'sending' or answer.get('command_id') != self.parts[self.at]['command_id']:
            return self.state
        if answer.get('result') in ('ok', 'repeat'):
            self.at, self.tries = self.at + 1, 0
            if self.at == len(self.parts):
                self.state = 'done'
        else:
            self.state, self.why = 'refused', '%s part: %s' % (self.parts[self.at]['step'], why(answer))
        return self.state

    def unanswered(self):
        if self.state == 'sending':
            self.tries += 1
            if self.tries > self.retries:
                self.state, self.why = 'silent', 'no answer to the %s part numbered %d after %d sendings' % (
                    self.parts[self.at]['step'], self.parts[self.at]['command_id'], self.tries)
        return self.state


class BoardLoop:
    """The host's handle of ONE loop on a board that runs the interpreted firmware.

    exchange(bytes) -> bytes: sends bytes down the board's line and returns what came up since the last call, having let
    one host period pass (a serial port, a twin's socket, a model: the carrier is whoever calls this's).
    frac_bits, caps and tick_hz are the BUILD's (control_vm_firmware.project's knobs and caps): what the board was built
    with, so a program it cannot run is refused here, with the reason, before a byte is sent."""

    def __init__(self, loop_name, device_id, frac_bits, caps, tick_hz, exchange, first_command_id=1, answer_periods=20):
        self.name, self.device_id, self.frac_bits, self.caps, self.tick_hz = loop_name, device_id, frac_bits, VM._caps(caps), tick_hz
        self.exchange, self.answer_periods = exchange, answer_periods
        self.reader = Reader(device_id=device_id)
        self.spec = self.reader.state_spec
        self.next_id, self.seq = first_command_id, 0
        self.state, self.limits, self.answers, self.reports = None, (None, None), [], 0

    def _take(self, data):
        for kind, vals in self.reader.feed(data):
            if kind == 'state':
                self.state, self.reports = vals, self.reports + 1
            else:
                self.answers.append(vals)

    def poll(self, down=b''):
        """One exchange: `down` goes, what came up is read. -> the latest report (None until one came)."""
        self._take(self.exchange(down))
        return self.state

    def _number(self, n=1):
        if self.next_id + n - 1 > ST.COMMAND_ID_MAX:
            self.next_id = 1
        first, self.next_id = self.next_id, self.next_id + n
        return first

    def command(self, setpoint=None, enable=None):
        """Send one command -> its number. Its answer is in a later report (last_command_id, last_command_result)."""
        cmd = {'command_id': self._number()}
        if setpoint is not None:
            lo, hi = self.limits
            if (lo is not None and setpoint < lo) or (hi is not None and setpoint > hi):
                raise ValueError("loop '%s': setpoint %g is outside the travel %g to %g of the design it runs" % (self.name, setpoint, lo, hi))
            cmd['setpoint'] = float(setpoint)
        if enable is not None:
            cmd['enable'] = bool(enable)
        self.seq += 1
        self.poll(DV.command_frame(self.spec, self.seq, cmd, device_id=self.device_id))
        return cmd['command_id']

    def fits(self, design):
        """Can this board run `design` (control_sim.design_specs)? -> (prog, image). Refused with the reason if not: the
        interpreter's own check at the board's capacities, then the loop's (its shape, its period against the tick)."""
        prog = FX.compile_design(design, self.frac_bits)
        img = VM.image(prog, design['revision'] % 65536)
        code, _words = VM.check(img, self.caps)
        if code:
            raise ValueError("design '%s' cannot run on loop '%s': %s" % (design['name'], self.name, VM.ERRORS[code]))
        m = VM.Machine(img, self.caps)
        if m.n_in != 2 or m.n_out != 1 or sorted(m.input_kinds) != ['measurement', 'setpoint']:
            raise ValueError("design '%s' cannot run on loop '%s': %s" % (design['name'], self.name, FW.REFUSALS[FW.R_SHAPE]))
        if (m.head['period_us'] * self.tick_hz) % 1000000 or not m.head['period_us']:
            raise ValueError("design '%s' cannot run on loop '%s': %s (period %g s, tick %d Hz)"
                             % (design['name'], self.name, FW.REFUSALS[FW.R_PERIOD], prog['period_s'], self.tick_hz))
        return prog, img

    def load(self, design):
        """Put `design` on the board. The loop must be off (the device refuses otherwise; refused here first when its last
        report says it is on). -> dict(parts, sent, bytes). Raises ValueError with the device's reason."""
        _prog, img = self.fits(design)
        if self.state is not None and self.state.get('enable'):
            raise ValueError("loop '%s' is on: a program is changed with the loop off" % self.name)
        n_parts = 2 + -(-len(img) // VM.PART_DATA_MAX)
        ps = ProgramSender(img, design['name'], design['revision'] % 65536, self._number(n_parts), self.device_id)
        while ps.state == 'sending':
            at, waited = ps.at, 0
            self.answers = []
            self.poll(ps.frame())
            while True:
                for a in self.answers:
                    ps.answered(a)
                self.answers = []
                if ps.state != 'sending' or ps.at != at:
                    break
                if waited >= self.answer_periods:
                    ps.unanswered()
                    break
                waited += 1
                self.poll()
        if ps.state != 'done':
            raise ValueError("loop '%s' did not take design '%s': %s" % (self.name, design['name'], ps.why))
        self.limits = ST.setpoint_limits(design)
        return dict(parts=len(ps.parts), sent=ps.sent, bytes=len(img))
