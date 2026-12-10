"""
@module motors.motors_read_selftest

cea-4 (backend-first): the /api/motors/* door's routes as rows.
  rows     one analysis + one DirectInvocation -> AnalysisCall -> ReturnValue solution per door handler (63); every
           callable resolves and takes every declared param (path params + the query keys the handler read)
  shim     a refusal sets http_status from the handler's status; an answer carries none
  retired  the /api/motors door is gone (2026-12-10): MotorsService reads these solutions (frontend regression:
           scripts/test-door-retirement.ts)
The full payload parity (every route, old door vs these) was proved on a live node, 184/184 requests; see
AI-Notes/evaluations/CUSTOM_ENDPOINT_AUDIT.md.

Run: PYTHONPATH=.:modules python3 -m motors.motors_read_selftest
"""
import importlib
import inspect
import json
import sys
import types

from motors.custom import motors_read as read
from motors.motors_read_seed import READS, SEED_MOTORS_READ_ANALYSES, SEED_MOTORS_READ_SOLUTIONS

PASS, FAIL = '\033[92mPASS\033[0m', '\033[91mFAIL\033[0m'
_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print(f'{PASS if cond else FAIL}: {label}' + (f'  [{extra}]' if extra and not cond else ''))


check('one analysis + one solution per former door handler (63)',
      len(READS) == len(SEED_MOTORS_READ_ANALYSES) == len(SEED_MOTORS_READ_SOLUTIONS) == 63, f'{len(READS)}')
bad = []
for a in SEED_MOTORS_READ_ANALYSES:
    mod, fn = a['callable_ref'].split(':')
    f = getattr(importlib.import_module(mod), fn, None)
    if not callable(f):
        bad.append(a['name'])
        continue
    sig = inspect.signature(f).parameters
    declared = set(json.loads(a['params_json']))
    named = {p for p in sig if p not in ('manager', 'params')}
    has_kw = any(p.kind is p.VAR_KEYWORD for p in sig.values())
    if not (named <= declared and has_kw):
        bad.append((a['name'], named - declared))
check('every callable resolves; its named params are declared; query keys arrive as **params', not bad, str(bad))
shapes = {tuple(s['stateClass'] for s in json.loads(sol['definition'])['stateInstances'])
          for sol in SEED_MOTORS_READ_SOLUTIONS}
check('every solution is DirectInvocation -> AnalysisCall -> ReturnValue',
      shapes == {('DirectInvocation', 'AnalysisCall', 'ReturnValue')}, str(shapes))

import ast
_tree = ast.parse(inspect.getsource(read))
_imported = {x.asname or x.name for n in _tree.body if isinstance(n, (ast.Import, ast.ImportFrom)) for x in n.names}
_defs = {n.name for n in _tree.body if isinstance(n, ast.FunctionDef)}
check('no lifted read shadows an engine it imports (clock_sim once did: the read called itself)',
      not (_defs & _imported), str(_defs & _imported))

r = read._Response()
r.status, r.media = '404 Not Found', {'ok': False, 'refusal': 'x'}
check('a refusal carries the handler\'s status as http_status', r.out() == {'ok': False, 'refusal': 'x', 'http_status': 404})
r = read._Response()
r.media = {'ok': True}
check('an answer carries no http_status', r.out() == {'ok': True})

import importlib.util
from polariApiServer import module_endpoints as _me
check('the /api/motors door is retired (2026-12-10): no motor_api module, no endpoint constructor',
      importlib.util.find_spec('motors.motor_api') is None and 'motors' not in _me.MODULE_ENDPOINT_CONSTRUCTORS)


from moduleService.door_reads import read_only_problems as _rop
from polariNoCode.analysis_calls import read_only_solution as _ros
_p = _rop(SEED_MOTORS_READ_ANALYSES)
check('no read declared read_only can reach a write (static, transitive scan)', not _p, str(_p))
_m = types.SimpleNamespace(objectTables={'AnalysisDefinition': {a['name']: types.SimpleNamespace(**a) for a in SEED_MOTORS_READ_ANALYSES}})
_leased = sorted(s['name'] for s in SEED_MOTORS_READ_SOLUTIONS if not _ros(_m, json.loads(s['definition'])))
check('exactly the writers keep the single-writer lease; every other read runs lease-free', _leased == ['motors-run-read-verify-record'], str(_leased))

from moduleService.door_reads import undeclared as _undeclared
_u = _undeclared(SEED_MOTORS_READ_ANALYSES)
check('every query key a read takes is a declared param, and an omitted input reads as absent (not None)', not _u, str(_u))

print(f'\n{sum(_results)}/{len(_results)} checks passed')
sys.exit(0 if all(_results) else 1)
