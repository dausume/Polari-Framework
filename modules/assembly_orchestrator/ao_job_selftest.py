"""Selftest of assembly_orchestrator.custom.ao_job: one call for a job on the made-up cell of robot_mounts
(tool_scene_cases): seen through, kept on disk, taken up again by the next orchestrator after this one dies.
Every number is a selftest choice.
From modules/:  PYTHONPATH=.:.. python3 -m assembly_orchestrator.ao_job_selftest
"""
import json
import os
import shutil
import sys
import tempfile

from assembly_orchestrator.custom import ao_job as JB
from assembly_orchestrator.custom import ao_tools as AT
from robot_mounts.custom import tool_scene_cases as C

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


class Died(Exception):
    pass


to = lambda name, where, after: dict(name=name, device='arm', kind='move_to', goal=dict(pose=C.POSE[where], seconds=2.0, profile='smooth'), after=after)
at = lambda name, kind, station, after: dict(name=name, device='arm', kind=kind, goal=dict(station=station), after=after)
work = lambda name, torque, speed, after: dict(name=name, device='arm', kind='work', after=after,
                                               goal=dict(station='dock', torque_nm=torque, speed_rad_s=speed, let_go=False, until=dict(seated_within_s=2.5)))
STEPS = [to('to dock', 'dock', []), work('drive screw', 0.8, 20.0, ['to dock']), at('release', 'finish', 'dock', ['drive screw']),
         to('to driver pocket', 'rack_d', ['release']), at('put driver', 'put_down', 'rack_d', ['to driver pocket']),
         to('to nut pocket', 'rack_n', ['put driver']), at('take nut runner', 'take', 'rack_n', ['to nut pocket']),
         to('to dock again', 'dock', ['take nut runner']), work('run nut', 0.4, 15.0, ['to dock again']), at('release again', 'finish', 'dock', ['run nut'])]


def hold_of(device, pose, kg):
    return {j: -(p['load'] - kg * C.G * p['lever']) for j, p in C.PHYS.items()}


def stated(ts, **change):
    return dict(dict(on_stop='continue_independent', stepper=dict(dwell={}, settle_s=1.5, settled_rad=0.002, rest_s=0.05, stalled_rad_s=0.01),
                     policy={'refused': 'give_up', 'not-settled': 'resume', 'not-seated': 'resume', 'fault': 'give_up', 'event': 'give_up', 'timeout': 'give_up'},
                     max_rounds=3, max_s=60.0, back={}, standing=dict(hold_of=hold_of, limit={'arm': dict(a=9.0, b=3.0)}), clear=None,
                     watches=[AT.ForceWatch(ts, 'arm', hold_of, dict(a=0.5, b=0.15), 1.0, 0.2)],
                     on_event=dict(new_object='stop', object_update='stop', camera_moved='pass', force_mismatch='stop', alignment_mismatch='stop'),
                     whose=lambda e: 'arm', kit=None, who='the selftest', if_held='take over'), **change)


def cell(seed):
    ts, w, db = C.cell(seed)
    ts.run(0.5)
    ts.arm.guard(dict(a=0.05, b=0.05), 0.1, None)
    w.screw = True
    return ts, w, db


