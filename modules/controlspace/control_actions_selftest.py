"""Selftest of the layer above the loops (cs-9, first part): the loops' setpoints as an action space and their
reports as an observation space, driven end to end: a -1..+1 action becomes commands, crosses the gateway and the
bus to two simulated drive units, and comes back as an observation. Host only.
From modules/:  PYTHONPATH=.:.. python3 -m controlspace.control_actions_selftest

Builds on the rows and the bus of control_gateway_selftest, which it runs first and requires to pass.
"""
import contextlib
import io
import sys

with contextlib.redirect_stdout(io.StringIO()):
    from controlspace import control_gateway_selftest as G
from controlspace.custom import control_actions as AC
from grpcbridge.custom import wire_ref

ok = []
M, J, GW, BUS, DEV, ST = G.M, G.J, G.GW, G.BUS, G.DEV, G.ST
NAMES = ['shoulder-joint', 'elbow-joint']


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

# ---- the spaces, from the rows
sp = AC.space(M, NAMES)
check('the action space is read from the rows that exist: one number per loop, -1..+1 standing for the travel its '
      'design states (%g to %g rad for both drive units); gains are not in it. The observation space is %d values per '
      'loop, each named, with its unit and how it is scaled'
      % (sp['actions'][0]['lo'], sp['actions'][0]['hi'], len(AC.PER_LOOP)),
      [(a['loop'], a['lo'], a['hi'], a['unit']) for a in sp['actions']] == [('shoulder', -3.0, 3.0, 'rad'), ('elbow', -3.0, 3.0, 'rad')]
      and len(sp['observations']) == 2 * len(AC.PER_LOOP) and sp['observations'][1] == dict(index=1, loop='shoulder', field='measurement', unit='rad', scale='-1..+1 over lo..hi')
      and [o['index'] for o in sp['observations']] == list(range(22)) and sp['loops'][0]['output_unit'] == 'V', sp['actions'])
check('a loop whose design states no range cannot be acted on, and two bindings of one loop name are refused: a '
      'command would not know which',
      'no lo / hi' in bad(lambda: AC.space(M, [G.binding('free-joint', 12, 'free', design='jm1-free', twin=None)]))
      and 'more than one binding' in bad(lambda: AC.space(M, ['shoulder-joint', G.binding('shoulder-again', 13, 'shoulder')]))
      and 'no ControlBinding' in bad(lambda: AC.space(M, ['nope'])) and 'name the bindings' in bad(lambda: AC.space(M, [])))
none_yet = sp['loops'][0]['response']
kept = J.run('controlspace-step-response-record', design_name='jm1-position', control_plant='yh-jm1', setpoint=0.5, t_end=0.4,
             measurements=J.MEAS)
sp = AC.space(M, NAMES)
rs = sp['loops'][0]['response']
check('what the loop can do is part of the space: with no kept run of the design at this revision it is not known '
      '(None, not 0); once a step trial is kept, the space carries it (rise %.0f ms, settled in %.0f ms, overshoot '
      '%.3f, from run %s)' % (rs['rise_s'] * 1e3, rs['settling_s'] * 1e3, rs['overshoot'], rs['run']),
      none_yet is None and kept['ok'] and rs['run'] == kept['run'] and rs['rise_s'] == kept['metrics']['rise_s']
      and rs['settling_s'] == kept['metrics']['settling_s'] and rs['control_plant'] == 'yh-jm1', (none_yet, rs))
tk = J.run('controlspace-tune-record', design_name='jm1-position', control_plant='yh-jm1', setpoint=0.5, t_end=0.4, measurements=J.MEAS,
           objective='settling_s', search={'pk.k': dict(values=[2 * 3.141592653589793 * J.F_POSITION * 1.5])})
check('a kept TUNING run is not taken for what the loop can do: its best candidate is another set of gains until '
      'it is applied (and applying makes a new revision). The space still names the step trial',
      tk['ok'] and AC.space(M, NAMES)['loops'][0]['response']['run'] == kept['run'], tk.get('error'))

