"""Selftest of a step plan on an arm whose two joints share ONE drive unit: from the mount rows (robot_mounts) to a
shared unit on the gateway (controlspace), to a plan in which every move on a locked joint is preceded by a SELECT
step (ao_plan.with_selects), carried out by a MoveAgent and a SelectAgent behind the shield. Host only.
From modules/:  PYTHONPATH=.:.. python3 -m assembly_orchestrator.ao_shared_selftest

Builds on robot_mounts.mount_control_selftest (rows, rig), which it runs first and requires to pass. The twin's limit
is stated there and holds here: each loop still has its own simulated drive unit, and a lock does not physically
hold a shaft. What is tested is the order of things and every refusal.
Goals are in the LOOPS' units (the unit's output shaft, rad): with a ratio through the selector the axis turns less.
Commanding such an arm in axis angles (robot_mounts arm_map) is not wired in yet.
"""
import contextlib
import io
import sys

with contextlib.redirect_stdout(io.StringIO()):
    from robot_mounts import mount_control_selftest as R
from assembly_orchestrator.custom import ao_composite as CO
from assembly_orchestrator.custom import ao_loops as AL
from assembly_orchestrator.custom import ao_plan as AP
from controlspace.custom import control_actions as AC
from grpcbridge.custom import wire_ref

ok = []
G, M, UNIT = R.G, R.M, R.UNIT
DEV, SEND = G.DEV, G.SEND
PERIOD = 4 * SEND                 # the agents decide every 4th send period (a selftest choice)
RATE = 1.0                        # rad/s: a selftest choice
TOL = 1.5e-4                      # rad: the gateway selftest's own measure of "there"
PATIENCE = 50                     # decision periods a refused select is asked again (a selftest choice: 1 s)
POL = AL.policy(4 * SEND, {k: 'stop' for k in CO.EVENT_KINDS})
ARM = 'arm'                       # ONE device: both loops belong to one agent


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


def bad(fn):
    try:
        fn()
        return ''
    except ValueError as exc:
        return str(exc)


check('the mount-control selftest this builds on passes (%d checks)' % len(R.ok), all(R.ok))

S = lambda name, loop, goal, after=(): dict(name=name, device=ARM, goal={loop: goal}, after=list(after))
MOVES = [S('raise', 'shoulder', 0.3), S('bend', 'elbow', -0.2), S('settle', 'shoulder', 0.1, after=['bend'])]
SHARED0 = {UNIT: dict(device=ARM, loops=['elbow', 'shoulder'], takes_commands='')}

# ---- the plan as data
full = AP.with_selects(MOVES, SHARED0)
on_shoulder = AP.with_selects(MOVES, {UNIT: dict(SHARED0[UNIT], takes_commands='shoulder')})
both = [S('raise', 'shoulder', 0.3), dict(name='both', device=ARM, goal=dict(shoulder=0.1, elbow=0.1))]
late = AP.with_selects([S('settle', 'shoulder', 0.1, after=['bend']), S('bend', 'elbow', -0.2)], SHARED0)
check('a plan of moves gets a SELECT step before every move on a joint its shared drive unit is not on, and the steps '
      'on that unit are chained so the unit is where the plan says: %s. With the unit already on the shoulder the '
      'first select is not needed (%d steps). A step listed before one it comes after is put behind it'
      % (' > '.join(s['name'] for s in full), len(on_shoulder)),
      [(s['name'], s['kind'], s['after']) for s in full] == [
          ("select shoulder for 'raise'", 'select', []), ('raise', 'move', ["select shoulder for 'raise'"]),
          ("select elbow for 'bend'", 'select', ['raise']), ('bend', 'move', ["select elbow for 'bend'"]),
          ("select shoulder for 'settle'", 'select', ['bend']), ('settle', 'move', ['bend', "select shoulder for 'settle'"])]
      and full[2]['goal'] == dict(unit=UNIT, loop='elbow') and [s['name'] for s in on_shoulder][:2] == ['raise', "select elbow for 'bend'"]
      and on_shoulder[0]['after'] == [] and len(on_shoulder) == 5
      and [s['name'] for s in late] == ["select elbow for 'bend'", 'bend', "select shoulder for 'settle'", 'settle'], full)
