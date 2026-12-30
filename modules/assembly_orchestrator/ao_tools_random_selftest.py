"""Selftest: MANY RANDOM PLANS on the made-up cell of robot_mounts (tool_scene_cases), most of them wrong on purpose
(a take with a head already on the arm, work with no head, a release where nothing is held, too much torque), each
screened on paper and carried out, then carried out again under a random DISTURBANCE and seen through (supervise).
What must hold for every one of them, whatever the plan:

  1 nothing raises: a plan the planner accepts is always answered, never crashed on
  2 with no disturbance PAPER AND WORLD AGREE: the same steps done, the same steps refused, the same end state
  3 every step ends in exactly one of done / stopped / blocked / halted
  4 heads are conserved: each head is on the arm or in one station after every run, on both only while the arm is
    mated there
  5 under a disturbance the plan ends in one of supervise's named results, and unless that is 'not made safe' no
    spindle runs and no head is left locked in the dock with the arm gone (a plan that COMPLETES with a spindle still
    running is one whose paper screen said so beforehand: `ends_open`)
  6 a round that passed on paper has no step refused in the world, disturbed or not
  7 two arms under one plan (half as many plans): paper and world agree on what completes, is refused and is stuck;
    no step starts before what it comes after is done; no shared place is taken while the other arm holds it

    AO_RANDOM_PLANS=<n>   how many plans (default 40);  AO_RANDOM_SEED=<n>   the first seed (default 1)

Every number is a selftest choice. A plan that breaks a rule is printed whole, so it can be made a named check."""
import os
import random
import sys

from assembly_orchestrator.custom import ao_plan as PL
from assembly_orchestrator.custom import ao_tools as AT
from robot_mounts.custom import tool_scene as TS
from robot_mounts.custom import tool_scene_cases as C

N = int(os.environ.get('AO_RANDOM_PLANS', '40'))
SEED0 = int(os.environ.get('AO_RANDOM_SEED', '1'))
ARGS = dict(dwell={}, settle_s=1.5, settled_rad=0.002, rest_s=0.05, stalled_rad_s=0.01)
POLICY = {'refused': 'give_up', 'not-settled': 'resume', 'not-seated': 'resume', 'fault': 'give_up', 'event': 'give_up', 'timeout': 'give_up'}
RESULTS = ('complete', 'refused on paper', 'gave up', 'rounds used up', 'not made safe')
RACKS = ('rack_g', 'rack_d', 'rack_n')
ok, broken = [], []


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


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
        elif k == 'finish':
            s = dict(name=name, kind='finish', goal=dict(station='dock'))
        else:
            s = dict(name=name, kind='wait', goal=dict(seconds=rng.choice((0.1, 0.4))))
        s.update(device='arm', after=list(prev), retry=rng.choice((0, 0, 1)))
        steps.append(s)
        prev = [s['name']]
    return steps


def likely_plan(rng):
    """A plan that is mostly right (moves go where the next step needs the arm), so that long runs happen too."""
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
            let_go = rng.random() < 0.3
            add('work', dict(station='dock', torque_nm=0.8 if on == 'drv' else 0.4, speed_rad_s=20.0 if on == 'drv' else 15.0, let_go=let_go,
                             until=dict(seated_within_s=5.0)), 'work')
            if let_go and rng.random() < 0.5:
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
    where = {}
    for h in ch.heads:
        where[h] = (['arm'] if ch.on_arm == h else []) + [s for s, x in ch.seated.items() if x == h]
    return where


def conserved(ts):
    """Each head on the arm or in ONE station; on both only while the arm is mated at that station (docked, the arm on it)."""
    ch = ts.changer
    return all(len(p) == 1 or (len(p) == 2 and p[0] == 'arm' and ch.mated == p[1]) for p in places(ts).values())


def accounted(steps, o):
    names = [s['name'] for s in steps]
    return all(sum((n in o['done'], n in o['stopped'], n in o['blocked'], n in o['halted'])) == 1 for n in names)


