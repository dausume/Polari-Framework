"""Selftest of assembly_orchestrator.custom.ao_tools (ao-6c): a step plan carried out on a tool scene: screened on paper,
run, stopped, made safe and resumed. The cell is robot_mounts' made-up selftest cell (a two-joint arm, a driver and a
nut runner sharing one dock board); every number is a selftest choice.
From modules/:  PYTHONPATH=.:.. python3 -m assembly_orchestrator.ao_tools_selftest
"""
import sys

from assembly_orchestrator.custom import ao_plan as PL
from assembly_orchestrator.custom import ao_tools as AT
from robot_mounts.custom import tool_scene_cases as C
from robot_mounts.custom import tool_scene as TS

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


ARGS = dict(dwell={}, settle_s=1.5, settled_rad=0.002, rest_s=0.05, stalled_rad_s=0.01)
to = lambda name, where, after, s=2.0, **k: dict(name=name, device='arm', kind='move_to', goal=dict(pose=C.POSE[where], seconds=s, profile='smooth'), after=after, **k)
at = lambda name, kind, station, after: dict(name=name, device='arm', kind=kind, goal=dict(station=station), after=after)
work = lambda name, torque, speed, after, within=5.0: dict(name=name, device='arm', kind='work', after=after,
                                                           goal=dict(station='dock', torque_nm=torque, speed_rad_s=speed, let_go=False, until=dict(seated_within_s=within)))
# the driver (on the arm) drives a screw at the dock, is put away; the nut runner is fetched and runs a nut at the same dock
STEPS = [to('to dock', 'dock', []), work('drive screw', 0.8, 20.0, ['to dock']), at('release', 'finish', 'dock', ['drive screw']),
         to('to driver pocket', 'rack_d', ['release']), at('put driver', 'put_down', 'rack_d', ['to driver pocket']),
         to('to nut pocket', 'rack_n', ['put driver']), at('take nut runner', 'take', 'rack_n', ['to nut pocket']),
         to('to dock again', 'dock', ['take nut runner']), work('run nut', 0.4, 15.0, ['to dock again']), at('release again', 'finish', 'dock', ['run nut'])]


def swap(steps, name, **change):
    return [dict(s, **change) if s['name'] == name else s for s in steps]


def goal(steps, name, **change):
    return [dict(s, goal=dict(s['goal'], **change)) if s['name'] == name else s for s in steps]


def screened(ts, steps):
    return AT.screen(lambda: PL.Orchestrator(steps, 'continue_independent'), {'arm': TS.paper(ts)}, ARGS)


def carried_out(ts, steps, on_stop='continue_independent', each=None, max_s=120.0):
    orch = PL.Orchestrator(steps, on_stop)
    st = AT.ToolStepper(ts, **ARGS)

    def advance():
        ts.step()
        if each:
            each()
    return AT.run_plan(orch, {'arm': st}, advance, ts.arm.now, max_s), st


check('a plan\'s TOOL steps state their whole goal and nothing has a default: a move its pose, seconds and profile; a work its '
      'station, torque, speed, whether the arm lets go, and how it ends (seated within a time, or run for a time). Refused: a move '
      'with no profile, a work with no end, an end that is neither, a take with something besides its station, a retry that is not '
      'a whole number',
      len(PL.plan(STEPS)) == 10 and PL.plan(STEPS)[1]['retry'] == 0
      and 'states pose, seconds, profile' in bad(lambda: PL.plan([dict(STEPS[0], goal=dict(pose=C.POSE['dock'], seconds=2.0))]))
      and 'states station, torque_nm' in bad(lambda: PL.plan(goal(STEPS, 'drive screw', until=None)))
      and 'until is' in bad(lambda: PL.plan(goal(STEPS, 'drive screw', until=dict(when_done=1))))
      and 'nothing else' in bad(lambda: PL.plan([dict(STEPS[2], after=[], goal=dict(station='dock', torque_nm=1.0))]))
      and 'retry' in bad(lambda: PL.plan(swap(STEPS, 'to dock', retry=1.5))))

ts, w, db = C.cell(21)
ts.run(0.5)
S = screened(ts, STEPS)
check('ON PAPER first: the plan is tried on a copy of the scene\'s state with nothing moving. All 10 steps would be taken; its time '
      'from its stated times is %.1f s, a LOWER BOUND, because %d things that take time are not stated (%s; ...); at its end the nut '
      'runner is on the arm and the driver in its pocket. The real scene has not been touched: the driver is still on the arm and '
      'the arm where it was' % (S['time_s'], len(S['not_stated']), S['not_stated'][0]),
      S['ok'] and not S['refused'] and abs(S['time_s'] - 8.0) < 1e-9 and S['lower_bound'] and len(S['not_stated']) >= 3
      and any('seat' in x for x in S['not_stated']) and S['end']['arm']['on_arm'] == 'nut' and S['end']['arm']['seated']['rack_d'] == 'drv'
      and S['end']['arm']['running'] is None and ts.changer.on_arm == 'drv' and abs(w.q['a']) < 0.02 and not ts.arm.ramp, S)
ts_v, _wv, _dv = C.cell(22, velocity=dict(a=1.0))
ts_v.run(0.5)
m_take = screened(ts, [s for s in swap(STEPS, 'to nut pocket', after=['release']) if s['name'] not in ('to driver pocket', 'put driver')])
m_torq = screened(ts, goal(STEPS, 'drive screw', torque_nm=1.5))
m_fast = screened(ts, goal(STEPS, 'run nut', speed_rad_s=50.0))
m_far = screened(ts, goal(STEPS, 'to dock', pose=dict(a=2.5, b=0.0)))
m_speed = screened(ts_v, goal(STEPS, 'to dock', seconds=1.0))
check('mistakes are caught on paper, each at its step and in the scene\'s own words, with what comes after it blocked: taking the '
      'nut runner with the driver still on the arm ("%s"); 1.5 N m at a dock that holds 1.0 ("%s"); the nut runner asked 50 rad/s '
      '("%s"); a pose outside the travel; and, where joint a states 1 rad/s, a 1.2 rad move in 1 s ("%s")'
      % (m_take['refused'].get('take nut runner', '')[:60], m_torq['refused'].get('drive screw', '')[:60],
         m_fast['refused'].get('run nut', '')[-62:], m_speed['refused'].get('to dock', '')[:70]),
      not m_take['ok'] and 'take nut runner' in m_take['refused'] and 'to dock again' in m_take['blocked']
      and not m_torq['ok'] and 'drive screw' in m_torq['refused'] and len(m_torq['blocked']) == 8
      and 'outside the travel' in m_fast['refused'].get('run nut', '') and m_fast['end']['arm']['on_arm'] == 'nut'
      and 'travel' in m_far['refused'].get('to dock', '') and 'faster than' in m_speed['refused'].get('to dock', '')
      and screened(ts_v, STEPS)['ok'], (m_take, m_torq['refused'], m_fast['refused'], m_far['refused'], m_speed['refused']))

# ---- carried out
w.screw = True
R, st = carried_out(ts, STEPS)
o = R['outcome']
rows = {r['step']: r for r in R['steps']}
check('CARRIED OUT in the world: all 10 steps done in %.1f s (%.1f s on paper: the rest is settling and the two fasteners seating, '
      '%.2f s and %.2f s); the screw was driven to the 0.8 N m asked and the nut to 0.4 by the SAME dock board, switched when the '
      'nut runner was turned on; the scene ends as the paper said (nut runner on the arm, driver in its pocket, the dock free), '
      'every step started once' % (R['time_s'], S['time_s'], rows['drive screw']['seconds'], rows['run nut']['seconds']),
      o['complete'] and o['over'] and R['time_s'] > S['time_s'] and set(R['tries'].values()) == {1}
      and ts.changer.on_arm == S['end']['arm']['on_arm'] and dict(ts.changer.seated) == S['end']['arm']['seated'] and ts.changer.running is None
      and db.docked == 'nut' and not ts.changer.station_locked['dock'] and all(r['result'] == 'done' for r in R['steps']) and len(R['steps']) == 10,
      (o, R['tries'], R['steps']))

# ---- a move that does not arrive: a jam that clears, and one that does not
ts2, w2, _d2 = C.cell(23)
ts2.run(0.5)
w2.screw = True


def jam_then_clear():
    if 5.0 < w2.t < 9.2:
        w2.stuck['a'] = True
    else:
        w2.stuck.pop('a', None)


R2, _s2 = carried_out(ts2, swap(STEPS, 'to driver pocket', retry=2), each=jam_then_clear)
ts3, w3, _d3 = C.cell(24)
ts3.run(0.5)
w3.screw = True
R3, _s3 = carried_out(ts3, swap(STEPS, 'to driver pocket', retry=1), each=lambda: w3.stuck.__setitem__('a', w3.t > 5.0))
o3 = R3['outcome']
check('a move that does not arrive is a stop of the kind NOT-SETTLED, and that kind alone is tried again, as many further times as '
      'the step states. A joint jammed for about four seconds: the move to the driver\'s pocket is started %d times and the plan '
      'completes. A jam that stays: started %d times (one further try stated), then stopped ("%s"), the arm halted where it was '
      'last told, and the %d steps after it blocked, each naming the step it waits on; the %d steps before it stay done'
      % (R2['tries']['to driver pocket'], R3['tries']['to driver pocket'], o3['stopped'].get('to driver pocket', '')[:58],
         len(o3['blocked']), len(o3['done'])),
      R2['outcome']['complete'] and R2['tries']['to driver pocket'] >= 2 and not o3['complete'] and o3['over']
      and R3['tries']['to driver pocket'] == 2 and o3['stopped'].get('to driver pocket', '').startswith('not-settled')
      and len(o3['blocked']) == 6 and o3['done'] == ['to dock', 'drive screw', 'release'] and ts3.arm.ramp is None
      and 'to driver pocket' in o3['blocked']['put driver'], (R2['tries'], R2['outcome'], R3['tries'], o3))

