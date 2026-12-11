"""
@module materialsScience.selftest_material_families

The material family tree (mfr-1; D-mfr-1..5) over every core-material seed list plus the mech core rows.
Run: PYTHONPATH=.:modules python3 -m materialsScience.selftest_material_families
"""
import json
import sys
from types import SimpleNamespace

from materialsScience import material_families as mf
from materialsScience.material_families_analyses import SEED_FAMILY_ANALYSES, SEED_FAMILY_SOLUTIONS
from materialsScience.material_families_seed import SEED_FAMILY_MATERIALS, SEED_MATERIAL_LINEAGE

_results = []


def check(label, cond, detail=''):
    _results.append(bool(cond))
    print(('\033[92mPASS\033[0m' if cond else '\033[91mFAIL\033[0m') + ': ' + label + (('  [%s]' % (detail,)) if not cond else ''))


from materialsScience.materials_basis_seed import SEED_MS_MATERIALS           # noqa: E402
from materialsScience.standard_materials_seed import SEED_STANDARD_MATERIALS  # noqa: E402
from materialsScience.dielectric_optics_seed import SEED_DIELECTRIC_MATERIALS  # noqa: E402
from materialsScience.bio_alloys_seed import SEED_BIO_ALLOY_MATERIALS         # noqa: E402
from aquaponics.pot_materials_seed import SEED_POT_MATERIALS                  # noqa: E402
from mech.custom.material_core import core_seed_rows                          # noqa: E402
from mech.mech_material_seed import SEED_MECH_MATERIAL_OPTIONS                # noqa: E402

core = core_seed_rows(SEED_MECH_MATERIAL_OPTIONS)
from magnetics.custom.material_core import core_seed_rows as mag_core_rows  # noqa: E402
from magnetics.magnet_seed import SEED_MATERIAL_OPTIONS as MAG_OPTIONS      # noqa: E402
mag = mag_core_rows(MAG_OPTIONS)
mats = {}
for r in (SEED_MS_MATERIALS + SEED_STANDARD_MATERIALS + SEED_POT_MATERIALS + SEED_DIELECTRIC_MATERIALS
          + SEED_BIO_ALLOY_MATERIALS + core['MaterialsScienceMaterial'] + mag['MaterialsScienceMaterial']
          + SEED_FAMILY_MATERIALS):
    mats.setdefault(r['name'], dict({'aliases_json': '[]', 'tags_json': '[]'}, **r))
mats.setdefault('alumina-ceramic', {'name': 'alumina-ceramic', 'aliases_json': '[]', 'tags_json': '[]'})
tables = {cls: {r['name']: SimpleNamespace(**r) for r in rows} for cls, rows in core.items() if cls != 'MaterialsScienceMaterial'}
tables['MaterialsScienceMaterial'] = {n: SimpleNamespace(**r) for n, r in mats.items()}
tables['MaterialLineage'] = {r['name']: SimpleNamespace(**r) for r in SEED_MATERIAL_LINEAGE}
mgr = SimpleNamespace(objectTables=tables)

print('== seed shape ==')
names = [r['name'] for r in SEED_MATERIAL_LINEAGE]
check('one lineage row per material (one parent, D-mfr-1)', len(names) == len(set(names)))
#: seeded by other boot paths (raw-material / legacy bridges), all seen on the live server 2026-12-10 (181 rows)
LIVE_ONLY = ['aluminium', 'borosilicate-glass', 'lead', 'polysilicon-doped', 'silica-flour', 'silicon-dioxide-thermal',
             'tool-steel', 'tpu', 'tungsten', 'zinc-metal']
missing = sorted(n for n in names if n not in mats)
check('every placed material is a seeded core material (or one of the pinned live-only names)', missing == LIVE_ONLY, missing)
for n in LIVE_ONLY:
    mats.setdefault(n, {'name': n, 'aliases_json': '[]', 'tags_json': '[]'})
    tables['MaterialsScienceMaterial'][n] = SimpleNamespace(**mats[n])
