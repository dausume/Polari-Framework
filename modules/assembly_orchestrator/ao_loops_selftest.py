"""Selftest of the composite's device side on the Control Space's loops (ao-6, first part): a classical device agent
and the shield, end to end to two simulated drive units over the gateway and the bus. Host only.
From modules/:  PYTHONPATH=.:.. python3 -m assembly_orchestrator.ao_loops_selftest

Builds on the rows and the bus of controlspace.control_gateway_selftest, which it runs first and requires to pass.
"""
import contextlib
import io
import sys

with contextlib.redirect_stdout(io.StringIO()):
    from controlspace import control_gateway_selftest as G
from assembly_orchestrator.custom import ao_composite as CO
from assembly_orchestrator.custom import ao_loops as AL
from controlspace.custom import control_actions as AC
from grpcbridge.custom import wire_ref

ok = []
M, GW, BUS, DEV = G.M, G.GW, G.BUS, G.DEV
NAMES = ['shoulder-joint', 'elbow-joint']
SEND = G.SEND
PERIOD = 4 * SEND                 # the agent decides every 4th send period (a selftest choice)
RATE = 1.0                        # rad/s: a selftest choice, well inside the drive unit's speed limit
TOL = 1.5e-4                      # rad: the gateway selftest's own measure of "there"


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

ALL_STOP = {k: 'stop' for k in CO.EVENT_KINDS}
pol = AL.policy(stale_after_s=4 * SEND, on_event=ALL_STOP)
check('the shield\'s policy is stated in full: how long a loop may be silent, and a response to EVERY event kind '
      '(%s). A kind left out, a response that is neither stop nor pass, and no silence limit are refused'
      % ', '.join(sorted(CO.EVENT_KINDS)),
      'missing: force_mismatch' in bad(lambda: AL.policy(0.02, {k: 'stop' for k in CO.EVENT_KINDS if k != 'force_mismatch'}))
      and 'must be one of' in bad(lambda: AL.policy(0.02, dict(ALL_STOP, new_object='slow')))
      and 'not an event kind' in bad(lambda: AL.policy(0.02, dict(ALL_STOP, earthquake='stop')))
      and 'above 0' in bad(lambda: AL.policy(None, ALL_STOP)))
PARTS = [CO.component('register', 'perception.camera_registration'), CO.component('pose', 'perception.pose_3d'),
         CO.component('world', 'twin.world_state'), CO.component('monitor', 'twin.divergence_monitor'),
         CO.component('plan', 'agent.orchestrator'), CO.component('drive_units', 'agent.device', device='arm'),
         CO.component('shield', 'safety.shield')]
wiring = CO.check_composition(PARTS, element_kinds=('arm',))
no_shield = CO.check_composition([c for c in PARTS if c['kind'] != 'safety.shield'], element_kinds=('arm',))
check('the device agent and the shield built here take their places in a composite that ao_composite\'s own checker '
      'finds no rule broken in (perception, twin, divergence monitor, orchestrator, the arm\'s agent, the shield); '
      'what it still calls unproven is named, not hidden (%s). Without the shield the same wiring is refused'
      % '; '.join(wiring['unknown']),
      wiring['errors'] == [] and wiring['ok'] is None and wiring['unknown'] and wiring['order'].index('drive_units') < wiring['order'].index('shield')
      and no_shield['ok'] is False and any('no safety.shield' in e for e in no_shield['errors']), wiring)

class Rig:
    """Two simulated drive units behind a gateway, an agent and the shield in front."""

    def __init__(self, boot, rate=RATE):
        self.near, self.far = BUS.pair()
        self.gw = GW.gateway_from_bindings(M, NAMES, self.near, boot_session=boot)
        self.seg = GW.twin_segment(M, NAMES, self.far)
        self.sp = AC.space(M, NAMES)
        self.ids = {l['device_id']: l['loop'] for l in self.sp['loops']}
        self.dev = {l['loop']: l['device_id'] for l in self.sp['loops']}
        self.parser, self.reports, self.heard, self.t = DEV.new_parser(), {}, {}, 0.0
        self.next_id, self.seq, self.sent, self.log = {n: 1 for n in self.dev}, 0, [], []
        self.agent = AL.MoveAgent(self.sp, dict(shoulder=rate, elbow=rate), PERIOD, dict(shoulder=TOL, elbow=TOL))

    def pump(self):
        """One send period of gateway, bus and drive units."""
        for _mt, d, _seq, payload, _ver in self.parser.feed(self.gw.tick()):
            self.reports[self.ids[d]] = wire_ref.decode(self.gw.spec, payload)[2]
            self.heard[self.ids[d]] = self.t
        self.seg.pump(SEND)
        self.t += SEND

    def decide(self, events=(), actuation='agent'):
        """One decision period: agent -> shield -> commands -> gateway, then the loops run."""
        act, state = self.agent.step(self.reports) if actuation == 'agent' else (actuation, dict(done=False, why='given'))
        ages = {n: self.t - self.heard[n] for n in self.heard}
        checked = AL.shield(self.sp, act, self.reports, ages, events, pol)
        if not checked['passed']:
            self.agent.halted()
        for cmd in AL.to_commands(self.sp, checked, self.next_id):
            self.seq += 1
            self.next_id[cmd['name']] += 1
            self.sent.append(cmd)
            self.gw.receive(DEV.command_frame(self.gw.spec, self.seq, cmd, device_id=self.dev[cmd['name']]))
        self.log.append((self.t, checked, state))
        for _ in range(int(round(PERIOD / SEND))):
            self.pump()
        return checked, state

    def run(self, seconds, **k):
        out = None
        for _ in range(int(round(seconds / PERIOD))):
            out = self.decide(**k)
            if out[1]['done'] or not out[0]['passed']:
                break
        return out


