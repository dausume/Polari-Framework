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

cs-12c, THE KEPT LIBRARY: a board keeps several programs in storage that survives a restart, in numbered slots.
BoardLoop.keep() sends a program to a slot (the board checks it, writes only the bytes that differ, reads them back);
.kept() asks what a slot holds; .select() runs it; .run_kept() does what is needed and no more. Selecting writes
nothing on the board.

cs-12d, THE CORE CONTROLLER: a board's firmware has one controller compiled in. BoardLoop.use_core() puts the loop on
it (holding where it stands), .use_program() back on the program, and .swap() changes the program WITH THE LOOP ON:
onto the core, the new program loaded or selected, back onto the program.

Limits, stated: the device answers ONE part at a time (a sender that sends a second part before the first is answered
can lose the first answer); boot_session is not reported, so a restart shows as a report with no design, not as a new
session number; nothing is selected at restart (the host asks what the slots hold and selects).
"""
import struct

from controlspace.custom import control_device as DV
from controlspace.custom import control_fixed as FX
from controlspace.custom import control_state as ST
from controlspace.custom import control_vm as VM
from controlspace.custom import control_vm_firmware as FW

COMMAND_FIELDS = {'command_id', 'setpoint', 'enable', 'name', 'output'}       # output (cs-22): the load to start carrying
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

    def __init__(self, knobs, caps, sc, link, tx_per_poll=None, store=None, mem=None, write_polls=0, held=False, core=None, code=0, encoder=None):
        """core: control_vm_firmware.core_checked(...) (project()['core']). code: what the converter reads at restart."""
        self.k, self.link, self.tx_per_poll = knobs, link, tx_per_poll
        if core is None:
            raise ValueError('state the core controller the firmware was built with (project()[\'core\'])')
        self.app = FW.AppModel(knobs, caps, sc, core, code, encoder)
        self.store = FW.StoreModel(FW.store_checked(store, caps), mem, write_polls, held)
        cd = FW.codec(link['name_max'])
        self.state_spec, self.part_spec = cd['state'], cd['part']
        from board.custom.packet_ref import StreamParser
        self.parser = StreamParser(max_payload=cd['rx_payload_max'])
        self.ring, self.rx_lost, self.waiting, self.behind = bytearray(), 0, 0, 0
        self.tx, self.frames, self.count, self.skipped = bytearray(), 0, 0, 0
        self.last_command_id, self.last_result, self.design = 0, '', ''
        self.answer, self.answer_due, self.ask = None, False, None
        self.quiet, self.silenced = 0, 0             # cs-19: periods on since a frame for this board was heard; times turned off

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
            self.quiet = 0                              # the host is there
            if mt == DV.MSG_TYPE:
                self._command(payload, ver, code)
            elif mt == VM.PART_MSG_TYPE:
                self._part(payload, ver, code)
        if self.waiting:
            self.behind = max(self.behind, self.waiting)
            self.waiting -= 1
            if not self.app.ticks_per_period:
                self._due(self.link['idle_report_ticks'])
            elif self.app.tick_(code):
                limit = self.link['host_silence_periods']
                if limit != FW.NEVER:                   # cs-19, as ctl_link_period: on, and nobody there: off
                    if not self.app.enable:
                        self.quiet = 0
                    else:
                        self.quiet += 1
                        if self.quiet >= limit:
                            self.quiet, self.app.enable, self.silenced = 0, False, min(0xFFFFFFFF, self.silenced + 1)
                self._due(self.link['report_every'])
        S = self.store
        S.poll(self.app)
        if S.ended and not self.answer_due:                # a store has ended: its answer, by the keep's number
            S.ended = False
            self.answer = self._ans(S.id, 'keep', S.result, VM.PART_REASONS[0], S.n, S.put, S.slot)
            self.answer_due = True
        if not self.tx and self.answer_due:
            self._frame(VM.PART_MSG_TYPE, self.part_spec, self.answer)
            self.answer_due = False
        elif not self.tx and self.ask is not None:          # the question that was waiting: what its slot holds now
            (cid, slot), self.ask = self.ask, None
            res, ln, name, rev = S.ask(self.app, slot)
            self.last_command_id = cid
            self.answer = self._ans(cid, 'slot', res, VM.PART_REASONS[0], ln, 0, slot, name if res == VM.R_OK else None, rev)
            self.last_result = self._result(res)
            self._frame(VM.PART_MSG_TYPE, self.part_spec, self.answer)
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
        if a.source != FW.SRC_NONE:
            on_core = a.source == FW.SRC_CORE
            vals.update(design=a.core['name'] if on_core else self.design,
                        design_rev=a.core['rev'] if on_core else struct.unpack_from('<H', a.load.active, 16)[0], setpoint=f(a.setpoint),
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

    def _command(self, payload, ver, code):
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
        ld = None
        if 'output' in vals:
            ld = FX.f32_bits_to_count(FX.f32_bits(vals['output']), self.k['frac_bits'])
            if ld is None:
                return
        r = self.app.command(setpoint=c, enable=vals.get('enable'), load=ld, code=code)
        self.last_result = ST.ENUMS['last_command_result'][r]

    def _ans(self, cid, step, res, reason, total, offset, slot=None, design=None, rev=None):
        ans = dict(name=self.link['loop_name'], command_id=cid, step=step or '', result=VM.PART_RESULTS[res], reason=reason,
                   total=total, offset=offset)
        if slot is not None and 0 <= slot <= 255:
            ans['slot'] = slot
        if design is not None:
            ans.update(design=design, design_rev=rev)
        return ans

    @staticmethod
    def _result(res):
        return ('applied' if res in (VM.R_OK, VM.R_REPEAT, VM.R_STORING) else 'rejected-busy' if res in (VM.R_BUSY, VM.R_STORE_BUSY, VM.R_FAULTED)
                else 'rejected-invalid')

    def _part(self, payload, ver, code):
        got = self._decode(self.part_spec, payload, ver)
        if got is None:
            return
        _present, vals, cid = got
        a, L, S = self.app, self.app.load, self.store
        step, slot = vals.get('step'), vals.get('slot')
        if step == 'slot':                                  # a question: answered afresh each time, when the line is free
            self.ask = (cid, slot if slot is not None and 0 <= slot <= 255 else None)
            return
        if cid == self.last_command_id:
            if self.answer is not None and self.answer['command_id'] == cid:
                if S.phase and self.answer['result'] == 'storing':
                    self.answer['offset'] = S.put
                self.answer_due = True
            return
        self.last_command_id = cid
        a.refusal, L.error = FW.R_NONE, 0
        res, kept = VM.R_MALFORMED, False
        name = (vals.get('design') or '').encode()[:self.link['name_max']].decode('utf-8', 'replace')
        name = name.split('\x00')[0]                # the board holds names as C strings: one ends at its first NUL byte
        if step == 'use-core':                              # never held up by a store
            res = a.use_core(code)
            if res == VM.R_OK:
                self.count = 0
        elif step == 'use-program':
            res = a.use_program(code)
            if res == VM.R_OK:
                self.count = 0
        elif S.phase:
            res = VM.R_STORE_BUSY                           # the arriving program's bytes are the store's source
        elif step == 'keep':
            res = S.keep(a, slot, name, cid)
            if res == VM.R_OK:
                res, kept = VM.R_STORING, True
        elif step == 'select':
            res, kept_name = S.select(a, slot, code)
            if res == VM.R_OK:
                self.design, self.count = kept_name, 0
        elif step == 'begin' and 'total' in vals and 0 <= vals['total'] <= 0xFFFFFFFF:
            res = a.begin(vals['total'])
        elif step == 'data' and 'offset' in vals and 'data' in vals and 0 <= vals['offset'] <= 0xFFFFFFFF:
            res = a.data(vals['offset'], vals['data'])
        elif step == 'commit':
            res = a.commit(code)
            if res == VM.R_OK:
                self.design, self.count = name, 0
        self.answer = self._ans(cid, step, res, VM.reason_label(L.error, a.refusal) if res in (VM.R_PROGRAM, VM.R_DAMAGED) else VM.PART_REASONS[0],
                                S.n if kept else L.total, 0 if kept else len(L.staging), slot if step in ('keep', 'select') else None)
        self.answer_due = True
        self.last_result = self._result(res)


# ---------------------------------------------------------------- the host's side

REASONS = dict(zip(VM.ERROR_LABELS, VM.ERRORS[1:]))
REASONS.update(zip(VM.LOOP_REASONS, FW.REFUSALS[1:]))
RESULT_WORDS = dict(zip(VM.PART_RESULTS, tuple(VM.RESULTS) + ('refused: the part lacks what its step needs',) + VM.STORE_WORDS + VM.SOURCE_WORDS))


def why(answer):
    """A device's refusal of a part, in words."""
    r = answer.get('result') or 'unknown'
    text = RESULT_WORDS.get(r, 'an answer this host does not know (%r)' % r)
    if r == 'program' or (r == 'damaged' and answer.get('reason') not in (None, '', 'none')):
        text += ': ' + REASONS.get(answer.get('reason'), 'reason %r' % answer.get('reason'))
    return text


