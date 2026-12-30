"""Selftest: MANY RANDOM JOBS through ao_job.run_job on the made-up cell of robot_mounts (tool_scene_cases), each with a
random plan (drawn as ao_tools_random_selftest draws them), a random disturbance or none, and 0 to 3 DEATHS of the
orchestrator (during a spindle run, during a move, during a make-safe run, or at a random time), each followed by one
second with nobody talking to the dock's board and then a new run_job call on the same files. What must hold:

  1 a death never leaves the spindle driving: one second after it the dock's board drives 0
  2 nothing is done twice: a step the checkpoint called done at a death is not started again; heads are conserved
  3 a 'complete' job did every step exactly once over all orchestrators, its checkpoint is gone, the scene at rest
  4 any other result leaves the checkpoint, is the record's result too, and leaves the scene made safe
  5 the records file has one parseable line per call that returned, none for a call that died, each with every choice
  6 a job that ended not complete, called again with the disturbance taken away, completes or is refused for a reason
    that is true (the plan is wrong on paper from the start, or a step under way at a death cannot simply be redone)
  7 nothing raises but the simulated death

    AO_RANDOM_JOBS=<n>   how many jobs (default 30);  AO_RANDOM_SEED=<n>   the first seed (default 7001);  AO_RANDOM_SHOW=1   print each broken rule as it is found

Every number is a selftest choice. A job that breaks a rule is printed with its seed, plan, disturbance and deaths."""
import json
import os
import random
import sys
import tempfile
import traceback

from assembly_orchestrator.custom import ao_job as JB
from assembly_orchestrator.custom import ao_plan as PL
from assembly_orchestrator.custom import ao_tools as AT
from robot_mounts.custom import tool_scene as TS
from robot_mounts.custom import tool_scene_cases as C

N = int(os.environ.get('AO_RANDOM_JOBS', '30'))
SEED0 = int(os.environ.get('AO_RANDOM_SEED', '7001'))
SETTLE_S = 1.0          # selftest choice: how long the arm stands after a disturbance ends before the job is called again
ARGS = dict(dwell={}, settle_s=1.5, settled_rad=0.002, rest_s=0.05, stalled_rad_s=0.01)
RACKS = ('rack_g', 'rack_d', 'rack_n')
DEAD_S = 1.0                                        # selftest choice: how long nobody talks to the board after a death
ok, broken = [], []


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


class Died(Exception):
    pass


def hold_of(device, pose, kg):
    return {j: -(p['load'] - kg * C.G * p['lever']) for j, p in C.PHYS.items()}


def stated(ts, rng):
    dwell = dict(seat=0.1, lock=0.3, unlock=0.3) if rng.random() < 0.6 else {}     # selftest choice: how long a lock takes, or not stated
    return dict(on_stop='continue_independent', stepper=dict(ARGS, dwell=dwell),
                policy={'refused': 'give_up', 'not-settled': 'resume', 'not-seated': 'resume', 'fault': 'give_up', 'event': 'give_up', 'timeout': 'give_up'},
                max_rounds=3, max_s=60.0, back={'arm': (2.0, 'smooth')} if rng.random() < 0.8 else {},
                standing=dict(hold_of=hold_of, limit={'arm': dict(a=9.0, b=3.0)}) if rng.random() < 0.5 else None, clear=None,
                watches=[AT.ForceWatch(ts, 'arm', hold_of, dict(a=0.5, b=0.15), 1.0, 0.2)] if rng.random() < 0.5 else [],
                on_event=dict(new_object='stop', object_update='stop', camera_moved='pass', force_mismatch='stop', alignment_mismatch='stop'),
                whose=lambda e: 'arm', kit=None, who='the selftest', if_held='take over')


