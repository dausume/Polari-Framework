"""
@module aquaponics.aquaponics_read_selftest

cea-5 (backend-first): the /api/aquaponics/* doors' routes as rows.
  rows     one analysis + one DirectInvocation -> AnalysisCall -> ReturnValue solution per lifted door handler (46: every
           handler of the 13 doors but pot-flow's CAD download, which aquaponics-pot-flow-cad already serves); every
           callable resolves and takes its declared params (path params; query keys and the POST payload as keywords)
  shim     a refusal carries the handler's status as http_status, an answer none; a POST body arrives as bytes (door) or a
           dict (solution); an empty / malformed body is falcon's own 400 for req.media readers
  names    no lifted read shadows a name its module imports (motors' clock_sim once called itself)
  door     every lifted door handler is a one-line wrapper; the wrapper moves http_status back onto the response
The full payload parity (every read-only route, old door vs these) was proved on a live node; see
AI-Notes/evaluations/CUSTOM_ENDPOINT_AUDIT.md.

Run: PYTHONPATH=.:modules python3 -m aquaponics.aquaponics_read_selftest
"""
import ast
import glob
import importlib
import inspect
import json
import os
import sys
import types

import falcon

from aquaponics.aquaponics_read_seed import READS, SEED_AQUAPONICS_READ_ANALYSES, SEED_AQUAPONICS_READ_SOLUTIONS
from aquaponics.custom.read_shim import Request, Response, door_answer, door_query

PASS, FAIL = '\033[92mPASS\033[0m', '\033[91mFAIL\033[0m'
_results = []
HERE = os.path.dirname(os.path.abspath(__file__))


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print(f'{PASS if cond else FAIL}: {label}' + (f'  [{extra}]' if extra and not cond else ''))


doors = {}
for path in sorted(glob.glob(os.path.join(HERE, '*_api.py'))):
    stem = os.path.basename(path)[:-len('_api.py')]
    mod = importlib.import_module('aquaponics.%s_api' % stem)
    cls = next(c for _, c in inspect.getmembers(mod, inspect.isclass)
               if c.__module__ == mod.__name__ and any(n.startswith('on_') for n in vars(c)))
    doors[stem] = cls
handlers = [(s, n) for s, c in doors.items() for n in vars(c) if n.startswith('on_')]
check('13 doors, 48 handlers; 46 lifted + pot-flow\'s 2 CAD handlers kept',
      len(doors) == 13 and len(handlers) == 48 and len(READS) == len(SEED_AQUAPONICS_READ_ANALYSES)
      == len(SEED_AQUAPONICS_READ_SOLUTIONS) == 46, f'{len(doors)} {len(handlers)} {len(READS)}')

bad = []
for a in SEED_AQUAPONICS_READ_ANALYSES:
    mod, fn = a['callable_ref'].split(':')
    f = getattr(importlib.import_module(mod), fn, None)
    if not callable(f):
        bad.append(a['name']); continue
    sig = inspect.signature(f).parameters
    named = {p for p in sig if p != 'manager'} - {'params'}
    declared = set(json.loads(a['params_json']))
    if not (named <= declared and any(p.kind is p.VAR_KEYWORD for p in sig.values())):
        bad.append((a['name'], sorted(named - declared)))
check('every callable resolves; its named params are declared; query keys arrive as **params', not bad, str(bad))
shapes = {tuple(s['stateClass'] for s in json.loads(sol['definition'])['stateInstances']) for sol in SEED_AQUAPONICS_READ_SOLUTIONS}
check('every solution is DirectInvocation -> AnalysisCall -> ReturnValue',
      shapes == {('DirectInvocation', 'AnalysisCall', 'ReturnValue')}, str(shapes))

r = Response(); r.status, r.media = '404 Not Found', {'ok': False, 'error': 'x'}
check('a refusal carries the handler\'s status as http_status', r.out() == {'ok': False, 'error': 'x', 'http_status': 404})
r = Response(); r.media = {'ok': True}
check('an answer carries no http_status', r.out() == {'ok': True})
check('a POST body arrives the same as bytes (door) or a dict (solution)',
      json.load(Request({}, b'{"a": 1}').bounded_stream) == json.load(Request({}, {'a': 1}).bounded_stream) == {'a': 1}
      and Request({}, None).content_length is None and Request({}, {'a': 1}).media == {'a': 1})
