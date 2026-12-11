"""
@module materialsScience.selftest_localizability_scorecard

The material localizability scorecard (D-orl-5 shape, D-orl-24 tiers, D-orl-25 cutoff) over the real core material seed.
Run: PYTHONPATH=.:modules python3 -m materialsScience.selftest_localizability_scorecard
"""
import json
import sys
from types import SimpleNamespace

from materialsScience import localizability_scorecard as lc
from materialsScience.element_availability_seed import SEED_ELEMENT_METRICS, SEED_LOCALIZABILITY_WEIGHTS
from materialsScience.element_sourcing_seed import SEED_ELEMENT_TIERS
from materialsScience.localizability_scorecard_seed import SEED_SCORECARD_ANALYSES, SEED_SCORECARD_SOLUTIONS

_results = []


def check(label, cond, detail=''):
    _results.append(bool(cond))
    print(('\033[92mPASS\033[0m' if cond else '\033[91mFAIL\033[0m') + ': ' + label + (('  [%s]' % (detail,)) if not cond else ''))


from mech.custom.material_core import core_seed_rows                     # noqa: E402
from mech.mech_material_seed import SEED_MECH_MATERIAL_OPTIONS           # noqa: E402

core = core_seed_rows(SEED_MECH_MATERIAL_OPTIONS)
core['MaterialsScienceMaterial'] += [dict(name='alumina-ceramic', aliases_json='[]', tags_json='["ceramic"]', category='structural')]
tables = {cls: {r['name']: SimpleNamespace(**r) for r in rows} for cls, rows in core.items()}
for cls, rows in (('ElementAvailabilityMetric', SEED_ELEMENT_METRICS), ('LocalizabilityWeights', SEED_LOCALIZABILITY_WEIGHTS),
                  ('ElementSourcingTier', SEED_ELEMENT_TIERS)):
    tables[cls] = {r['name']: SimpleNamespace(**r) for r in rows}
mgr = SimpleNamespace(objectTables=tables)

print('== element cards ==')
p = json.loads(SEED_LOCALIZABILITY_WEIGHTS[0]['params_json'])
check('abundance score: floor -> 0, the 30 ppm cutoff -> 0.5, saturation -> 1, monotone',
      lc.abundance_score(1, p) == 0 and abs(lc.abundance_score(30, p) - 0.5) < 1e-9 and lc.abundance_score(1e5, p) == 1
      and lc.abundance_score(20, p) < lc.abundance_score(84, p) < lc.abundance_score(56300, p))
cr = lc.element_card(mgr, 'Cr')
check('Cr card: 102 ppm cited (CRC 97th, 2016), concentration missing, composite over abundance only, provisional',
      cr['terms']['crustal-abundance']['value'] == 102 and cr['terms']['crustal-abundance']['year'] == 2016
      and cr['missing'] == ['geographic-concentration'] and cr['composite'] == cr['terms']['crustal-abundance']['score']
      and cr['grade'] == 'provisional' and 'renormalised' in cr['composite_note'])
check('weights are shown with who set them (proposed, not ruled)', cr['weights']['crustal-abundance'][1] == 'proposed')
check('pseudo-abundant elements score below 0.5, localizable above',
      all(lc.element_card(mgr, s)['composite'] <= 0.5 for s in ('Li', 'Co', 'Ga', 'Nb'))
      and all(lc.element_card(mgr, s)['composite'] > 0.5 for s in ('Cu', 'Ni', 'Cr', 'Fe')))
mgr.objectTables['ElementAvailabilityMetric']['metric:Cr:geographic-concentration'] = SimpleNamespace(
    name='metric:Cr:geographic-concentration', symbol='Cr', kind='geographic-concentration', value=0.5, reservoir='test',
    edition='test', year=2025, source_url='')
cr2 = lc.element_card(mgr, 'Cr')
check('a concentrated supply (HHI 0.5) pulls the composite down; the card becomes valid',
      cr2['composite'] < cr['composite'] and cr2['grade'] == 'valid')
del mgr.objectTables['ElementAvailabilityMetric']['metric:Cr:geographic-concentration']

print('\n== material cards ==')
c316 = lc.material_scorecard(mgr, 'stainless-316')
check('316: Mo required (2-3 %): not localizable anywhere (score 0), still usable (availability scored, commercial/recycled/local)',
      c316['terms']['element-policy']['gate'] == 'not-anywhere' and c316['score'] == 0 and 'Mo' in c316['weakest_link']
      and c316['availability_score'] > 0 and 'commercial' in c316['terms']['element-policy']['usable_via'])
c440 = lc.material_scorecard(mgr, 'stainless-440c')
check('440C: Mo optional (0-0.75 %): gate conditional, scored as the Mo-free heat (like 430: Cr weakest)',
      c440['terms']['element-policy']['gate'] == 'conditional' and 'heat' in c440['weakest_link']
      and c440['terms']['element-availability']['weakest_element'] == 'Cr'
      and c440['score'] == lc.material_scorecard(mgr, 'stainless-430')['score'])
c430 = lc.material_scorecard(mgr, 'stainless-430')
check('430 (Fe + Cr): passes; weakest element is Cr', c430['terms']['element-policy']['gate'] == 'passes'
      and c430['terms']['element-availability']['weakest_element'] == 'Cr')
