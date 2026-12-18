"""
@module mech.mech_route_selftest

dma-4 (EMBEDDED_PLAN_SET_REVIEW_R1 §4, R-1, R-2, R-3): a part route as composition routing rows, over FIXTURE rows
built here (mech seeds no machines). Hand-expected:

  condition   a beam (length = part z) printed lying flat (y-up or x-up): bending stress along z lies in the bed
              plane -> printed-XY; standing (z-up): z is the stacking axis -> printed-Z; no orientation -> a named gap
  rows        one RoutingDefinition (per_unit part), one RoutingOperation per step (print/drill/tap -> shape,
              anneal -> condition-change, order -> procure), one MechAssemblyOperation per operation bound by name
  admissible  a step naming no capability -> routing_report INADMISSIBLE, naming that step
  procure     an order step is stored as kind procure (not silently 'shape') and the route is admissible
  resolution  fx-printer -> resolved; 'fx-laser' (no row) -> unresolved, named; 'T0' -> legacy, not an error

Run from polari-framework/:  PYTHONPATH=.:modules python3 -m mech.mech_route_selftest
"""
import contextlib
import inspect
import io
import json
import sys
import types
from pathlib import Path

from polariNoCode import graph_builder as gb
from polariNoCode.analysis_calls import call_analysis, resolve_callable

from composition.objects.routing._shared import OPERATION_KINDS as ROUTING_KINDS
from composition.routing_basis import RoutingOperation
from mech.custom.part_route import printed_condition, resolve_route
from mech.mech_capability_basis import ManufacturingCapability
from mech.mech_route_basis import MechAssemblyOperation
from mech.mech_route_seed import SEED_MECH_ASSEMBLY_OPERATIONS, SEED_ROUTE_ANALYSES, SEED_ROUTE_SOLUTIONS, route_seed_pairs
from mech.objects.manufacturing._shared import OPERATION_KINDS as MECH_KINDS

PASS = '\033[92mPASS\033[0m'
FAIL = '\033[91mFAIL\033[0m'
_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print(f'{PASS if cond else FAIL}: {label}' + (f'  [{extra}]' if extra and not cond else ''))


def _row(cls, **kw):
    with contextlib.redirect_stdout(io.StringIO()):
        return cls(**kw)


def _cap(name, kind, process):
    return _row(ManufacturingCapability, name=name, label=name, operation_kind=kind, process=process,
                provenance_id='dma-4-selftest')


BEAM = types.SimpleNamespace(name='fx-beam-p30-L600', family_ref='tslot-extrusion-beam', size_key='p30-s8-L600',
                             designation='fixture lattice beam 30 x 30 x 600', length_mm=600.0,
                             axis_values_json=json.dumps({'series': 'p30-s8'}),
                             dims_json=json.dumps({'L': 600.0, 'width': 30.0, 'height': 30.0, 'process': 'printed'}))
CUBE = types.SimpleNamespace(name='fx-cube', family_ref='tslot-corner-cube', size_key='2020', designation='fixture cube',
                             length_mm=-1.0, axis_values_json='{}', dims_json='{}')
CAPS = [_cap('fx-printer', 'shape', 'fdm-print'), _cap('fx-drill', 'shape', 'drill'),
        _cap('fx-oven', 'condition-change', 'anneal'), _cap('fx-supplier', 'procure', 'procure-cut-to-length')]


def _mgr(caps=CAPS):
    tables = {n: {r['name']: types.SimpleNamespace(**r) for r in rows} for n, c, rows in route_seed_pairs()
              if n in ('AnalysisDefinition', 'SolutionDefinition')}
    tables['ManufacturingCapability'] = {c.name: c for c in caps}
    tables['ManufacturingLimit'] = {}
    tables['MechPartVariant'] = {BEAM.name: BEAM, CUBE.name: CUBE}
    return types.SimpleNamespace(idList=[], objectTables=tables)


mgr = _mgr()


def route(**params):
    return call_analysis(mgr, 'mech-part-route', params)


def S(*steps):
    return json.dumps([dict(zip(('process', 'capability', 'orientation'), s)) for s in steps])


print('== vocabulary: procure in composition (R-3) ==')
check("composition OPERATION_KINDS gained 'procure' (shape, join, condition-change, promote, procure), then the "
      "assembly-step kinds inspect, prepare, position, milestone (voron steel, merged 2026-12-18)",
      ROUTING_KINDS == ('shape', 'join', 'condition-change', 'promote', 'procure', 'inspect', 'prepare', 'position',
                        'milestone'), str(ROUTING_KINDS))
