"""
@module tolerancing.tolerancing_onesided_selftest

arc gdt, gdt-8: one-sided sizes. A row that says limit='min' (or 'max') with its one deviation sets a least (greatest)
size and leaves the other side open (None); one deviation with no limit word stays unknown. Downstream the open side
stays open: a fit gives the clearance end it can, a requirement on the open end is unknown, a worst-case stack is open
on the side the link feeds, and RSS refuses a one-sided link. Two-sided results are unchanged.

Run: PYTHONPATH=.:modules python3 -m tolerancing.tolerancing_onesided_selftest
"""
import math
import sys
from types import SimpleNamespace as NS

from tolerancing.custom import gdt_rules as R
from tolerancing.custom.tol_checks import tol_fit_check, tol_stack_check

_results = []


def check(label, cond, detail=''):
    _results.append(bool(cond))
    print(('\033[92mPASS\033[0m' if cond else '\033[91mFAIL\033[0m') + ': ' + label + (('  [%s]' % (detail,)) if not cond else ''))


def size(name, kind, nominal, up='', low='', limit='', cls=''):
    return NS(name=name, kind=kind, nominal_mm=nominal, tolerance_class=cls, upper_dev_um=up, lower_dev_um=low,
              limit=limit)


print('== size limits ==')
r = R.size_limits(140, '', '', '0', 'other', 'min')
check('limit min, lower 0: least size 140 mm, no greatest size',
      r['ok'] and r['min_mm'] == 140 and r['max_mm'] is None and r['one_sided'] == 'min', r)
r = R.size_limits(10, '', '-20', '', 'shaft', 'max')
check('limit max on a shaft: greatest 9.98 mm = its MMS; its LMS is open',
      r['ok'] and math.isclose(r['max_mm'], 9.98) and r['min_mm'] is None and math.isclose(r['mms_mm'], 9.98)
      and r['lms_mm'] is None, r)
r = R.size_limits(140, '', '', '0', 'other')
check('one deviation and no limit word stays unknown, and says how to state a one-sided size',
      not r['ok'] and r['verdict'] == 'unknown' and "limit='min'" in r['why'], r)
check('limit min without its lower deviation: unknown',
      R.size_limits(140, '', '', '', 'other', 'min')['verdict'] == 'unknown')
check('limit min with an upper deviation too is refused (it would not be one-sided)',
      R.size_limits(140, '', '50', '0', 'other', 'min')['verdict'] == 'refused')
check('a class with a limit is refused (a class sets both limits)',
      R.size_limits(8, 'H7', '', '', 'hole', 'min')['verdict'] == 'refused')
check('an unknown limit word is refused', R.size_limits(8, '', '', '0', 'hole', 'least')['verdict'] == 'refused')
r = R.size_limits(8, 'H7')
check('two-sided results unchanged: 8 H7 = 8.000 .. 8.015, one_sided empty',
      r['ok'] and math.isclose(r['min_mm'], 8.0) and math.isclose(r['max_mm'], 8.015) and r['one_sided'] == '', r)

print('== fits ==')
hole = R.size_limits(10, '', '', '0', 'hole', 'min')
f = R.fit(hole, R.size_limits(10, 'g6'))
check('a min-only hole over a 10 g6 shaft: clearance, smallest 0.005 mm known, largest open',
      f['ok'] and f['kind'] == 'clearance' and math.isclose(f['min_clearance_mm'], 0.005)
      and f['max_clearance_mm'] is None and 'greatest' in f['open'], f)
f = R.fit(R.size_limits(10, '', '10', '', 'hole', 'max'), R.size_limits(10, 'g6'))
check('a max-only hole: the smallest clearance is open, so the kind is unknown, not guessed',
      not f['ok'] and f['verdict'] == 'unknown' and f['min_clearance_mm'] is None, f)
m = NS(objectTables={'TolSizeTolerance': {'h': size('h', 'hole', 10, low='0', limit='min'),
                                          's': size('s', 'shaft', 10, cls='g6')},
                     'TolFit': {'f': NS(name='f', hole_ref='h', shaft_ref='s', intent='clearance', min_clearance_mm='0.004',
                                        max_clearance_mm=''),
                                'g': NS(name='g', hole_ref='h', shaft_ref='s', intent='clearance', min_clearance_mm='',
                                        max_clearance_mm='0.05')}})
check('a requirement on the known end is checked: passes', tol_fit_check(manager=m, fit='f')['verdict'] == 'passes')
r = tol_fit_check(manager=m, fit='g')
check('a requirement on the open end is unknown and says so', r['verdict'] == 'unknown' and 'open end' in r['why'], r)

print('== bonus / virtual size ==')
check('MMC virtual size of a min-only hole uses its known MMS (10 - 0.02)',
      math.isclose(R.virtual_size(hole, 0.02)['virtual_size_mm'], 9.98))
check('LMC virtual size of a min-only hole is unknown (its LMS is open)',
      R.virtual_size(hole, 0.02, 'LMC')['verdict'] == 'unknown')
check('a hole made below its least size fails', R.bonus(hole, 0.02, 9.99)['verdict'] == 'fails')
b = R.bonus(hole, 0.02, 10.3)
check('a hole made well above a min-only size passes with its bonus (no greatest size to break)',
      b['verdict'] == 'passes' and math.isclose(b['bonus_mm'], 0.3), b)

print('== stacks ==')
tables = {'TolSizeTolerance': {'board': size('board', 'other', 38, low='0', limit='min'),
                               'gap': size('gap', 'other', 2, up='100', low='-100')},
          'TolStack': {'wc': NS(name='wc', method='worst-case', requirement_min_mm='39', requirement_max_mm='',
                                from_datum_ref='', links_json='[{"sign": 1, "size_ref": "board"}, '
                                                              '{"sign": 1, "size_ref": "gap"}]')}}
s = tol_stack_check(manager=NS(objectTables=tables), stack='wc')
check('board (least 38) + gap 2 +/-0.1: worst-case closing min 39.9, max open; a 39 mm minimum passes',
      s['verdict'] == 'passes' and math.isclose(s['closing_min_mm'], 39.9) and s['closing_max_mm'] is None, s)
tables['TolStack']['wc'].requirement_max_mm = '45'
s = tol_stack_check(manager=NS(objectTables=tables), stack='wc')
check('a maximum on the open side is unknown, said as such', s['verdict'] == 'unknown' and 'open' in s['why'], s)
tables['TolStack']['wc'].links_json = '[{"sign": -1, "size_ref": "board"}, {"sign": 1, "nominal_mm": 50, ' \
                                      '"plus_mm": 0.1, "minus_mm": 0.1}]'
tables['TolStack']['wc'].requirement_min_mm, tables['TolStack']['wc'].requirement_max_mm = '', '12.2'
s = tol_stack_check(manager=NS(objectTables=tables), stack='wc')
check('a subtracted min-only link bounds the closing maximum: 50.1 - 38 = 12.1 <= 12.2 passes, minimum open',
      s['verdict'] == 'passes' and math.isclose(s['closing_max_mm'], 12.1) and s['closing_min_mm'] is None, s)
tables['TolStack']['wc'].method = 'rss'
s = tol_stack_check(manager=NS(objectTables=tables), stack='wc')
check('RSS refuses a one-sided link', s['verdict'] == 'refused' and 'one-sided' in s['why'], s)

print('\n%d/%d checks passed' % (sum(_results), len(_results)))
sys.exit(0 if all(_results) else 1)
