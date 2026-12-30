"""
@module assembly_orchestrator.custom.ao_job

ONE CALL for a job: everything ao_tools has, put together in the one order that is safe, with every choice stated.

    run_job(label, steps, scenes, stated, advance, now, checkpoint_path, records_path)

  1 if a checkpoint of this plan lies at checkpoint_path, an earlier orchestrator died in the middle: every device is
    halted and made safe first, and the steps left (the interrupted ones among them) are what is run
  2 the plan is seen through (ao_tools.supervise): screened on paper before every round (with the standstill and
    clearance checks if stated), run with the checkpoint kept at every step, events taken from the stated watches,
    made safe after a stop, resumed or given up by the stated policy
  3 the run is kept: one line of JSON appended to records_path, the stopped ones exactly as the completed ones
  4 the checkpoint is removed only when the plan is complete; anything else leaves it for whoever looks next

`stated` must hold EVERY key of STATED: nothing has a default. A check that is not wanted is stated as None, which
is then in the record: a job run without the clearance check says so.
"""
import hashlib
import json
import os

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
          'whose')          # fn(event) -> the device it concerns, or None for every device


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
        safe = {}
        for d, ts in sorted(scenes.items()):
            AT.ToolStepper(ts, **stated['stepper']).halt()
            sec, prof = stated['back'].get(d, (None, None))
            safe[d] = AT.make_safe(ts, d, sec, prof)
        todo = [s for v in safe.values() for s in v]
        if todo:
            r = AT.run_plan(PL.Orchestrator(todo, 'continue_independent'), {d: AT.ToolStepper(ts, **stated['stepper']) for d, ts in scenes.items()},
                            advance, now, stated['max_s'])
            if not r['outcome']['complete']:
                return dict(result='not made safe', recovered=dict(interrupted=rec['interrupted'], done=snap['done'],
                                                                   safe={d: [s['name'] for s in v] for d, v in safe.items()}), record=None, left=rec['left'])
        left, held = rec['left'], rec['held']
        recovered = dict(interrupted=rec['interrupted'], done=list(snap['done']), safe={d: [s['name'] for s in v] for d, v in safe.items()})
    watches = list(stated['watches'])

    def events():
        return [e for w in watches for e in w.poll()]
    before = [s['name'] for s in steps if s['name'] not in {x['name'] for x in left}]
    keep = AT.checkpoint_to(checkpoint_path)
    sup = AT.supervise(left, stated['on_stop'], scenes, stated['stepper'], advance, now, stated['max_s'], stated['policy'], stated['max_rounds'],
                       stated['back'], events=events, on_event=stated['on_event'], whose=stated['whose'],
                       keep=lambda snap: keep(dict(snap, plan_sha256=mark, done=before + [n for n in snap['done'] if n not in before])),
                       standing=stated['standing'], clear=stated['clear'], held=held)
    record = AT.record(label, left, sup, _plain(stated))
    record['recovered'] = recovered
    with open(records_path, 'a+') as f:
        f.seek(0, os.SEEK_END)
        if f.tell():                                        # a torn last line (no line end) must not swallow this record
            f.seek(f.tell() - 1)
            if f.read(1) != '\n':
                f.write('\n')
        f.write(json.dumps(record) + '\n')
        f.flush()
        os.fsync(f.fileno())
    if sup['result'] == 'complete' and os.path.exists(checkpoint_path):
        os.remove(checkpoint_path)
    return dict(result=sup['result'], recovered=recovered, record=record, left=[s['name'] for s in sup['left']])
