"""Selftest of one drive unit shared by several joints (control_shared): which joint is engaged, which are locked,
that a loop takes commands only while its joint is engaged, and the order of a change of joint. Host only.
From modules/:  PYTHONPATH=.:.. python3 -m controlspace.control_shared_selftest

Builds on the rows and the bus of control_gateway_selftest, which it runs first and requires to pass. The twin's
limit is stated: each loop still has its own simulated drive unit; that ONE unit physically moves both joints, and
that a lock holds a shaft, are not simulated. What is tested is the controller's part.
"""
import contextlib
import io
import sys

with contextlib.redirect_stdout(io.StringIO()):
    from controlspace import control_gateway_selftest as G
from controlspace.custom import control_shared as SH

ok = []
M, GW, BUS, DEV, ST = G.M, G.GW, G.BUS, G.DEV, G.ST
NAMES = ['shoulder-joint', 'elbow-joint']
DEVICE = dict(shoulder=3, elbow=4)
SETTLE = 0.001                  # rad: a selftest choice
SETTLE_N, CONFIRM_N = 10, 20    # periods: selftest choices (50 ms at rest, 100 ms for a step to be confirmed)


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


def bad(fn):
    try:
        fn()
        return ''
    except ValueError as exc:
        return str(exc)


check('the gateway selftest this builds on passes (%d checks)' % len(G.ok), all(G.ok))


class Rig:
    def __init__(self, boot):
        near, far = BUS.pair()
        self.gw = GW.gateway_from_bindings(M, NAMES, near, boot_session=boot)
        self.seg = GW.twin_segment(M, NAMES, far)
        self.link = {ln.state['name']: ln for ln in self.gw.links.values()}
        self.unit = {u.node: u for u in self.seg.drive_units}
        self.sel = SH.SimSelector(['shoulder', 'elbow'], delay=2)
        self.spin(0.1)                                   # the links come ready
        self.su = SH.SharedUnit('box', self.link, self.sel, dict(shoulder=SETTLE, elbow=SETTLE), SETTLE_N, CONFIRM_N)
        self.gw.share(self.su)
        self.n = 0

    def spin(self, seconds):
        for _ in range(int(round(seconds / G.SEND))):
            self.gw.tick()
            self.sel.tick() if hasattr(self, 'sel') else None
            self.seg.pump(G.SEND)

    def cmd(self, loop, **k):
        self.n += 1
        self.gw.receive(DEV.command_frame(self.gw.spec, self.n, ST.command(loop, self.n, **k), device_id=DEVICE[loop]))
        return self.link[loop].report()

    def pos(self, loop):
        return self.unit[5 if loop == 'shoulder' else 6].read()


r = Rig(41)
c0 = r.cmd('shoulder', setpoint=0.4, enable=True)
r.spin(0.3)
f0 = r.su.facts()
check('a shared unit starts on NO joint with every joint locked: a command to either loop is answered rejected-busy '
      'at the gateway, the loop stays off, nothing moves (%.4f rad), and the loop\'s facts say why (%r)'
      % (r.pos('shoulder'), r.link['shoulder'].facts()['held']),
      c0['last_command_result'] == 'rejected-busy' and c0['enable'] is False and abs(r.pos('shoulder')) < 1e-9
      and f0['on'] == '' and f0['phase'] == 'steady' and f0['locked'] == dict(shoulder=True, elbow=True)
      and 'not connected to this joint' in f0['held']['elbow'], (c0, f0))

a1 = r.gw.select('box', 'shoulder')
mid = r.cmd('shoulder', setpoint=0.4, enable=True)
r.spin(0.2)
f1 = r.su.facts()
c1 = r.cmd('shoulder', setpoint=0.4, enable=True)
c1e = r.cmd('elbow', setpoint=0.2, enable=True)
r.spin(1.5)
check('asked for the shoulder, the unit goes to it in order: align, engage, then the UNIT TAKES THE LOAD (the loop on, '
      'holding where the joint is) and only then its lock is released (%s). During the change every command is '
      'refused. After it the shoulder takes commands and moves (%.4f rad for 0.4), and the elbow, still locked, '
      'refuses and stays (%.4f rad)' % (' > '.join(a for a, _l in r.sel.log), r.pos('shoulder'), r.pos('elbow')),
      a1['ok'] and r.sel.log == [('align', 'shoulder'), ('engage', 'shoulder'), ('release-lock', 'shoulder')]
      and mid['last_command_result'] == 'rejected-busy' and f1['on'] == 'shoulder' and f1['phase'] == 'steady'
      and f1['locked'] == dict(shoulder=False, elbow=True) and r.link['shoulder'].state['enable'] is True
      and c1['last_command_result'] == 'applied' and abs(r.pos('shoulder') - 0.4) <= 2e-4
      and c1e['last_command_result'] == 'rejected-busy' and abs(r.pos('elbow')) < 1e-9, (a1, f1, c1, c1e))

