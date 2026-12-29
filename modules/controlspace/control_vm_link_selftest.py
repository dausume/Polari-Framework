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

    def __init__(self, lose_down=(), lose_up=(), dead=False):
        self.dev = LK.DeviceModel(K.KNOBS, K.CAPS, P['scale'], P['link'])
        self.code, self.down, self.up, self.bytes_down = 512, 0, 0, 0
        self.lose_down, self.lose_up, self.dead = set(lose_down), set(lose_up), dead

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
    return LK.BoardLoop(K.LINK['loop_name'], K.DEV_ID, K.KNOBS['frac_bits'], K.CAPS, K.KNOBS['tick_hz'], line.exchange, **k)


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
small = LK.BoardLoop('small', K.DEV_ID, K.KNOBS['frac_bits'], dict(K.CAPS, image=96), K.KNOBS['tick_hz'], ln4.exchange)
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


def main():
    print('%d/%d checks passed' % (sum(ok), len(ok)))
    return 0 if all(ok) else 1


if __name__ == '__main__':
    sys.exit(main())
