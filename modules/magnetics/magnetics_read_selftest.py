"""
@module magnetics.magnetics_read_selftest

cea-3 (backend-first): the /api/magnetics/* reads as rows.
  rows       one analysis + one DirectInvocation -> AnalysisCall -> ReturnValue solution per read; every callable
             resolves; every declared param is a keyword the function takes
  answers    every list read answers ok on a seeded tree; refusals carry the door's status (404 unknown names,
             400 missing role / unknown powder) as http_status
  engine     one solution runs through the REAL graph engine and returns the read's payload
  retired    the /api/magnetics door is gone (2026-12-10): MagneticsService reads these solutions

Run: PYTHONPATH=.:modules python3 -m magnetics.magnetics_read_selftest
"""
import importlib
import inspect
import json
import sys
import types

from magnetics.custom import magnetics_read as read
from magnetics.magnetics_read_seed import READS, SEED_MAGNETICS_READ_ANALYSES, SEED_MAGNETICS_READ_SOLUTIONS
from magnetics.magnet_seed import SEED_MAGNETIC_POWDERS, SEED_MATERIAL_OPTIONS, SEED_USE_ROLES
from magnetics.magnet_block_basis import (SEED_BLOCK_LAYOUTS, SEED_BLOCK_PLACEMENTS, SEED_BLOCK_VARIANTS,
                                          SEED_JOINT_MORTARS)
from magnetics.magnet_circuit_basis import SEED_FLUX_NODES, SEED_MAGNETIC_CIRCUITS, SEED_MAGNETIC_ELEMENTS
from magnetics.field_view_basis import SEED_FIELD_BANDS, SEED_FIELD_GROUPS, SEED_FIELD_VIEWS
from supplychain.sourcing_seed import (SEED_PRICE_CITATIONS, SEED_PRODUCT_FORMULAS, SEED_PRODUCT_REQUIREMENTS,
                                       SEED_SOURCE_POLICIES, SEED_SUPPLY_SOURCES)

PASS, FAIL = '\033[92mPASS\033[0m', '\033[91mFAIL\033[0m'
_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print(f'{PASS if cond else FAIL}: {label}' + (f'  [{extra}]' if extra and not cond else ''))


def _mgr():
    def table(seed):
        return {s['name']: types.SimpleNamespace(**s) for s in seed}
    m = types.SimpleNamespace()
    m.objectTables = {
        'MaterialUseRole': table(SEED_USE_ROLES), 'MagneticMaterialOption': table(SEED_MATERIAL_OPTIONS),
        'MagneticPowderDefinition': table(SEED_MAGNETIC_POWDERS),
        'BlockSizeVariant': table(SEED_BLOCK_VARIANTS), 'BlockLayoutDefinition': table(SEED_BLOCK_LAYOUTS),
        'BlockPlacement': table(SEED_BLOCK_PLACEMENTS), 'JointMortarAssignment': table(SEED_JOINT_MORTARS),
        'FluxNodeDefinition': table(SEED_FLUX_NODES), 'MagneticCircuitDefinition': table(SEED_MAGNETIC_CIRCUITS),
        'MagneticElementDefinition': table(SEED_MAGNETIC_ELEMENTS),
        'FieldThresholdBand': table(SEED_FIELD_BANDS), 'FieldViewDefinition': table(SEED_FIELD_VIEWS),
        'FieldViewGroup': table(SEED_FIELD_GROUPS),
        'SupplySourceProfile': table(SEED_SUPPLY_SOURCES), 'PriceCitation': table(SEED_PRICE_CITATIONS),
        'ProductInputRequirement': table(SEED_PRODUCT_REQUIREMENTS), 'ProductFormula': table(SEED_PRODUCT_FORMULAS),
        'SourcePreferencePolicy': table(SEED_SOURCE_POLICIES)}
    return m


mgr = _mgr()

print('== rows ==')
check('one analysis + one solution per read (18)',
      len(READS) == len(SEED_MAGNETICS_READ_ANALYSES) == len(SEED_MAGNETICS_READ_SOLUTIONS) == 18)
bad = []
for a in SEED_MAGNETICS_READ_ANALYSES:
    mod, fn = a['callable_ref'].split(':')
    f = getattr(importlib.import_module(mod), fn, None)
    if not callable(f):
        bad.append(a['name'])
        continue
    takes = set(inspect.signature(f).parameters)
    if not set(json.loads(a['params_json'])) <= takes:
        bad.append((a['name'], set(json.loads(a['params_json'])) - takes))
check('every callable resolves and takes every declared param', not bad, str(bad))
shapes = {tuple(s['stateClass'] for s in json.loads(sol['definition'])['stateInstances'])
          for sol in SEED_MAGNETICS_READ_SOLUTIONS}
check('every solution is DirectInvocation -> AnalysisCall -> ReturnValue',
      shapes == {('DirectInvocation', 'AnalysisCall', 'ReturnValue')}, str(shapes))

