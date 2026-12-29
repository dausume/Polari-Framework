"""Selftest of controlspace.custom.control_vm_link (cs-12b), the HOST's side: a design sent to a board that runs the
interpreted loop firmware, part by part, answered by number; what a lost frame, a silent board and a design the board
cannot run each lead to; and control_gateway.load_design doing it from ControlDesign rows. The board here is the
firmware's MODEL (DeviceModel, which the built C equals byte for byte: control_vm_firmware_selftest on the host,
control_vm_firmware_avr_selftest on the simulated chip), so every byte still crosses the standing wire format.
From modules/:  PYTHONPATH=.:.. python3 -m controlspace.control_vm_link_selftest
"""
import json
import sys
from types import SimpleNamespace

from controlspace.custom import control_vm_cases as K
from controlspace.custom import control_gateway as GW
from controlspace.custom import control_vm as VM
from controlspace.custom import control_vm_firmware as FW
from controlspace.custom import control_vm_link as LK

pid_named = lambda name: K.pid_loop(name, 2.0, 0.0, 0.0)

ok = []


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


def bad(fn):
    try:
        fn()
    except ValueError as exc:
        return str(exc)
    return ''


P = K.project()


class Line:
    """A board on a line: the firmware's model, a converter code, and a carrier that can lose frames.
    exchange(down): the bytes go down (a few at a time, the board's main loop running), 20 ticks pass, what the board
    sent comes back. lose_down / lose_up: which frames (counted from 1) never arrive."""

    def __init__(self, lose_down=(), lose_up=(), dead=False, store=None, write_polls=2, held=False):
        self.store = store or P['store']
        self.dev = LK.DeviceModel(K.KNOBS, K.CAPS, P['scale'], P['link'], store=self.store, core=P['core'], write_polls=write_polls, held=held)
        self.code, self.down, self.up, self.bytes_down = 512, 0, 0, 0
        self.lose_down, self.lose_up, self.dead = set(lose_down), set(lose_up), dead

    def restart(self):
        """The board loses power and starts again: its RAM starts over, its kept storage stays."""
        old = self.dev.store
        self.dev = LK.DeviceModel(K.KNOBS, K.CAPS, P['scale'], P['link'], store=self.store, core=P['core'], mem=old.mem, write_polls=old.write_polls)
        self.dev.store.all_writes = old.all_writes

    def exchange(self, data):
        out = bytearray()
        if data:
            self.down += 1
            self.bytes_down += len(data)
            if not self.dead and self.down not in self.lose_down:
                for o in range(0, len(data), 32):
                    self.dev.rx(data[o:o + 32])
                    out += self.dev.poll(self.code)
        for _ in range(20):
            self.dev.tick()
            out += self.dev.poll(self.code)
        if self.dead:
            return b''
        kept = bytearray()
        for f in split(bytes(out)):
            self.up += 1
            if self.up not in self.lose_up:
                kept += f
        return bytes(kept)


def split(data):
    import struct
    out, i = [], 0
    while i < len(data):
        n = 12 + struct.unpack_from('<H', data, i + 10)[0] + 4
        out.append(data[i:i + n])
        i += n
    return out


def loop_on(line, **k):
    return LK.BoardLoop(K.LINK['loop_name'], K.DEV_ID, K.KNOBS['frac_bits'], K.CAPS, K.KNOBS['tick_hz'], line.exchange,
                        **dict(dict(store=K.STORE), **k))


D = K.DESIGNS
# ---- a clean line
ln = Line()
bl = loop_on(ln)
for _ in range(8):
    bl.poll()
before = dict(bl.state)
r1 = bl.load(D['general'])
for _ in range(8):
    bl.poll()
