"""Selftest of the symbolic orchestrator (ao-6, second part): a step plan carried out by two classical device agents
behind their shields, end to end to two simulated drive units over the gateway and the bus; and what a stop does to the
rest of the plan. Host only.
From modules/:  PYTHONPATH=.:.. python3 -m assembly_orchestrator.ao_plan_selftest
"""
import contextlib
import io
import sys

with contextlib.redirect_stdout(io.StringIO()):
    from controlspace import control_gateway_selftest as G
from assembly_orchestrator.custom import ao_composite as CO
from assembly_orchestrator.custom import ao_loops as AL
from assembly_orchestrator.custom import ao_plan as AP
from controlspace.custom import control_actions as AC
from grpcbridge.custom import wire_ref

ok = []
M, GW, BUS, DEV = G.M, G.GW, G.BUS, G.DEV
SEND = G.SEND
PERIOD = 4 * SEND                 # the agents decide every 4th send period (a selftest choice)
RATE = 1.0                        # rad/s: a selftest choice, well inside the drive unit's speed limit
TOL = 1.5e-4                      # rad: the gateway selftest's own measure of "there"
DEVICES = dict(upper='shoulder-joint', fore='elbow-joint')       # two devices of one drive unit each, for the test
LOOP = dict(upper='shoulder', fore='elbow')
POL = AL.policy(4 * SEND, {k: 'stop' for k in CO.EVENT_KINDS})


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

# ---- the plan as data
S = lambda name, device, goal, after=(): dict(name=name, device=device, goal={LOOP[device]: goal}, after=list(after))
PLAN = [S('raise', 'upper', 0.5), S('bend', 'fore', -0.4), S('settle', 'upper', 0.2, after=['raise', 'bend']),
        S('straighten', 'fore', 0.0, after=['bend'])]
check('a step plan is checked before anything moves: a name used twice, a step with no device, an `after` that names '
      'no step and a plan that waits on itself are refused; what a stop does must be stated',
      'its own name' in bad(lambda: AP.plan([S('a', 'upper', 0.1), S('a', 'fore', 0.1)]))
      and 'names its device' in bad(lambda: AP.plan([dict(name='a', goal=dict(x=1.0))]))
      and 'is not a step' in bad(lambda: AP.plan([S('a', 'upper', 0.1, after=['z'])]))
      and 'waits on itself: a > b > a' in bad(lambda: AP.plan([S('a', 'upper', 0.1, after=['b']), S('b', 'fore', 0.1, after=['a'])]))
      and 'state on_stop' in bad(lambda: AP.Orchestrator(PLAN, '')) and 'at least one' in bad(lambda: AP.plan([])))
o = AP.Orchestrator(PLAN, 'halt_all')
first = [s['name'] for s in o.ready()]
o.started('raise')
o.started('bend')
mid = [s['name'] for s in o.ready()]
o.finished('bend')
after_bend = [s['name'] for s in o.ready()]
check('steps on different devices start together (%s); one device runs one step at a time; a step waits for all it '
      'comes after: with `bend` done, `straighten` may start but `settle` still waits for `raise`; a step that is '
      'not ready cannot be started' % ', '.join(first),
      first == ['raise', 'bend'] and mid == [] and after_bend == ['straighten'] and 'not ready' in bad(lambda: o.started('settle'))
      and 'not running' in bad(lambda: o.finished('settle')), (first, mid, after_bend))