# ---- a fastener that does not seat: stop, make safe, resume
ts4, w4, _d4 = C.cell(25)
ts4.run(0.5)
R4, st4 = carried_out(ts4, goal(STEPS, 'drive screw', until=dict(seated_within_s=1.5)))      # no screw in the world: the bit spins free
o4 = R4['outcome']
left = (ts4.changer.running, ts4.changer.station_locked['dock'], w4.su)
safe = AT.make_safe(ts4, 'arm', None, None)
RS, _ss = carried_out(ts4, safe)
after_safe = (ts4.changer.running, ts4.changer.station_locked['dock'], ts4.changer.on_arm, ts4.changer.mated)
rest = AT.resume(STEPS, o4)
S5 = screened(ts4, rest)
w4.screw = True
R5, _s5 = carried_out(ts4, rest)
check('a fastener that does not seat: with no screw there the bit spins free, and after the 1.5 s stated the work is stopped as '
      'NOT-SEATED ("%s"). Halting stops the spindle (%s) but the dock still holds the head. make_safe reads that from the changer and '
      'gives %d step (%s); carried out, the dock is released and the driver back on the arm alone. resume gives the %d steps not '
      'done; screened on paper from where the scene now stands they pass, and with a screw in place they complete: nut runner on '
      'the arm at the end' % (o4['stopped'].get('drive screw', '')[:74], ', '.join(R4['halted_did'].get('arm', [])), len(safe), safe[0]['name'],
                              len(rest)),
      o4['stopped'].get('drive screw', '').startswith('not-seated') and o4['done'] == ['to dock'] and len(o4['blocked']) == 8
      and left == (None, True, 0.0) and R4['halted_did'] == {'arm': ['spindle stopped']} and [s['kind'] for s in safe] == ['finish']
      and RS['outcome']['complete'] and after_safe == (None, False, 'drv', None) and [s['name'] for s in rest] == [s['name'] for s in STEPS[1:]]
      and rest[0]['after'] == [] and S5['ok'] and R5['outcome']['complete'] and ts4.changer.on_arm == 'nut' and AT.make_safe(ts4, 'arm', None, None) == [],
      (o4, left, R4['halted_did'], safe, RS['outcome'], after_safe, S5['refused'], R5['outcome']))

# ---- the arm let go and went away; and the plan's own time limit
ts6, w6, _d6 = C.cell(26)
ts6.run(0.5)
w6.screw = True
LET = [to('to dock', 'dock', []),
       dict(name='spin', device='arm', kind='work', after=['to dock'], goal=dict(station='dock', torque_nm=0.8, speed_rad_s=20.0, let_go=True, until=dict(for_s=0.5))),
       to('away', 'away', ['spin']), dict(name='long wait', device='arm', kind='wait', goal=dict(seconds=60.0), after=['away'])]
R6, _s6 = carried_out(ts6, LET, max_s=8.0)
o6 = R6['outcome']
state6 = (ts6.changer.on_arm, ts6.changer.running, ts6.changer.station_locked['dock'])
need = bad(lambda: AT.make_safe(ts6, 'arm', None, None))
safe6 = AT.make_safe(ts6, 'arm', 2.0, 'smooth')
R6s, _ = carried_out(ts6, safe6)
check('the plan\'s own time limit is a stop of the kind TIMEOUT (a 60 s wait under an 8 s limit: "%s"). The arm had let go of the '
      'running head and gone away, so halting stopped the spindle and left the head in the locked dock with the arm empty. make_safe '
      'then needs the time of the arm\'s way back stated (refused without), and gives two steps (%s): carried out, the head is back '
      'on the arm and the dock free' % (o6['stopped'].get('long wait', ''), '; '.join(s['name'] for s in safe6)),
      o6['stopped'].get('long wait', '').startswith('timeout') and o6['done'] == ['to dock', 'spin', 'away'] and state6 == (None, None, True)
      and 'back_seconds' in need and [s['kind'] for s in safe6] == ['move_to', 'finish'] and R6s['outcome']['complete']
      and (ts6.changer.on_arm, ts6.changer.station_locked['dock'], ts6.changer.mated) == ('drv', False, None)
      and 'max_s' in bad(lambda: AT.run_plan(PL.Orchestrator(LET, 'halt_all'), {'arm': AT.ToolStepper(ts6, **ARGS)}, ts6.step, ts6.arm.now, None))
      and 'no stepper' in bad(lambda: AT.run_plan(PL.Orchestrator(LET, 'halt_all'), {}, ts6.step, ts6.arm.now, 5.0))
      and 'settle_s' in bad(lambda: AT.ToolStepper(ts6, {}, None, 0.002, 0.05, 0.01)) and 'wider than' in bad(lambda: AT.ToolStepper(ts6, {}, 1.5, 0.003, 0.05, 0.01)), (o6, state6, need, safe6, R6s['outcome']))

# ---- a board that reports a fault: the dock's board reads an encoder and its data line breaks while the screw is driven
ts7, w7, db7 = C.cell(27, encoder=True)
ts7.run(0.5)
w7.screw = True
cut = []


def cut_line():
    if ts7.changer.running and not cut and w7.sw > 5.0:
        db7.line_dead = True
        cut.append(w7.t)


R7, _s7 = carried_out(ts7, STEPS, each=cut_line)
o7 = R7['outcome']
row7 = next(r for r in R7['steps'] if r['step'] == 'drive screw')
stopped_after = row7['start_s'] + row7['seconds'] - cut[0] if cut else None
check('a FAULT a board reports ends the step at once, in the board\'s words, without waiting for a time to run out: the dock\'s '
      'board reads an encoder here, and its data line is cut while the screw is driven. %.0f ms later the work is stopped as a '
      'FAULT ("%s ..."), where the 5 s allowed for seating had %.1f s still to run; the spindle is stopped and its drive is 0. '
      'make_safe still gives the finish that releases the dock; the fault itself stays until the board is restarted, which the '
      'orchestrator reports and does not do'
      % (stopped_after * 1e3, o7['stopped'].get('drive screw', '')[:66], 5.0 - row7['seconds']),
      bool(cut) and o7['stopped'].get('drive screw', '').startswith('fault: the spindle board') and 0 < stopped_after < 0.1
      and row7['seconds'] < 4.0 and ts7.changer.running is None and w7.su == 0.0 and R7['halted_did'] == {'arm': ['spindle stopped']}
      and [s['kind'] for s in AT.make_safe(ts7, 'arm', None, None)] == ['finish'] and ts7.faults() and len(o7['blocked']) == 8,
      (cut, o7, row7, stopped_after, R7['halted_did'], ts7.faults()))

# ---- power lost: what is held by nothing, step by step, on paper
ts8, _w8, _d8 = C.cell(28)
ts8.run(0.5)
S8 = screened(ts8, STEPS)
ts8.changer.coupling = dict(ts8.changer.coupling, holds_without_power=False)          # a coupling held shut by power
S9 = screened(ts8, STEPS)
check('the screen also asks, at the end of every step, what is held by nothing IF POWER IS LOST THEN (the changer\'s own rule). In '
      'this cell the coupling\'s lock and the dock\'s vice hold without power, so nothing falls at any step. With a coupling that '
      'is held shut by power, the head on the arm falls at the start and after %d of the 10 steps (%s: "%s"), and not while a '
      'station holds it (after: %s)'
      % (len(S9['falls']), ', '.join(sorted(S9['falls'])[:3]) + ', ...', S9['falls']['to dock'][0], ', '.join(s['name'] for s in STEPS if s['name'] not in S9['falls'])),
      S8['falls'] == {} and S8['falls_at_start'] == {} and 'arm' in S9['falls_at_start'] and "head 'drv' is held by nothing" in S9['falls']['to dock'][0]
      and 'drive screw' not in S9['falls'] and 'put driver' not in S9['falls'] and 'to nut pocket' not in S9['falls']
      and "head 'nut'" in S9['falls']['take nut runner'][0] and S9['ok'], (S8['falls'], S9['falls'], S9['falls_at_start']))

# ---- two arms, each its own scene, stepped together under ONE plan
def two(seed):
    a_, wa_, _da = C.cell(seed)
    b_, wb_, _db = C.cell(seed + 1)
    a_.run(0.5)
    b_.run(0.5)
    wa_.screw = wb_.screw = True
    return a_, wa_, b_, wb_


def both(a_, b_, steps, on_stop, each=None):
    orch = PL.Orchestrator(steps, on_stop)

    def advance():
        a_.step()
        b_.step()
        if each:
            each()
    return AT.run_plan(orch, {'left': AT.ToolStepper(a_, **ARGS), 'right': AT.ToolStepper(b_, **ARGS)}, advance, a_.arm.now, 60.0)