check('a design is put on a board over its line: before, the board reports no design (%d reports read); the general '
      'controller goes as %d parts (%d program bytes), each sent once and answered by its number; after, the board\'s own '
      'reports name it (%r rev %d) and the host holds the design\'s travel (%g to %g) as the loop\'s limits'
      % (bl.reports, r1['parts'], r1['bytes'], bl.state['design'], bl.state['design_rev'], bl.limits[0], bl.limits[1]),
      'design' not in before and r1['sent'] == r1['parts'] == 5 and r1['bytes'] == len(K.IMG['general']) and bl.state['design'] == 'general'
      and bl.limits == (-1.0, 1.0) and ln.dev.app.load.loads == 1, (before, r1, bl.state))
n1 = bl.command(enable=True)
n2 = bl.command(setpoint=0.5)
for _ in range(10):
    bl.poll()
st = dict(bl.state)
e_travel = bad(lambda: bl.command(setpoint=1.5))
down_before = ln.bytes_down
e_on = bad(lambda: bl.load(D['firm']))
check('commands go the same way and are answered by number in the board\'s reports (command %d: %s; setpoint %g, enable '
      '%s, output %.3f); a setpoint outside the loaded design\'s travel is refused on the host before it is sent (%r); '
      'and a new design is refused while the board reports its loop on, with no byte sent (%r)'
      % (st['last_command_id'], st['last_command_result'], st['setpoint'], st['enable'], st['output'], e_travel[:60], e_on[:70]),
      (n1, n2) == (6, 7) and st['last_command_id'] == 7 and st['last_command_result'] == 'applied' and st['enable'] and st['setpoint'] == 0.5
      and st['output'] > 0 and 'outside the travel' in e_travel and 'is on' in e_on and ln.bytes_down == down_before, (st, e_travel, e_on))
# the host does not know the loop is on (it has read no report): the board itself says so
ln2 = Line()
b2 = loop_on(ln2)
b2.load(D['general'])
b2.command(enable=True)
b2.state = None
e_busy = bad(lambda: b2.load(D['firm']))
for _ in range(8):
    b2.poll()
check('the board itself holds the rule: with a host that does not know the loop is on, the parts are taken and the '
      'commit is refused by the board (%r), which keeps running %r' % (e_busy[:110], b2.state['design']),
      'commit part: refused: the loop is on' in e_busy and b2.state['design'] == 'general' and b2.state['enable'] and ln2.dev.app.load.loads == 1,
      (e_busy, b2.state))
b2.command(enable=False)
for _ in range(8):                      # until a report says the loop is off
    b2.poll()
r2 = b2.load(D['firm'])
for _ in range(8):
    b2.poll()
check('with the loop off the same design is taken (%d parts) and reported (%r)' % (r2['parts'], b2.state['design']),
      b2.state['design'] == 'firm' and ln2.dev.app.load.loads == 2 and not b2.state['enable'], b2.state)
# ---- a line that loses frames
ln3 = Line(lose_down={2, 5}, lose_up=set(range(3, 40, 4)))
b3 = loop_on(ln3)
r3 = b3.load(D['integral'])
for _ in range(8):
    b3.poll()
check('on a line that loses frames both ways (2 parts going down, every fourth frame coming up) the load still completes: '
      '%d sendings for %d parts; a part whose answer was lost is sent again and the board answers again WITHOUT applying '
      'it twice (it committed once, and holds exactly the program sent)' % (r3['sent'], r3['parts']),
      r3['sent'] > r3['parts'] and ln3.dev.app.load.loads == 1 and ln3.dev.app.load.active == b3.fits(D['integral'])[1] and b3.state['design'] == 'integral',
      (r3, ln3.dev.app.load.loads))
e_dead = bad(lambda: loop_on(Line(dead=True), answer_periods=3).load(D['general']))
check('a board that does not answer is not waited for without end: %r' % e_dead[:140],
      'no answer to the begin part' in e_dead and 'after 4 sendings' in e_dead, e_dead)
# ---- designs the board cannot run: refused here, with the reason, before a byte is sent
ln4 = Line()
b4 = loop_on(ln4)
small = LK.BoardLoop('small', K.DEV_ID, K.KNOBS['frac_bits'], dict(K.CAPS, image=96), K.KNOBS['tick_hz'], ln4.exchange)       # no store stated
es = [bad(lambda: b4.load(D['three_in'])), bad(lambda: b4.load(D['no_measurement'])), bad(lambda: b4.load(D['odd_period'])),
      bad(lambda: small.load(D['general']))]