check('refused before anything moves: two joints of one shared unit in one move; a step on another device than the '
      'unit\'s; a unit with one loop, or with no device; a loop behind two units; a select that names no such unit; a '
      'step of an unknown kind',
      'one joint of a shared unit moves at a time' in bad(lambda: AP.with_selects(both, SHARED0))
      and "belongs to device 'arm'" in bad(lambda: AP.with_selects([dict(name='a', device='other', goal=dict(elbow=0.1))], SHARED0))
      and 'nothing is shared' in bad(lambda: AP.with_selects(MOVES, {UNIT: dict(device=ARM, loops=['elbow'])}))
      and 'does not state its device' in bad(lambda: AP.with_selects(MOVES, {UNIT: dict(loops=['elbow', 'shoulder'])}))
      and 'behind two shared units' in bad(lambda: AP.with_selects(MOVES, dict(SHARED0, other=dict(device=ARM, loops=['elbow', 'wrist']))))
      and 'not a shared unit with that loop' in bad(lambda: AP.with_selects(
          [dict(name='s', device=ARM, kind='select', goal=dict(unit='nope', loop='elbow'))], SHARED0))
      and 'it is one of move, select' in bad(lambda: AP.plan([dict(name='s', device=ARM, kind='jump', goal=dict(a=1))]))
      and "a select's goal is dict(unit, loop)" in bad(lambda: AP.plan([dict(name='s', device=ARM, kind='select', goal=dict(unit='u'))])))


class Rig:
    """Two loops behind one gateway and ONE shared unit built from the mount rows; one MoveAgent and one SelectAgent
    for the device, behind its shield; the orchestrator above."""

    def __init__(self, boot, steps, on_stop='halt_all', selects=True):
        self.r = R.Rig(boot)
        self.gw, self.seg, self.sel = self.r.gw, self.r.seg, self.r.sel
        self.su = self.r.share()[UNIT]['unit']
        self.sp = AC.space(M, R.NAMES)
        self.dev = {l['loop']: l['device_id'] for l in self.sp['loops']}
        self.ids = {v: k for k, v in self.dev.items()}
        self.mover = AL.MoveAgent(self.sp, dict(shoulder=RATE, elbow=RATE), PERIOD, dict(shoulder=TOL, elbow=TOL))
        self.selector = AL.SelectAgent(PATIENCE)
        self.parser, self.reports, self.heard, self.t = DEV.new_parser(), {}, {}, 0.0
        self.next_id, self.seq = {n: 1 for n in self.dev}, 0
        self.pump(20)
        self.steps = AP.with_selects(steps, self.shared()) if selects else steps
        self.orch = AP.Orchestrator(self.steps, on_stop)
        self.doing, self.results, self.order = None, [], []

    def shared(self):
        return {n: dict(f, device=ARM) for n, f in self.gw.facts()['shared'].items()}

    def pump(self, n=1):
        for _ in range(n):
            for _mt, d, _seq, payload, _ver in self.parser.feed(self.gw.tick()):
                self.reports[self.ids[d]] = wire_ref.decode(self.gw.spec, payload)[2]
                self.heard[self.ids[d]] = self.t
            self.sel.tick()
            self.seg.pump(SEND)
            self.t += SEND

    def send(self, checked):
        for cmd in AL.to_commands(self.sp, checked, self.next_id):
            self.seq += 1
            self.next_id[cmd['name']] += 1
            self.gw.receive(DEV.command_frame(self.gw.spec, self.seq, cmd, device_id=self.dev[cmd['name']]))
            self.results.append((cmd['name'], self.gw.links[self.dev[cmd['name']]].state['last_command_result']))

    def decide(self):
        if self.doing is None:
            for s in self.orch.ready():
                self.orch.started(s['name'])
                self.order.append(s['name'])
                locked = AP.not_engaged(s, self.shared())
                if locked:                                  # a move on a locked joint is stopped, not left to hang
                    self.orch.stopped(s['name'], '; '.join(locked))
                    continue
                (self.selector if s['kind'] == 'select' else self.mover).skill(s['goal'])
                self.doing = s
        s = self.doing
        if s is not None and s['kind'] == 'select':
            st = self.selector.step(self.gw.select, self.shared())
            if st['stopped']:
                self.selector.halted()
                self.orch.stopped(s['name'], st['why'])
                self.doing = None
            elif st['done']:
                self.orch.finished(s['name'])
                self.doing = None
        elif s is not None:
            ages = {n: self.t - self.heard[n] for n in self.heard}
            act, state = self.mover.step(self.reports)
            checked = AL.shield(self.sp, act, self.reports, ages, (), POL)
            self.send(checked)
            if not checked['passed']:
                self.mover.halted()
                self.orch.stopped(s['name'], '; '.join(checked['why']))
                self.doing = None
            elif state['done']:
                self.orch.finished(s['name'])
                self.doing = None
        self.pump(int(round(PERIOD / SEND)))

    def run(self, seconds, until=None):
        for _ in range(int(round(seconds / PERIOD))):
            self.decide()
            if self.orch.outcome()['over'] or (until and until(self)):
                break
        return self.orch.outcome()