# ---- a move, end to end
r = Rig(31)
r.agent.skill(dict(shoulder=0.9, elbow=-0.6))
first, state0 = r.decide()
check('before the drive units have been heard from the agent does not act (its starting point is not known and is never '
      'taken as 0), and the shield turns that into a stop: %s' % '; '.join(first['why'][:3]),
      first['passed'] is False and 'not heard from' in state0['why'] and first['enable'] == dict(shoulder=False, elbow=False)
      and any('gave no actuation' in w for w in first['why']), (first, state0))
for _ in range(20):
    r.pump()
r.agent.skill(dict(shoulder=0.9, elbow=-0.6))
checked, state = r.run(3.0)
sps = [c['setpoint'] for c in r.sent if c['name'] == 'shoulder' and 'setpoint' in c]
steps = [b - a for a, b in zip(sps, sps[1:])]
t_done = r.t
check('a move skill (shoulder to 0.9 rad, elbow to -0.6 rad) is carried out by moving SETPOINTS: each decision the '
      'setpoint advances by at most rate x period = %g rad (largest step sent %.4f), the loops follow, and the move '
      'is done at %.2f s with both drive units within %.2f mrad of their goals (%.5f, %.5f). At 1 rad/s the longer move, '
      '0.9 rad, cannot take less than 0.9 s'
      % (RATE * PERIOD, max(steps), t_done, TOL * 1e3, r.reports['shoulder']['measurement'], r.reports['elbow']['measurement']),
      state['done'] and checked['passed'] and max(steps) <= RATE * PERIOD + 1e-12 and min(steps) >= -1e-12 and t_done >= 0.9
      and abs(r.reports['shoulder']['measurement'] - 0.9) <= TOL and abs(r.reports['elbow']['measurement'] + 0.6) <= TOL
      and abs(sps[-1] - 0.9) < 1e-12 and all(j.bridge for j in r.seg.drive_units), (state, checked, t_done, max(steps)))
check('a goal outside a loop\'s range, a loop that is not this device\'s, and an agent built without a rate or a '
      'tolerance for one of its loops are refused before anything moves',
      'outside its range' in bad(lambda: r.agent.skill(dict(shoulder=3.5))) and 'not its loops: wrist' in bad(lambda: r.agent.skill(dict(wrist=0.1)))
      and 'rates is not stated for: elbow' in bad(lambda: AL.MoveAgent(r.sp, dict(shoulder=1.0), PERIOD, dict(shoulder=TOL, elbow=TOL)))
      and 'tolerance is not stated for: shoulder' in bad(lambda: AL.MoveAgent(r.sp, dict(shoulder=1.0, elbow=1.0), PERIOD, dict(elbow=TOL))))

# ---- the shield
bad_act, _ = r.decide(actuation=dict(vector=[1.3, 0.0], enable={}))
for _ in range(8):
    r.pump()
check('an actuation outside -1..+1 (from an agent that is wrong, here handed in directly) never reaches the loops: '
      'the shield replaces it by a stop, both loops report enabled off and the drive units\' bridges open. Nothing is '
      'clipped into range on the way: %s' % bad_act['why'][0],
      bad_act['passed'] is False and 'outside -1..+1' in bad_act['why'][0] and r.reports['shoulder']['enable'] is False
      and r.reports['elbow']['enable'] is False and not any(j.bridge for j in r.seg.drive_units)
      and abs(r.reports['shoulder']['measurement'] - 0.9) < 0.01, (bad_act, r.reports['shoulder']))

