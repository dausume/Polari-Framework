"""
@module tolerancing.tolerancing_selftest

arc gdt: the seed is well formed and cited to free standards; ISO limits match values read off the IS 919-1 tables;
the hole rule of Annex A.4.2 reproduces its own worked example; fits, feature control frames, the maximum material
bonus and stacks give the verdicts their data imply - and 'unknown' / 'fails' where the data say so, never a pass.

Run: PYTHONPATH=.:modules python3 -m tolerancing.tolerancing_selftest
"""
import inspect
import math
import sys
from types import SimpleNamespace

from tolerancing import tolerancing_basis as B
from tolerancing.custom import gdt_rules as R
from tolerancing.custom import iso286
from tolerancing.custom.tol_checks import (tol_bonus, tol_fit_check, tol_formula_crosscheck, tol_frame_check,
                                           tol_limits, tol_sources, tol_stack_check)
from tolerancing.tolerancing_seed import SEED_GDT_ANALYSES, SEED_GDT_SOLUTIONS, TABLES, TOLERANCING_SEED_PAIRS

_results = []


def check(label, cond, detail=''):
    _results.append(bool(cond))
    print(('\033[92mPASS\033[0m' if cond else '\033[91mFAIL\033[0m') + ': ' + label + (('  [%s]' % (detail,)) if not cond else ''))


print('== seed rows ==')
check('names unique per class', all(len(r) == len({x['name'] for x in r}) for _, _, r in TOLERANCING_SEED_PAIRS))
check('every seed row constructs its class (bar the seeder\'s _converge marker)',
      all({k for k in r if k != '_converge'} <= set(inspect.signature(c.__init__).parameters)
          for _, c, rows in TOLERANCING_SEED_PAIRS for r in rows))
src = TABLES['TolSource']
check('every source is a free copy with a full sha256 and its size: standards from law.resource.org, makers\' '
      'drawings from the maker (gdt-7)',
      src and all(len(s['sha256']) == 64 and s['bytes'] > 0 for s in src)
      and all(s['url'].startswith('https://law.resource.org/') for s in src if s['name'].startswith('tolsrc:is-'))
      and all('maker' in s['access_note'] for s in src if not s['name'].startswith('tolsrc:is-')))
check('a source names the paid standard it is identical with only as a name (no text held)',
      all('access_note' in s and 'never copied' in s['access_note'] for s in src))
import importlib
bad = []
for a in SEED_GDT_ANALYSES:
    mod, fn = a['callable_ref'].split(':')
    if not callable(getattr(importlib.import_module(mod), fn, None)):
        bad.append(a['name'])
check('every analysis resolves to a callable', not bad, bad)
check('one run-solution per analysis', {s['name'] for s in SEED_GDT_SOLUTIONS}
      == {a['name'].replace('gdt-', 'gdt-run-', 1) for a in SEED_GDT_ANALYSES})
check('class list matches the app file', [c.__name__ for c in B.TOLERANCING_CLASSES]
      == __import__('json').load(open(__file__.rsplit('/', 1)[0] + '/polari-app.json'))['classes'])
numeric = [f for c in B.TOLERANCING_CLASSES for f in inspect.signature(c.__init__).parameters
           if any(f.endswith(u) for u in ('_in', '_inch', '_thou'))]
check('metric only: no inch fields on any row', not numeric, numeric)

print('== ISO limits (values read off IS 919-1 Tables 1 and 2) ==')
expect = {(8, 'H7'): (15, 0), (8, 'g6'): (-5, -14), (25, 'P7'): (-14, -35), (25, 'K7'): (6, -15),
          (25, 'N7'): (-7, -28), (25, 'M7'): (0, -21), (25, 'N9'): (0, -52), (25, 'S7'): (-27, -48),
          (25, 'F7'): (41, 20), (25, 'js6'): (6.5, -6.5), (2, 'K7'): (0, -10), (2, 'N7'): (-4, -14),
          (60, 'r6'): (60, 41), (60, 'R7'): (-30, -60), (25, 'K8'): (10, -23), (150, 'c11'): (-210, -460),
          (30, 'h6'): (0, -13), (30.001, 'h6'): (0, -16)}
for (n, c), (up, low) in expect.items():
    r = iso286.limits(n, c)
    check('%s at %g mm = %+g / %+g um' % (c, n, up, low), r['ok'] and (r['upper_dev_um'], r['lower_dev_um']) == (up, low), r)