check('a design the board cannot run is refused on the host with the reason before a byte is sent: three inputs (%r), no '
      'measurement (%r), a period that is not a whole number of its ticks (%r), a program larger than it holds (%r)'
      % tuple(e_[e_.index(':') + 2:][:70] for e_ in es),
      VM.ERRORS[VM.E_IO] in es[0] and FW.REFUSALS[FW.R_SHAPE] in es[1] and FW.REFUSALS[FW.R_PERIOD] in es[2]
      and VM.ERRORS[VM.E_IMAGE] in es[3] and ln4.bytes_down == 0, es)
# a board built with OTHER numbers than the host was told: the board's own check is what holds
liar = LK.BoardLoop(K.LINK['loop_name'], K.DEV_ID, 16, K.CAPS, K.KNOBS['tick_hz'], ln4.exchange)
e_liar = bad(lambda: liar.load(D['general']))
check('and when the host is told the wrong build (16 fraction bits; the board has %d) the board\'s own answer is the '
      'refusal: %r' % (K.KNOBS['frac_bits'], e_liar[e_liar.index(':') + 2:][:120]),
      FW.REFUSALS[FW.R_FRAC] in e_liar and ln4.dev.app.load.loads == 0, e_liar)


# ---- the gateway's loader, from rows
def rows(*designs):
    dt, nt = {}, {}
    for d in designs:
        dt[d['name']] = SimpleNamespace(name=d['name'], period_s=d['period_s'], revision=4)
        for n, sp in d['specs'].items():
            nt['%s/%s' % (d['name'], n)] = SimpleNamespace(name=n, design_name=d['name'], kind=sp['kind'], params_json=json.dumps(sp['params']),
                                                           inputs_json=json.dumps(sp['inputs']))
    return SimpleNamespace(objectTables={'ControlDesign': dt, 'ControlNode': nt})


M = rows(D['general'], D['firm'], D['odd_period'])
ln5 = Line()
b5 = loop_on(ln5)
g1 = GW.load_design(M, b5, 'general')
b5.command(enable=True)
for _ in range(8):
    b5.poll()
e_gw_on = bad(lambda: GW.load_design(M, b5, 'firm'))
b5.command(enable=False)
for _ in range(8):
    b5.poll()
g2 = GW.load_design(M, b5, 'firm')
e_gw = bad(lambda: GW.load_design(M, b5, 'odd'))
for _ in range(8):
    b5.poll()
check('control_gateway.load_design does this from ControlDesign rows for a board loop: general is loaded (revision %d, '
      '%d parts), a swap is refused while the loop is on, done when it is off (%r now runs, as the board reports), and a '
      'design the board cannot time is refused with the reason (%r)' % (g1['design_rev'], g1['parts'], b5.state['design'], e_gw[-80:]),
      g1['design'] == 'general' and g1['design_rev'] == 4 and g1['limits'] == (-1.0, 1.0) and 'is on' in e_gw_on and g2['design'] == 'firm'
      and b5.state['design'] == 'firm' and b5.state['design_rev'] == 4 and FW.REFUSALS[FW.R_PERIOD] in e_gw and ln5.dev.app.load.loads == 2,
      (g1, g2, e_gw_on, e_gw, b5.state))
ps = LK.ProgramSender(K.IMG['general'], 'general', 3, 100)
first = ps.frame()
ps.answered(dict(command_id=999, result='ok'))
stale = ps.at
ps.answered(dict(command_id=100, result='program', reason='loop-period'))
check('the sender moves on only for the answer to the part it is waiting for (an answer to another number changes '
      'nothing) and a refusal ends the load with the board\'s reason in words: %r' % ps.why,
      first and stale == 0 and ps.state == 'refused' and FW.REFUSALS[FW.R_PERIOD] in ps.why and ps.frame() == b'', (stale, ps.state, ps.why))