# ---- the whole plan, from the rows
r = Rig(61, MOVES)
out = r.run(12.0)
f = r.su.facts()
check('from the mount rows to motion: the plan runs select, move, select, move, select, move on ONE device (%s); all six '
      'steps done at %.2f s with %d changes of joint; the shoulder ends at %.4f rad (0.1) and the elbow at %.4f rad '
      '(-0.2), the unit on the shoulder and the elbow locked. Every command the plan sent was applied: none was ever '
      'asked of a locked joint (%d commands)'
      % (' > '.join(r.order), r.t, f['shifts'], r.reports['shoulder']['measurement'], r.reports['elbow']['measurement'], len(r.results)),
      out['complete'] and r.order == [s['name'] for s in r.steps] and len(r.order) == 6 and f['shifts'] == 3
      and abs(r.reports['shoulder']['measurement'] - 0.1) <= TOL and abs(r.reports['elbow']['measurement'] + 0.2) <= TOL
      and f['takes_commands'] == 'shoulder' and f['locked'] == dict(shoulder=False, elbow=True)
      and r.results and all(res == 'applied' for _n, res in r.results), (out, f, [x for x in r.results if x[1] != 'applied'][:3]))

# ---- a plan made without the select steps
n = Rig(62, MOVES, selects=False)
on = n.run(3.0)
check('the same moves WITHOUT select steps do not hang and move nothing: the first move is stopped at once with the '
      'reason (%r), the rest are blocked, no command was sent' % on['stopped'].get('raise'),
      on['over'] and not on['complete'] and 'shoulder is locked' in on['stopped'].get('raise', '') and "taking commands on no joint" in on['stopped']['raise']
      and sorted(on['blocked']) == ['bend', 'settle'] and n.results == []
      and abs(n.reports['shoulder']['measurement']) < 1e-9, on)

# ---- a lock that does not close during the plan
k = Rig(63, MOVES)
k.sel.stuck.add(('lock', 'shoulder'))
ok_ = k.run(12.0)
k.pump(8)
fk = k.su.facts()
check('a lock that does not close stops the plan at its select step with the unit\'s own words (%r): `raise` is done, '
      '`bend` and what follows are blocked, and the unit is still on the shoulder and still holding it (loop on, at %.4f rad)'
      % (ok_['stopped'].get("select elbow for 'bend'"), k.reports['shoulder']['measurement']),
      ok_['over'] and ok_['done'] == ["select shoulder for 'raise'", 'raise']
      and "'confirm-locked' of shoulder was not confirmed" in ok_['stopped'].get("select elbow for 'bend'", '')
      and sorted(ok_['blocked']) == ['bend', "select shoulder for 'settle'", 'settle'] and fk['phase'] == 'fault' and fk['on'] == 'shoulder'
      and k.reports['shoulder']['enable'] is True and abs(k.reports['shoulder']['measurement'] - 0.3) <= TOL, (ok_, fk))

# ---- a stop from the shield during a move on the engaged joint
x = Rig(64, MOVES)
x.run(12.0, until=lambda rig: rig.doing is not None and rig.doing['name'] == 'bend' and rig.reports['elbow']['measurement'] < -0.05)
x.seg.unplug(6)                                     # the elbow's drive unit goes silent in mid-move
ox = x.run(6.0)
x.pump(20)
fx = x.su.facts()
check('a stop from the shield in mid-move leaves no joint free: the elbow\'s unit goes silent, `bend` is stopped (%s), '
      'the device\'s loops go off, and the shared unit closes the elbow\'s lock by itself; both joints are locked and no '
      'joint takes commands' % ox['stopped'].get('bend'),
      ox['over'] and 'elbow' in ox['stopped'].get('bend', '') and fx['locked'] == dict(shoulder=True, elbow=True)
      and fx['takes_commands'] == '' and fx['on'] == 'elbow' and ('lock', 'elbow') in x.sel.log
      and x.gw.links[4].state['enable'] is False, (ox, fx))

# ---- the select agent by itself
sa = AL.SelectAgent(2)
sa.skill(dict(unit='u', loop='a'))
no = lambda unit, loop: dict(ok=False, why='b is still moving')
steady = dict(u=dict(phase='steady', takes_commands='b', why=''))
tries = [sa.step(no, steady) for _ in range(3)]
sb = AL.SelectAgent(2)
sb.skill(dict(unit='u', loop='b'))
check('the select agent: a request refused is asked again for the stated number of periods and then is a stop with the '
      'reason (%r); a unit already taking commands on the joint is done without asking; an unknown unit, a unit in '
      'fault and a missing skill are stops; patience is stated' % tries[2]['why'],
      [t['stopped'] for t in tries] == [False, False, True] and 'refused for 2 periods: b is still moving' in tries[2]['why']
      and sb.step(None, steady) == dict(done=True, stopped=False, why='already on b')
      and sa.step(no, {})['stopped'] and 'in fault: jam' in sa.step(no, dict(u=dict(phase='fault', why='jam')))['why']
      and AL.SelectAgent(1).step(no, steady)['stopped'] and 'whole number' in bad(lambda: AL.SelectAgent(0))
      and 'names its unit' in bad(lambda: sa.skill(dict(unit='u'))), tries)


def main():
    print('%d/%d checks passed' % (sum(ok), len(ok)))
    return 0 if all(ok) else 1


if __name__ == '__main__':
    sys.exit(main())