on = lambda dev, steps: [dict(s, device=dev, name='%s: %s' % (dev, s['name']), after=['%s: %s' % (dev, x) for x in s['after']]) for s in steps]
PAIR = on('left', STEPS[:3]) + on('right', STEPS[:5])
PAIR = [dict(s, after=s['after'] + ['left: release']) if s['name'] == 'right: drive screw' else s for s in PAIR]     # right drives only once left has let go
a1, wa1, b1, wb1 = two(31)
SP2 = AT.screen(lambda: PL.Orchestrator(PAIR, 'halt_all'), {'left': TS.paper(a1), 'right': TS.paper(b1)}, ARGS)
RP = both(a1, b1, PAIR, 'halt_all')
rp = {r['step']: r for r in RP['steps']}
a2, wa2, b2, wb2 = two(33)
RH = both(a2, b2, PAIR, 'halt_all', each=lambda: wb2.stuck.__setitem__('a', True))           # the right arm is jammed from the start
a3, wa3, b3, wb3 = two(35)
RC = both(a3, b3, PAIR, 'continue_independent', each=lambda: wb3.stuck.__setitem__('a', True))
oh, oc = RH['outcome'], RC['outcome']
check('TWO ARMS under one plan, each its own scene, stepped together: both start their first move at the same instant (%.3f s), and '
      'the right arm\'s work, which the plan puts after the left arm\'s release, starts %.2f s after that release ended though its '
      'own move was done %.2f s earlier; all 8 steps complete, and on paper the plan passes for both devices. With the right arm '
      'jammed: under halt_all the left arm\'s step under way is halted with it (%s) and nothing further starts (%d blocked); under '
      'continue_independent the left arm finishes its own %d steps and only what waits on the right arm is blocked (%d)'
      % (rp['left: to dock']['start_s'], rp['right: drive screw']['start_s'] - (rp['left: release']['start_s'] + rp['left: release']['seconds']),
         rp['right: drive screw']['start_s'] - (rp['right: to dock']['start_s'] + rp['right: to dock']['seconds']),
         '; '.join(RH['halted_did'].get('left', [])) or 'nothing to do', len(oh['blocked']), len(oc['done']), len(oc['blocked'])),
      SP2['ok'] and RP['outcome']['complete'] and rp['left: to dock']['start_s'] == rp['right: to dock']['start_s']
      and rp['right: drive screw']['start_s'] >= rp['left: release']['start_s'] + rp['left: release']['seconds'] - 1e-9
      and rp['right: drive screw']['start_s'] > rp['right: to dock']['start_s'] + rp['right: to dock']['seconds'] + 1.0
      and oh['stopped'].get('right: to dock', '').startswith('not-settled') and len(oh['halted']) == 1 and not a2.changer.running
      and oh['done'] and all(n.startswith('left') for n in oh['done']) and len(oh['blocked']) >= 4
      and oc['stopped'].get('right: to dock', '').startswith('not-settled') and oc['done'] == ['left: to dock', 'left: drive screw', 'left: release']
      and sorted(oc['blocked']) == sorted(n['name'] for n in PAIR if n['name'].startswith('right') and n['name'] != 'right: to dock') and not oc['halted'],
      (SP2['refused'], RP['outcome'], oh, RH['halted_did'], oc))

# ---- two arms and ONE place only one of them may be in
def place(steps, first, last):
    return [dict(s, takes=['dock area'] if s['name'].endswith(first) else [], frees=['dock area'] if s['name'].endswith(last) else []) for s in steps]


ONE = place(on('left', STEPS[:4]), ': to dock', ': to driver pocket') + place(on('right', STEPS[:4]), ': to dock', ': to driver pocket')
a4, wa4, b4, wb4 = two(41)
S_one = AT.screen(lambda: PL.Orchestrator(ONE, 'halt_all'), {'left': TS.paper(a4), 'right': TS.paper(b4)}, ARGS)
R_one = both(a4, b4, ONE, 'halt_all')
r1 = {r['step']: r for r in R_one['steps']}
left_out = r1['left: to driver pocket']['start_s'] + r1['left: to driver pocket']['seconds']
CROSS = ([dict(s, takes=['A'] if s['name'].endswith('to dock') else ['B'] if s['name'].endswith('drive screw') else []) for s in on('left', STEPS[:2])]
         + [dict(s, takes=['B'] if s['name'].endswith('to dock') else ['A'] if s['name'].endswith('drive screw') else []) for s in on('right', STEPS[:2])])
a5, _wa5, b5, _wb5 = two(43)
S_cross = AT.screen(lambda: PL.Orchestrator(CROSS, 'halt_all'), {'left': TS.paper(a5), 'right': TS.paper(b5)}, ARGS)
check('ONE PLACE only one arm may be in: both arms\' plans take the "dock area" with their move to the dock and free it with their move '
      'away. The left arm gets it; the right arm\'s move starts %.3f s after the left arm\'s move away ended (at %.2f s), not with it '
      'at %.2f s; all 8 steps complete, on paper and in the world. A plan in which each arm holds what the other needs next is '
      'refused ON PAPER as stuck, before anything moves: %s'
      % (r1['right: to dock']['start_s'] - left_out, left_out, r1['left: to dock']['start_s'], '; '.join('%s (%s)' % kv for kv in sorted(S_cross['stuck'].items()))[:150]),
      S_one['ok'] and not S_one['stuck'] and R_one['outcome']['complete'] and 0 <= r1['right: to dock']['start_s'] - left_out < 0.01
      and R_one['outcome']['held'] == {} and not S_cross['ok'] and sorted(S_cross['stuck']) == ['left: drive screw', 'right: drive screw']
      and b5.changer.running is None, (S_one['stuck'], R_one['outcome'], r1, S_cross))

# ---- a plan seen through: screen, run, make safe, resume, under a stated policy
POLICY = {'refused': 'give_up', 'not-settled': 'resume', 'not-seated': 'resume', 'fault': 'give_up', 'event': 'give_up', 'timeout': 'give_up'}
QUICK = goal(STEPS, 'drive screw', until=dict(seated_within_s=2.5))


def seen_through(seed, steps, each=None, rounds=3, encoder=False, policy=POLICY):
    ts_, w_, db_ = C.cell(seed, encoder=encoder)
    ts_.run(0.5)

    def advance():
        ts_.step()
        if each:
            each(ts_, w_, db_)
    return AT.supervise(steps, 'continue_independent', {'arm': ts_}, ARGS, advance, ts_.arm.now, 60.0, policy, rounds, {}), ts_, w_


def screw_later(ts_, w_, db_):
    w_.screw = w_.t > 4.9                    # somebody puts the screw in too late for the first try (a free bit takes 1.5 s to stop)


def cut_once(ts_, w_, db_):
    if ts_.changer.running and w_.sw > 5.0:
        db_.line_dead = True


V1, t1, _w = seen_through(51, QUICK, screw_later)
V2, t2, _w = seen_through(52, QUICK)
V3, t3, _w = seen_through(53, QUICK, lambda ts_, w_, db_: (setattr(w_, 'screw', True), cut_once(ts_, w_, db_)), encoder=True)
V4, t4, w4b = seen_through(54, goal(STEPS, 'drive screw', torque_nm=1.5))
k = lambda v: [r.get('stop_kinds') for r in v['rounds']]
check('a plan SEEN THROUGH under a stated policy (a stop that is not-seated or not-settled: make safe and resume; refused, fault, '
      'timeout: give up; three rounds at most). No screw at first, one put in later: round 1 stops not-seated, is made safe (%s), '
      'and round 2 runs the 9 steps left and completes. No screw ever: three rounds, each stopped, made safe and kept, then '
      '"%s" with %d steps left and the scene safe. An encoder line cut: one round, "%s", the dock released and the driver back on '
      'the arm, the %d steps left named. A plan that asks more torque than the dock holds: "%s", and nothing moved. A policy '
      'that leaves a kind out is refused'
      % (', '.join(V1['rounds'][0]['safe']['arm']), V2['result'], len(V2['left']), V3['result'], len(V3['left']), V4['result']),
      V1['result'] == 'complete' and len(V1['rounds']) == 2 and k(V1)[0] == ['not-seated'] and V1['rounds'][0]['safe']['arm'] == ["safe: arm finish at 'dock'"]
      and V1['rounds'][1]['steps'] == [s['name'] for s in STEPS[1:]] and t1.changer.on_arm == 'nut'
      and V2['result'] == 'rounds used up' and len(V2['rounds']) == 3 and k(V2) == [['not-seated']] * 3 and len(V2['left']) == 9
      and (t2.changer.running, t2.changer.station_locked['dock'], t2.changer.on_arm) == (None, False, 'drv')
      and V3['result'] == 'gave up' and len(V3['rounds']) == 1 and k(V3) == [['fault']] and (t3.changer.station_locked['dock'], t3.changer.on_arm) == (False, 'drv')
      and len(V3['left']) == 9 and V4['result'] == 'refused on paper' and 'run' not in V4['rounds'][0] and abs(w4b.q['a']) < 0.02
      and 'every kind of stop' in bad(lambda: seen_through(55, QUICK, policy={'refused': 'give_up'}))
      and 'max_rounds' in bad(lambda: seen_through(56, QUICK, rounds=0)), (V1['result'], k(V1), V2['result'], k(V2), V3['result'], k(V3), V3['rounds'][0].get('safe'), V4['result']))

