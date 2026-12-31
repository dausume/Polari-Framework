"""
@module robot_mounts.custom.tool_spindle_board

rm-head-9: the spindle's speed loop of a tool head AS FIRMWARE, built by the general route (controlspace's C-atom
`run-control-loop:interpreted` over the HAL, control_vm_firmware.project), so it exists for any board the HAL answers
for and not only as a loop in a simulation.

  build(...)        the head's spindle design + the board's stated numbers -> the firmware project (plain C over HAL
                    role names), with what one step of its converter and of its drive is worth in the spindle's own
                    units. The design is COMPILED IN as the board's core controller: a spindle is a fast, small loop,
                    and the loadable program stays free (another head's design at the same station, say).
  BoardSpindle      that board in a ToolScene, in place of the idealised loop: the firmware's Python model (held to
                    the C byte for byte by controlspace's selftests) fed the speed as its converter would read it,
                    commanded by frames at the line's speed, its PWM duty turned back into torque at the bit.

Rules taken here, each stated because it is a choice:
  - after a restart the spindle's loop is OFF (at_restart 'off'). A board that comes back from a power cut with a
    bit turning is a hazard; the loop is enabled again by a command.
  - the speed comes from an ENCODER (controlspace.custom.control_encoder: the open joint design's absolute angle
    encoders, read on three ordinary pins; speed is the angle's change per period) or, where a unit gives one, from
    ONE ANALOGUE SIGNAL on a converter channel. Exactly one of the two is stated.
  - what the converter's range and full duty MEAN (rad/s, N m at the bit) are the drive unit's and its electronics',
    so they are passed in with their sources and never taken from here.
"""
import math

from controlspace.custom import control_device as DV  # noqa: F401  (the frames the host sends)
from controlspace.custom import control_encoder as EN
from controlspace.custom import control_fixed as FX
from controlspace.custom import control_state as ST
from controlspace.custom import control_vm_firmware as FW
from controlspace.custom import control_vm_link as LK
from controlspace.custom import control_vm as VM

OWED = ('encoders that only give edges (A/B tracks, hall pulses): no HAL operation counts edges or captures their times yet; '
        'absolute angle encoders read as frames are built',)


def _out_limits(design):
    out = design['outputs']
    if len(out) != 1:
        raise ValueError("design '%s': a spindle loop has one output" % design['name'])
    src = design['specs'][design['specs'][out[0]]['inputs'][0]]
    p = src['params']
    if p.get('out_min') is None or p.get('out_max') is None:
        raise ValueError("design '%s': the block that feeds its output states no out_min / out_max: a spindle's torque is limited "
                         "by its design, not by where the drive happens to saturate" % design['name'])
    return float(p['out_min']), float(p['out_max'])


def _checked(head, design, pins, sensor, drive, encoder):
    """What build() asks of one head and its design against the board's sensor, drive and pins.
    -> (lo, hi, t_lo, t_hi, s_lo, s_hi, full, not_stated)"""
    if head['engine_place'] == 'none':
        raise ValueError("head '%s' has no engine: there is no spindle to control" % head['name'])
    lo, hi = ST.setpoint_limits(design)
    if lo is None or hi is None:
        raise ValueError("design '%s': its setpoint states no travel (lo, hi) in rad/s" % design['name'])
    t_lo, t_hi = _out_limits(design)
    if (sensor is None) == (encoder is None):
        raise ValueError('state how the speed is measured: `sensor` (an analogue signal) or `encoder`, not both and not neither')
    if encoder is not None and encoder.get('measure') != 'speed':
        raise ValueError("a spindle's loop holds a speed: the encoder binding's measure must be 'speed'")
    for k in ('value_at_zero_code', 'value_at_full_scale', 'source') if sensor is not None else ():
        if sensor.get(k) in (None, ''):
            raise ValueError('sensor: state %s (no default)' % k)
    for k in ('value_at_full_duty', 'source'):
        if drive.get(k) in (None, ''):
            raise ValueError('drive: state %s (no default)' % k)
    s_lo, s_hi = sorted((float(sensor['value_at_zero_code']), float(sensor['value_at_full_scale']))) if sensor is not None else (lo, hi)
    if lo < s_lo or hi > s_hi:
        raise ValueError("the speed sensor reads %g to %g rad/s over the converter's range; the design may be asked %g to %g: "
                         "the loop could not see the speed it is told to hold" % (s_lo, s_hi, lo, hi))
    full = float(drive['value_at_full_duty'])
    if max(abs(t_lo), abs(t_hi)) > full:
        raise ValueError("full duty means %g N m at the bit; the design's limit is %g: above full duty the output only saturates"
                         % (full, max(abs(t_lo), abs(t_hi))))
    if t_lo < 0 and not pins.get('dir_pin'):
        raise ValueError("the design may turn the spindle both ways (down to %g N m): state the direction pin" % t_lo)
    not_stated = []
    for what, need, have in (('torque', head.get('need_torque_nm'), t_hi), ('speed', head.get('need_speed_rad_s'), hi)):
        if isinstance(need, (int, float)):
            if have < need:
                raise ValueError("head '%s' asks %g %s for its work; the design allows %g" % (head['name'], need, 'N m' if what == 'torque' else 'rad/s', have))
        else:
            not_stated.append("the %s head '%s' needs for its work" % (what, head['name']))
    return lo, hi, t_lo, t_hi, s_lo, s_hi, full, not_stated