# ---------------------------------------------------------------- the kept library (cs-12c)
def settle(b, n=8):
    for _ in range(n):
        b.poll()


W = lambda line: line.dev.store.all_writes
ln6 = Line()
b6 = loop_on(ln6)
settle(b6)
empty = b6.library()
k_g = b6.keep(D['general'], 0)
k_f = b6.keep(D['firm'], 1)
lib = b6.library()
w_kept, down_kept = W(ln6), ln6.bytes_down
sel = b6.select(1, D['firm'])
settle(b6)
st_f = dict(b6.state)
check('a board\'s library from the host: all %d slots read empty at first; the general and the firm controller are kept in '
      'slots 0 and 1 (%d and %d sendings: the keep is asked again while the board writes, %d and %d bytes stored); the '
      'board then lists %s; selecting slot 1 sends %d bytes, writes nothing on the board (%d writes before and after) and '
      'the board reports %r rev %d, with the host holding that design\'s travel'
      % (len(empty), k_g['sent'], k_f['sent'], k_g['stored'], k_f['stored'],
         ', '.join('%s: %s' % (x['slot'], x['design'] or x['state']) for x in lib), ln6.bytes_down - down_kept, w_kept, st_f['design'], st_f['design_rev']),
      [x['state'] for x in empty] == ['empty'] * 4 and k_g['sent'] > k_g['parts'] and k_g['stored'] == len(FW.slot_body('general', b6.fits(D['general'])[1]))
      and [(x['state'], x['design'], x['design_rev']) for x in lib] == [('kept', 'general', 0), ('kept', 'firm', 0), ('empty', None, None), ('empty', None, None)]
      and lib[0]['bytes'] == k_g['bytes'] and W(ln6) == w_kept and ln6.bytes_down - down_kept < 80 and st_f['design'] == 'firm'
      and b6.limits == (-1.0, 1.0) and ln6.dev.app.load.loads == 1, (empty, k_g, k_f, lib, st_f))
b6.command(enable=True)
b6.command(setpoint=0.25)
settle(b6, 12)
e_sel_on = bad(lambda: b6.select(0, D['general']))
k_i = b6.keep(D['integral'], 2)                     # kept while the loop runs
settle(b6)
ran = dict(b6.state)
b6.command(enable=False)
settle(b6)
e_wrong = bad(lambda: b6.select(2, D['general']))
e_empty = bad(lambda: b6.select(3, D['general']))
e_range = bad(lambda: b6.keep(D['general'], 4))
down0 = ln6.bytes_down
tight = loop_on(ln6, store=dict(K.STORE, slots=8, slot_bytes=128))
e_big = bad(lambda: tight.keep(D['integral'], 0))
e_none = bad(lambda: small.kept(0))
check('the host refuses what it can see is wrong, before a byte is sent: a select while the board reports its loop on (%r), '
      'a slot that holds another design than the one asked for (%r), an empty slot (%r), a slot the board does not have '
      '(%r), a program larger than a slot (%r), a library on a loop whose storage was not stated (%r). A keep does not '
      'need the loop off: the integral controller was kept in slot 2 while the firm one ran (still %r, enabled, after it)'
      % (e_sel_on[:50], e_wrong[22:80], e_empty[22:50], e_range[:44], e_big[-52:], e_none[:60], ran['design']),
      'is on' in e_sel_on and "holds 'integral' revision 0, not design 'general'" in e_wrong and 'slot 3 is empty' in e_empty
      and 'has slots 0 to 3' in e_range and 'it takes' in e_big and 'state the board\'s kept storage' in e_none
      and ran['design'] == 'firm' and ran['enable'] and k_i['slot'] == 2 and ln6.dev.app.load.loads == 1,
      (e_sel_on, e_wrong, e_empty, e_range, e_big, e_none, ran))
