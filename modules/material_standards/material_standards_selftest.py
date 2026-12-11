"""
@module material_standards.material_standards_selftest

arc msd: the seeded standards are well formed (every edition has a year and a source; requirements point at read
editions), and the checks give the verdicts the data implies. Uses the real core material seed (mech core rows, with
the stainless composition windows).

Run: PYTHONPATH=.:modules python3 -m material_standards.material_standards_selftest
"""
import json
import sys
from types import SimpleNamespace

from material_standards.material_standards_seed import (SEED_MSD_ANALYSES, SEED_MSD_CONTEXTS, SEED_MSD_EDITIONS,
                                                        SEED_MSD_REQUIREMENTS, SEED_MSD_SOLUTIONS, SEED_MSD_STANDARDS)
from material_standards.objects.standard._shared import (CHECK_KINDS, EDITION_STATUSES, READ_STATUSES,
                                                          STANDARD_KINDS, WORDING)

_results = []


def check(label, cond, detail=''):
    _results.append(bool(cond))
    print(('\033[92mPASS\033[0m' if cond else '\033[91mFAIL\033[0m') + ': ' + label + (('  [%s]' % (detail,)) if not cond else ''))


std = {r['name']: r for r in SEED_MSD_STANDARDS}
eds = {r['name']: r for r in SEED_MSD_EDITIONS}
ctx = {r['name']: r for r in SEED_MSD_CONTEXTS}
reqs = {r['name']: r for r in SEED_MSD_REQUIREMENTS}

print('== seed rows ==')
check('names unique per class', all(len(rows) == len({r['name'] for r in rows}) for rows in
                                    (SEED_MSD_STANDARDS, SEED_MSD_EDITIONS, SEED_MSD_CONTEXTS, SEED_MSD_REQUIREMENTS)))
def _src_ok(url, std_ref):
    """external standards cite a URL; an internal policy cites the plan decision it was ruled in"""
    return url.startswith('http') or (std[std_ref]['kind'] == 'internal-policy' and url.startswith('plan:'))


check('standards: known kind, a home URL (internal policy: its plan decision)',
      all(s['kind'] in STANDARD_KINDS and _src_ok(s['home_url'], s['name']) for s in std.values()))
check('every standard has at least one edition', set(std) == {e['standard_ref'] for e in eds.values()},
      set(std) ^ {e['standard_ref'] for e in eds.values()})
bad = [e['name'] for e in eds.values() if not (e['year'] > 1900 and _src_ok(e['source_url'], e['standard_ref']) and e['source_note']
                                                and e['status'] in EDITION_STATUSES and e['read_status'] in READ_STATUSES
                                                and e['status_checked'])]
check('every edition has a year, a source URL + what it says, a status and the date checked', not bad, bad)
check('edition supersedes_ref points at an edition', all(not e['supersedes_ref'] or e['supersedes_ref'] in eds for e in eds.values()),
      [e['supersedes_ref'] for e in eds.values() if e['supersedes_ref'] and e['supersedes_ref'] not in eds])
check('one current edition per standard at most', all(sum(1 for e in eds.values() if e['standard_ref'] == s and
                                                          e['status'] == 'current') <= 1 for s in std))
check('contexts imply only known contexts', all(set(json.loads(c['implies_json'])) <= set(ctx) for c in ctx.values()))
bad = {r['name']: r for r in reqs.values() if not (r['edition_ref'] in eds and r['context_ref'] in ctx
                                                    and r['check_kind'] in CHECK_KINDS and r['wording'] in WORDING
                                                    and (not r['confirm_in_ref'] or r['confirm_in_ref'] in eds))}
check('requirements: known edition, context, check kind, wording; confirm_in is an edition', not bad, list(bad))
check('requirement wording only from an edition that was read (not "not-read")',
      all(eds[r['edition_ref']]['read_status'] != 'not-read' for r in reqs.values()),
      [r['name'] for r in reqs.values() if eds[r['edition_ref']]['read_status'] == 'not-read'])
check('a requirement read from a non-current edition names the current one to confirm in',
      all(r['confirm_in_ref'] and eds[r['confirm_in_ref']]['status'] == 'current'
          for r in reqs.values() if eds[r['edition_ref']]['status'] != 'current'))