r2 = Rig(32)
for _ in range(20):
    r2.pump()
r2.agent.skill(dict(shoulder=1.5, elbow=1.5))
for _ in range(10):
    r2.decide()
moving = dict(r2.reports['shoulder'])
ev = CO.event('force_mismatch', 'elbow', r2.t, 'selftest: a measured torque off the twin\'s prediction', magnitude=None)
hit, _ = r2.decide(events=[ev])
for _ in range(8):
    r2.pump()
check('an event stops the device when the policy says so: mid-move (shoulder at %.3f rad, active) a force_mismatch '
      'on the elbow arrives, the shield stops BOTH loops, and the reason names the event'
      % moving['measurement'],
      moving['status'] in ('active', 'saturated') and 0.05 < moving['measurement'] < 1.4 and hit['passed'] is False
      and hit['why'] == ['event force_mismatch on elbow'] and r2.reports['shoulder']['enable'] is False and r2.reports['elbow']['enable'] is False,
      (moving, hit))
lenient = AL.policy(4 * SEND, dict(ALL_STOP, force_mismatch='pass'))
act_ok = dict(vector=[0.0, 0.0], enable={})
fresh = {n: 0.0 for n in r2.reports}
ok_rep = {n: dict(rep, status='active') for n, rep in r2.reports.items()}
check('the same event under a policy that says pass does not stop the device: the response to each event kind is a '
      'stated table (to be settled by experiment in simReal), not a rule built in here',
      AL.shield(r2.sp, act_ok, ok_rep, fresh, [ev], lenient)['passed'] is True
      and AL.shield(r2.sp, act_ok, ok_rep, fresh, [ev], pol)['passed'] is False)

r3 = Rig(33)
for _ in range(20):
    r3.pump()
r3.agent.skill(dict(shoulder=1.5, elbow=1.5))
for _ in range(10):
    r3.decide()
r3.seg.unplug(6)                                   # the elbow's cable
lost = None
for _ in range(40):
    lost, _st = r3.decide()
    if not lost['passed']:
        break
for _ in range(8):
    r3.pump()
check('one drive unit lost stops the whole device: the elbow is unplugged mid-move, its loop goes to fault, and the '
      'shield stops the shoulder too (%s); the shoulder, still on the bus, reports enabled off'
      % '; '.join(lost['why']),
      lost['passed'] is False and any(w.startswith('elbow:') for w in lost['why']) and r3.reports['elbow']['status'] == 'fault'
      and r3.reports['shoulder']['enable'] is False and r3.reports['shoulder']['status'] != 'fault', (lost, r3.reports))
stale = AL.shield(r3.sp, act_ok, ok_rep, dict(shoulder=0.0, elbow=5 * SEND), [], pol)
unheard = AL.shield(r3.sp, act_ok, dict(shoulder=ok_rep['shoulder']), dict(shoulder=0.0), [], pol)
check('silence is a reason by itself: a loop last heard 5 send periods ago against a limit of 4, or never heard, '
      'stops the device whatever its last report said',
      stale['passed'] is False and 'last heard' in stale['why'][0] and unheard['passed'] is False and unheard['why'] == ['elbow: not heard from']
      and AL.shield(r3.sp, act_ok, ok_rep, fresh, [], pol)['passed'] is True, (stale, unheard))

odd = dict(kind='move_object', subject='crate', time_s=0.0, evidence='selftest: a kind the bridge uses and the policy does not answer')
nan_rep = dict(ok_rep, shoulder=dict(ok_rep['shoulder'], measurement=float('nan')))
ag = AL.MoveAgent(r3.sp, dict(shoulder=RATE, elbow=RATE), PERIOD, dict(shoulder=TOL, elbow=TOL))
ag.skill(dict(shoulder=0.5))
blind_act, blind_state = ag.step(nan_rep)
check('found by an independent review, each now held: an event of a kind the policy does not answer stops the '
      'device instead of raising; an age that is not a number counts as not heard; a measurement that is not a '
      'number stops the device, and the agent gives no actuation for it (it had become a full-scale command)',
      AL.shield(r3.sp, act_ok, ok_rep, fresh, [odd], pol)['why'] == ["event of a kind the policy does not answer ('move_object') on crate"]
      and AL.shield(r3.sp, act_ok, ok_rep, dict(shoulder=float('nan'), elbow=0.0), [], pol)['why'] == ['shoulder: not heard from']
      and AL.shield(r3.sp, act_ok, ok_rep, None, [], pol)['passed'] is False
      and AL.shield(r3.sp, act_ok, nan_rep, fresh, [], pol)['why'] == ['shoulder: its measurement is not a number']
      and blind_act is None and 'not a number' in blind_state['why'])