# the board loses power: nothing is selected at restart; the host asks, and selects without sending a program
ln6.restart()
b6r = loop_on(ln6, first_command_id=200)
settle(b6r)
cold = dict(b6r.state)
w0, d0 = W(ln6), ln6.bytes_down
lib_r = b6r.library()
r_run = b6r.run_kept(D['integral'], 2)
settle(b6r)
check('after the board loses power its kept programs are still there: it restarts with no program (its report names no '
      'design), the host asks and is told %s, and run_kept for the integral controller finds it in slot 2 and only '
      'selects it: kept %s, %d program bytes sent, %d writes on the board; it then reports %r'
      % (', '.join(x['design'] or x['state'] for x in lib_r), r_run['kept'], r_run['sent'], W(ln6) - w0, b6r.state['design']),
      'design' not in cold and [x['design'] for x in lib_r] == ['general', 'firm', 'integral', None] and r_run['kept'] is False and r_run['sent'] == 0
      and W(ln6) == w0 and b6r.state['design'] == 'integral' and ln6.dev.app.load.loads == 1 and ln6.bytes_down - d0 < 400,
      (cold, lib_r, r_run, b6r.state))
# run_kept when the slot holds something else: kept first, then selected; and the same again costs nothing
w1 = W(ln6)
r_new = b6r.run_kept(D['firm'], 0)                  # slot 0 holds general
w2 = W(ln6)
r_same = b6r.run_kept(D['firm'], 0)
settle(b6r)
check('run_kept does what is needed and no more: slot 0 held the general controller, so the firm one is kept there (%d '
      'parts, %d writes: only the bytes that differ) and then selected; asked again it is only selected (%d writes), and '
      'the board reports %r' % (r_new['parts'], w2 - w1, W(ln6) - w2, b6r.state['design']),
      r_new['kept'] is True and 0 < w2 - w1 < r_new['stored'] and r_same['kept'] is False and W(ln6) == w2 and b6r.state['design'] == 'firm',
      (r_new, r_same, w1, w2, W(ln6)))
# a line that loses frames while a program is kept; a board whose storage stops taking bytes
ln7 = Line(lose_down={2, 6}, lose_up=set(range(2, 60, 3)))
b7 = loop_on(ln7)
k7 = b7.keep(D['integral'], 0)
img_i = b7.fits(D['integral'])[1]
body_i = FW.slot_body('integral', img_i)
ln8 = Line(held=True)
e_stall = bad(lambda: loop_on(ln8, answer_periods=3).keep(D['general'], 1))
check('on a line that loses frames both ways the keep still completes (%d sendings for %d parts) and the program is stored '
      'ONCE: %d writes for its %d bytes and the mark, and the slot holds exactly what was sent; a board that stops '
      'writing is not waited for without end: %r'
      % (k7['sent'], k7['parts'], W(ln7), len(body_i), e_stall[-75:]),
      k7['sent'] > k7['parts'] and W(ln7) == sum(1 for x in body_i if x != 0xFF) + 1 and bytes(ln7.dev.store.mem[1:1 + len(body_i)]) == body_i
      and ln7.dev.store.mem[0] == FW.STORE_MARK and 'stopped at byte 0 of' in e_stall and 'no more in place after 4 askings' in e_stall and W(ln8) == 0,
      (k7, W(ln7), e_stall))
# the board's own answer when the host is told another layout than it was built with
ln9 = Line(store=dict(K.STORE, slots=8, slot_bytes=128))
e_lay = bad(lambda: loop_on(ln9).keep(D['integral'], 0))                 # the host believes 4 slots of 256
e_lay2 = bad(lambda: loop_on(ln9, store=dict(K.STORE, slots=8, slot_bytes=128)).keep(pid_named('a-name-of-twenty-five-chr'), 0))
check('when the host is told another layout than the board was built with, the board\'s own answer is the refusal (%r), and '
      'nothing was written (%d writes); a design whose name is longer than a slot keeps is refused on the host (%r)'
      % (e_lay[-58:], W(ln9), e_lay2[-52:]),
      VM.RESULTS[VM.R_TOO_LARGE] in e_lay and W(ln9) == 0 and 'longer than a slot keeps' in e_lay2, (e_lay, e_lay2))