check('unread standards carry no requirements yet (EU, EN 1672-2, ISO 14159, CoE metals)',
      not {r['edition_ref'].split('@')[0] for r in reqs.values()} & {'eu-1935-2004', 'eu-10-2011', 'en-1672-2',
                                                                         'iso-14159', 'coe-metals-fcm'})

print('\n== checks over the real core material seed ==')
from mech.custom.material_core import core_seed_rows                     # noqa: E402
from mech.mech_material_seed import SEED_MECH_MATERIAL_OPTIONS           # noqa: E402
from material_standards.custom import standards_check as sc             # noqa: E402

core = core_seed_rows(SEED_MECH_MATERIAL_OPTIONS)
tables = {cls: {r['name']: SimpleNamespace(**r) for r in rows} for cls, rows in core.items()}
for cls, rows in (('MaterialUseStandard', SEED_MSD_STANDARDS), ('MaterialUseStandardEdition', SEED_MSD_EDITIONS),
                  ('MaterialUseContext', SEED_MSD_CONTEXTS), ('MaterialUseRequirement', SEED_MSD_REQUIREMENTS)):
    tables[cls] = {r['name']: SimpleNamespace(**r) for r in rows}
tables['MaterialFeedstock'] = {'pom@rod-food-contact': SimpleNamespace(name='pom@rod-food-contact', material_name='pom')}
mgr = SimpleNamespace(objectTables=tables)


def verdicts(r):
    return {x['requirement']: x['verdict'] for x in r['requirements']}


r420 = sc.check_material(mgr, 'stainless-420', 'food-zone')
check('420 in a food zone FAILS the 16 % Cr floor (12-14 %), with the cutlery/blade exemption shown',
      r420['overall'] == 'fails' and verdicts(r420)['nsf-ansi-51:food-zone-stainless-cr'] == 'fails'
      and 'blades' in r420['requirements'][[x['requirement'] for x in r420['requirements']].index(
          'nsf-ansi-51:food-zone-stainless-cr')]['exemption'], verdicts(r420))
cr = [x for x in r420['requirements'] if x['requirement'] == 'nsf-ansi-51:food-zone-stainless-cr'][0]
check('the verdict carries the edition read (2009 draft) and the current edition to confirm in (2025), with years',
      cr['read_from']['year'] == 2009 and cr['confirm_in']['year'] == 2025 and cr['confirm_in']['status'] == 'current')
EXPECT = {'stainless-440c': 'needs-review', 'stainless-430': 'needs-review', 'stainless-316': 'needs-review',
          'stainless-316l': 'needs-review', 'stainless-304': 'needs-review'}      # Mo policy is localizable-anywhere only
for m, overall in EXPECT.items():
    r = sc.check_material(mgr, m, 'food-zone')
    check('%s meets the Cr floor; overall %s' % (m, overall),
          verdicts(r).get('nsf-ansi-51:food-zone-stainless-cr') == 'meets' and r['overall'] == overall, (r['overall'], verdicts(r)))
mo = 'polari-element-policy:no-molybdenum'
check('localizable-anywhere food zone (D-orl-24 scoped by D-orl-30): 316/316L fail, 440C not-guaranteed, Mo-free untouched',
      [verdicts(sc.check_material(mgr, m, 'food-zone+localizable-anywhere')).get(mo) for m in
       ('stainless-316', 'stainless-316l', 'stainless-440c', 'stainless-430', 'stainless-420')]
      == ['fails', 'fails', 'not-guaranteed', None, None])
check('outside localizable-anywhere, Mo is usable (partly commercial): no Mo verdict in a food zone or sealed enclosure',
      mo not in verdicts(sc.check_material(mgr, 'stainless-316', 'food-zone'))
      and mo not in verdicts(sc.check_material(mgr, 'stainless-316', 'sealed-enclosure')))
r2 = sc.check_material(mgr, 'stainless-316', 'sealed-enclosure+localizable-anywhere')
check("contexts join with '+': sealed + localizable-anywhere fails 316 on Mo; unknown part refused",
      verdicts(r2).get(mo) == 'fails' and r2['overall'] == 'fails'
      and not sc.check_material(mgr, 'pom', 'food-zone+moon-zone')['ok'])
check('the food zone implies food contact (Food Code 4-101.11 applies)',
      'fda-food-code:4-101.11-food-contact' in verdicts(sc.check_material(mgr, 'stainless-316', 'food-zone')))