# ---- standing still under load: each step's end pose against what a drive holds AT REST
def hold_of(device, pose, kg):
    """The made-up cell's own rule: a joint holds minus its load, the carried mass at its lever."""
    return {j: -(p['load'] - kg * C.G * p['lever']) for j, p in C.PHYS.items()}


ts9, _w9, _d9 = C.cell(61)
ts9.run(0.5)
st = lambda limit: AT.screen(lambda: PL.Orchestrator(STEPS, 'continue_independent'), {'arm': TS.paper(ts9)}, ARGS,
                             standing=dict(hold_of=hold_of, limit={'arm': limit}))
H_drv, H_nut = hold_of('arm', None, 0.35)['a'], hold_of('arm', None, 0.40)['a']
S_ok, S_low, S_none = st(dict(a=9.0, b=3.0)), st(dict(a=(H_drv + H_nut) / 2, b=3.0)), st(dict(a=9.0))
check('STANDING STILL is its own check on paper (the physics side: a drive holds about half at rest of what it holds turning, and '
      'every step ends with the arm standing for a time that is not stated). Each step\'s end pose and carried mass give what each '
      'joint must hold; that is held to what its drive holds AT REST. With 9 N m at joint a the plan passes. With %.2f N m it '
      'passes while the driver is carried (%.2f N m) and is refused from the step that takes the heavier nut runner on: "%s" (not during the work itself, while the dock carries the '
      'head). A '
      'joint whose at-rest figure is not stated is named, not passed (%s)'
      % ((H_drv + H_nut) / 2, H_drv, S_low['stands_over'].get('take nut runner', [''])[0], [x for x in S_none['not_stated'] if 'at rest' in x][0]),
      S_ok['ok'] and S_ok['stands_over'] == {} and not S_low['ok'] and sorted(S_low['stands_over']) == ['release again', 'take nut runner', 'to dock again']
      and "joint 'a'" in S_low['stands_over']['take nut runner'][0] and not S_low['refused']
      and S_none['ok'] and any("joint 'b'" in x and 'at rest' in x for x in S_none['not_stated']), (H_drv, H_nut, S_low['stands_over'], S_none['not_stated']))

# ---- a wire laid along a finished route, as plan steps (robot_mounts wire_route): the made-up arm follows joint poses
from robot_mounts.custom import wire_route as WR
WP = WR.point
ROUTE = WR.check('test-box', dict(kind='test wire', diameter_m=0.0012, least_bend_radius_m=0.005, stripped=True),
                 [WP('t1', 'terminal', [0.0, 0.0, 0.0], holds_without_power='yes'),
                  WP('c1', 'holder', [0.06, 0.0, 0.0], holder_ref='clip-a', holds_without_power='yes', bend_radius_m=0.006),
                  WP('t2', 'terminal', [0.06, 0.05, 0.0], holds_without_power='yes')], 0.08, 'selftest: a made-up longest unheld span')
ALONG = [[dict(a=0.8, b=0.0), dict(a=0.85, b=0.02), dict(a=0.9, b=0.04)], [dict(a=0.9, b=0.04), dict(a=0.95, b=0.1)]]
LAY, lay_missing = WR.plan_steps(ROUTE, ALONG, 0.03, 'line', dict(holder=0.3), 'arm', after=['to the start'])
WIRE = [to('to the start', 'away', [])] + LAY
ts10, w10, _d10 = C.cell(71)
ts10.run(0.5)
S10 = screened(ts10, WIRE)
R10, _s10 = carried_out(ts10, WIRE)
S10bad = screened(ts10, [dict(WIRE[0], goal=dict(WIRE[0]['goal'], pose=C.POSE['dock']))] + LAY)
check('a WIRE LAY as plan steps (a finished route of robot_mounts\' wire_route: two stretches, a clip between two terminals): a move '
      'to the route\'s start, then one path a stretch at the stated speed and a wait at the clip. On paper it passes (%.2f s of '
      'stated time; the terminal\'s seating time is not stated and is named); carried out, the %d steps complete and the arm ends '
      'at the route\'s last pose (%.3f, %.3f). The same lay after a move to somewhere else is refused on paper: "%s"'
      % (S10['time_s'], len(WIRE), w10.q['a'], w10.q['b'], S10bad['refused'].get(LAY[0]['name'], '')[:60]),
      S10['ok'] and [s['kind'] for s in WIRE] == ['move_to', 'path', 'wait', 'path'] and lay_missing and any('terminal' in x for x in lay_missing)
      and R10['outcome']['complete'] and abs(w10.q['a'] - 0.95) < 5e-3 and abs(w10.q['b'] - 0.1) < 5e-3
      and not S10bad['ok'] and 'starts' in S10bad['refused'].get(LAY[0]['name'], ''), (S10, R10['outcome'], lay_missing, S10bad['refused']))

# ---- events: the divergence monitor says the twin is wrong
from assembly_orchestrator.custom import ao_composite as CO
ON_EVENT = dict(new_object='stop', object_update='stop', camera_moved='pass', force_mismatch='stop', alignment_mismatch='stop')


def with_events(seed, when):
    a_, wa_, b_, wb_ = two(seed)
    box = []

    def events():
        out = [e for t_, e in when if t_ <= a_.arm.now() and e not in box]
        box.extend(out)
        return out
    orch = PL.Orchestrator(on('left', STEPS[:3]) + on('right', STEPS[:3]), 'continue_independent')
    r = AT.run_plan(orch, {'left': AT.ToolStepper(a_, **ARGS), 'right': AT.ToolStepper(b_, **ARGS)}, lambda: (a_.step(), b_.step()), a_.arm.now, 60.0,
                    events=events, on_event=ON_EVENT, whose=lambda e: 'right' if e['subject'].startswith('right') else None)
    return r, a_, b_


E1, ea, eb = with_events(81, [(1.0, CO.event('camera_moved', 'cam-2', 1.0, 'its twin camera no longer matches')),
                              (1.5, CO.event('new_object', 'right cell', 1.5, 'a shape the twin does not hold, near the right dock'))])
o1 = E1['outcome']
E2, ea2, eb2 = with_events(83, [(3.5, CO.event('force_mismatch', 'left and right supply', 3.5, 'both drives draw more than the twin predicts'))])
o2 = E2['outcome']
check('EVENTS (the divergence monitor: the twin is wrong) stop a device by a stated table, never by a rule built in. A camera that '
      'moved is answered "pass" here: kept in the record, nothing stops. A new object in the right cell at 1.5 s is answered '
      '"stop" and concerns the right arm: its move is stopped as an EVENT ("%s"), the arm halted, and the device is barred (its '
      'later steps are blocked); the left arm finishes its three steps. An event that concerns every device (%s at 3.5 s) stops '
      'both: the left arm\'s spindle is stopped mid-work. A table that leaves an event kind out is refused'
      % (o1['stopped'].get('right: to dock', '')[:64], E2['events'][0]['kind']),
      [e['response'] for e in E1['events']] == ['pass', 'stop'] and o1['stopped'].get('right: to dock', '').startswith('event: new_object')
      and o1['done'] == ['left: to dock', 'left: drive screw', 'left: release'] and len(o1['blocked']) == 2 and list(E1['barred']) == ['right']
      and eb.arm.ramp is None and sorted(E2['barred']) == ['left', 'right'] and len(o2['stopped']) == 2
      and all(v.startswith('event: force_mismatch') for v in o2['stopped'].values()) and ea2.changer.running is None
      and 'every event kind' in bad(lambda: AT.run_plan(PL.Orchestrator(on('left', STEPS[:1]), 'halt_all'), {'left': AT.ToolStepper(ea, **ARGS)},
                                                         ea.step, ea.arm.now, 5.0, events=lambda: [], on_event=dict(new_object='stop'))),
      (E1['events'], o1, E1['barred'], o2, E2['halted_did']))

# ---- runs kept: the records of the runs above, counted
import json
RECS = [AT.record('driver and nut runner, screws in place', STEPS, R, dict(ARGS)),
        AT.record('a jam that stays', STEPS, R3, dict(ARGS)), AT.record('no screw', STEPS, R4, dict(ARGS)),
        AT.record('screw put in late, seen through', QUICK, V1, dict(ARGS, policy=POLICY, max_rounds=3)),
        AT.record('no screw ever, seen through', QUICK, V2, dict(ARGS, policy=POLICY, max_rounds=3)),
        AT.record('refused on paper', STEPS, V4, dict(ARGS, policy=POLICY, max_rounds=3))]
back = json.loads(json.dumps(RECS))
TL = AT.tally(back)
ds = TL['steps']['drive screw']
check('RUNS ARE KEPT, the stopped ones exactly as the completed ones: six of the runs above as plain data (they survive a round trip '
      'through JSON unchanged) and counted by step. Results: %s. The step "drive screw" was done %d times (%.2f to %.2f s) and '
      'stopped %d times, all not-seated; "to driver pocket" failed to settle on %d tries, one of them the try again its step allows '
      '(every try is a row). Where plans stop, '
      'and why, is a table, not a memory'
      % (', '.join('%s %d' % kv for kv in sorted(TL['results'].items())), ds['done'], min(ds['seconds']), max(ds['seconds']), sum(ds['stopped'].values()),
         TL['steps']['to driver pocket']['stopped']['not-settled']),
      back == RECS and TL['results'] == {'complete': 2, 'stopped': 2, 'rounds used up': 1, 'refused on paper': 1}
      and ds['done'] == 3 and ds['stopped'] == {'not-seated': 5} and TL['steps']['to driver pocket']['stopped'] == {'not-settled': 2}
      and TL['steps']['to driver pocket']['tried_again'] == 1 and RECS[5]['rounds'][0]['refused'] and RECS[3]['rounds'][0]['stop_kinds'] == ['not-seated'],
      (TL['results'], ds, TL['steps']['to driver pocket']))