# the gateway, from rows
ln10 = Line()
b10 = loop_on(ln10)
g_a = GW.load_design(M, b10, 'general', slot=0)
w_a = W(ln10)
GW.load_design(M, b10, 'firm', slot=1)
w_b = W(ln10)
g_c = GW.load_design(M, b10, 'general', slot=0)
settle(b10)
e_gw_slot = bad(lambda: GW.load_design(M, SimpleNamespace(name='jm1', state=dict(name='jm1', enable=False, setpoint=0.0, measurement=0.0)), 'general', slot=0))
check('control_gateway.load_design with a slot runs a design from the board\'s library: the first time it is kept and '
      'selected (kept %s, %d writes), a second design likewise in another slot, and going BACK to the first sends no '
      'program and writes nothing (kept %s, %d writes): the board reports %r revision %d. A slot asked of a loop that has '
      'no library is refused (%r)'
      % (g_a['kept'], w_a, g_c['kept'], W(ln10) - w_b, b10.state['design'], b10.state['design_rev'], e_gw_slot[:44]),
      g_a['kept'] is True and g_a['design_rev'] == 4 and g_c['kept'] is False and g_c['sent'] == 0 and W(ln10) == w_b and w_b > w_a > 0
      and b10.state['design'] == 'general' and b10.state['design_rev'] == 4 and g_c['limits'] == (-1.0, 1.0) and 'has no kept library' in e_gw_slot
      and ln10.dev.app.load.loads == 3, (g_a, g_c, w_a, w_b, W(ln10), e_gw_slot))


# ---------------------------------------------------------------- the core controller (cs-12d)
CORE_D = K.CORE['design']
ln11 = Line()
b11 = loop_on(ln11, core=CORE_D)
b11.load(D['general'])
b11.command(enable=True)
b11.command(setpoint=0.25)
settle(b11, 12)
seen = []
take = b11._take
b11._take = lambda data: (take(data), seen.append(dict(b11.state)) if b11.state else None)[0]
e_run = bad(lambda: b11.load(D['firm']))
sw = b11.swap(D['firm'])
settle(b11, 12)
names = []
for s_ in seen:
    if not names or names[-1] != s_.get('design'):
        names.append(s_.get('design'))
check('a program is changed with the loop ON through the board\'s compiled core: a plain load is still refused (%r), swap '
      'puts the loop on the core, loads the firm controller (%d parts) and puts the loop on it; over the whole change the '
      'board never reported its loop off (%d reports, designs in order: %s) and the host holds the new design\'s travel'
      % (e_run[-58:], sw['parts'], len(seen), ' > '.join(names)),
      'or on its core' in e_run and sw['via_core'] and names == ['general', 'hold', 'firm'] and all(s_['enable'] for s_ in seen) and len(seen) >= 10
      and b11.state['design'] == 'firm' and not b11.on_core and b11.limits == (-1.0, 1.0) and ln11.dev.app.load.loads == 2, (e_run, sw, names))