check('Annex A.4.2 worked example: P7 at 18..30 mm takes delta = IT7 - IT6 = 8 um',
      iso286.standard_tolerance(25, 7) - iso286.standard_tolerance(25, 6) == 8 and '8 um' in iso286.limits(25, 'P7')['basis'])
check('a step is "above, up to and including": 30 mm is in 18..30, 30.001 in 30..50',
      iso286.standard_tolerance(30, 7) == 21 and iso286.standard_tolerance(30.001, 7) == 25)
for n, c, word in ((25, 'j6', 'no formula'), (8, 'x6', 'not restated'), (600, 'g6', 'above 500'), (25, 'H19', 'not tabulated'),
                   (0.5, 'H14', 'not tabulated'), (8, 'h7x', 'not an ISO')):
    r = iso286.limits(n, c)
    check('%s at %g mm is refused with the reason (%s)' % (c, n, word), not r['ok'] and word in r['why'], r)
check('a non-positive size is refused', tol_limits(nominal_mm=-1, tolerance_class='H7')['verdict'] == 'refused')
x = tol_formula_crosscheck()
check('Annex A formulae cross-checked against the tables (reported, the tables are used)',
      x['it_checked'] == 182 and x['it_agree'] >= 140 and x['deviation_agree'] >= 90, {k: x[k] for k in x if 'agree' in k})
check('every IT disagreement is the formula below the published value (the tables were adjusted upward)',
      all(r['formula_um'] < r['table_um'] for r in x['it_disagree']))

print('== fits ==')
f = tol_fit_check(fit='example:pin-fit')
check('example 8 H7/g6: clearance 0.005 .. 0.029 mm, a clearance fit, passes its intent',
      f['verdict'] == 'passes' and f['kind'] == 'clearance' and math.isclose(f['min_clearance_mm'], 0.005)
      and math.isclose(f['max_clearance_mm'], 0.029), f)
check('25 H7/p6 is an interference fit', tol_fit_check(hole_class='H7', shaft_class='p6', nominal_mm=25)['kind'] == 'interference')
k = tol_fit_check(hole_class='H7', shaft_class='k6', nominal_mm=25, intent='clearance')
check('25 H7/k6 is a transition fit, so a clearance intent fails', k['kind'] == 'transition' and k['verdict'] == 'fails', k)
check('a fit with no intent or requirement is unknown, not a pass',
      tol_fit_check(hole_class='H7', shaft_class='g6', nominal_mm=8)['verdict'] == 'unknown')
m = SimpleNamespace(objectTables={'TolSizeTolerance': {'h': SimpleNamespace(name='h', kind='hole', nominal_mm=8.0,
                    tolerance_class='', upper_dev_um='', lower_dev_um='')}, 'TolFit': {'f': SimpleNamespace(
                    name='f', hole_ref='h', shaft_ref='h', intent='clearance', min_clearance_mm='', max_clearance_mm='')}})
check('a size with no tolerance makes the fit unknown', tol_fit_check(manager=m, fit='f')['verdict'] == 'unknown')
check('an emptied table stays empty: no fallback to the example rows',
      tol_fit_check(manager=SimpleNamespace(objectTables={'TolFit': {}}), fit='example:pin-fit')['verdict'] == 'refused')

print('== feature control frames (IS 8000-1 Table 1, IS 8000-2) ==')
p = tol_frame_check(frame='example:pin-hole-position')
check('example position 0.05 dia at MMC to A, B: well formed, datums resolve', p['verdict'] == 'passes' and p['datums'] == ['A', 'B'], p)
check('its virtual size is the hole MMS 8.000 less the zone: 7.950 mm', math.isclose(p['virtual']['virtual_size_mm'], 7.95), p)
check('flatness passes with no datum', tol_frame_check(frame='example:plate-face-flatness')['verdict'] == 'passes')
for ch, z, shape, mod, d, word in (('flatness', '0.02', 'width', '', ['A'], 'takes no datum'),
                                   ('position', '0.1', 'diameter', '', [], 'needs a datum'),
                                   ('flatness', '0.02', 'width', 'MMC', [], 'axes and median planes'),
                                   ('circularity', '0.01', 'diameter', '', [], 'diameter zone'),
                                   ('wobble', '0.1', 'width', '', [], '14'), ('flatness', '-1', 'width', '', [], 'positive')):
    pr = R.frame_problems(ch, z, shape, mod, d)
    check('%s %s%s is malformed (%s)' % (ch, mod, ' with datums' if d else '', word), any(word in x for x in pr), pr)