r.cmd('shoulder', setpoint=-0.5)
r.spin(0.02)
a2 = r.gw.select('box', 'elbow')
r.spin(1.5)
n0 = len(r.sel.log)
a3 = r.gw.select('box', 'elbow')
frozen = r.cmd('shoulder', setpoint=0.0)
steps = []
for _ in range(60):
    st = r.su.facts()['step']
    if st and (not steps or steps[-1] != st):
        steps.append(st)
    on_during = r.link['shoulder'].state['enable'] if st and st[0] in ('lock', 'confirm-locked') else None
    if on_during is not None:
        held_on = on_during
    r.spin(G.SEND)
f3 = r.su.facts()
c3 = r.cmd('elbow', setpoint=0.2, enable=True)
c3s = r.cmd('shoulder', setpoint=0.1, enable=True)
r.spin(1.0)
check('a joint still moving is not left: the change is refused (%r). At rest it is done in the one safe order, each step '
      'waited for: the shoulder is LOCKED WHILE THE UNIT STILL HOLDS IT, only then is the unit unloaded and '
      'disengaged, aligned and engaged on the elbow, loaded, and the elbow\'s lock released. The shoulder stays where '
      'it was left (%.4f rad) and refuses commands; the elbow now moves (%.4f rad for 0.2)'
      % (a2['why'], r.pos('shoulder'), r.pos('elbow')),
      a2['ok'] is False and 'still moving' in a2['why'] and a3['ok'] and frozen['last_command_result'] == 'rejected-busy'
      and frozen['setpoint'] == -0.5 and held_on is True
      and [s[0] for s in steps] == ['lock', 'confirm-locked', 'unload-unit', 'disengage', 'align', 'engage', 'confirm-engaged',
                                    'hold-with-unit', 'release-lock'][-len(steps):] and len(steps) >= 7
      and r.sel.log[n0:] == [('lock', 'shoulder'), ('disengage', 'shoulder'), ('align', 'elbow'), ('engage', 'elbow'),
                             ('release-lock', 'elbow')]
      and f3['on'] == 'elbow' and f3['locked'] == dict(shoulder=True, elbow=False) and f3['shifts'] == 2
      and c3['last_command_result'] == 'applied' and c3s['last_command_result'] == 'rejected-busy'
      and abs(r.pos('elbow') - 0.2) <= 2e-4 and abs(r.pos('shoulder') + 0.5) <= 2e-4, (a2, steps, r.sel.log[n0:], f3))

# ---- steps that are not confirmed
r2 = Rig(42)
r2.gw.select('box', 'shoulder')
r2.spin(0.3)
r2.cmd('shoulder', setpoint=0.3, enable=True)
r2.spin(1.0)
r2.sel.stuck.add(('lock', 'shoulder'))
r2.gw.select('box', 'elbow')
r2.spin(0.3)
g1 = r2.su.facts()
still = r2.link['shoulder'].state['enable']
c4 = r2.cmd('shoulder', setpoint=0.0)
again = r2.gw.select('box', 'elbow')
check('a lock that does not close ends the change in a fault with the unit STILL ON the old joint and still holding it '
      '(loop on, at %.4f rad): the joint was never let go. Every command and every further change is refused, with the '
      'reason (%r)' % (r2.pos('shoulder'), g1['why']),
      g1['phase'] == 'fault' and "'confirm-locked' of shoulder was not confirmed in 20 periods" in g1['why'] and g1['on'] == 'shoulder'
      and still is True and abs(r2.pos('shoulder') - 0.3) <= 2e-4 and c4['last_command_result'] == 'rejected-busy'
      and again['ok'] is False and g1['engaged'] == 'shoulder', (g1, c4, again))
