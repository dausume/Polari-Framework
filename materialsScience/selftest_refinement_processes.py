"""
@module materialsScience.selftest_refinement_processes

Refinement physics -> process -> implementation (mfr-4): the silicon port has parity with sifet (same numbers, same
impurity-model output through sifet's own apply_step), every row is consistent, byproduct closure (D-mfr-9) is graded
honestly, and isle's open-machine links resolve against the openmachines rows when that module is on disk.
Run: PYTHONPATH=.:modules python3 -m materialsScience.selftest_refinement_processes
"""
import json
import sys
from types import SimpleNamespace

from materialsScience import refinement_processes as rp
from materialsScience import material_relations as mr
from materialsScience.refinement_processes_seed import (ALX_WARNING, HALL, REMELT_AL, SIFET_PHYSICS,
                                                        refinement_seed_rows)
from materialsScience.material_families_analyses import SEED_REFINEMENT_ANALYSES, SEED_REFINEMENT_SOLUTIONS
from materialsScience.material_relations_seed import SEED_MATERIAL_RELATIONS

_results = []


def check(label, cond, detail=''):
    _results.append(bool(cond))
    print(('\033[92mPASS\033[0m' if cond else '\033[91mFAIL\033[0m') + ': ' + label + (('  [%s]' % (detail,)) if not cond else ''))


NS = lambda rows: {r['name']: SimpleNamespace(**r) for r in rows}  # noqa: E731
physics, processes, impls = refinement_seed_rows()
# the shared core-material world (selftest_world: the boot's seed lists) + the refinement and relation rows
from materialsScience.selftest_world import tables as _world  # noqa: E402
tables = _world(relations=True)
if 'carbon-nanotube' not in tables['MaterialsScienceMaterial']:     # held live (nanocarbon module), pinned here
    tables['MaterialsScienceMaterial']['carbon-nanotube'] = SimpleNamespace(name='carbon-nanotube', aliases_json='[]',
                                                                             tags_json='[]')
tables.update({'RefinementPhysics': NS(physics), 'RefinementProcess': NS(processes),
               'RefinementImplementation': NS(impls)})
try:
    from openmachines.openmachines_seed import SEED_OPEN_CAPABILITIES
    tables['ManufacturingCapability'] = NS(SEED_OPEN_CAPABILITIES)
    have_om = True
except Exception:                                       # noqa: BLE001 - openmachines lives on dev-holiday
    have_om = False
mgr = SimpleNamespace(objectTables=tables)

print('== seed shape ==')
for label, rows in (('physics', physics), ('process', processes), ('implementation', impls)):
    names = [r['name'] for r in rows]
    check('%s names unique' % label, len(names) == len(set(names)), [n for n in names if names.count(n) > 1])
check('biomining is one abstract physics row (D-mfr-8)',
      [r['abstract'] for r in physics if r['name'] == 'biomining'] == [True])

print('\n== silicon port: parity with sifet ==')
from sifet.objects.si_refinement._shared import (SEED_REFINEMENT_STEPS, DEFAULT_MG_FEED_PPM,  # noqa: E402
                                                 REFINEMENT_KNOBS, apply_step)
ported = {r['ported_from'].rsplit(':', 1)[1]: r for r in processes if r['ported_from']}
check('every sifet step is ported', set(ported) == {s['name'] for s in SEED_REFINEMENT_STEPS}, set(ported))
check('every sifet step maps to a physics row', set(SIFET_PHYSICS.values()) <= {r['name'] for r in physics})
FIELDS = ('chemistry', 'temperature_c', 'pressure_pa', 'energy_kwh_per_kg', 'energy_range_json', 'model_kind',
          'model_params_json', 'citations', 'confidence', 'openness')
diff = [(s['name'], f) for s in SEED_REFINEMENT_STEPS for f in FIELDS if ported[s['name']][f] != s[f]]
check('ported numbers, models and citations equal sifet\'s', not diff, diff)
check('grades carried', all(ported[s['name']]['grade_in'] == s['purity_in_grade'] and
                            ported[s['name']]['grade_out'] == s['purity_out_grade'] for s in SEED_REFINEMENT_STEPS))