after_stop, st_after = r3.decide()
ag2 = AL.MoveAgent(r3.sp, dict(shoulder=RATE, elbow=RATE), PERIOD, dict(shoulder=TOL, elbow=TOL))
ag2.skill(dict(shoulder=1.0))
a1, _ = ag2.step(ok_rep)
ag2.halted()
a2, s2 = ag2.step(ok_rep)
ag2.skill(dict(shoulder=1.0))
a3, _ = ag2.step(ok_rep)
check('a stop ends the move: told it was halted, the agent has no skill any more and gives nothing until a new one '
      'is given; the new move then starts again from where the loop IS and asks for enable again (before, it kept '
      'ramping its setpoint while the device was off)',
      st_after['why'] == 'no skill given' and after_stop['passed'] is False and a1['enable'] == dict(shoulder=True)
      and a2 is None and s2['why'] == 'no skill given' and a3['enable'] == dict(shoulder=True) and a3['vector'] == a1['vector'], (st_after, a1, a2, a3))

# ---- the commander falls silent mid-move: what moving SETPOINTS buys
FAST = 8.0                                         # rad/s: a selftest choice, near what the drive unit reached in cs-11
HI = 3.0                                           # rad: the end of the drive unit's travel (its design's setpoint hi)


def silent_run(quiet_after_s, boot, one_command):
    """Shoulder from -2.5 rad toward +2.9 rad; the commander falls silent `quiet_after_s` into the move.
    one_command False: the agent, moving the setpoint at 8 rad/s. True: ONE command with the far setpoint.
    -> (where the shaft ends, its speed when the silence began, the last setpoint the drive unit was given)."""
    rig = Rig(boot, rate=FAST)
    for _ in range(20):
        rig.pump()
    rig.agent.skill(dict(shoulder=-2.5))
    rig.run(4.0)
    if one_command:
        rig.agent.halted()
        rig.decide(actuation=dict(vector=[AC.to_action(rig.sp['loops'][0], 2.9), None], enable=dict(shoulder=True)))
        for _ in range(int(round(quiet_after_s / SEND)) - int(round(PERIOD / SEND))):
            rig.pump()
    else:
        rig.agent.skill(dict(shoulder=2.9))
        for _ in range(int(round(quiet_after_s / PERIOD))):
            rig.decide()
    drive_unit = next(j for j in rig.seg.drive_units if j.node == 5)
    last = [c['setpoint'] for c in rig.sent if c['name'] == 'shoulder' and 'setpoint' in c][-1]
    before = drive_unit.read()
    rig.seg.pump(SEND)
    speed = (drive_unit.read() - before) / SEND
    for _ in range(int(round(2.5 / SEND))):        # the gateway is gone; the drive unit and the bus go on
        rig.seg.pump(SEND)
    return drive_unit.read(), speed, last


TIMES = [0.1 * k for k in range(1, 9)]
stepped = [silent_run(t_, 50 + k, False) for k, t_ in enumerate(TIMES)]
far = [silent_run(t_, 70 + k, True) for k, t_ in enumerate(TIMES)]
over = max(abs(end - last) for end, _v, last in stepped)
check('a commander that falls silent mid-move is survived BECAUSE the agent moves setpoints: lost at each of %d '
      'instants of a move at 8 rad/s toward 2.9 rad (the shaft at up to %.1f rad/s), the drive unit ends within %.1f mrad '
      'of the last setpoint it was given (one decision\'s step is %.0f mrad) and never passes the goal'
      % (len(TIMES), max(v for _e, v, _l in stepped), over * 1e3, FAST * PERIOD * 1e3),
      over <= FAST * PERIOD and all(end <= 2.9 + TOL for end, _v, _l in stepped) and max(v for _e, v, _l in stepped) > 5.0, stepped)
worst = max(far)
check('the same move given as ONE command with the far setpoint is not: lost at the same instants, the drive unit is left '
      'chasing 2.9 rad on its own; its lease stop from %.1f rad/s ends as far as %.2f rad, %s. So a far setpoint is '
      'only as safe as the drive unit\'s own stop, and stepping the setpoint is what keeps a silent commander harmless'
      % (worst[1], worst[0], 'outside its %g rad travel' % HI if worst[0] > HI else 'inside its %g rad travel' % HI),
      max(v for _e, v, _l in far) > max(v for _e, v, _l in stepped) - 1.0 and worst[0] > max(e for e, _v, _l in stepped), far)

def main():
    print('%d/%d checks passed' % (sum(ok), len(ok)))
    return 0 if all(ok) else 1


if __name__ == '__main__':
    sys.exit(main())
