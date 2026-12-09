"""
Selftest: the batch-job runner starts waiting batch jobs by itself when the device has room, and only then
(simulationLocks.batch_runner). The device reading, the job and the profile row are stand-ins; the queue, the lease,
the pump and the runner are the real code.

Run from polari-framework/:   PYTHONPATH=.:modules python3 simulationLocks/selftest_batch_runner.py
"""
import sys
import time
from types import SimpleNamespace

from simulationLocks import batch_runner as br
from simulationLocks import runner
from simulationLocks.sim_queue import enqueue_entry, finish_run_slot, queue_list, request_run_slot

RES, RAN = [], []
KIND = 'mech-proof-recompute'


def check(label, cond, extra=''):
    RES.append(bool(cond))
    print('  [%s] %s%s' % ('PASS' if cond else 'FAIL', label, ('  ' + str(extra)) if extra and not cond else ''))


def mgr(profile_mib=None):
    m = SimpleNamespace(objectTables={}, idList=[], db=None, dynamicClasses={}, objectTyping=[])
    if profile_mib is not None:
        m.objectTables['ModuleResourceProfile'] = {'p': SimpleNamespace(
            name='prf-cad-engines-resource-profile', subject_name='prf-cad-engines', min_ram_mb=profile_mib,
            fidelity='declared')}
    return m


def dispatch(manager, kind, ref):
    RAN.append(ref)
    if ref.startswith('raise'):
        raise RuntimeError('the job stopped (stand-in)')
    return dict(ok=not ref.startswith('bad'))


runner._dispatch = dispatch


def device(available, cpu):
    return lambda manager: dict(available_mib=available, cpu_pct=cpu)


def states(m):
    return [e['state'] for e in queue_list(m)]


ROOMY, ENV = device(4000.0, 10.0), {}

print('== 1. what a job needs, and whether it fits ==')
k = br.knobs(ENV)
check('the defaults are on: resources mode, every kind the pump can start, one look a minute',
      k['mode'] == 'resources' and k['kinds'] == ['*'] and k['tick_s'] == 60.0)
ns = br.need_of(mgr(300.0), 'scale', k)
check('a kind with no profile row of its own (a queued simulation): the knob figure, named as assumed',
      ns['mib'] == 1024.0 and ns['from'].startswith('assumed'), str(ns))
n = br.need_of(mgr(300.0), KIND, k)
check('the need comes from the engine\'s resource profile row, and says so', n['mib'] == 300.0 and 'prf-cad-engines' in n['from']
      and 'declared' in n['from'], str(n))
n0 = br.need_of(mgr(), KIND, k)
check('no profile row: the knob figure, named as assumed', n0['mib'] == 1024.0 and n0['from'].startswith('assumed'), str(n0))
check('room for the job and the part kept free, CPU quiet: fits', br.fits(n, dict(available_mib=900.0, cpu_pct=20.0), k)[0])
f = br.fits(n, dict(available_mib=700.0, cpu_pct=20.0), k)
check('the job alone would fit but not with the part kept free: does not fit, with the figures', not f[0]
      and '300' in f[1] and '700' in f[1] and '512' in f[1], f[1])
f = br.fits(n, dict(available_mib=4000.0, cpu_pct=80.0), k)
check('a busy CPU: does not fit', not f[0] and f[1].startswith('busy'), f[1])
check('a reading that is not known is never a fit', not br.fits(n, dict(available_mib=None, cpu_pct=5.0), k)[0]
      and not br.fits(n, dict(available_mib=4000.0, cpu_pct=None), k)[0])

print('== 2. a look runs what fits, by itself ==')
m = mgr(300.0)
check('nothing waits: nothing is started', br.tick(m, ENV, ROOMY)['why'] == 'nothing waits' and not RAN)
enqueue_entry(m, KIND, 'job-1')
r = br.tick(m, ENV, device(600.0, 10.0))
check('the device has no room: the job stays queued and the look says why',
      not r['ran'] and states(m) == ['queued'] and r['why'].startswith('memory') and not RAN, str(r))
r = br.tick(m, ENV, device(4000.0, 95.0))
check('the device is busy: the job stays queued', not r['ran'] and states(m) == ['queued'] and r['why'].startswith('busy'))
r = br.tick(m, ENV, ROOMY)
check('the device has room: the job is run, nobody asked', [x['entry'] for x in r['ran']] == [queue_list(m)[0]['name']]
      and r['ran'][0]['ok'] and states(m) == ['done'] and RAN == ['job-1'], str(r))
check('the last look is kept for the queue door', br.last_report(m)['ran'] == r['ran'] and br.last_report(m)['mode'] == 'resources')

print('== 3. several jobs: one at a time, the device read again before each, a stated number per look ==')
m, calls = mgr(300.0), []
del RAN[:]
for i in range(7):
    enqueue_entry(m, KIND, 'job-%d' % i)


def shrinking(manager):
    calls.append(1)
    return dict(available_mib=4000.0 if len(calls) <= 2 else 500.0, cpu_pct=10.0)


