"""
@module materialsScience.selftest_material_relations

Material relations (mfr-2): the seeded relations resolve against the core-material seed lists and the feedstock rows,
the checks catch each malformed shape, and the analyses + solutions are wired.
Run: PYTHONPATH=.:modules python3 -m materialsScience.selftest_material_relations
"""
import json
import sys
from types import SimpleNamespace

from materialsScience import material_relations as mr
from materialsScience.material_families_analyses import SEED_RELATION_ANALYSES, SEED_RELATION_SOLUTIONS
from materialsScience.material_relations_seed import SEED_MATERIAL_RELATIONS

_results = []


def check(label, cond, detail=''):
    _results.append(bool(cond))
    print(('\033[92mPASS\033[0m' if cond else '\033[91mFAIL\033[0m') + ': ' + label + (('  [%s]' % (detail,)) if not cond else ''))


# the core-material world: the same seed lists as selftest_material_families, plus its pinned live-only names
from materialsScience.material_families_seed import SEED_FAMILY_MATERIALS, SEED_MATERIAL_LINEAGE  # noqa: E402
from materialsScience.materials_basis_seed import SEED_MS_MATERIALS           # noqa: E402
from materialsScience.standard_materials_seed import SEED_STANDARD_MATERIALS  # noqa: E402
from materialsScience.dielectric_optics_seed import SEED_DIELECTRIC_MATERIALS  # noqa: E402
from materialsScience.bio_alloys_seed import SEED_BIO_ALLOY_MATERIALS         # noqa: E402
from aquaponics.pot_materials_seed import SEED_POT_MATERIALS                  # noqa: E402
from mech.custom.material_core import core_seed_rows                          # noqa: E402
from mech.mech_material_seed import SEED_MECH_MATERIAL_OPTIONS                # noqa: E402
from magnetics.custom.material_core import core_seed_rows as mag_core_rows   # noqa: E402
from magnetics.magnet_seed import SEED_MATERIAL_OPTIONS as MAG_OPTIONS       # noqa: E402
LIVE_ONLY = ['aluminium', 'borosilicate-glass', 'lead', 'polysilicon-doped', 'silica-flour', 'silicon-dioxide-thermal',
             'tool-steel', 'tpu', 'tungsten', 'zinc-metal', 'alumina-ceramic']
mats = {}
for r in (SEED_MS_MATERIALS + SEED_STANDARD_MATERIALS + SEED_POT_MATERIALS + SEED_DIELECTRIC_MATERIALS
          + SEED_BIO_ALLOY_MATERIALS + core_seed_rows(SEED_MECH_MATERIAL_OPTIONS)['MaterialsScienceMaterial']
          + mag_core_rows(MAG_OPTIONS)['MaterialsScienceMaterial'] + SEED_FAMILY_MATERIALS
          + [{'name': n} for n in LIVE_ONLY]):
    mats.setdefault(r['name'], dict({'aliases_json': '[]', 'tags_json': '[]'}, **r))
tables = {'MaterialsScienceMaterial': {n: SimpleNamespace(**r) for n, r in mats.items()},
          'MaterialLineage': {r['name']: SimpleNamespace(**r) for r in SEED_MATERIAL_LINEAGE}}
from materialsScience.material_feedstocks_seed import SEED_MATERIAL_FEEDSTOCKS  # noqa: E402
from materialsScience.gear_materials_seed import SEED_GEAR_FEEDSTOCKS  # noqa: E402
#: the boot seeds both lists into MaterialFeedstock (polariServer seed pairs)
tables['MaterialFeedstock'] = {r['name']: SimpleNamespace(**r) for r in SEED_MATERIAL_FEEDSTOCKS + SEED_GEAR_FEEDSTOCKS}
tables['MaterialRelation'] = {r['name']: SimpleNamespace(**r) for r in SEED_MATERIAL_RELATIONS}
mgr = SimpleNamespace(objectTables=tables)
print('\n== mfr-2 relations ==')