# ---- a board with a fault, before the plan starts (found by the random plans: seeds 27 and 29 of ao_tools_random_selftest)
ts11, w11, db11 = C.cell(91, encoder=True)
ts11.run(0.5)
w11.screw = True
db11.line_dead = True                                   # the encoder's line goes dead while the spindle is idle
S11a = screened(ts11, STEPS[:3])                        # at that very instant: the board has not ticked since
ts11.run(ts11.arm.now() + 0.2)                          # an idle board still reads its encoder every period
S11b = screened(ts11, STEPS[:3])
R11, _s11 = carried_out(ts11, STEPS[:3])
check('a BOARD FAULT that is there before the plan starts (random plans 27 and 29 found this). An encoder line that goes dead while '
      'the spindle is IDLE is noticed by the board itself, which reads its encoder every period whether it runs or not: at the '
      'very instant of the cut the plan still passes on paper, 0.2 s later it is refused ON PAPER at the work step, naming the '
      'board\'s fault ("%s"), before anything moves. Carried out all the same, the work step stops as a FAULT, not as a plan '
      'that asked the wrong thing, so the stated policy for faults applies'
      % S11b['refused'].get('drive screw', '')[:120],
      S11a['ok'] and not S11b['ok'] and 'fault' in S11b['refused'].get('drive screw', '') and list(S11b['refused']) == ['drive screw']
      and R11['outcome']['stopped'].get('drive screw', '').startswith('fault:') and R11['outcome']['done'] == ['to dock'],
      (S11a['refused'], S11b['refused'], R11['outcome']))

# ---- the orchestrator itself dies in the middle of a step
import os
import tempfile


class PowerCut(Exception):
    pass


with tempfile.TemporaryDirectory() as tmp:
    CK = os.path.join(tmp, 'plan.json')
    ts12, w12, _d12 = C.cell(95)
    ts12.run(0.5)
    w12.screw = True

    def dies():
        ts12.step()
        if w12.t > 3.4 and ts12.changer.running:            # the spindle is turning
            raise PowerCut()
    try:
        AT.run_plan(PL.Orchestrator(STEPS, 'continue_independent'), {'arm': AT.ToolStepper(ts12, **ARGS)}, dies, ts12.arm.now, 60.0,
                    keep=AT.checkpoint_to(CK))
        died = False
    except PowerCut:
        died = True
    left_behind = (ts12.changer.running, ts12.changer.station_locked['dock'])
    # nobody talks to the dock's board now. The world goes on for a second
    _d12.host_dead = True
    drive_then, repeats_then = w12.su, _d12.repeats
    t_dead, t_off = w12.t, None
    while w12.t < t_dead + 1.0:
        ts12.step()
        if t_off is None and w12.su == 0.0:
            t_off = w12.t - t_dead
    drive_after, quiet_limit_s = w12.su, C.DOCK['project']['link']['host_silence_periods'] * C.SP['period']
    _d12.host_dead = False
    ts12.run(ts12.arm.now() + 0.2)                           # the new orchestrator listens before it speaks
    heard = ts12.faults()
    files = sorted(os.listdir(tmp))
    SNAP = json.load(open(CK))
    # ---- a new orchestrator: it has the plan, the file, and the scene as it stands
    REC = AT.recover(STEPS, SNAP)
    blind = screened(ts12, REC['left'])                      # the steps left, tried without making anything safe
    did12 = AT.ToolStepper(ts12, **ARGS).halt()
    safe12 = AT.make_safe(ts12, 'arm', None, None)
    Rs, _ = carried_out(ts12, safe12)
    again = screened(ts12, REC['left'])
    R12, _ = carried_out(ts12, REC['left'])
check('the ORCHESTRATOR ITSELF dies in the middle of a step (the spindle turning at %.2f N m, the dock locked). The dock\'s board is '
      'built to stop when its host is silent (cs-19: %d periods, %.2f s) and had been kept on by its host saying its last command '
      'again (%d times till then): %.3f s after the host died the board has turned the spindle off BY ITSELF (the drive at '
      '%.1f N m), with nobody there. The orchestrator that starts again first hears that from the board ("%s"). Where the plan '
      'stands is kept on '
      'disk at every step\'s start and end, whole or not at all (one file, no half-written one beside it). The orchestrator that '
      'starts again reads: done %s; under way, so neither known done nor not done: %s. Tried blind, the steps left are refused on '
      'paper ("%s"). It halts the device (%s), makes it safe (%s), screens the steps left from where the scene now stands (they '
      'pass) and runs them: the interrupted work is done again from its start and the whole plan completes. A snapshot of another '
      'plan is refused'
      % (drive_then, C.DOCK['project']['link']['host_silence_periods'], quiet_limit_s, repeats_then, t_off if t_off is not None else float('nan'),
         drive_after, heard[0][:96] if heard else '',
         SNAP['done'], REC['interrupted'], list(blind['refused'].values())[0][:70] if blind['refused'] else '', '; '.join(did12),
         ', '.join(s['name'] for s in safe12)),
      died and left_behind == ('drv', True) and drive_then > 0.1 and repeats_then >= 1 and t_off is not None and t_off <= quiet_limit_s + 0.03
      and t_off > quiet_limit_s / 2 and drive_after == 0.0 and len(heard) == 1 and 'turned its loop off by itself' in heard[0] and files == ['plan.json'] and SNAP['done'] == ['to dock'] and REC['interrupted'] == ['drive screw']
      and [s['name'] for s in REC['left']] == [s['name'] for s in STEPS[1:]] and REC['left'][0]['after'] == [] and not blind['ok']
      and did12 == ['spindle stopped'] and [s['kind'] for s in safe12] == ['finish'] and Rs['outcome']['complete'] and again['ok']
      and R12['outcome']['complete'] and ts12.changer.on_arm == 'nut' and ts12.changer.running is None
      and 'not of this plan' in bad(lambda: AT.recover(STEPS[:1], SNAP)), (died, left_behind, files, SNAP, blind['refused'], did12, again['refused'], R12['outcome']))

# ---- two more that the random plans found (seeds 1012 and 1260 of a 600-plan run, 2026-12-29)
ts13, w13, _d13 = C.cell(97)
ts13.run(0.5)
w13.screw = True
TWICE = [to('to driver pocket', 'rack_d', []), at('take again', 'take', 'rack_d', ['to driver pocket'])]      # the driver is already on the arm
S13 = screened(ts13, TWICE)
R13, _ = carried_out(ts13, TWICE)
c13 = ts13.changer
OPEN = STEPS[:2]                                                                                              # ends with the spindle on the seated screw
ts14, w14, _d14 = C.cell(98)
ts14.run(0.5)
w14.screw = True
S14 = screened(ts14, OPEN)
R14, _ = carried_out(ts14, OPEN)
check('two more that random plans found. A REFUSED step changes nothing: a take with a head already on the arm is refused on paper '
      'and in the world ("%s"), and the head is on the arm and nowhere else (it used to be left seated in the pocket as well: the '
      'sequence had arrived before it was refused). A plan that ENDS WITH SOMETHING UNDER WAY is told so on paper and not '
      'silently passed as finished: %s. It still passes (a plan may be one part of a job), and the world ends as told'
      % (S13['refused'].get('take again', '')[:60], '; '.join(S14['ends_open'].get('arm', []))),
      not S13['ok'] and list(S13['refused']) == ['take again'] and list(R13['outcome']['stopped']) == ['take again']
      and (c13.on_arm, c13.seated['rack_d'], c13.mated) == ('drv', None, None) and S13['ends_open'] == {}
      and S14['ok'] and len(S14['ends_open']['arm']) == 2 and R14['outcome']['complete'] and ts14.changer.running == 'drv'
      and screened(ts14, [at('release', 'finish', 'dock', [])])['ends_open'] == {}
      and screened(ts13, [dict(to('to dock', 'dock', []), takes=['dock area'])])['ends_open'] == {'arm': ["the shared place 'dock area' is still held"]},
      (S13['refused'], c13.seated, S14['ends_open']))

# ---- two arms in ONE space: the screen with the clearance check (ao_clear)
import math


def planar(base_x, side):
    """The made-up cell has no geometry of its own; for this check each arm is two links of 0.4 m, three spheres of 0.05 m."""
    def spheres(pose):
        ex, ey = 0.4 * math.cos(pose['a']), 0.4 * math.sin(pose['a'])
        tx, ty = ex + 0.4 * math.cos(pose['a'] + pose['b']), ey + 0.4 * math.sin(pose['a'] + pose['b'])
        return [((base_x + side * x, y, 0.0), 0.05) for x, y in ((ex, ey), ((ex + tx) / 2, (ey + ty) / 2), (tx, ty))]
    return spheres


