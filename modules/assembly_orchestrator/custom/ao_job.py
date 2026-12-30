"""
@module assembly_orchestrator.custom.ao_job

ONE CALL for a job: everything ao_tools has, put together in the one order that is safe, with every choice stated.

    run_job(label, steps, scenes, stated, advance, now, checkpoint_path, records_path)

  1 if a checkpoint of this plan lies at checkpoint_path, an earlier orchestrator died in the middle: every device is
    halted and made safe first, and the steps left (the interrupted ones among them) are what is run
    then the kit is accounted for if stated (ao_kit.gate): a kit not loaded or not complete, and no step is run
  2 the plan is seen through (ao_tools.supervise): screened on paper before every round (with the standstill and
    clearance checks if stated), run with the checkpoint kept at every step, events taken from the stated watches,
    made safe after a stop, resumed or given up by the stated policy
  3 the run is kept: one line of JSON appended to records_path, the stopped ones exactly as the completed ones
  4 the checkpoint is removed only when the plan is complete; anything else leaves it for whoever looks next

ONE orchestrator a job (take_job): the job's lock lies beside its checkpoint. A second orchestrator is refused, or,
if it STATES that the holder is dead ('take over'), takes the job; a holder that was only slow finds out the next time
it is about to send anything to a device or to keep a checkpoint or a record, raises Superseded and issues nothing more.

`stated` must hold EVERY key of STATED: nothing has a default. A check that is not wanted is stated as None, which
is then in the record: a job run without the clearance check says so.
"""
import hashlib
import json
import os

from assembly_orchestrator.custom import ao_composite as CO
from assembly_orchestrator.custom import ao_plan as PL
from assembly_orchestrator.custom import ao_tools as AT

STATED = ('on_stop',        # ao_plan: 'halt_all' | 'continue_independent'
          'stepper',        # ToolStepper's numbers: dwell, settle_s, settled_rad, stalled_rad_s
          'policy',         # {stop kind: 'resume' | 'give_up'} for every kind of ao_tools.STOP_KINDS
          'max_rounds',     # how often the plan, or what is left of it, is run at most
          'max_s',          # the longest one round may take
          'back',           # {device: (seconds, profile)} for the way back of an arm that let go and left
          'standing',       # the paper screen's standstill check (screen), or None: not checked
          'clear',          # the paper screen's clearance check for several arms in one space, or None: not checked
          'watches',        # [objects with poll() -> events] (ao_tools.ForceWatch, a laser monitor, ...), [] for none
          'on_event',       # {event kind: 'stop' | 'pass'} for every kind of ao_composite.EVENT_KINDS
          'whose',          # fn(event) -> the device it concerns, or None for every device
          'kit',            # fn(step names, done names) -> dict(ok, problems): is the kit loaded and complete
                            # (ao_kit.gate), asked before the first step of every run; None: not checked
          'who',            # words that name this orchestrator (kept in the job's lock and in the record)
          'if_held')        # the job is held by another orchestrator: 'refuse' | 'take over' (take_job: stating it is dead)


def _plain(v):
    """What of the stated choices can be written down: numbers, words and tables as they are; a function or an object
    by what it is (its name), since the record must say that it was there."""
    if isinstance(v, dict):
        return {str(k): _plain(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_plain(x) for x in v]
    if v is None or isinstance(v, (bool, int, float, str)):
        return v
    return '<%s>' % (getattr(v, '__name__', None) or type(v).__name__)


class Superseded(Exception):
    """Another orchestrator has taken this job over: this one issues nothing more."""


IF_HELD = ('refuse', 'take over')


def take_job(lock_path, who, if_held):
    """ONE orchestrator a job. The job's lock is a file beside its checkpoint that says who holds it; taking it makes it
    in one step that fails if it is there (two that start together cannot both get it).
    who: words that name this orchestrator (kept in the lock, shown to whoever is refused).
    if_held: what to do when the lock is there already: 'refuse' (raise, naming the holder) or 'take over' (put this
        one in its place). Nothing here can tell a dead orchestrator from a slow one: 'take over' is the caller
        STATING that the holder is dead or stopped. If it was only slow, it finds out the next time it is about to
        send anything to a device or keep a checkpoint or a record (`mine` is False), raises Superseded and issues
        nothing more.
    -> the token that says the lock is this one's (for mine / release)."""
    if if_held not in IF_HELD:
        raise ValueError('take_job: if_held is one of %s' % ', '.join(IF_HELD))
    if not who or not isinstance(who, str):
        raise ValueError('take_job: state who this orchestrator is (words)')
    token = os.urandom(16).hex()
    body = json.dumps(dict(token=token, who=who, pid=os.getpid()))
    try:
        fd = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
    except FileExistsError:
        holder = _holder(lock_path)
        if if_held == 'refuse':
            raise ValueError("take_job: the job is held by %s; state 'take over' only if that orchestrator is known to be dead or stopped"
                             % (holder.get('who') or 'an orchestrator whose lock does not read'))
        tmp = '%s.%s.part' % (lock_path, token)
        with open(tmp, 'w') as f:
            f.write(body)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, lock_path)
        if not mine(lock_path, token):                  # two took over at once: the one whose lock it is not stops here
            raise Superseded("take_job: another orchestrator took the job at '%s' over in the same moment" % lock_path)
        return token
    with os.fdopen(fd, 'w') as f:
        f.write(body)
        f.flush()
        os.fsync(f.fileno())
    return token