def one(seed):
    rng = random.Random(seed)
    steps = likely_plan(rng) if seed % 2 else random_plan(rng)
    PL.plan(steps)                                  # the planner accepts it, or this selftest is wrong
    out = dict(seed=seed, steps=steps, rules=[])

    def rule(n, cond, what):
        if not cond:
            out['rules'].append((n, what))
    # ---- no disturbance: paper against world
    ts, w, _db = C.cell(seed)
    ts.run(0.5)
    w.screw = True
    scr = AT.screen(lambda: PL.Orchestrator(steps, 'continue_independent'), {'arm': TS.paper(ts)}, ARGS)
    run = AT.run_plan(PL.Orchestrator(steps, 'continue_independent'), {'arm': AT.ToolStepper(ts, **ARGS)}, ts.step, ts.arm.now, 120.0)
    o = run['outcome']
    out.update(paper_ok=scr['ok'], done=len(o['done']), n=len(steps), world_stop={k: v.split(':')[0] for k, v in o['stopped'].items()})
    rule(2, sorted(scr['refused']) == sorted(o['stopped']), 'paper refuses %s; the world stops %s' % (scr['refused'], o['stopped']))
    rule(2, scr['ok'] == o['complete'], 'paper ok %s, world complete %s' % (scr['ok'], o['complete']))
    rule(2, (scr['end']['arm']['on_arm'], scr['end']['arm']['seated']) == (ts.changer.on_arm, ts.changer.seated),
         'paper ends %s; the world ends on_arm %s seated %s' % (scr['end']['arm'], ts.changer.on_arm, ts.changer.seated))
    rule(3, accounted(steps, o) and o['over'], 'steps not accounted for: %s' % (o,))
    rule(4, conserved(ts), 'heads after the plain run: %s (mated at %s)' % (places(ts), ts.changer.mated))
    rule(2, bool(scr['ends_open'].get('arm')) == (ts.changer.running is not None or any(
        h is not None and ts.changer.station_locked[s_] and s_ == 'dock' for s_, h in ts.changer.seated.items())) or not scr['ok'],
         'the paper says the plan ends open: %s; the world: running %s' % (scr['ends_open'], ts.changer.running))
    # ---- a disturbance, seen through
    kind = rng.choice(('jam for a while', 'jam for good', 'no screw', 'line cut', 'screw late'))
    t_at, t_len, j = rng.uniform(0.6, 8.0), rng.uniform(0.3, 4.0), rng.choice(('a', 'b'))
    ts2, w2, db2 = C.cell(seed + 100000, encoder=(kind == 'line cut'))
    ts2.run(0.5)
    if seed % 3 == 0:                               # a third of the arms have the following-error guard (a jam is then a fault, at once)
        ts2.arm.guard(dict(a=0.05, b=0.05), 0.1, None)
    w2.screw = kind not in ('no screw', 'screw late')

    def advance():
        ts2.step()
        if kind.startswith('jam'):
            w2.stuck[j] = w2.t >= t_at and (kind == 'jam for good' or w2.t < t_at + t_len)
        elif kind == 'line cut' and w2.t >= t_at:
            db2.line_dead = True
        elif kind == 'screw late':
            w2.screw = w2.t >= t_at + 4.0
    sup = AT.supervise(steps, 'continue_independent', {'arm': ts2}, ARGS, advance, ts2.arm.now, 120.0, POLICY, 3, {'arm': (2.0, 'smooth')})
    ch = ts2.changer
    out.update(disturbance=kind, result=sup['result'], rounds=len(sup['rounds']), record=AT.record('%d %s' % (seed, kind), steps, sup, dict(ARGS)))
    rule(5, sup['result'] in RESULTS, 'result %r' % sup['result'])
    rule(4, conserved(ts2), 'heads after %s: %s (mated at %s)' % (kind, places(ts2), ch.mated))
    told_open = bool(sup['rounds'][-1]['screen']['ends_open'])       # the paper said beforehand that the plan ends with something under way
    if sup['result'] == 'complete' and told_open:
        pass
    elif sup['result'] != 'not made safe':
        rule(5, ch.running is None, 'a spindle still runs (%s) after %s' % (ch.running, sup['result']))
        left_in_dock = ch.seated['dock'] is not None and ch.on_arm is None
        rule(5, not left_in_dock or sup['result'] in ('complete', 'refused on paper') or ts2.at('dock') or not ch.station_locked['dock'] or kind == 'jam for good',
             'a head is left locked in the dock with the arm gone after %s (%s)' % (sup['result'], kind))
    else:
        rule(5, kind in ('jam for good', 'jam for a while'), "'not made safe' without a jam (%s): %s" % (kind, sup['rounds'][-1].get('safe')))
    rule(3, all(accounted([s for s in steps if s['name'] in r['steps']], r['run']['outcome']) or r['run']['outcome']['waiting']
                for r in sup['rounds'] if 'run' in r), 'a round with steps not accounted for')
    return out


