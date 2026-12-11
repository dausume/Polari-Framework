"""
@module materialsScience.selftest_material_routes

Parity between the row-based localizable-material routes (material_routes, rows) and Codex's file-based original
(localizable_routes, materialsScience/data/localizable_materials.json). The old module may be retired only when this
passes (keep-old-code rule). Abundance is the one intended difference: it now comes from the scorecard's
ElementAvailabilityMetric rows (CRC 97th ed.), compared against the catalogue's jlab percentages within 1 %.
Run: PYTHONPATH=.:modules python3 -m materialsScience.selftest_material_routes
"""
import json
import sys
from types import SimpleNamespace

from materialsScience import localizable_routes as old
from materialsScience import material_routes as new
from materialsScience.element_availability_seed import SEED_ELEMENT_METRICS, SEED_LOCALIZABILITY_WEIGHTS
from materialsScience.element_sourcing_seed import SEED_ELEMENT_TIERS
from materialsScience.material_families_seed import SEED_FAMILY_MATERIALS
from materialsScience.material_routes_seed import SEED_LOCALIZABLE_CANDIDATES, SEED_MATERIAL_ROUTES

_results = []


def check(label, cond, detail=''):
    _results.append(bool(cond))
    print(('\033[92mPASS\033[0m' if cond else '\033[91mFAIL\033[0m') + ': ' + label + (('  [%s]' % (detail,)) if not cond else ''))


tables = {cls: {r['name']: SimpleNamespace(**r) for r in rows} for cls, rows in (
    ('LocalizableMaterialCandidate', SEED_LOCALIZABLE_CANDIDATES), ('MaterialRoute', SEED_MATERIAL_ROUTES),
    ('ElementAvailabilityMetric', SEED_ELEMENT_METRICS), ('LocalizabilityWeights', SEED_LOCALIZABILITY_WEIGHTS),
    ('ElementSourcingTier', SEED_ELEMENT_TIERS))}
mgr = SimpleNamespace(objectTables=tables)
cat = old.catalog()

print('== rows vs the catalogue file ==')
check('every catalogue candidate and route is a row (8 / 24), names = the old ids',
      sorted(c['id'] for c in cat['candidates']) == sorted(tables['LocalizableMaterialCandidate'])
      and sorted(r['id'] for c in cat['candidates'] for r in old.route_rows(c)) == sorted(tables['MaterialRoute']))
fams = {r['name'] for r in SEED_FAMILY_MATERIALS}
check('every family_ref names a seeded family row, or is blank with a note',
      all((c['family_ref'] in fams) or (not c['family_ref'] and c['notes']) for c in SEED_LOCALIZABLE_CANDIDATES),
      [c['name'] for c in SEED_LOCALIZABLE_CANDIDATES if c['family_ref'] and c['family_ref'] not in fams])
check('route origins are the D-orl-2 three', {r['origin'] for r in SEED_MATERIAL_ROUTES} <= set(new.ORIGINS))

print('\n== browse parity ==')
o0, n0 = old.browse(None), new.browse(mgr)
check('candidate list matches (old keys)', sorted(o0['candidates'], key=lambda x: x['id'])
      == sorted([{k: v for k, v in c.items() if k != 'family'} for c in n0['candidates']], key=lambda x: x['id']))
bad, abund, filled = [], [], []
for c in cat['candidates']:
    o, n = old.browse(None, candidate=c['id']), new.browse(mgr, candidate=c['id'])
    for key in ('routes', 'gates', 'tests', 'tools', 'technology'):
        if o[key] != n[key]:
            bad.append((c['id'], key))
    for oa, na in zip(o['abundance'], n['abundance']):
        if oa['mass_percent'] is None:                  # the catalogue left it unsourced: the rows must now cite it
            filled.append(oa['element'])
            if na['mass_percent'] is None:
                abund.append((c['id'], oa['element'], 'still unsourced'))
        elif oa['element'] != na['element'] or na['mass_percent'] is None \
                or abs(oa['mass_percent'] - na['mass_percent']) > 0.01 * oa['mass_percent']:
            abund.append((c['id'], oa['element'], oa['mass_percent'], na['mass_percent']))
check('per candidate: routes, gates, tests, tools and tech closure identical', not bad, bad)
check('abundance from ElementAvailabilityMetric agrees with the catalogue within 1 %%, and cites the %d elements it left blank'
      % len(set(filled)), not abund, abund)
print('   filled from CRC rows: %s' % ', '.join(sorted(set(filled))))
check('abundance rows now carry the sourcing tier', all(a['tier'] for c in cat['candidates']
                                                         for a in new.browse(mgr, candidate=c['id'])['abundance']))
check('unknown candidate refused the same way', old.browse(None, candidate='nope') == new.browse(mgr, candidate='nope'))

print('\n== evaluate parity ==')
rid = 'aluminium-stock-and-conductor:recycled'
ev = {'feedstock_identity': {'status': 'pass', 'route_id': rid, 'source_ref': 's', 'condition_ref': 'c'},
      'process_control': {'status': 'pass', 'route_id': 'other', 'source_ref': 's', 'condition_ref': 'c'}}
costs = dict(feedstock=1, energy=2, water=0, reagents=0, tooling_amortization=1, labor=3, qa=1, waste_treatment=1,
             recovery_credit=1, accepted_parts=4, currency='EUR', evidence_ref='x')
cases = [(rid, None, None), (rid, ev, None), (rid, ev, costs), (rid, ev, dict(costs, currency='EURO')),
         (rid, 'bad', None), ('nope', None, None)]
diff = [c[:1] for c in cases if old.evaluate(None, *c) != new.evaluate(mgr, *c)]
check('evaluate gives the identical verdicts, cost and refusals on 6 cases', not diff, diff)
r = new.evaluate(mgr, rid, ev, costs)
check('evidence for another route never counts (process_control stays unknown)',
      next(g for g in r['gates'] if g['gate'] == 'process_control')['status'] == 'unknown' and r['feasibility'] == 'unknown')

print('\n== read-only ==')
from moduleService.door_reads import reachable_writes                       # noqa: E402
from polariNoCode.analysis_calls import is_read_only                        # noqa: E402
check('browse and evaluate are declared read-only and reach no write',
      all(is_read_only(f) and not reachable_writes(f) for f in (new.browse, new.evaluate)),
      [(f.__name__, reachable_writes(f)) for f in (new.browse, new.evaluate)])

n = len(_results)
print('\n%d/%d checks passed' % (sum(_results), n))
sys.exit(0 if all(_results) else 1)