with tempfile.TemporaryDirectory() as tmp:
    CK, RECS = os.path.join(tmp, 'job.checkpoint.json'), os.path.join(tmp, 'runs.jsonl')
    lines = lambda: JB.records(RECS)[0]
    # ---- a job that goes well
    ts, w, db = cell(201)
    J = JB.run_job('driver and nut runner', STEPS, {'arm': ts}, stated(ts), ts.step, ts.arm.now, CK, RECS)
    rec = lines()
    check('ONE CALL for a job: screened on paper (with the standstill check), run with the arm\'s following-error guard on, the force '
          'watch as its source of events and where it stands kept on disk at every step, then kept as one line of a record. The '
          'ten-step job completes (%.1f s); the checkpoint is removed; the record states every choice it ran with, among them '
          'that the clearance check was NOT asked for (clear: %r) and what watched it (%s). Every choice must be stated: a job '
          'with one left out is refused ("%s")'
          % (J['record']['time_s'], rec[0]['stated']['clear'], rec[0]['stated']['watches'][0],
             bad(lambda: JB.run_job('x', STEPS, {'arm': ts}, {k: v for k, v in stated(ts).items() if k != 'clear'}, ts.step, ts.arm.now, CK, RECS))[-22:]),
          J['result'] == 'complete' and J['recovered'] is None and not os.path.exists(CK) and len(rec) == 1 and rec[0]['result'] == 'complete'
          and rec[0]['stated']['clear'] is None and rec[0]['stated']['watches'] == ['<ForceWatch>'] and rec[0]['stated']['max_rounds'] == 3
          and 'missing: clear' in bad(lambda: JB.run_job('x', STEPS, {'arm': ts}, {k: v for k, v in stated(ts).items() if k != 'clear'}, ts.step, ts.arm.now, CK, RECS))
          and 'not known' in bad(lambda: JB.run_job('x', STEPS, {'arm': ts}, stated(ts, speed=1), ts.step, ts.arm.now, CK, RECS)), (J['result'], rec[:1]))

    # ---- the orchestrator dies twice in one job; each time the next one takes it up
    ts, w, db = cell(203)
    deaths = [3.4]                                      # world times at which the orchestrator of the moment dies

    def mortal():
        ts.step()
        if deaths and w.t >= deaths[0]:
            deaths.pop(0)
            raise Died()

    runs, between = [], []
    for n_run in range(3):
        if n_run == 1:
            deaths.append(w.t + 4.0)                    # the second one dies 4 s after it starts
        try:
            runs.append(JB.run_job('driver and nut runner, orchestrator dying', STEPS, {'arm': ts}, stated(ts), mortal, ts.arm.now, CK, RECS))
        except Died:
            runs.append(None)
            db.host_dead = True                         # nobody talks to the dock's board while no orchestrator is there
            ts.run(ts.arm.now() + 1.0)
            between.append((json.load(open(CK)), w.su, ts.changer.running))
            db.host_dead = False
    rec = lines()
    last = runs[-1]
    check('THE ORCHESTRATOR DIES TWICE in one job (at 3.4 s with the spindle turning, and the next one 4 s after it starts) and each time the next one takes '
          'the job up from the file. After the first death the file says: done %s, under way %s; a second later the dock\'s board '
          'has stopped the spindle by itself (drive %.1f N m). The second orchestrator halts, makes safe and goes on; it '
          'dies too, with %d steps done. The third (to make safe: %s) finishes: %d steps were left, the plan is complete, the driver is in its '
          'pocket and the nut runner on the arm. Only the run that ended is in the record (%d line more), and it says what it '
          'was taken up from; the checkpoint is gone'
          % (between[0][0]['done'], between[0][0]['running'], between[0][1], len(between[1][0]['done']),
             ', '.join(last['recovered']['safe']['arm']) or 'nothing', len(last['record']['plan']), len(rec) - 1),
          runs[0] is None and runs[1] is None and last is not None and last['result'] == 'complete'
          and between[0][0]['done'] == ['to dock'] and between[0][0]['running'] == ['drive screw'] and between[0][1] == 0.0
          and between[1][0]['done'][:3] == ['to dock', 'drive screw', 'release'] and len(between[1][0]['done']) > 3
          and len(last['record']['plan']) == 10 - len(between[1][0]['done']) and last['recovered']['done'] == between[1][0]['done']
          and ts.changer.on_arm == 'nut' and ts.changer.seated['rack_d'] == 'drv' and ts.changer.running is None
          and len(rec) == 2 and rec[1]['recovered']['interrupted'] == between[1][0]['running'] and not os.path.exists(CK), (runs, between, rec[1:]))

    # ---- a job that does not complete leaves its checkpoint; another plan is not run over it
    ts, w, db = cell(205)
    w.screw = False
    JN = JB.run_job('no screw', STEPS, {'arm': ts}, stated(ts), ts.step, ts.arm.now, CK, RECS)
    other = bad(lambda: JB.run_job('another plan', [to('elsewhere', 'away', [])], {'arm': ts}, stated(ts), ts.step, ts.arm.now, CK, RECS))
    CHANGED = [dict(s, goal=dict(s['goal'], torque_nm=0.9)) if s['name'] == 'drive screw' else s for s in STEPS]       # same names, another torque
    changed = bad(lambda: JB.run_job('the plan, changed', CHANGED, {'arm': ts}, stated(ts), ts.step, ts.arm.now, CK, RECS))
    good_ck = open(CK).read()
    open(CK, 'w').write(good_ck[:len(good_ck) // 2])                # half a checkpoint (the writer never leaves one; a disk might)
    half = bad(lambda: JB.run_job('no screw', STEPS, {'arm': ts}, stated(ts), ts.step, ts.arm.now, CK, RECS))
    open(CK, 'w').write(good_ck)
    open(RECS, 'a').write('{"label": "an orchestrator died while wri')       # half a last line in the record
    w.screw = True
    JA = JB.run_job('no screw, taken up after the screw was put in', STEPS, {'arm': ts}, stated(ts), ts.step, ts.arm.now, CK, RECS)
    rec = lines()
    check('a job that does NOT complete (no screw: three rounds, each stopped not-seated and made safe: "%s") leaves its checkpoint, '
          'and another plan is not run over it ("%s"), nor the SAME steps with one torque changed ("%s"), nor a checkpoint that '
          'does not read ("%s"). With the screw put in, the same job called again takes up the %d steps left '
          'and completes; the record now holds %d runs, the failed one exactly as the others; half a line an orchestrator left when '
          'it died while writing is reported (%d torn) and the run after it is still read'
          % (JN['result'], 'is of' + other.split(' is of', 1)[-1][:44], 'is of' + changed.split(' is of', 1)[-1][:44], half[-34:], len(JA['record']['plan']), len(rec), len(JB.records(RECS)[1])),
          JN['result'] == 'rounds used up' and len(JN['left']) == 9 and 'another plan' in other and 'changed since' in changed
          and 'does not read' in half and len(JB.records(RECS)[1]) == 1 and JA['result'] == 'complete'
          and JA['recovered']['interrupted'] == [] and len(JA['record']['plan']) == 9 and len(rec) == 4
          and [r['result'] for r in rec] == ['complete', 'complete', 'rounds used up', 'complete'] and not os.path.exists(CK)
          and AT.tally(rec)['steps']['drive screw']['stopped'] == {'not-seated': 3}, (JN['result'], JN['left'], other, JA['result'], [r['result'] for r in rec]))

# ---- two arms, one job, one place only one of them may be in; the orchestrator dies while it is held
on = lambda dev, steps: [dict(s, device=dev, name='%s: %s' % (dev, s['name']), after=['%s: %s' % (dev, x) for x in s['after']]) for s in steps]
place = lambda steps: [dict(s, takes=['dock area'] if s['name'].endswith(': to dock') else [],
                            frees=['dock area'] if s['name'].endswith(': to driver pocket') else []) for s in steps]
TWO = place(on('left', STEPS[:4])) + place(on('right', STEPS[:4]))


def two_stated(a_, b_):
    st = stated(a_, on_stop='halt_all')
    st['standing'] = dict(hold_of=hold_of, limit={'left': dict(a=9.0, b=3.0), 'right': dict(a=9.0, b=3.0)})
    st['watches'] = [AT.ForceWatch(a_, 'left', hold_of, dict(a=0.5, b=0.15), 1.0, 0.2), AT.ForceWatch(b_, 'right', hold_of, dict(a=0.5, b=0.15), 1.0, 0.2)]
    st['whose'] = lambda e: e['subject'].split(' ')[0]
    return st


with tempfile.TemporaryDirectory() as tmp:
    CK, RECS = os.path.join(tmp, 'two.checkpoint.json'), os.path.join(tmp, 'two.jsonl')
    (a_, wa, da), (b_, wb, dbb) = cell(301), cell(302)
    die_at, in_area = [3.0], []                     # the first orchestrator dies at 3.0 s: one arm is in the dock area, the other waits

    def advance2():
        a_.step()
        b_.step()
        in_area.append((abs(wa.q['a'] - C.POSE['dock']['a']) < 0.3, abs(wb.q['a'] - C.POSE['dock']['a']) < 0.3))
        if die_at and wa.t >= die_at[0]:
            die_at.pop()
            raise Died()
    try:
        JB.run_job('two arms, one dock area', TWO, {'left': a_, 'right': b_}, two_stated(a_, b_), advance2, a_.arm.now, CK, RECS)
        died = False
    except Died:
        died = True
    snap = json.load(open(CK)) if os.path.exists(CK) else {}
    da.host_dead = dbb.host_dead = True
    for _ in range(int(round(1.0 / C.DT))):
        advance2()
    da.host_dead = dbb.host_dead = False
    J2 = JB.run_job('two arms, one dock area', TWO, {'left': a_, 'right': b_}, two_stated(a_, b_), advance2, a_.arm.now, CK, RECS)
    together = sum(1 for x, y in in_area if x and y) * C.DT
    check('TWO ARMS in one job, and one place (the dock area) only one of them may be in. The orchestrator dies at 3.0 s with %s under '
          'way and the place held by %s; the file says so. The next orchestrator takes the place as held by the same arm, so the '
          'other one still waits its turn: over the whole job, the death and the second between included, both arms were near the '
          'dock at once for %.2f s. The job completes (%d steps were left), both arms stand at their driver pockets, nothing is held'
          % (snap.get('running'), snap.get('held'), together, len(J2['record']['plan'])),
          died and len(snap['held']) == 1 and list(snap['held']) == ['dock area'] and together == 0.0 and J2['result'] == 'complete'
          and J2['recovered']['interrupted'] == snap['running'] and a_.at('rack_d') == '' and b_.at('rack_d') == '' and a_.changer.running is None and b_.changer.running is None
          and J2['record']['rounds'][-1]['outcome']['held'] == {} and not os.path.exists(CK), (died, snap, together, J2['result'], J2['recovered'], J2['left']))

# ---- ONE orchestrator a job: a second one is refused, or states that the first is dead and takes over
with tempfile.TemporaryDirectory() as tmp:
    CK, RECS = os.path.join(tmp, 'job.checkpoint.json'), os.path.join(tmp, 'runs.jsonl')
    ts, w, db = cell(401)
    seen = dict(refused='', second=None, at=None)

    def slow():
        """The first orchestrator's world step. 3 s in, a second orchestrator is started on the same job: first asking
        to be refused if the job is held, then stating that the holder is dead (it is not: it is only slow)."""
        ts.step()
        if seen['at'] is None and w.t >= 3.0:
            seen['at'] = w.t
            seen['refused'] = bad(lambda: JB.run_job('the job', STEPS, {'arm': ts}, stated(ts, who='second', if_held='refuse'), ts.step, ts.arm.now, CK, RECS))
            seen['second'] = JB.run_job('the job', STEPS, {'arm': ts}, stated(ts, who='second', if_held='take over'), ts.step, ts.arm.now, CK, RECS)
            seen['t_second_done'] = w.t
    try:
        first = JB.run_job('the job', STEPS, {'arm': ts}, stated(ts, who='first', if_held='refuse'), slow, ts.arm.now, CK, RECS)
    except JB.Superseded as exc:
        first = exc
    t_first_out = w.t
    recs = JB.records(RECS)[0]
    left_lock = bad(lambda: JB.run_job('x', STEPS[:1], {'arm': ts}, stated(ts, who='third', if_held='refuse'), ts.step, ts.arm.now,
                                       os.path.join(tmp, 'other.json'), RECS))
    check('ONE ORCHESTRATOR A JOB. 3 s into a job a second orchestrator is started on it. Asking to be refused if the job is held, '
          'it is ("%s"). STATING that the holder is dead, it takes the job over: halts, makes safe, finishes the %d steps left. The '
          'first was not dead, only slow: the next time it is about to send anything or keep where the plan stands it finds the job is no longer '
          'its own and stops (%s: "%s"), %.3f s of the world after the second finished. (The lock is asked before every '
          'send; between that look and the send itself there is no fence: the boards do not know who their host is.) One run is in the record (the second\'s), the checkpoint and the lock are gone, and another job beside it is '
          'not refused'
          % (seen['refused'][10:58], len(seen['second']['record']['plan']) if seen['second'] else -1, type(first).__name__, str(first)[:42],
             t_first_out - seen.get('t_second_done', 0.0)),
          'is held by first' in seen['refused'] and seen['second'] and seen['second']['result'] == 'complete'
          and seen['second']['recovered']['interrupted'] and isinstance(first, JB.Superseded) and t_first_out - seen['t_second_done'] <= 2 * C.DT
          and len(recs) == 1 and recs[0]['stated']['who'] == 'second' and not os.path.exists(CK) and not os.path.exists(CK + '.lock')
          and left_lock == '' and ts.changer.running is None, (seen, first, t_first_out, [r['result'] for r in recs], left_lock))

# ---- a SUPERSEDED orchestrator sends nothing more: no retry move, no halt, no record (review findings 3 and 4)
def taken_over(seed, steps, dwell, when):
    """The first orchestrator runs `steps` with no screw at the dock; at the first world step at which when(ts, w) is
    true a second one takes the job over (stating the first dead), with the screw put in, and finishes it. Everything
    sent to the arm is listened to: a move (ts.move) and a halt (every halt eases the arm: ts.arm.unwind), each kept
    with the orchestrator in charge at that moment."""
    tmp_ = tempfile.mkdtemp()
    ck, recs_ = os.path.join(tmp_, 'job.checkpoint.json'), os.path.join(tmp_, 'runs.jsonl')
    ts_, w_, _db = cell(seed)
    w_.screw = False
    stepper = dict(stated(ts_)['stepper'], dwell=dwell)
    who, sent, seen_ = ['first'], [], dict(second=None, q=None)
    real_move, real_unwind = ts_.move, ts_.arm.unwind
    ts_.move = lambda *a, **k: (sent.append((who[0], 'move', round(w_.t, 3))), real_move(*a, **k))[1]
    ts_.arm.unwind = lambda *a, **k: (sent.append((who[0], 'halt', round(w_.t, 3))), real_unwind(*a, **k))[1]

    def slow():
        ts_.step()
        if seen_['second'] is None and when(ts_, w_):
            who[0], w_.screw = 'second', True
            seen_['second'] = JB.run_job('the job', steps, {'arm': ts_}, stated(ts_, who='second', stepper=stepper), ts_.step, ts_.arm.now, ck, recs_)
            seen_['q'], who[0] = {j: lp.setpoint for j, lp in ts_.arm.loops.items()}, 'first, superseded'
    try:
        first_ = JB.run_job('the job', steps, {'arm': ts_}, stated(ts_, who='first', if_held='refuse', stepper=stepper), slow, ts_.arm.now, ck, recs_)
    except JB.Superseded as exc:
        first_ = exc
    out = dict(first=first_, second=seen_['second'], after=[x for x in sent if x[0] == 'first, superseded'],
               recs=[(r['stated']['who'], r['result']) for r in JB.records(recs_)[0]],
               told=max(abs(lp.setpoint - seen_['q'][j]) for j, lp in ts_.arm.loops.items()) if seen_['q'] else float('nan'),
               off=max(abs(w_.q[j] - seen_['q'][j]) for j in w_.q) if seen_['q'] else float('nan'),
               files=os.path.exists(ck) or os.path.exists(ck + '.lock'), ts=ts_)
    shutil.rmtree(tmp_)
    return out


# (1) the first's move may be tried once more (retry 1); the second takes over 1.0 s in (a selftest choice), in that move.
# The seeds of the cells in these checks (401, 205, 207, 301, 302, 209) are selftest choices.
RETRY = [dict(to('m1', 'dock', []), retry=1), to('m2', 'rack_d', ['m1'])]
OV1 = taken_over(401, RETRY, {}, lambda ts_, w_: w_.t >= 1.0)
# (2) no screw (both in the cell of seed 205): the first's drive is stopped not-seated; the second takes over at the first world step after the spindle
# has been stopped, inside the first's make-safe run (the lock and unlock take 0.5 s each: selftest choices)
spun = []
OV2 = taken_over(205, STEPS[:4], {'lock': 0.5, 'unlock': 0.5},
                 lambda ts_, w_: bool(spun.append(ts_.changer.running is not None) or (any(spun) and not spun[-1])))
check('a SUPERSEDED orchestrator sends NOTHING more. (1) Another takes the job over 1.0 s into the first\'s move (which may be tried '
      'again once) and finishes it: the first raises %s, sent %d moves and %d halts after the takeover, the record holds %s, and '
      'the arm\'s setpoints moved %.6f rad from where the second left them and the arm ends %.4f rad from them (at the driver '
      'pocket: %s). (2) Another takes over while the first is making the arm safe after a drive that did not seat: the first raises '
      '%s, sent %d moves and %d halts after it, the record holds %s, the setpoints moved %.6f rad after the second was done and the '
      'arm ends %.4f rad from them; checkpoint or lock left: %s'
      % (type(OV1['first']).__name__, sum(1 for x in OV1['after'] if x[1] == 'move'), sum(1 for x in OV1['after'] if x[1] == 'halt'),
         OV1['recs'], OV1['told'], OV1['off'], OV1['ts'].at('rack_d') == '', type(OV2['first']).__name__, sum(1 for x in OV2['after'] if x[1] == 'move'),
         sum(1 for x in OV2['after'] if x[1] == 'halt'), OV2['recs'], OV2['told'], OV2['off'], OV2['files'] or OV1['files']),
      all(isinstance(o_['first'], JB.Superseded) and o_['after'] == [] and o_['recs'] == [('second', 'complete')] and not o_['files']
          and o_['second'] and o_['second']['result'] == 'complete' and o_['told'] == 0.0 and o_['off'] <= o_['ts'].tol for o_ in (OV1, OV2))
      and OV1['ts'].at('rack_d') == '',
      ({k: v for k, v in OV1.items() if k != 'ts'}, {k: v for k, v in OV2.items() if k != 'ts'}))

# ---- three more a recovery must survive (review findings 2 and 5)
tmp = tempfile.mkdtemp()
# (a) the orchestrator dies AFTER the plan's last step, while writing its record (here: the record's path is a directory,
#     so the write fails), before it could remove its checkpoint
CK_L, RECS_L = os.path.join(tmp, 'late.checkpoint.json'), os.path.join(tmp, 'late.jsonl')
os.mkdir(RECS_L + '.dir')
ts, w, db = cell(207)
SHORT = [to('m1', 'dock', []), to('m2', 'rack_d', ['m1'])]
try:
    JB.run_job('died at the record', SHORT, {'arm': ts}, stated(ts), ts.step, ts.arm.now, CK_L, RECS_L + '.dir')
    late_died = ''
except OSError as exc:
    late_died = type(exc).__name__
late_ck, late_lock = json.load(open(CK_L)), os.path.exists(CK_L + '.lock')
try:
    JL, late_exc = JB.run_job('died at the record', SHORT, {'arm': ts}, stated(ts, who='next'), ts.step, ts.arm.now, CK_L, RECS_L), ''
except Exception as exc:                                    # what the review found: an empty plan was refused, the lock left
    JL, late_exc = dict(result=None, left=None), '%s: %s' % (type(exc).__name__, str(exc)[:60])
# (b) two arms; the right one's screw does not seat while it holds the dock area; the left one let go of its driver at the
#     dock and went on: making it safe means moving it back INTO the dock area
LEFT = [to('to dock', 'dock', []), dict(STEPS[1], goal=dict(STEPS[1]['goal'], let_go=True)), to('to driver pocket', 'rack_d', ['drive screw'])]
SHARED = place(on('left', LEFT)) + place(on('right', STEPS[:4]))
(a_, wa, da), (b_, wb, dbb) = cell(301), cell(302)
wb.screw = False
in_area, sup_out = [], []


def advance_ab():
    a_.step()
    b_.step()
    in_area.append((abs(wa.q['a'] - C.POSE['dock']['a']) < 0.3, abs(wb.q['a'] - C.POSE['dock']['a']) < 0.3))     # 'near': within 0.3 rad (a selftest choice)


# the way back to the dock in 2.0 s on the smooth profile, at most 2 rounds: selftest choices
st_ab = dict(two_stated(a_, b_), on_stop='continue_independent', back={'left': (2.0, 'smooth'), 'right': (2.0, 'smooth')}, max_rounds=2)
real_supervise = AT.supervise
AT.supervise = lambda *a, **k: (lambda r_: (sup_out.append(r_), r_)[1])(real_supervise(*a, **k))      # only listens: what supervise answered
try:
    JS = JB.run_job('two arms, the dock area held', SHARED, {'left': a_, 'right': b_}, st_ab, advance_ab, a_.arm.now,
                    os.path.join(tmp, 'ab.checkpoint.json'), os.path.join(tmp, 'ab.jsonl'))
    shared_exc = ''
except Exception as exc:                                    # what the review found: two make-safe steps of one name crashed it
    JS, shared_exc = None, '%s: %s' % (type(exc).__name__, str(exc)[:60])
finally:
    AT.supervise = real_supervise
why_ab = sup_out[0]['rounds'][-1].get('safe_refused', '') if sup_out else ''
together_ab = sum(1 for x, y in in_area if x and y) * C.DT
# (c) an orchestrator dies in the middle of a move (1.5 s, a selftest choice); the next one states a policy with a kind
#     of stop left out, or brings another plan: refused before anything is halted or moved, and the lock is not left
CK_R, RECS_R = os.path.join(tmp, 'refused.checkpoint.json'), os.path.join(tmp, 'refused.jsonl')
ts, w, db = cell(209)
die_mid = [1.5]


def mortal_mid():
    ts.step()
    if die_mid and w.t >= die_mid[0]:
        die_mid.pop()
        raise Died()


try:
    JB.run_job('refused later', STEPS, {'arm': ts}, stated(ts), mortal_mid, ts.arm.now, CK_R, RECS_R)
except Died:
    pass
ramp0, q0, holder0 = ts.arm.ramp, dict(w.q), json.load(open(CK_R + '.lock'))['who']
no_fault = bad(lambda: JB.run_job('refused later', STEPS, {'arm': ts}, stated(ts, who='careless', policy={k: v for k, v in stated(ts)['policy'].items() if k != 'fault'}),
                                  ts.step, ts.arm.now, CK_R, RECS_R))
holder1, ramp1, q1 = json.load(open(CK_R + '.lock'))['who'] if os.path.exists(CK_R + '.lock') else None, ts.arm.ramp, dict(w.q)
other_plan = bad(lambda: JB.run_job('another', SHORT, {'arm': ts}, stated(ts, who='careless'), ts.step, ts.arm.now, CK_R, RECS_R))
lock_after_other, ramp2 = os.path.exists(CK_R + '.lock'), ts.arm.ramp
JR = JB.run_job('refused later', STEPS, {'arm': ts}, stated(ts, who='careful'), ts.step, ts.arm.now, CK_R, RECS_R)
check('a RECOVERY survives what the review found. (a) The orchestrator dies after the plan\'s last step, writing its record (%s): '
      'the file says done %s, under way %s, and the lock is left (%s). The next takes it up: %s (%s), %r steps left, checkpoint '
      'left: %s, lock left: %s, %d record line(s). (b) Two arms; the right one\'s screw does not seat while it holds the dock area, '
      'and the left one, which let go of its driver at the dock, would have to go back there to be made safe: the job ends "%s" '
      'without an exception (%s) because "%s"; the two arms were near the dock together for %.2f s. (c) An orchestrator dies in a '
      'move; the next one leaves the fault policy out and is refused ("%s"): the move still under way: %s, the arm moved %.6f rad, '
      'the lock still names %r; with another plan it is refused ("%s") and no lock is left (%s), the move still under way: %s. '
      'Stated properly, the next one completes the job (%s)'
      % (late_died, late_ck['done'], late_ck['running'], late_lock, JL['result'], late_exc or 'no exception', JL['left'],
         os.path.exists(CK_L), os.path.exists(CK_L + '.lock'), len(JB.records(RECS_L)[0]),
         JS['result'] if JS else None, shared_exc or 'none', why_ab, together_ab,
         no_fault.split(' and on_event')[0][-39:], ramp1 is ramp0, max(abs(q1[j] - q0[j]) for j in q0), holder1, 'is of' + other_plan.split(' is of', 1)[-1][:38], lock_after_other, ramp2 is ramp0,
         JR['result']),
      late_died == 'IsADirectoryError' and late_ck['done'] == ['m1', 'm2'] and late_ck['running'] == [] and late_lock
      and late_exc == '' and JL['result'] == 'complete' and JL['left'] == [] and not os.path.exists(CK_L) and not os.path.exists(CK_L + '.lock')
      and [r['result'] for r in JB.records(RECS_L)[0]] == ['complete']
      and JS is not None and JS['result'] == 'not made safe' and shared_exc == '' and "'left' would have to move" in why_ab
      and 'dock area (held by right)' in why_ab and together_ab == 0.0
      and 'missing: fault' in no_fault and ramp0 is not None and ramp1 is ramp0 and q1 == q0 and holder0 == holder1 == 'the selftest'
      and 'another plan' in other_plan and not lock_after_other and ramp2 is ramp0 and JR['result'] == 'complete' and not os.path.exists(CK_R),
      (late_died, late_ck, JL['result'], late_exc, shared_exc, why_ab, together_ab, no_fault, holder1, other_plan, lock_after_other))
shutil.rmtree(tmp)

print('%d/%d checks passed' % (sum(ok), len(ok)))
if __name__ == '__main__':
    sys.exit(0 if all(ok) else 1)