b11.use_core()
settle(b11)
held = dict(b11.state)
n_sp = b11.command(setpoint=-0.25)
settle(b11, 12)
w0 = W(ln11)
s_a = b11.swap(D['general'], slot=0)
s_b = b11.swap(D['firm'], slot=1)
w1 = W(ln11)
s_c = b11.swap(D['general'], slot=0)
settle(b11)
e_nocore = bad(lambda: loop_on(ln11).swap(D['firm']))
e_name = bad(lambda: b11.load(pid_named('hold')))
check('use_core holds where the loop stands (the board reports %r, setpoint = measurement = %.4f rad, enabled) and the '
      'core then takes commands within ITS travel; with the kept library a swap keeps a design only the first time (kept '
      '%s, then %s; %d writes) and going back to one already kept sends no program and writes nothing (kept %s, %d '
      'writes), the loop on all the while. A loop whose core was not stated cannot swap (%r), and a program may not carry '
      'the core\'s name (%r)'
      % (held['design'], held['setpoint'], s_a['kept'], s_b['kept'], w1 - w0, s_c['kept'], W(ln11) - w1, e_nocore[:48], e_name[:52]),
      held['design'] == 'hold' and held['enable'] and held['setpoint'] == held['measurement'] and n_sp > 0 and ln11.dev.app.enable
      and s_a['kept'] and s_b['kept'] and w1 > w0 and s_c['kept'] is False and s_c['sent'] == 0 and W(ln11) == w1 and b11.state['design'] == 'general'
      and b11.state['enable'] and all(s_['enable'] for s_ in seen) and 'state the core' in e_nocore and 'has the name of the core' in e_name,
      (held, s_a, s_b, s_c, w0, w1, W(ln11), e_nocore, e_name))
g_on = GW.load_design(M, b11, 'firm')
settle(b11)
g_slot = GW.load_design(M, b11, 'general', slot=2)
settle(b11)
check('control_gateway.load_design uses the core when the loop is on and the board\'s core is stated: the firm design '
      '(revision %d) replaces the running one through the core (%d parts), and with a slot the general one is kept and '
      'run the same way; the loop stayed on (the board reports %r revision %d, enabled)'
      % (g_on['design_rev'], g_on['parts'], b11.state['design'], b11.state['design_rev']),
      g_on.get('via_core') and g_on['design_rev'] == 4 and g_slot.get('via_core') and g_slot['kept'] and b11.state['design'] == 'general'
      and b11.state['design_rev'] == 4 and b11.state['enable'] and all(s_['enable'] for s_ in seen), (g_on, g_slot, b11.state))
# a program that faults: the board holds on its core, and the host sees it
ln12 = Line()
b12 = loop_on(ln12, core=CORE_D)
b12.load(D['boom'])
b12.command(enable=True)
b12.command(setpoint=1.0)
settle(b12, 12)
fl = dict(b12.state)
e_back = bad(lambda: b12.use_program(D['boom']))
b12.load(D['general'])                              # on the core: allowed with the loop on; it clears the fault
b12.use_program(D['general'])
settle(b12)
check('a program whose arithmetic fails leaves the board holding on its core, and the host sees it: status %r, design %r, '
      'enabled %s; going back to that program is refused (%r); a new program loaded with the loop still on clears the '
      'fault and runs (%r, status %s)'
      % (fl['status'], fl['design'], fl['enable'], e_back[-90:], b12.state['design'], b12.state['status']),
      fl['status'] == 'fault' and fl['design'] == 'hold' and fl['enable'] and b12.on_core is False and 'a fault is latched' in e_back
      and b12.state['design'] == 'general' and b12.state['status'] != 'fault' and b12.state['enable'], (fl, e_back, b12.state))


# ---------------------------------------------------------------- the build's longest name (cs-12e)
ln13 = Line()
long_name = 'n' * (K.LINK['name_max'] + 1)
e_long = bad(lambda: loop_on(ln13, name_max=K.LINK['name_max']).load(pid_named(long_name)))
b13 = loop_on(ln13)                                 # the build's longest name NOT stated to the host: the board cuts the name
b13.load(pid_named(long_name))
settle(b13)
check('the build states the longest name it holds (link name_max = %d here; it sizes the codec\'s structs and frame buffers). '
      'Told that number the host refuses a design with a longer name before sending anything (%r); not told, the program '
      'is taken and the board reports the name cut to %d bytes, so a host that knows the number must be given it'
      % (K.LINK['name_max'], e_long[-62:], len(b13.state['design'])),
      'longer than the board\'s build holds' in e_long and b13.state['design'] == long_name[:K.LINK['name_max']], (e_long, b13.state))


def main():
    print('%d/%d checks passed' % (sum(ok), len(ok)))
    return 0 if all(ok) else 1


if __name__ == '__main__':
    sys.exit(main())