def pair_plan(rng):
    """Two arms, each a mostly-right plan of its own, with steps of the right arm put after steps of the left at random
    and a shared place taken and freed at random (sometimes freed by an arm that does not hold it, sometimes never
    freed, sometimes taken by both in an order that cannot be met)."""
    out = []
    for dev in ('left', 'right'):
        for s in likely_plan(rng):
            out.append(dict(s, device=dev, name='%s %s' % (dev, s['name']), after=['%s %s' % (dev, a) for a in s['after']], takes=[], frees=[]))
    lefts = [s['name'] for s in out if s['device'] == 'left']
    how = rng.choice(('no places', 'as meant', 'at random'))
    holds = dict(left=False, right=False)
    for s in out:
        if s['device'] == 'right' and rng.random() < 0.25:
            s['after'] = s['after'] + [rng.choice(lefts)]
        if how == 'as meant':                       # the dock area taken with a move to the dock, freed with the next move to a rack
            if s['kind'] == 'move_to' and s['name'].endswith('move dock'):
                s['takes'], holds[s['device']] = ['dock area'], True
            elif s['kind'] == 'move_to' and 'move rack' in s['name'] and holds[s['device']]:
                s['frees'], holds[s['device']] = ['dock area'], False
        elif how == 'at random':
            for place in ('dock area', 'aisle'):
                r = rng.random()
                if r < 0.15:
                    s['takes'] = s['takes'] + [place]
                elif r < 0.30:
                    s['frees'] = s['frees'] + [place]
    return out


