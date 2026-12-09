"""
Selftest: a stored step proof made by another FreeCAD is reused, its recompute is queued and done by the pump, and
nothing stored is ever changed (mech.custom.proof_recompute). No FreeCAD needed: the session, the step solution and
the version the worker reports are stand-ins; the records, the queue and the pump are the real code.

Run from polari-framework/:   PYTHONPATH=.:modules python3 modules/mech/mech_proof_recompute_selftest.py
The same path with the real FreeCAD: section 7b of mech_step_proof_selftest.
"""
import hashlib
import json
import sys
from types import SimpleNamespace

from mech.custom import assembly_geometry as ag
from mech.custom import assembly_proof as ap
from mech.custom import proof_recompute as rc
from simulationLocks.runner import pump_queue
from simulationLocks.sim_queue import queue_list, request_run_slot, finish_run_slot

RES = []


def check(label, cond, extra=''):
    RES.append(bool(cond))
    print('  [%s] %s%s' % ('PASS' if cond else 'FAIL', label, ('  ' + str(extra)) if extra and not cond else ''))


def mgr():
    return SimpleNamespace(objectTables={}, idList=[], db=None, dynamicClasses={}, objectTyping=[])


def runs(m):
    return m.objectTables.get('MechAssemblyRun', {})


def snap(m):
    return json.dumps(runs(m), sort_keys=True)


PASS_, FAIL_ = dict(name='final-pose interference', verdict='pass'), dict(name='final-pose interference', verdict='fail')
STEPS = [dict(id='u/%d' % k, kind='place', operation='op-%d' % k) for k in (1, 2, 3)]
S = dict(ok=True, results={}, by_id={x['id']: x for x in STEPS}, plan=dict(steps=STEPS))
A, DOWN = 'asm-test', (0.0, 0.0, -1.0)
SHA = {x['id']: hashlib.sha256(x['id'].encode()).hexdigest() for x in STEPS}
BEHAVE = {}                                         # step id -> 'raise' | list of checks (default: one pass)
ap._get = lambda manager, assembly, step: (S, S['by_id'][step])
ap.session = lambda manager, assembly, out_dir='', down=DOWN, geometry_order=True, jigs='solid': S
ap.step_inputs_hash = lambda s, stp: SHA[stp['id']]
ag.freecad_available = lambda manager=None: (True, 'stand-in')
ag.freecad_install = lambda: dict(version=ag._FREECAD['version'])


def solution(manager, name, params):
    how = BEHAVE.get(params['step'], [PASS_])
    if how == 'raise':
        raise RuntimeError('the worker stopped (stand-in)')
    return ap.step_record(manager, params['assembly'], params['step'], inputs_sha=params['inputs_sha'],
                          checks_json=json.dumps(how), solution=name)


ap.run_solution = solution

print('== 1. which stored record is served ==')
old = dict(name='a', grade='valid', engine_versions_json=json.dumps(dict(freecad='1.0.2')))
bare = dict(name='b', grade='valid', engine_versions_json=json.dumps(dict(proof='asm-proof-1')))
new = dict(name='a@freecad-1.1.4', grade='valid', engine_versions_json=json.dumps(dict(freecad='1.1.4', at='2026-12-08T10:00:00Z')))
heldr = dict(name='a@freecad-1.1.4', grade='invalid', engine_versions_json=json.dumps(dict(freecad='1.1.4', held='worse')))
check('made by the FreeCAD of now: served, not stale', rc.pick([old], '1.0.2') == (old, False, None))
check('made by another: still served, and stale', rc.pick([old], '1.1.4') == (old, True, None))
check('names no FreeCAD (stored before results named one): served, and stale', rc.pick([bare], '1.1.4') == (bare, True, None))
check('the FreeCAD of now is not known: nothing is called stale', rc.pick([old], '') == (old, False, None))
check('a recompute under the FreeCAD of now is the served one', rc.pick([old, new], '1.1.4') == (new, False, None))
check('back on the older FreeCAD its own record is served again', rc.pick([old, new], '1.0.2') == (old, False, None))
check('a held recompute is never served; the old one is, with the row that disagrees, and it is not queued again',
      rc.pick([old, heldr], '1.1.4') == (old, False, heldr))
check('no record: nothing served, nothing stale', rc.pick([], '1.1.4') == (None, False, None))
ref = rc.session_ref('cubby@1', (0, 0, -1), True, 'solid')
check('a session as a queue reference reads back the same (%s)' % ref,
      rc.parse_ref(ref) == ('cubby@1', (0.0, 0.0, -1.0), True, 'solid')
      and rc.parse_ref(rc.session_ref('x', (1, 0, 0), False, True)) == ('x', (1.0, 0.0, 0.0), False, True))

print('== 2. records made under FreeCAD 1.0.2, then the device has 1.1.4 ==')
m = mgr()
ag._FREECAD['version'] = '1.0.2'
for x in STEPS:
    solution(m, 'mech-run-step-slide', dict(assembly=A, step=x['id'], inputs_sha=SHA[x['id']]))
before = snap(m)
check('three records, each naming FreeCAD 1.0.2', len(runs(m)) == 3 and all(rc.made_by(r) == '1.0.2' for r in runs(m).values()))
ag._FREECAD['version'] = '1.1.4'
stale = [x['id'] for x in STEPS if rc.pick(rc.records_of(m, SHA[x['id']]), '1.1.4')[1]]
check('under 1.1.4 all three are still found for reuse, and all three are stale',
      len(stale) == 3 and all(ap.find_record(m, h) is not None for h in SHA.values()))
