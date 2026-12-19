"""
@module tolerancing.tolerancing_relations_selftest

arc gdt, gdt-14: DIN <-> ISO / EN counterparts as TolStandardRelation rows, from a cited secondary list (Wikipedia,
List of DIN standards, CC BY-SA 4.0). The list names counterparts; it does not say the dimensions agree. So the rows
say interchange 'unknown', the lookup works both directions, and nothing here feeds a tolerance.

Run: PYTHONPATH=.:modules:polariApiServer python3 -m tolerancing.tolerancing_relations_selftest
"""
import json
import sys
from types import SimpleNamespace as NS

from tolerancing.custom import tol_standard_relations as S
from tolerancing.custom import iso4759
from tolerancing.tolerancing_relations_seed import SEED_STANDARD_RELATIONS as ROWS, RELATION_SOURCE
from tolerancing.tolerancing_seed import SEED_GDT_ANALYSES, TABLES

_results = []


def check(label, cond, detail=''):
    _results.append(bool(cond))
    print(('\033[92mPASS\033[0m' if cond else '\033[91mFAIL\033[0m') + ': ' + label + (('  [%s]' % (detail,)) if not cond else ''))


print('== rows ==')
names = [r['name'] for r in ROWS]
check('206 DIN standards with a named counterpart, one row each, every one seeded',
      len(ROWS) == 206 and len(set(names)) == 206 and TABLES['TolStandardRelation'] is ROWS, len(ROWS))
check('every row cites the list and its licence, and claims no interchange',
      all(r['source_note'] == RELATION_SOURCE and 'CC BY-SA 4.0' in r['source_note'] and r['interchange'] == 'unknown'
          and json.loads(r['counterparts_json']) for r in ROWS))
check('10 rows are marked modified, only where the list\'s own title says so (DIN 912: modified version of ISO 4762)',
      sum(r['relation'] == 'modified' for r in ROWS) == 10
      and all('modif' in r['title'].lower() for r in ROWS if r['relation'] == 'modified'))
from tolerancing.objects.tol.TolStandardRelation import TolStandardRelation  # noqa: E402
import inspect  # noqa: E402
_params = set(inspect.signature(TolStandardRelation.__init__).parameters)
check('the row class takes every seeded field', not [k for k in ROWS[0] if k not in _params],
      [k for k in ROWS[0] if k not in _params])

print('== lookup ==')
check('designations are normalised: edition year and DIN EN ISO prefix dropped, other text left alone',
      S.normalise('iso 4762:2004') == 'ISO 4762' and S.normalise('DIN EN ISO 10642') == 'ISO 10642'
      and S.normalise('DIN 912') == 'DIN 912' and S.normalise('Polari design') == 'Polari design')
f = S.tol_standard_counterparts(None, standard='DIN 912')
check('DIN 912 -> ISO 4762 and ISO 21269, relation modified, interchange unknown, with the rule stated',
      f['verdict'] == 'listed' and f['results'][0]['names'] == ['ISO 4762', 'ISO 21269']
      and f['results'][0]['relation'] == 'modified' and f['results'][0]['interchange'] == 'unknown'
      and 'not an identity' in f['rule'], f)
b = S.tol_standard_counterparts(None, standard='ISO 4762:2004')
check('the other direction: ISO 4762 -> DIN 912', [x['names'] for x in b['results']] == [['DIN 912']]
      and b['results'][0]['direction'] == 'reverse', b)
u = S.tol_standard_counterparts(None, standard='ISO 7380-1')
check('a standard the list does not name stays unknown, and absence is not read as "no counterpart"',
      u['verdict'] == 'unknown' and 'not proof' in u['why'], u)

print('== mech part families ==')
m = S.tol_standard_counterparts(None, family='', standard='')
by = {r['family']: r for r in m['results']}
check('nine fastener families have a listed DIN counterpart (cap screw 912, countersunk 7991, set screw 913, nuts '
      '934 / 439, washers 125 / 9021, hex head screw 933, cross-recess countersunk 965)',
      m['listed'] == 9 and by['iso4017']['counterparts'] == ['DIN 933']
      and by['iso7046-1']['counterparts'] == ['DIN 965'] and by['iso4762']['counterparts'] == ['DIN 912']
      and by['iso10642']['counterparts'] == ['DIN 7991'] and by['iso4026']['counterparts'] == ['DIN 913']
      and 'DIN 934' in by['iso4032']['counterparts'] and 'DIN 439-2' in by['iso4035']['counterparts']
      and 'DIN 125' in by['iso7089']['counterparts'] and by['iso7093']['counterparts'] == ['DIN 9021'], m['listed'])
check('button head screws and the T-slot nut have none listed; a family with no standard says so',
      by['iso7380-1']['verdict'] == 'unknown' and by['din508']['verdict'] == 'unknown'
      and by['extrusion']['why'] == 'the family names no standard')
check('one family by name, an unknown family, and blank inputs as a solution sends them',
      S.tol_standard_counterparts(None, family='iso4026')['results'][0]['relation'] == ['modified']
      and S.tol_standard_counterparts(None, family='nope')['ok'] is False
      and S.tol_standard_counterparts(None, standard='', family='')['families'] == m['families'])
live = NS(objectTables={'TolStandardRelation': {'x': NS(name='tolrel:din-1', standard='DIN 1', title='t', status='',
                                                     replaced_by='', counterparts_json='["ISO 2339"]',
                                                     relation='counterpart', interchange='identical', source_note='s')}})
check('rows come from the manager when it has them; an upgraded interchange is reported as stored',
      S.counterparts(live, 'ISO 2339')[0]['interchange'] == 'identical' and not S.counterparts(live, 'DIN 912'))

print('== nothing crosses a pair ==')
check('a counterpart does not grade a family: ISO 10642 has DIN 7991 listed and is still ungraded; DIN names are '
      'not graded families',
      iso4759.graded('iso10642') is None and iso4759.limits('din912', 'dk', 5.5, 'M3')['verdict'] == 'unknown')
check('the analysis is seeded', any(a['name'] == 'gdt-standard-counterparts' and a['callable_ref'].endswith(
    'tol_standard_relations:tol_standard_counterparts') for a in SEED_GDT_ANALYSES))

print('\n%d/%d checks passed' % (sum(_results), len(_results)))
sys.exit(0 if all(_results) else 1)
