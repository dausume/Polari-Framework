"""
@module mech.mech_capability_selftest

dma-3 (EMBEDDED_PLAN_SET_REVIEW_R1 §4, R-7, R-11, R-17): ManufacturingCapability + ManufacturingLimit rows and the
`mech-capability-coverage` analysis, over FIXTURE rows built here (mech seeds no machines). Hand-expected:

  fx-printer   build_x cited + min_wall a knob with no source        -> provisional, uncited = [min_wall]
               ... asking also for tolerance:hole_diameter           -> invalid, hole_diameter a named gap, no value
               ... asking only for dimension:build_x                 -> valid (only cited limits used)
  fx-saw       every limit cited / measured with a source            -> valid
  fx-supplier  operation kind procure, a cited lead time             -> valid, no warnings
  scope        a pla-scoped row answers @pla, not @petg; an unscoped row answers any material
  no rows      the analysis refuses naming the knob (R-17: mech passes with voron / shopprofiles absent)

Run from polari-framework/:  PYTHONPATH=.:modules python3 -m mech.mech_capability_selftest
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

from mech.mech_capability_basis import ManufacturingCapability, ManufacturingLimit
from mech.mech_capability_seed import (SEED_CAPABILITY_ANALYSES, SEED_CAPABILITY_SOLUTIONS, SEED_MANUFACTURING_CAPABILITIES,
                                       SEED_MANUFACTURING_LIMITS, capability_seed_pairs)
from mech.objects.manufacturing._shared import LIMIT_GROUPS, OPERATION_KINDS

PASS = '\033[92mPASS\033[0m'
FAIL = '\033[91mFAIL\033[0m'
_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print(f'{PASS if cond else FAIL}: {label}' + (f'  [{extra}]' if extra and not cond else ''))


def _row(cls, **kw):
    with contextlib.redirect_stdout(io.StringIO()):     # treeObject warns when built without a manager
        return cls(**kw)


def _cap(name, kind, process, tool_ref=''):
    return _row(ManufacturingCapability, name=name, label=name, operation_kind=kind, process=process, tool_ref=tool_ref,
                provenance_id='dma-3-selftest')


def _lim(cap, group, key, unit, basis, source='', material='', condition='', **v):
    name = '%s:%s:%s' % (cap, group, key) + ('@' + material if material else '') + ('#' + condition if condition else '')
    return _row(ManufacturingLimit, name=name, capability_ref=cap, group=group, key=key, unit=unit, basis=basis,
                source=source, material_scope=material, condition_scope=condition, provenance_id='dma-3-selftest', **v)


CITE = 'fixture datasheet, selftest only'
CAPS = [_cap('fx-printer', 'shape', 'fdm-print', 'voron.PrinterDefinition:fx'), _cap('fx-saw', 'shape', 'saw-cut'),
        _cap('fx-supplier', 'procure', 'procure-cut-to-length')]
LIMS = [_lim('fx-printer', 'dimension', 'build_x', 'mm', 'cited', CITE, value=120.0),
        _lim('fx-printer', 'scale', 'min_wall', 'mm', 'knob', value=0.8),
        _lim('fx-printer', 'material', 'nozzle_temp', 'degC', 'cited', CITE, material='pla', kind='range', low=190.0, high=220.0),
        _lim('fx-printer', 'scale', 'layer_height', 'mm', 'cited', CITE, value=0.2),
        _lim('fx-saw', 'dimension', 'max_length', 'mm', 'cited', CITE, value=600.0),
        _lim('fx-saw', 'tolerance', 'length', 'mm', 'measured', 'fixture measurement log', value=0.5),
        _lim('fx-supplier', 'lead-time', 'lead_time', 'day', 'cited', 'https://example.invalid/offer', value=5.0),
        _lim('fx-supplier', 'tolerance', 'cut_length', 'mm', 'cited', '', value=1.0),                    # cited, but no source
        _lim('fx-supplier', 'dimension', 'max_cut_length', 'mm', 'undetermined')]               # an unknown, not 0


def _mgr(caps=CAPS, lims=LIMS):
    tables = {n: {r['name']: types.SimpleNamespace(**r) for r in rows} for n, c, rows in capability_seed_pairs()
              if n in ('AnalysisDefinition', 'SolutionDefinition')}
    tables['ManufacturingCapability'] = {c.name: c for c in caps}
    tables['ManufacturingLimit'] = {l.name: l for l in lims}
    return types.SimpleNamespace(idList=[], objectTables=tables)


mgr = _mgr()


def cov(**params):
    return call_analysis(mgr, 'mech-capability-coverage', params)


print('== classes and vocabularies ==')
cap_fields = list(inspect.signature(ManufacturingCapability.__init__).parameters)[1:-1]
lim_fields = list(inspect.signature(ManufacturingLimit.__init__).parameters)[1:-1]
check('ManufacturingCapability: name first; label, operation_kind, process, tool_ref, notes; no access / owner field',
      cap_fields[0] == 'name' and {'label', 'operation_kind', 'process', 'tool_ref', 'notes'} <= set(cap_fields)
      and not [f for f in cap_fields if 'own' in f or 'access' in f], str(cap_fields))
check('ManufacturingLimit: capability_ref, group, key, value / text, unit, material / condition scope, basis, source',
      lim_fields[0] == 'name' and {'capability_ref', 'group', 'key', 'kind', 'value', 'low', 'high', 'text_value', 'unit',
                                   'material_scope', 'condition_scope', 'basis', 'source'} <= set(lim_fields), str(lim_fields))
check('operation kinds: the four routing kinds and procure, then the assembly-step kinds inspect, prepare, position '
      'and milestone (voron steel, merged 2026-12-18)',
      OPERATION_KINDS == ('shape', 'join', 'condition-change', 'promote', 'procure', 'inspect', 'prepare', 'position',
                          'milestone'), str(OPERATION_KINDS))
check('limit groups: material, dimension, scale, tolerance, lead-time, force-torque, rate',
      LIMIT_GROUPS == ('material', 'dimension', 'scale', 'tolerance', 'lead-time', 'force-torque', 'rate'))

print('== seeds: no machines in mech ==')
pairs = {n: rows for n, c, rows in capability_seed_pairs()}
check('no ManufacturingCapability or ManufacturingLimit seed rows',
      SEED_MANUFACTURING_CAPABILITIES == [] and SEED_MANUFACTURING_LIMITS == []
      and pairs['ManufacturingCapability'] == [] and pairs['ManufacturingLimit'] == [])
check('one analysis mech-capability-coverage, callable resolvable',
      [a['name'] for a in SEED_CAPABILITY_ANALYSES] == ['mech-capability-coverage']
      and resolve_callable(SEED_CAPABILITY_ANALYSES[0]['callable_ref']) is not None)
check('one solution mech-run-capability-coverage: DirectInvocation -> AnalysisCall -> ReturnValue',
      [s['name'] for s in SEED_CAPABILITY_SOLUTIONS] == ['mech-run-capability-coverage']
      and [s['stateClass'] for s in json.loads(SEED_CAPABILITY_SOLUTIONS[0]['definition'])['stateInstances']]
      == ['DirectInvocation', 'AnalysisCall', 'ReturnValue'])
manifest = json.loads((Path(__file__).parent / 'polari-app.json').read_text())
check('manifest lists both classes, the basis, the seed, the custom file and this selftest',
      {'ManufacturingCapability', 'ManufacturingLimit'} <= set(manifest['classes'])
      and 'mech_capability_basis' in manifest['files']['basis'] and 'mech_capability_seed' in manifest['files']['seed']
      and 'custom/capability_coverage' in manifest['files']['custom'] and 'mech_capability_selftest' in manifest['selftests'])

print('== one cited, one uncited ==')
p = cov(capability='fx-printer', requested='dimension:build_x,scale:min_wall')
check('fx-printer (build_x cited, min_wall knob without source) grades provisional',
      p['ok'] and p['status'] == 'provisional', str(p.get('status')))
check('the uncited limit is listed by key: [min_wall], with why',
      [u['key'] for u in p['uncited']] == ['min_wall'] and 'basis knob' in p['uncited'][0]['why']
      and 'no source' in p['uncited'][0]['why'], str(p['uncited']))
check('limits come back grouped: dimension [build_x], scale [layer_height, min_wall], material [nozzle_temp]',
      sorted(l['key'] for l in p['limits']['dimension']) == ['build_x']
      and sorted(l['key'] for l in p['limits']['scale']) == ['layer_height', 'min_wall']
      and [l['key'] for l in p['limits']['material']] == ['nozzle_temp'], str({k: len(v) for k, v in p['limits'].items()}))
check('no request = every limit row used: still provisional, uncited [min_wall]',
      cov(capability='fx-printer')['status'] == 'provisional'
      and [u['key'] for u in cov(capability='fx-printer')['uncited']] == ['min_wall'])
v1 = cov(capability='fx-printer', requested='dimension:build_x')
check('only the cited build_x used -> valid, value 120.0 mm', v1['status'] == 'valid' and v1['used'][0]['value'] == 120.0
      and v1['used'][0]['unit'] == 'mm', str(v1.get('status')))

print('== a missing limit is a named gap, never 0 ==')
m = cov(capability='fx-printer', requested=['dimension:build_x', 'scale:min_wall', 'tolerance:hole_diameter'])
check('asking for tolerance:hole_diameter (no row) grades invalid', m['status'] == 'invalid', str(m.get('status')))
check('the gap is named by key with a message', [x['key'] for x in m['missing']] == ['hole_diameter']
      and m['missing'][0]['group'] == 'tolerance' and 'hole_diameter' in m['missing'][0]['message'], str(m['missing']))
check('the gap carries no value (no 0, no default) and is not among the used limits',
      'value' not in m['missing'][0] and all(u['key'] != 'hole_diameter' for u in m['used']))
check('the uncited min_wall is still listed alongside the gap', [u['key'] for u in m['uncited']] == ['min_wall'])
check('JSON-list form of the request gives the same answer',
      cov(capability='fx-printer', requested=json.dumps(['tolerance:hole_diameter']))['missing'][0]['key'] == 'hole_diameter')

print('== all cited ==')
s = cov(capability='fx-saw')
check('fx-saw (max_length cited, length tolerance measured, both sourced) grades valid',
      s['ok'] and s['status'] == 'valid' and s['uncited'] == [] and s['missing'] == [] and s['limit_count'] == 2,
      str(s.get('status')))

print('== scope ==')
pla = cov(capability='fx-printer', requested='material:nozzle_temp@pla')
check('nozzle_temp@pla answered by the pla row: range [190, 220] degC, valid',
      pla['status'] == 'valid' and pla['used'][0]['value'] == [190.0, 220.0], str(pla.get('used')))
petg = cov(capability='fx-printer', requested='material:nozzle_temp', material='petg')
check('nozzle_temp for petg (only a pla row exists) is a gap naming petg',
      petg['status'] == 'invalid' and petg['missing'][0]['material'] == 'petg' and 'petg' in petg['missing'][0]['message'])
lh = cov(capability='fx-printer', requested='scale:layer_height@petg#printed-Z')
check('an unscoped layer_height answers any material / condition', lh['status'] == 'valid', str(lh.get('missing')))

print('== procure, unsourced and undetermined ==')
sup = cov(capability='fx-supplier', requested='lead-time:lead_time')
check('procure capability with a cited lead time: valid, no warnings', sup['status'] == 'valid' and sup['warnings'] == []
      and sup['operation_kind'] == 'procure' and sup['used'][0]['value'] == 5.0)
allsup = cov(capability='fx-supplier')
why = {u['key']: u['why'] for u in allsup['uncited']}
check("basis 'cited' with an empty source counts as uncited ('no source')", why.get('cut_length') == 'no source', str(why))
und = next(l for l in allsup['limits']['dimension'] if l['key'] == 'max_cut_length')
check('an undetermined limit reports value None (not 0.0) and is uncited',
      und['value'] is None and 'basis undetermined' in why.get('max_cut_length', ''), str(und))
check('fx-supplier as a whole grades provisional', allsup['status'] == 'provisional')

print('== refusals ==')
unk = cov(capability='fx-printr')
check('unknown capability refuses by name with a suggestion', unk['ok'] is False and 'fx-printer' in unk['suggestion'])
empty = call_analysis(_mgr(caps=[], lims=[]), 'mech-capability-coverage', {'capability': 'fx-printer'})
check('no capability rows loaded: refuses naming the knob, not a default answer',
      empty['ok'] is False and empty['status'] == 'refused' and empty['knob'] == 'ManufacturingCapability rows')
bad = _mgr(caps=[_cap('fx-odd', 'weld', 'tig')], lims=[_lim('fx-odd', 'colour', 'hue', '', 'cited', CITE, value=1.0)])
odd = call_analysis(bad, 'mech-capability-coverage', {'capability': 'fx-odd'})
check('an unknown operation kind and group are reported as warnings', len(odd['warnings']) == 2, str(odd['warnings']))

print('== as a no-code solution (the real engine) ==')
trace = gb.execute(json.loads(SEED_CAPABILITY_SOLUTIONS[0]['definition']), manager=mgr,
                   params={'capability': 'fx-printer', 'requested': 'dimension:build_x,scale:min_wall'})
ret = getattr(trace, 'final_return_value', None)
check('mech-run-capability-coverage via SolutionExecutionEngine grades fx-printer provisional',
      isinstance(ret, dict) and ret.get('status') == 'provisional', str(ret)[:160])

print('== independence (R-17) ==')
check('voron and shopprofiles were never imported', not any(k.split('.')[0] in ('voron', 'shopprofiles') for k in sys.modules))

n = sum(_results)
print(f'\n{n}/{len(_results)} checks passed')