check('mech manufacturing kinds still list each kind once (9 kinds, 9 distinct)',
      len(MECH_KINDS) == 9 and len(set(MECH_KINDS)) == 9 and set(MECH_KINDS) == set(ROUTING_KINDS), str(MECH_KINDS))
check("RoutingOperation(kind='procure') keeps procure (before R-3 it silently became 'shape')",
      _row(RoutingOperation, name='x', kind='procure').kind == 'procure')
check("an unknown kind still becomes 'shape' (composition behaviour unchanged)",
      _row(RoutingOperation, name='x', kind='weld').kind == 'shape')

print('== the extension row holds only what routing lacks ==')
ext_fields = list(inspect.signature(MechAssemblyOperation.__init__).parameters)[1:-1]
op_fields = set(inspect.signature(RoutingOperation.__init__).parameters) - {'self', 'manager'}
meta = {'name', 'is_prior', 'provenance_id', 'notes'}
check('MechAssemblyOperation: routing_operation_ref, build_orientation, insertion_path_json, camera_json, checks_json, '
      'proof_ref', {'routing_operation_ref', 'build_orientation', 'insertion_path_json', 'camera_json', 'checks_json',
                    'proof_ref'} <= set(ext_fields), str(ext_fields))
check('no field of RoutingOperation is repeated on it (only name / is_prior / provenance_id / notes are shared)',
      (set(ext_fields) & op_fields) == meta, str(set(ext_fields) & op_fields))

print('== material condition from build orientation (hand rule) ==')
flat, standing = printed_condition('flat', 'z'), printed_condition('standing', 'z')
check('beam lying flat (flat = y-up), bending stress along z in the bed plane -> printed-XY',
      flat['condition'] == 'printed-XY' and flat['build_orientation'] == 'y-up' and 'bed plane' in flat['reason'],
      str(flat))
check('beam lying on its other side (x-up) -> printed-XY', printed_condition('x-up', 'z')['condition'] == 'printed-XY')
check('beam standing (z-up), z is the layer-stacking axis -> printed-Z, reason says it crosses the layers',
      standing['condition'] == 'printed-Z' and 'crosses the layer' in standing['reason'], str(standing))
check('a load across a standing beam (stress along x, z-up) is in-plane -> printed-XY',
      printed_condition('z-up', 'x')['condition'] == 'printed-XY')
none = printed_condition('', 'z')
check('no orientation -> no condition, a named gap (knob orientation)',
      none['condition'] == '' and none['gap'] == 'build_orientation' and 'orientation' in none['reason'])

print('== the route rows ==')
r = route(variant=BEAM.name, steps=S(('print', 'fx-printer', 'flat'), ('drill', 'fx-drill'), ('tap', 'T0')))
check('mech-part-route answers ok and names a part-route:<variant>@<hash> route', r['ok'] and
      r['route'].startswith('part-route:%s@' % BEAM.name), str(r)[:200])
rd = mgr.objectTables['RoutingDefinition'][r['route']]
check("RoutingDefinition written: per_unit 'part', variant_ref = the MechPartVariant", rd.per_unit == 'part'
      and rd.variant_ref == BEAM.name)
ops = sorted((o for o in mgr.objectTables['RoutingOperation'].values() if o.routing_ref == r['route']),
             key=lambda o: o.sequence)
check('three RoutingOperation rows, sequence 1..3, kinds shape / shape / shape, capability refs as given',
      [o.sequence for o in ops] == [1, 2, 3] and [o.kind for o in ops] == ['shape'] * 3
      and [o.capability_rung_ref for o in ops] == ['fx-printer', 'fx-drill', 'T0'], str([(o.kind, o.capability_rung_ref) for o in ops]))
exts = {e.routing_operation_ref: e for e in mgr.objectTables['MechAssemblyOperation'].values()}
check('one MechAssemblyOperation per operation, bound by name', all(o.name in exts for o in ops)
      and len([e for e in exts if e.startswith(r['route'])]) == 3)
check("build orientation on the print step only: y-up, then '' and ''",
      [exts[o.name].build_orientation for o in ops] == ['y-up', '', ''])