class Rig:
    """Two simulated drive units behind one gateway; one agent and one shield per device; the orchestrator above."""

    def __init__(self, boot, on_stop):
        self.near, self.far = BUS.pair()
        names = list(DEVICES.values())
        self.gw = GW.gateway_from_bindings(M, names, self.near, boot_session=boot)
        self.seg = GW.twin_segment(M, names, self.far)
        self.sp = {d: AC.space(M, [b]) for d, b in DEVICES.items()}
        self.agent = {d: AL.MoveAgent(self.sp[d], {LOOP[d]: RATE}, PERIOD, {LOOP[d]: TOL}) for d in DEVICES}
        loops = {l['loop']: l['device_id'] for d in DEVICES for l in self.sp[d]['loops']}
        self.dev, self.ids = loops, {v: k for k, v in loops.items()}
        self.parser, self.reports, self.heard, self.t = DEV.new_parser(), {}, {}, 0.0
        self.next_id, self.seq = {n: 1 for n in loops}, 0
        self.orch = AP.Orchestrator(PLAN, on_stop)
        self.doing, self.times = {}, {}

    def pump(self, n=1):
        for _ in range(n):
            for _mt, d, _seq, payload, _ver in self.parser.feed(self.gw.tick()):
                self.reports[self.ids[d]] = wire_ref.decode(self.gw.spec, payload)[2]
                self.heard[self.ids[d]] = self.t
            self.seg.pump(SEND)
            self.t += SEND

    def send(self, device, checked):
        for cmd in AL.to_commands(self.sp[device], checked, self.next_id):
            self.seq += 1
            self.next_id[cmd['name']] += 1
            self.gw.receive(DEV.command_frame(self.gw.spec, self.seq, cmd, device_id=self.dev[cmd['name']]))

    def decide(self):
        for s in self.orch.ready():
            self.agent[s['device']].skill(s['goal'])
            self.orch.started(s['name'])
            self.doing[s['device']] = s['name']
            self.times[s['name']] = [self.t, None]
        ages = {n: self.t - self.heard[n] for n in self.heard}
        for device in list(self.doing):
            step = self.doing[device]
            act, state = self.agent[device].step(self.reports)
            checked = AL.shield(self.sp[device], act, self.reports, ages, (), POL)
            self.send(device, checked)
            if not checked['passed']:
                self.agent[device].halted()
                del self.doing[device]
                self.times[step][1] = self.t
                for other in self.orch.stopped(step, '; '.join(checked['why'])):
                    self.agent[other['device']].halted()
                    self.send(other['device'], AL.stop(self.sp[other['device']], ['halted with the plan']))
                    self.doing.pop(other['device'], None)
                    self.times[other['name']][1] = self.t
            elif state['done']:
                self.orch.finished(step)
                del self.doing[device]
                self.times[step][1] = self.t
        self.pump(int(round(PERIOD / SEND)))

    def run(self, seconds, until=None):
        for _ in range(int(round(seconds / PERIOD))):
            self.decide()
            if self.orch.outcome()['over'] or (until and until(self)):
                break
        return self.orch.outcome()


# ---- the whole plan
r = Rig(41, 'halt_all')
r.pump(20)
out = r.run(6.0)
T = r.times
check('the plan is carried out end to end on two simulated drive units: `raise` and `bend` run together from %.2f s, '
      '`straighten` starts when `bend` is done (%.2f s) and `settle` only when both are (%.2f s, with `raise` done at '
      '%.2f s); all four done at %.2f s, shoulder at %.4f rad and elbow at %.4f rad'
      % (T['raise'][0], T['straighten'][0], T['settle'][0], T['raise'][1], r.t, r.reports['shoulder']['measurement'],
         r.reports['elbow']['measurement']),
      out['complete'] and out['over'] and out['done'] == ['raise', 'bend', 'settle', 'straighten'] and T['raise'][0] == T['bend'][0]
      and T['straighten'][0] >= T['bend'][1] and T['settle'][0] >= max(T['raise'][1], T['bend'][1])
      and abs(r.reports['shoulder']['measurement'] - 0.2) <= TOL and abs(r.reports['elbow']['measurement']) <= TOL, (out, T))


def lose_elbow(on_stop, boot):
    rig = Rig(boot, on_stop)
    rig.pump(20)
    rig.run(0.2, until=lambda x: False)
    rig.seg.unplug(6)                                  # the elbow's cable, with `raise` and `bend` both under way
    return rig, rig.run(6.0)


h, oh = lose_elbow('halt_all', 42)
h.pump(8)
check('a stop under `halt_all`: the elbow is unplugged while `raise` and `bend` are both under way. `bend` is stopped '
      'by its shield (%s), `raise` is halted with the plan though its own drive unit is fine, the two later steps are '
      'blocked, and the shoulder reports enabled off at %.3f rad, short of its 0.5 rad goal'
      % (oh['stopped']['bend'], h.reports['shoulder']['measurement']),
      oh['over'] and not oh['complete'] and list(oh['stopped']) == ['bend'] and 'elbow' in oh['stopped']['bend']
      and list(oh['halted']) == ['raise'] and sorted(oh['blocked']) == ['settle', 'straighten'] and oh['done'] == []
      and h.reports['shoulder']['enable'] is False and h.reports['shoulder']['measurement'] < 0.5 - 10 * TOL, oh)