a390 = lc.material_scorecard(mgr, 'aluminium-a390')
check('A390: weakest element is Cu (60 ppm)', a390['terms']['element-availability']['weakest_element'] == 'Cu')
feal = lc.material_scorecard(mgr, 'iron-aluminide')
check('iron-aluminide scores above every stainless (Fe + Al only)',
      feal['score'] > max(lc.material_scorecard(mgr, m)['score'] for m in ('stainless-420', 'stainless-430', 'stainless-440c', 'stainless-304')))
check('pending terms are named as not built, never scored', all(feal['terms'][t]['status'] == 'not-built' for t in lc.PENDING_TERMS)
      and feal['grade'] == 'provisional')
none = lc.material_scorecard(mgr, 'pla')
check('a material with no composition: element availability missing, grade invalid, no score',
      none['grade'] == 'invalid' and none['score'] is None)
check('unknown material refused', not lc.material_scorecard(mgr, 'unobtainium')['ok'])
sc = lc.scorecards(mgr, tag='gear-candidate')
order = [c['material'] for c in sc['cards']]
check('ranked: passing materials by score first, gated failures after, no-composition last',
      order[0] == 'iron-aluminide' and order.index('stainless-316') > order.index('stainless-430'), order)

print('\n== core-material rule (D-orl-31) ==')
from materialsScience.periodic_table_data import ELEMENTS  # noqa: E402
names = {e[1]: e[2].lower() for e in ELEMENTS}
banned = {names[t['symbol']] for t in SEED_ELEMENT_TIERS if t['tier'] == 'too-rare-to-use'} | \
         {t['symbol'].lower() for t in SEED_ELEMENT_TIERS if t['tier'] == 'too-rare-to-use'}
core_names = set()
for r in core['MaterialsScienceMaterial']:
    core_names |= {r['name'].lower()} | {a.lower() for a in json.loads(r.get('aliases_json', '[]') or '[]')}
check('no too-rare-to-use element is a core material in itself (e.g. no "molybdenum" row)',
      not (banned & core_names), sorted(banned & core_names))

print('\n== route terms from the route chains (mfr-6) ==')
from materialsScience.selftest_world import tables as _world  # noqa: E402
rt = _world(refinement=True, routes=True)
for cls in ('ElementAvailabilityMetric', 'LocalizabilityWeights', 'ElementSourcingTier'):
    rt[cls] = tables[cls]
rmgr = SimpleNamespace(objectTables=rt)
check('route-origins and tool-openness are no longer pending', not ({'route-origins', 'tool-openness'} & set(lc.PENDING_TERMS)))
cs = lc.material_scorecard(rmgr, 'carbon-steel')
ro = cs['terms']['route-origins']
check('carbon steel: raw and recycled routes direct, the bought bar only at family level',
      ro['status'] == 'held' and ro['origins_direct'] == ['raw', 'recycled'] and ro['origins_family'] == ['commercial-feedstock'],
      ro)
check('an intermediate is not a route: electrical steel\'s chain is not a carbon-steel route',
      'electrical-steel-laminations:raw' not in sum(ro['direct'].values(), []))
check('route terms are shown, never scored, and the score is unchanged by them',
      all(cs['terms'][t].get('scored') is False for t in ('route-origins', 'tool-openness', 'process-conditions'))
      and cs['score'] == lc.material_scorecard(SimpleNamespace(objectTables=dict(rt, MaterialRoute={})), 'carbon-steel')['score'])
al = lc.material_scorecard(rmgr, 'aluminium')['terms']
check('aluminium: tool-openness partial, the Bayer step has no implementation',
      al['tool-openness']['status'] == 'partial'
      and 'alkaline-digestion:bauxite->alumina' in al['tool-openness']['without_implementation'])
pc = al['process-conditions']['routes'][0]
check('aluminium raw: energy unknown (never zero), the Hall-Heroult warning carried, reagents listed',
      str(pc['energy_kwh_per_kg']).startswith('unknown') and pc['warnings'] and 'sodium hydroxide' in pc['reagents'], pc)
check('no route rows: the route terms read missing, not zero',
      lc.material_scorecard(mgr, 'carbon-steel')['terms']['route-origins']['status'] == 'missing')
check('a material only buy / reuse routes reach is family-only',
      lc.material_scorecard(rmgr, 'stainless-304')['terms']['route-origins']['status'] == 'family-only')
check('scorecards list the direct origins', any(c['material'] == 'carbon-steel' and c['route_origins'] == ['raw', 'recycled']
                                                for c in lc.scorecards(rmgr)['cards']))

print('\n== read-only ==')
from moduleService.door_reads import reachable_writes                   # noqa: E402
from polariNoCode.analysis_calls import is_read_only, read_only_solution  # noqa: E402
fns = [lc.element_card, lc.material_scorecard, lc.scorecards]
check('declared read_only, reach no write', all(is_read_only(f) and not reachable_writes(f) for f in fns))
am = SimpleNamespace(objectTables={'AnalysisDefinition': {a['name']: SimpleNamespace(**a) for a in SEED_SCORECARD_ANALYSES}})
check('solutions run lease-free', all(read_only_solution(am, json.loads(s['definition'])) for s in SEED_SCORECARD_SOLUTIONS))
print('\n%d/%d checks passed' % (sum(_results), len(_results)))
sys.exit(0 if all(_results) else 1)