fam_names = {r['name'] for r in SEED_FAMILY_MATERIALS}
check('family rows are material_kind "family" and do not collide with existing core names',
      all(r['material_kind'] == 'family' or r['name'] in ('aluminium-6061', 'aluminium-6105')
          or 'standard-meeting' in json.loads(r['tags_json']) for r in SEED_FAMILY_MATERIALS)
      and not (fam_names & {r['name'] for r in SEED_MS_MATERIALS + core['MaterialsScienceMaterial']}))
taken = set()
for m in mats.values():
    if m['name'] not in fam_names:
        taken |= set(json.loads(m.get('aliases_json') or '[]'))
check('new rows take no name or alias already in use as an alias', not (fam_names & taken), sorted(fam_names & taken))
check('every class is in the class vocabulary', all(r['material_class'] in mf.MATERIAL_CLASSES for r in SEED_MATERIAL_LINEAGE))

print('\n== tree ==')
check('6061-T6 is a child of 6061 (sole precursor, D-mfr-3), which sits in 6xxx under aluminium-metal',
      mf.ancestors(mgr, 'aluminium-6061-t6') == ['aluminium-6061', 'aluminium-wrought-6xxx', 'aluminium-metal'])
check('an alias resolves into the tree (al_6061 -> aluminium-6061-t6)', mf.parent(mgr, 'al_6061') == 'aluminium-6061')
check('alumina sits under aluminium-oxide-ceramic, not aluminium-metal (D-mfr-2: class first)',
      mf.ancestors(mgr, 'alumina-ceramic') == ['aluminium-oxide-ceramic'] and mf.material_class(mgr, 'alumina-ceramic') == 'oxide-ceramic')
check('316L is a narrower 316', mf.parent(mgr, 'stainless-316l') == 'stainless-316')
t = mf.family_tree(mgr)
check('family_tree lists the roots and names the unplaced materials (honest gap)',
      {'aluminium-metal', 'iron-metal', 'polyamide'} <= {x['material'] for x in t['trees']} and 'ndfeb' in t['unplaced'], t['unplaced_count'])

# mfr-3: the standard-meeting children are checked through material_standards' requirement rows
from material_standards.material_standards_seed import SEED_MSD_REQUIREMENTS, SEED_MSD_EDITIONS, SEED_MSD_STANDARDS  # noqa: E402
for _cls, _rows in (('MaterialUseRequirement', SEED_MSD_REQUIREMENTS), ('MaterialUseStandardEdition', SEED_MSD_EDITIONS),
                    ('MaterialUseStandard', SEED_MSD_STANDARDS)):
    tables[_cls] = {r['name']: SimpleNamespace(**r) for r in _rows}

print('\n== checks ==')
fc = mf.family_check(mgr)
check('every placed material is consistent (no findings)', not fc['with_findings'],
      [(r['material'], r['findings']) for r in fc['with_findings']][:5])
s316 = mf.check(mgr, 'stainless-316')
check('stainless-316: dominant element Fe (from composition) matches iron-metal; Cr >= 10.5 % holds',
      s316['dominant_element'] == 'Fe' and not s316['findings'], s316)
check('a material with no composition lists the dominant check as unchecked, not passed',
      any('dominant' in u for u in mf.check(mgr, 'aluminium-6063')['unchecked']))
tables['MaterialLineage']['bad'] = SimpleNamespace(name='stainless-430', parent_ref='aluminium-6061', material_class='metal',
                                                   defining_rule_json='{}', via_process='')
saved = tables['MaterialLineage'].pop('stainless-430')
tables['MaterialLineage']['stainless-430'] = tables['MaterialLineage'].pop('bad')
bad = mf.check(mgr, 'stainless-430')
check('a steel filed under aluminium is caught by the dominant-element check', any('dominant element is Fe' in f for f in bad['findings']), bad)
tables['MaterialLineage']['stainless-430'] = saved
tables['MaterialLineage']['x'] = SimpleNamespace(name='stainless-420', parent_ref='stainless-316', material_class='metal',
                                                 defining_rule_json='{}', via_process='')