d_left = planar(0.0, 1)(C.POSE['dock'])[-1][0]
CLEAR = dict(reach=dict(left=planar(0.0, 1), right=planar(2 * d_left[0], -1)), clearance_m=0.05, samples=200,    # the two docks are one place
             lever_m=dict(left=dict(a=0.8, b=0.4), right=dict(a=0.8, b=0.4)),   # the tool: both 0.4 m links from the first joint's axis, one from the second's
             stray_rad=dict(left=dict(a=0.0, b=0.0), right=dict(a=0.0, b=0.0)))     # selftest choice: the joints on the plan's line
a6, _wa6, b6, _wb6 = two(45)
scr2 = lambda steps: AT.screen(lambda: PL.Orchestrator(steps, 'halt_all'), {'left': TS.paper(a6), 'right': TS.paper(b6)}, ARGS, clear=CLEAR)
FREE = on('left', STEPS[:4]) + on('right', STEPS[:4])
M_free, M_one = scr2(FREE), scr2(ONE)
check('two arms in ONE space (each given as three spheres; the two docks one and the same place): the plan in which nothing orders '
      'one arm against the other passes every other check on paper and is REFUSED by the clearance check, %d pairs of steps that '
      'could meet (e.g. %s %s against %s %s, the spheres %.2f m into each other). The same plan with the shared place "dock '
      'area" taken and freed by both arms passes: what the plan orders is all that is trusted, not its times'
      % (len(M_free['may_meet']), M_free['may_meet'][0]['a'][1], M_free['may_meet'][0]['a'][2], M_free['may_meet'][0]['b'][1], M_free['may_meet'][0]['b'][2],
         -min(x['gap_m'] for x in M_free['may_meet'])),
      not M_free['ok'] and not M_free['refused'] and M_free['may_meet'] and M_one['ok'] and M_one['may_meet'] == []
      and screened(a6, STEPS[:4])['may_meet'] is None, (M_free['may_meet'][:3], M_one['may_meet'], M_one['refused']))

# ---- a joint that jams in a move: with the arm's following-error guard (controlspace ArmScene.guard) the plan knows at once
def jam_run(guarded, seed=101):
    ts_, w_, _d = C.cell(seed)
    ts_.run(0.5)
    if guarded:
        ts_.arm.guard(dict(a=0.05, b=0.05), 0.1, None)
    pushed = [0.0]

    def each():
        if w_.t >= 1.3:
            w_.stuck['a'] = True
        if abs(w_.u['a']) >= 20.0 * (1 - 1e-9):
            pushed[0] += C.DT
    r, _st = carried_out(ts_, STEPS[:3], each=each)
    return r, pushed[0], ts_, screened(ts_, STEPS[:1])


J0, push_no, tj0, scr_no = jam_run(False)
J1, push_yes, tj1, scr_yes = jam_run(True)
stop0, stop1 = J0['outcome']['stopped']['to dock'], J1['outcome']['stopped']['to dock']
check('a joint JAMS 0.8 s into the first move. With no guard the plan learns of it when the move\'s time and the settle time are up: '
      'stopped as %s after %.2f s, the drive at its limit against the jam for %.2f s. With the arm\'s following-error guard the '
      'step stops as a %s after %.2f s ("%s"), the push lasted %.2f s, and the steps after it are blocked as before. On paper an '
      'arm with no guard is named for it (%d joints), an arm with one is not'
      % (stop0.split(':')[0], J0['time_s'], push_no, stop1.split(':')[0], J1['time_s'], stop1[7:70], push_yes,
         len([x for x in scr_no['not_stated'] if 'following-error guard' in x])),
      stop0.startswith('not-settled') and push_no > 2.0 and stop1.startswith('fault: joint \'a\'') and J1['time_s'] < 1.2 and push_yes < 0.2
      and sorted(J1['outcome']['blocked']) == ['drive screw', 'release'] and len(tj1.arm.trips) == 1
      and len([x for x in scr_no['not_stated'] if 'following-error guard' in x]) == 2
      and not [x for x in scr_yes['not_stated'] if 'following-error guard' in x], (stop0, push_no, stop1, push_yes, J1['time_s'], scr_no['not_stated']))

# ---- the twin against the drives: the arm carries something else than the plan says
def watched(seed, each=None, steps=None):
    ts_, w_, _d = C.cell(seed)
    ts_.run(0.5)
    w_.screw = True
    fw = AT.ForceWatch(ts_, 'arm', hold_of, dict(a=0.5, b=0.15), 1.0, 0.2)
    orch = PL.Orchestrator(steps or STEPS, 'halt_all')
    r = AT.run_plan(orch, {'arm': AT.ToolStepper(ts_, **ARGS)}, lambda: (ts_.step(), each(ts_, w_) if each else None), ts_.arm.now, 120.0,
                    events=fw.poll, on_event=ON_EVENT, whose=lambda e: 'arm')
    return r, fw, ts_, w_


wt = lambda n, after: dict(name=n, device='arm', kind='wait', goal=dict(seconds=3.0), after=after)
CALM = [to('to away', 'away', []), wt('stand with the driver', ['to away']), to('to driver pocket', 'rack_d', ['stand with the driver']),
        at('put driver', 'put_down', 'rack_d', ['to driver pocket']), wt('stand empty', ['put driver']), to('to nut pocket', 'rack_n', ['stand empty']),
        at('take nut runner', 'take', 'rack_n', ['to nut pocket']), wt('stand with the nut runner', ['take nut runner'])]
W0, fw0, _t, _w = watched(111, steps=CALM)
WF, fwf, _tf, _wf = watched(114)
HOLD = [to('to away', 'away', []), dict(name='hold', device='arm', kind='wait', goal=dict(seconds=4.0), after=['to away']), to('to dock', 'dock', ['hold'])]
W1, fw1, tw1, ww1 = watched(112, lambda ts_, w_: setattr(w_, 'kg', 0.0) if w_.t >= 4.0 else None, HOLD)          # the head falls off the arm
W2, fw2, _t2, _w2 = watched(113, lambda ts_, w_: setattr(w_, 'kg', ts_.carried_kg() + 0.3) if 4.0 <= w_.t else None, HOLD)   # 0.3 kg more than stated
e1, e2 = W1['events'], W2['events']
check('THE TWIN AGAINST THE DRIVES (force_mismatch, the classical way: while an arm stands, what each joint\'s loop commands against '
      'what the twin says it holds there with what the scene believes it carries). A plan that stands three times, with the '
      'driver, empty and with the nut runner, is looked at for %.1f s and nothing is raised: the two never differ by more than '
      '%.3f N m at joint a (%.1f allowed, a selftest choice); the ten-step work plan raises nothing either (it never stands a '
      'second with its load unchanged: looked at for %.1f s). The head FALLS OFF while the arm waits: %.2f s later joint a reports %.2f N m less than the twin expects ("%s"), '
      'the wait is stopped as an event and the move after it never starts. A load 0.3 kg HEAVIER than stated is found the same '
      'way (%.2f N m more). Not looked at while the arm moves, while a spindle runs, or in the first second after a load change'
      % (fw0.looks * C.DT, fw0.worst['a'], 0.5, fwf.looks * C.DT, e1[0]['time_s'] - 4.0 if e1 else float('nan'), -e1[0]['magnitude'] if e1 else float('nan'),
         e1[0]['evidence'][:72] if e1 else '', e2[0]['magnitude'] if e2 else float('nan')),
      W0['outcome']['complete'] and W0['events'] == [] and fw0.looks * C.DT > 5.0 and fw0.worst['a'] < 0.25 and fw0.not_watched == []
      and WF['outcome']['complete'] and WF['events'] == []
      and e1 and e1[0]['kind'] == 'force_mismatch' and e1[0]['subject'] == "arm joint 'a'" and 0.2 <= e1[0]['time_s'] - 4.0 < 1.5
      and abs(-e1[0]['magnitude'] - tw1.carried_kg() * C.G * 0.5) < 0.3 and W1['outcome']['stopped'].get('hold', '').startswith('event: force_mismatch')
      and 'to dock' in W1['outcome']['blocked'] and e2 and abs(e2[0]['magnitude'] - 0.3 * C.G * 0.5) < 0.3
      and 'quiet_s' in bad(lambda: AT.ForceWatch(tw1, 'arm', hold_of, dict(a=0.5), None, 0.2))
      and 'joint' in bad(lambda: AT.ForceWatch(tw1, 'arm', hold_of, dict(z=0.5), 1.0, 0.2)), (W0['outcome'], W0['events'], fw0.worst, e1, e2, W1['outcome']))

# ---- a joint's board RESTARTS in the middle of a plan (a brown-out, a watchdog): nothing drives the joint until it is up
def restarted(seed, when, comes_up='hold', back=None):
    ts_, w_, _d = C.cell(seed)
    ts_.run(0.5)
    w_.screw = True
    if comes_up != 'hold':
        ts_.arm.loops['a'].at_restart = comes_up        # this board is stated to come up off
    seen = dict(at=None, q=None, fell=0.0, down_fell=0.0)

    def advance():
        ts_.step()
        if seen['at'] is None and w_.t >= when:
            seen['at'], seen['q'] = w_.t, w_.q['a']
            ts_.arm.restart('a')
        if seen['at'] is not None:
            if 'a' in ts_.arm.not_driven():
                seen['down_fell'] = max(seen['down_fell'], abs(w_.q['a'] - seen['q']))
            if w_.t <= seen['at'] + 0.5:             # how far it gave way: looked at for half a second (a selftest choice)
                seen['fell'] = max(seen['fell'], abs(w_.q['a'] - seen['q']))
    policy = dict({k: 'give_up' for k in AT.STOP_KINDS}, fault='resume')
    return AT.supervise(STEPS[:5], 'halt_all', {'arm': ts_}, ARGS, advance, ts_.arm.now, 60.0, policy, 3, back or {}), seen, ts_, w_