knobs = {k: (v.get('default') if isinstance(v, dict) else v) for k, v in REFINEMENT_KNOBS.items()}
mism = []
for s in SEED_REFINEMENT_STEPS:
    a = apply_step(SimpleNamespace(**s), dict(DEFAULT_MG_FEED_PPM), knobs)['ppm_out']
    b = apply_step(SimpleNamespace(**ported[s['name']]), dict(DEFAULT_MG_FEED_PPM), knobs)['ppm_out']
    if a != b:
        mism.append(s['name'])
check('sifet\'s apply_step gives the same impurity output for every ported process', not mism, mism)
check('ported by-products read undeclared closure (sifet never held it), never closed',
      all(rp.closure(SimpleNamespace(**ported[n]))[0] in ('undeclared', 'no-by-products') for n in ported))

print('\n== checks ==')
res = rp.refinement_check(mgr)
check('no findings on any process or implementation', not res['with_findings'], res['with_findings'])
check('Hall-Heroult fails closure and is kept only with the warning (D-mfr-9, D-ose-3)',
      HALL in res['closure'].get('fails-accepted-with-warning', []), res['closure'])
hall = rp.refinement_check(mgr, process=HALL)
check('the OSE extractor implementation carries the same warning',
      any(i.get('warning') == ALX_WARNING for i in hall['implementations']))
check('the CO off-gas of carbothermic alumina is closed by feeding CNT growth',
      rp.closure(tables['RefinementProcess']['carbothermic-reduction:alumina->aluminium'])[0] == 'closed')
check('remelt dross is undeclared (not invented)', rp.closure(tables['RefinementProcess'][REMELT_AL])[0] == 'undeclared')
no_warn = SimpleNamespace(**dict(vars(tables['RefinementProcess'][HALL]), warning=''))
check('without its warning a failing process is a finding',
      any('closure fails' in f for f in rp.check_process(mgr, no_warn)['findings']))
bad = SimpleNamespace(**dict(vars(tables['RefinementProcess'][REMELT_AL]), physics_ref='alchemy', inputs_json='[]',
                              outputs_json='[]', maturity='someday'))
f = rp.check_process(mgr, bad)['findings']
check('bad physics, no feed, no product, bad maturity are all findings', len(f) == 4, f)
bi = SimpleNamespace(name='x', process_ref='nope', machine_kind='magic', machine_ref='', warning='')
check('implementation with a missing process and unknown kind', len(rp.check_implementation(mgr, bi)['findings']) == 2)
if have_om:
    om = [i for i in impls if i['machine_kind'] == 'manufacturing-capability']
    check('isle\'s three OSE machines resolve as ManufacturingCapability rows',
          len(om) == 3 and all(not rp.check_implementation(mgr, SimpleNamespace(**i))['findings'] for i in om))
else:
    print('(openmachines not on disk here: the OSE links are reported unchecked, which the check above allows)')
    check('without openmachines the OSE links are unchecked, not passed',
          all(rp.check_implementation(mgr, SimpleNamespace(**i))['unchecked']
              for i in impls if i['machine_kind'] == 'manufacturing-capability'))

print('\n== relations now name processes (mfr-2 x mfr-4) ==')
rc = mr.relation_check(mgr)
procs = set(tables['RefinementProcess'])
named = [r for r in SEED_MATERIAL_RELATIONS if r['via_process'] in procs]
check('three relations name a RefinementProcess row', len(named) == 3, [r['name'] for r in named])

print('\n== analyses ==')
fam = rp.refinement_family(mgr, material='aluminium')
check('aluminium: carbothermic and electrolysis families',
      {f['physics'] for f in fam['families']} == {'carbothermic-reduction', 'molten-salt-electrolysis'},
      [f['physics'] for f in fam['families']])
check('aluminium-cast-alloy: the remelt family',
      [f['physics'] for f in rp.refinement_family(mgr, material='aluminium-cast-alloy')['families']] == ['remelting'])
check('unknown physics refused', rp.refinement_family(mgr, physics='alchemy')['ok'] is False)
check('unknown process refused', rp.refinement_check(mgr, process='nope')['ok'] is False)
check('two analyses + run solutions', len(SEED_REFINEMENT_ANALYSES) == 2 and
      {s['name'] for s in SEED_REFINEMENT_SOLUTIONS} == {'refinement-run-family', 'refinement-run-check'})
from polariNoCode.analysis_calls import is_read_only  # noqa: E402
check('analyses are read-only', is_read_only(rp.refinement_family) and is_read_only(rp.refinement_check))

print('\n%d/%d passed' % (sum(_results), len(_results)))
sys.exit(0 if all(_results) else 1)