def one_pair(seed):
    rng = random.Random(seed)
    steps = pair_plan(rng)
    PL.plan(steps)
    out = dict(seed=seed, steps=steps, rules=[], n=len(steps))

    def rule(n, cond, what):
        if not cond:
            out['rules'].append((n, what))
    a, wa, _da = C.cell(seed)
    b, wb, _db = C.cell(seed + 1)
    a.run(0.5)
    b.run(0.5)
    wa.screw = wb.screw = True
    on_stop = rng.choice(('halt_all', 'continue_independent'))
    scr = AT.screen(lambda: PL.Orchestrator(steps, on_stop), {'left': TS.paper(a), 'right': TS.paper(b)}, ARGS)
    snaps = []
    run = AT.run_plan(PL.Orchestrator(steps, on_stop), {'left': AT.ToolStepper(a, **ARGS), 'right': AT.ToolStepper(b, **ARGS)},
                      lambda: (a.step(), b.step()), a.arm.now, 240.0, keep=snaps.append)
    o = run['outcome']
    same = scr['ok'] == o['complete'] and sorted(scr['refused']) == sorted(o['stopped']) and sorted(scr['stuck']) == sorted(o['stuck'])
    # who is first at a place two arms may both ask for is a matter of time, and with halt_all so is which of several refusals
    # comes first: there the paper shows one order and says so (`races`), and only the verdict is held to it
    timed = bool(scr['races']) or (on_stop == 'halt_all' and not scr['ok'])
    out.update(paper_ok=scr['ok'], complete=o['complete'], stuck=bool(o['stuck']), on_stop=on_stop, raced=bool(scr['races']), same=same)
    rule(7, same or (timed and (scr['ok'] == o['complete'] or scr['races'])),
         'paper: ok %s refused %s stuck %s; world: complete %s stopped %s stuck %s' % (scr['ok'], sorted(scr['refused']), sorted(scr['stuck']), o['complete'],
                                                                                    sorted(o['stopped']), sorted(o['stuck'])))
    names = [s['name'] for s in steps]
    rule(7, o['over'] and all(sum((n in o['done'], n in o['stopped'], n in o['blocked'], n in o['halted'], n in o['waiting'])) == 1 for n in names)
         and (not o['waiting'] or o['stuck']), 'steps not accounted for, or waiting with nothing stuck: %s' % (o,))
    # a step is never under way before what it comes after is done, and a place is never taken while the other arm holds it
    done_at = {r['step']: r['start_s'] + r['seconds'] for r in run['steps'] if r['result'] == 'done'}
    start_at = {}
    for r in run['steps']:
        start_at.setdefault(r['step'], r['start_s'])
    rule(7, all(aft in done_at and done_at[aft] <= start_at[s['name']] + 1e-9 for s in steps if s['name'] in start_at for aft in s['after']),
         'a step started before a step it comes after was done')
    held, clash = {}, []
    by = {s['name']: s for s in steps}
    for kind, t, name in sorted([('s', start_at[n], n) for n in start_at] + [('e', done_at[n], n) for n in done_at], key=lambda x: (x[1], x[0] == 's')):
        s = by[name]
        if kind == 's':
            for p in s['takes']:
                if held.get(p, s['device']) != s['device']:
                    clash.append((p, name))
                held[p] = s['device']
        else:
            for p in s['frees']:
                held.pop(p, None)
    rule(7, not clash, 'a place taken while the other arm held it: %s' % clash)
    rule(4, conserved(a) and conserved(b), 'heads: %s / %s' % (places(a), places(b)))
    return out


rows = []
for seed in range(SEED0, SEED0 + N):
    try:
        rows.append(one(seed))
    except Exception as exc:                        # rule 1: nothing raises
        rows.append(dict(seed=seed, rules=[(1, '%s: %s' % (type(exc).__name__, exc))], steps=[], n=0, done=0, paper_ok=None, result='raised',
                         disturbance='-', world_stop={}))
