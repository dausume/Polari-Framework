"""
@module simulationLocks.batch_runner

The batch-job runner. A batch job is work that was scheduled to run later instead of inside the request that noticed
it (the first kind: a lazy recompute of stored mechanical step proofs, mech.custom.proof_recompute). Batch jobs wait
in the queue this package already keeps (SimulationQueueEntry rows: no second ledger); this runner starts them by
itself when the device has room, so nobody has to.

Rulings (the user, 2026-12-08): "do not wait until someone runs it, more like based in when there are available
resources if we can do resource based batching"; and yes to simulations somebody queued starting the same way.

One look (tick), every POLARI_BATCH_TICK_S seconds:
  - nothing waits, a run holds the lease, or the backend is quiesced for a move: nothing is started
  - the first waiting entry is of a kind that starts through its own door (msim-run, solution), or of a kind
    POLARI_BATCH_KINDS leaves out: it is left alone and nothing behind it is started (the queue order is kept)
  - what the job needs comes from its resource profile row (resources module, ModuleResourceProfile.min_ram_mb: the
    declared figure until the resources module has measured the engine, the measured one after); a kind with no row
    uses POLARI_BATCH_JOB_MIB and says "assumed"
  - what the device has now comes from the reading the resources module already takes
    (resources.custom.node_resources.local_node_specs: memory available, CPU in use)
  - it fits when the memory available minus the need leaves POLARI_BATCH_KEEP_FREE_MIB, and the CPU in use is at
    or under POLARI_BATCH_MAX_CPU_PCT. A reading that is not known is "does not fit", never a guess.
  - a job that fits is run through the same pump the door uses (runner.pump_queue), then the device is read again
    for the next one: up to POLARI_BATCH_PER_TICK jobs per look, one at a time (the lease is single-writer)
A job that does not fit stays queued; the reason is kept in the last report (GET /api/simulation-queue,
key batchRunner).

Knobs (environment). The numbers are starting values, not measurements:
  POLARI_BATCH_JOBS            resources (default) | off     off = jobs wait until someone runs the pump
  POLARI_BATCH_KINDS           *                             every kind the pump can start, or a comma list of kinds
  POLARI_BATCH_TICK_S          60
  POLARI_BATCH_PER_TICK        4
  POLARI_BATCH_KEEP_FREE_MIB   512    memory left free beside a job
  POLARI_BATCH_MAX_CPU_PCT     50     the device is busy above this: wait
  POLARI_BATCH_JOB_MIB         1024   the need assumed for a kind with no profile row

@consumers polariApiServer.polariServer (start at boot), simulationLocks.locks_api (the last report in the queue
door), simulationLocks.selftest_batch_runner
"""
import os
import threading
import time

from simulationLocks.runner import pump_queue
from simulationLocks.sim_queue import waiting_entries

#: batch kind -> the resource profile row (subject_name) that says what one job of it needs
BATCH_KINDS = {'mech-proof-recompute': 'prf-cad-engines'}
OWN_DOOR = ('msim-run', 'solution')    # kinds the pump cannot start (simulationLocks.runner)
KNOBS = {'POLARI_BATCH_JOBS': 'resources', 'POLARI_BATCH_KINDS': '*',
         'POLARI_BATCH_TICK_S': '60', 'POLARI_BATCH_PER_TICK': '4', 'POLARI_BATCH_KEEP_FREE_MIB': '512',
         'POLARI_BATCH_MAX_CPU_PCT': '50', 'POLARI_BATCH_JOB_MIB': '1024'}
LAST = {}                    # id(manager) -> the report of the last look
_THREADS = {}                # id(manager) -> (thread, stop event)
_ONE = threading.Lock()      # one look at a time in this process


def knobs(env=None):
    env = os.environ if env is None else env
    v = {k: str(env.get(k) or d).strip() for k, d in KNOBS.items()}
    return dict(mode=v['POLARI_BATCH_JOBS'], kinds=[x.strip() for x in v['POLARI_BATCH_KINDS'].split(',') if x.strip()],
                tick_s=float(v['POLARI_BATCH_TICK_S']), per_tick=int(v['POLARI_BATCH_PER_TICK']),
                keep_free_mib=float(v['POLARI_BATCH_KEEP_FREE_MIB']), max_cpu_pct=float(v['POLARI_BATCH_MAX_CPU_PCT']),
                job_mib=float(v['POLARI_BATCH_JOB_MIB']))


def need_of(manager, kind, k):
    """What one job of this kind needs: dict(mib, from). The profile row when there is one, else the knob."""
    subject = BATCH_KINDS.get(kind, '')
    row = None
    if subject:
        try:
            from resources.custom.profile_analysis import find_profile
            row = find_profile(manager, subject)
        except Exception:                                   # noqa: BLE001 - the resources module may be absent
            row = None
    if row is not None:
        mib = float(getattr(row, 'min_ram_mb', 0) or 0)
        if mib > 0:
            return {'mib': mib, 'from': 'profile row %s (%s)' % (subject, getattr(row, 'fidelity', '') or 'declared')}
    return {'mib': k['job_mib'], 'from': 'assumed (no profile row%s; knob POLARI_BATCH_JOB_MIB)'
            % ((' for ' + subject) if subject else '')}