print('== answers ==')
lists = {'catalog': 'options', 'roles': 'roles', 'powders': 'powders', 'circuits': 'circuits',
         'layouts': 'layouts', 'fieldviews': 'views'}
empty = [k for k, key in lists.items() if not (getattr(read, k)(mgr).get('ok') and getattr(read, k)(mgr)[key])]
check('every list read answers ok with rows on the seeded tree', not empty, str(empty))
opt0, role0 = SEED_MATERIAL_OPTIONS[0]['name'], SEED_USE_ROLES[0]['name']
check('viability of a seeded option answers every role', len(read.viability(mgr, option=opt0)['roles']) == len(SEED_USE_ROLES))
check('search / ladder for a seeded role answer ok', read.search(mgr, role=role0)['ok'] and read.ladder(mgr, role=role0)['ok'])
circ, lay = SEED_MAGNETIC_CIRCUITS[0]['name'], SEED_BLOCK_LAYOUTS[0]['name']
check('solve a seeded circuit and network / dry-fit a seeded layout answer ok',
      read.solve(mgr, circuit=circ)['ok'] and read.layout_network(mgr, layout=lay)['ok']
      and read.layout_dryfit(mgr, layout=lay)['ok'])
refusals = {'viability': read.viability(mgr, option='nope'), 'search': read.search(mgr, role='nope'),
            'ladder (no role)': read.ladder(mgr), 'ladder': read.ladder(mgr, role='nope'),
            'predict': read.predict(mgr, powder='nope', matrix='wax', volPct=40),
            'promotion': read.promotion(mgr, option='nope'), 'solve': read.solve(mgr, circuit='nope'),
            'layout-network': read.layout_network(mgr, layout='nope'),
            'layout-cost': read.layout_cost(mgr, layout='nope'), 'layout-dryfit': read.layout_dryfit(mgr, layout='nope'),
            'fieldview': read.fieldview(mgr, view='nope'), 'fieldview-group': read.fieldview_group(mgr, group='nope')}
want = {'ladder (no role)': 400, 'predict': 400}
wrong = {k: (v.get('ok'), v.get('http_status')) for k, v in refusals.items()
         if v.get('ok') is not False or v.get('http_status') != want.get(k, 404)}
check('every refusal is ok False with the door\'s status (404 unknown names; 400 no role / unknown powder)',
      not wrong, str(wrong))

print('== engine ==')
from polariNoCode import graph_builder as gb
from polariNoCode.graph_compilers import final_context_of
sol = next(s for s in SEED_MAGNETICS_READ_SOLUTIONS if s['name'] == 'magnetics-run-read-viability')
try:
    from polariNoCode.analysis_calls import AnalysisDefinition  # noqa: F401
    mgr.objectTables['AnalysisDefinition'] = {a['name']: types.SimpleNamespace(**a)
                                              for a in SEED_MAGNETICS_READ_ANALYSES}
    trace = gb.execute(json.loads(sol['definition']), manager=mgr, params={'option': opt0})
    got = (final_context_of(trace) or {}).get('result') or {}
    check('magnetics-run-read-viability runs through the real engine and returns the read',
          got.get('ok') and got.get('option') == opt0 and len(got.get('roles', [])) == len(SEED_USE_ROLES),
          str(getattr(trace, 'error_summary', '') or got)[:300])
except Exception as e:                                    # noqa: BLE001
    check('magnetics-run-read-viability runs through the real engine', False, f'{type(e).__name__}: {e}')

print('== retired door ==')
import importlib.util
from polariApiServer import module_endpoints as _me
check('the /api/magnetics door is retired (2026-12-10): no magnet_api module, no endpoint constructor',
      importlib.util.find_spec('magnetics.magnet_api') is None and 'magnetics' not in _me.MODULE_ENDPOINT_CONSTRUCTORS)

from moduleService.door_reads import read_only_problems as _rop
from polariNoCode.analysis_calls import read_only_solution as _ros
_p = _rop(SEED_MAGNETICS_READ_ANALYSES)
check('no read declared read_only can reach a write (static, transitive scan)', not _p, str(_p))
_m = types.SimpleNamespace(objectTables={'AnalysisDefinition': {a['name']: types.SimpleNamespace(**a) for a in SEED_MAGNETICS_READ_ANALYSES}})
_leased = sorted(s['name'] for s in SEED_MAGNETICS_READ_SOLUTIONS if not _ros(_m, json.loads(s['definition'])))
check('exactly the writers keep the single-writer lease; every other read runs lease-free', _leased == [], str(_leased))

from moduleService.door_reads import undeclared as _undeclared
_u = _undeclared(SEED_MAGNETICS_READ_ANALYSES)
check('every query key a read takes is a declared param, and an omitted input reads as absent (not None)', not _u, str(_u))

n = len(_results)

print(f'\n{sum(_results)}/{n} checks passed')
sys.exit(0 if all(_results) else 1)