check('reserved fields are empty', all(exts[o.name].insertion_path_json == '' and exts[o.name].camera_json == ''
                                       and exts[o.name].checks_json == '' and exts[o.name].proof_ref == '' for o in ops))
check('route result: flat print -> material condition printed-XY with the reason',
      r['material_condition']['condition'] == 'printed-XY' and r['material_condition']['reason'])
rs = route(variant=BEAM.name, steps=S(('print', 'fx-printer', 'standing')))
check('the same beam printed standing -> printed-Z', rs['ok'] and rs['material_condition']['condition'] == 'printed-Z',
      str(rs.get('material_condition')))
rg = route(variant=BEAM.name, steps=S(('print', 'fx-printer')))
check('print step with no orientation: condition not derived, gap build_orientation',
      rg['material_condition']['condition'] == '' and rg['material_condition']['gap'] == 'build_orientation')
rc = route(variant=CUBE.name, steps=S(('print', 'fx-printer', 'z-up')))
check('a part with no length axis and no stress_axis: gap stress_axis (no guess)',
      rc['material_condition']['gap'] == 'stress_axis', str(rc.get('material_condition')))
check('the route with a legacy rung on the tap step is admissible', r['report']['admissible'] is True,
      r['report']['admissibilityNote'])

print('== capability resolution (R-2) ==')
res = {o['ref']: o for o in r['resolution']['operations']}
check('fx-printer and fx-drill resolve to capability rows', res['fx-printer']['status'] == 'resolved'
      and res['fx-drill']['status'] == 'resolved' and res['fx-printer']['capability']['process'] == 'fdm-print')
check("'T0' is reported as a legacy rung label, not as an error or a gap",
      res['T0']['status'] == 'legacy' and 'legacy' in res['T0']['message'] and r['resolution']['gaps'] == [],
      str(res['T0']))
ru = route(variant=BEAM.name, steps=S(('print', 'fx-printer', 'flat'), ('cut', 'fx-laser')))
un = [o for o in ru['resolution']['operations'] if o['status'] == 'unresolved']
check("an operation naming 'fx-laser' (no such row) is unresolved, the gap names fx-laser and the operation",
      len(un) == 1 and un[0]['ref'] == 'fx-laser' and 'fx-laser' in un[0]['message']
      and un[0]['operation'] in un[0]['message'] and ru['resolution']['gaps'] == [un[0]['message']], str(un))
check('unresolved is not inadmissible: the step does state a capability (routing_report admissible)',
      ru['report']['admissible'] is True)
check('resolution counts: resolved 1, unresolved 1', ru['resolution']['counts'] == {'resolved': 1, 'unresolved': 1},
      str(ru['resolution']['counts']))
rk = route(variant=BEAM.name, steps=S(('print', 'fx-supplier', 'flat')))
check('a print step naming a procure capability resolves with a kind-mismatch warning',
      rk['resolution']['operations'][0]['status'] == 'resolved' and rk['resolution']['operations'][0]['warnings'])
empty = resolve_route(_mgr(caps=[]), 'nothing')
check('resolver over a missing route returns no operations (routing_report refuses it separately)',
      empty['operations'] == [])

print('== admissibility: a step naming no capability (routing_report) ==')
ri = route(variant=BEAM.name, steps=S(('print', 'fx-printer', 'flat'), ('drill', '')))
check('a route with a step naming no capability is INADMISSIBLE in routing_report',
      ri['ok'] and ri['report']['admissible'] is False and 'INADMISSIBLE' in ri['report']['admissibilityNote'])
check('the note names that step', '%s/2-drill' % ri['route'] in ri['report']['admissibilityNote'],
      ri['report']['admissibilityNote'])
check('the resolver calls it unstated (a gap)', ri['resolution']['counts'].get('unstated') == 1)

print('== procure (R-3) ==')
rp = route(variant=BEAM.name, steps=S(('order', 'fx-supplier'), ('drill', 'fx-drill')))
pops = sorted((o for o in mgr.objectTables['RoutingOperation'].values() if o.routing_ref == rp['route']),
              key=lambda o: o.sequence)
check("an order step is stored as kind 'procure', the drill as 'shape'", [o.kind for o in pops] == ['procure', 'shape'],
      str([o.kind for o in pops]))
check('routing_report accepts the procure step: admissible, step kind procure',
      rp['report']['admissible'] is True and rp['report']['steps'][0]['kind'] == 'procure')
