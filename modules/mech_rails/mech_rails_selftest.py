"""
@module mech_rails.mech_rails_selftest

mech_rails (arc mrl-1): the cited reference rows and the read-only checks, called by analysis name.

  PYTHONPATH=.:modules python3 -m mech_rails.mech_rails_selftest
"""
import contextlib
import io
import json
import os
import re
import sys
import types

from polariNoCode.analysis_calls import call_analysis

PASS = '\033[92mPASS\033[0m'
FAIL = '\033[91mFAIL\033[0m'
_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print(f'{PASS if cond else FAIL}: {label}' + (f'  [{extra}]' if extra and not cond else ''))


from mech_rails import mech_rails_seed as S  # noqa: E402

m = types.SimpleNamespace(objectTables={}, idList=[])
for n, _c, rows in S.MECH_RAILS_SEED_PAIRS:
    if n != 'DisplayDefinition':
        m.objectTables.setdefault(n, {}).update({r['name']: types.SimpleNamespace(**r) for r in rows})
REFS = S.SEED_MRL_REFERENCES
BY = {r['name']: r for r in REFS}


def run(name, **p):
    with contextlib.redirect_stdout(io.StringIO()):
        return call_analysis(m, name, p)


print('== 1. rail length and hole layout ==')
a, b, c = (run('mrl-rail-length', family='mgn', size='7', length_mm=str(L)) for L in (100, 150, 200))
check('MGN7 100 mm: 7 holes, E = 5 mm, a catalogue length', a['options'] == [{'holes': 7, 'E_mm': 5.0}]
      and a['standard_length'] and a['verdict'] == 'ok')
check('MGN7 150 mm: 10 holes, E = 7.5 = P/2 (allowed, not a catalogue length)',
      b['options'] == [{'holes': 10, 'E_mm': 7.5}] and not b['standard_length'])
check('MGN7 200 mm (the MSG gripper\'s rail): no hole count meets E_min 5 <= E <= 7.5, so no valid layout; E_min is '
      'flagged as third-party evidence', c['verdict'] == 'no valid hole layout' and not c['options']
      and any('E_min' in g for g in c['gaps']))
check('unknown family -> 404; bad length -> 400', run('mrl-rail-length', family='hgr', size='99',
                                                      length_mm='100')['status'] == 404
      and run('mrl-rail-length', family='mgn', size='7', length_mm='x')['status'] == 400)

print('\n== 2. rated life ==')
L = run('mrl-life', guide='mrl-mgn-7-c', load_N='50', fw='1.5', stroke_mm='150', cycles_per_min='30')
check('MGN7C, 50 N, fW 1.5: L = (980 / 75)^3 x 50 km = 111 549 km; C0/P = 24.8; 150 mm x 30 /min runs far past the '
      'one-week continuous bar', abs(L['life_km'] - 111548.681) < 0.01 and L['static_safety'] == 24.8
      and L['verdict'] == 'meets the one-week continuous bar', L)
L2 = run('mrl-life', guide='mrl-mgn-7-c', load_N='900')
check('a blank fW is 1.0 and flagged as optimistic; life in km only without stroke and rate',
      L2['fw'] == 1.0 and any('fW not given' in g for g in L2['gaps']) and 'km only' in L2['verdict'])
check('a bushing with no load rating held (LM3) gives life unknown, never a pass',
      run('mrl-life', guide='mrl-lm-3', load_N='10')['verdict'] == 'unknown')
hg = run('mrl-life', guide='mrl-hgh-15-ca', load_N='1000')
check('HGH15CA uses the 2023 HIWIN GmbH rating (C 14.7 kN; the 2005 manual said 11.38): edition kept on the row',
      hg['C_N'] == 14700.0 and 'b' not in hg['guide'][-2:] and '2023' in BY['mrl-hgh-15-ca']['data_json'])

print('\n== 3. the families held ==')
fams = {r['family'] for r in REFS}
check('families: MGN / MGW, HGH / HGW, LM / LME bushings, SK / SCS supports, V-slot + T-slot, V-wheels, crossed '
      'roller, rule rows (%d families)' % len(fams),
      {'mgn', 'mgw', 'hgh', 'hgw', 'lm', 'lme', 'sk', 'vslot', 'vwheel', 'crossed_roller_vr'} <= fams)

print('\n== the module ==')
here = os.path.dirname(os.path.abspath(__file__))
check('every reference row is code-owned (_converge), cites a source or names its table, and has a unique name '
      '(%d rows)' % len(REFS), all('_converge' in r and (r['source'] or r['table']) for r in REFS)
      and len({r['name'] for r in REFS}) == len(REFS))
check('every evidence tag in the rows is V / I / D / A', all(
    set(re.findall(r'"([A-Z])"', r['evidence_json'])) <= set('VIDA') for r in REFS))
src = ''.join(open(os.path.join(here, 'custom', f)).read() for f in os.listdir(os.path.join(here, 'custom'))
              if f.endswith('.py'))
check('no machine paths in the module source', not re.search(r'/home/|/tmp/', src))
check('the checks are read-only analyses with one-node run solutions and a page',
      {a['name'] for a in S.SEED_MRL_ANALYSES} == {'mrl-rail-length', 'mrl-life'}
      and len(S.SEED_MRL_SOLUTIONS) == 2 and [n for n, _c, r in S.MECH_RAILS_SEED_PAIRS if n == "DisplayDefinition" and r])

print('\n%d/%d checks passed' % (sum(_results), len(_results)))
sys.exit(0 if all(_results) else 1)