c, oc = lose_elbow('continue_independent', 43)
check('the same loss under `continue_independent`: `raise` does not depend on the elbow and is carried through '
      '(shoulder at %.4f rad); `settle` and `straighten` both come after `bend` and are blocked, each with the step '
      'that blocked it. Either way the outcome is kept in full, the stop\'s reason included'
      % c.reports['shoulder']['measurement'],
      oc['over'] and not oc['complete'] and oc['done'] == ['raise'] and list(oc['stopped']) == ['bend'] and oc['halted'] == {}
      and oc['blocked'] == dict(settle="it comes after 'bend', which stopped", straighten="it comes after 'bend', which stopped")
      and abs(c.reports['shoulder']['measurement'] - 0.5) <= TOL, oc)
chain = AP.Orchestrator([S('a', 'upper', 0.1), S('b', 'fore', 0.1, after=['a']), S('c', 'upper', 0.2, after=['b']),
                         S('d', 'fore', 0.3)], 'continue_independent')
chain.started('a')
chain.started('d')
chain.stopped('a', 'selftest')
oc2 = chain.outcome()
check('blocking follows the chain: with `a` stopped, `b` (after a) and `c` (after b) are both blocked, `c` because '
      '`b` is; `d`, on the other device and after nothing, keeps running and the plan is not over',
      oc2['blocked'] == dict(b="it comes after 'a', which stopped", c="it comes after 'b', which is blocked")
      and oc2['running'] == ['d'] and oc2['over'] is False, oc2)

# ---- shared places: takes / frees
T = lambda name, dev, after=(), takes=(), frees=(): dict(name=name, device=dev, goal={'j': 0.1}, after=list(after), takes=list(takes), frees=list(frees))
sh = AP.Orchestrator([T('L in', 'left', takes=['dock']), T('L work', 'left', ['L in']), T('L out', 'left', ['L work'], frees=['dock']),
                      T('R in', 'right', takes=['dock']), T('R out', 'right', ['R in'], frees=['dock'])], 'continue_independent')
first = [s['name'] for s in sh.ready()]
sh.started('L in')
while_held = [s['name'] for s in sh.ready()]
sh.finished('L in')
sh.started('L work')
sh.finished('L work')
still = ([s['name'] for s in sh.ready()], dict(sh.held))
sh.started('L out')
sh.finished('L out')
freed = ([s['name'] for s in sh.ready()], dict(sh.held))
dead = AP.Orchestrator([T('L a', 'left', takes=['A']), T('L b', 'left', ['L a'], takes=['B']), T('R b', 'right', takes=['B']),
                        T('R a', 'right', ['R b'], takes=['A'])], 'continue_independent')
for n in ('L a', 'R b'):
    dead.started(n)
for n in ('L a', 'R b'):
    dead.finished(n)
od = dead.outcome()
stop = AP.Orchestrator([T('L in', 'left', takes=['dock']), T('R in', 'right', takes=['dock'])], 'continue_independent')
stop.started('L in')
stop.stopped('L in', 'selftest')
os_ = stop.outcome()
check('SHARED PLACES: a step may take and free names. Two devices both ready to take the dock: only the first in the plan\'s order '
      'is given it (%s). The left device holds it over three steps, from the start of the one that takes it to the end of the one '
      'that frees it, and the right device\'s step is not ready until then. Two devices that each hold what the other needs next '
      'are told as STUCK, each with what it waits for ("%s"), so the plan shows that on paper. A stopped step frees nothing (the '
      'device is still there): what waits on its place is stuck and says so. Freeing what is not held is refused'
      % (', '.join(first), od['stuck'].get('L b', '')),
      first == ['L in'] and while_held == [] and still == (['L out'], {'dock': 'left'}) and freed == (['R in'], {})
      and od['over'] and not od['complete'] and sorted(od['stuck']) == ['L b', 'R a'] and "'B', which device 'right' holds" in od['stuck']['L b']
      and od['held'] == dict(A='left', B='right') and os_['held'] == {'dock': 'left'} and 'R in' in os_['stuck']
      and 'does not hold' in bad(lambda: (lambda o_: (o_.started('x'), o_.finished('x')))(AP.Orchestrator([T('x', 'left', frees=['dock'])], 'halt_all')))
      and 'each once' in bad(lambda: AP.plan([T('x', 'left', takes=['a', 'a'])])), (first, while_held, still, freed, od, os_))