B1, sb1, tb1, wb1 = restarted(121, 1.3)
B2, sb2, tb2, wb2 = restarted(122, 3.2)
B3, sb3, tb3, wb3 = restarted(123, 1.3, comes_up='off')
st1 = B1['rounds'][0]['run']['outcome']['stopped']
st2 = B2['rounds'][0]['run']['outcome']['stopped']
check('A JOINT\'S BOARD RESTARTS in the middle of a plan. In a move: the step ends at once as a fault ("%s"); the plan WAITS the '
      '%.3f s until the board is up again instead of using up its rounds on a board that cannot answer, and goes on from where '
      'the arm then stands: complete in %d rounds. Nothing drove the joint meanwhile and this arm has no brake: it gave way %.4f rad '
      'in that time. '
      'While the screw is driven (the arm locked onto the docked head, and the dock\'s lock holds it): the work ends as a '
      'fault the same way though no command was being sent to the joint, the spindle is stopped, the scene made safe (%s) and '
      'the plan completes in %d rounds; the arm did not move (%.4f rad). A board stated to come up OFF leaves its joint undriven: the plan ends "%s" and names it (%s)'
      % (st1.get('to dock', '')[:46], B1['rounds'][0]['waited_s'], len(B1['rounds']), sb1['down_fell'], ', '.join(B2['rounds'][0]['safe']['arm']),
         len(B2['rounds']), sb2['fell'], B3['result'], B3['rounds'][0].get('not_driven')),
      B1['result'] == 'complete' and len(B1['rounds']) == 2 and st1.get('to dock', '').startswith("fault: joint 'a' is not driven")
      and 0.0 < B1['rounds'][0]['waited_s'] < 0.05 and sb1['down_fell'] > 0.0
      and B2['result'] == 'complete' and len(B2['rounds']) == 2 and st2.get('drive screw', '').startswith("fault: joint 'a' is not driven")
      and B2['rounds'][0]['safe']['arm'] == ["safe: arm finish at 'dock'"] and sb2['down_fell'] == 0.0 and sb2['fell'] < 1e-6 and tb2.changer.running is None
      and B3['result'] == 'not made safe' and B3['rounds'][0]['not_driven'] == {'arm': {'a': 'its board is up with no controller running'}}
      and len(B3['rounds']) == 1, (B1['result'], st1, B1['rounds'][0].get('waited_s'), sb1, B2['result'], st2, B2['rounds'][0].get('safe'), sb2, B3['result'], B3['rounds'][0].get('not_driven')))

# ---- something in the way that GIVES: the loop pushes through it, the guard is content; the drive shows it
def into(seed, wall, tol, standing=False, plan=None):
    ts_, w_, _d = C.cell(seed)
    ts_.run(0.5)
    w_.screw = True
    ts_.arm.guard(dict(a=0.05, b=0.05), 0.1, None)
    if wall:
        w_.wall['a'] = wall
    cw = AT.ContactWatch(ts_, 'arm', hold_of, tol, 0.3, 0.05) if tol else None
    fw = AT.ForceWatch(ts_, 'arm', hold_of, dict(a=0.5, b=0.15), 1.0, 0.2) if standing else None
    peak = [0.0]

    def advance():
        ts_.step()
        peak[0] = max(peak[0], abs(w_.wall_nm['a']))
        if w_.wall_nm['a'] and not hasattr(w_, 'touched_at'):
            w_.touched_at = w_.t
    r = AT.run_plan(PL.Orchestrator(plan or STEPS, 'halt_all'), {'arm': AT.ToolStepper(ts_, **ARGS)}, advance, ts_.arm.now, 120.0,
                    events=lambda: (cw.poll() if cw else []) + (fw.poll() if fw else []), on_event=ON_EVENT, whose=lambda e: 'arm')
    return r, cw, peak[0], ts_, w_


WIDE = dict(a=20.0, b=5.0)                              # the drives' limits: nothing is beyond them, so this run only MEASURES
C0, cw0, _p0, _tc0, _wc0 = into(131, None, WIDE)
C_TOL = {j: round(3.0 * v, 2) for j, v in cw0.worst.items()}        # a selftest choice: three times the ordinary difference
C1, cw1, _p1, _tc1, _wc1 = into(132, None, C_TOL)
HARD, SOFT = (0.9, 40.0), (0.9, 10.0)                   # something in joint a's way from 0.9 rad on, giving 40 or 10 N m a rad
C2, _c2, p2, tc2, wc2 = into(133, HARD, None)
C3, cw3, p3, tc3, wc3 = into(133, HARD, C_TOL)
STAND = [to('to dock', 'dock', []), dict(name='hold', device='arm', kind='wait', goal=dict(seconds=3.0), after=['to dock'])]
C4, cw4, p4, _tc4, _wc4 = into(134, SOFT, C_TOL, plan=STAND)
C5, cw5, p5, _tc5, _wc5 = into(134, SOFT, C_TOL, standing=True, plan=STAND)
ev3, ev5 = C3['events'], C5['events']
check('SOMETHING IN THE WAY THAT GIVES. Over the ten-step plan the drives differ from what the twin says holds the arm at the pose '
      'it is passing by at most %.2f N m (joint a) and %.2f (joint b): what it takes to move. The contact watch is stated from '
      'that (three times: %s N m, a selftest choice) and raises nothing in an ordinary plan. A stiff thing in joint a\'s way '
      '(40 N m a rad from 0.9 rad): with the guard alone the move ARRIVES, never more than 0.05 rad behind its setpoint, and the '
      'arm has pressed %.1f N m into it; the guard speaks only %.2f s after touching, when the drive has stood at its limit for '
      'its 0.1 s (load and push together reach it here; a little less push and it would say nothing). With the contact watch the move is stopped %.3f s after touching, '
      'at %.1f N m ("%s"); the arm then holds where it stopped, still pressing %.1f N m: a retreat is a move into what is not '
      'known and is not made by itself. A soft thing (10 N m a rad) stays inside what a move may take (%.1f N m pressed, nothing '
      'raised in the move); standing, the force watch finds it (%d event: %.1f N m more than the twin expects)'
      % (cw0.worst['a'], cw0.worst['b'], ' / '.join('%.2f' % C_TOL[j] for j in ('a', 'b')), p2, (tc2.arm.trips[0]['time_s'] - wc2.touched_at) if tc2.arm.trips else float('nan'),
         ev3[0]['time_s'] - wc3.touched_at if ev3 else float('nan'),
         p3, ev3[0]['evidence'][:58] if ev3 else '', abs(wc3.wall_nm['a']), p4, len(ev5), abs(ev5[0]['magnitude']) if ev5 else float('nan')),
      C0['outcome']['complete'] and not C0['events'] and cw0.looks > 1000 and C1['outcome']['complete'] and not C1['events']
      and 'to dock' in C2['outcome']['done'] and p2 > 10.0 and len(tc2.arm.trips) == 1 and 'stood at its limit' in tc2.arm.trips[0]['why']
      and tc2.arm.trips[0]['time_s'] - wc2.touched_at > 3 * (ev3[0]['time_s'] - wc3.touched_at if ev3 else 9)
      and ev3 and ev3[0]['kind'] == 'force_mismatch' and C3['outcome']['stopped'].get('to dock', '').startswith('event: force_mismatch')
      and p3 < 0.5 * p2 and len(C3['outcome']['blocked']) == 9 and 0.05 <= ev3[0]['time_s'] - wc3.touched_at < 0.5
      and C4['outcome']['complete'] and not C4['events'] and 2.0 < p4 < C_TOL['a']
      and len(ev5) == 1 and 'standing' in ev5[0]['evidence'] and C5['outcome']['stopped'].get('hold', '').startswith('event: force_mismatch'),
      (cw0.worst, C_TOL, C1['events'], p2, p3, ev3, C3['outcome'], p4, C4['events'], ev5))

# ---- three more the review found: numbers that could never work, a halt that dropped a load, an event said only once
def standing_halt(seed, twin, extra_kg, jam_off):
    """The arm stands, guarded, with or without the twin's holding figure (guard's load_of). Either it carries extra_kg the
    scene does not know of (a heavier part: what ForceWatch reports), or joint a is jammed and then told jam_off rad
    further (something holds it off its setpoint). Then it is halted, as run_plan's stop() does, and watched for 1.5 s
    (WATCH_S). -> (what the halt did, the farthest each joint moved after it, trips, joint a's setpoint minus
    where it is right after the halt, its drive then, the twin's figure)"""
    ts_, w_, _d = C.cell(seed)
    ts_.arm.guard(dict(a=0.05, b=0.05), 0.1, (lambda j, pose: hold_of('arm', pose, ts_.carried_kg())[j]) if twin else None)
    ts_.run(1.0)                            # the arm settles where it is turned on (1.0 s: a selftest choice)
    w_.kg += extra_kg
    if jam_off is not None:
        w_.stuck['a'] = True
        ts_.arm.command(dict(ts_.arm.pose(), a=ts_.arm.loops['a'].setpoint + jam_off))
        ts_.run(ts_.arm.now() + 0.02)       # long enough for the loop to gather a push against the jam (a selftest choice)
    else:
        ts_.run(ts_.arm.now() + 4.0)        # long enough for the loops to take the unknown load up (a selftest choice)
    q0 = dict(w_.q)
    did = AT.ToolStepper(ts_, **ARGS).halt()
    sp_off, drive = ts_.arm.loops['a'].setpoint - w_.q['a'], ts_.arm.loops['a'].output
    worst = {j: 0.0 for j in w_.q}
    t_end = ts_.arm.now() + WATCH_S
    while ts_.arm.now() < t_end:
        ts_.step()
        for j in w_.q:
            worst[j] = max(worst[j], abs(w_.q[j] - q0[j]))
    return did, worst, len(ts_.arm.trips), sp_off, drive, hold_of('arm', None, ts_.carried_kg())['a']