# ---- an action -> commands
c = AC.commands(sp, [0.3, -0.2], dict(shoulder=1, elbow=1), 'refuse', enable=dict(shoulder=True, elbow=True))
check('an action of (0.3, -0.2) is the commands setpoint 0.9 rad and -0.6 rad (the range is -3..3), each with its '
      'command number and the enable asked for; a loop given None and no enable gets no command at all',
      c['commands'] == [dict(name='shoulder', command_id=1, setpoint=AC.to_setpoint(sp['loops'][0], 0.3), enable=True),
                        dict(name='elbow', command_id=1, setpoint=AC.to_setpoint(sp['loops'][1], -0.2), enable=True)]
      and abs(c['setpoints']['shoulder'] - 0.9) < 1e-12 and abs(c['setpoints']['elbow'] + 0.6) < 1e-12 and c['clipped'] == []
      and [x['name'] for x in AC.commands(sp, [None, 0.0], dict(elbow=2), 'refuse')['commands']] == ['elbow']
      and AC.commands(sp, [None, None], {}, 'refuse')['commands'] == [], c)
clip = AC.commands(sp, [1.4, -0.2], dict(shoulder=5, elbow=5), 'clip')
check('what happens to an action beyond -1..+1 is stated, never assumed: `refuse` rejects the whole action and '
      'sends nothing; `clip` holds it to the end of the travel (3 rad) and names the loop that was clipped. Not '
      'stating it, a number that is not finite, a wrong count and a missing command number are refused',
      'beyond -1..+1' in bad(lambda: AC.commands(sp, [1.4, -0.2], dict(shoulder=5, elbow=5), 'refuse'))
      and clip['clipped'] == ['shoulder'] and clip['setpoints']['shoulder'] == 3.0
      and 'state outside' in bad(lambda: AC.commands(sp, [0.0, 0.0], dict(shoulder=5, elbow=5), ''))
      and 'not a finite' in bad(lambda: AC.commands(sp, [float('nan'), 0.0], dict(shoulder=5, elbow=5), 'clip'))
      and 'has 1 numbers' in bad(lambda: AC.commands(sp, [0.0], dict(shoulder=5), 'clip'))
      and 'no command number' in bad(lambda: AC.commands(sp, [0.0, 0.0], dict(shoulder=5), 'clip'))
      and 'true or false' in bad(lambda: AC.commands(sp, [0.0, 0.0], dict(shoulder=5, elbow=5), 'clip', enable=dict(elbow=None)))
      and 'lacks' in bad(lambda: AC.observe(sp, dict(shoulder=dict(setpoint=0.0))))
      and 'not in the space' in bad(lambda: AC.commands(sp, [0.0, 0.0], dict(shoulder=5, elbow=5), 'clip', enable=dict(wrist=True))), clip)

# ---- before anything is heard
o0 = AC.observe(sp, {})
v0 = AC.vector(o0, 0.0)
check('before any report every value is None and `seen` is False for both loops; a vector for a network is made '
      'only by stating what an unknown becomes, and carries a `known` flag per entry (all 0 here)',
      o0['values'] == [None] * 22 and o0['seen'] == dict(shoulder=False, elbow=False) and o0['names'][0] == 'shoulder.setpoint'
      and v0['vector'] == [0.0] * 22 and v0['known'] == [0.0] * 22 and 'state fill' in bad(lambda: AC.vector(o0, None)))

# ---- end to end: action -> commands -> gateway -> bus -> two drive units -> reports -> observation
BOOT = 21
near, far = BUS.pair()
gw = GW.gateway_from_bindings(M, NAMES, near, boot_session=BOOT)
seg = GW.twin_segment(M, NAMES, far)
ids = {l['device_id']: l['loop'] for l in sp['loops']}
dev = {l['loop']: l['device_id'] for l in sp['loops']}
parser, latest, seq = DEV.new_parser(), {}, [0]