check('all 14 characteristics are known, each with its symbol', len(B.CHARACTERISTICS) == 14
      and all(len(v[2]) == 1 for v in B.CHARACTERISTICS.values()))
tables = {c: {r['name']: SimpleNamespace(**{k: v for k, v in r.items() if k != '_converge'}) for r in rows}
          for c, rows in TABLES.items()}
tables['TolFeatureControl']['example:pin-hole-position'].zone_mm = ''
check('a frame with no zone is unknown, not a pass',
      tol_frame_check(manager=SimpleNamespace(objectTables=tables), frame='example:pin-hole-position')['verdict'] == 'unknown')
tables['TolFeatureControl']['example:pin-hole-position'].zone_mm = '0.05'
tables['TolDatum'].pop('example:datum-B')
check('a frame naming a datum with no row fails',
      tol_frame_check(manager=SimpleNamespace(objectTables=tables), frame='example:pin-hole-position')['verdict'] == 'fails')

print('== maximum material bonus ==')
b = tol_bonus(frame='example:pin-hole-position', actual_mm=8.010)
check('hole made at 8.010 mm: 0.010 mm bonus, 0.060 mm allowed', b['verdict'] == 'passes'
      and math.isclose(b['bonus_mm'], 0.01) and math.isclose(b['allowed_zone_mm'], 0.06), b)
check('at MMS (8.000 mm) there is no bonus', math.isclose(tol_bonus(frame='example:pin-hole-position', actual_mm=8.0)['bonus_mm'], 0))
check('a hole made outside its size limits fails (no bonus for a bad size)',
      tol_bonus(frame='example:pin-hole-position', actual_mm=8.02)['verdict'] == 'fails')
check('no measured size: unknown', tol_bonus(frame='example:pin-hole-position')['verdict'] == 'unknown')
hole = R.size_limits(8, 'H7')
check('LMC: virtual size of the hole is its LMS plus the zone (8.015 + 0.05)',
      math.isclose(R.virtual_size(hole, 0.05, 'LMC')['virtual_size_mm'], 8.065))
check('shaft MMC virtual size is MMS plus the zone (8 g6: 7.995 + 0.02)',
      math.isclose(R.virtual_size(R.size_limits(8, 'g6'), 0.02)['virtual_size_mm'], 8.015))

print('== stacks ==')
s = tol_stack_check(stack='example:pin-protrusion')
check('pin 10 +/-0.05 above a 6 +/-0.1 plate: worst case 3.85 .. 4.15 mm, inside 3.8 .. 4.2',
      s['verdict'] == 'passes' and math.isclose(s['closing_min_mm'], 3.85) and math.isclose(s['closing_max_mm'], 4.15), s)
check('RSS is narrower than worst case: 4 +/- 0.1118 mm', math.isclose(s['rss_max_mm'], 4 + math.hypot(0.05, 0.1), abs_tol=1e-6))
tables = {c: {r['name']: SimpleNamespace(**{k: v for k, v in r.items() if k != '_converge'}) for r in rows}
          for c, rows in TABLES.items()}
tables['TolStack']['example:pin-protrusion'].requirement_min_mm = '3.9'
check('tightening the requirement to 3.9 mm makes it fail',
      tol_stack_check(manager=SimpleNamespace(objectTables=tables), stack='example:pin-protrusion')['verdict'] == 'fails')
tables['TolSizeTolerance']['example:plate-thickness'].upper_dev_um = ''
check('a link with no tolerance makes the stack unknown',
      tol_stack_check(manager=SimpleNamespace(objectTables=tables), stack='example:pin-protrusion')['verdict'] == 'unknown')

print('== sources ==')
srcs = tol_sources()['sources']
check('the sources analysis lists 28 free standards (gdt-1: 6, gdt-2: 4, gdt-5/6: 2, gdt-7: 6, gdt-13: 6, gdt-15: 1, gdt-17: 1, gdt-18: 2) and 13 '
      'makers\' drawings',
      sum(1 for s in srcs if s['name'].startswith('tolsrc:is-')) == 28 and len(srcs) == 46)

print('\n%d/%d checks passed' % (sum(_results), len(_results)))
sys.exit(0 if all(_results) else 1)