# ---- a plan's own mistakes with places, and races (found by random two-arm plans, 2026-12-30)
fr = AP.Orchestrator([T('x', 'left', frees=['dock'])], 'halt_all')
both = AP.plan([T('L in', 'left', takes=['dock']), T('L out', 'left', ['L in'], frees=['dock']),
                T('R in', 'right', takes=['dock']), T('R out', 'right', ['R in'], frees=['dock'])])
told = AP.plan([T('L in', 'left', takes=['dock']), T('L out', 'left', ['L in'], frees=['dock']),
                T('R in', 'right', ['L out'], takes=['dock']), T('R out', 'right', ['R in'], frees=['dock'])])
check('a step that frees a place its device does not hold is known to be wrong when it STARTS, before anything moves ("%s"), not '
      'when it is done and cannot free; a step that takes and frees the same place is not wrong. A RACE is told: two arms that '
      'both take the dock with nothing in the plan saying who is first (%s) get it in the order they happen to be ready, which '
      'paper and world need not share; with one put after the other there is no race'
      % (fr.wrong('x'), '; '.join("'%s': %s or %s" % (r['place'], r['a'], r['b']) for r in AP.races(both))),
      'does not hold' in fr.wrong('x') and AP.Orchestrator([T('y', 'left', takes=['dock'], frees=['dock'])], 'halt_all').wrong('y') == ''
      and AP.races(both) == [dict(place='dock', a='L in', b='R in')] and AP.races(told) == []
      and AP.before(told)['R out'] == {'R in', 'L out', 'L in'}, (fr.wrong('x'), AP.races(both), AP.before(told)))

# ---- found by an independent review: a device whose step stopped got its next step; a refused step kept its places
ci = AP.Orchestrator([T('A1', 'A'), T('A2', 'A'), T('B1', 'B')], 'continue_independent')      # A2 does not say it comes after A1
ci.started('A1')
ci.stopped('A1', 'fault: selftest')
after_stop = [s['name'] for s in ci.ready()]
rf = AP.Orchestrator([T('A1', 'A', takes=['dock'], frees=['nothing held']), T('B1', 'B', takes=['dock'], frees=['dock'])], 'continue_independent')
rf.refused('A1', 'refused: ' + rf.wrong('A1'))
check('under `continue_independent` a device whose step STOPPED is given nothing more, even where the plan does not say its next '
      'step comes after (ready after A1 stopped: %s; A2 is blocked: "%s"): it is not where the plan thinks it is. A step refused '
      'before it starts (`refused`) takes no shared place: the dock is held by %s and the other arm\'s step is ready (%s); '
      '`refused` on a step that is not ready is an error'
      % (after_stop, ci.outcome()['blocked'].get('A2'), rf.outcome()['held'].get('dock', 'nobody'), [s['name'] for s in rf.ready()]),
      after_stop == ['B1'] and "its device 'A' stopped at 'A1'" in ci.outcome()['blocked']['A2'] and rf.outcome()['held'] == {}
      and [s['name'] for s in rf.ready()] == ['B1'] and rf.outcome()['stopped'].keys() == {'A1'}
      and 'not ready' in bad(lambda: rf.refused('A1', 'again')), (after_stop, ci.outcome(), rf.outcome()))

# ---- found by an independent review (2026-12-30): a path of no poses or one passed, and ao_envelope divided by zero
PATH = lambda poses: [dict(name='p', device='arm', kind='path', goal=dict(poses=poses, seconds=1.0, profile='smooth'))]
p_none, p_one = bad(lambda: AP.plan(PATH([]))), bad(lambda: AP.plan(PATH([dict(a=0.0)])))
p_two = bad(lambda: AP.plan(PATH([dict(a=0.0), dict(a=0.5)])))
check('a PATH states at least two poses, the first where the arm already is (the arm scene\'s follow asks the same): a path of no '
      'poses is refused before anything moves ("%s"), and so is one of one pose; a path of two poses is a plan ("%s")'
      % (p_none[:90], p_two or 'no refusal'),
      'at least two poses' in p_none and 'at least two poses' in p_one and p_two == '', (p_none, p_one, p_two))


def main():
    print('%d/%d checks passed' % (sum(ok), len(ok)))
    return 0 if all(ok) else 1


if __name__ == '__main__':
    sys.exit(main())