def spin(seconds):
    for _ in range(int(round(seconds / G.SEND))):
        for _mt, d, _seq, payload, _ver in parser.feed(gw.tick()):
            latest[ids[d]] = wire_ref.decode(gw.spec, payload)[2]
        seg.pump(G.SEND)


def act(vec, next_ids, **k):
    res = AC.commands(sp, vec, next_ids, 'refuse', **k)
    for cmd in res['commands']:
        seq[0] += 1
        gw.receive(DEV.command_frame(gw.spec, seq[0], cmd, device_id=dev[cmd['name']]))
    return res


spin(0.1)
act([0.3, -0.2], dict(shoulder=1, elbow=1), enable=dict(shoulder=True, elbow=True))
spin(1.5)
o = AC.observe(sp, latest, sent=dict(shoulder=(1, BOOT), elbow=(1, BOOT)))
val = dict(zip(o['names'], o['values']))
TOL = 1.5e-4 / 3.0        # the gateway selftest's 0.15 mrad on a travel whose half is 3 rad
check('end to end: the action (0.3, -0.2) crosses the gateway and the bus to two simulated drive units and the '
      'observation that comes back says so on the same scale: measured %.5f and %.5f, both commands confirmed, both '
      'loops enabled and active, the error a small fraction of the travel'
      % (val['shoulder.measurement'], val['elbow.measurement']),
      abs(val['shoulder.measurement'] - 0.3) <= TOL and abs(val['elbow.measurement'] + 0.2) <= TOL
      and val['shoulder.setpoint'] == AC.to_action(sp['loops'][0], latest['shoulder']['setpoint'])
      and val['shoulder.confirmed'] == val['elbow.confirmed'] == 1.0 and val['shoulder.enabled'] == val['elbow.enabled'] == 1.0
      and val['shoulder.status_active'] == 1.0 and val['shoulder.status_fault'] == 0.0 and abs(val['elbow.error']) <= TOL
      and o['seen'] == dict(shoulder=True, elbow=True) and None not in o['values'], val)
act([None, 0.1], dict(elbow=2))
spin(1.0)
o2 = AC.observe(sp, latest, sent=dict(shoulder=(1, BOOT + 1), elbow=(3, BOOT)))
v2 = dict(zip(o2['names'], o2['values']))
check('one loop commanded alone leaves the other where it was (shoulder still %.5f, elbow now %.5f). Confirmation is '
      'three-valued: a command number the loop has not answered reads 0, and a command sent into ANOTHER start of '
      'the device reads None (not known: send again), never 1' % (v2['shoulder.measurement'], v2['elbow.measurement']),
      abs(v2['shoulder.measurement'] - 0.3) <= TOL and abs(v2['elbow.measurement'] - 0.1) <= TOL
      and v2['elbow.confirmed'] == 0.0 and v2['shoulder.confirmed'] is None
      and AC.vector(o2, -1.0)['known'][o2['names'].index('shoulder.confirmed')] == 0.0, v2)
act([None, None], dict(shoulder=2, elbow=3), enable=dict(shoulder=False, elbow=False))
spin(0.2)
o3 = dict(zip(o['names'], AC.observe(sp, latest)['values']))
check('enable is a yes/no beside the action, not a number in it: both loops switched off report enabled 0 and '
      'status idle, and the drive units\' bridges are open',
      o3['shoulder.enabled'] == o3['elbow.enabled'] == 0.0 and o3['shoulder.status_idle'] == o3['elbow.status_idle'] == 1.0
      and all(j.bridge is False for j in seg.drive_units), o3)


def main():
    print('%d/%d checks passed' % (sum(ok), len(ok)))
    return 0 if all(ok) else 1


if __name__ == '__main__':
    sys.exit(main())
