"""
@module materialsScience.selftest_gear_materials

orl-gear: the food-equipment gear shortlist (Dustin 2026-12-10). Checks that the feedstock and note rows are well formed
and name core materials that will exist, that every material on the list has a candidate note and a routes note, that the
unverified ratings never become property values, and that the food-contact warning on 420 is present.

Run: PYTHONPATH=.:modules python3 -m materialsScience.selftest_gear_materials
"""
import json
import sys

from materialsScience.gear_materials_seed import SEED_GEAR_FEEDSTOCKS, SEED_GEAR_NOTES
from materialsScience.material_feedstocks import feedstock_problems
from materialsScience.material_feedstocks_seed import SEED_MATERIAL_FEEDSTOCKS
from materialsScience.material_notes import note_problems
from materialsScience.material_notes_seed import SEED_MATERIAL_NOTES

_results = []


def check(label, cond, detail=''):
    _results.append(bool(cond))
    print(('\033[92mPASS\033[0m' if cond else '\033[91mFAIL\033[0m') + ': ' + label + (('  [%s]' % (detail,)) if not cond else ''))


from mech.custom.material_core import core_seed_rows                     # noqa: E402
from mech.custom.material_gears import gear_new_materials                # noqa: E402
from mech.mech_material_seed import SEED_MECH_MATERIAL_OPTIONS           # noqa: E402

core = core_seed_rows(SEED_MECH_MATERIAL_OPTIONS)
core_names = {m['name'] for m in core['MaterialsScienceMaterial']} | {'stainless-steel', 'carbon-steel', 'aluminium', 'silicon',
                                                                      'alumina-ceramic', 'pom'}
NEW = {'stainless-420', 'stainless-440c', 'stainless-430', 'stainless-316', 'iron-aluminide', 'aluminium-a390'}
check('the six new gear materials are core rows (via mech core seeding)', NEW <= {m['name'] for m in core['MaterialsScienceMaterial']})
check('core material names stay unique', len(core['MaterialsScienceMaterial']) == len({m['name'] for m in core['MaterialsScienceMaterial']}))
vals = [v for v in core['MaterialPropertyValue'] if v['material_name'] in NEW]
check('the gear materials hold only density and element windows (ratings are notes, not values)',
      vals and {v['property'] for v in vals} == {'density', 'massFraction'}, sorted({v['property'] for v in vals}))
dens = [v for v in vals if v['property'] == 'density']
check('every density except 316 is a prior to verify; 316 is cited', all(v['is_prior'] == (v['material_name'] != 'stainless-316') for v in dens))
check('element windows: cited ones are priors to verify; base elements are derived (balance / stoichiometry)',
      all(v['is_prior'] if v['basis'] == 'cited' else v['basis'] == 'derived' for v in vals if v['property'] == 'massFraction'))

bad = {f['name']: feedstock_problems(f, core_names) for f in SEED_GEAR_FEEDSTOCKS}
check('feedstocks well formed and name core materials', not any(bad.values()), {k: v for k, v in bad.items() if v})
names = [f['name'] for f in SEED_MATERIAL_FEEDSTOCKS + SEED_GEAR_FEEDSTOCKS]
check('feedstock names unique across both seeds', len(names) == len(set(names)))
pom = [f for f in SEED_GEAR_FEEDSTOCKS if f['material_name'] == 'pom']
check('food-contact acetal is a pom feedstock condition citing 21 CFR 177.2470/2480',
      len(pom) == 2 and all('177.2470' in f['condition'] and f['name'].endswith('-food-contact') for f in pom))

badn = {n['name']: note_problems(n) for n in SEED_GEAR_NOTES}
check('notes well formed', not any(badn.values()), {k: v for k, v in badn.items() if v})
nn = [n['name'] for n in SEED_MATERIAL_NOTES + SEED_GEAR_NOTES]
check('note names unique across both seeds', len(nn) == len(set(nn)))
check('notes name core materials', all(n['material_name'] in core_names for n in SEED_GEAR_NOTES))
LIST = NEW | {'alumina-ceramic', 'pom'}
by = {}
for n in SEED_GEAR_NOTES:
    by.setdefault(n['material_name'], set()).add(n['kind'])
check('all 8 shortlisted materials have a candidate (usage) note and a routes (sourcing) note',
      all({'usage', 'sourcing'} <= by.get(m, set()) for m in LIST), {m: by.get(m) for m in LIST})
cands = [n for n in SEED_GEAR_NOTES if n['name'].endswith(':note:gear-1') and n['material_name'] in LIST]
check('candidate ratings are unverified (basis undetermined, said so in the body)',
      all(n['basis'] == 'undetermined' and 'UNVERIFIED' in n['body'] for n in cands))
routes = [n for n in SEED_GEAR_NOTES if n['kind'] == 'sourcing']
check('every routes note keeps the origins apart (RAW stated; COMMERCIAL and/or RECYCLED stated)',
      all('RAW' in n['body'] and ('COMMERCIAL' in n['body'] or 'RECYCLED' in n['body']) for n in routes))
check('420 carries the NSF/ANSI 51 16 % Cr food-zone warning',
      any(n['material_name'] == 'stainless-420' and n['kind'] == 'warning' and 'NSF/ANSI 51' in n['body'] for n in SEED_GEAR_NOTES))
check('stainless routes cite the element-tier ruling D-orl-24 (Cr/Ni localizable, Mo too rare)', all(
    'D-orl-24' in json.loads(n['related_refs_json']) for n in routes if n['material_name'].startswith('stainless-')))
check('no stainless route still calls chromium lithium-like (D-orl-23 superseded)',
      not any('like lithium' in n['body'] or 'lithium-like' in n['body'] for n in routes))
check('gear_new_materials count is 6', len(gear_new_materials()) == 6)
print('\n%d/%d checks passed' % (sum(_results), len(_results)))
sys.exit(0 if all(_results) else 1)