def _too_fast(P, knobs, design_name, ticks, lo, hi):
    e = P['encoder']
    if max(abs(lo), abs(hi)) >= e['max_speed_rad_s'](ticks):
        raise ValueError("encoder '%s' read every %g ms tells speeds up to %g rad/s here (half an encoder turn a period); design "
                         "'%s' may be asked %g: a shorter period or an encoder that turns less per turn of the bit"
                         % (e['enc']['name'], ticks * 1e3 / knobs['tick_hz'], e['max_speed_rad_s'](ticks), design_name, max(abs(lo), abs(hi))))


def build(head, design, soc, pins, knobs, caps, sensor, drive, link, baud_op, store, encoder=None):
    """head: tool_heads.read_head(...). design: the spindle's no-code design (tool_scene.spindle_design or a row design:
    setpoint and measurement in rad/s, output in N m at the bit). The rest is control_vm_firmware.project's, stated by
    the caller: sensor {value_at_zero_code, value_at_full_scale, source} in rad/s (or None with `encoder`:
    control_vm_firmware.project's encoder binding, measure 'speed'), drive {value_at_full_duty, source} in N m at the bit.
    -> dict(project, head, design, knobs, caps, sensor, drive, speed_lo/hi_rad_s, torque_lo/hi_nm,
            rad_s_per_code, nm_per_duty_step, count (one count of the fixed point), not_stated [..], owed [..])."""
    lo, hi, t_lo, t_hi, s_lo, s_hi, full, not_stated = _checked(head, design, pins, sensor, drive, encoder)
    P = FW.project(soc, pins, knobs, caps, sensor, drive, link=link, baud_op=baud_op, store=store, core=dict(design=design, at_restart='off'),
                   encoder=encoder)
    if encoder is None:
        step = (s_hi - s_lo) / knobs['adc_codes']
    else:
        e, ticks = P['encoder'], P['core']['ticks']
        step = e['speed_step_rad_s'](ticks)
        _too_fast(P, knobs, design['name'], ticks, lo, hi)
    return dict(project=P, head=head['name'], design=design, knobs=dict(knobs), caps=dict(caps), sensor=None if sensor is None else dict(sensor),
                encoder=None if encoder is None else dict(encoder), drive=dict(drive),
                speed_lo_rad_s=lo, speed_hi_rad_s=hi, torque_lo_nm=t_lo, torque_hi_nm=t_hi,
                rad_s_per_code=step, nm_per_duty_step=full / knobs['pwm_top'], count=2.0 ** -knobs['frac_bits'],
                not_stated=not_stated, owed=list(OWED), notes=[] if encoder is None else list(P['encoder']['notes']))


def frame_of(built, angle_rad):
    """The frame the encoder sends with the bit at this angle (the encoder turns turns_per_output_turn times as far, its
    own positive way being the binding's direction)."""
    e = built['project']['encoder']
    num, den = built['encoder']['turns_per_output_turn']
    count = int(math.floor(e['direction'] * angle_rad * num / den / (2.0 * math.pi) * e['cpr'])) % e['cpr']
    return EN.frame(e['enc'], count)


def code_of(built, speed_rad_s):
    """What the converter reads at this speed: code = Vin x codes / Vref (the chip's rule), the signal straight between
    the two stated ends, held inside the converter's range."""
    k, s = built['knobs'], built['sensor']
    z, f = float(s['value_at_zero_code']), float(s['value_at_full_scale'])
    return max(0, min(k['adc_codes'] - 1, int(math.floor((speed_rad_s - z) / (f - z) * k['adc_codes']))))