# ---- plans, as ao_tools_random_selftest draws them (copied: a selftest is not imported from)
def random_plan(rng):
    steps, prev = [], []
    for i in range(rng.randint(2, 9)):
        k = rng.choice(('move', 'move', 'move', 'take', 'put_down', 'work', 'work', 'finish', 'wait'))
        name = '%d %s' % (i, k)
        if k == 'move':
            where = rng.choice(sorted(C.POSE))
            s = dict(name=name + ' ' + where, kind='move_to', goal=dict(pose=C.POSE[where], seconds=rng.choice((1.5, 2.0, 3.0)), profile=rng.choice(('smooth', 'line'))))
        elif k in ('take', 'put_down'):
            st = rng.choice(RACKS + ('dock',))
            s = dict(name=name + ' ' + st, kind=k, goal=dict(station=st))
        elif k == 'work':
            s = dict(name=name, kind='work', goal=dict(station='dock', torque_nm=rng.choice((0.4, 0.8, 1.5)), speed_rad_s=rng.choice((15.0, 20.0)),
                                                       let_go=rng.random() < 0.3, until=dict(seated_within_s=5.0)))
        else:
            s = dict(name=name, kind=k, goal=dict(station='dock') if k == 'finish' else dict(seconds=rng.choice((0.1, 0.4))))
        s.update(device='arm', after=list(prev), retry=rng.choice((0, 0, 1)))
        steps.append(s)
        prev = [s['name']]
    return steps


def likely_plan(rng):
    steps, prev, n = [], [], [0]

    def add(kind, goal, label):
        s = dict(name='%d %s' % (n[0], label), device='arm', kind=kind, goal=goal, after=list(prev), retry=rng.choice((0, 1)))
        n[0] += 1
        steps.append(s)
        prev[:] = [s['name']]

    def go(where):
        add('move_to', dict(pose=C.POSE[where], seconds=rng.choice((1.5, 2.0)), profile='smooth'), 'move ' + where)
    home, on = dict(grip='rack_g', drv='rack_d', nut='rack_n'), 'drv'
    for _ in range(rng.randint(1, 4)):
        if on in ('drv', 'nut') and rng.random() < 0.7:
            go('dock')
            let_go = rng.random() < 0.4
            add('work', dict(station='dock', torque_nm=0.8 if on == 'drv' else 0.4, speed_rad_s=20.0 if on == 'drv' else 15.0, let_go=let_go,
                             until=dict(seated_within_s=5.0)), 'work')
            if let_go and rng.random() < 0.6:
                go('away')
                go('dock')
            add('finish', dict(station='dock'), 'finish')
        else:
            go(home[on])
            add('put_down', dict(station=home[on]), 'put_down ' + on)
            on = rng.choice(sorted(home))
            go(home[on])
            add('take', dict(station=home[on]), 'take ' + on)
    return steps


def places(ts):
    ch = ts.changer
    return {h: (['arm'] if ch.on_arm == h else []) + [s for s, x in ch.seated.items() if x == h] for h in ch.heads}


def conserved(ts):
    return all(len(p) == 1 or (len(p) == 2 and p[0] == 'arm' and ts.changer.mated == p[1]) for p in places(ts).values())


def made_safe(ts):
    return ts.changer.running is None and AT.make_safe(ts, 'arm', 2.0, 'smooth') == []


# ---- what the steppers start and finish, watched (not changed) by wrapping ToolStepper
LOG, CUR = [], {}
_start, _poll, _halt = AT.ToolStepper.start, AT.ToolStepper.poll, AT.ToolStepper.halt


def _w_start(self, step):
    if not self.paper:                              # the paper screen's steppers are not the world's
        LOG.append(('start', step['name']))
        CUR['step'] = step['name']
        CUR['plan'] = CUR.get('plan') or not step['name'].startswith('safe:')
    return _start(self, step)


def _w_poll(self):
    r = _poll(self)
    if r is not None and not self.paper:
        LOG.append((r[0], self.rows[-1]['step']))
        CUR['step'] = None
    return r


def _w_halt(self):
    if not self.paper:
        CUR['step'] = None
    return _halt(self)


AT.ToolStepper.start, AT.ToolStepper.poll, AT.ToolStepper.halt = _w_start, _w_poll, _w_halt
KINDS = ('spindle', 'move', 'make-safe', 'time')