saved = tables['MaterialLineage'].pop('stainless-420'); tables['MaterialLineage']['stainless-420'] = tables['MaterialLineage'].pop('x')
w = mf.check(mgr, 'stainless-420')
check('a child whose Cr window leaves the parent\'s is caught (420 Cr 12-14 % under 316 Cr 16-18 %)',
      any('outside the parent' in f for f in w['findings']), w)
tables['MaterialLineage']['stainless-420'] = saved

print('\n== inheritance (D-mfr-4) ==')
own = mf.value_inherited(mgr, 'stainless-316', 'massFraction', direction='Cr')
check('own value first, unmarked', own is not None and 'inherited_from' not in own)
tables['MaterialLineage']['stainless-316l-test'] = SimpleNamespace(name='stainless-316l-test', parent_ref='stainless-316',
                                                                   material_class='metal', defining_rule_json='{}', via_process='')
tables['MaterialsScienceMaterial']['stainless-316l-test'] = SimpleNamespace(name='stainless-316l-test', aliases_json='[]', tags_json='[]')
inh = mf.value_inherited(mgr, 'stainless-316l-test', 'massFraction', direction='Mo')
check('a child with no value reads the parent\'s, marked inherited_from and provisional',
      inh is not None and inh['inherited_from'] == 'stainless-316' and inh['grade'] == 'provisional', inh)
check('nothing found anywhere -> None', mf.value_inherited(mgr, 'stainless-316l-test', 'massFraction', direction='W') is None)

print('\n== read-only ==')
from moduleService.door_reads import reachable_writes                       # noqa: E402
from polariNoCode.analysis_calls import is_read_only, read_only_solution  # noqa: E402
fns = [mf.family_tree, mf.family_check, mf.family_value]
check('declared read_only, reach no write', all(is_read_only(f) and not reachable_writes(f) for f in fns))
am = SimpleNamespace(objectTables={'AnalysisDefinition': {a['name']: SimpleNamespace(**a) for a in SEED_FAMILY_ANALYSES}})
check('solutions run lease-free', all(read_only_solution(am, json.loads(s['definition'])) for s in SEED_FAMILY_SOLUTIONS))
print('\n== standard-meeting children (mfr-3, D-mfr-5) ==')
c304 = mf.check(mgr, 'stainless-304-nsf51')
check('304-nsf51 is valid: Cr >= 16 % read from its parent 304 (18-20 %)',
      c304['meets']['status'] == 'valid' and c304['meets']['requirements'][0]['via_parent'], c304.get('meets'))
cpom = mf.check(mgr, 'pom-food-contact-177.2470')
check('POM food-contact child is not yet shown: the declaration needs evidence (not a pass)',
      cpom['meets']['status'] == 'not-yet-shown' and cpom['meets']['requirements'][0]['verdict'] == 'needs-evidence',
      cpom.get('meets'))
tables['MaterialUseEvidence'] = {'e': SimpleNamespace(name='e', requirement_ref='cfr-21-177:pom-food-contact-declaration',
                                                      subject_ref='pom-food-contact-177.2470', document='supplier DoC',
                                                      holder='test')}
check('with the declaration held as evidence the POM child is valid',
      mf.check(mgr, 'pom-food-contact-177.2470')['meets']['status'] == 'valid')
del tables['MaterialUseEvidence']
_bad = SimpleNamespace(**dict(vars(tables['MaterialLineage']['stainless-304-nsf51']),
                              defining_rule_json=json.dumps({'meets': ['no-such-requirement']})))
tables['MaterialLineage']['stainless-304-nsf51'] = _bad
check('an unknown requirement in a meets rule is a finding', mf.check(mgr, 'stainless-304-nsf51')['findings'])

print('\n%d/%d checks passed' % (sum(_results), len(_results)))
sys.exit(0 if all(_results) else 1)