kept = rc.schedule(m, A, DOWN, True, 'solid', stale, '1.1.4', env={rc.STALE_KNOB: 'keep'})
check('knob %s=keep: nothing is queued, and it says so' % rc.STALE_KNOB, not kept['scheduled'] and not queue_list(m))
one = rc.schedule(m, A, DOWN, True, 'solid', stale, '1.1.4', env={})
two = rc.schedule(m, A, DOWN, True, 'solid', stale, '1.1.4', env={})
q = queue_list(m)
check('scheduling queues one entry and runs nothing; asking again adopts it (no second entry)',
      one['scheduled'] and two['entry'] == one['entry'] and len(q) == 1 and q[0]['state'] == 'queued'
      and snap(m) == before, str(q))

print('== 3. the pump does it: one step fails, one comes out worse, one agrees ==')
BEHAVE.update({'u/1': 'raise', 'u/2': [FAIL_]})
out = pump_queue(m)
res = out.get('result') or {}
check('the pump ran the entry and closed it as done', out.get('ok') and queue_list(m)[0]['state'] == 'done', str(out))
check('every record stored before is unchanged, byte for byte',
      json.dumps({k: v for k, v in runs(m).items() if '@' not in k}, sort_keys=True) == before)
check('the failed step wrote nothing and keeps its stored record (%s)' % (res.get('failed') or [{}])[0].get('error'),
      len(res.get('failed', [])) == 1 and res['failed'][0]['step'] == 'u/1' and len(rc.records_of(m, SHA['u/1'])) == 1)
h2 = rc.pick(rc.records_of(m, SHA['u/2']), '1.1.4')
check('the worse result is kept beside but held: the old record stays served and the answer can name the row '
      'that disagrees', len(res.get('held', [])) == 1 and h2[0]['name'] == 'asm-proof:' + SHA['u/2'][:24]
      and h2[2] is not None and h2[2]['grade'] == 'invalid' and 'not served' in rc.held(h2[2]), str(res.get('held')))
h3 = rc.pick(rc.records_of(m, SHA['u/3']), '1.1.4')
v3 = rc.versions(h3[0])
check('the agreeing result is a new row beside, served from now on, naming the row it recomputes',
      len(res.get('served', [])) == 1 and h3[0]['name'].endswith('@freecad-1.1.4') and not h3[1]
      and v3['recompute_of'] == 'asm-proof:' + SHA['u/3'][:24] and v3['freecad'] == '1.1.4', str(h3[0]))
again = [x['id'] for x in STEPS if rc.pick(rc.records_of(m, SHA[x['id']]), '1.1.4')[1]]
check('only the failed step is still stale (the held one is not queued again)', again == ['u/1'], str(again))

print('== 4. a step that keeps failing is tried a stated number of times, then left as stored ==')
mid = snap(m)
for k in range(3):
    r = rc.schedule(m, A, DOWN, True, 'solid', again, '1.1.4', env={})
    p = pump_queue(m)
    check('try %d: queued, pumped, closed as failed, nothing stored changed' % (k + 1),
          r['scheduled'] and not p.get('ok') and queue_list(m)[-1]['state'] == 'failed' and snap(m) == mid, str(p)[:300])
r = rc.schedule(m, A, DOWN, True, 'solid', again, '1.1.4', env={})
check('after three failed tries no further one is queued, and the answer says why',
      not r['scheduled'] and rc.TRIES_KNOB in r['why'] and all(e['state'] != 'queued' for e in queue_list(m)), str(r))
r = rc.schedule(m, A, DOWN, True, 'solid', again, '1.1.5', env={})
check('a newer FreeCAD is a new reason: queued again', r['scheduled'])
BEHAVE.clear()
p = pump_queue(m)
check('and with the step working, its recompute is written beside and served',
      p.get('ok') and rc.pick(rc.records_of(m, SHA['u/1']), '1.1.4')[0]['name'].endswith('@freecad-1.1.4'), str(p)[:300])

print('== 5. a recompute never rewrites a row ==')
full = snap(m)
rc.MODE.version = '1.1.4'
try:
    o = solution(m, 'mech-run-step-slide', dict(assembly=A, step='u/3', inputs_sha=SHA['u/3']))
finally:
    rc.MODE.version = ''
check('asked a second time for a row that is stored, it writes nothing', snap(m) == full and not o['created'])
ap.step_record(m, A, 'u/3', inputs_sha=SHA['u/3'])
rb = json.loads(rc.pick(rc.records_of(m, SHA['u/3']), '1.1.4')[0]['reused_by_json'])
check('a plain reuse still only notes who reused it', isinstance(rb, list))

print('== 6. the queue is the backend\'s own: a waiting recompute does not jump a run that is asked for ==')
m2 = mgr()
ag._FREECAD['version'] = '1.0.2'
solution(m2, 'mech-run-step-slide', dict(assembly=A, step='u/1', inputs_sha=SHA['u/1']))
ag._FREECAD['version'] = '1.1.4'
rc.schedule(m2, A, DOWN, True, 'solid', ['u/1'], '1.1.4', env={})
slot = request_run_slot(m2, 'scale', 'sim-A')
check('a run asked for after it starts first (the recompute waits at lower priority)',
      slot.get('ok') and [e['state'] for e in queue_list(m2) if e['simKind'] == rc.KIND] == ['queued'], str(slot)[:200])
check('while that run holds the lease the pump starts nothing', not pump_queue(m2).get('ok') and len(runs(m2)) == 1)
finish_run_slot(m2, slot['runContext'], outcome='done')
check('once it is finished the pump does the recompute', pump_queue(m2).get('ok') and len(runs(m2)) == 2)

print('\n%d/%d checks passed' % (sum(RES), len(RES)))
sys.exit(0 if all(RES) else 1)