def one(seed, tmp):
    rng = random.Random(seed)
    steps = likely_plan(rng) if rng.random() < 0.75 else random_plan(rng)
    PL.plan(steps)
    names = [s['name'] for s in steps]
    ts, w, db = C.cell(seed)
    ts.run(0.5)
    twin = rng.random() < 0.5
    ts.arm.guard(dict(a=0.05, b=0.05), 0.1, (lambda j, pose: hold_of('arm', pose, ts.carried_kg())[j]) if twin else None)
    w.screw = True
    paper0 = AT.screen(lambda: PL.Orchestrator(steps, 'continue_independent'), {'arm': TS.paper(ts)}, ARGS)
    dist = rng.choice(('none', 'screw late', 'joint stuck'))
    t_at, t_len, jt = 0.5 + rng.uniform(0.5, 8.0), rng.uniform(1.0, 8.0), rng.choice(('a', 'b'))
    deaths = [dict(kind=rng.choice(KINDS), delay=rng.uniform(0.05, 1.5), t=0.0) for _ in range(rng.choice((0, 1, 1, 2, 2, 3)))]
    if len(deaths) > 1 and rng.random() < 0.6:      # a recovery has something to make safe after a death in a spindle run or a move
        deaths[-2]['kind'], deaths[-1]['kind'] = rng.choice(('spindle', 'spindle', 'move')), 'make-safe'
    st = stated(ts, rng)
    CK, RECS = os.path.join(tmp, 'job.checkpoint.json'), os.path.join(tmp, 'runs.jsonl')
    out = dict(seed=seed, plan=names, dist=dist, deaths=[], rules={}, twin=twin, back=bool(st['back']), watched=bool(st['watches']))
    on = dict(dist=True, call=None)

    def rule(n, applies, cond, what=''):
        r = out['rules'].setdefault(n, [0, []])
        if applies:
            r[0] += 1
            if not cond:
                r[1].append(what)
                if os.environ.get('AO_RANDOM_SHOW'):        # on request: each broken rule as it is found
                    print('  seed %d broke rule %d: %s' % (seed, n, what), flush=True)

    def mortal():
        ts.step()
        if on['dist']:
            if dist == 'screw late':
                w.screw = not (t_at <= w.t < t_at + t_len)
            elif dist == 'joint stuck':
                w.stuck[jt] = t_at <= w.t < t_at + t_len
        if not deaths:
            return
        c = on['call']
        hit = dict(spindle=ts.changer.running is not None, move=ts.arm.ramp is not None,
                   time=True, **{'make-safe': (CUR.get('step') or '').startswith('safe:')})
        for d in deaths:                            # whichever of the deaths still to come happens first
            d['t'] += C.DT if hit[d['kind']] else 0.0
        # selftest choices: a death in a spindle run or a move after it has lasted up to 0.6 s, in a make-safe run up to 0.2 s,
        # at a random time up to 6 s after the last death (or the start)
        due = dict(spindle=lambda x: min(x, 0.6), move=lambda x: min(x, 0.6), time=lambda x: 4.0 * x, **{'make-safe': lambda x: x / 7.5})
        d = next((d for d in deaths if hit[d['kind']] and d['t'] >= due[d['kind']](d['delay']) - 1e-9), None)
        if d is not None:
            deaths.remove(d)
            for x in deaths:
                x['t'] = 0.0
            out['deaths'].append(dict(kind=d['kind'], at_s=round(w.t, 3), step=CUR.get('step'), in_recovery=c['recovering'] and not CUR['plan']))
            raise Died()

    calls, returned, started_after = [], [], []
    for n_call in range(len(deaths) + 4):
        on['call'], CUR['plan'] = dict(t0=w.t, recovering=os.path.exists(CK)), False
        try:
            J = JB.run_job('random job %d' % seed, steps, {'arm': ts}, st, mortal, ts.arm.now, CK, RECS)
        except Died:
            db.host_dead = True
            ts.run(ts.arm.now() + DEAD_S)
            snap = json.load(open(CK)) if os.path.exists(CK) else dict(done=[], running=[])
            out['deaths'][-1].update(done=snap['done'], running=snap['running'])
            rule(1, True, w.su == 0.0, 'drive %.3g N m %g s after a death in %s' % (w.su, DEAD_S, out['deaths'][-1]))
            rule(2, True, conserved(ts), 'heads after a death: %s' % places(ts))
            db.host_dead = False
            started_after.append((set(snap['done']), len(LOG)))
            calls.append(None)
            continue
        except Exception as exc:
            rule(7, True, False, '%s: %s | %s' % (type(exc).__name__, exc, traceback.format_exc().strip().splitlines()[-3][:200]))
            return out
        calls.append(J)
        returned.append(J)
        break
    rule(7, True, True)
    J = calls[-1]
    if J is None:
        rule(7, True, False, 'the job never returned in %d calls' % len(calls))
        return out

    def judge(J):
        rec = J['record']
        if J['result'] == 'complete':
            dones = [n for k, n in LOG if k == 'done' and not n.startswith('safe:')]
            final_done = [n for r in rec['rounds'] if 'outcome' in r for n in r['outcome']['done']]
            before = (J['recovered'] or {}).get('done', [])
            rule(3, True, sorted(dones) == sorted(names) and sorted(before + final_done) == sorted(names) and not os.path.exists(CK)
                 and (ts.changer.running is None and ts.arm.ramp is None or bool(paper0['ends_open'].get('arm'))),
                 'done in the world %s; by checkpoint %s + final record %s; checkpoint there %s; running %s' % (
                     dones, before, final_done, os.path.exists(CK), ts.changer.running))
        else:
            rule(4, True, (os.path.exists(CK) or not any(k == 'start' for k, _ in LOG)) and rec is not None and rec['result'] == J['result']
                 and (made_safe(ts) or J['result'] == 'not made safe'),
                 'result %s; checkpoint there %s; record %s; spindle %s; make_safe would still do %s' % (
                     J['result'], os.path.exists(CK), rec and rec['result'], ts.changer.running, AT.make_safe(ts, 'arm', 2.0, 'smooth')))
        rule(2, True, conserved(ts), 'heads after a call: %s' % places(ts))
    judge(J)
    first = J
    if J['result'] != 'complete':
        on['dist'] = False
        w.screw, w.stuck = True, {}
        # the disturbance is taken away and the arm is given SETTLE_S to find what it now carries. (A joint pushed off
        # a still setpoint keeps its loop as it is, twin or no twin, because the push may be a load the twin does not
        # know of: control_arm_scene._guard. A move asked in the same instant the push ends meets a loop still set
        # for the push and trips once more; seed 9052 of the 200-job run showed it.)
        t_settle = ts.arm.now() + SETTLE_S
        while ts.arm.now() < t_settle:
            ts.step()
        try:
            J2 = JB.run_job('random job %d, again' % seed, steps, {'arm': ts}, st, ts.step, ts.arm.now, CK, RECS)
        except Exception as exc:
            rule(7, True, False, 'the call again raised %s: %s' % (type(exc).__name__, exc))
            return out
        returned.append(J2)
        judge(J2)
        last = J2['record']['rounds'][-1] if J2['record'] and J2['record']['rounds'] else {}
        interrupted = {n for d in out['deaths'] for n in d['running']}
        true_refusal = J2['result'] == 'refused on paper' and (not paper0['ok'] or bool(set(last.get('refused', {})) & interrupted))
        # a job that states no way back for an arm that let go and left cannot be made safe by any orchestrator: it says so
        no_back = J2['result'] == 'not made safe' and not st['back'] and 'state back_seconds' in json.dumps(J2['record'])
        # asked of arms whose guard is told what the twin says each joint holds. An arm with the plain guard starts a
        # tripped loop again from rest, knowing nothing of its load, and may trip again in its next move: counted, said, not asked
        out['plain6'] = None if twin else bool(J2['result'] == 'complete' or true_refusal or no_back)
        rule(6, twin, J2['result'] == 'complete' or true_refusal or no_back,
             'first %s, again %s (refused %s; paper from the start ok %s; under way at a death %s)' % (
                 first['result'], J2['result'], last.get('refused'), paper0['ok'], sorted(interrupted)))
        out['again'] = J2['result']
        if os.environ.get('AO_RANDOM_SHOW') and J2['result'] != 'complete':
            for tr_ in getattr(ts.arm, 'trips', []):
                print('    trip: %s' % json.dumps({k: tr_[k] for k in ('time_s', 'joint', 'during', 'pushing', 'carried_nm', 'error_rad')}), flush=True)
            print('    deaths: %s' % json.dumps(out['deaths'], default=str)[:600], flush=True)
            for J_ in (first, J2):
                for r_ in (J_['record'] or {}).get('rounds', []):
                    print('    round: %s' % json.dumps({k: v for k, v in r_.items() if k not in ('steps',)}, default=str)[:1500], flush=True)
    for done_then, at in started_after:
        again = [n for k, n in LOG[at:] if k == 'start' and n in done_then]
        rule(2, bool(done_then), not again, 'done before a death, started again after it: %s' % again)
    lines = [x for x in open(RECS)] if os.path.exists(RECS) else []
    try:
        recs = [json.loads(x) for x in lines]
    except ValueError as exc:
        recs = None
    rule(5, True, recs is not None and len(recs) == len(returned) and all(set(JB.STATED) <= set(r['stated']) for r in recs)
         and [r['result'] for r in recs] == [x['result'] for x in returned],
         '%d calls returned (%s), %d lines (%s)' % (len(returned), [x['result'] for x in returned], len(lines), recs and [r['result'] for r in recs]))
    out['result'] = first['result']
    return out


