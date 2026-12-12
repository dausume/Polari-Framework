"""
@module mech_rails.mech_rails_selftest

mech_rails (arc mrl-1, open-only since mrl-1b): the open reference rows and the read-only checks, called by analysis name.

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


print('== 1. rail length and hole layout (NopSCADlib rail data, our rule) ==')
a, c = (run('mrl-rail-length', rail='MGN7', length_mm=str(L)) for L in (100, 200))
check('MGN7 100 mm (P 15, Emin 5): 7 holes, E = 5 mm', a['holes'] == 7 and a['E_mm'] == 5.0 and a['verdict'] == 'ok', a)
check('MGN7 200 mm (the MSG gripper\'s rail): 13 holes, E = 10 mm, centred', c['holes'] == 13 and c['E_mm'] == 10.0, c)
check('no open upper E limit or standard lengths are held, and that is said', any('upper limit' in g for g in c['gaps']))
check('unknown rail -> 404; bad length -> 400; a rail too short for two holes says so',
      run('mrl-rail-length', rail='HGR99', length_mm='100')['status'] == 404
      and run('mrl-rail-length', rail='MGN7', length_mm='x')['status'] == 400
      and run('mrl-rail-length', rail='MGN7', length_mm='12')['verdict'] == 'too short for two holes')

print('\n== 2. rated life ==')
L = run('mrl-life', guide='mrl-profile-rail-mgn7', load_N='50')
check('no open dynamic rating C is held for a profile rail, so life is unknown (HIWIN ratings were removed), and '
      'the gap names our own rating math as owed', L['verdict'] == 'unknown' and L['C_N'] is None
      and any('rating math' in g for g in L['gaps']), L)
check('the exponent is 3 for ball elements (Wikipedia, CC BY-SA)', L['exponent'] == 3.0 and 'Wikipedia' in L['formula'])
check('a blank fW is 1.0 and flagged', L['fw'] == 1.0 and any('fW not given' in g for g in L['gaps']))

print('\n== 3. open sources only ==')
LIVE = [r for r in REFS if r['family'] != 'removed']
OPEN = ('NopSCADlib', 'BOSL2', 'MCAD', 'bd_warehouse', 'openscad-v-slot', 'openscad_vslot_wheels', 'ExtrusionWB',
        'FastenersWB', 'openbuildspartstore')
check('every live row cites an open source (%d rows; brand names may appear only as compatibility notes)' % len(LIVE),
      all(r['family'] == 'generator' or any(o in r['source'] for o in OPEN) for r in LIVE),
      [r['name'] for r in LIVE if r['family'] != 'generator' and not any(o in r['source'] for o in OPEN)][:5])
check('no live row takes values from a catalogue (no HIWIN / THK / Samick / Ewellix / Misumi / Accuride source)',
      not any(re.search(r'HIWIN|THK|Samick|Ewellix|Misumi|Accuride', r['source']) for r in REFS))
gone = [r for r in REFS if r['family'] == 'removed']
check('every pre-mrl-1b row that was not rebuilt is an emptied stub that converges (%d)' % len(gone),
      gone and all(r['data_json'] == '{}' and r['source'] == '' and 'data_json' in r['_converge'] for r in gone))
fams = {r['family'] for r in LIVE}
check('families: profile rails + carriages and LM bushings (NopSCADlib), SK / SCS supports, V-slot / T-slot, '
      'V-wheels, open generators', {'profile-rail', 'carriage', 'linear-bushing', 'sk', 'scs', 'vslot', 'vwheel',
                                    'generator'} <= fams, fams)

print('\n== the module ==')
here = os.path.dirname(os.path.abspath(__file__))
check('every reference row is code-owned (_converge), cites a source, names its table or is a removed stub, and has a unique name '
      '(%d rows)' % len(REFS), all('_converge' in r and (r['source'] or r['table'] or r['family'] == 'removed') for r in REFS)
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