errs = []
for raw, exc in ((None, falcon.MediaNotFoundError), (b'{nope', falcon.MediaMalformedError)):
    try:
        Request({}, raw).media
        errs.append('no raise')
    except exc:
        pass
check('an empty / malformed body is falcon\'s own 400 for req.media readers (as the door answered)', not errs, str(errs))
_calls = []
_lazy = Request({}, lambda: _calls.append(1) or {'k': 2})
check('a deferred req.media (pot-flow\'s door) is read only when the handler reads it', not _calls and _lazy.media == {'k': 2} and _calls == [1])
check('the door\'s query passes non-path keys only', door_query(types.SimpleNamespace(params={'name': 'a', 'soil': 'b'}), ('name',)) == {'soil': 'b'})

shadow = {}
for path in glob.glob(os.path.join(HERE, 'custom', '*_read.py')):
    t = ast.parse(open(path).read())
    imported = {x.asname or x.name.split('.')[0] for n in t.body if isinstance(n, (ast.Import, ast.ImportFrom)) for x in n.names}
    defs = {n.name for n in t.body if isinstance(n, ast.FunctionDef)}
    if defs & imported:
        shadow[os.path.basename(path)] = sorted(defs & imported)
check('no lifted read shadows a name its module imports', not shadow, str(shadow))

long_ = []
for stem, cls in doors.items():
    for n in vars(cls):
        if n.startswith('on_') and not (stem == 'pot_flow' and n in ('on_get_cad', 'on_post_cad')):
            if len(inspect.getsource(getattr(cls, n)).strip().split('\n')) != 2:
                long_.append((stem, n))
check('every lifted door handler is a one-line wrapper over its read', not long_, str(long_))

from aquaponics.custom import plant_read
door = object.__new__(doors['plant'])
door.manager = types.SimpleNamespace(objectTables={})
resp = types.SimpleNamespace(status='200 OK', media=None)
door.on_get_budget(types.SimpleNamespace(params={}), resp, 'no-such-plant')
want = plant_read.get_budget(door.manager, name='no-such-plant')
check('the door moves http_status onto the response and answers the read\'s payload without it',
      'http_status' in want and resp.status.startswith(str(want['http_status'])) and 'http_status' not in resp.media
      and dict(resp.media, http_status=want['http_status']) == want, f'{resp.status} {resp.media} {want}')


from moduleService.door_reads import read_only_problems as _rop
from polariNoCode.analysis_calls import read_only_solution as _ros
_p = _rop(SEED_AQUAPONICS_READ_ANALYSES)
check('no read declared read_only can reach a write (static, transitive scan)', not _p, str(_p))
_m = types.SimpleNamespace(objectTables={'AnalysisDefinition': {a['name']: types.SimpleNamespace(**a) for a in SEED_AQUAPONICS_READ_ANALYSES}})
_leased = sorted(s['name'] for s in SEED_AQUAPONICS_READ_SOLUTIONS if not _ros(_m, json.loads(s['definition'])))
check('exactly the writers keep the single-writer lease; every other read runs lease-free', _leased == ['aquaponics-run-read-plant-growth-normalized-post-advance', 'aquaponics-run-read-pot-flow-post-bench', 'aquaponics-run-read-pot-system-get-impact', 'aquaponics-run-read-pot-system-post-impact', 'aquaponics-run-read-vermicompost-post-simulate'], str(_leased))

from moduleService.door_reads import undeclared as _undeclared
_u = _undeclared(SEED_AQUAPONICS_READ_ANALYSES)
check('every query key a read takes is a declared param, and an omitted input reads as absent (not None)', not _u, str(_u))

print(f'\n{sum(_results)}/{len(_results)} checks passed')
sys.exit(0 if all(_results) else 1)