class BoardSpindle:
    """build()'s board in a ToolScene (`spindles[head]['loop']`): `command` and `advance` as the scene calls them.

    Time: the board's tick runs with the world's clock from the first `advance`; `prepare()` (the loop put on its
    compiled controller, the spindle off) is set-up before that and takes board time only.
    Commands are frames: `command` checks what the host can check (the travel), puts the frame on the line and answers
    'applied'; the board takes the bytes at the line's speed (baud / 10 a second) and answers in a later report.
    `answers` keeps the board's own result by command number, as reports showed it: a report carries the LAST command's
    answer, so of two commands sent one after the other only the later is answered by number."""

    def __init__(self, built, angle=None, mem=None):
        """angle: fn() -> the bit's angle now, rad; needed when the board reads an encoder (a speed says nothing to it).
        mem: the board's kept storage as an earlier board left it (`.dev.store.mem`): the same board after a restart."""
        P, k = built['project'], built['knobs']
        self.b, self.k = built, k
        if (built['encoder'] is not None) != (angle is not None):
            raise ValueError('BoardSpindle: give `angle` exactly when the board reads an encoder')
        self.angle = angle
        self.dev = LK.DeviceModel(k, built['caps'], P['scale'], P['link'], store=P['store'], core=P['core'], encoder=P['encoder'], mem=mem)
        ln = P['link']
        self.host = LK.BoardLoop(ln['loop_name'], ln['device_id'], k['frac_bits'], built['caps'], k['tick_hz'], self._exchange,
                                 store=P['store'], core=built['design'] if built.get('rest') is None else built['rest'], name_max=ln['name_max'])
        self.bytes_per_tick = max(1, k['baud'] // 10 // k['tick_hz'])        # 8 data bits, a start and a stop bit
        self.code, self.pending, self.queue, self.ticks, self.setup_ticks = self._reads(0.0), bytearray(), False, None, 0
        self.sent, self.answers, self.codes = [], {}, []
        # cs-19: a board built to turn its loop off when its host is silent is kept on by the host repeating its last
        # command, at HALF the board's limit (so that one repeat lost on the line does not stop the spindle). The
        # limit is in control periods; the shortest period of any design this board runs gives the ticks.
        q = ln['host_silence_periods']
        periods = [d['period_s'] for d in [built.get('design'), built.get('rest')] + [p['design'] for p in built.get('programs', [])] if d is not None]
        self.alive_ticks = None if q == FW.NEVER else max(1, int(q * min(periods) * k['tick_hz']) // 2)
        self.on, self.since, self.repeats = False, 0, 0

    line_dead = False       # set True: the encoder's data line reads nothing (a broken wire): every frame is all zeros
    host_dead = False       # set True: the HOST is gone (its program died, its line is cut): nothing more is sent to the board

    def _reads(self, speed):
        if self.angle is None:
            return code_of(self.b, speed)
        return 0 if self.line_dead else frame_of(self.b, self.angle())

    def fault(self):
        """'' or what the board's latest report says is wrong: a fault (its loop is then off until the board is
        restarted), or a loop this host turned on that the board has turned off by itself (cs-19)."""
        st = self.host.state
        if (st is not None and self.on and st.get('status') == 'idle' and self.sent and st.get('last_command_id') == self.sent[-1]
                and st.get('last_command_result') == 'applied'):
            return ("the spindle board '%s' has turned its loop off by itself: it had heard nothing from its host for %s control periods "
                    "(it runs again when it is turned on again)" % (self.b['project']['link']['loop_name'], self.b['project']['link']['host_silence_periods']))
        if st is not None and st.get('status') == 'fault':
            return "the spindle board '%s' reports a fault (its loop is off until it is restarted)%s" % (
                self.b['project']['link']['loop_name'], ': it reads an encoder, and a run of frames could not be believed' if self.angle is not None else '')
        return ''

    # ---- the line
    def _exchange(self, down):
        if self.queue:                              # a command while the world runs: the bytes wait for the line
            self.pending += down
            return b''
        # outside the world's run (set-up, a docking): the board's ticks are COUNTED at the line's speed. The bytes go
        # down bytes_per_tick a tick; the board is ticked until its answer has come (20 ticks at most), and the answer's
        # own bytes take their ticks on the way up. A wait with nothing sent is one tick.
        up, rd, got, n = bytearray(), LK.Reader(device_id=self.b['project']['link']['device_id']), 0, 0

        def tick():
            nonlocal got, n
            self.dev.tick()
            u = self.dev.poll(self.code)
            n += 1
            up.extend(u)
            if any(k == 'answer' for k, _v in rd.feed(u)):
                got = len(u)

        for o in range(0, len(down), self.bytes_per_tick):
            self.dev.rx(down[o:o + self.bytes_per_tick])
            tick()
        if not down:
            tick()
        else:
            for _ in range(20):
                if got:
                    break
                tick()
            for _ in range(65536):              # a store under way is let end (the model's count of it, not a chip's writing time)
                if self.dev.store.phase == FW.P_IDLE:
                    break
                tick()
            for _ in range(-(-got // self.bytes_per_tick)):
                tick()
        self.setup_ticks += n
        return bytes(up)

    def prepare(self):
        """Before the world runs: the loop goes onto the controller compiled into the board, off. -> board ticks used."""
        self.host.use_core()
        return self.setup_ticks

    def _note(self):
        st = self.host.state
        if st and st.get('last_command_id') in self.sent and st['last_command_id'] not in self.answers:
            self.answers[st['last_command_id']] = st.get('last_command_result')

    def _send(self, setpoint, enable):
        self.queue = True
        try:
            self.sent.append(self.host.command(setpoint=setpoint, enable=enable))
        except ValueError as exc:
            return str(exc)
        finally:
            self.queue = False
        if enable is not None:
            self.on = bool(enable)                  # what this host last asked: the board's own word is in its reports
        self.since = 0
        return 'applied'

    # ---- what the scene calls
    def command(self, setpoint=None, enable=None):
        if not self.host.on_core:
            return 'the board is not on its controller yet (prepare)'
        return self._send(setpoint, enable)

    def advance(self, t, measurement):
        """The world is at time t and the spindle turns at `measurement` rad/s. -> the torque at the bit now, N m."""
        self.code = self._reads(measurement)
        now = int(math.floor(t * self.k['tick_hz'] + 1e-9))
        if self.ticks is None:
            self.ticks = now
        up = bytearray()
        for _ in range(now - self.ticks):
            if self.host_dead:                      # nothing more comes from the host, not even what it had begun to send
                del self.pending[:]
            elif self.on and self.alive_ticks is not None:
                self.since += 1
                if self.since >= self.alive_ticks and not self.pending:
                    self.pending += self.host.last_frame            # still here: the last command again, applied to nothing
                    self.since, self.repeats = 0, self.repeats + 1
            if self.pending:
                self.dev.rx(self.pending[:self.bytes_per_tick])
                del self.pending[:self.bytes_per_tick]
            self.dev.tick()
            up += self.dev.poll(self.code)
            self.codes.append(self.code)
        self.ticks = max(self.ticks, now)         # a board that used ticks ahead of the world (a docking) stands till then
        self.host._take(bytes(up))
        self._note()
        a = self.dev.app
        return (1.0 if a.dir else -1.0) * a.duty / self.k['pwm_top'] * float(self.b['drive']['value_at_full_duty'])

    def report(self):
        """The board's latest report (None until one came)."""
        return self.host.state

    def idle(self, t, measurement):
        """The world is at time t and this spindle is not the one running: the board's time passes all the same (a
        command still on the line reaches it, its reports come). -> what the board drives now, N m at the bit."""
        return self.advance(t, measurement)


# ---------------------------------------------------------------- rm-head-10: one board at a dock, a program per head

def build_dock(dock, rest, heads, soc, pins, knobs, caps, sensor, drive, link, baud_op, store, encoder=None):
    """ONE board at a dock whose engine serves several heads (engine_place 'at-station'): every head's spindle design
    kept in a slot of the board's kept library and run when that head docks.

    dock: the dock's name. rest: the design COMPILED IN, which the board runs with no head docked and after a restart
    (off): the caller states it, a spindle design like the others (one that holds still, say).
    heads: [dict(head=tool_heads.read_head(...), design=its spindle design, slot=the slot it is kept in)], each slot
    and each design name once. The sensor (or encoder), the drive and the pins are the BOARD's and so the same for
    every head: each design is held to them as build() holds one.
    -> dict(project, dock, rest, programs [{head, design, slot, speed_lo/hi_rad_s, torque_lo/hi_nm, rad_s_per_code,
            bytes, stored_bytes}], knobs, caps, sensor, encoder, drive, nm_per_duty_step, count, not_stated, owed)"""
    if not dock:
        raise ValueError('build_dock: name the dock')
    if not heads:
        raise ValueError('build_dock: at least one head')
    store = FW.store_checked(store, caps, link['name_max'])
    names, slots = [rest['name']], []
    for h in heads:
        if h['head']['engine_place'] != 'at-station':
            raise ValueError("head '%s' has its engine %s: a dock's board runs the spindle of a head whose engine is at the station"
                             % (h['head']['name'], 'nowhere' if h['head']['engine_place'] == 'none' else h['head']['engine_place']))
        if not isinstance(h.get('slot'), int) or isinstance(h.get('slot'), bool) or not 0 <= h['slot'] < store['slots']:
            raise ValueError("head '%s': state its slot, 0 to %d (the board keeps %d programs; %d heads were given)"
                             % (h['head']['name'], store['slots'] - 1, store['slots'], len(heads)))
        if h['slot'] in slots:
            raise ValueError("slot %d is given to two heads: a slot keeps one program" % h['slot'])
        if h['design']['name'] in names:
            raise ValueError("design name '%s' is used twice: the board tells its programs apart by name" % h['design']['name'])
        if [x['head']['name'] for x in heads].count(h['head']['name']) != 1:
            raise ValueError("head '%s' is given twice" % h['head']['name'])
        slots.append(h['slot'])
        names.append(h['design']['name'])
    rest_head = dict(name="dock '%s' at rest" % dock, engine_place='at-station', need_torque_nm=0.0, need_speed_rad_s=0.0)
    _checked(rest_head, rest, pins, sensor, drive, encoder)
    P = FW.project(soc, pins, knobs, caps, sensor, drive, link=link, baud_op=baud_op, store=store, core=dict(design=rest, at_restart='off'),
                   encoder=encoder)
    programs, not_stated = [], []
    for h in heads:
        d = h['design']
        lo, hi, t_lo, t_hi, s_lo, s_hi, _full, ns = _checked(h['head'], d, pins, sensor, drive, encoder)
        not_stated += ns
        prog = FX.compile_design(d, knobs['frac_bits'])
        img = VM.image(prog, d['revision'] % 65536)
        no = FW.slot_fits(store, d['name'], img)
        if no:
            raise ValueError("design '%s' of head '%s' cannot be kept on this board: %s" % (d['name'], h['head']['name'], no))
        ticks = prog['period_s'] * knobs['tick_hz']
        if abs(ticks - round(ticks)) > 1e-9 or round(ticks) < 1:
            raise ValueError("design '%s': its period %g s is not a whole number of the board's ticks (%d Hz)" % (d['name'], prog['period_s'], knobs['tick_hz']))
        if encoder is None:
            step = (s_hi - s_lo) / knobs['adc_codes']
        else:
            step = P['encoder']['speed_step_rad_s'](int(round(ticks)))
            _too_fast(P, knobs, d['name'], int(round(ticks)), lo, hi)
        programs.append(dict(head=h['head']['name'], design=d, slot=h['slot'], speed_lo_rad_s=lo, speed_hi_rad_s=hi, torque_lo_nm=t_lo,
                             torque_hi_nm=t_hi, rad_s_per_code=step, bytes=len(img)))
    return dict(project=P, dock=dock, rest=rest, design=None, programs=programs, knobs=dict(knobs), caps=dict(caps),
                sensor=None if sensor is None else dict(sensor), encoder=None if encoder is None else dict(encoder), drive=dict(drive),
                nm_per_duty_step=float(drive['value_at_full_duty']) / knobs['pwm_top'], count=2.0 ** -knobs['frac_bits'],
                not_stated=sorted(set(not_stated)), owed=list(OWED))


class DockBoard(BoardSpindle):
    """build_dock()'s board in a world: `advance` and `command` as BoardSpindle's, and

      prepare()     the board on its rest design, off; every head's program kept in its slot (sent and stored only
                    where the slot does not already hold it at that revision)
      dock(head)    that head's program run from its slot: the loop must be off (a bit is not turning while a head
                    is changed). Nothing is written on the board.
      undock()      back onto the rest design; the loop must be off

    With no head docked a command is refused here: the rest design is not a head's to command."""

    def __init__(self, built, angle=None, mem=None):
        if built.get('rest') is None:
            raise ValueError('DockBoard: a board built by build_dock')
        BoardSpindle.__init__(self, built, angle=angle, mem=mem)
        self.by_head = {p['head']: p for p in built['programs']}
        self.docked = None

    def _off(self, what):
        st = self.host.state
        if st is not None and st.get('enable'):
            raise ValueError("dock '%s': the spindle's loop is on; %s with the loop off" % (self.b['dock'], what))

    def prepare(self):
        """-> dict(kept: the heads whose program had to be sent and stored now, ticks: board ticks used)"""
        self.host.use_core()
        sent = []
        for p in self.b['programs']:
            k = self.host.kept(p['slot'])
            if k['state'] != 'kept' or (k['design'], k['design_rev']) != (p['design']['name'], p['design']['revision'] % 65536):
                self.host.keep(p['design'], p['slot'])
                sent.append(p['head'])
        return dict(kept=sent, ticks=self.setup_ticks)

    def dock(self, head):
        if head not in self.by_head:
            raise ValueError("dock '%s' keeps no program for head '%s' (it has: %s)" % (self.b['dock'], head, ', '.join(sorted(self.by_head))))
        if self.docked is not None:
            raise ValueError("dock '%s' holds head '%s': undock it first" % (self.b['dock'], self.docked))
        self._off('a head is docked')
        p = self.by_head[head]
        self.host.use_core()
        self.host.select(p['slot'], p['design'])
        self.host.use_program(p['design'])
        self.docked = head
        return dict(head=head, slot=p['slot'], design=p['design']['name'])

    def undock(self):
        if self.docked is None:
            raise ValueError("dock '%s' holds no head" % self.b['dock'])
        self._off('a head is taken off')
        self.host.use_core()
        head, self.docked = self.docked, None
        return dict(head=head)

    def loop_for(self, head):
        """This board as the spindle loop of ONE head in a ToolScene (`spindles[head]['loop']`), every head of the dock
        getting its own view of the same board."""
        if head not in self.by_head:
            raise ValueError("dock '%s' keeps no program for head '%s' (it has: %s)" % (self.b['dock'], head, ', '.join(sorted(self.by_head))))
        return HeadAtDock(self, head)

    def command(self, setpoint=None, enable=None):
        if self.docked is None:
            return "no head is docked at '%s': there is no spindle to command" % self.b['dock']
        return self._send(setpoint, enable)


class HeadAtDock:
    """One head's view of a DockBoard, with the `command` / `advance` / `idle` a ToolScene calls.

    The board does not sense which head sits in its dock: the HOST knows it (from the changer) and tells the board,
    here when that head's spindle is turned on: the head docked before is taken off the board (its loop must be
    off) and this one's program run from its slot. Those exchanges take board ticks, counted at the line's speed
    (`board_ticks`, one entry a docking), and they are ON THE WORLD'S CLOCK: the board stands for as many world
    ticks afterwards, so the 'on' and the speed that follow reach it that much later. The loop is off throughout
    (docking is refused otherwise), so nothing the board drove in those ticks depended on what it read.
    Turning off, or a speed, for a head that is not the docked one is refused: it would act on another head's program."""

    def __init__(self, board, head):
        self.board, self.head, self.board_ticks = board, head, []

    def command(self, setpoint=None, enable=None):
        b = self.board
        if b.docked != self.head:
            if enable is not True:
                return "head '%s' is not the one docked at '%s' (%s)" % (self.head, b.b['dock'], "'%s' is" % b.docked if b.docked else 'none is')
            t0 = b.setup_ticks
            try:
                if b.docked is not None:
                    b.undock()
                b.dock(self.head)
            except ValueError as exc:
                return str(exc)
            used = b.setup_ticks - t0
            self.board_ticks.append(used)
            if b.ticks is not None:             # on the world's clock: the board has used these ticks, so it stands until
                b.ticks += used                 # the world has caught up, and what is sent next waits on the line till then
        return b.command(setpoint=setpoint, enable=enable)

    def _mine(self):
        b = self.board
        return b.docked == self.head or (b.docked is None and self.head == min(b.by_head))

    def advance(self, t, measurement):
        return self.board.advance(t, measurement) if self.board.docked == self.head else 0.0

    def idle(self, t, measurement):
        """The board's time passes once per world step, whichever head asks: the docked head's view moves it (with
        no head docked, the first by name)."""
        return self.board.advance(t, measurement) if self._mine() else 0.0

    def report(self):
        return self.board.report()

    def fault(self):
        return self.board.fault()