check('the procure step resolves to the supplier capability (kind matches, no warning)',
      rp['resolution']['operations'][0]['status'] == 'resolved' and rp['resolution']['operations'][0]['warnings'] == [])
check('a route with no print step derives no printed condition, and says so',
      rp['material_condition']['condition'] == '' and 'no print step' in rp['material_condition']['reason'])
ra = route(variant=BEAM.name, steps=S(('print', 'fx-printer', 'flat'), ('anneal', 'fx-oven'), ('coating', '')))
check('anneal and coating -> condition-change', [o['kind'] for o in ra['operations']] ==
      ['shape', 'condition-change', 'condition-change'])

print('== refusals, idempotence, history ==')
bad = route(variant=BEAM.name, steps=S(('weld', 'fx-printer')))
check('an unknown process is refused naming the knob (not silently stored as shape)',
      bad['ok'] is False and 'weld' in bad['error'] and bad['suggestion']['knob'] == 'steps[].process')
check('an unknown variant is refused naming the knob', route(variant='nope', steps=S(('print', 'fx-printer')))['suggestion']['knob'] == 'variant')
check('no steps: refused naming the knob', route(variant=BEAM.name, steps='')['suggestion']['knob'] == 'steps')
n_before = len(mgr.objectTables['RoutingOperation'])
again = route(variant=BEAM.name, steps=S(('print', 'fx-printer', 'flat'), ('drill', 'fx-drill'), ('tap', 'T0')))
check('the same steps again: same route, created False, no new operation rows',
      again['route'] == r['route'] and again['created'] is False and len(mgr.objectTables['RoutingOperation']) == n_before)
check('a different route is a new row set; the earlier route is kept (no deletes)',
      rs['route'] != r['route'] and r['route'] in mgr.objectTables['RoutingDefinition'])

print('== seeds and manifest ==')
check('two analyses mech-part-route, mech-part-feasibility; callables resolve',
      [a['name'] for a in SEED_ROUTE_ANALYSES] == ['mech-part-route', 'mech-part-feasibility']
      and all(resolve_callable(a['callable_ref']) is not None for a in SEED_ROUTE_ANALYSES))
check('two solutions mech-run-part-route, mech-run-part-feasibility',
      [s['name'] for s in SEED_ROUTE_SOLUTIONS] == ['mech-run-part-route', 'mech-run-part-feasibility'])
check('no MechAssemblyOperation seed rows', SEED_MECH_ASSEMBLY_OPERATIONS == [])
from mech.mech_motion_seed import mech_seed_pairs  # noqa: E402
_pairs = list(mech_seed_pairs())
check('mech_seed_pairs lists MechAssemblyOperation exactly once', [n for n, c, rows in _pairs].count('MechAssemblyOperation') == 1)
check('mech_seed_pairs carries both analyses', {'mech-part-route', 'mech-part-feasibility'} <=
      {r['name'] for n, c, rows in _pairs if n == 'AnalysisDefinition' for r in rows})
manifest = json.loads((Path(__file__).parent / 'polari-app.json').read_text())
check('manifest lists the class, basis, seed, custom files and both selftests',
      'MechAssemblyOperation' in manifest['classes'] and 'mech_route_basis' in manifest['files']['basis']
      and 'mech_route_seed' in manifest['files']['seed'] and 'objects/route/MechAssemblyOperation' in manifest['files']['objects']
      and {'custom/part_route', 'custom/part_feasibility'} <= set(manifest['files']['custom'])
      and {'mech_route_selftest', 'mech_feasibility_selftest'} <= set(manifest['selftests']))

print('== as a no-code solution (the real engine) ==')
m2 = _mgr()
trace = gb.execute(json.loads(SEED_ROUTE_SOLUTIONS[0]['definition']), manager=m2,
                   params={'variant': BEAM.name, 'steps': S(('print', 'fx-printer', 'standing'))})
ret = getattr(trace, 'final_return_value', None)
check('mech-run-part-route via SolutionExecutionEngine: printed-Z standing, admissible',
      isinstance(ret, dict) and ret.get('material_condition', {}).get('condition') == 'printed-Z'
      and ret['report']['admissible'] is True, str(ret)[:200])

print('== independence (R-17) ==')
check('voron and shopprofiles were never imported', not any(k.split('.')[0] in ('voron', 'shopprofiles') for k in sys.modules))

n = sum(_results)
print(f'\n{n}/{len(_results)} checks passed')