r = br.tick(m, ENV, shrinking)
check('two run, then the device has no room: the third stays queued', len(r['ran']) == 2 and len(calls) == 3
      and states(m).count('queued') == 5 and r['why'].startswith('memory'), str(r))
r = br.tick(m, ENV, ROOMY)
check('with room, a look runs at most POLARI_BATCH_PER_TICK (4) and leaves the rest for the next',
      len(r['ran']) == 4 and 'POLARI_BATCH_PER_TICK' in r['why'] and states(m).count('queued') == 1, str(r))
r = br.tick(m, ENV, ROOMY)
check('the next look runs the one left', len(r['ran']) == 1 and r['why'] == 'nothing waits')
check('in the order they were queued', RAN == ['job-%d' % i for i in range(7)], str(RAN))

print('== 4. a job that fails ==')
m = mgr(300.0)
del RAN[:]
enqueue_entry(m, KIND, 'raise-1')
enqueue_entry(m, KIND, 'bad-2')
enqueue_entry(m, KIND, 'job-3')
r = br.tick(m, ENV, ROOMY)
check('a job that raises and one that answers not-ok are closed as failed; the one behind them still runs',
      states(m) == ['failed', 'failed', 'done'] and [x['ok'] for x in r['ran']] == [False, False, True], str(r))
check('a failed job is not started again by the runner', not br.tick(m, ENV, ROOMY)['ran'] and len(RAN) == 3)

print('== 5. it never gets in the way ==')
m = mgr(300.0)
del RAN[:]
enqueue_entry(m, KIND, 'job-1', priority=-1)
r = br.tick(m, {'POLARI_BATCH_JOBS': 'off'}, ROOMY)
check('knob POLARI_BATCH_JOBS=off: nothing is started, and it says so', not r['ran'] and 'off' in r['why'] and not RAN)
r = br.tick(m, ENV, ROOMY, paused=lambda: True)
check('the backend is quiesced for a move: nothing is started', not r['ran'] and 'quiesced' in r['why'] and not RAN)
slot = request_run_slot(m, 'scale', 'sim-A')
r = br.tick(m, ENV, ROOMY)
check('a run somebody asked for holds the lease: nothing is started', slot.get('ok') and not r['ran'] and 'lease' in r['why']
      and not RAN, str(r))
finish_run_slot(m, slot['runContext'], outcome='done')
check('once it is finished the next look runs the job', len(br.tick(m, ENV, ROOMY)['ran']) == 1 and RAN == ['job-1'])
m = mgr(300.0)
del RAN[:]
enqueue_entry(m, 'scale', 'asked-for', priority=0)
enqueue_entry(m, KIND, 'job-1', priority=-1)
r = br.tick(m, {'POLARI_BATCH_KINDS': KIND}, ROOMY)
check('knob POLARI_BATCH_KINDS names kinds: a queued simulation of another kind is not started, and not jumped',
      not r['ran'] and 'leaves out' in r['why'] and states(m) == ['queued', 'queued'] and not RAN, str(r))
r = br.tick(m, ENV, ROOMY)
check('by default a simulation somebody queued starts by itself too, in queue order', len(r['ran']) == 2
      and RAN == ['asked-for', 'job-1'], str(r))
m = mgr(300.0)
enqueue_entry(m, 'msim-run', 'needs-its-own-door')
r = br.tick(m, ENV, ROOMY)
check('a kind that starts through its own door is left queued and not tried', not r['ran']
      and states(m) == ['queued'] and 'its own door' in r['why'], str(r))


def broken(manager):
    raise OSError('no reading (stand-in)')


m = mgr(300.0)
enqueue_entry(m, KIND, 'job-1')
r = br.tick(m, ENV, broken)
check('a look that breaks starts nothing and does not raise', not r['ran'] and r['why'].startswith('the look failed')
      and states(m) == ['queued'])

print('== 6. the thread ==')
m = mgr(300.0)
del RAN[:]
enqueue_entry(m, KIND, 'job-1')
check('off: no thread is started', br.start(m, env={'POLARI_BATCH_JOBS': 'off'}) is None and not br.last_report(m)['running'])
br.device_now = ROOMY
t = br.start(m, env={'POLARI_BATCH_TICK_S': '0.05'})
check('on: one daemon thread, and a second start is the same one', t is not None and t.daemon
      and br.start(m, env={'POLARI_BATCH_TICK_S': '0.05'}) is t)
end = time.time() + 5
while time.time() < end and states(m) != ['done']:
    time.sleep(0.05)
check('the job queued before is run by the thread, with nobody asking', states(m) == ['done'] and RAN == ['job-1'], str(states(m)))
br.stop(m)
t.join(2)
check('stop ends the thread', not t.is_alive() and not br.last_report(m)['running'])

print('\n%d/%d checks passed' % (sum(RES), len(RES)))
sys.exit(0 if all(RES) else 1)
