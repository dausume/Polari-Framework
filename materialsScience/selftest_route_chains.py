"""
@module materialsScience.selftest_route_chains

mfr-5: the 24 MaterialRoute outlines as step chains. Every refine step names a real RefinementProcess, every chain
links, final products sit under the candidate family, the roll-up keeps unknowns unknown, warnings ride along, and
each malformed chain shape is caught.
Run: PYTHONPATH=.:modules python3 -m materialsScience.selftest_route_chains
"""
import json
import sys
from types import SimpleNamespace

from materialsScience import refinement_processes as rp
from materialsScience import route_chains as rc
from materialsScience import route_chains_seed as rcs
from materialsScience.material_families_analyses import SEED_ROUTE_CHAIN_ANALYSES, SEED_ROUTE_CHAIN_SOLUTIONS
from materialsScience.material_routes_seed import SEED_MATERIAL_ROUTES, material_routes_seed_pairs
from materialsScience.refinement_processes_seed import ALX_WARNING, CARBO_AL, HALL, SEED_ROUTE_PROCESSES, sifet_processes
from polariNoCode.analysis_calls import is_read_only
from materialsScience.selftest_world import manager

_results = []


def check(label, cond, detail=''):
    _results.append(bool(cond))
    print(('\033[92mPASS\033[0m' if cond else '\033[91mFAIL\033[0m') + ': ' + label
          + (('  [%s]' % (detail,)) if not cond else ''))


mgr = manager(refinement=True, routes=True)
run = lambda f, **kw: (f.__wrapped__ if hasattr(f, '__wrapped__') else f)(mgr, **kw)  # noqa: E731

print('\n== seed rows ==')
names = {r['name'] for r in SEED_MATERIAL_ROUTES}
check('24 routes, every one chained', len(SEED_MATERIAL_ROUTES) == 24
      and all(json.loads(r['steps_json']) for r in SEED_MATERIAL_ROUTES))
check('every ROUTE_STEPS key is a seeded route (no orphan chains)', set(rcs.ROUTE_STEPS) == names,
      set(rcs.ROUTE_STEPS) ^ names)
pairs = {c: rows for c, _cls, rows in material_routes_seed_pairs()}
check('steps_json converges on instances seeded before mfr-5',
      all(r.get('_converge') == ('steps_json',) for r in pairs['MaterialRoute']))
check('the seed list itself carries no _converge marker', not any('_converge' in r for r in SEED_MATERIAL_ROUTES))
phys, procs = rcs.route_chain_rows()
check('new process names unique and not clashing with mfr-4',
      len({p['name'] for p in procs}) == len(procs)
      and not ({p['name'] for p in procs} & {p['name'] for p in SEED_ROUTE_PROCESSES + sifet_processes()[0]}))
check('every new process is concept and uncited (plan §2.1)',
      all(p['maturity'] == 'concept' and p['source'].startswith('to cite') for p in procs))
check('no figure entered without a source (temperature / energy 0 = unknown)',
      all(p['temperature_c'] == 0 and p['energy_kwh_per_kg'] == 0 for p in procs))
res = [rp.check_process(mgr, SimpleNamespace(**p)) for p in procs]
check('every new process passes the mfr-4 process check', not [r for r in res if r['findings']],
      [r for r in res if r['findings']])
check('every new physics row is generic (no material named in its name)', all(':' not in p['name'] for p in phys))

print('\n== the chains ==')
allr = run(rc.route_chain)
check('route_chain over all 24 routes has no findings', allr['ok'] and allr['routes'] == 24
      and not allr['with_findings'], allr['with_findings'])
status = {s['route']: s['status'] for s in allr['summary']}
check('buy / reuse-only routes say no-refinement', status['copper-reference-and-recycling:commercial-feedstock']
      == 'no-refinement' and status['electrical-steel-laminations:recycled'] == 'no-refinement')
al = run(rc.route_chain, route='aluminium-stock-and-conductor:raw')
check('aluminium raw: alumina links the Bayer step to carbothermic reduction',
      any(l['process'] == CARBO_AL and 'alumina-ceramic' in l['via'] for l in al['links']), al['links'])
check('aluminium raw: the Hall-Heroult alternative carries the D-ose-3 warning',
      any(w.get('process') == HALL and w.get('alternative_of') == CARBO_AL and w['warning'] == ALX_WARNING
          for w in al.get('warnings', [])), al.get('warnings'))
check('aluminium raw: energy stays unknown, never zero (carbothermic is uncited)',
      str(al['rollup']['energy_kwh_per_kg']).startswith('unknown'), al['rollup']['energy_kwh_per_kg'])
check('aluminium raw: red mud keeps closure undeclared (D-mfr-9), not closed',
      al['rollup']['closure'] == 'undeclared'
      and any('red mud' in b['output'] and b['verdict'] == 'undeclared' for b in al['rollup']['byproducts']))