rows = []
for seed in range(SEED0, SEED0 + N):
    with tempfile.TemporaryDirectory() as tmp:
        del LOG[:]
        rows.append(one(seed, tmp))
for r in rows:
    for n, (_, bad) in sorted(r['rules'].items()):
        for what in bad:
            broken.append((r['seed'], n))
            print('     seed %d breaks rule %d: %s' % (r['seed'], n, what[:600]))
            print('       plan %s; %s; deaths %s; guard %s, back stated %s, force watch %s' % (
                r['plan'], r['dist'], [(d['kind'], d['at_s'], d['step'], d['in_recovery']) for d in r['deaths']],
                'twin-informed' if r['twin'] else 'plain', r['back'], r['watched']))
dk = {}
for r in rows:
    for d in r['deaths']:
        k = d['kind'] + (' (recovery)' if d['kind'] == 'make-safe' and d['in_recovery'] else '')
        dk[k] = dk.get(k, 0) + 1
res = {}
for r in rows:
    k = '%s%s' % (r.get('result', 'raised'), ' -> again ' + r['again'] if 'again' in r else '')
    res[k] = res.get(k, 0) + 1
print('     %d jobs (seeds %d to %d), %d deaths: %s' % (len(rows), SEED0, SEED0 + N - 1, sum(dk.values()), ', '.join('%s %d' % kv for kv in sorted(dk.items()))))
print('     results: %s' % ', '.join('%s %d' % kv for kv in sorted(res.items())))
for n, text in ((1, 'a death never leaves the spindle driving: %g s after each death (a selftest choice) the dock\'s board drives 0' % DEAD_S),
                (2, 'nothing is done twice: no step the checkpoint called done at a death is started again later, and every head is in one place'),
                (3, 'a job that returns complete did every step exactly once over all its orchestrators (in the world, and by the checkpoint '
                    'with the last record), its checkpoint is gone, and no spindle runs or move is under way (unless the plan ends open on paper)'),
                (4, 'a job that returns anything else leaves its checkpoint (if any step was started), its record says the same result, and the '
                    'scene is made safe (no spindle, nothing make_safe would still do) unless the result itself is "not made safe"'),
                (5, 'the records file has one readable line per call that returned, none for a call that died, each with every stated choice'),
                (6, 'a job on an arm whose guard is told what the twin says each joint holds (%d jobs on arms with the plain guard were tried '
                    'as well: %d of them did not get there, the known limit of a loop started again from rest) that ended not complete, called once more with the disturbance taken away and the arm left standing %g s, completes, or is refused on paper for a '
                    'true reason (the plan is wrong from the start, or the refused step was under way at a death), or is not made safe because '
                    'the job states no way back for an arm that let go and left, and says so'
                    % (sum(1 for r in rows if r.get('plain6') is not None), sum(1 for r in rows if r.get('plain6') is False), SETTLE_S)),
                (7, 'nothing raises but the simulated death, and every job returns')):
    tried = sum(r['rules'].get(n, [0])[0] for r in rows)
    jobs = sum(1 for r in rows if r['rules'].get(n, [0])[0])
    seeds = sorted({s for s, m in broken if m == n})
    check('rule %d, tried %d times on %d of %d random jobs: %s' % (n, tried, jobs, len(rows), text), jobs >= 3 and not seeds,
          'never tried often enough (%d jobs)' % jobs if jobs < 3 else '%d seeds broke it: %s' % (len(seeds), seeds[:15]))
check('the deaths were of every kind: in a spindle run, in a move, in a make-safe run (%d of them in a recovery\'s own) and at a random time'
      % dk.get('make-safe (recovery)', 0), N < 20 or all(any(k.startswith(x) for k in dk) for x in KINDS), dk)
print('%d/%d checks passed' % (sum(ok), len(ok)))
if __name__ == '__main__':
    sys.exit(0 if all(ok) else 1)