class ProgramSender:
    """One program to one loop, one part at a time.

      frame()            the bytes to send now (the part awaiting its answer), or b'' when there is nothing to send
      answered(answer)   a ControlProgramPart that came up: if it answers the awaited part, move on or stop
      unanswered()       the wait for an answer ran out: the same part goes again, at most `retries` times
      state              'sending' | 'done' | 'refused' | 'silent';  why: the device's reason, in words
    With `slot` the last part is a keep (cs-12c): the device answers it `storing` while it writes, and the keep is asked
    again (the same part) until it ends; each answer must show more bytes in place than the last, or the wait runs out.
    `parts`: these parts instead of a program's (one question, one select)."""

    def __init__(self, img, design, design_rev, first_command_id, device_id=0, retries=3, part_bytes=VM.PART_DATA_MAX, spec=None,
                 slot=None, parts=None):
        self.parts = list(parts) if parts is not None else VM.parts(bytes(img), '', design, design_rev, first_command_id, part_bytes, slot)
        self.spec, self.device_id, self.retries = spec or VM.part_spec(), device_id, retries
        self.at, self.tries, self.sent, self.state, self.why, self.seq = 0, 0, 0, 'sending', '', 0
        self.put, self.of, self.last = None, 0, None          # a keep's progress; the last answer taken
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
        self.last = answer
        if answer.get('result') == 'storing' and self.parts[self.at]['step'] == 'keep':
            put = answer.get('offset') or 0
            if self.put is None or put > self.put:            # it is getting on: the wait starts again
                self.put, self.tries = put, 0
            self.of = answer.get('total') or 0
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
            if self.tries > self.retries and self.put is not None:
                self.state, self.why = 'silent', 'the keep numbered %d stopped at byte %d of %d: no more in place after %d askings' % (
                    self.parts[self.at]['command_id'], self.put, self.of, self.tries)
            elif self.tries > self.retries:
                self.state, self.why = 'silent', 'no answer to the %s part numbered %d after %d sendings' % (
                    self.parts[self.at]['step'], self.parts[self.at]['command_id'], self.tries)
        return self.state