rp = sc.check_material(mgr, 'pom', 'food-zone')
check('acetal with no use temperature: unknown (asks for temperature_c); no declaration: needs-evidence',
      rp['overall'] == 'unknown' and verdicts(rp)['cfr-21-177:pom-food-contact-declaration'] == 'needs-evidence'
      and verdicts(rp)['cfr-21-177-2470:use-temperature'] == 'unknown', verdicts(rp))
check('acetal at 130 C fails the 250 F copolymer use limit',
      verdicts(sc.check_material(mgr, 'pom', 'food-zone', '{"temperature_c": 130}'))['cfr-21-177-2470:use-temperature'] == 'fails')
tables['MaterialUseEvidence'] = {'ev1': SimpleNamespace(name='ev1', requirement_ref='cfr-21-177:pom-food-contact-declaration',
                                                        subject_ref='pom@rod-food-contact', document='DoC 177.2470',
                                                        holder='supplier')}
rf = sc.check_material(mgr, 'pom@rod-food-contact', 'food-zone', '{"temperature_c": 90}')
check('a food-contact pom feedstock with a supplier declaration on file meets the declaration and the 90 C use',
      rf['feedstock'] == 'pom@rod-food-contact' and verdicts(rf)['cfr-21-177:pom-food-contact-declaration'] == 'meets'
      and verdicts(rf)['cfr-21-177-2470:use-temperature'] == 'meets', verdicts(rf))
check('the declaration on the feedstock does not carry over to plain pom',
      verdicts(sc.check_material(mgr, 'pom', 'food-zone'))['cfr-21-177:pom-food-contact-declaration'] == 'needs-evidence')
rs = sc.check_material(mgr, 'carbon-steel', 'sealed-enclosure')
check('carbon steel inside a sealed enclosure: no-requirements, said plainly not to be permission',
      rs['overall'] == 'no-requirements' and 'not permission' in rs['note'])
check('unknown material / context refused', not sc.check_material(mgr, 'unobtainium', 'food-zone')['ok']
      and not sc.check_material(mgr, 'pom', 'moon-zone')['ok'])
cands = sc.candidates(mgr, 'food-zone', tag='gear-candidate', use_conditions='{"temperature_c": 60}')
check('gear candidates for a food zone: 420 fails, 316/440C/430 needs-review',
      sorted(x['material'] for x in cands['by_verdict'].get('fails', [])) == ['stainless-420']
      and {'stainless-316', 'stainless-440c', 'stainless-430'} <= {x['material'] for x in cands['by_verdict'].get('needs-review', [])},
      cands['counts'])
cl = sc.candidates(mgr, 'food-zone+localizable-anywhere', tag='gear-candidate', use_conditions='{"temperature_c": 60}')
check('the same, localizable anywhere: 420 + 316 fail, 440C not-guaranteed',
      sorted(x['material'] for x in cl['by_verdict'].get('fails', [])) == ['stainless-316', 'stainless-420']
      and [x['material'] for x in cl['by_verdict'].get('not-guaranteed', [])] == ['stainless-440c'], cl['counts'])
tables['MaterialUseAssignment'] = {'gear-a': SimpleNamespace(name='gear-a', target_class='EngineeredItem', target_ref='item:x',
                                                             material_ref='stainless-420', context_ref='food-zone',
                                                             use_conditions_json='{}', role='gear')}
ra = sc.check_assignment(mgr, 'gear-a')
check('a part assignment is checked through its material and context', ra['overall'] == 'fails' and ra['part']['role'] == 'gear')

print('\n== read-only ==')
from moduleService.door_reads import reachable_writes                   # noqa: E402
from polariNoCode.analysis_calls import is_read_only, read_only_solution  # noqa: E402
fns = [sc.check_material, sc.candidates, sc.check_assignment]
check('the three analyses are declared read_only and reach no write', all(is_read_only(f) and not reachable_writes(f) for f in fns))
am = SimpleNamespace(objectTables={'AnalysisDefinition': {a['name']: SimpleNamespace(**a) for a in SEED_MSD_ANALYSES}})
check('their solutions run lease-free', all(read_only_solution(am, json.loads(s['definition'])) for s in SEED_MSD_SOLUTIONS))

print('\n%d/%d checks passed' % (sum(_results), len(_results)))
sys.exit(0 if all(_results) else 1)