def _holder(lock_path):
    try:
        with open(lock_path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def mine(lock_path, token):
    """Is the job still this orchestrator's?"""
    return _holder(lock_path).get('token') == token


def release(lock_path, token):
    """The job is let go, if it is still this orchestrator's (a lock another has taken over is left alone)."""
    if mine(lock_path, token):
        os.remove(lock_path)


def fingerprint(steps):
    """What a plan IS, as one word: the SHA-256 of its steps written out in a fixed order. A checkpoint carries it, so
    a plan that was changed since (a pose, a torque, a step more) is not taken up from a checkpoint of what it was."""
    return hashlib.sha256(json.dumps(PL.plan(steps), sort_keys=True).encode()).hexdigest()


def records(path):
    """The runs kept at `path` -> (records, torn): every line that reads as a record, and the lines that do not (an
    orchestrator that died while writing leaves at most half a last line; it is reported, never guessed at)."""
    good, torn = [], []
    if os.path.exists(path):
        with open(path) as f:
            for n, line in enumerate(f, 1):
                if not line.strip():
                    continue
                try:
                    good.append(json.loads(line))
                except ValueError:
                    torn.append(dict(line=n, text=line[:80]))
    return good, torn


def _append(records_path, record):
    with open(records_path, 'a+') as f:
        f.seek(0, os.SEEK_END)
        if f.tell():                                        # a torn last line (no line end) must not swallow this record
            f.seek(f.tell() - 1)
            if f.read(1) != '\n':
                f.write('\n')
        f.write(json.dumps(record) + '\n')
        f.flush()
        os.fsync(f.fileno())


def run_job(label, steps, scenes, stated, advance, now, checkpoint_path, records_path):
    """label: what this job is (words, kept in the record). steps: the plan. scenes: {device: tool scene}.
    stated: every key of STATED. advance(), now(): the world's step and clock (as ao_tools.run_plan).
    checkpoint_path, records_path: where the plan's standing and the runs are kept (files; their directory exists).
    -> dict(result (supervise's), recovered: None or dict(interrupted, done, safe {device: steps}), record, left)"""
    missing = [k for k in STATED if k not in stated]
    extra = sorted(set(stated) - set(STATED))
    if missing or extra:
        raise ValueError('run_job: state every one of %s%s%s' % (', '.join(STATED), '; missing: ' + ', '.join(missing) if missing else '',
                                                               '; not known: ' + ', '.join(extra) if extra else ''))
    # every choice is looked at BEFORE anything is halted or moved (a recovery moves arms)
    bad_policy = [k for k in AT.STOP_KINDS if stated['policy'].get(k) not in ('resume', 'give_up')]
    bad_event = sorted(set(CO.EVENT_KINDS) - set(stated['on_event'])) + sorted(k for k, v in stated['on_event'].items() if v not in ('stop', 'pass'))
    if bad_policy or bad_event:
        raise ValueError("run_job: the policy states 'resume' or 'give_up' for every kind of stop (missing: %s) and on_event 'stop' or 'pass' "
                         "for every event kind (missing or wrong: %s)" % (', '.join(bad_policy) or '-', ', '.join(bad_event) or '-'))
    if not isinstance(stated['max_rounds'], int) or stated['max_rounds'] < 1:
        raise ValueError('run_job: max_rounds is a whole number, 1 or more')
    if stated['kit'] is not None and not callable(stated['kit']):
        raise ValueError('run_job: kit is a check to call before the first step (ao_kit.gate), or None')
    for ts in scenes.values():
        AT.ToolStepper(ts, **stated['stepper'])            # the stepper's numbers, checked against each scene
    lock = '%s.lock' % checkpoint_path
    token = take_job(lock, stated['who'], stated['if_held'])
    try:
        out = _run_job(label, steps, scenes, stated, advance, now, checkpoint_path, records_path, lock, token)
    except ValueError:
        release(lock, token)            # a refusal (a checkpoint of another plan, a choice not stated): the job is not this one's
        raise
    release(lock, token)                # let go only on a return, and only if it is still this one's: an orchestrator that
    return out                          # dies (or raises) leaves the lock, and the next must STATE that it takes over


def _run_job(label, steps, scenes, stated, advance, now, checkpoint_path, records_path, lock, token):
    def still_mine():
        if not mine(lock, token):
            raise Superseded("another orchestrator has taken the job at '%s' over: '%s' issues nothing more" % (checkpoint_path, stated['who']))
    steps = PL.plan(steps)
    mark = fingerprint(steps)
    left, held, recovered = steps, {}, None
    if os.path.exists(checkpoint_path):
        try:
            with open(checkpoint_path) as f:
                snap = json.load(f)
        except ValueError:
            raise ValueError("run_job: the checkpoint at '%s' does not read as one; it is for a person to look at" % checkpoint_path)
        if snap.get('plan_sha256') != mark:
            raise ValueError("run_job: the checkpoint at '%s' is of another plan, or this plan was changed since (it says %s, this plan is %s): "
                             "what was done under the other plan says nothing about this one" % (checkpoint_path, str(snap.get('plan_sha256'))[:12], mark[:12]))
        rec = AT.recover(steps, snap)                       # refuses a snapshot that names steps this plan has not
        recovered = dict(interrupted=rec['interrupted'], done=list(snap['done']), safe={})

        def not_safe(why):
            # kept as every other run is: a recovery that could not make the scene safe is what a person must see first
            record = dict(label=label, plan=rec['left'], stated=_plain(stated), rounds=[], result='not made safe', time_s=0.0,
                          recovered=dict(recovered, not_safe=why))
            still_mine()
            _append(records_path, record)
            return dict(result='not made safe', recovered=record['recovered'], record=record, left=[s['name'] for s in rec['left']])
        safe = {}
        still_mine()                                        # before the first thing is sent to a device
        for d, ts in sorted(scenes.items()):
            AT.ToolStepper(ts, **stated['stepper']).halt()
        t_w = now()                                         # a board that was restarting when the last one died is waited for
        while any(w.startswith('coming up') for ts in scenes.values() for w in ts.arm.not_driven().values()) and now() - t_w < stated['max_s']:
            advance()
        down = {d: ts.arm.not_driven() for d, ts in sorted(scenes.items()) if ts.arm.not_driven()}
        if down:
            return not_safe('not driven: %s' % down)
        for d, ts in sorted(scenes.items()):
            sec, prof = stated['back'].get(d, (None, None))
            try:
                safe[d] = AT.make_safe(ts, d, sec, prof)
            except ValueError as exc:
                return not_safe(str(exc))
            if not any(s_['kind'] == 'move_to' for s_ in safe[d]):
                safe[d] = safe[d] + [dict(s_, after=[x['name'] for x in safe[d]]) for s_ in AT.stand_again(ts, d, steps, snap['done'])]
        recovered['safe'] = {d: [s_['name'] for s_ in v] for d, v in safe.items()}
        why = AT.safe_moves_refused(safe, rec['held'], scenes, stated['clear'])
        if why:
            return not_safe(why)
        todo = [s_ for v in safe.values() for s_ in v]
        if todo:
            r = AT.run_plan(PL.Orchestrator(todo, 'continue_independent'), {d: AT.ToolStepper(ts, **stated['stepper']) for d, ts in scenes.items()},
                            advance, now, stated['max_s'], fence=still_mine)
            if not r['outcome']['complete']:
                return not_safe('; '.join('%s: %s' % kv for kv in sorted(r['outcome']['stopped'].items())))
        left, held = rec['left'], rec['held']
    if not left:
        # the earlier orchestrator died after the plan's last step, before it could say so: nothing is left to run
        still_mine()
        record = dict(label=label, plan=[], stated=_plain(stated), rounds=[], result='complete', time_s=0.0, recovered=recovered)
        _append(records_path, record)
        os.remove(checkpoint_path)
        return dict(result='complete', recovered=recovered, record=record, left=[])
    if stated['kit'] is not None:
        has = {x['name'] for x in left}
        kit = stated['kit']([s['name'] for s in steps], [s['name'] for s in steps if s['name'] not in has])
        if kit['ok'] is not True:
            still_mine()
            record = dict(label=label, plan=left, stated=_plain(stated), rounds=[], result='kit not complete', time_s=0.0, recovered=recovered,
                          kit=_plain(kit))
            _append(records_path, record)
            return dict(result='kit not complete', recovered=recovered, record=record, left=[s['name'] for s in left])
    watches = list(stated['watches'])

    def events():
        return [e for w in watches for e in w.poll()]
    before = [s['name'] for s in steps if s['name'] not in {x['name'] for x in left}]
    keep = AT.checkpoint_to(checkpoint_path)
    sup = AT.supervise(left, stated['on_stop'], scenes, stated['stepper'], advance, now, stated['max_s'], stated['policy'], stated['max_rounds'],
                       stated['back'], events=events, on_event=stated['on_event'], whose=stated['whose'],
                       keep=lambda snap: (still_mine(), keep(dict(snap, plan_sha256=mark, done=before + [n for n in snap['done'] if n not in before])))[1],
                       standing=stated['standing'], clear=stated['clear'], held=held, plan_all=steps, done_before=before, fence=still_mine)
    record = AT.record(label, left, sup, _plain(stated))
    record['recovered'] = recovered
    still_mine()                                            # a run that was taken over is the other one's to record
    _append(records_path, record)
    if sup['result'] == 'complete' and os.path.exists(checkpoint_path) and mine(lock, token):
        os.remove(checkpoint_path)
    return dict(result=sup['result'], recovered=recovered, record=record, left=[s['name'] for s in sup['left']])