class BoardLoop:
    """The host's handle of ONE loop on a board that runs the interpreted firmware.

    exchange(bytes) -> bytes: sends bytes down the board's line and returns what came up since the last call, having let
    one host period pass (a serial port, a twin's socket, a model: the carrier is whoever calls this's).
    frac_bits, caps and tick_hz are the BUILD's (control_vm_firmware.project's knobs and caps): what the board was built
    with, so a program it cannot run is refused here, with the reason, before a byte is sent."""

    def __init__(self, loop_name, device_id, frac_bits, caps, tick_hz, exchange, first_command_id=1, answer_periods=20, store=None,
                 core=None, name_max=None):
        self.name, self.device_id, self.frac_bits, self.caps, self.tick_hz = loop_name, device_id, frac_bits, VM._caps(caps), tick_hz
        self.store = FW.store_checked(store, caps) if store is not None else None      # the build's kept library, if stated
        self.name_max = name_max                    # the longest name the board's build holds (its link's name_max), if stated
        self.core, self.on_core = core, False      # the design compiled into the build as its core, if stated; is the loop on it
        self.exchange, self.answer_periods = exchange, answer_periods
        self.reader = Reader(device_id=device_id)
        self.spec = self.reader.state_spec
        self.next_id, self.seq = first_command_id, 0
        self.state, self.limits, self.answers, self.reports = None, (None, None), [], 0
        self.last_frame = None                      # cs-19: the last command's frame, to be repeated while the loop is on

    def _take(self, data):
        for kind, vals in self.reader.feed(data):
            if kind == 'state':
                self.state, self.reports = vals, self.reports + 1
                if self.core is not None and 'design' in vals:
                    self.on_core = vals['design'] == self.core['name']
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

    def command(self, setpoint=None, enable=None, load=None):
        """Send one command -> its number. Its answer is in a later report (last_command_id, last_command_result).
        load (cs-22, with enable=True only): the loop is started from rest carrying just this output, standing where
        the joint is (or at `setpoint` if given)."""
        if load is not None and enable is not True:
            raise ValueError("loop '%s': a load to carry is stated with enable=True (it starts the loop carrying it)" % self.name)
        cmd = {'command_id': self._number()}
        if setpoint is not None:
            lo, hi = self.limits
            if (lo is not None and setpoint < lo) or (hi is not None and setpoint > hi):
                raise ValueError("loop '%s': setpoint %g is outside the travel %g to %g of the design it runs" % (self.name, setpoint, lo, hi))
            cmd['setpoint'] = float(setpoint)
        if enable is not None:
            cmd['enable'] = bool(enable)
        if load is not None:
            cmd['output'] = float(load)
        self.seq += 1
        self.last_frame = DV.command_frame(self.spec, self.seq, cmd, device_id=self.device_id)
        self.poll(self.last_frame)
        return cmd['command_id']

    def still_here(self):
        """cs-19: the last command once more, byte for byte. The board answers a number it has answered and applies
        nothing again; having heard a frame of its own, it does not count its host as silent. This is how a host
        keeps a loop on without changing anything."""
        if self.last_frame is None:
            raise ValueError("loop '%s': no command has been sent yet, so there is none to repeat" % self.name)
        self.poll(self.last_frame)

    def fits(self, design):
        """Can this board run `design` (control_sim.design_specs)? -> (prog, image). Refused with the reason if not: the
        interpreter's own check at the board's capacities, then the loop's (its shape, its period against the tick)."""
        if self.core is not None and design['name'] == self.core['name']:
            raise ValueError("design '%s' has the name of the core compiled into loop '%s': a program needs another" % (design['name'], self.name))
        if '\x00' in design['name'] or not design['name']:
            raise ValueError("a design's name is at least one character and holds no NUL (the board would keep it cut there): %r" % design['name'])
        if self.name_max is not None and len(design['name'].encode()) > self.name_max:
            raise ValueError("design '%s' cannot run on loop '%s': its name (%d bytes) is longer than the board's build holds (%d)"
                             % (design['name'], self.name, len(design['name'].encode()), self.name_max))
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
        self._not_running()
        n_parts = 2 + -(-len(img) // VM.PART_DATA_MAX)
        ps = self._run(ProgramSender(img, design['name'], design['revision'] % 65536, self._number(n_parts), self.device_id))
        if ps.state != 'done':
            raise ValueError("loop '%s' did not take design '%s': %s" % (self.name, design['name'], ps.why))
        if not self.on_core:                            # on the core its travel stays the loop's until use_program
            self.limits = ST.setpoint_limits(design)
        return dict(parts=len(ps.parts), sent=ps.sent, bytes=len(img))

    def _not_running(self):
        """A program is changed only while it is not the one running: the loop off, or on the core."""
        if self.state is not None and self.state.get('enable') and not self.on_core:
            raise ValueError("loop '%s' is on: a program is changed with the loop off%s" % (
                self.name, ', or on its core (use_core, or swap)' if self.core is not None else ''))

    # ---- the core controller (cs-12d)
    def use_core(self):
        """The loop runs the board's compiled core from here, holding where it stands."""
        a = self._one(step='use-core')
        if a.get('result') != 'ok':
            raise ValueError("loop '%s' did not go to its core: %s" % (self.name, why(a)))
        self.on_core = True
        self.limits = ST.setpoint_limits(self.core) if self.core is not None else (None, None)
        return dict(core=self.core['name'] if self.core is not None else None)

    def use_program(self, design):
        """The loop runs its program from here (which must be `design`: its travel becomes the loop's), holding where it stands."""
        a = self._one(step='use-program')
        if a.get('result') != 'ok':
            raise ValueError("loop '%s' did not go to its program: %s" % (self.name, why(a)))
        self.on_core = False
        self.limits = ST.setpoint_limits(design)
        return dict(design=design['name'])

    def swap(self, design, slot=None):
        """Change the program WITH THE LOOP ON: onto the core (holding), `design` loaded (or run from `slot` of the kept
        library), back onto the program. -> what load / run_kept returned, with via_core=True."""
        if self.core is None:
            raise ValueError("loop '%s': state the core compiled into the board (core=...) to change a program with the loop on" % self.name)
        self.fits(design)
        self.use_core()
        done = self.load(design) if slot is None else self.run_kept(design, slot)
        self.use_program(design)
        return dict(done, via_core=True)

    def _run(self, ps):
        """Send a sender's parts, one at a time, each until it is answered or the wait runs out. -> the sender."""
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
        return ps

    # ---- the kept library (cs-12c)
    def _slot(self, slot):
        if self.store is None:
            raise ValueError("loop '%s': state the board's kept storage (store=...) to use its slots" % self.name)
        if not isinstance(slot, int) or isinstance(slot, bool) or not 0 <= slot < self.store['slots']:
            raise ValueError("loop '%s' has slots 0 to %d; got %r" % (self.name, self.store['slots'] - 1, slot))

    def _one(self, **part):
        ps = self._run(ProgramSender(None, '', 0, 0, self.device_id, parts=[dict(part, command_id=self._number())]))
        if ps.state == 'silent':
            raise ValueError("loop '%s': %s" % (self.name, ps.why))
        return ps.last

    def kept(self, slot):
        """What the board says `slot` holds -> dict(slot, state 'kept' | 'empty' | 'damaged', design, design_rev, bytes)."""
        self._slot(slot)
        a = self._one(step='slot', slot=slot)
        r = a.get('result')
        if r not in ('ok', 'empty', 'damaged'):
            raise ValueError("loop '%s' did not say what slot %d holds: %s" % (self.name, slot, why(a)))
        return dict(slot=slot, state='kept' if r == 'ok' else r, design=a.get('design') if r == 'ok' else None,
                    design_rev=a.get('design_rev') if r == 'ok' else None, bytes=a.get('total') if r == 'ok' else None)

    def library(self):
        """Every slot, as the board reports it now."""
        self._slot(0)
        return [self.kept(i) for i in range(self.store['slots'])]

    def keep(self, design, slot):
        """Keep `design` in `slot` of the board's library (the loop may be on: it keeps running what it runs).
        -> dict(slot, parts, sent, bytes, stored: the bytes the slot takes). Raises ValueError with the board's reason."""
        self._slot(slot)
        _prog, img = self.fits(design)
        no = FW.slot_fits(self.store, design['name'], img)
        if no:
            raise ValueError("design '%s' cannot be kept on loop '%s': %s" % (design['name'], self.name, no))
        n_parts = 2 + -(-len(img) // VM.PART_DATA_MAX)
        ps = self._run(ProgramSender(img, design['name'], design['revision'] % 65536, self._number(n_parts), self.device_id, slot=slot))
        if ps.state != 'done':
            raise ValueError("loop '%s' did not keep design '%s' in slot %d: %s" % (self.name, design['name'], slot, ps.why))
        return dict(slot=slot, parts=len(ps.parts), sent=ps.sent, bytes=len(img), stored=(ps.last or {}).get('total'))

    def select(self, slot, design):
        """Run what `slot` holds, which must be `design` at its revision (asked of the board first). The loop must be off.
        Nothing is written on the board. -> dict(slot, design, design_rev)."""
        self._slot(slot)
        self.fits(design)
        self._not_running()
        k = self.kept(slot)
        rev = design['revision'] % 65536
        if k['state'] != 'kept' or (k['design'], k['design_rev']) != (design['name'], rev):
            raise ValueError("loop '%s': slot %d %s, not design '%s' revision %d" % (
                self.name, slot, "holds '%s' revision %s" % (k['design'], k['design_rev']) if k['state'] == 'kept' else 'is ' + k['state'],
                design['name'], rev))
        a = self._one(step='select', slot=slot)
        if a.get('result') != 'ok':
            raise ValueError("loop '%s' did not run slot %d: %s" % (self.name, slot, why(a)))
        if not self.on_core:
            self.limits = ST.setpoint_limits(design)
        return dict(slot=slot, design=design['name'], design_rev=rev)

    def run_kept(self, design, slot):
        """Run `design` from `slot`: kept there first only if the slot does not already hold it at this revision.
        -> dict(slot, kept: whether a program had to be sent and stored, parts, sent, bytes)."""
        self._slot(slot)
        _prog, img = self.fits(design)
        self._not_running()
        k = self.kept(slot)
        done = dict(slot=slot, kept=False, parts=0, sent=0, bytes=len(img))
        if k['state'] != 'kept' or (k['design'], k['design_rev']) != (design['name'], design['revision'] % 65536):
            done.update(self.keep(design, slot), kept=True)
        self.select(slot, design)
        return done