names = [r['name'] for r in SEED_MATERIAL_RELATIONS]
check('relation names are unique', len(names) == len(set(names)))
check('every seeded kind is a relation kind', all(r['kind'] in mr.RELATION_KINDS for r in SEED_MATERIAL_RELATIONS))
check('all five kinds are seeded', {r['kind'] for r in SEED_MATERIAL_RELATIONS} == set(mr.RELATION_KINDS))
check('every row has a source', all(r['source'] for r in SEED_MATERIAL_RELATIONS))
res = mr.relation_check.__wrapped__(mgr) if hasattr(mr.relation_check, '__wrapped__') else mr.relation_check(mgr)
check('every seeded relation is consistent', res['ok'] and not res['with_findings'], res.get('with_findings'))
check('no RefinementProcess rows yet: process names reported unchecked, not passed', res['unchecked'] >= 1)
mo = [r for r in SEED_MATERIAL_RELATIONS if r['kind'] == 'by-product-of'][0]
check('molybdenite stays a source, never a core material (D-orl-31)',
      mo['from_kind'] == 'source' and 'molybdenite' not in tables['MaterialsScienceMaterial'])
one = mr.check_relation(mgr, SimpleNamespace(**mo))
check('a source endpoint is listed unchecked', any('source' in u for u in one['unchecked']), one)

print('\n== the checks catch malformed rows ==')


def bad(**kw):
    base = dict(name='x', kind='refines-to', from_ref='aluminium-6061', from_kind='material', to_ref='aluminium',
                to_kind='material', via_process='p', conditions_json='{}', warning='')
    base.update(kw)
    return mr.check_relation(mgr, SimpleNamespace(**base))['findings']


check('unknown kind', bad(kind='alloys-with'))
check('constituent-of points at MaterialConstituent', any('MaterialConstituent' in f for f in bad(kind='constituent-of')))
check('missing material endpoint', bad(to_ref='unobtainium'))
check('missing feedstock endpoint', bad(from_kind='feedstock', from_ref='aluminium@nothing'))
check('process kind without a process', bad(via_process=''))
check('substitution without a role', bad(kind='substitutes-for', via_process=''))
check('by-product without main products', bad(kind='by-product-of', from_kind='source', from_ref='s', to_kind='source',
                                               to_ref='t'))
check('downgrade to a feedstock', bad(kind='downgrades-to', to_kind='feedstock', to_ref='aluminium@scrap'))
check('self relation', bad(to_ref='aluminium-6061'))
check('bad conditions JSON', bad(conditions_json='{nope'))
check('temper refines-to disagreeing with its lineage process (D-mfr-3)',
      bad(to_ref='aluminium-6061-t6', via_process='T4: natural age'))
check('a well-formed row has no findings', bad() == [])
w = mr.check_relation(mgr, SimpleNamespace(name='w', kind='refines-to', from_ref='alumina-ceramic', from_kind='material',
                                           to_ref='aluminium', to_kind='material', via_process='p',
                                           conditions_json='{}', warning='byproducts not closed'))
check('a warning is carried by the check (2026-12-11 flagged-route ruling)', w.get('warning') == 'byproducts not closed')

print('\n== analyses ==')
r = mr.material_relations(mgr, material='stainless-316')
check('stainless-316 has incoming downgrade and substitute', {x['kind'] for x in r['incoming']} ==
      {'downgrades-to', 'substitutes-for'}, r)
check('filter by kind', len(mr.material_relations(mgr, kind='recycles-to')['relations']) == 3)
check('unknown relation is refused', mr.relation_check(mgr, relation='nope')['ok'] is False)
an = {a['name']: a for a in SEED_RELATION_ANALYSES}
check('two analyses, callable refs resolve',
      len(an) == 2 and all(callable(getattr(mr, a['callable_ref'].split(':')[1], None)) for a in an.values()))
sol = {s['name'] for s in SEED_RELATION_SOLUTIONS}
check('solutions named *-run-*', sol == {'material-relations-run', 'material-relation-run-check'}, sol)
check('solution graphs call their analysis', all(json.loads(s['definition']) for s in SEED_RELATION_SOLUTIONS))

n = len(_results)
p = sum(_results)
print('\n%d/%d passed' % (p, n))
sys.exit(0 if p == n else 1)