def device_now(manager):
    """This device now, from the reading the resources module takes: dict(available_mib, cpu_pct); None = not known."""
    try:
        from resources.custom.node_resources import local_node_specs
        s = local_node_specs(manager)
    except Exception:                                       # noqa: BLE001 - not known, said as such
        s = {}
    return dict(available_mib=float(s.get('available_ram_mb') or 0) or None,
                cpu_pct=float(s['cpu_pct']) if s.get('logical_cpus') else None)


def fits(need, now, k):
    """-> (ok, why). A reading that is not known does not fit."""
    if now.get('available_mib') is None:
        return False, 'the memory this device has available is not known'
    left = now['available_mib'] - need['mib']
    if left < k['keep_free_mib']:
        return False, ('memory: the job needs %d MiB (%s), the device has %d MiB available, and %d MiB stay free '
                       'beside a job' % (need['mib'], need['from'], now['available_mib'], k['keep_free_mib']))
    if now.get('cpu_pct') is None:
        return False, 'how busy this device\'s CPU is is not known'
    if now['cpu_pct'] > k['max_cpu_pct']:
        return False, 'busy: the CPU is %d%% in use, above %d%%' % (now['cpu_pct'], k['max_cpu_pct'])
    return True, ''


def tick(manager, env=None, reading=None, paused=None):
    """One look. Starts what fits, in queue order, and returns the report (also kept as the last one). `reading`
    and `paused` are injectable (tests; the server passes its quiesce gate as `paused`)."""
    if not _ONE.acquire(blocking=False):
        return dict(at='', ran=[], why='another look is still running its job')
    try:
        return _look(manager, knobs(env), reading or device_now, paused)
    finally:
        _ONE.release()


def _look(manager, k, reading, paused):
    rep = dict(at=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), mode=k['mode'], ran=[], why='')
    try:
        while True:
            head = waiting_entries(manager)
            rep['waiting'] = len(head)
            if k['mode'] != 'resources':
                rep['why'] = 'POLARI_BATCH_JOBS is %s: jobs wait until someone runs the pump' % k['mode']
            elif not head:
                rep['why'] = 'nothing waits'
            elif paused is not None and paused():
                rep['why'] = 'the backend is quiesced for a move'
            elif len(rep['ran']) >= k['per_tick']:
                rep['why'] = '%d job(s) run in this look (knob POLARI_BATCH_PER_TICK); the rest at the next' % k['per_tick']
            elif head[0].sim_kind in OWN_DOOR:
                rep['why'] = ('the first waiting entry (%s) is a %s run: it starts through its own door, and nothing '
                              'behind it starts before it' % (head[0].name, head[0].sim_kind))
            elif '*' not in k['kinds'] and head[0].sim_kind not in k['kinds']:
                rep['why'] = ('the first waiting entry (%s) is a %s run, a kind POLARI_BATCH_KINDS leaves out: it is '
                              'started by whoever asked for it, and nothing behind it starts before it'
                              % (head[0].name, head[0].sim_kind))
            else:
                from simulationLocks.lease import lease_row
                if lease_row(manager).status == 'held':
                    rep['why'] = 'a run holds the lease'
                else:
                    need, now = need_of(manager, head[0].sim_kind, k), reading(manager)
                    ok, why = fits(need, now, k)
                    rep['need'], rep['device'] = need, now
                    if not ok:
                        rep['why'] = why
                    else:
                        name, t0 = head[0].name, time.time()
                        out = pump_queue(manager)
                        rep['ran'].append(dict(entry=name, ok=bool(out.get('ok')), seconds=round(time.time() - t0, 1),
                                               error=str(out.get('error') or '')[:300]))
                        if all(e.name != name for e in waiting_entries(manager)):
                            continue                        # it ran (well or not): read the device again
                        rep['why'] = 'the pump did not start it: %s' % str(out.get('error') or out)[:300]
            break
    except Exception as exc:                                # noqa: BLE001 - a look never takes the backend down
        rep['why'] = 'the look failed: %s' % str(exc)[:300]
    LAST[id(manager)] = rep
    return rep


def last_report(manager):
    k = knobs()
    return dict(LAST.get(id(manager)) or dict(at='', ran=[], why='no look yet'), mode=k['mode'],
                running=id(manager) in _THREADS, everySeconds=k['tick_s'], kinds=k['kinds'])


def start(manager, paused=None, env=None):
    """Start the runner thread of this backend (once). Nothing is started when POLARI_BATCH_JOBS is off."""
    k = knobs(env)
    if k['mode'] != 'resources' or id(manager) in _THREADS:
        return _THREADS.get(id(manager), (None, None))[0]
    stop = threading.Event()

    def loop():
        while not stop.wait(k['tick_s']):
            tick(manager, env=env, paused=paused)

    t = threading.Thread(target=loop, name='batch-job-runner', daemon=True)
    _THREADS[id(manager)] = (t, stop)
    t.start()
    return t


def stop(manager):
    t, ev = _THREADS.pop(id(manager), (None, None))
    if ev is not None:
        ev.set()
    return t