check('aluminium raw: the CO off-gas is closed by the CNT pairing (D-orl-27)',
      any(b['output'] == 'CO off-gas' and b['verdict'] == 'closed' for b in al['rollup']['byproducts']))
check('aluminium raw: final product is aluminium, under aluminium-metal', al['final_products'] == ['aluminium']
      and not al['findings'])
es = run(rc.route_chain, route='electrical-steel-laminations:raw')
check('electrical steel raw: the silicon branch (mfr-4 quartz -> MG-Si) feeds the alloy step',
      any(l['process'] == 'carbothermic-reduction:quartz->mg-si' for l in es['links'])
      and any('free text' in u for u in es['unchecked']), es)
check('electrical steel raw: a mfr-4 cited figure (MG-Si 1900 C) shows as known, the rest as unknown',
      isinstance(es['rollup']['max_temperature_c'], dict) and es['rollup']['max_temperature_c']['known_max'] == 1900.0)
fe = run(rc.route_chain, route='low-carbon-iron-steel:recycled')
check('steel recycled: remelt is optional and still checked', fe['status'] == 'chained'
      and fe['rollup']['tools'][0]['optional'] and fe['final_products'] == [])
fer = run(rc.route_chain, route='soft-ferrite-ceramic:commercial-feedstock')
check('ferrite commercial: the bought powder (feedstock) feeds the sinter step',
      any('mnzn-ferrite' in l['via'] for l in fer['links']), fer['links'])
check('ferrite raw: final mnzn-ferrite sits under ferrite-family',
      not run(rc.route_chain, route='soft-ferrite-ceramic:raw')['findings'])
cer = run(rc.route_chain, route='aluminosilicate-ceramic:raw')
check('ceramic: a candidate without a family is listed unchecked, not passed',
      any('no family_ref' in u for u in cer['unchecked']))
check('implementations are listed per process (remelt -> OSE induction furnace)',
      any(i['machine'] == 'ose-induction-furnace'
          for t in run(rc.route_chain, route='aluminium-stock-and-conductor:recycled')['rollup']['tools']
          for i in t['implementations']))
check('unknown route refused', not run(rc.route_chain, route='nope')['ok'])
check('candidate filter', run(rc.route_chain, candidate='copper-reference-and-recycling')['routes'] == 3)

print('\n== malformed chains are caught ==')


def bad(steps, candidate='low-carbon-iron-steel'):
    r = SimpleNamespace(name='x', candidate_ref=candidate, origin='raw', steps_json=json.dumps(steps))
    return rc.check_route(mgr, r)


S = rcs._s
check('bad stage', bad([S('smelt', 'x')])['findings'])
check('refine step without a process', bad([S('refine', 'x')])['findings'])
check('process that is not a row', bad([S('refine', 'x', 'nope:a->b')])['findings'])
check('alternative that is not a row', bad([S('refine', 'x', rcs.FE_RED, alternatives=['nope'])])['findings'])
check('a fabricate step naming a process', bad([{'stage': 'fabricate', 'text': 'x', 'process': rcs.FE_RED}])['findings'])
check('bought feedstock that is not a row', bad([S('buy', 'x', feedstock='unobtainium@bar')])['findings'])
brk = bad([S('refine', 'a', rcs.FE_RED), S('refine', 'b', rcs.CU_EW)], candidate='copper-reference-and-recycling')
check('two unrelated processes are a chain break', any('chain break' in f for f in brk['findings']), brk)
fam = bad([S('refine', 'a', rcs.FE_RED), S('refine', 'b', rcs.FE_REFINE)], candidate='copper-reference-and-recycling')
check('a final product outside the candidate family is a finding',
      any('not under the candidate family' in f for f in fam['findings']), fam)
check('an empty chain says not-yet-chained', bad([])['status'] == 'not-yet-chained')
check('steps_json that is not a list is a finding',
      rc.check_route(mgr, SimpleNamespace(name='x', candidate_ref='', origin='', steps_json='{}'))['findings'])

print('\n== analyses ==')
check('one analysis, callable ref resolves', len(SEED_ROUTE_CHAIN_ANALYSES) == 1
      and SEED_ROUTE_CHAIN_ANALYSES[0]['callable_ref'] == 'materialsScience.route_chains:route_chain')
check('solution named *-run-*', [s['name'] for s in SEED_ROUTE_CHAIN_SOLUTIONS] == ['material-route-run-chain'])
check('solution graph calls its analysis', 'material-route-chain' in SEED_ROUTE_CHAIN_SOLUTIONS[0]['definition'])
check('the analysis is read-only (lease-free)', is_read_only(rc.route_chain))

p, n = sum(_results), len(_results)
print('\n%d/%d passed' % (p, n))
sys.exit(0 if p == n else 1)