cl0 = r2.su.clear_fault()
r2.sel.stuck.clear()
r2.sel.act('lock', 'shoulder')
r2.spin(0.05)
cl1 = r2.su.clear_fault()
back = r2.gw.select('box', 'shoulder')
r2.spin(0.3)
c5 = r2.cmd('shoulder', setpoint=0.1)
r2.spin(1.0)
check('a fault is cleared by a person and only when every joint is reported locked (refused before: %r). The unit is '
      'then on the shoulder with the shoulder locked; asking for the shoulder loads the unit and releases the lock, and '
      'it works again (%.4f rad for 0.1)' % (cl0['why'], r2.pos('shoulder')),
      cl0['ok'] is False and cl1['ok'] and back['ok'] and r2.su.facts()['phase'] == 'steady'
      and r2.su.facts()['locked']['shoulder'] is False and c5['last_command_result'] == 'applied'
      and abs(r2.pos('shoulder') - 0.1) <= 2e-4, (cl0, cl1, back, r2.su.facts()))

r3 = Rig(43)
r3.gw.select('box', 'shoulder')
r3.spin(0.3)
r3.cmd('shoulder', setpoint=0.3, enable=True)
r3.spin(1.0)
r3.sel.stuck.add(('engage', 'elbow'))
r3.gw.select('box', 'elbow')
r3.spin(0.6)
g3 = r3.su.facts()
check('an engagement that does not happen, after the unit has left the old joint, ends with the unit on no joint, both '
      'loops off and both joints locked: no joint is free at any moment (%r)' % g3['why'],
      g3['phase'] == 'fault' and "'confirm-engaged' of elbow" in g3['why'] and g3['on'] == ''
      and g3['locked'] == dict(shoulder=True, elbow=True) and r3.link['shoulder'].state['enable'] is False
      and r3.link['elbow'].state['enable'] is False and abs(r3.pos('shoulder') - 0.3) <= 2e-4, g3)

r4 = Rig(44)
r4.gw.select('box', 'shoulder')
r4.spin(0.3)
r4.cmd('shoulder', setpoint=0.3, enable=True)
r4.spin(1.0)
r4.sel.locked['elbow'] = False                       # the elbow's lock opens by itself
r4.spin(0.05)
g4 = r4.su.facts()
check('a selector report that disagrees with what was commanded is a fault in steady state too: the elbow\'s lock found '
      'open while the unit is on the shoulder stops commands, the unit goes on holding the shoulder, and every lock is '
      'asked to close (%r)' % g4['why'],
      g4['phase'] == 'fault' and 'lock of elbow is reported open' in g4['why'] and r4.link['shoulder'].state['enable'] is True
      and ('lock', 'elbow') in r4.sel.log and ('lock', 'shoulder') in r4.sel.log
      and r4.cmd('shoulder', setpoint=0.0)['last_command_result'] == 'rejected-busy', g4)

r5 = Rig(45)
check('nothing is assumed and nothing is shared twice: one joint is not shared; a settle tolerance and the waiting '
      'periods are stated; a selector that reports a lock open at the start is a fault from the first moment; a loop '
      'cannot be behind two shared units; an unknown unit or joint is an answer',
      'one joint is not shared' in bad(lambda: SH.SharedUnit('x', dict(shoulder=r5.link['shoulder']), r5.sel, dict(shoulder=1e-3), 5, 5))
      and 'settle is not stated for: elbow' in bad(lambda: SH.SharedUnit('x', r5.link, r5.sel, dict(shoulder=1e-3), 5, 5))
      and 'whole number of periods' in bad(lambda: SH.SharedUnit('x', r5.link, r5.sel, dict(shoulder=1e-3, elbow=1e-3), 0, 5))
      and 'already behind another shared unit' in bad(lambda: r5.gw.share(SH.SharedUnit('y', r5.link, r5.sel, dict(shoulder=1e-3, elbow=1e-3), 5, 5)))
      and r5.gw.select('nope', 'elbow')['ok'] is False and r5.gw.select('box', 'wrist')['ok'] is False
      and 'box' in r5.gw.facts()['shared'])
open_sel = SH.SimSelector(['shoulder', 'elbow'])
open_sel.locked['elbow'] = False
r6 = Rig(46)
su6 = SH.SharedUnit('z', r6.link, open_sel, dict(shoulder=1e-3, elbow=1e-3), 5, 5)
check('a selector that reports a lock open at the start is a fault from the first moment', su6.facts()['phase'] == 'fault'
      and 'every joint must be locked' in su6.facts()['why'] and su6.request('elbow')['ok'] is False)

