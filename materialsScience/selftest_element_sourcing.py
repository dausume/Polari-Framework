"""
@module materialsScience.selftest_element_sourcing

D-orl-24 (Dustin 2026-12-10): the element sourcing tiers are seeded as ruled.
Run: PYTHONPATH=.:modules python3 -m materialsScience.selftest_element_sourcing
"""
import sys
from types import SimpleNamespace

from materialsScience.element_sourcing import ELEMENT_TIERS, tier
from materialsScience.element_sourcing_seed import SEED_ELEMENT_TIERS

_results = []


def check(label, cond, detail=''):
    _results.append(bool(cond))
    print(('\033[92mPASS\033[0m' if cond else '\033[91mFAIL\033[0m') + ': ' + label + (('  [%s]' % (detail,)) if not cond else ''))


by = {r['symbol']: r for r in SEED_ELEMENT_TIERS}
check('one row per element, known tier, ruled with a source and decision',
      len(by) == len(SEED_ELEMENT_TIERS) and all(r['tier'] in ELEMENT_TIERS and r['source'] and r['decision_ref'] and
                                                 r['ruling'] for r in SEED_ELEMENT_TIERS))
check('Mo is too rare to use', by['Mo']['tier'] == 'too-rare-to-use')
check('Li and Co are pseudo-abundant (recycling + commercial focus); Ga from D-orl-22 too',
      {s: by[s]['tier'] for s in ('Li', 'Co', 'Ga')} == dict.fromkeys(('Li', 'Co', 'Ga'), 'pseudo-abundant'))
check('Cu, Ni and Cr are localizable (refining complexity is not a reason to downgrade)',
      {s: by[s]['tier'] for s in ('Cu', 'Ni', 'Cr')} == dict.fromkeys(('Cu', 'Ni', 'Cr'), 'localizable'))
check('abundance notes cite the CRC 97th edition values', all('CRC Handbook 97th' in r['abundance_note'] for r in SEED_ELEMENT_TIERS))
from materialsScience.element_availability_seed import SEED_ELEMENT_METRICS, SEED_LOCALIZABILITY_WEIGHTS  # noqa: E402
ppm = {m['symbol']: m['value'] for m in SEED_ELEMENT_METRICS}
check('every ruling agrees with the 30 ppm cutoff (D-orl-25), except Mo ruled stricter',
      all((ppm[s] <= 30) == (by[s]['tier'] != 'localizable') for s in by))
mgr = SimpleNamespace(objectTables={'ElementSourcingTier': {r['name']: SimpleNamespace(**r) for r in SEED_ELEMENT_TIERS}})
check('tier() reads a ruled row; an unruled element with no abundance is None',
      tier(mgr, 'Cr')['how'] == 'ruled' and tier(mgr, 'Fe') is None)
mgr.objectTables['ElementAvailabilityMetric'] = {m['name']: SimpleNamespace(**m) for m in SEED_ELEMENT_METRICS}
mgr.objectTables['LocalizabilityWeights'] = {w['name']: SimpleNamespace(**w) for w in SEED_LOCALIZABILITY_WEIGHTS}
d = {s: tier(mgr, s) for s in ('Fe', 'Al', 'Mn', 'Y', 'Zn', 'Nb', 'Pb', 'Sn', 'W', 'Ag', 'Mo')}
want = {'Fe': 'abundant', 'Al': 'abundant', 'Mn': 'localizable', 'Y': 'localizable', 'Zn': 'localizable',
        'Nb': 'pseudo-abundant', 'Pb': 'pseudo-abundant', 'Sn': 'rare', 'W': 'rare', 'Ag': 'rare', 'Mo': 'too-rare-to-use'}
check('unruled tiers derive from the bands (>1000 abundant, >30 localizable, >=5 pseudo-abundant, <5 rare); Mo ruled',
      {s: d[s]['tier'] for s in d} == want and d['Fe']['how'] == 'derived' and d['Mo']['how'] == 'ruled',
      {s: d[s]['tier'] for s in d})
check('a derived tier is never too-rare-to-use (only a ruling)', tier(mgr, 'Au')['tier'] == 'rare')
print('\n%d/%d checks passed' % (sum(_results), len(_results)))
sys.exit(0 if all(_results) else 1)