UNK = 1.0                                               # kg the scene does not know of: a selftest choice
WATCH_S = 1.5                                           # s the arm is watched after a halt: a selftest choice
H_bare, H_twin = standing_halt(7, False, UNK, None), standing_halt(7, True, UNK, None)
JAM = 0.01                                              # rad joint a is told past where it is jammed: a selftest choice
# seeds 7, 8 and 15, the guard (0.05 rad for 0.1 s), the force watch's numbers, 60 s and 3 rounds: selftest choices (as above)
J_bare, J_twin = standing_halt(8, False, 0.0, JAM), standing_halt(8, True, 0.0, JAM)
ts15, w15, _d15 = C.cell(15)
ts15.run(0.5)
ts15.arm.guard(dict(a=0.05, b=0.05), 0.1, None)
w15.kg += UNK                                           # heavier than the scene believes, all the time
fw15 = AT.ForceWatch(ts15, 'arm', hold_of, dict(a=0.5, b=0.15), 1.0, 0.2)
SAY = AT.supervise([wt('w1', []), wt('w2', ['w1'])], 'halt_all', {'arm': ts15}, ARGS, ts15.step, ts15.arm.now, 60.0,
                   dict(POLICY, event='resume'), 3, {}, events=fw15.poll, on_event=ON_EVENT, whose=lambda e: 'arm')
say_stops = [r['run']['outcome']['stopped'] for r in SAY['rounds'] if 'run' in r]
# settle_s 0.5 with rest_s 0.6: the review's numbers, selftest choices
r_eq, r_over = bad(lambda: AT.ToolStepper(ts15, **dict(ARGS, rest_s=ARGS['settle_s']))), bad(lambda: AT.ToolStepper(ts15, **dict(ARGS, settle_s=0.5, rest_s=0.6)))
check('three more the review found. A stepper whose rest_s is not shorter than its settle_s could never count a move as done and is '
      'refused, equal ("%s") or longer ("%s"). A HALT of a standing arm that carries %.1f kg the scene does not '
      'know of leaves its loops alone: without the twin\'s figure the halt did %s and the joints moved at most %.6f / %.6f rad in the '
      '%.1f s after it (%d trips); with it, did %s and moved %.6f / %.6f rad (%d trips). A joint jammed and told %.2f rad further IS '
      'eased: with the twin\'s figure the halt says "%s", joint a\'s setpoint is %.2g rad from where it stands and its drive %.3f N m (the '
      'twin: %.3f); without it the halt says "%s" and the setpoint is put where it stands (%.2g rad). ForceWatch says its event again while the '
      'difference lasts: a plan of two waits under a policy that resumes after an event is stopped by it in each of its %d rounds '
      '(%s) and ends "%s"'
      % (r_eq[13:56], r_over[13:56], UNK, H_bare[0], H_bare[1]['a'], H_bare[1]['b'], WATCH_S, H_bare[2], H_twin[0], H_twin[1]['a'], H_twin[1]['b'],
         H_twin[2], JAM, '; '.join(J_twin[0]) or 'did nothing', J_twin[3], J_twin[4], J_twin[5], '; '.join(J_bare[0]) or 'nothing', J_bare[3], len(say_stops),
         ', '.join(sorted({w_.split(':')[0] for s_ in say_stops for w_ in s_.values()})), SAY['result']),
      'not shorter than settle_s' in r_eq and 'not shorter than settle_s' in r_over
      # 'did not move': less than 1e-6 rad; 'at' a figure: within 1e-9 (selftest choices)
      and H_bare[0] == [] and H_twin[0] == [] and max(H_bare[1].values()) < 1e-6 and max(H_twin[1].values()) < 1e-6
      and H_bare[2] == 0 and H_twin[2] == 0
      and any('push taken off a' in x for x in J_twin[0]) and abs(J_twin[3]) < 1e-9 and abs(J_twin[4] - J_twin[5]) < 1e-9 and abs(J_bare[3]) < 1e-9
      and SAY['result'] != 'complete' and len(say_stops) == 3
      and all(list(s_) == ['w1'] and s_['w1'].startswith('event: force_mismatch') for s_ in say_stops),
      (r_eq, r_over, H_bare, H_twin, J_bare, J_twin, SAY['result'], say_stops))

# ---- how fast a joint REALLY turned, against its stated limit (the paper's check bounds the setpoint only)
def speed_run(profile, seed):
    ts_s, _ws, _ds = C.cell(seed, velocity=dict(a=V_LIM))
    secs = ts_s.arm.least_seconds([ts_s.arm.pose(), C.POSE['dock']], profile)[0] * (1 + 1e-6)      # the fastest move the paper allows
    R_ = AT.run_plan(PL.Orchestrator([dict(name='go', device='arm', kind='move_to', goal=dict(pose=C.POSE['dock'], seconds=secs, profile=profile))],
                                     'halt_all'), {'arm': AT.ToolStepper(ts_s, **ARGS)}, ts_s.step, ts_s.arm.now, 60.0)
    return secs, R_


V_LIM = 1.0                                                 # rad/s for joint a: selftest choice
(sec_l, RL), (sec_s, RS) = speed_run('line', 71), speed_run('smooth', 72)
ol, os_ = RL['steps'][0].get('over_speed', {}), RS['steps'][0].get('over_speed', {})
check('a joint SEEN to turn faster than it is stated to is said in its step\'s row. Joint a is stated to turn %g rad/s at most and '
      'the move is the fastest the paper allows. As a straight ramp (%.2f s) the setpoint never asks more, yet the joint, catching '
      'up, was seen at %.3f rad/s (%.2f times its limit); smooth (%.2f s) it was seen at %s. Neither stops the step (%s, %s): what a '
      'drive unit does above its stated speed is its maker\'s to say'
      % (V_LIM, sec_l, ol.get('a', {}).get('seen_rad_s', float('nan')), ol.get('a', {}).get('seen_rad_s', float('nan')) / V_LIM, sec_s,
         ('%.3f rad/s' % os_['a']['seen_rad_s']) if 'a' in os_ else 'no more than its limit', RL['steps'][0]['result'], RS['steps'][0]['result']),
      'a' in ol and ol['a']['limit_rad_s'] == V_LIM and ol['a']['seen_rad_s'] > V_LIM and 'b' not in ol
      and os_.get('a', dict(seen_rad_s=0.0))['seen_rad_s'] < ol['a']['seen_rad_s'] and RL['outcome']['complete'] and RS['outcome']['complete'],
      (sec_l, ol, sec_s, os_))

# ---- a stop the board did not take (a lost or refused frame) is asked again until it is taken, and said meanwhile
ts_u, _wu, _du = C.cell(81)
ts_u.move(C.POSE['dock'], 2.0, 'smooth')
ts_u.run(ts_u.arm.now() + 3.5)
ru = ts_u.work('dock', 0.5, 20.0, False)
ts_u.run(ts_u.arm.now() + 0.5)
lp_u = ts_u.spindles['drv']['loop']
real_cmd, lost = lp_u.command, {'n': 0}
LOSE = 3                                                    # selftest choice: how many stops are not taken


def lossy(*a_, **k_):
    if k_.get('enable') is False and lost['n'] < LOSE:
        lost['n'] += 1
        return 'rejected-busy'
    return real_cmd(*a_, **k_)


lp_u.command = lossy
is_on = lambda: bool((lp_u.report() or {}).get('enable'))
on_before = is_on()
ts_u.stop()
said_u, on_after = list(ts_u.faults()), is_on()
steps_u = 0
while ts_u.unstopped and steps_u < 1000:
    ts_u.step()
    steps_u += 1
lp_u.command = real_cmd
ts_u.run(ts_u.arm.now() + 0.2)                 # selftest choice: time for the board's next report to arrive
check('a STOP the spindle\'s board does not take is asked again: the first %d stops are answered "rejected-busy" (the loop on '
      'before: %s; still on after the scene\'s stop: %s). The scene says so ("%s") and asks again every step: after %d more '
      'steps the board has taken it (its next report says the loop is on: %s) and nothing is said any more (%s)'
      % (LOSE, on_before, on_after, (said_u[-1] if said_u else '')[:90], steps_u, is_on(), ts_u.faults()),
      ru['ok'] and on_before and on_after and said_u and 'did not take its stop' in said_u[-1] and steps_u == LOSE
      and not is_on() and not ts_u.unstopped and not any('did not take' in f for f in ts_u.faults()), (ru, said_u, steps_u))

print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