r7 = Rig(47)
r7.gw.select('box', 'shoulder')
r7.spin(0.3)
r7.cmd('shoulder', setpoint=0.3, enable=True)
r7.spin(1.0)
t0 = r7.su.facts()['takes_commands']
off = r7.cmd('shoulder', enable=False)               # a stop from above: the loop of the engaged joint switched off
r7.spin(0.2)
g7 = r7.su.facts()
c7 = r7.cmd('shoulder', setpoint=0.0, enable=True)
a7 = r7.gw.select('box', 'shoulder')
r7.spin(0.3)
c8 = r7.cmd('shoulder', setpoint=0.1)
r7.spin(1.0)
check('a joint is never left unlocked with nothing holding it: when the loop of the engaged joint is switched off, its '
      'lock is closed at once (%r), commands are refused, and no joint takes commands. Asking for the joint again loads '
      'the unit where the joint stands, opens the lock, and it moves again (%.4f rad for 0.1). That is not counted as '
      'a change of joint (%d)' % (g7['held']['shoulder'], r7.pos('shoulder'), r7.su.facts()['shifts']),
      t0 == 'shoulder' and off['last_command_result'] == 'applied' and g7['phase'] == 'steady' and g7['on'] == 'shoulder'
      and g7['takes_commands'] == '' and g7['locked'] == dict(shoulder=True, elbow=True)
      and 'stopped holding this joint' in g7['held']['shoulder'] and c7['last_command_result'] == 'rejected-busy'
      and a7['ok'] and r7.su.facts()['takes_commands'] == 'shoulder' and c8['last_command_result'] == 'applied'
      and abs(r7.pos('shoulder') - 0.1) <= 2e-4 and r7.su.facts()['shifts'] == 1, (g7, c7, a7, r7.su.facts()))


def unload(boot, lose):
    """Shoulder loaded and moved, then a change to the elbow; lose=True: the shoulder unit never hears its DISABLE.
    -> what the selector did while the shoulder unit's bridge was closed or its DISABLE not yet answered, the facts."""
    r = Rig(boot)
    r.gw.select('box', 'shoulder')
    r.spin(0.3)
    r.cmd('shoulder', setpoint=0.4, enable=True)
    r.spin(0.5)
    u5, ln = r.unit[5], r.link['shoulder']
    if lose:
        hear = u5.send
        u5.send = lambda f, h=hear: [] if (f[0] == GW.CAN.ID_MGMT + 5 and f[1][0] == GW.CAN.CMD_DISABLE) else h(f)
    n, k = len(r.sel.log), len(ln.acks)
    r.gw.select('box', 'elbow')
    early, moves = [], []
    for _ in range(60):                      # 0.3 s in 5 ms periods: a selftest choice, the change takes about 15
        r.spin(G.SEND)
        acked = any(a['command'] == GW.CAN.CMD_DISABLE and a['result'] == 'ok' for a in ln.acks[k:])       # an answer to THIS change's DISABLE
        for a in r.sel.log[n:]:
            moves.append(a[0])
            if a[0] in ('disengage', 'align', 'engage') and (u5.bridge or not acked):
                early.append((a[0], a[1], u5.bridge, acked))
        n = len(r.sel.log)
    return early, moves, r.su.facts(), u5.bridge


early0, moves0, h0, _b0 = unload(48, False)
early1, moves1, h1, bridge1 = unload(49, True)
check('the drive unit is unloaded only when it SAYS so: changing from the shoulder to the elbow, the selector disengages '
      'only after the shoulder unit has answered its DISABLE ok (%d selector moves done before that, of %s), and the change '
      'ends on the elbow (%r). With that DISABLE lost the unit is never disengaged with its bridge closed (%d early moves, '
      'selector: %s): the change ends in a fault with the unit still on the shoulder (%r, %r)'
      % (len(early0), ' > '.join(moves0), h0['on'], len(early1), ' > '.join(moves1) or 'nothing', h1['on'], h1['why']),
      early0 == [] and 'disengage' in moves0 and h0['on'] == 'elbow' and h0['phase'] == 'steady'
      and early1 == [] and 'disengage' not in moves1 and h1['phase'] == 'fault' and h1['on'] == 'shoulder'
      and h1['engaged'] == 'shoulder', (early0, moves0, h0, early1, moves1, h1, bridge1))


def main():
    print('%d/%d checks passed' % (sum(ok), len(ok)))
    return 0 if all(ok) else 1


if __name__ == '__main__':
    sys.exit(main())
