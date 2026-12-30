"""Selftest of assembly_orchestrator.custom.ao_job: one call for a job on the made-up cell of robot_mounts
(tool_scene_cases): seen through, kept on disk, taken up again by the next orchestrator after this one dies.
Every number is a selftest choice.
From modules/:  PYTHONPATH=.:.. python3 -m assembly_orchestrator.ao_job_selftest
"""
import json
import os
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
                     whose=lambda e: 'arm', who='the selftest', if_held='take over'), **change)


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
          'first was not dead, only slow: the next time it is about to keep where the plan stands it finds the job is no longer '
          'its own and stops (%s: "%s"), %.3f s of the world after the second finished. (Between a takeover and its next checkpoint a '
          'slow holder may still send what it was about to send: the lock fences the plan, not each command.) One run is in the record (the second\'s), the checkpoint and the lock are gone, and another job beside it is '
          'not refused'
          % (seen['refused'][10:58], len(seen['second']['record']['plan']) if seen['second'] else -1, type(first).__name__, str(first)[:42],
             t_first_out - seen.get('t_second_done', 0.0)),
          'is held by first' in seen['refused'] and seen['second'] and seen['second']['result'] == 'complete'
          and seen['second']['recovered']['interrupted'] and isinstance(first, JB.Superseded) and t_first_out - seen['t_second_done'] <= 2 * C.DT
          and len(recs) == 1 and recs[0]['stated']['who'] == 'second' and not os.path.exists(CK) and not os.path.exists(CK + '.lock')
          and left_lock == '' and ts.changer.running is None, (seen, first, t_first_out, [r['result'] for r in recs], left_lock))

print('%d/%d checks passed' % (sum(ok), len(ok)))
if __name__ == '__main__':
    sys.exit(0 if all(ok) else 1)