pairs = []
for seed in range(SEED0, SEED0 + max(1, N // 2)):
    try:
        pairs.append(one_pair(seed))
    except Exception as exc:                        # rule 1 holds for two arms too
        pairs.append(dict(seed=seed, rules=[(1, '%s: %s' % (type(exc).__name__, exc))], steps=[], n=0, paper_ok=None, complete=None, stuck=None, on_stop='-'))
for r in rows + pairs:
    for n, what in r['rules']:
        broken.append((r['seed'], n, what))
        print('     seed %d breaks rule %d: %s' % (r['seed'], n, what[:700]))
        print('       plan: %s' % [(s['name'], s['goal'].get('let_go')) for s in r['steps']])

count = lambda key: {k: sum(1 for r in rows if r.get(key) == k) for k in sorted({str(r.get(key)) for r in rows})}
by_dist = {}
for r in rows:
    by_dist.setdefault(r['disturbance'], {}).setdefault(r['result'], 0)
    by_dist[r['disturbance']][r['result']] += 1
tl = AT.tally([r['record'] for r in rows if 'record' in r])
stops = {}
for name, t in tl['steps'].items():
    for k, n in t['stopped'].items():
        key = (name.split(' ')[1], k)
        stops[key] = stops.get(key, 0) + n
print('     %d plans (seeds %d to %d), %d steps in all; on paper %d pass and %d are refused; undisturbed the world completes %d'
      % (len(rows), SEED0, SEED0 + N - 1, sum(r['n'] for r in rows), sum(1 for r in rows if r['paper_ok']), sum(1 for r in rows if r['paper_ok'] is False),
         sum(1 for r in rows if r['paper_ok'] and not r['world_stop'])))
for d in sorted(by_dist):
    print('     %-16s %s' % (d, ', '.join('%s %d' % kv for kv in sorted(by_dist[d].items()))))
print('     stops under disturbance, by step kind and stop kind: %s' % ', '.join('%s %s %d' % (a, b, n) for (a, b), n in sorted(stops.items())))
late = [(r['seed'], r['disturbance'], i, row['step'], row['why']) for r in rows if 'record' in r for i, rnd in enumerate(r['record']['rounds'])
        for row in rnd.get('steps', []) if row['result'] == 'stopped' and row['why'].startswith('refused')]
for x in late[:12]:
    print('     refused in the world though its round passed on paper: seed %d (%s) round %d, %s: %s' % (x[0], x[1], x[2], x[3], x[4][:260]))
    broken.append((x[0], 6, x[4]))
for n, text in ((1, 'nothing raises: every plan the planner accepts is answered'),
                (2, 'with no disturbance paper and world agree: the same steps refused, the same verdict, the same end state'),
                (3, 'every step ends in exactly one of done / stopped / blocked / halted'),
                (4, 'heads are conserved: each is in exactly one place after every run, disturbed or not'),
                (5, 'under a disturbance the plan ends in a named result, with no spindle running and no head left locked in the dock '
                    'with the arm gone, unless the result says it was not made safe (and then only when a joint was jammed)'),
                (6, 'under a disturbance too, a round that passed on paper has no step REFUSED in the world: what the world adds is '
                    'only what the world alone can say (not settled, not seated, a fault, an event, time)')):
    mine = [b for b in broken if b[1] == n]
    check('rule %d over %d random plans: %s' % (n, len(rows), text), not mine, '%d broken, seeds %s' % (len(mine), sorted({b[0] for b in mine})[:12]))
print('     %d two-arm plans (%d steps): on paper %d pass; %d end with a step stuck on a shared place; the world completes %d; %d have a '
      'RACE for a place (told on paper), and in %d of those the world went another way than the paper'
      % (len(pairs), sum(r['n'] for r in pairs), sum(1 for r in pairs if r['paper_ok']), sum(1 for r in pairs if r['stuck']), sum(1 for r in pairs if r['complete']),
         sum(1 for r in pairs if r.get('raced')), sum(1 for r in pairs if r.get('raced') and not r.get('same'))))
mine7 = [b for b in broken if b[1] == 7]
check('rule 7 over %d random TWO-ARM plans (steps of one arm put after steps of the other at random, shared places taken and freed at '
      'random, both ways of stopping): where the plan has no race for a place, paper and world agree on what completes, what is '
      'refused and what is stuck (with a race the paper says so and shows one order); every step is '
      'accounted for; no step starts before what it comes after is done; no place is taken while the other arm holds it'
      % len(pairs), not mine7, '%d broken, seeds %s' % (len(mine7), sorted({b[0] for b in mine7})[:12]))
check('the random plans are not all of one kind: some pass on paper and some are refused, and every disturbance was drawn',
      N < 20 or (any(r['paper_ok'] for r in rows) and any(r['paper_ok'] is False for r in rows) and len(by_dist) >= 5), (count('paper_ok'), by_dist))
print('%d/%d checks passed' % (sum(ok), len(ok)))
if __name__ == '__main__':
    sys.exit(0 if all(ok) else 1)
